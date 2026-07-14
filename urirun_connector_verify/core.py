# Author: Tom Sapletta · Part of the ifURI solution.
"""urirun-connector-verify — brakujące ogniwo autonomii: DONE-VALIDATION (`verify://`).

Standard URI-procesu ma `inverse` (jak ODWRÓCIĆ), ale brakuje symetrycznej cechy: jak
POTWIERDZIĆ, że proces/zadanie NAPRAWDĘ osiągnęło cel (postcondition). Bez tego autonomia nie
odróżni „wykonane" od „pseudo" i nie może domknąć ticketu. Ten connector realizuje oracle
„czy zrobione": acceptance_criteria jako lista sprawdzalnych CHECK-ów; każdy check zielony →
zadanie zweryfikowane.

  * ``verify://host/query/run``           — uruchom listę checków (label+cmd; exit 0 = pass)
  * ``verify://host/ticket/query/check``  — sprawdź postcondition ticketu (checki z parametru/store)
  * ``verify://host/ticket/command/seed`` — zapisz acceptance_criteria (checki) do store ticketu

Check = ``{label, cmd}`` (shell, exit 0 = pass) — uniwersalne, jak bramka CI. Read-only run;
seed mutuje store → isolated. Koperta nie rzuca.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import urirun

CONNECTOR_ID = "verify"
conn = urirun.connector(CONNECTOR_ID, scheme="verify")

_STORE_ENV = "URIRUN_VERIFY_STORE"


def _ok(**kw: Any) -> dict[str, Any]:
    return urirun.ok(connector=CONNECTOR_ID, **kw)


def _fail(msg: str, action: str) -> dict[str, Any]:
    return urirun.fail(msg, connector=CONNECTOR_ID, action=action)


def _store() -> Path:
    p = Path(os.environ.get(_STORE_ENV) or "~/.urirun/host-dashboard/verify-checks.json").expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _load() -> dict:
    f = _store()
    if not f.is_file():
        return {}
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def run_checks(checks: list[dict], cwd: str = "", timeout: float = 30.0) -> dict[str, Any]:
    """Uruchom checki; każdy exit 0 = pass. Oracle 'czy zrobione'."""
    results = []
    for c in checks or []:
        cmd = (c or {}).get("cmd")
        label = (c or {}).get("label") or cmd or "check"
        if not cmd:
            results.append({"label": label, "passed": False, "detail": "brak cmd"})
            continue
        try:
            cp = subprocess.run(["bash", "-lc", cmd], cwd=cwd or None, capture_output=True,
                                text=True, timeout=float(timeout))  # noqa: S603
            out = ((cp.stdout or "") + (cp.stderr or "")).strip()
            results.append({"label": label, "passed": cp.returncode == 0,
                            "exit": cp.returncode, "detail": out[-200:]})
        except Exception as exc:  # noqa: BLE001
            results.append({"label": label, "passed": False, "detail": str(exc)[-200:]})
    passed = sum(1 for r in results if r["passed"])
    return {"results": results, "total": len(results), "passed": passed,
            "all_passed": bool(results) and passed == len(results)}


@conn.handler("query/run", isolated=False, meta={"label": "Uruchom checki done-validation (label+cmd; exit 0 = pass)"})
def query_run(checks: list | None = None, cwd: str = "", timeout: float = 30.0) -> dict[str, Any]:
    try:
        return _ok(action="verify-run", **run_checks(checks or [], cwd, timeout))
    except Exception as exc:  # noqa: BLE001
        return _fail(str(exc), "verify-run")


@conn.handler("ticket/query/check", isolated=False,
              meta={"label": "Sprawdź postcondition ticketu — czy acceptance_criteria (checki) zielone"})
def ticket_query_check(id: str = "", checks: list | None = None, cwd: str = "") -> dict[str, Any]:
    tid = (id or "").strip()
    use = checks if checks is not None else (_load().get(tid) or [])
    if not use:
        return _ok(action="verify-check", id=tid, all_passed=False, total=0, passed=0, results=[],
                   note="brak acceptance_criteria — Done NIEWERYFIKOWALNY (zaseeduj checki)")
    try:
        return _ok(action="verify-check", id=tid, **run_checks(use, cwd))
    except Exception as exc:  # noqa: BLE001
        return _fail(str(exc), "verify-check")


@conn.handler("ticket/command/seed", isolated=True,
              meta={"label": "Zapisz acceptance_criteria (checki) ticketu do store"})
def ticket_command_seed(id: str = "", checks: list | None = None) -> dict[str, Any]:
    tid = (id or "").strip()
    if not tid or not checks:
        return _fail("id i checks wymagane", "verify-seed")
    data = _load()
    data[tid] = list(checks)
    _store().write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return _ok(action="verify-seed", id=tid, count=len(checks))


def urirun_bindings() -> dict[str, Any]:
    return conn.bindings()


def connector_manifest() -> dict[str, Any]:
    return urirun.load_manifest(__package__) or {"id": CONNECTOR_ID}


def main(argv: list[str] | None = None) -> int:
    return conn.cli(argv, manifest_prose=urirun.load_manifest(__package__))


if __name__ == "__main__":
    raise SystemExit(main())
