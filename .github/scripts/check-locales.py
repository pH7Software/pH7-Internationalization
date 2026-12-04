# Copyright (c) 2026 Pierre-Henry Soria
# Licensed under GPL-3.0-or-later.
"""Check locale regressions between two Git revisions without executing pack PHP."""

import ast
from collections import Counter
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

LANGS = PurePosixPath("_protected/app/langs")
ROUTES = PurePosixPath("_protected/app/configs/routes")
POT = PurePosixPath("global.pot")
PHP, INI, PO, MO = "language.php", "config/config.ini", "LC_MESSAGES/global.po", "LC_MESSAGES/global.mo"
FIELD = re.compile(r'(msgctxt|msgid(?:_plural)?|msgstr(?:\[\d+\])?)\s+(".*")$')
TOKEN = re.compile(r"%(?:[0-9]+|[A-Za-z_][A-Za-z0-9_]*)%")
STALE_MO = "global.mo does not match global.po; regenerate it with msgfmt --check"
INI_CHECK = """
$c = @parse_ini_string(stream_get_contents(STDIN), true, INI_SCANNER_RAW);
if ($c === false) { echo "Invalid INI\\n"; exit; }
$l = $c['language'] ?? [];
$lang = $l['lang'] ?? '';
if (!preg_match('/^[a-z]{2}(?:-[A-Z]{2})?$/D', $lang) ||
    substr($lang, 0, 2) !== substr($argv[1], 0, 2)) echo "Invalid language code\\n";
if (!in_array($l['dir'] ?? '', ['ltr', 'rtl'], true)) echo "Invalid text direction\\n";
if (!in_array(strtolower($l['charset'] ?? ''), ['utf-8', 'utf8'], true)) echo "Invalid charset\\n";
if (trim($c['language.information']['name'] ?? '') === '') echo "Missing display name\\n";
if (!in_array($c['language.application']['timezone'] ?? '', timezone_identifiers_list(), true)) {
    echo "Invalid application timezone\\n";
}
"""


def run(*args, **kwargs):
    return subprocess.run(args, capture_output=True, **kwargs)


def git(*args):
    return subprocess.check_output(("git", *args))


def read(revision, path):
    result = run("git", "show", f"{revision}:{path}")
    return result.stdout if result.returncode == 0 else None


def po_entries(content):
    entry = {}
    field = None
    for line in content.decode("utf-8").splitlines():
        match = FIELD.fullmatch(line)
        if match:
            field, literal = match.groups()
            if field == "msgctxt" or (field == "msgid" and "msgid" in entry):
                if "msgid" in entry:
                    yield entry
                entry = {}
            entry[field] = ast.literal_eval(literal)
        elif line.startswith('"') and field:
            entry[field] += ast.literal_eval(line)
        else:
            field = None
    if "msgid" in entry:
        yield entry


def message_key(entry):
    return entry.get("msgctxt", ""), entry["msgid"]


def compiled_entries(path):
    result = run("msgunfmt", "--no-wrap", str(path))
    if result.returncode:
        raise ValueError("Invalid compiled Gettext catalog")
    entries = list(po_entries(result.stdout))
    for entry in entries:
        if not entry["msgid"] and "msgctxt" not in entry:
            fields = ("language:", "content-type:", "plural-forms:")
            entry["msgstr"] = sorted(
                line for line in entry["msgstr"].splitlines() if line.lower().startswith(fields)
            )
    return {message_key(entry): entry for entry in entries}


