# -*- coding: utf-8 -*-
"""Build the final DOCX report from the Markdown source."""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
SRC = BASE / "结题报告_正文.md"
OUT = BASE / "镁电池电解液轨道能级预测_结题研究报告_含图版.docx"

BODY_FONT_EA = "宋体"
HEAD_FONT_EA = "黑体"
LATIN = "Times New Roman"


def set_run_font(run, size=12, bold=False, ea=BODY_FONT_EA, latin=LATIN, color=(0, 0, 0)):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = latin
    run.font.color.rgb = RGBColor(*color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:eastAsia"), ea)


def add_rich(paragraph, text, size=12, ea=BODY_FONT_EA):
    """Render **bold** spans inside a paragraph."""
    for part in re.split(r"(\*\*.*?\*\*)", text):
        if not part:
            continue
        bold = len(part) > 4 and part.startswith("**") and part.endswith("**")
        run = paragraph.add_run(part[2:-2] if bold else part)
        set_run_font(run, size=size, bold=bold, ea=ea)


def add_heading(doc, text, level, page_break=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.keep_with_next = True
    if page_break:
        pf.page_break_before = True
    if level == 1:
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(18)
        pf.space_after = Pt(10)
        pf.line_spacing = 1.3
        size = 16
    elif level == 2:
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(12)
        pf.space_after = Pt(6)
        pf.line_spacing = 1.25
        size = 14
    else:
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(9)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.25
        size = 12
    run = p.add_run(text)
    set_run_font(run, size=size, bold=True, ea=HEAD_FONT_EA)
    # outline level for the navigation pane / TOC
    pPr = p._p.get_or_add_pPr()
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), str(level - 1))
    pPr.append(outline)
    return p


def add_body(doc, text, size=12, indent=True, spacing=1.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(size * 2) if indent else Pt(0)
    pf.line_spacing = spacing
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_rich(p, text, size=size)
    return p


def add_caption(doc, text, keep=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.space_before = Pt(4)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.0
    pf.keep_with_next = keep
    add_rich(p, text, size=10.5, ea=HEAD_FONT_EA)


FIGURES = {
    "图 3-1": ("_report_figs/fig3_1_correlation.png", 14.5),
    "图 4-1": ("_report_figs/fig4_1_lumo_parity.png", 11.5),
    "图 4-2": ("_report_figs/fig4_2_homo_parity.png", 11.5),
    "图 5-1": ("_report_figs/fig5_1_importance.png", 15.0),
}


def add_figure(doc, rel_path, width_cm):
    path = BASE / rel_path
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(8)
    pf.space_after = Pt(2)
    pf.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))


def add_equation(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.space_before = Pt(8)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.2
    run = p.add_run(text)
    size = 9 if len(text) > 80 else 11
    set_run_font(run, size=size, ea=BODY_FONT_EA, latin="Cambria Math")


def add_keywords(doc, text, size=11):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(6)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.4
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_rich(p, text, size=size)


def add_reference(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.74)
    pf.first_line_indent = Cm(-0.74)
    pf.line_spacing = 1.25
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_rich(p, text, size=10.5)


def _display_width(text):
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def _table_widths(header):
    n = len(header)
    if header[0] == "目标" and n == 6:
        if len(header) > 1 and header[1] == "模型":
            return [2.2, 3.6, 1.8, 2.2, 2.2, 3.0]
        return [2.2, 2.4, 2.2, 2.4, 2.2, 3.6]
    presets = {
        ("步骤", 4): [2.6, 6.4, 2.4, 3.6],
        ("维度", 4): [2.4, 1.8, 2.4, 8.4],
        ("模型", 3): [4.6, 5.2, 5.2],
        ("Double", 6): [1.8, 1.8, 2.0, 3.2, 3.2, 3.0],
        ("排名", 7): [1.2, 2.8, 2.2, 2.2, 1.8, 2.2, 2.6],
    }
    widths = presets.get((header[0], n))
    if widths and abs(sum(widths) - 15.0) < 0.01:
        return widths
    weights = [max(_display_width(h), 6) for h in header]
    total = sum(weights)
    raw = [15.0 * w / total for w in weights]
    raw = [max(w, 1.8) for w in raw]
    scale = 15.0 / sum(raw)
    return [w * scale for w in raw]


def _set_three_line(table):
    tblPr = table._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge, sz in (("top", 12), ("bottom", 12), ("left", 0),
                     ("right", 0), ("insideH", 0), ("insideV", 0)):
        e = OxmlElement("w:" + edge)
        if sz:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(sz))
        else:
            e.set(qn("w:val"), "none")
            e.set(qn("w:sz"), "0")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "000000")
        borders.append(e)
    tblPr.insert_element_before(
        borders, "w:shd", "w:tblLayout", "w:tblCellMar",
        "w:tblLook", "w:tblCaption", "w:tblDescription",
    )
    for cell in table.rows[0].cells:
        tcPr = cell._tc.get_or_add_tcPr()
        tcBorders = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "0")
        bottom.set(qn("w:color"), "000000")
        tcBorders.append(bottom)
        tcPr.insert_element_before(
            tcBorders, "w:shd", "w:noWrap", "w:tcMar",
            "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark",
        )


