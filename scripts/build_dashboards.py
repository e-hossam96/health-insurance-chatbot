from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = ROOT / "observability" / "grafana" / "dashboards"
DATASOURCE = {"type": "prometheus", "uid": "prometheus"}
# Brand chart tokens, dark values for Grafana's dark theme: categorical chart-1..6 in fixed order, never cycled
CHART_COLORS = ("#F2652F", "#1FA88F", "#C99318", "#6F8BE6", "#D0669F", "#86AD45")
CONTEXT = "#4A4C50"
DATA = "#5CC2B8"
DANGER = "#F07067"
OUTCOME_COLORS = (("ok", DATA), ("error", DANGER), ("failed", DANGER), ("cancelled", CONTEXT), ("conflict", CHART_COLORS[2]), ("rejected", CHART_COLORS[3]))


def categorical(*names: str) -> tuple[tuple[str, str], ...]:
    return tuple(zip(names, CHART_COLORS, strict=False))


@dataclass(frozen=True)
class Panel:
    title: str
    exprs: tuple[tuple[str, str], ...]
    unit: str = "short"
    kind: str = "timeseries"
    health_check: bool = False
    series_colors: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Dashboard:
    uid: str
    title: str
    panels: tuple[Panel, ...]


def p95(metric: str, by: str = "") -> str:
    group = f"le, {by}" if by else "le"
    return f"histogram_quantile(0.95, sum by ({group}) (rate({metric}_bucket[5m])))"


DASHBOARDS = (
    Dashboard(
        "api-health",
        "API health",
        (
            Panel("Requests per second by route", (("sum by (route) (rate(http_requests_total[5m]))", "{{route}}"),), "reqps"),
            Panel("5xx errors per second", (('sum by (route) (rate(http_requests_total{status=~"5.."}[5m]))', "{{route}}"),), "reqps"),
            Panel("p95 latency by route", ((p95("http_request_duration_seconds", "route"), "{{route}}"),), "s"),
            Panel(
                "Rate-limit rejections",
                (("sum by (limit) (increase(rate_limit_rejections_total[1h]))", "{{limit}}"),),
                series_colors=categorical("chat_minute", "chat_daily", "message_length", "signup", "login"),
            ),
            Panel("Postgres up", (("pg_up", "postgres"),), kind="stat", health_check=True),
        ),
    ),
    Dashboard(
        "chat-llm",
        "Chat and LLM",
        (
            Panel("Turns by outcome", (("sum by (outcome) (increase(chat_turns_total[1h]))", "{{outcome}}"),), series_colors=OUTCOME_COLORS),
            Panel(
                "Turns by agent",
                (("sum by (agent) (increase(chat_turns_by_agent_total[1h]))", "{{agent}}"),),
                series_colors=(*categorical("scheduling", "complaints", "knowledge", "responder"), ("unknown", CONTEXT)),
            ),
            Panel(
                "Time to first token",
                (
                    ("histogram_quantile(0.5, sum by (le) (rate(chat_ttft_seconds_bucket[5m])))", "p50"),
                    (p95("chat_ttft_seconds"), "p95"),
                ),
                "s",
            ),
            Panel("LLM and turn duration p95", ((p95("chat_llm_duration_seconds"), "llm"), (p95("chat_turn_duration_seconds"), "turn")), "s"),
            Panel(
                "Stage duration p95",
                ((p95("chat_stage_duration_seconds", "stage"), "{{stage}}"),),
                "s",
                series_colors=categorical("classify", "rewrite", "embed", "search", "rerank", "generate"),
            ),
            Panel("Chunk gap p95", ((p95("chat_chunk_gap_seconds"), "gap"),), "s"),
            Panel("Tokens per hour", (("sum by (kind) (increase(chat_tokens_total[1h]))", "{{kind}}"),), series_colors=categorical("prompt", "completion")),
        ),
    ),
    Dashboard(
        "kb-ingestion",
        "KB ingestion",
        (
            Panel("Documents processing", (("kb_documents_processing", "processing"),), kind="stat"),
            Panel("Ingestion outcomes", (("sum by (outcome) (increase(kb_ingest_total[1h]))", "{{outcome}}"),), series_colors=OUTCOME_COLORS),
            Panel("Ingestion duration p95", ((p95("kb_ingest_duration_seconds"), "p95"),), "s"),
            Panel("Qdrant up", (('up{job="qdrant"}', "qdrant"),), kind="stat", health_check=True),
        ),
    ),
    Dashboard(
        "demo-overview",
        "Demo overview",
        (
            Panel("Sign-ups (24 h)", (("sum(increase(signups_total[24h]))", "signups"),), kind="stat"),
            Panel("Bookings (24 h)", (('sum(increase(card_actions_total{action="book",outcome="ok"}[24h]))', "bookings"),), kind="stat"),
            Panel("Cancellations (24 h)", (('sum(increase(card_actions_total{action="cancel",outcome="ok"}[24h]))', "cancellations"),), kind="stat"),
            Panel("Complaints (24 h)", (('sum(increase(card_actions_total{action="complaint",outcome="ok"}[24h]))', "complaints"),), kind="stat"),
            Panel("Chat turns (24 h)", (("sum(increase(chat_turns_total[24h]))", "turns"),), kind="stat"),
            *(
                Panel(
                    f"{label} by outcome",
                    ((f'sum by (outcome) (increase(card_actions_total{{action="{action}"}}[1h]))', "{{outcome}}"),),
                    series_colors=OUTCOME_COLORS,
                )
                for action, label in (("book", "Bookings"), ("cancel", "Cancellations"), ("complaint", "Complaints"))
            ),
        ),
    ),
)


