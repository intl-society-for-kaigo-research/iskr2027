import re
import shutil
import subprocess
from pathlib import Path

import jaconv
from sudachipy import dictionary, tokenizer

ROOT = Path(__file__).resolve().parent.parent
SRC_JA = ROOT / "src" / "ja"
SRC_EN = ROOT / "src" / "en"
BUILD_JA = ROOT / "build" / "ja"
BUILD_EN = ROOT / "build" / "en"
OUT_DIR = ROOT / "_site"

PAGES = ["index.qmd", "about.qmd", "programme.qmd"]
KANJI_RE = re.compile(r"[\u4E00-\u9FFF]")

sudachi_tokenizer = dictionary.Dictionary().create()
sudachi_mode = tokenizer.Tokenizer.SplitMode.C


def add_ruby_to_line(line: str) -> str:
    tokens = sudachi_tokenizer.tokenize(line, sudachi_mode)
    out = []
    for tok in tokens:
        surface = tok.surface()
        if KANJI_RE.search(surface):
            reading_hira = jaconv.kata2hira(tok.reading_form())
            if reading_hira and surface != reading_hira:
                out.append(f"<ruby>{surface}<rt>{reading_hira}</rt></ruby>")
            else:
                out.append(surface)
        else:
            out.append(surface)
    return "".join(out)


def add_ruby_to_qmd(qmd_text: str) -> str:
    fm_match = re.match(r"\A(---\s*\n.*?\n---\s*\n?)(.*)\Z", qmd_text, flags=re.DOTALL)
    if fm_match:
        frontmatter, body = fm_match.group(1), fm_match.group(2)
    else:
        frontmatter, body = "", qmd_text

    protected = []

    def protect(match):
        protected.append(match.group(0))
        return f"@@PROTECT{len(protected) - 1}@@"

    body = re.sub(r"```.*?```", protect, body, flags=re.DOTALL)
    body = re.sub(r"`[^`\n]+`", protect, body)
    body = re.sub(r"\$\$.*?\$\$", protect, body, flags=re.DOTALL)
    body = re.sub(r"\$[^$\n]+\$", protect, body)
    body = re.sub(r"<[^>]+>", protect, body)

    ruby_lines = []
    for line in body.splitlines(keepends=True):
        parts = re.split(r"(@@PROTECT\d+@@)", line)
        for i, part in enumerate(parts):
            if not re.fullmatch(r"@@PROTECT\d+@@", part):
                parts[i] = add_ruby_to_line(part)
        ruby_lines.append("".join(parts))

    ruby_body = "".join(ruby_lines)
    for idx, block in enumerate(protected):
        ruby_body = ruby_body.replace(f"@@PROTECT{idx}@@", block)

    return frontmatter + ruby_body


def prepare_quarto_yml(yml_text: str, lang: str, switch_href: str, switch_label: str) -> str:
    switch_entry = (
        f"    right:\n"
        f"      - text: \"{switch_label}\"\n"
        f"        href: \"{switch_href}\"\n"
    )
    if "format:" in yml_text:
        yml_text = yml_text.replace("format:", f"lang: {lang}\n\nformat:", 1)
    else:
        yml_text = f"lang: {lang}\n\n{yml_text}"

    if "  navbar:" in yml_text:
        return yml_text.replace("  navbar:\n", f"  navbar:\n{switch_entry}", 1)
    return yml_text


def main():
    for d in [BUILD_JA, BUILD_EN, OUT_DIR]:
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    ja_yml = (SRC_JA / "_quarto.yml").read_text(encoding="utf-8")
    en_yml = (SRC_EN / "_quarto.yml").read_text(encoding="utf-8")
    (BUILD_JA / "_quarto.yml").write_text(
        prepare_quarto_yml(ja_yml, "ja", "../en/index.html", "English"),
        encoding="utf-8",
    )
    (BUILD_EN / "_quarto.yml").write_text(
        prepare_quarto_yml(en_yml, "en", "../ja/index.html", "日本語"),
        encoding="utf-8",
    )

    for page in PAGES:
        ja_text = (SRC_JA / page).read_text(encoding="utf-8")
        (BUILD_JA / page).write_text(add_ruby_to_qmd(ja_text), encoding="utf-8")
        shutil.copy2(SRC_EN / page, BUILD_EN / page)

    subprocess.run(
        ["quarto", "render", str(BUILD_JA), "--output-dir", str(OUT_DIR / "ja")],
        check=True,
    )
    subprocess.run(
        ["quarto", "render", str(BUILD_EN), "--output-dir", str(OUT_DIR / "en")],
        check=True,
    )

    redirect_script = (ROOT / "scripts" / "lang_redirect.html").read_text(encoding="utf-8")
    root_index = (
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>ISKR 2027</title>"
        f"{redirect_script}</head><body></body></html>\n"
    )
    (OUT_DIR / "index.html").write_text(root_index, encoding="utf-8")


if __name__ == "__main__":
    main()
