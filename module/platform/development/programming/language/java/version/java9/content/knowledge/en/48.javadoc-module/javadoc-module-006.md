# External Documentation Links and Link Checking in Modular Javadoc (Java 9+)

Since Java 9, Javadoc understands **modules** in JPMS (Java Platform Module System). Good API documentation should guide readers to types/methods inside the module, JDK or dependency library APIs, external guides, and sections within the generated HTML pages. However, **a successful Javadoc build does not guarantee every link works**: an external URL can return 404, a class may be renamed, an anchor can vanish after a refactor, or the publishing step can break relative paths.

This lesson uses Java 17+ to practice Javadoc for a Java 9+ module, focusing on `{@link}`, `{@linkplain}`, `@see`, `-link`, `-linkoffline`, DocLint, and verifying files, anchors, and HTTP(S) URLs. These APIs and workflows remain applicable in modern JDKs.

## 1. Objectives and Principles

After this lesson, you will know how to:

1. Distinguish **Java element references**, **standard web URLs**, **relative links**, and `#id` **fragments**.
2. Generate documentation for `module-info.java`, `package-info.java`, and public classes.
3. Configure `-link` so Javadoc generates links to an external doc bundle with compatible metadata.
4. Use `-linkoffline` with local metadata when the build environment has no internet access.
5. Use `-Xdoclint:all -Werror` to catch comment and Java reference errors.
6. Scan generated HTML to find broken files/fragments and classify unreachable HTTP links without false positives.
7. Separate **per-PR**, **scheduled**, and **post-deploy** checks.

Do not equate **valid syntax**, **server reachability**, and **correct content/version**. A URL may resolve cleanly and return HTTP `200` yet land on a login page or the wrong API version. Conversely, HTTP `403` in CI may be caused by anti-bot protection rather than a dead link for end users.

## 2. Choosing the Right Link Syntax for Each Target

| Target | Syntax | Effect |
| --- | --- | --- |
| Java type | `{@link java.util.List}` | Javadoc resolves the Java symbol and generates a hyperlink |
| Overloaded method | `{@link #count(java.util.List)}` | Targets the exact signature without manually constructing anchor URLs |
| Inline reference in prose | `{@linkplain java.util.List List interface}` | Links the symbol with a plain-text label |
| "See Also" section | `@see java.util.List` | Block tag referencing a class or API |
| Ordinary website | `<a href="https://...">Guide</a>` | Direct HTML hyperlink |
| Section on the same page | `<a href="#examples">Examples</a>` | Requires an actual `id="examples"` target |
| File inside the doc bundle | `<a href="../guide.html">Guide</a>` | Requires the file at the exact relative location after publishing |

`{@link}` and `{@linkplain}` are **inline tags** used inside sentences. `@see` is a **block tag** placed near the end of a Javadoc comment. When referencing a Java type or member, use symbol references so package or signature changes trigger tool warnings. When linking to an arbitrary website, use HTML `<a href>`. `{@link https://example.com}` is **semantically invalid** because `@link` expects a Java element reference.

Example comment placed in Java code:

```java
/**
 * Uses {@link java.util.List} for entries.
 * Read the {@linkplain java.util.List List interface} documentation.
 *
 * @see java.util.List
 * @see <a href="https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html">
 *      Javadoc tool guide</a>
 */
```

An external link in `@see <a ...>` is still plain HTML. The Javadoc tool **does not check HTTP responses** for that page on its own.

## 3. Creating a Sample Module with External Links

Structure to create:

```text
src/
└── com.example.catalog/
    ├── module-info.java
    └── com/
        └── example/
            └── catalog/
                └── api/
                    ├── package-info.java
                    └── Catalog.java
```

The directory name directly under `src/` matches the module name so `--module-source-path src` can locate the sources.

**`src/com.example.catalog/module-info.java`:**

```java
/**
 * Module providing an example catalog API.
 *
 * <p>Start with {@link com.example.catalog.api.Catalog}.
 */
module com.example.catalog {
    exports com.example.catalog.api;
}
```

**`src/com.example.catalog/com/example/catalog/api/package-info.java`:**

```java
/**
 * Operations for read-only catalog entries.
 *
 * <p>The API is exported by {@code com.example.catalog}.
 */
package com.example.catalog.api;
```

**`src/com.example.catalog/com/example/catalog/api/Catalog.java`:**

