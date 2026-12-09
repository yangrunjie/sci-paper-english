"""从用户保存的论文 HTML 重建可检索语料，复用 Codex 自带的 lxml 环境。"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from lxml import html


PAPERS = {
    "10.1016/j.ijmecsci.2026.111630": (
        "zhu-2026-rail-sh", "钢轨类 SH0 模态、色散、波结构、轨腰、轨底、网格收敛"
    ),
    "10.1016/j.ijmecsci.2025.109952": (
        "zhu-2025-direction-tunable", "Rayleigh 波、可调方向、单向激励、压电换能器、钢轨应力"
    ),
    "10.1016/j.ultras.2021.106355": (
        "miao-li-2021-sh-review", "SH 波综述、磁致伸缩、压电、周向波、扭转波、换能机理"
    ),
    "10.1016/j.ultras.2018.04.010": (
        "miao-2018-dual-d24", "双向 SH 波、d24 面剪切、双压电片、辐射方向图"
    ),
    "10.1088/1361-665x/ab4ab3": (
        "miao-2019-apparent-d36", "表观 d36、压电复合材料、本征应变、SH 波场、辐射方向图"
    ),
    "10.1016/j.measurement.2026.123408": (
        "qu-2026-uniaxial-stress", "声弹性、SV 波、单轴应力、应力方向、免标定、不确定度"
    ),
    "10.1016/j.ndteint.2025.103427": (
        "wang-2025-pulse-compression", "Rayleigh 波 EMAT、脉冲压缩、PWM、时间反演、匹配滤波"
    ),
    "10.1016/j.ijmecsci.2025.110814": (
        "yang-2025-direction-enhanced", "方向增强、SH0、周期永磁体、线性调频、脉冲压缩"
    ),
    "10.1016/j.ultras.2024.107493": (
        "yang-2025-meander-line", "蛇形线圈 EMAT、传递函数、系统模型、时空域、频率波数域"
    ),
}

BLOCK_TAGS = {
    "div", "section", "p", "figure", "figcaption", "table", "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "dl", "dt", "dd", "blockquote",
}
SKIP_TAGS = {"script", "style", "noscript", "svg", "button", "nav", "img"}
SKIP_CLASSES = {
    "ReferenceLinks", "figure-links", "download-links", "zoom-tools",
    "buttons", "screen-reader-only",
}


def classes(node):
    return set(node.get("class", "").split())


def normalize(text):
    return re.sub(r"\s+", " ", text.replace("\u00ad", "")).strip()


def is_utility(node):
    return normalize(node.text_content()) in {
        "Download figure:", "Zoom In", "Zoom Out", "Reset image size",
    }


def metadata(doc, name):
    return doc.xpath("//meta[@name=$name]/@content", name=name)


def outermost(nodes):
    selected = set(nodes)
    return [node for node in nodes if not any(p in selected for p in node.iterancestors())]


class ArticleRenderer:
    def __init__(self):
        self.blocks = []
        self.paragraphs = []
        self.math = []
        self.math_ids = {}
        self.emitted = set()
        self.section = ""

    def anchor(self, node):
        for parent in [node, *node.iterancestors()]:
            if parent.get("id"):
                return parent.get("id")
        return ""

    def math_marker(self, node):
        if node in self.math_ids:
            return self.math_ids[node]
        marker = f"M{len(self.math) + 1:04d}"
        self.math_ids[node] = marker
        self.math.append({
            "id": marker,
            "source_anchor": self.anchor(node),
            "linear_text": normalize(node.text_content()),
        })
        return marker

    def inline(self, node):
        if not isinstance(node.tag, str) or node.tag in SKIP_TAGS:
            return ""
        node_classes = classes(node)
        if node_classes & SKIP_CLASSES or is_utility(node):
            return ""
        if node.tag in {"math", "mjx-container"} or "math" in node_classes:
            return f"⟦{self.math_marker(node)}⟧"
        pieces = [node.text or ""]
        for child in node:
            pieces.append(self.inline(child))
            pieces.append(child.tail or "")
        value = "".join(pieces)
        if node.tag in {"sub", "sup"}:
            return f"<{node.tag}>{value}</{node.tag}>"
        if node.tag == "br":
            return " "
        if node.tag in BLOCK_TAGS:
            return " " + value + " "
        return value

    def emit(self, node, value, kind="paragraph"):
        text = normalize(value)
        if not text:
            return
        identifier = f"P{len(self.paragraphs) + 1:04d}"
        self.emitted.add(node)
        self.paragraphs.append({
            "id": identifier,
            "kind": kind,
            "section": self.section,
            "source_anchor": self.anchor(node),
            "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        })
        self.blocks.append(f'<a id="{identifier.lower()}"></a>\n\n{text}')

    def render(self, node):
        if not isinstance(node.tag, str) or node.tag in SKIP_TAGS:
            return
        node_classes = classes(node)
        if node_classes & SKIP_CLASSES or is_utility(node):
            return
        if "keywords-section" in node_classes:
            self.blocks.append("## Keywords")
            self.section = "Keywords"
            keywords = node.xpath(".//*[contains(concat(' ',normalize-space(@class),' '),' keyword ')]")
            self.emit(node, ", ".join(normalize(self.inline(k)) for k in outermost(keywords)))
            return
        if re.fullmatch(r"h[1-6]", node.tag):
            self.section = normalize(node.text_content())
            level = max(2, int(node.tag[1]))
            self.blocks.append(f"{'#' * level} {self.section}")
            return
        if "formula" in node_classes or "display-eqn" in node_classes:
            marker = self.math_marker(node)
            self.emit(node, f"⟦{marker}，独立公式，排版及上下标见原始 HTML⟧", "equation")
            return
        if node.tag == "table":
            self.emitted.add(node)
            rows = []
            for row in node.xpath(".//tr"):
                cells = [normalize(self.inline(cell)) for cell in row.xpath("./th|./td")]
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                self.blocks.append("表格按原单元格顺序记录，合并单元格及布局回查原始 HTML。\n\n```text\n" + "\n".join(rows) + "\n```")
            return
        if node.tag == "figure" or "figure" in node_classes:
            captions = outermost(node.xpath(
                ".//figcaption|.//p|.//*[contains(concat(' ', normalize-space(@class), ' '), ' caption ')]"
            ))
            for caption in captions:
                self.emit(caption, self.inline(caption), "caption")
            return
        if node.tag == "li":
            self.emit(node, "- " + normalize(self.inline(node)).lstrip("• "), "list-item")
            return
        is_paragraph = node.tag == "p" or re.fullmatch(r"(?:para|spara|p)\d+", node.get("id", ""))
        if is_paragraph:
            self.emit(node, self.inline(node))
            return
        if not any(child.tag in BLOCK_TAGS for child in node if isinstance(child.tag, str)):
            self.emit(node, self.inline(node))
            return
        for child in node:
            self.render(child)


def article_roots(doc, is_iop):
    if is_iop:
        roots = doc.xpath(
            "//div[contains(concat(' ',normalize-space(@class),' '),' article-abstract ')]|"
            "//div[contains(concat(' ',normalize-space(@class),' '),' wd-jnl-art-full-text ')]"
        )
        references = doc.xpath("//*[@id='references-wrapper']")
    else:
        roots = doc.xpath(
            "//div[contains(concat(' ',normalize-space(@class),' '),' abstract ') "
            "and (contains(concat(' ',normalize-space(@class),' '),' author ') "
            "or contains(concat(' ',normalize-space(@class),' '),' author-highlights '))]|"
            "//*[@id='body']|"
            "//*[contains(concat(' ',normalize-space(@class),' '),' keywords-section ')]|"
            "//*[@id='refdata001']"
        )
        references = doc.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' bibliography ')]")
    roots = outermost(roots)
    references = outermost(references)
    return outermost(roots + references), references


def build_article(path):
    source_bytes = path.read_bytes()
    doc = html.fromstring(source_bytes.decode("utf-8-sig"))
    doi_values = metadata(doc, "citation_doi")
    if not doi_values:
        raise ValueError(f"缺少 DOI，无法识别论文 {path.name}")
    doi = doi_values[0]
    slug, topics = PAPERS[doi.lower()]
    title = metadata(doc, "citation_title")[0]
    journal = metadata(doc, "citation_journal_title")[0]
    dates = metadata(doc, "citation_publication_date") or metadata(doc, "citation_online_date")
    urls = doc.xpath("//link[@rel='canonical']/@href")
    url = urls[0] if urls else f"https://doi.org/{doi}"
    is_iop = "10.1088/" in doi
    # 只移除图片下载入口，正文中的图表说明继续保留。
    for node in doc.xpath("//a[starts-with(normalize-space(.),'Download:')]"):
        node.drop_tree()
    roots, references = article_roots(doc, is_iop)
    if not roots:
        raise ValueError(f"未找到正文 {path.name}")
    renderer = ArticleRenderer()
    for root in roots:
        renderer.render(root)
    # 用原始段落节点检查提取覆盖率，避免把网页导航误当作正文。
    expected = []
    headings = []
    for root in roots:
        headings.extend(normalize(h.text_content()) for h in root.xpath(".//h2|.//h3|.//h4"))
        expected.extend(
            node for node in root.iter()
            if node.tag == "p" or re.fullmatch(r"(?:para|spara|p)\d+", node.get("id", ""))
        )
    missed = []
    for node in expected:
        if not normalize(node.text_content()) or is_utility(node):
            continue
        covered = any(parent in renderer.emitted for parent in [node, *node.iterancestors()])
        if not covered:
            missed.append(node.get("id", "p"))
    if missed:
        raise ValueError(f"正文段落未覆盖 {path.name}: {missed[:10]}")
    if not any("conclusion" in heading.lower() for heading in headings):
        raise ValueError(f"未找到结论章节 {path.name}")
    references_present = any(normalize(node.text_content()) for node in references)
    warnings = []
    if not references_present:
        warnings.append("本地网页未保存展开的参考文献列表。")
    source_path = path.resolve().as_posix()
    header = [
        f"# {title}",
        f"期刊 {journal}。出版日期 {dates[0] if dates else '原稿未提供'}。",
        f"[出版社原文]({url}) · [DOI](https://doi.org/{doi}) · [用户保存的 HTML](<{source_path}>)",
        f"检索主题包括{topics}。",
        "以下为用户提供的本地网页提取文本，保留原文表达。段落锚点可用于引用定位。数学片段以 M 编号标记，末尾保留线性检索文本及原网页位置，公式结构和上下标以 HTML 为准。",
    ]
    header.extend(warnings)
    output = "\n\n".join(header + renderer.blocks)
    if renderer.math:
        output += "\n\n## 数学片段回查\n\n线性文本仅用于检索，分式、矩阵及上下标布局回查原始 HTML。\n"
        for item in renderer.math:
            output += f"\n### {item['id']}\n\n原网页锚点 \u0060{item['source_anchor']}\u0060。\n\n```text\n{item['linear_text']}\n```\n"
    output = "\n".join(line.rstrip() for line in output.splitlines()).rstrip() + "\n"
    record = {
        "id": slug,
        "title": title,
        "doi": doi,
        "journal": journal,
        "publication_date": dates[0] if dates else None,
        "source_url": url,
        "source_file": source_path,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "markdown": f"papers/{slug}.md",
        "markdown_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
        "topics": topics,
        "headings": headings,
        "paragraphs": renderer.paragraphs,
        "math": renderer.math,
        "references_present": references_present,
        "warnings": warnings,
        "paragraph_coverage": {"expected": len(expected), "missed": len(missed)},
    }
    return output, record


def make_index(records):
    lines = [
        "# 本地论文语料索引",
        "语料来自用户提供的九篇本地 HTML。英文原文用于核对术语、搭配及句间关系。先按研究主题选择论文，再检索相关段落及相邻上下文。",
        "原始网页存放于 --source-dir 指定的目录。生成的 Markdown 在 papers/ 下，机器可读的来源、章节及段落定位见 manifest.json。",
        "[专业术语表](terminology.md)记录基于本批论文整理的候选译法和概念边界，中文释义由整理者提供。",
        "数学片段采用 M 标记，源页面文字保持原样。网页原句中的语法、拼写及标点按当前 Skill 规则判断，文章的具体模型假设和实验结论应结合原文语境使用。",
        "| 论文 | 检索主题 | 提取情况 |",
        "|---|---|---|",
    ]
    for record in records:
        status = "正文及结论已提取"
        if not record["references_present"]:
            status += "，参考文献列表未保存在源文件"
        lines.append(f"| [{record['title']}]({record['markdown']}) | {record['topics']} | {status} |")
    lines.extend([
        "",
        "## 检索方法",
        "",
        "在 papers/ 中按英文术语检索，命中后读取所属章节的相邻段落。SH 模态的下标保留为 HTML sub 标签，可用 SH、dispersion、wave structure 等关键词检索。若需要回查，在 manifest.json 找到段落 P 编号对应的 source_anchor，再定位到 source_file 中的相同标识。",
        "",
        "## 维护",
        "",
        "新增本地 HTML 后，用 scripts/build_corpus.py 的 --source-dir 和 --output-dir 参数重建文本及索引。该脚本依赖 lxml，可直接复用 Codex 附带的 Python 环境。新 DOI 的文件先在脚本的 PAPERS 中补充标识和检索主题。重建后校验 Skill，并同步到实际安装目录。",
    ])
    return "\n\n".join(lines[:5]) + "\n\n" + "\n".join(lines[5:]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    inputs = sorted(args.source_dir.glob("*.html"))
    if not inputs:
        raise ValueError("输入文件夹没有 HTML 文件。")
    articles = [build_article(path) for path in inputs]
    records = [record for _, record in articles]
    identifiers = [record["id"] for record in records]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("检测到重复论文，需先确认要使用的版本。")
    # 全部论文解析通过后再落盘，保留原始 HTML。
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "papers").mkdir(exist_ok=True)
    for output, record in articles:
        target = args.output_dir / record["markdown"]
        temporary = target.with_suffix(".md.tmp")
        temporary.write_text(output, encoding="utf-8", newline="\n")
        temporary.replace(target)
    (args.output_dir / "manifest.json").write_text(
        json.dumps({"schema_version": 1, "papers": records}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    (args.output_dir / "index.md").write_text(make_index(records), encoding="utf-8", newline="\n")
    for record in records:
        print(json.dumps({
            "id": record["id"], "paragraphs": len(record["paragraphs"]),
            "math": len(record["math"]), "coverage": record["paragraph_coverage"],
            "references_present": record["references_present"],
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()
