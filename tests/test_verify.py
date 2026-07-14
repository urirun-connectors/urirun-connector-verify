from __future__ import annotations
from urirun_connector_verify import core

def test_bindings():
    b = core.urirun_bindings()["bindings"]
    for r in ("verify://host/query/run","verify://host/ticket/query/check","verify://host/ticket/command/seed"):
        assert r in b

def test_run_checks_pass_and_fail():
    r = core.run_checks([{"label":"ok","cmd":"exit 0"},{"label":"bad","cmd":"exit 1"}])
    assert r["total"]==2 and r["passed"]==1 and r["all_passed"] is False
    assert core.run_checks([{"label":"a","cmd":"true"}])["all_passed"] is True

def test_ticket_check_without_criteria_is_unverifiable():
    r = core.ticket_query_check(id="NOPE", checks=None)
    assert r["all_passed"] is False and "NIEWERYFIKOWALNY" in r["note"]

def test_seed_then_check(tmp_path, monkeypatch):
    monkeypatch.setenv("URIRUN_VERIFY_STORE", str(tmp_path/"v.json"))
    core.ticket_command_seed(id="T-1", checks=[{"label":"x","cmd":"true"}])
    r = core.ticket_query_check(id="T-1")
    assert r["all_passed"] is True and r["total"]==1
