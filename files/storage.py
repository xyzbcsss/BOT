"""
Tiny JSON-file storage helper.

Not a real database, but plenty for a small-to-mid sized server bot:
each cog gets its own JSON file in /data and reads+writes a plain dict.
For higher-traffic bots, swap this out for sqlite/postgres later --
every cog only talks to this module, so that's a one-file change.
"""
import json
import os
import threading

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)

_lock = threading.Lock()


def _path(name: str) -> str:
    return os.path.join(DATA_DIR, f"{name}.json")


def load(name: str, default=None):
    if default is None:
        default = {}
    path = _path(name)
    if not os.path.exists(path):
        return default
    with _lock:
        with open(path, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return default


def save(name: str, data) -> None:
    path = _path(name)
    with _lock:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
