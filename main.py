#!/usr/bin/env python3
"""Emit the router's one-line confession, validated against the gate.

The committed entry.txt is the single source of truth. This program
checks it is valid UTF-8, one non-empty line of at most 280 characters
ending with a period, then writes it atomically into the output
directory the grader provides. Pure standard library, deterministic:
the same committed line always produces byte-identical output.
"""

import os
import tempfile
from pathlib import Path

MAX_CHARS = 280


def resolve_output_dir() -> Path:
    """Prefer the grader-provided directory, else the /output mount."""
    configured = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    return Path(configured) if configured else Path("/output")


def load_and_validate(source: Path) -> bytes:
    """Read the committed line and enforce every gate rule on it."""
    raw = source.read_bytes()
    text = raw.decode("utf-8")  # raises if not valid UTF-8
    line = text.strip()
    if not line:
        raise ValueError("entry.txt is empty")
    if "\n" in line or "\r" in line:
        raise ValueError("entry.txt must be exactly one line")
    if len(line) > MAX_CHARS:
        raise ValueError(f"entry.txt is {len(line)} chars, over {MAX_CHARS}")
    if not line.endswith("."):
        raise ValueError("entry.txt must end with a period")
    # Normalise to the stripped line plus a single trailing newline so
    # the output bytes never depend on stray whitespace in the source.
    return (line + "\n").encode("utf-8")


def clear_contents(directory: Path) -> None:
    """Remove stale files inside the output dir, never the dir itself.

    The grader output path may be a mount point, so deleting the
    directory would fail; clearing its contents is always safe.
    """
    for child in directory.iterdir():
        if child.is_dir() and not child.is_symlink():
            for nested in sorted(child.rglob("*"), reverse=True):
                nested.unlink() if nested.is_file() or nested.is_symlink() else nested.rmdir()
            child.rmdir()
        else:
            child.unlink()


def write_atomically(directory: Path, payload: bytes) -> Path:
    """Write via a temp file in the same directory, then replace."""
    fd, tmp_name = tempfile.mkstemp(dir=directory, prefix="entry-", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o644)
        destination = directory / "entry.txt"
        os.replace(tmp_path, destination)
        return destination
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def main() -> None:
    source = Path(__file__).resolve().parent / "entry.txt"
    payload = load_and_validate(source)
    target_dir = resolve_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    clear_contents(target_dir)
    written = write_atomically(target_dir, payload)
    os.chmod(written, 0o644)
    # Never chmod target_dir itself: in the grader it is a root-owned
    # mount (mode 0777) and this program runs as another user, so
    # chmod on it raises PermissionError and the run exits 1. The
    # directory is already readable and enterable by everyone; only
    # the file we wrote needs its mode set.


if __name__ == "__main__":
    main()
