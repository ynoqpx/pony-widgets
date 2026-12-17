"""Build the public catalog and versioned widget downloads for GitHub Pages."""

import argparse
import hashlib
import html
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,7})(?:\.(?:0|[1-9][0-9]{0,7})){2}")
COLOR = re.compile(r"#[a-fA-F0-9]{6}")


def directories(root):
    for entry in sorted(root.iterdir()):
        if entry.name == ".gitkeep" and entry.is_file() and not entry.is_symlink():
            continue
        if entry.is_symlink() or not entry.is_dir():
            raise ValueError(f"Expected a directory: {entry.relative_to(ROOT)}")
        yield entry


def widget_manifest(release, widget_id):
    relative = release.relative_to(ROOT)
    version = release.name
    if not VERSION.fullmatch(version):
        raise ValueError(f"{relative}: expected a version such as 1.0.0")
    manifest = release / "widget.json"
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError(f"{relative}: missing widget.json")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{relative}: widget.json must contain an object")
    if type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1:
        raise ValueError(f"{relative}: expected schemaVersion 1")
    if data.get("id") != widget_id or data.get("version") != version:
        raise ValueError(f"{relative}: ID and version must match their directories")

    for field, limit in (("name", 64), ("description", 320)):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"{relative}: invalid {field}")
    try:
        required = validate_design(data)
    except ValueError as error:
        raise ValueError(f"{relative}: {error}") from error
    engine = data.get("minEngineVersion", 1)
    if type(engine) is not int or engine < required:
        raise ValueError(f"{relative}: minEngineVersion must be at least {required}")
    return data, engine


def validate_design(data):
    style = data.get("style", {})
    if not isinstance(style, dict) or any(
        not isinstance(style[key], str) or not COLOR.fullmatch(style[key])
        for key in ("background", "foreground", "accent") if key in style
    ):
        raise ValueError("style colors must use #RRGGBB")
    surface = data.get("surface", "tile")
    if surface not in ("tile", "app", "panel"):
        raise ValueError("unknown surface")
    total = 0
    required = 1 if surface == "tile" else 2

    def visit(node, depth):
        nonlocal total, required
        total += 1
        if depth > 5 or total > 28 or not isinstance(node, dict):
            raise ValueError("invalid widget tree")
        kind = node.get("type")
        if kind not in ("row", "column", "text", "clock", "date", "battery", "space", "button", "progress"):
            raise ValueError("unknown widget element")
        shade = node.get("color", "foreground")
        if not isinstance(shade, str) or shade not in ("foreground", "accent") and not COLOR.fullmatch(shade):
            raise ValueError("unknown widget color")
        size = node.get("size", 16)
        if type(size) is not int or not 10 <= size <= 42:
            raise ValueError("text size must be between 10 and 42")
        if kind in ("text", "button"):
            value = node.get("text")
            if not isinstance(value, str) or not value.strip() or len(value) > 200:
                raise ValueError("invalid text element")
        if kind == "button":
            required = 2
            if node.get("action") not in ("arch", "files", "store"):
                raise ValueError("unknown button action")
        if kind == "progress":
            required = 2
            value = node.get("value")
            if node.get("source") != "battery" and (type(value) is not int or not 0 <= value <= 100):
                raise ValueError("progress expects value 0–100 or source battery")
        if kind == "space":
            gap = node.get("dp", 6)
            if type(gap) is not int or not 0 <= gap <= 32:
                raise ValueError("space must be between 0 and 32")
        if kind == "clock" and node.get("format", "short") not in ("short", "seconds"):
            raise ValueError("unknown clock format")
        if kind in ("row", "column"):
            children = node.get("children")
            if not isinstance(children, list) or not 1 <= len(children) <= 8:
                raise ValueError("row and column expect one to eight children")
            if node.get("align", "start") not in ("start", "center", "end"):
                raise ValueError("unknown alignment")
            for child in children:
                visit(child, depth + 1)

    visit(data.get("view"), 0)
    return required


def write_release(release, widget_id, output):
    data, engine = widget_manifest(release, widget_id)
    version = release.name
    destination = output / "packages" / widget_id / version
    destination.mkdir(parents=True)
    archive = destination / "widget.zip"
    with zipfile.ZipFile(archive, "w") as package:
        for path in sorted(release.rglob("*")):
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise ValueError(f"Unsupported package entry: {path.relative_to(ROOT)}")
            if path.is_file():
                name = path.relative_to(release).as_posix()
                if "\\" in name or any(part.startswith(".") for part in Path(name).parts):
                    raise ValueError(f"Unsupported package path: {path.relative_to(ROOT)}")
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                package.writestr(entry, path.read_bytes())

    with archive.open("rb") as content:
        digest = hashlib.file_digest(content, "sha256").hexdigest()
    result = {
        "version": version,
        "name": data["name"],
        "description": data["description"],
        "minEngineVersion": engine,
        "package": {
            "path": archive.relative_to(output).as_posix(),
            "sha256": digest,
            "size": archive.stat().st_size,
        },
    }
    preview = release / "preview.png"
    if preview.is_file():
        published_preview = destination / preview.name
        published_preview.write_bytes(preview.read_bytes())
        result["preview"] = published_preview.relative_to(output).as_posix()
    return result


def write_site(output, widgets):
    catalog = {"schemaVersion": 1, "widgets": widgets}
    (output / "index.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    items = "".join(
        "<li>" + html.escape(widget["versions"][0]["name"]) + "</li>" for widget in widgets
    )
    listing = "<ul>" + items + "</ul>" if items else "<p>Каталог пока пуст.</p>"
    (output / "index.html").write_text(
        '<!doctype html>\n<html lang="ru">\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>Pony Widgets</title>\n<main><h1>Pony Widgets</h1>'
        + listing
        + '<p><a href="index.json">Индекс каталога (JSON)</a></p></main>\n</html>\n',
        encoding="utf-8",
    )


def build(output):
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Use a new or empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    widgets = []
    for widget in directories(ROOT / "widgets"):
        if (not ID.fullmatch(widget.name) or len(widget.name) > 48
                or re.fullmatch(r"draft-[a-f0-9]{8}", widget.name)):
            raise ValueError(f"Invalid widget ID: {widget.name}")
        releases = list(directories(widget))
        if not releases:
            raise ValueError(f"No releases for {widget.name}")
        versions = [write_release(release, widget.name, output) for release in releases]
        versions.sort(key=lambda release: tuple(map(int, release["version"].split("."))), reverse=True)
        widgets.append({"id": widget.name, "latestVersion": versions[0]["version"], "versions": versions})

    write_site(output, widgets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
