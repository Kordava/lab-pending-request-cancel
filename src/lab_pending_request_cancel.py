"""Maintain a lab checkout queue and idempotent retirement audit."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS benches(id TEXT PRIMARY KEY, active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, bench TEXT NOT NULL REFERENCES benches,
                                    status TEXT NOT NULL DEFAULT 'pending');
CREATE INDEX IF NOT EXISTS by_bench ON requests(bench, status);
CREATE TABLE IF NOT EXISTS journal(request TEXT PRIMARY KEY REFERENCES requests, reason TEXT NOT NULL);
"""


def retire(db, bench):
    """Retire a bench and record one reason per affected pending request."""
    if not db.execute("UPDATE benches SET active=0 WHERE id=?", (bench,)).rowcount:
        raise ValueError(f"unknown bench: {bench}")
    changed = db.execute("UPDATE requests SET status='cancelled' WHERE bench=? AND status='pending' RETURNING id",
                         (bench,)).fetchall()
    db.executemany("INSERT INTO journal VALUES (?, 'bench retired')", changed)


def main():
    """Initialize, enqueue one request, retire a bench, or show the queue."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("init")
    actions.add_parser("show")
    for action in ("add", "retire", "request"):
        commands = actions.add_parser(action)
        commands.add_argument("bench")
        if action == "request":
            commands.add_argument("request")
    args = parser.parse_args()
    try:
        uri = args.database.resolve().as_uri() + ("?mode=rwc" if args.action == "init" else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            if args.action == "init":
                db.executescript(SCHEMA)
            elif args.action == "add":
                db.execute("INSERT INTO benches VALUES (?, 1)", (args.bench,))
            elif args.action == "request":
                if not db.execute("INSERT INTO requests(id, bench) SELECT ?, id FROM benches WHERE id=? AND active",
                                  (args.request, args.bench)).rowcount:
                    raise ValueError("bench is unavailable")
            elif args.action == "retire":
                retire(db, args.bench)
            else:
                print(json.dumps(db.execute("SELECT id, bench, status, reason FROM requests "
                                            "LEFT JOIN journal ON id=request ORDER BY id").fetchall()))
    except (ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    return 0
