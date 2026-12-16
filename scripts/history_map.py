#!/usr/bin/env python3
"""Resolve pre-rewrite commit SHAs to the commits that replaced them.

On 2026-12-15 the owner rewrote this repository's history (metadata and
messages only; every tree is unchanged). Records written before then keep
the SHAs they were written with. metrics/history_map.json maps each old SHA
to its replacement, and resolve() applies that map to a full SHA, an
abbreviated SHA of at least 7 hex digits, or a "<sha>:<path>" revision.
Anything that is not a mapped SHA is returned unchanged.

Run: python3 scripts/history_map.py --check
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "metrics" / "history_map.json"
SHA = re.compile(r"^(\^?)([0-9a-f]{7,40})((?::|\^|~).*)?$")


@lru_cache(maxsize=1)
def _commits() -> dict[str, str]:
    if not MAP.exists():
        return {}
    return json.loads(MAP.read_text(encoding="utf-8"))["commits"]


def resolve_sha(sha: str) -> str:
    commits = _commits()
    if sha in commits:
        return commits[sha]
    if len(sha) < 40:
        hits = [new for old, new in commits.items() if old.startswith(sha)]
        if len(hits) == 1:
            return hits[0]
    return sha


def resolve(rev: str) -> str:
    m = SHA.match(rev)
    if not m:
        return rev
    return m.group(1) + resolve_sha(m.group(2)) + (m.group(3) or "")


def check() -> int:
    commits = _commits()
    bad = 0
    for old, new in commits.items():
        if not re.fullmatch(r"[0-9a-f]{40}", old) or not re.fullmatch(r"[0-9a-f]{40}", new):
            print(f"FAIL  malformed entry {old} -> {new}")
            bad += 1
    if len(set(commits.values())) != len(commits):
        print("FAIL  two old commits map to one new commit")
        bad += 1
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip() == "true"
    if not shallow:
        missing = [n for n in commits.values()
                   if subprocess.run(["git", "cat-file", "-e", f"{n}^{{commit}}"], cwd=ROOT,
                                     capture_output=True).returncode]
        if missing:
            print(f"FAIL  {len(missing)} mapped commits are not in this repository, e.g. {missing[0][:12]}")
            bad += 1
    if not bad:
        print(f"ok    history map: {len(commits)} rewritten commits resolve to commits in this repository")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(check() if "--check" in sys.argv else 0)