```java
package com.example.catalog.api;

import java.util.List;

/**
 * Read-only catalog operations.
 *
 * <p>Entries use {@link java.util.List}; see the
 * {@linkplain java.util.List List interface}.
 *
 * <p>For Javadoc syntax, consult the
 * <a href="https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html">
 * Javadoc tool manual</a>.
 *
 * @see List
 * @see <a href="https://docs.oracle.com/en/java/javase/17/docs/api/">
 *      Java SE 17 API documentation</a>
 */
public final class Catalog {
    private Catalog() {
    }

    /**
     * Counts entries.
     *
     * @param entries entries to count
     * @return the number of entries
     * @throws NullPointerException if {@code entries} is null
     * @see java.util.List#size()
     */
    public static int count(List<String> entries) {
        return entries.size();
    }
}
```

`com.example.catalog` **exports** the API package, while `Catalog` uses `List` from the `java.base` module (read implicitly). No external libraries need to be installed. The URLs in the Javadoc comments are real reference targets; those external pages must be verified by an HTTP link-checking step if the project needs to guarantee they remain live.

### 3.1. Compiling the Module for Java 17

From the directory containing `src/`:

```bash
javac --release 17 --module-source-path src \
  -d build/mods --module com.example.catalog
```

In PowerShell/CMD, use a single line without `\` continuations:

```text
javac --release 17 --module-source-path src -d build/mods --module com.example.catalog
```

`javac` exit code `0` indicates success, with no fixed stdout. Compilation checks module structure and Java source validity; it does not generate Javadoc yet.

### 3.2. Generating Javadoc with Warning Checks

```bash
javadoc --release 17 --module-source-path src \
  --module com.example.catalog -d build/docs \
  -Xdoclint:all -Werror -quiet
```

In PowerShell/CMD:

```text
javadoc --release 17 --module-source-path src --module com.example.catalog -d build/docs -Xdoclint:all -Werror -quiet
```

When successful, part of the HTML layout is:

```text
build/docs/index.html
build/docs/element-list
build/docs/com.example.catalog/module-summary.html
build/docs/com.example.catalog/com/example/catalog/api/package-summary.html
build/docs/com.example.catalog/com/example/catalog/api/Catalog.html
```

These are only representative files; Javadoc also creates index pages, stylesheets, and scripts. Do not delete those other files when publishing.

| Option | Meaning |
| --- | --- |
| `--release 17` | Selects the target API/platform version for generating docs |
| `--module-source-path` | Root of module sources |
| `--module` | Module to document |
| `-d` | Directory where HTML is written |
| `-Xdoclint:all` | Enables Javadoc comment checks |
| `-Werror` | Fails the command on warnings, convenient for CI |
| `-quiet` | Suppresses routine progress logs; **does not suppress warnings or errors** |

Java reference errors from renamed methods, mismatched `@param` tags, or broken HTML comments should be fixed in the source. Do not pass `-Xdoclint:none` to mask all errors just because the pipeline is failing.

## 4. Linking to External Javadoc with `-link`

`-link` is for **documentation bundles generated by Javadoc**, not arbitrary web pages. Its argument must be the **root URL** of the doc bundle containing `element-list` or `package-list`, not a class page URL like `List.html`.

Example pinned to JDK 17:

```bash
javadoc --release 17 --module-source-path src \
  --module com.example.catalog -d build/docs \
  -Xdoclint:all -Werror -quiet \
  -link https://docs.oracle.com/en/java/javase/17/docs/api/
```

Using that metadata and Java symbols, `{@link java.util.List}` can resolve to:

```text
https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html
```

Here `java.base` is the **module name**, and `java.util` is the **package**. This URL structure can differ from pre-module Java documentation; do not construct paths manually based on pre-Java 9 package rules.

You can pass multiple `-link` options when external APIs live across multiple Javadoc bundles. Each root URL must match the exact dependency version in use, expose readable metadata, and actually host the target HTML pages. If library 2.0 removed a method from 1.0, pointing to metadata for the wrong version can produce dead links.

### 4.1. `element-list` and `package-list`

| File | Purpose |
| --- | --- |
| `element-list` | Module/package catalog for modern Javadoc, especially relevant for modules |
| `package-list` | Package catalog in non-modular doc bundles, still supported for linking |

These are **Javadoc-generated** metadata files used to resolve external API links. They do **not** prove that every class page or method anchor still exists on the HTTP server. `-link` confirms it could read the list, but it does not crawl every generated destination URL.

Since Java 9, modular documentation can include a module prefix in URLs. When upgrading the JDK or dependencies, verify both the metadata version and public URL. Root addresses should use HTTPS and explicit versions when the doc bundle is versioned.

### 4.2. Do Not Use `-link` for Websites Without Metadata

For articles, RFCs, guides, Markdown docs, or ordinary websites, use:

```java
/**
 * See the <a href="https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html">
 * official Javadoc guide</a>.
 */