def fixed_color(color: str) -> dict[str, str]:
    return {"mode": "fixed", "fixedColor": color}


def field_config(panel: Panel) -> dict[str, object]:
    defaults: dict[str, object] = {"unit": panel.unit}
    overrides: list[dict[str, object]] = []
    if panel.health_check:
        defaults["color"] = {"mode": "thresholds"}
        defaults["thresholds"] = {"mode": "absolute", "steps": [{"color": DANGER, "value": None}, {"color": DATA, "value": 1}]}
    elif panel.kind == "stat":
        defaults["color"] = fixed_color(DATA)
    elif panel.series_colors:
        defaults["color"] = fixed_color(CONTEXT)
        overrides = [
            {"matcher": {"id": "byName", "options": name}, "properties": [{"id": "color", "value": fixed_color(color)}]}
            for name, color in panel.series_colors
        ]
    elif not any("{{" in legend for _, legend in panel.exprs):
        defaults["color"] = fixed_color(CHART_COLORS[0])
        overrides = [
            {"matcher": {"id": "byFrameRefID", "options": chr(ord("A") + n)}, "properties": [{"id": "color", "value": fixed_color(color)}]}
            for n, color in enumerate(CHART_COLORS[: len(panel.exprs)])
        ]
    return {"defaults": defaults, "overrides": overrides}


def render(dashboard: Dashboard) -> dict[str, object]:
    panels: list[dict[str, object]] = []
    for index, panel in enumerate(dashboard.panels):
        width = 6 if panel.kind == "stat" else 12
        per_row = 24 // width
        panels.append(
            {
                "id": index + 1,
                "type": panel.kind,
                "title": panel.title,
                "datasource": DATASOURCE,
                "gridPos": {"x": (index % per_row) * width, "y": (index // per_row) * 8, "w": width, "h": 8},
                "fieldConfig": field_config(panel),
                "options": {},
                "targets": [
                    {"refId": chr(ord("A") + n), "datasource": DATASOURCE, "expr": expr, "legendFormat": legend}
                    for n, (expr, legend) in enumerate(panel.exprs)
                ],
            }
        )
    return {
        "uid": dashboard.uid,
        "title": dashboard.title,
        "schemaVersion": 39,
        "version": 1,
        "editable": False,
        "time": {"from": "now-6h", "to": "now"},
        "refresh": "30s",
        "tags": ["health-insurance-chatbot"],
        "panels": panels,
    }


def render_all() -> dict[str, str]:
    return {f"{d.uid}.json": json.dumps(render(d), indent=2) + "\n" for d in DASHBOARDS}


def main() -> int:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    for name, content in render_all().items():
        (DASHBOARD_DIR / name).write_text(content, encoding="utf-8", newline="\n")
        print(DASHBOARD_DIR / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
