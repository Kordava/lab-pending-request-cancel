"""Verify lab-pending-request-cancel through its installed CLI."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path



def command(*args, expected=0, input=None, cwd=None):
    """Run the installed command and require the expected exit status."""
    result = subprocess.run(["lab-pending-request-cancel", *args], input=input, text=True, cwd=cwd,
                            capture_output=True, timeout=12)
    if result.returncode != expected:
        raise AssertionError(f"status {result.returncode}: {result.stderr}")
    return result


class CommandTests(unittest.TestCase):
    """Exercise the external command and its resulting state."""


    def test_retire_replay(self):
        """Keep unrelated pending requests and one cancellation reason after retries."""
        with tempfile.TemporaryDirectory() as work:
            database = Path(work) / "lab.db"
            command(database, "init")
            for bench, request in [("A", "A-1"), ("B", "B-1")]:
                command(database, "add", bench)
                command(database, "request", bench, request)
            for _ in range(2):
                command(database, "retire", "A")
                self.assertEqual(json.loads(command(database, "show").stdout),
                                 [["A-1", "A", "cancelled", "bench retired"], ["B-1", "B", "pending", None]])
            command(database, "request", "A", "A-2", expected=2)
        print("A-1 cancelled: bench retired; B-1 pending.")


if __name__ == "__main__":
    unittest.main()
