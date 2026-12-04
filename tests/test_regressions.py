"""Offline regression tests for feed fallback and report generation."""
import json
from types import SimpleNamespace

import pandas as pd
import pytest

import config
import run
from raptors import data as D
from raptors import metrics as M
from raptors import report as R


@pytest.mark.parametrize("invalid_body", [None, []])
def test_game_feed_falls_back_after_invalid_response(monkeypatch, tmp_path, invalid_body):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    completed = {"header": {"competitions": [{"status": {"type": {"completed": True}}}]}}

    def read_live_body():
        if invalid_body is None:
            raise ValueError("malformed JSON")
        return invalid_body

    monkeypatch.setattr(D, "_espn_get", lambda *args, **kwargs: SimpleNamespace(
        status_code=200, json=read_live_body))
    monkeypatch.setattr(D.requests, "get", lambda *args, **kwargs: SimpleNamespace(
        status_code=200, json=lambda: completed))
    assert D.fetch_game_json(123) == completed
    assert json.loads((tmp_path / "games/123.json").read_text()) == completed


def test_rebuild_links_reports_before_they_exist(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)
    games = pd.DataFrame([
        {"game_id": 2, "team_abbr": "TOR", "game_date": "2026-10-13", "home_away": "home", "opp_abbr": "NY"},
        {"game_id": 1, "team_abbr": "TOR", "game_date": "2026-10-03", "home_away": "home", "opp_abbr": "MIA"},
    ])
    workbench = SimpleNamespace(tg=games)
    monkeypatch.setattr(R, "load_workbench", lambda *args, **kwargs: workbench)
    nav = {}

    def build_report(wb, game_id, *, report_slugs=None):
        slug = R.slug_for(games.set_index("game_id").loc[game_id])
        nav[game_id] = R._nav_links(2027, slug, report_slugs)

    monkeypatch.setattr(R, "build_game_report", build_report)
    monkeypatch.setattr(R, "build_season_page", lambda wb: tmp_path / "index.html")
    monkeypatch.setattr(R, "build_index", lambda: None)
    run.cmd_rebuild(SimpleNamespace(season=2027, refresh=False, no_open=True))
    assert nav == {
        1: {"prev": None, "next": "2026-10-13-vs-NY"},
        2: {"prev": "2026-10-03-vs-MIA", "next": None},
    }


def test_season_page_links_saved_reports_even_without_feed_rows(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(D, "team_schedule", lambda *args: pd.DataFrame())
    monkeypatch.setattr(R, "_chart_js", lambda *args: {})
    games = pd.DataFrame([
        {"team_abbr": "TOR", "game_date": "2026-10-03", "home_away": "home", "opp_abbr": "MIA",
         "season_type": D.PRESEASON},
        {"team_abbr": "TOR", "game_date": "2026-10-13", "home_away": "home", "opp_abbr": "NY",
         "season_type": D.PRESEASON},
    ])
    path = tmp_path / "2026-27/games/2026-10-13-vs-NY.html"
    path.parent.mkdir(parents=True)
    path.touch()
    (path.parent / "2026-10-15-at-NY.html").touch()
    workbench = SimpleNamespace(season=SimpleNamespace(season=2027, label="2026-27"), tg=games)
    html = R.build_season_page(workbench).read_text()
    assert 'href="games/2026-10-13-vs-NY.html"' in html
    assert 'href="games/2026-10-15-at-NY.html"' in html
    assert "2026-10-03-vs-MIA.html" not in html
    assert "No regular-season games yet" in html


def test_empty_workbench_can_load_without_archive_games(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(D, "fetch_archive", lambda *args: None)
    wb = R.load_workbench(2027)
    assert wb.tg.empty
    assert wb.model["n"] == 0
    assert pd.isna(wb.model["r2"])