```

`-link` requires a **Javadoc** bundle with metadata; `@see` + HTML can point to any page. Direct URLs should participate in your downstream link-checking pipeline.

## 5. `-linkoffline`: Keep Public Links While Reading Local Metadata

Sometimes CI build machines are not allowed to connect to external Javadoc websites. In that case, use `-linkoffline`:

```text
-linkoffline <PUBLIC_JAVADOC_ROOT> <LOCAL_METADATA_DIRECTORY>
```

The first argument is the root URL **written into the HTML for readers**. The second argument is the **local directory containing `element-list`/`package-list`** that Javadoc reads during the build.

For example, on a networked machine, save the exact metadata once:

```bash
mkdir -p cache/jdk17
curl -fL https://docs.oracle.com/en/java/javase/17/docs/api/element-list \
  -o cache/jdk17/element-list
```

On Windows PowerShell, use `curl.exe` if `curl` is aliased to a cmdlet. Verify the metadata file's origin and store it in a managed cache. When running offline:

```bash
javadoc --release 17 --module-source-path src \
  --module com.example.catalog -d build/docs \
  -Xdoclint:all -Werror -quiet \
  -linkoffline https://docs.oracle.com/en/java/javase/17/docs/api/ cache/jdk17
```

This generates external hyperlinks, **not a local download of external doc pages**. Readers browsing the docs still need network access when clicking HTTPS links. Do not confuse `-linkoffline` with "bundling docs for offline reading." If stale metadata still lists a removed symbol or misses a new one, broken links can result even though the Javadoc build succeeds; pin/cache the matching version and review during API upgrades.

## 6. Relative Paths and Fragments in HTML

Examples of links that may appear in generated HTML:

```html
<a href="../../../../index.html">Index</a>
<a href="Catalog.html#count(java.util.List)">count</a>
<a href="#method-summary">Methods</a>
<a href="https://docs.oracle.com/en/java/javase/17/docs/api/">JDK API</a>
```

- Relative `../` segments resolve **from the HTML file containing the `href`**, not from the directory where the user invoked `javadoc`.
- Fragment `#count(java.util.List)` requires a matching `id` element in the target HTML. Many URLs percent-encode characters, so a checker must decode them.
- URLs starting with `/` are normally website-root-relative; if docs are published under `/docs/api/`, a `/api/` link may point to the wrong location.
- Filename case sensitivity matters on Linux servers even when links appear to work on a Windows filesystem.
- External URLs may redirect, require authentication, rate-limit requests, or be dead. HTTP `200` does not prove the target contains the expected content or version.

Best practice is to check the **generated HTML artifact** and then smoke-test the **published** deployment to catch wrong base paths or missing uploaded files.

## 7. DocLint Is Not an HTTP URL Checker

`-Xdoclint:all` catches many issues in **source Javadoc comments**, such as invalid HTML, unresolvable references, certain malformed Javadoc tags, and accessibility issues. `-Werror` turns warnings into build failures. These checks are necessary, but they have limits.

DocLint **does not**:

- Send HTTP requests to each `<a href="https://...">` URL to detect `404`/`410`.
- Guarantee that every class/method page linked via `-link` exists on the HTTP server.
- Perform a full file-and-fragment integrity check across the **generated HTML output** after doclet templates and assets are emitted.
- Verify whether a page returning `200` is documentation for the right version.
- Verify external URLs after the site is deployed under another domain or subpath.

A Javadoc comment containing `<a href="https://example.invalid/missing">` has valid HTML syntax, yet the link is unreachable. That calls for **post-generation verification**.

Quality workflow:

```text
javac --release 17 → verify source/module correctness
          ↓
javadoc -Xdoclint:all -Werror → verify symbols/comment quality
          ↓
check local hrefs and #ids → verify no broken paths in docs artifact
          ↓
controlled HTTP(S) check → verify external URLs remain reachable
          ↓
publish and smoke-test live URLs → verify base path and uploaded assets
```

## 8. A Small Tool to Check Links and Anchors After Generating Javadoc

To see how output verification works, use the Python 3.9+ standard-library script below. It scans all `.html` files in `build/docs`, collects `a[href]` and `id` values, resolves relative paths, and validates local files and fragments. The optional `--external` flag samples a **bounded subset** of HTTP(S) URLs.

This is a helper script for the Java lesson and requires no third-party Python packages. Create **`check_javadoc_links.py`** in the directory containing `src/`:

