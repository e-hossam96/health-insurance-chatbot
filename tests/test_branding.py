from __future__ import annotations

import json
import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
RAW_PALETTE_CLASS = re.compile(
    r"\b(?:bg|text|border|ring|from|to|fill|stroke)-"
    r"(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|brand)-\d+"
    r"|\b(?:bg|text|border)-(?:white|black)\b"
)


def test_the_page_title_and_theme_colours_use_the_brand() -> None:
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert "<title>Health Insurance Chatbot</title>" in html
    assert 'media="(prefers-color-scheme: light)" content="#f5f3ee"' in html
    assert 'media="(prefers-color-scheme: dark)" content="#111214"' in html


def test_the_theme_uses_the_brand_palette_for_light_and_dark() -> None:
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8").lower()
    assert "--bg: light-dark(#f5f3ee, #111214);" in css
    assert "--card: light-dark(#fcfbf8, #1a1b1e);" in css
    assert "--surface: light-dark(#ebe8e1, #0b0c0d);" in css
    assert "--text: light-dark(#15171a, #edebe6);" in css
    assert "--muted: light-dark(#585b61, #a2a39f);" in css
    assert "--border: light-dark(#d9d5cc, #2e3034);" in css
    assert "--border-strong: light-dark(#8a8c90, #6b6e73);" in css
    assert "--accent: light-dark(#b5380a, #ff7442);" in css
    assert "--link: light-dark(#b5380a, #ff7442);" in css
    assert "--accent-soft: light-dark(#f7e1d5, #3a1f14);" in css
    assert "--data: light-dark(#0e5e5a, #5cc2b8);" in css
    assert "--color-accent: var(--accent);" in css


def test_the_ui_uses_only_brand_colours_with_red_reserved_for_errors() -> None:
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8").lower()
    brand = {
        "#f5f3ee", "#111214", "#fcfbf8", "#1a1b1e", "#ebe8e1", "#0b0c0d", "#d9d5cc", "#2e3034",
        "#8a8c90", "#6b6e73", "#15171a", "#edebe6", "#585b61", "#a2a39f", "#b5380a", "#ff7442",
        "#a93409", "#f06d3e", "#f7e1d5", "#3a1f14", "#ffffff", "#0e5e5a", "#5cc2b8", "#d8ece9", "#13312e",
        "#a3221b", "#f07067",
    }
    assert set(re.findall(r"#[0-9a-f]{6}\b", css)) <= brand
    assert "--danger: light-dark(#a3221b, #f07067);" in css
    danger_selectors = re.findall(r"([^{}]+)\{[^}]*var\(--danger\)[^}]*\}", css)
    assert danger_selectors and not any(".btn" in selector for selector in danger_selectors)
    assert re.search(r"\.alert\.error::before,\s*\.badge\.danger::before,\s*\.error-text::before\s*\{[^}]*mask:", css)


def test_the_type_is_ibm_plex_sans_and_jetbrains_mono_served_from_the_app() -> None:
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8")
    assert "--font-sans: 'IBM Plex Sans', 'IBM Plex Sans Arabic'" in css
    assert "--font-mono: 'JetBrains Mono'" in css
    for face in re.findall(r"url\('\./(assets/fonts/[^']+)'\)", css):
        assert (FRONTEND / "src" / face).stat().st_size > 0
    assert len(re.findall(r"@font-face", css)) == 8
    assert not re.search(r"font-weight:\s*(?:[789]00|550|bold)", css)


def test_corners_are_nearly_square_and_only_floating_layers_cast_a_shadow() -> None:
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8")
    radii = [int(value) for value in re.findall(r"border-radius:\s*(\d+)px", css)]
    assert radii and max(radii) <= 8
    assert "999px" not in css
    assert "border-left: 4px" not in css
    # A spinning ring is the one round shape
    sources = [
        p.read_text(encoding="utf-8").replace("animate-spin rounded-full", "animate-spin")
        for p in (FRONTEND / "src").rglob("*.tsx")
        if ".test." not in p.name
    ]
    assert not any(re.search(r"\brounded-(?:full|xl|2xl|3xl)\b|\bfont-bold\b|shadow-\[", text) for text in sources)


def test_the_favicon_and_app_icon_are_the_bar_built_plus_with_the_signal_dot() -> None:
    for name in ("favicon.svg", "app-icon.svg"):
        svg = (FRONTEND / "public" / name).read_text(encoding="utf-8")
        assert "#F5F3EE" in svg and "#15171A" in svg and "#B5380A" in svg
        assert not re.search(r"<(?:path|circle|ellipse|polygon)\b|\brx=", svg)
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png" />' in html
    assert (FRONTEND / "public" / "favicon-32.png").stat().st_size > 0


def test_the_page_background_is_flat_and_the_font_is_not_a_generic_startup_face() -> None:
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8")
    assert "radial-gradient" not in css
    assert "linear-gradient" not in css
    assert "'Inter'" not in css
    assert "Space Grotesk" not in css


def test_components_use_theme_tokens_not_raw_palette_classes_or_the_placeholder_name() -> None:
    offenders: list[str] = []
    for path in (FRONTEND / "src").rglob("*"):
        if path.suffix in {".ts", ".tsx", ".css"} and not path.name.endswith((".test.tsx", ".test.ts")):
            text = path.read_text(encoding="utf-8")
            if RAW_PALETTE_CLASS.search(text) or "Health Assistant" in text:
                offenders.append(str(path.relative_to(FRONTEND)))
    assert offenders == []


def test_the_page_carries_link_preview_tags_with_absolute_urls_to_existing_images() -> None:
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    image_urls = re.findall(r'property="og:image" content="([^"]+)"', html)
    assert image_urls == ["https://health-insurance-chatbot-demo.hossammostafa.ai/og-image.png"]
    assert '<meta property="og:title" content="Health Insurance Chatbot" />' in html
    assert '<meta name="twitter:card" content="summary_large_image" />' in html
    for name in ("og-image.png", "apple-touch-icon.png"):
        assert (FRONTEND / "public" / name).stat().st_size > 0


def test_grafana_series_colours_follow_the_entity_and_status_uses_data_and_danger() -> None:
    chart_order = ["#F2652F", "#1FA88F", "#C99318", "#6F8BE6", "#D0669F", "#86AD45"]
    data, danger = "#5CC2B8", "#F07067"
    panels = {
        panel["title"]: panel
        for path in (FRONTEND.parent / "observability" / "grafana" / "dashboards").glob("*.json")
        for panel in json.loads(path.read_text(encoding="utf-8"))["panels"]
    }

    def colours(title: str) -> dict[str, str]:
        overrides = panels[title]["fieldConfig"]["overrides"]
        return {o["matcher"]["options"]: o["properties"][0]["value"]["fixedColor"] for o in overrides}

    assert list(colours("Time to first token").values()) == chart_order[:2]
    assert list(colours("Stage duration p95").values()) == chart_order
    assert list(colours("Turns by agent").values())[:4] == chart_order[:4]
    for title in ("Turns by outcome", "Ingestion outcomes", "Bookings by outcome", "Cancellations by outcome", "Complaints by outcome"):
        assert colours(title)["ok"] == data
        assert danger in (colours(title).get("error"), colours(title).get("failed"))
    for title in ("Postgres up", "Qdrant up"):
        steps = panels[title]["fieldConfig"]["defaults"]["thresholds"]["steps"]
        assert [step["color"] for step in steps] == [danger, data]
    assert "Card actions by outcome" not in panels
