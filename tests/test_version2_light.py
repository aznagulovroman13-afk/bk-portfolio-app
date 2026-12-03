"""Версия 2 (?view=portfolio2, далее ver=2): тот же отчёт и те же расчёты, что версия 1, в светлом минималистичном оформлении.
Версии 1 и 3 не меняются; тёмная палитра pf_ux_dark больше не включается."""
from __future__ import annotations

import json
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pf_ux_dark as UXD  # noqa: E402
import pf_ux_v2 as V2  # noqa: E402

BANNED = re.compile("(" + "|".join(["[AА]1" + "01", "power\\s*" + "bi", "app" + "le", "де" + "мо", "Нет " + "данных", "ориен" + "тир", "РН" + "В"]) + ")", re.I)
V2_MARK = "--bg:#F5F5F7"


def _app(**route):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240)
    at.query_params.update(route)
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def _md(at):
    return "\n".join(m.value for m in at.markdown)


def _body(raw):
    return re.sub(r"<style>.*?</style>", " ", raw, flags=re.S)


def _table(raw):
    t = re.search(r'<table class="fin main-table">.*?</table>', raw, re.S).group(0)
    return re.sub(r'href="[^"]*"', "", t)


def _fig_bg(at):
    return [json.loads(c.proto.spec)["layout"].get("paper_bgcolor") for c in at.get("plotly_chart")]


def _num(s):
    return int(re.sub(r"\D", "", s))


def test_v2_executive_summary_and_existing_detail():
    v1_at, v2_at = _app(), _app(view=UXD.VIEW)
    v1, v2 = _md(v1_at), _md(v2_at)
    assert V2_MARK in v2 and V2_MARK not in v1 and "--bg:#0f1419" not in v2
    assert _table(v1).replace("Начислено с учётом моратория", "Рассчитано с учётом моратория").replace(">начислено<", ">по модели<") == _table(v2)
    b2 = _body(v2)
    for label in ('Демо-данные · Срез 20.11.2026', "Квартиры в просрочке", "Дневной риск", "План передач на 7 дней",
                  "Что согласовать", "Какая мера даёт наибольший эффект", "Вошли в просрочку", "Вышли из просрочки",
                  "Риск новой просрочки", "Оценка на 7 дней при текущем остатке",
                  "Раскрытие по ЖК", "Накоплено по модели"):
        assert label in b2
    assert b2.index("Квартиры в просрочке") < b2.index("Что согласовать") < b2.index("ЖК по дневному риску") < b2.index('id="portfolio-total"')
    archive = next(expander for expander in v2_at.expander if "Полная сводка" in expander.label)
    assert "main-table" in archive.markdown[0].value
    nav = re.search(r'<nav class="pfnav v2-nav".*?</nav>', b2, re.S).group(0)
    top, extra = nav.split('<details ', 1)
    assert "Сводка для руководства" in top and "Решения и поручения" in top and "Версия 1" not in top and "Версия 3" not in top
    assert 'href="/?ver=1"' in extra and "Версия 3" in extra
    links = re.findall(r'href="(/\?[^"]*)" data-pf-route', b2)
    assert links and all("ver=2" in h or "ver=1" in h for h in links)
    assert not BANNED.search(b2.replace("Демо-данные", ""))


def _lead_key(body):
    hero = re.search(r'Где самый высокий дневной риск.*?</article>', body, re.S).group(0)
    return re.search(r'card=([a-z0-9_]+)', hero).group(1), hero