def _cell_text(cell, text, bold=False, size=9, align=WD_ALIGN_PARAGRAPH.CENTER,
               ea=BODY_FONT_EA):
    cell.text = ""
    p = cell.paragraphs[0]
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(1)
    pf.space_after = Pt(1)
    p.alignment = align
    add_rich(p, text, size=size, ea=ea)
    tcPr = cell._tc.get_or_add_tcPr()
    vAlign = OxmlElement("w:vAlign")
    vAlign.set(qn("w:val"), "center")
    tcPr.append(vAlign)


def add_table(doc, rows):
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    body = []
    for line in rows[1:]:
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        body.append(cells[:len(header)])

    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i, h in enumerate(header):
        _cell_text(table.rows[0].cells[i], h, bold=True, ea=HEAD_FONT_EA)

    for row in body:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.LEFT if (len(value) > 18 and i > 0) else WD_ALIGN_PARAGRAPH.CENTER
            _cell_text(cells[i], value, align=align)

    widths = _table_widths(header)
    for i, w in enumerate(widths):
        table.columns[i].width = Cm(w)
        for cell in table.columns[i].cells:
            cell.width = Cm(w)

    _set_three_line(table)

    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for row in table.rows[1:]:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    # small blank paragraph after the table
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0


def add_page_number(paragraph):
    run = paragraph.add_run()
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    set_run_font(run, size=9, ea=BODY_FONT_EA)


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(3.0)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.5)
    sec.different_first_page_header_footer = True
    # cover page is page 0; the first body page then displays "1"
    sectPr = sec._sectPr
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:start"), "0")
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pgNumType)
    else:
        sectPr.append(pgNumType)

    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal.font.size = Pt(12)
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), LATIN)
    rFonts.set(qn("w:hAnsi"), LATIN)
    rFonts.set(qn("w:eastAsia"), BODY_FONT_EA)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)

    footer_p = sec.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer_p)

    # ---------------------------------------------------------------- cover
    for _ in range(5):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(26)
    r = p.add_run("大学生创新创业训练计划结题研究报告")
    set_run_font(r, size=15, bold=False, ea=HEAD_FONT_EA)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.6
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("基于第一性原理计算与机器学习的")
    set_run_font(r, size=21, bold=True, ea=HEAD_FONT_EA)
    r.add_break()
    r2 = p.add_run("镁电池电解液轨道能级预测及筛选")
    set_run_font(r2, size=21, bold=True, ea=HEAD_FONT_EA)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(90)
    r = p.add_run("——从 185 个 DFT 样本到可部署的 Web 初筛工具")
    set_run_font(r, size=12, ea=HEAD_FONT_EA, color=(80, 80, 80))

    for label in (
        "项目名称：基于第一性原理计算与机器学习的镁电池电解液轨道能级预测及筛选",
        "研究内容：Gaussian DFT 数据构建 · 机器学习建模 · 机理解释 · 平台开发",
        "完成时间：2026 年 12 月",
    ):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(8)
        r = p.add_run(label)
        set_run_font(r, size=11, ea=BODY_FONT_EA)

    # ---------------------------------------------------------------- body
    lines = SRC.read_text(encoding="utf-8").splitlines()
    i = 0
    in_refs = False
    abstract_mode = False
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue

        if line.startswith("# ") and i == 0:
            i += 1
            continue

        if line.startswith("#### "):
            add_heading(doc, line[5:].strip(), 3)
            i += 1
            continue

        if line.startswith("### "):
            add_heading(doc, line[4:].strip(), 2)
            i += 1
            continue

        if line.startswith("## "):
            text = line[3:].strip()
            abstract_mode = (text == "摘要")
            need_break = (
                text == "摘要"
                or bool(re.match(r"^第[一二三四五六七]章", text))
                or text == "参考文献"
                or text.startswith("附")
            )
            if text == "参考文献":
                in_refs = True
            elif text.startswith("附"):
                in_refs = False
            add_heading(doc, text, 1, page_break=need_break)
            i += 1
            continue

        if line.startswith("$$") and line.endswith("$$") and len(line) > 4:
            add_equation(doc, line[2:-2].strip())
            i += 1
            continue

        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            add_table(doc, rows)
            continue

        if line.startswith("【此处插入图"):
            for key, (rel_path, width_cm) in FIGURES.items():
                if key in line:
                    add_figure(doc, rel_path, width_cm)
                    break
            i += 1
            continue

        if line.startswith("**表") or line.startswith("**图"):
            add_caption(doc, line, keep=line.startswith("**表"))
            i += 1
            continue

        if line.startswith("**关键词**"):
            add_keywords(doc, line)
            i += 1
            continue

        if in_refs:
            add_reference(doc, line)
        elif abstract_mode:
            add_body(doc, line, size=11, spacing=1.4)
        else:
            add_body(doc, line)
        i += 1

    doc.core_properties.title = "基于第一性原理计算与机器学习的镁电池电解液轨道能级预测及筛选"
    doc.core_properties.subject = "大学生创新创业训练计划结题研究报告"
    doc.core_properties.author = "大创项目组"
    doc.core_properties.keywords = "镁电池; 电解液; 第一性原理; 机器学习; HOMO/LUMO"
    doc.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    build()