```python
#!/usr/bin/env python3
"""Check local Javadoc links and optionally sample external HTTP URLs."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a":
            if values.get("name"):
                self.ids.add(values["name"])
            if values.get("href"):
                self.hrefs.append(values["href"])


def inspect(root, check_external=False, max_external=20):
    root = root.resolve()
    pages = sorted(root.rglob("*.html"))
    if not pages:
        return ["No generated HTML pages found"], [], 0

    index = {}
    for page in pages:
        parser = Page()
        parser.feed(page.read_text(encoding="utf-8"))
        parser.close()
        index[page.resolve()] = parser

    failures = []
    warnings = []
    remote = set()
    checked = 0

    for source, page in index.items():
        for href in page.hrefs:
            url = urlsplit(href)
            if url.scheme in ("https", "http") or href.startswith("//"):
                remote.add(("https:" + href) if href.startswith("//") else href)
                continue
            if url.scheme or url.netloc:
                # mailto:, tel:, javascript: etc. are not local files.
                continue

            relative = unquote(url.path)
            if relative.startswith("/"):
                failures.append(f"{source}: root-relative link: {href}")
                continue

            target = ((source.parent / relative) if relative else source).resolve()
            if target.is_dir():
                target = target / "index.html"
            if not target.is_relative_to(root):
                failures.append(f"{source}: link leaves docs root: {href}")
                continue
            if not target.is_file():
                failures.append(f"{source}: missing file: {href}")
                continue

            checked += 1
            if url.fragment and target.suffix.lower() == ".html":
                ids = index.get(target)
                if ids is None or unquote(url.fragment) not in ids.ids:
                    failures.append(f"{source}: missing anchor: {href}")

    if check_external:
        urls = sorted(remote)
        if len(urls) > max_external:
            warnings.append(f"Only first {max_external} of {len(urls)} remote URLs sampled")
        for link in urls[:max_external]:
            address = link.split("#", 1)[0]
            try:
                req = Request(address, headers={"User-Agent": "JavadocLinkCheck/1.0"})
                with urlopen(req, timeout=8) as response:
                    response.read(1)
            except HTTPError as exc:
                if exc.code in (404, 410):
                    failures.append(f"Remote URL gone ({exc.code}): {link}")
                else:
                    warnings.append(f"Remote URL unverified ({exc.code}): {link}")
            except (URLError, TimeoutError, OSError) as exc:
                warnings.append(f"Remote URL unverified ({type(exc).__name__}): {link}")
    elif remote:
        warnings.append(f"{len(remote)} remote URLs not checked; use --external")

    return failures, warnings, checked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("docs", type=Path)
    parser.add_argument("--external", action="store_true")
    parser.add_argument("--max-external", type=int, default=20)
    args = parser.parse_args()
    if args.max_external < 0:
        parser.error("--max-external must be >= 0")

    failures, warnings, checked = inspect(
        args.docs, args.external, args.max_external)
    for item in warnings:
        print("WARN:", item)
    for item in failures:
        print("BROKEN:", item)

    if failures:
        raise SystemExit(1)
    print(f"PASS: {checked} local links and anchors")


if __name__ == "__main__":
    main()
```

After generating docs:

```bash
python check_javadoc_links.py build/docs
```

When no file or anchor errors exist, the final line of stdout looks like:

```text
PASS: <N> local links and anchors
```

`<N>` is counted **at runtime**; it depends on Javadoc/JDK and should not be hardcoded in tests. If an HTML file is missing, a target file does not exist, or a fragment is invalid, the script prints `BROKEN: ...` and exits with code `1`.

To check the first batch of HTTP(S) URLs with a timeout:

```bash
python check_javadoc_links.py build/docs --external --max-external 20
```

The script deliberately **avoids** unbounded internet crawling. For remote links, `404`/`410` indicates a dead link, whereas `403`/`429`/timeouts/network errors are reported as **unverified**, requiring retry or manual inspection. This mode does not validate remote fragments and only inspects `<a href>`, not links inside CSS, JavaScript, or server-rendered content.

Larger projects should use a dedicated link checker supporting retries/backoff, concurrency limits, caching, and domain/exclusion configuration. Do not make every PR dependent on network availability across dozens of external hosts.

### 8.1. Verifying That the Checker Actually Catches Broken Links

Practice on a **copy** of `build/docs`:

1. Temporarily move a linked file, such as `Catalog.html`.
2. Run `python check_javadoc_links.py <copied-docs-dir>`.
3. Verify the `BROKEN: ... missing file` message and exit code `1`.
4. Restore the file; change an `href` fragment to `#khong-ton-tai` and re-run to observe `missing anchor`.