def test_v2_drill_down_all_levels():
    key, _ = _lead_key(_body(_md(_app(view=UXD.VIEW))))
    card = _app(ver="2", card=key)                                                        # портфель → ЖК (карточка)
    craw = _md(card)
    assert f'id="card-{key}"' in craw and 'class="pf-path v2-crumbs"' in craw and _fig_bg(card) and all(bg != UXD.CARD for bg in _fig_bg(card))
    cell = _app(ver="2", card=key, cell="decide")
    assert f'id="card-{key}"' in _md(cell) and "Что решить" in _body(_md(cell))       # «Открыть решение» → блок решения ЖК
    chess = _app(ver="2", jk=key, tab="chess")                                            # ЖК → корпус
    raw = _md(chess)
    assert V2_MARK in raw and "Шахматка" in raw and 'class="pf-path v2-crumbs"' in raw
    crumb = re.search(r'<nav class="pf-path v2-crumbs".*?</nav>', raw).group(0)
    assert crumb.index("Портфель") < crumb.index("Корпус") and "уровень 3 из 5" in crumb
    unit = re.search(r'href="/\?([^"]*unit=[^"]+)"', raw).group(1).replace("&amp;", "&").split("#")[0]
    params = dict(p.split("=", 1) for p in unit.split("&"))
    assert params.get("ver") == "2"
    from urllib.parse import unquote
    u = _app(**{k: unquote(v) for k, v in params.items()})                               # корпус → квартира → замечания
    uraw = _md(u)
    assert "Замечания по помещению" in "\n".join(x.value for x in u.subheader) and uraw.count('class="pf-path v2-crumbs"') == 1
    crumb = re.search(r'<nav class="pf-path v2-crumbs".*?</nav>', uraw).group(0)
    for lvl in ("Портфель", "Корпус", "Квартира", "Замечания · "):
        assert lvl in crumb, lvl
    assert "уровень 5 из 5" in crumb and 'class="pf-path"' not in uraw
    assert not BANNED.search(_body(uraw))


def test_v1_and_v3_unchanged():
    v1 = _app(card="bunino")
    assert _fig_bg(v1) and all(bg != UXD.CARD for bg in _fig_bg(v1)) and V2_MARK not in _md(v1)
    nav = re.search(r'<span class="pf-ver".*?</a></span>', _md(v1)).group(0)
    assert 'href="/?view=portfolio2"' in nav and 'aria-label="Версия 1" aria-current="page"' in nav
    p3 = _md(_app(view="portfolio3"))
    assert V2_MARK not in p3 and 'aria-label="Версия 3" aria-current="page"' in p3 and 'class="p2-head"' in p3


def test_dark_fig_recolors_light_palette():
    import plotly.graph_objects as go
    f = go.Figure(go.Bar(x=[1], y=[1], marker_color="#0B1F3A", text=['<span style="color:#B3261E">+5 дн.</span>']))
    f.update_layout(paper_bgcolor="#FFFFFF", font_color="#14213D")
    d = UXD.dark_fig(f)
    assert d.layout.paper_bgcolor == UXD.CARD and d.layout.font.color == UXD.TEXT and d.data[0].marker.color == UXD.BLUE


# --- изолированные тесты модуля (адаптированы из пакета version2_ux_patch/test_v2.py) ---
def _link(label, *, content=None, css="", **route):
    q = "&".join(f"{k}={v}" for k, v in route.items())
    return f'<a href="?{escape(q)}">{content if content is not None else escape(label)}</a>'


def _render(projects, totals, rows):
    return V2.render(projects, totals, rows, "20.11.2026", _link, str, lambda n: str(n / 1e6))


def test_module_ranking_and_values():
    projects = [dict(key="b", name="ЖК Б", risk_day=100, overdue_kv=3), dict(key="a", name="ЖК А", risk_day=300, overdue_kv=5)]
    rows = [dict(key="a", dec=dict(short="Мера", role="Роль", effect=1000, effect_day=40), overdue=5, t2026=10, left2026=7, remarks=2),
            dict(key="b", dec=None, overdue=3, t2026=20, left2026=8, remarks=1)]
    s = _render(projects, dict(risk_day=400, overdue_kv=8), rows)
    assert "75,0%" in s and "25,0%" in s and "300 ₽" in s and ">30<" in s and ">15<" in s
    assert s.index("ЖК А") < s.index("ЖК Б") and "Открыть решение" in s and "Роль" in s and "−0.001 млн ₽" in s
    assert "jk=a&amp;tab=chess" in s and not BANNED.search(s)


def test_module_empty_and_escape():
    assert "Срок передачи по ДДУ нигде не нарушен" in _render([], dict(risk_day=0, overdue_kv=0), [])
    s = _render([dict(key="a", name="<script>", risk_day=1, overdue_kv=1)], dict(risk_day=1, overdue_kv=1),
                [dict(key="a", dec=None, overdue=1, t2026=0, left2026=1)])
    assert "<script>" not in s and "Оценённое решение отсутствует" in s