def catalog_issues(po, mo, expected_plurals):
    issues = Counter()
    try:
        entries = list(po_entries(po))
    except (SyntaxError, UnicodeError, ValueError):
        return Counter({"Invalid UTF-8 PO syntax": 1})
    header = next((item.get("msgstr", "") for item in entries if item["msgid"] == ""), "")
    if not re.search(r"^Content-Type:.*charset=UTF-8\b", header, re.MULTILINE | re.IGNORECASE):
        issues["Catalog must declare UTF-8"] += 1
    for entry in entries:
        key = message_key(entry)
        if key in expected_plurals and entry.get("msgid_plural") != expected_plurals[key]:
            issues[f"Missing or changed plural source for {key!r}"] += 1
        for field, translation in entry.items():
            if not field.startswith("msgstr") or not translation or not entry["msgid"]:
                continue
            original = entry["msgid"]
            if field not in ("msgstr", "msgstr[0]"):
                original = entry.get("msgid_plural", original)
            if Counter(TOKEN.findall(original)) != Counter(TOKEN.findall(translation)):
                issues[f"Placeholder mismatch in {field} for {key!r}"] += 1
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "global.po").write_bytes(po)
        result = run("msgfmt", "--check", "-o", "expected.mo", "global.po", cwd=root)
        if result.returncode:
            for line in result.stderr.decode("utf-8", errors="replace").splitlines():
                if not re.fullmatch(r"msgfmt: found .* fatal errors?", line):
                    issues[re.sub(r"global\.po:\d+(?::\d+)?:", "global.po:", line)] += 1
        elif mo is not None:
            supplied = root / "global.mo"
            supplied.write_bytes(mo)
            try:
                if compiled_entries(supplied) != compiled_entries(root / "expected.mo"):
                    issues[STALE_MO] += 1
            except (SyntaxError, UnicodeError, ValueError) as error:
                issues[str(error)] += 1
    return issues


def bundle_issues(revision, locale, check_catalog, plurals):
    root = LANGS / locale
    parts = {name: read(revision, root / name) for name in (PHP, INI, PO, MO)}
    if not any(value is not None for value in parts.values()):
        listing = git("ls-tree", "-r", "--name-only", revision, "--", str(root))
        if not listing:
            return Counter()
    issues = Counter(f"Missing {name}" for name, value in parts.items() if value is None)
    if not re.fullmatch(r"[a-z]{2}_[A-Z]{2}", locale) or locale == "en_US":
        issues["Expected an add-on locale directory (xx_YY); en_US ships with pH7Builder"] += 1
    if parts[PHP] is not None and run("php", "-l", input=parts[PHP]).returncode:
        issues["language.php fails PHP lint"] += 1
    if parts[INI] is not None:
        if parts[INI].startswith(b"\xef\xbb\xbf"):
            issues["config.ini starts with a UTF-8 BOM"] += 1
        result = run("php", "-r", INI_CHECK, locale, input=parts[INI])
        result.check_returncode()
        issues.update(result.stdout.decode().splitlines())
    if check_catalog and parts[PO] is not None:
        issues.update(catalog_issues(parts[PO], parts[MO], plurals))
    return issues


def route_issues(revision, path):
    content = read(revision, path)
    if content is None:
        return Counter()
    if path.name == "en.xml":
        return Counter({"The core English routes must stay in pH7Builder": 1})
    try:
        root = ElementTree.fromstring(content)
    except (ElementTree.ParseError, ValueError):
        return Counter({"Invalid route XML": 1})
    if root.tag != "routes" or not root.findall("route"):
        return Counter({"Expected a routes element with route entries": 1})
    return Counter()


def main(base, head):
    base, head = (git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip() for ref in (base, head))
    paths = [PurePosixPath(path.decode()) for path in git(
        "diff", "--name-only", "-z", "--no-renames", base, head, "--", str(LANGS), str(ROUTES)
    ).split(b"\0") if path]
    locales = {}
    for path in paths:
        if path.is_relative_to(LANGS) and len(path.relative_to(LANGS).parts) > 1:
            locale = path.relative_to(LANGS).parts[0]
            catalog_changed = path.relative_to(LANGS / locale).as_posix() in (PO, MO)
            locales[locale] = locales.get(locale, False) or catalog_changed

    # Use the same reference for both revisions so a moving template cannot hide a regression.
    plurals = {
        message_key(entry): entry["msgid_plural"]
        for entry in po_entries(read(base, POT))
        if "msgid_plural" in entry
    } if any(locales.values()) else {}
    failed = False
    for locale, check_catalog in sorted(locales.items()):
        current = bundle_issues(head, locale, check_catalog, plurals)
        previous = bundle_issues(base, locale, check_catalog, plurals)
        # Changes to either catalog artifact must leave the compiled pair in sync.
        previous.pop(STALE_MO, None)
        for issue in (current - previous).elements():
            print(f"{locale}: {issue}")
            failed = True
    for path in paths:
        if path.is_relative_to(ROUTES):
            for issue in (route_issues(head, path) - route_issues(base, path)).elements():
                print(f"{path}: {issue}")
                failed = True
    if not failed:
        print(f"Locale audit passed ({len(locales)} changed locale bundles).")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