Intentional link-breaking edits are only for testing the fixture; never leave patched output files as-is. When real errors are found, fix the source Javadoc or publishing step and regenerate.

## 9. CI Policy and Post-Deploy Verification

A typical pipeline:

```bash
javac --release 17 --module-source-path src \
  -d build/mods --module com.example.catalog

javadoc --release 17 --module-source-path src \
  --module com.example.catalog -d build/docs \
  -Xdoclint:all -Werror -quiet

python check_javadoc_links.py build/docs
```

In Bash you can enable `set -e` to halt on failure; in PowerShell/CMD check exit codes after each step. Use `-linkoffline` in pipelines that forbid outbound access to external docs. External HTTP(S) checks can be moved to a scheduled job or pre-release check so PRs do not hang on rate limits.

| Stage | Check | Expected Outcome |
| --- | --- | --- |
| Every PR | `javac`, Javadoc DocLint, local links/anchors | Fails if source or docs artifact is broken |
| Scheduled | External HTTP(S) with timeout/retry/throttle | Reports `404`/`410` links and unverified URLs |
| Dependency/JDK upgrade | Docs root URLs and `element-list`/`package-list` match version | Cross-links point to the corresponding API version |
| Pre-release | Review critical links and redirects | Documentation points to the authoritative versions |
| Post-deploy | Check live site URLs, base path, case sensitivity, uploaded assets | Links work in the reader's environment |

Do not hardcode exact HTML file or anchor counts because Javadoc layout can change across versions. Assert useful invariants instead: **API compiles, Javadoc is warning-free, no missing files/fragments, and public URLs match the target version**.

## 10. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Using `{@link https://...}` | `@link` is only for Java symbols | Use `<a href>` |
| `-link` pointing to `List.html` | Input is not a Javadoc root | Point to the directory containing metadata |
| Metadata present yet class returns HTTP 404 | Version mismatch or missing file on website | Pin matching version and verify live URLs |
| `-linkoffline` missing an argument | Missing local metadata directory | Pass both public root and local dir |
| DocLint passes yet website URL returns 404 | DocLint does not make HTTP checks | Add external link checking after generation |
| Disabling DocLint to avoid warnings | Masks easily fixable source errors | Keep `-Xdoclint:all -Werror` and fix the docs |
| Paths work on Windows, break on Linux | Case sensitivity or base path mismatch | Test against target hosting/artifact environment |
| Method link has wrong fragment | Signature/anchor changed | Use symbol links instead of hand-crafted URLs |
| HTTP 403/429 in CI | Rate limit, anti-bot, or auth | Classify as unverified, apply retry/backoff |
| Generated file missing on site | Publish pipeline omitted assets | Verify after deployment |
| Anchors not checked | Page returns 200 even though target section was removed | Scan `#id` anchors and smoke-test key remote targets |

## 11. Pre-Publish Checklist

- [ ] Sources include `module-info.java` and `exports` the right API packages.
- [ ] `javac --release` and `javadoc --release` match the supported Java version.
- [ ] Java symbols use `{@link}`/`{@linkplain}`/`@see`; web URLs use `<a href>`.
- [ ] External `-link` points to the right Javadoc root and version containing `element-list`/`package-list`.
- [ ] If offline, metadata cache is trustworthy and reviewed on updates.
- [ ] `-Xdoclint:all -Werror` passes cleanly without suppressing warnings globally.
- [ ] Internal links and fragments are verified across all generated HTML.
- [ ] Remote URLs are checked within bounds, distinguishing dead links from transient network errors.
- [ ] Relative paths, case sensitivity, base paths, and uploaded assets are verified on the published site.
- [ ] Critical links are reviewed when upgrading dependencies/JDKs or changing hosting.

## References

- [Javadoc Command, Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html) — `-link`, `-linkoffline`, module options, DocLint.
- [Documentation Comment Specification, Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/specs/javadoc/doc-comment-spec.html) — `{@link}`, `{@linkplain}`, `@see`.
- [Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/) — JDK modular documentation set.
- [OpenJDK JEP 261](https://openjdk.org/jeps/261) — Java Platform Module System.
- [Javadoc Manual, Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javadoc.html) — capabilities and limits of DocLint.

**Remember:** `javadoc` builds API links from symbols and metadata; DocLint validates source comments; post-generation HTML and HTTP checks ensure links actually work. When releasing a Java module, ensure **the right API version, the right doc roots, and the complete published artifact**.