# --- правила UX-аудита для версии 2 ---
def _lum(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _cr(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_contrast_palette_and_css_pairs():
    for fg in (V2.INK, V2.INK2, V2.MUTED, V2.RISK, V2.GOOD, V2.LINK, V2.ZERO):
        for bg in (V2.BG, V2.PAPER):
            assert _cr(fg, bg) >= 4.5, (fg, bg, round(_cr(fg, bg), 2))
    assert _cr("#FFFFFF", "#0060C0") >= 4.5 and _cr("#FFFFFF", "#7A5A00") >= 4.5      # белый текст на кнопке и метке
    css = re.sub(r"/\*.*?\*/", "", V2.CSS, flags=re.S)
    checked = 0
    dark_bg = {"aria-current": "#1D1D1F", "db-gd": "#7A5A00", "BaseButton-primary": "#0060C0", 'kind="primary"': "#0060C0"}
    for sel, block in re.findall(r"([^{}]*)\{([^{}]*)\}", css):
        fg = re.search(r"(?:^|;)color:(#[0-9A-Fa-f]{3,6})", block)
        bg = re.search(r"background(?:-color)?:(#[0-9A-Fa-f]{3,6})", block)
        if fg:
            light_text = _lum(fg.group(1)) > 0.5
            back = bg.group(1) if bg else (next(v for k, v in dark_bg.items() if k in sel) if light_text else None)
            pairs = [back] if back else [V2.PAPER, V2.BG] + (["#E8E8ED"] if ".pfnav" in sel else [])   # #E8E8ED — активный пункт меню
            for b in pairs:
                assert _cr(fg.group(1), b) >= 4.5, (block[:80], round(_cr(fg.group(1), b), 2))
            checked += 1
    assert checked > 20


def test_min_font_12px_and_no_tiny_caps():
    css = re.sub(r"/\*.*?\*/", "", V2.CSS, flags=re.S)
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    assert sizes and min(sizes) >= 12
    assert "text-transform:uppercase" not in css.replace(" ", "")
    import plotly.graph_objects as go
    f = go.Figure(go.Bar(x=[1], y=[1], textfont=dict(size=10)))
    f.update_layout(legend=dict(font=dict(size=11)))
    f.update_xaxes(tickfont=dict(size=10))
    f.add_annotation(text="a", x=1, y=1, font=dict(size=10))
    V2.min_font_fig(f)
    assert f.layout.legend.font.size == 12 and f.layout.xaxis.tickfont.size == 12 and f.layout.annotations[0].font.size == 12
    assert f.data[0].textfont.size == 12 and f.data[0].x == (1,)                         # данные не меняются


def test_zero_values_neutral_grey():
    projects = [dict(key="a", name="ЖК А", risk_day=0, overdue_kv=0), dict(key="b", name="ЖК Б", risk_day=0, overdue_kv=0)]
    rows = [dict(key="a", dec=None, overdue=0, t2026=0, left2026=0, remarks=0), dict(key="b", dec=None, overdue=0, t2026=0, left2026=0, remarks=0)]
    s = _render(projects, dict(risk_day=0, overdue_kv=0), rows)
    assert "v2-critical" not in s and "v2-top" not in s and s.count('class="v2-kpi v2-zero"') == 4
    assert s.count("v2-row v2-zero") == 2 and "Срок передачи по ДДУ нигде не нарушен" in s and 'data-field="none"' in s
    # положительный эффект — зелёный, не красный; нулевой эффект — серый
    p2 = [dict(key="a", name="ЖК А", risk_day=50, overdue_kv=1)]
    r2 = [dict(key="a", dec=dict(short="Мера", role="Роль", effect=0), overdue=1, t2026=0, left2026=0, remarks=0)]
    assert 'class="v2-effect v2-zero"' in _render(p2, dict(risk_day=50, overdue_kv=1), r2)
    css = V2.CSS.replace(" ", "")
    assert ".v2-fact.v2-effect{" in css and "color:#1F6E35" in css.split(".v2-fact.v2-effect{")[1].split("}")[0]


def test_problem_fallback_when_main_metric_zero():
    projects = [dict(key="a", name="ЖК А", risk_day=0, overdue_kv=2), dict(key="b", name="ЖК Б", risk_day=0, overdue_kv=7)]
    rows = [dict(key="a", dec=None, overdue=2, t2026=1, left2026=1, remarks=3), dict(key="b", dec=None, overdue=7, t2026=1, left2026=1, remarks=1)]
    s = _render(projects, dict(risk_day=0, overdue_kv=9), rows)
    assert 'data-field="overdue_kv"' in s and "ЖК Б: больше всего квартир с нарушенным сроком" in s and "7 из 9 кв." in s
    assert "Ранжирование по квартирам с нарушенным сроком" in s and s.index("ЖК Б") < s.index("ЖК А")
    rows3 = [dict(r, overdue=0) for r in rows]
    p3 = [dict(p, overdue_kv=0) for p in projects]
    s3 = _render(p3, dict(risk_day=0, overdue_kv=0), rows3)
    assert 'data-field="remarks"' in s3 and "ЖК А: больше всего открытых замечаний" in s3


def test_headline_consistent_with_numbers_on_screen():
    body = _body(_md(_app(view=UXD.VIEW)))
    key, hero = _lead_key(body)
    big = _num(re.search(r'<b class="v2-exec-risk">([^<]+) ₽/день', hero).group(1))
    total = _num(re.search(r'Дневной риск</span><strong[^>]*>([^<]+) ₽/день', body).group(1))
    share = float(re.search(r'([\d,]+)% портфеля', hero).group(1).replace(",", "."))
    assert abs(share - 100 * big / total) < 0.06
    assert "Дом на Зорге" in hero and "22,5%" in hero
    best = re.search(r'Какая мера даёт наибольший эффект.*?</article>', body, re.S).group(0)
    assert "Бунинские кварталы" in best and "0,67 млн ₽" in best
    for label, amount in (("Было", "527"), ("Вошли в просрочку", "+4"), ("Вышли из просрочки", "−100"), ("Стало", "431")):
        assert f"{label}</span><b>{amount} кв." in body
    for label in ("С записью: <b>47", "Резерв: <b>8", "Риск новой просрочки: <b>17", "401 кв.", "393 кв."):
        assert label in body
    card = _body(_md(_app(ver="2", card=key)))
    card = card[card.index(f'id="card-{key}"'):]
    m = re.search(r'<dt>Нарушен срок передачи, кв\.</dt><dd>([^<]+)</dd>.*?<dt>Расчётная неустойка в день</dt><dd>([^<]+) ₽</dd>', card, re.S)
    assert _num(m.group(1)) == 63 and _num(m.group(2)) == big


def test_v2_keeps_selected_detail_and_corpus_in_one_session():
    at = _app(ver="2", card="bunino", cell="overdue")
    at.query_params.clear()
    at.query_params.update(ver="2", jk="bunino", tab="chess", corpus="6")
    at.run()
    assert not at.exception
    assert 'card=bunino&amp;cell=overdue#card-bunino" data-pf-route>К карточке ЖК' in _md(at)
    at.query_params.clear()
    at.query_params.update(ver="2", card="bunino", cell="overdue")
    at.run()
    assert not at.exception
    assert 'jk=bunino&amp;tab=chess&amp;corpus=6#drill" data-pf-route>Корпуса и квартиры' in _md(at)
    assert "до акта" in _md(at) and "на срез" in _md(at)
    assert "до акта" not in _md(_app(card="bunino", cell="overdue"))


def test_empty_chart_note_and_crumbs_module():
    import plotly.graph_objects as go
    assert V2.fig_empty(go.Figure()) and V2.fig_empty(go.Figure(go.Bar(x=[], y=[])))
    assert not V2.fig_empty(go.Figure(go.Bar(x=[1], y=[2])))
    f = go.Figure(); f.add_shape(type="rect", x0=0, x1=1, y0=0, y1=1)
    assert not V2.fig_empty(f)
    note = V2.empty_html()
    assert "За период нет записей" in note and not BANNED.search(note)
    c = V2.crumbs(_link, "ЖК А", "a", "3", "Квартира 5", remarks=2)
    assert [m for m in ("Портфель", "ЖК А", "Корпус 3", "Квартира 5", "Замечания · 2") if m in c] == ["Портфель", "ЖК А", "Корпус 3", "Квартира 5", "Замечания · 2"]
    assert "jk=a&amp;tab=chess&amp;corpus=3" in c and "уровень 5 из 5" in c
    assert "уровень 2 из 5" in V2.crumbs(_link, "ЖК А", "a")


def test_print_and_touch_css_present():
    css = V2.CSS.replace(" ", "")
    assert "@mediaprint{" in css and "min-height:44px" in css
