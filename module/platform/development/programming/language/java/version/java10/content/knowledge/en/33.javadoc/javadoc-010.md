# Java 10 — Javadoc: HTML Resources in the `doc-files` Directory

## 1. What Does This Lesson Focus On?

When a Java library requires documentation more detailed than a few paragraphs in a class or method comment — such as **usage guides, diagrams, algorithm explanations, data conventions, processing flows, or long examples** — you can place **additional HTML pages** inside a directory named literally **`doc-files`** beneath the package's source directory.

**Java 10 highlight:** enhancement **JDK-8185985** in JDK 10 added a capability to the **Standard Doclet**: HTML files inside `doc-files` are processed into documentation pages with **headers, footers, and navigation** matching Javadoc API pages, instead of merely being copied verbatim as raw assets. Appropriate **Javadoc comment tags inside the HTML** are also processed.

This capability **still applies in modern JDKs**. According to the **JavaDoc Documentation Comment Specification for JDK 25**:

- Supplementary documentation can reside in `doc-files/*.html` (and `*.md` on newer JDKs supporting Markdown).
- For HTML, the content of the **`<main>`** element — or **`<body>` if `<main>` is absent** — is processed like a traditional Javadoc comment.
- Standalone HTML pages in `doc-files` should start with an **`<h1>`** heading.
- Standard JavaDoc generates the page shell, navigation, and processes appropriate tags.
- Supporting assets such as SVG/PNG/text files can be copied alongside the page per Standard Doclet rules.

**Lesson goal:** create an HTML page `doc-files/guide.html`, link to it from `package-info.java` and class `Widget`, link back to the Java API using `{@link ...}`, copy an SVG into output, and verify the result programmatically after running `javadoc`.

This lesson uses APIs and tools still supported on JDK 17+, verified with **OpenJDK 24.0.2**; modern features like Markdown in `doc-files` are attributed to their proper versions rather than treated as initial Java 10 features.

## 2. When Do You Need a Separate HTML Page?

Javadoc comments on classes/methods should focus on **contracts, behavior, parameters, return values, exceptions, and key constraints**. Trying to cram an entire multi-step guide into a method comment makes the generated docs hard to read and maintain.

`doc-files` fits when you need:

1. A package **user guide**: configuration and multi-step library usage examples.
2. **Architecture guides**: pipelines, data flows, state machines, and sequence diagrams.
3. **File/protocol conventions** with HTML examples, tables, and diagrams.
4. Long **compatibility notes** covering many scenarios with links to related APIs.
5. **Example catalogs** and supporting resources published alongside API docs.
6. **SVG/PNG images** embedded in documentation pages or API comments.
7. **Package-specific guides** without forcing readers onto a separate website.

For example, `Widget.render(String)` Javadoc only needs to state how the method normalizes text, while `doc-files/guide.html` can explain the overall pipeline and link to illustrative examples.

### 2.1. What `doc-files` Does Not Do

- Does not replace `javac` or Java compilation units.
- Does not turn an HTML file into a Java class or method.
- Does not automatically add navigation links to **every** asset unless you place links from reachable documentation.
- Does not automatically bundle HTML into the Java runtime JAR unless the build tool is configured to copy it.
- Is not a dump directory for arbitrary internal data or secrets.
- Does not replace `package-info.java` when only a short package description is needed.
- Does not guarantee that author-written JavaScript or arbitrary HTML is safe.

## 3. Why Must It Be Placed in the Exact `doc-files` Directory?

In a standard source layout:

```text
project/
  src/
    com/
      acme/
        docs/
          package-info.java
          Widget.java
          doc-files/
            guide.html
            fallback.html
            assets/
              flow.svg
```

`doc-files` is a **direct child of the source package directory `com/acme/docs`**. The Standard Doclet scans packages requested for documentation and processes the corresponding `doc-files`.

If the Java package is `com.acme.docs`, the resource belongs at:

```text
<source-root>/com/acme/docs/doc-files/guide.html
```

Do not mistakenly place it at:

```text
<source-root>/com/acme/doc-files/guide.html
```

assuming it belongs to package `com.acme.docs`. `com/acme` is a different location; if there is no corresponding documented package source there, do not assume the tool will discover and copy those resources as intended.

### 3.1. Package-Based, Not Classpath-Based

`javadoc` collects sources and documentation files via options such as `-sourcepath`, `--module-source-path`, or lists of source elements. Placing `guide.html` on the **runtime classpath** does not automatically make it a documentation page.

If using Maven/Gradle, verify the exact source roots used by the **Javadoc task**, not just build resource folders.

### 3.2. Relationship to Output

Running:

```bash
javadoc -d out -sourcepath src com.acme.docs
```

on the layout above produces package output like:

```text
out/
  index.html
  ...
  com/
    acme/
      docs/
        package-summary.html
        Widget.html
        doc-files/
          guide.html
          fallback.html
          assets/
            flow.svg
```

`package-summary.html` and `Widget.html` are generated by the Standard Doclet from Java sources. `guide.html` and `fallback.html` come from `doc-files`, yet their HTML content has been **processed and wrapped into the Javadoc page shell**, rather than copied byte-for-byte on JDKs supporting this feature.

Exact paths and inner HTML formatting of generated pages are **Standard Doclet output**, not a Java SE runtime API; always re-verify output when switching JDKs.

## 4. How Modern Javadoc Processes HTML Files

Per the JDK 25 specification:

- Files ending in **`.html`** are treated as HTML documentation.
- If a **`<main>`** element exists, **the content of `<main>`** is used as the documentation content.
- If `<main>` is absent, the content of **`<body>`** is used.
- That content is processed like a **traditional documentation comment**.
- The JavaDoc Standard Doclet builds the full page with the site's navigation/layout.

Illustration:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Widget Guide</title>
</head>
<body>
<main>
  <h1>Widget usage guide</h1>
  <p>See {@link com.acme.docs.Widget} for its API.</p>
</main>
<footer>Outside the main content</footer>
</body>
</html>
```

On JDKs supporting this mechanism, **content between `<main>` and `</main>`** becomes the document content. Do not expect a custom `<footer>` outside `<main>` to appear verbatim, because Javadoc generates its own footer and navigation.

### 4.1. Using `<main>` to Clarify Content

Benefits of including `<main>`:
- Explicitly marks what constitutes the actual article content;
- Prevents custom footers/navs from colliding with Javadoc's chrome;
- Keeps HTML5 structure clear;
- Makes output predictable per the specification.

For short HTML files having only `<body>` without `<main>`, JavaDoc **falls back** to `<body>`. We will verify both cases in our example.

### 4.2. Source Pages Are Not Guaranteed to Preserve Every Tag Verbatim

Because Javadoc **processes and regenerates the page**, do not:
- require your own `<head>` or `<footer>` to appear verbatim in output;
- hash input HTML against output HTML expecting byte equality;
- treat an internal Javadoc CSS class as permanently stable;
- inject custom scripts or navigation without understanding Standard Doclet policies.

**What to test is the content and functionality of the generated page**, including links, headings, assets, and file availability.

## 5. Javadoc Tags Work Directly Inside HTML

A notable Java 10 improvement is that **appropriate comment tags** inside `doc-files/*.html` are processed.

For example, an HTML file writes:

```html
<p>
  See {@link com.acme.docs.Widget#render(String)} for the API.
</p>
```

In output verified with **javadoc 24.0.2**, this turns into a matching link to the API:

```html
<p>See <a href="../Widget.html#render(java.lang.String)"><code>render(String)</code></a> for the API.</p>
```

This is a **shortened HTML output excerpt** matching what our test program verifies, not a guarantee that JavaDoc emits the exact same classes/markup in every release.

### 5.1. Write Fully Qualified References When Needed

Inside a standalone HTML file, there are no `import java...` statements as in a Java source file. When using JavaDoc reference tags, the safe and reviewable habit is writing fully qualified names:

```text
{@link com.acme.docs.Widget}
{@link com.acme.docs.Widget#render(String)}
{@link java.util.List}
```

Do not assume every simple class name will always resolve in HTML files lacking Java source import context.

### 5.2. Not Every `@` String Is a Processed Tag

`{@link ...}` is valid inline JavaDoc tag syntax. If you want to display the literal string `{@link ...}` to teach syntax, use appropriate escaping/formatting and inspect the output; otherwise Javadoc may process it as a link.

Block tags such as `@see` have specific supported locations defined in the specification. Do not move arbitrary tags from class comments into HTML and guess their semantics; consult the JavaDoc tag matrix of your active JDK.

## 6. Relative Links Between Class/Package Pages and `doc-files` HTML

Suppose the output layout is:

```text
out/com/acme/docs/Widget.html
out/com/acme/docs/package-summary.html
out/com/acme/docs/doc-files/guide.html
out/com/acme/docs/doc-files/assets/flow.svg
```

From **`Widget.html`** or **`package-summary.html`**, the link to the guide is:

```html
<a href="doc-files/guide.html">HTML usage guide</a>
```

From the guide back to the class page:

```html
<a href="../Widget.html">Widget API page</a>
```

From the guide to an asset in a subdirectory:

```html
<img src="assets/flow.svg" alt="Flowchart showing input to output">
```

And linking to a specific heading inside the guide:

```html
<a href="doc-files/guide.html#processing-steps">Processing steps</a>
```

### 6.1. Path Reference Table

| Where You Write the Link | Target Destination | Relative URL |
|---|---|---|
| `Widget.java` Javadoc comment | `doc-files/guide.html` | `doc-files/guide.html` |
| `package-info.java` comment | `doc-files/guide.html` | `doc-files/guide.html` |
| `guide.html` inside `doc-files` | `Widget.html` in same package | `../Widget.html` |
| `guide.html` inside `doc-files` | `assets/flow.svg` underneath | `assets/flow.svg` |
| `Widget.java` comment | heading inside guide | `doc-files/guide.html#processing-steps` |

The output directory layout is **what determines** relative paths. Verify links after running `javadoc` rather than guessing solely from source tree paths.

### 6.2. Never Write Absolute Filesystem URLs

Do not write:

```html
<!-- Not portable when documentation is published -->
<a href="C:\work\src\com\acme\docs\doc-files\guide.html">Guide</a>
```

This is an **anti-pattern**. Readers opening docs from a website or JAR-published docs do not have your `C:` drive. Use **relative URLs** within the generated site.

### 6.3. Distinguish URIs from Filesystem Paths

In HTML, URLs use forward slashes `/` even when developing on Windows. You may use `\` when creating folders in PowerShell, yet keep `/` URI paths in `href`/`src`.

## 7. Complete Example Project and Organization

We will create a Java package named **`com.acme.docs`** with a class containing a real method, two supplementary HTML pages, an SVG diagram, and an internal-only folder to test exclusion filtering.

```text
project/
  src/
    com/
      acme/
        docs/
          package-info.java
          Widget.java
          doc-files/
            guide.html
            fallback.html
            assets/
              flow.svg
            private-not-for-publication/
              draft.txt
  DocFilesOutputCheck.java
```

Purpose of each file:

- `Widget.java`: runnable Java code with a Javadoc link to the guide.
- `package-info.java`: package overview and direct links to the guide.
- `guide.html`: HTML5 page with `<main>`, `<h1>`, `{@link ...}`, and an SVG image.
- `fallback.html`: page with `<body>` yet **no `<main>`**, testing fallback behavior.
- `assets/flow.svg`: asset copied into generated documentation.
- `private-not-for-publication/draft.txt`: dummy data for testing the exclude option.
- `DocFilesOutputCheck.java`: Java 17+ program reading generated output and checking deterministic assertions.

Everything is **demo data**; no user private info, credentials, or production assets are involved.

## 8. File 1 — `package-info.java`

Path: **`src/com/acme/docs/package-info.java`**.

```java
/**
 * Utilities documented with an
 * <a href="doc-files/guide.html">HTML usage guide</a>.
 *
 * <p>See
 * <a href="doc-files/guide.html#processing-steps">
 * processing steps</a>.
 */
package com.acme.docs;
```

`package-info.java` is the recommended place to document a package. Annotations/imports can be added if needed; here it contains only the Javadoc comment and package declaration.

**Notes:**
- This is a Java source **with no `main` method**; do not run `java package-info`.
- `javadoc` creates `package-summary.html` for the package from this description.
- The `doc-files/guide.html` link must be maintained alongside the corresponding HTML page.
- Using `package-info.java` is the modern choice over legacy `package.html`.

## 9. File 2 — `Widget.java` (Complete Java Program)

Path: **`src/com/acme/docs/Widget.java`**.

```java
package com.acme.docs;

import java.util.Objects;

/**
 * Example API with a
 * <a href="doc-files/guide.html">usage guide</a>.
 */
public final class Widget {
    private Widget() {
    }

    /**
     * Renders text after removing surrounding whitespace.
     *
     * @param text the text; must not be null
     * @return the normalized text
     * @throws NullPointerException if text is null
     */
    public static String render(String text) {
        return Objects.requireNonNull(text, "text").trim();
    }

    /**
     * Runs the example program.
     *
     * @param args ignored
     */
    public static void main(String[] args) {
        System.out.println(
                "rendered=" + render("  doc-files  "));
    }
}
```

Compile at the project root:

```bash
javac --release 17 -encoding UTF-8 \
  -d classes \
  src/com/acme/docs/package-info.java \
  src/com/acme/docs/Widget.java
```

Run:

```bash
java -cp classes com.acme.docs.Widget
```

**Verified exact stdout on OpenJDK 24.0.2:**

```text
rendered=doc-files
```

### 9.1. Why Include a Real Program?

To demonstrate that the library contains valid Java code, not just a static website. `Widget.render(String)` has clear behavior tested independently of `javadoc`. Then `javadoc` turns comments into documentation while `doc-files` adds reader guides.

### 9.2. Do Not Confuse Documentation Generation with Runtime Building

`javac` creates `Widget.class`. `javadoc` creates HTML documentation. Those are two separate tasks:

```text
Widget.java -- javac --> Widget.class
Widget.java -- javadoc --> Widget.html
guide.html  -- javadoc --> doc-files/guide.html (processed)
```

A Java runtime does not need HTML documentation to execute `Widget.render`; HTML is built/published separately for API consumers.

## 10. File 3 — `guide.html` with `<main>`, Javadoc Tag, and Image

Path: **`src/com/acme/docs/doc-files/guide.html`**.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Widget Guide</title>
</head>
<body>
<main>
  <h1>Widget usage guide</h1>

  <p>
    See {@link com.acme.docs.Widget#render(String)}
    for the API.
  </p>

  <h2 id="processing-steps">Processing steps</h2>

  <p>
    <a href="../Widget.html">Widget API page</a>.
  </p>

  <p>
    <img src="assets/flow.svg"
         alt="Flowchart showing input to output">
  </p>
</main>
<footer>ORIGINAL_FOOTER_OUTSIDE_MAIN</footer>
</body>
</html>
```

This page has three notable items:

1. **`<main>`** explicitly marks the content for Javadoc to process.
2. **`{@link com.acme.docs.Widget#render(String)}`** is a JavaDoc reference tag and renders as a hyperlink when the symbol resolves.
3. **`<img src="assets/flow.svg"...>`** uses a relative URL to the `doc-files` asset in output.

### 10.1. What Is `ORIGINAL_FOOTER_OUTSIDE_MAIN` For?

This string is a **test marker** placed outside `<main>`. Under the modern specification, documentation content is extracted from `<main>`, so we can assert that this marker does **not** appear in generated HTML.

It is non-sensitive dummy data solely to verify which portion of the input file the Standard Doclet processes.

### 10.2. Why Does the Heading Start with `<h1>`?

The Oracle JDK 25 doc-comment specification recommends that **standalone HTML pages in `doc-files` start at heading level 1**. This differs from headings inside Java class comments, where headings usually start at lower levels to fit within the API page's hierarchy.

Using:

```html
<h1>Widget usage guide</h1>
<h2 id="processing-steps">Processing steps</h2>
```

is both semantically clear and creates the internal anchor target `#processing-steps`.

### 10.3. Why Does the `id` Contain a Hyphen?

Oracle docs recommend that user-defined `id`s include characters **invalid in Java identifiers**, such as `-`, reducing the risk of colliding with IDs auto-generated by Javadoc for API declarations/sections.

`id="processing-steps"` is readable and avoids collisions.

## 11. File 4 — `fallback.html` with Only `<body>`

Path: **`src/com/acme/docs/doc-files/fallback.html`**.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Fallback Guide</title>
</head>
<body>
  <h1>Fallback body example</h1>
  <p>See {@link com.acme.docs.Widget}.</p>
</body>
</html>
```

This page **lacks `<main>`**. Per the current doc-comment specification, Javadoc extracts content from **`<body>`** as documentation while still processing valid JavaDoc tags.

In the OpenJDK 24.0.2 test:
- `fallback.html` was generated;
- `Fallback body example` appeared in the generated HTML;
- `{@link ...}` inside `<body>` was resolved, leaving no raw tag string.

**Recommendation:** prefer `<main>` for long HTML pages, while understanding the `<body>` fallback when reading and maintaining existing docs.

## 12. File 5 — SVG Image in a Subdirectory

Path: **`src/com/acme/docs/doc-files/assets/flow.svg`**.

```xml
<svg xmlns="http://www.w3.org/2000/svg"
     width="140" height="40"
     viewBox="0 0 140 40"
     role="img" aria-label="Input to output">
  <rect width="140" height="40" fill="#f8f8f8"/>
  <text x="8" y="25" fill="#222" font-size="12">
    input to output
  </text>
</svg>
```

This resource is a **standalone SVG**. `guide.html` already includes:

```html
<img src="assets/flow.svg"
     alt="Flowchart showing input to output">
```

When passing `-docfilessubdirs` on JDK 24/25, the doclet copies the `assets` subdirectory alongside the docs per configuration. In verified output, the file appeared at:

```text
out/com/acme/docs/doc-files/assets/flow.svg
```

### 12.1. Accessibility

Best practices:
- Include descriptive `alt` text explaining the image's purpose;
- Keep SVGs readable without embedding unnecessary scripts/code;
- Ensure important information does not exist **solely** inside images;
- Use sufficient color contrast;
- Supply sensible `width`/`height` and test rendering on narrow screens.

### 12.2. Not Only SVGs Are Copied

`doc-files` can hold PNG, JPEG, GIF, CSS, text examples, supplementary guides, and other suitable assets. Still, **being copied does not mean Javadoc parses a file as special documentation syntax**:
- `*.html` is processed by the doclet as HTML docs;
- Some newer JDKs process `*.md` as Markdown docs;
- SVG/PNG are browser-rendered assets;
- Text/binary resources may just be copied without becoming navigation pages.

Put only **publicly releasable files** inside published docs. Never place keys, tokens, or internal-only documents in `doc-files`.

## 13. Options for Generating Documentation with `javadoc`

After creating all files under the project root:

```bash
javadoc \
  -quiet \
  -Xdoclint:all \
  -encoding UTF-8 \
  -charset UTF-8 \
  -docfilessubdirs \
  -excludedocfilessubdir private-not-for-publication \
  -d out \
  -sourcepath src \
  com.acme.docs
```

**This command was verified on Javadoc 24.0.2** (adapt line continuation to your shell: Bash uses `\`, while PowerShell uses different continuation syntax).

### 13.1. Flag Explanations

| Option | Meaning |
|---|---|
| `-d out` | Output directory for HTML |
| `-sourcepath src` | Where to find Java source packages |
| `com.acme.docs` | Package to document |
| `-encoding UTF-8` | Input character encoding for Java sources/docs |
| `-charset UTF-8` | Charset declared in HTML output |
| `-Xdoclint:all` | Enables documentation, HTML, reference, accessibility, missing, and syntax checks |
| `-docfilessubdirs` | Enables deep copying of `doc-files` subdirectories where supported by Javadoc |
| `-excludedocfilessubdir private-not-for-publication` | Excludes a named subdirectory |
| `-quiet` | Reduces progress output; errors/warnings must still be reviewed |

### 13.2. Single-Line Syntax Works in Both Windows Shells and Bash

```bash
javadoc -quiet -Xdoclint:all -encoding UTF-8 -charset UTF-8 -docfilessubdirs -excludedocfilessubdir private-not-for-publication -d out -sourcepath src com.acme.docs
```

Use one line to avoid differences between `\` and backtick continuations in Windows PowerShell.

### 13.3. Note on `-docfilessubdirs` in Newer JDKs

JDK 25 still documents `-docfilessubdirs` for **deep copying**. In some later JDK developments, recursion may become the default making the option unnecessary. Therefore:
- **Do not assume another JDK's defaults** to skip testing;
- Use options supported by your current tool;
- Check `javadoc --help` on your actual runtime;
- Verify assets in the output.

### 13.4. Keeping Internal Docs Out of Output

The example includes:

```text
src/com/acme/docs/doc-files/private-not-for-publication/draft.txt
```

We passed:

```bash
-excludedocfilessubdir private-not-for-publication
```

to **exclude that configured directory**. In testing, `draft.txt` did not appear in generated documentation.

**Security warning:** an exclude option is not a substitute for storing secrets inside the documentation source tree hoping Javadoc always skips them. If a file is private/internal, it is best **not to store it in the published documentation tree at all**.

## 14. Verified Results with Java 17+ and Javadoc 24

On **OpenJDK 24.0.2**:
- Compiling `Widget.java` and `package-info.java` with **`javac --release 17`** succeeded.
- Running `Widget.main` printed `rendered=doc-files`.
- Running `javadoc -Xdoclint:all` exited with code **0**, zero doc errors.
- HTML and SVG files were generated/copied in the expected structure.
- The inline `{@link ...}` tag converted into an API link.
- `<main>` content appeared while the footer outside `<main>` was omitted per verified behavior.
- The `<body>`-only page was processed via fallback.
- `private-not-for-publication` was not copied when using the exclude option.

These results reflect **actual behavior of the tested build**, not a promise that every HTML/CSS byte stays identical on JDK 25/27.

## 15. Complete Program 2 — Verifying `javadoc` Output with Java

Instead of merely reading "javadoc done" logs, inspect the generated files programmatically. Create **`DocFilesOutputCheck.java`** at the project root:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class DocFilesOutputCheck {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: DocFilesOutputCheck <javadoc-output>");
        }

        Path docs = Path.of(args[0]);
        Path pkg = docs.resolve("com/acme/docs");

        Path guide = pkg.resolve("doc-files/guide.html");
        Path fallback = pkg.resolve("doc-files/fallback.html");
        Path image = pkg.resolve("doc-files/assets/flow.svg");
        Path excluded = pkg.resolve(
                "doc-files/private-not-for-publication/draft.txt");

        String html = Files.readString(
                guide, StandardCharsets.UTF_8);

        String packageHtml = Files.readString(
                pkg.resolve("package-summary.html"),
                StandardCharsets.UTF_8);

        String classHtml = Files.readString(
                pkg.resolve("Widget.html"),
                StandardCharsets.UTF_8);

        String fallbackHtml = Files.readString(
                fallback, StandardCharsets.UTF_8);

        System.out.println("guideGenerated=" +
                Files.isRegularFile(guide));

        System.out.println("navigationAdded=" +
                html.contains("nav-bar"));

        System.out.println("mainHeadingPresent=" +
                html.contains("Widget usage guide"));

        System.out.println("inlineTagRendered=" +
                (html.contains(
                    "../Widget.html#render(java.lang.String)") &&
                 !html.contains("{@link")));

        System.out.println("outsideMainOmitted=" +
                !html.contains(
                    "ORIGINAL_FOOTER_OUTSIDE_MAIN"));

        System.out.println("bodyFallbackProcessed=" +
                (fallbackHtml.contains(
                    "Fallback body example") &&
                 !fallbackHtml.contains("{@link")));

        System.out.println("svgCopied=" +
                Files.isRegularFile(image));

        System.out.println("privateExcluded=" +
                !Files.exists(excluded));

        System.out.println("packageLinkPresent=" +
                packageHtml.contains("doc-files/guide.html"));

        System.out.println("classLinkPresent=" +
                classHtml.contains("doc-files/guide.html"));
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 -d classes DocFilesOutputCheck.java
```

Run **after** generating documentation:

```bash
java -cp classes DocFilesOutputCheck out
```

**Verified exact stdout on JDK 24.0.2:**

```text
guideGenerated=true
navigationAdded=true
mainHeadingPresent=true
inlineTagRendered=true
outsideMainOmitted=true
bodyFallbackProcessed=true
svgCopied=true
privateExcluded=true
packageLinkPresent=true
classLinkPresent=true
```

### 15.1. What Do These Checks Mean?

- **`guideGenerated`**: `out/com/acme/docs/doc-files/guide.html` exists.
- **`navigationAdded`**: the page contains navigation markup matching the tested doclet structure.
- **`mainHeadingPresent`**: the intended guide content was rendered.
- **`inlineTagRendered`**: the symbol reference resolved into a link with no raw `{@link` remaining.
- **`outsideMainOmitted`**: content outside `<main>` was not accidentally copied into the document.
- **`bodyFallbackProcessed`**: an HTML page lacking `<main>` still processed from `<body>`.
- **`svgCopied`**: the referenced image exists in output.
- **`privateExcluded`**: the internal folder was excluded.
- **`packageLinkPresent`**: the package page links to the guide.
- **`classLinkPresent`**: the class page links to the guide.

### 15.2. Guard HTML Output Tests Against Brittle Assertions

The `nav-bar` string and `render(java.lang.String)` URL fragment are observations on **OpenJDK 24.0.2**, not an immutable internal HTML contract across every JDK. When upgrading Javadoc, update verifiers to check **behavior** rather than brittle string literals.

Stronger tests in real CI can:
- Parse the HTML DOM with an appropriate HTML parser;
- Verify `href` targets exist and anchors match;
- Verify HTTP status codes when publishing docs;
- Check accessibility;
- Catch broken internal project links;
- Compare essential content rather than Javadoc CSS classes.

The demo program is intentionally simple for deterministic results and easy learning.

## 16. Differences Between `doc-files` and Other Documentation Mechanisms

| Mechanism | Where It Lives | What It Is Used For |
|---|---|---|
| `/** ... */` | Immediately before class/method/field | API declaration contract |
| `package-info.java` | Inside source package directory | Package description and important links |
| `doc-files/*.html` | Under source package directory | Standalone HTML articles, in-depth guides, diagrams, tables |
| `doc-files/*.md` | Under package directory on Markdown-capable JDKs | Standalone Markdown articles processed to HTML |
| `snippet-files` | By package or snippet search path | Code source for `{@snippet}`, not HTML guide pages |
| `README.md` at repository root | Root of repository | Project guide for Git hosting/tooling, not automatically in API docs |
| `site docs` or external web docs | Separate docs system | Product-wide guides, dedicated versioning/site search |

### 16.1. `package.html` Still Appears in Legacy Projects, Not Preferred

The Oracle JDK 25 specification documents `package.html` **for historical compatibility**, while recommending `package-info.java` for new package descriptions.

For long documentation, use `doc-files/guide.html` and link to it from `package-info.java`. Never cram a 10-page guide into a single package comment.

### 16.2. Markdown in `doc-files` Is Newer Than Java 10

**JEP 467** introduced Markdown documentation comments in **JDK 23+**. The Oracle JDK 25 specification permits `doc-files/*.md` files to be processed as Markdown docs, including corresponding tags and links.

This **does not displace the focus** of this lesson: **HTML in `doc-files` has been wrapped and processed by Javadoc since JDK 10**, while standalone Markdown support came later. If a project runs on JDK 17/21, do not write instructions assuming the tool processes `*.md` as in JDK 25 without verifying versions.

### 16.3. `snippet-files` Serves Code Snippets, Not HTML Guides

Java 18+ has `{@snippet}` (JEP 413) and `--snippet-path` for external snippets. `snippet-files` are located by the Standard Doclet using a separate mechanism.

Do not confuse:
- `doc-files/guide.html`: a standalone HTML page;
- `snippet-files/Sample.java`: code source displayed via `{@snippet}` inside API pages.

Both systems can coexist in a real documentation set, yet their file/command behaviors differ.

## 17. Rules for Writing Valid HTML5 for Javadoc

### 17.1. Page Structure

Recommended skeleton:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Guide</title>
</head>
<body>
<main>
  <h1>Guide</h1>
  <p>Readable HTML5 content.</p>
</main>
</body>
</html>
```

Follow these rules:
- `<h1>` is the standalone page heading;
- `<h2>`, `<h3>` follow logical order without skipping levels arbitrarily;
- Tables have proper headers;
- Images have `alt`;
- Links have text describing their destination.

### 17.2. Avoid Conflicting IDs

Use IDs like `processing-steps`, `error-cases`, `configuration-details` instead of single-word names that might collide with Java identifiers or IDs emitted by the Standard Doclet.

Ensure every `id` is unique within the rendered page. When renaming an `id`, update links targeting that fragment.

### 17.3. Code Examples in HTML

Use semantic elements:

```html
<pre><code class="language-java">int n = 42;</code></pre>
```

Do not leave raw `<` or `&` characters unescaped in HTML content when escaping is needed; use `&lt;`, `&amp;`, or Javadoc-supported syntax.

Example:

```html
<pre><code class="language-java">List&lt;String&gt; names;</code></pre>
```

For complex multiline examples, consider `{@snippet}` on supporting JDKs or link readers to tested source code. Never hide code samples solely inside screenshots.

### 17.4. HTML Validators and DocLint

`-Xdoclint:all` catches common HTML/reference/accessibility errors, yet **is not a complete HTML conformance validator**. The Oracle Javadoc Guide emphasizes that the doclet does not automatically fix all HTML errors; invalid input can yield non-conformant output.

Therefore:
- Review Javadoc warnings/errors;
- Run an HTML validator when needed;
- Inspect the actual generated site;
- Test for broken links and accessibility;
- Preview documentation on narrow screens.

## 18. Character Encoding and Vietnamese

If documentation is written in Vietnamese, enforce UTF-8 consistently across:
- Editor and repository files;
- Java source Javadoc comments;
- Input `guide.html` and `fallback.html`;
- Javadoc output HTML;
- HTTP server when publishing.

Illustrative command:

```bash
javadoc -encoding UTF-8 -charset UTF-8 -d out -sourcepath src com.acme.docs
```

HTML sources should include:

```html
<meta charset="utf-8">
```

If Vietnamese diacritics appear garbled like `Ã¡` or replacement characters:
1. Verify input files are actually saved as UTF-8;
2. Verify the `-encoding` option;
3. Verify the output HTML `-charset`;
4. Check web server headers and browser settings;
5. Do not "fix" it by converting the entire docs set to an old legacy encoding when the system already uses UTF-8.

**Distinguish `-encoding`** (reading input) from **`-charset`** (declaring output encoding per tool docs).

## 19. HTML Resources Must Be Linked and Published Intentionally

### 19.1. No Automatic Navigation Links for Arbitrary Assets

Generating `doc-files/extra.html` does not make Javadoc add it to the main API navigation bar automatically. Add links inside class/package source comments:

```java
/**
 * More detail: <a href="doc-files/guide.html">usage guide</a>.
 */
public final class Example {
}
```

This is an **illustrative class code fragment**, not part of the tested `Widget.java`. Use descriptive links so readers can discover the page.

### 19.2. Avoid Build-Machine-Dependent Paths

Never publish links to `file:///C:/...` or absolute paths like `/home/user/...`. They work only on one specific build machine.

When publishing `out/` to the web, verify relative URLs after upload; a reverse proxy changing the base path can break absolute links or assets.

### 19.3. Do Not Blindly Trust External References

If an HTML guide links to external Java SE docs via `https://...`:
- Use official/trusted HTTPS URLs whenever possible;
- Do not embed dangerous remote content;
- Maintain a strategy against broken external links;
- Avoid loading assets from untrusted domains in API docs where tracking/CSP risks exist.

To generate Java API links with `{@link java.util.List}`, Javadoc provides `-link` and platform links; verify your JDK/doclet's behavior to ensure links resolve accurately.

## 20. Security: `doc-files` Is Published Content

A potentially dangerous mistake is accidentally copying internal files into generated documentation:

```text
doc-files/
  guide.html
  api-example.svg
  production-credentials.txt   <-- strictly never
  private-key.pem              <-- strictly never
  internal-incident-report.md  <-- never put in public site
```

**Never** store secrets, PII, or private documents in `doc-files` of public documentation. Even with an exclude option, **keep sensitive assets out of the input tree** from the start.

### 20.1. JavaScript in Documentation Comments

Javadoc 25 provides `--allow-script-in-comments` to permit scripts in documentation comments. **Do not enable this option for docs containing untrusted input**.

Risks:
- Cross-site scripting (XSS) on the documentation website;
- External scripts tracking readers;
- Weakened security on API pages opened by many developers;
- Breaking the published site's Content Security Policy.

**Recommendation:** use static HTML5, controlled CSS, and internal links without requiring arbitrary scripts inside `doc-files`.

### 20.2. SVGs Are Also Assets Requiring Review

SVG is XML and can contain active/complex content depending on usage and browser context. Only publish SVGs from trusted sources, review them before release, and never treat a file as inherently safe merely because it ends in `.svg`.

### 20.3. Restrict Who Can Edit Files

In the repository:
- Review changes to `*.html`, `*.svg`, and CSS just like source code;
- Require code-owner approval if public docs have wide reach;
- Never let pipelines pull arbitrary HTML from issue descriptions or uncontrolled CMS feeds straight into the doclet;
- Protect deployment permissions of the documentation site;
- Run CI checks on links/HTML/accessibility.

## 21. Building with Maven or Gradle: Same Source Tree Principle

In Maven standard layout:

```text
src/main/java/com/acme/docs/Widget.java
src/main/java/com/acme/docs/package-info.java
src/main/java/com/acme/docs/doc-files/guide.html
src/main/java/com/acme/docs/doc-files/assets/flow.svg
```

Javadoc plugins generally use the Java project's source directory. **Verify** that the plugin includes `doc-files` and passes desired options; do not assume every plugin version or multi-module build behaves identically.

With Gradle:
- The `Javadoc` task typically references Java source files/source sets;
- Place `doc-files` under the matching package source tree;
- Configure task options/`doctitle`/doclet arguments as needed;
- Run the task and inspect the **actual output directory**.

You do not need a custom compiler plugin just to support `doc-files`. Use the Standard Doclet when it meets your needs.

### 21.1. Multi-Module Builds

In JPMS/module-oriented source layouts, `doc-files` can belong to a module or package. The JDK 25 specification notes that `doc-files` documentation can reside in module or package directories. However, **the diagrams and commands in this lesson** intentionally use the simple `com.acme.docs` package.

To document multiple modules, configure `--module-source-path`, `--module-path`, and module lists per your build, then inspect output paths. Never force a single-package path onto every modular layout.

### 21.2. Compiled-Classes JAR vs. Javadoc Artifact

Typically:
- A library's `.jar` holds compiled classes and runtime resources;
- The Javadoc artifact may be published separately or as `-javadoc.jar`;
- `doc-files/guide.html` belongs in the **Javadoc output** when building/publishing docs.

Do not assume app runtime `ClassLoader.getResource("doc-files/guide.html")` will load the file just because Javadoc generated HTML. Those are **two separate artifacts** with distinct packaging pipelines.

## 22. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| `guide.html` missing from output | Wrong `doc-files` package or package not documented | Check source path/package and `-d` output |
| File exists but unreachable via menu | No link added in class/package comments | Add `href="doc-files/guide.html"` |
| Link from `guide.html` back to class returns 404 | Used `Widget.html` instead of `../Widget.html` | Check actual output directory structure |
| Image fails to load | Wrong relative `assets/flow.svg` or subdirs not deep-copied | Check `-docfilessubdirs` and output file |
| `{@link ...}` errors / fails to resolve | Reference has wrong package/signature | Use fully qualified name, check DocLint |
| `{@link ...}` left literal in HTML | HTML not processed by Standard Doclet under current conditions | Check JDK/doclet and `<main>/<body>` placement |
| Page has duplicate header/footer | Manually embedded layout chrome in input HTML | Let Standard Doclet supply shell and nav |
| Content outside `<main>` disappears | Spec prioritizes `<main>` content | Put display content inside `<main>` |
| Old-version CSS looks misaligned | Relied on Standard Doclet internal DOM classes | Use supported CSS, QA on JDK upgrades |
| Garbled Vietnamese encoding | Input/output charset mismatch | Use UTF-8, check `-encoding`/`-charset` |
| Private file copied | File left inside `doc-files` unexcluded | Remove from publication tree or verify exclusion |
| Javadoc runs yet links are broken | Generated site not tested | Use verifier/link checker |
| JDK upgrade changes HTML snapshot | Standard Doclet updated markup/layout | Test semantic behavior rather than exact byte hashes |
| Adding `-html5` has no effect | On JDK 25 option is a **no-op** | Write valid HTML5 without relying on legacy flags |
| `package.html` makes legacy workflow awkward | Legacy package description style | Use `package-info.java` for new docs |
| `.md` unprocessed on JDK 17 | Markdown docs support added in JDK 23 | Keep `.html` for projects supporting JDK 17/21 |
| HTML file exists yet custom doclet skips copying | Not using Standard Doclet or different behavior | Read documentation of your active doclet |

## 23. Pre-Publish Javadoc Checklist

- [ ] Is `doc-files` directly beneath the source package directory?
- [ ] Is the package included in the `javadoc` command/build plugin?
- [ ] Do `*.html` pages have valid HTML5 structure?
- [ ] Is publishable content inside `<main>` or `<body>` as appropriate?
- [ ] Does the standalone page use `<h1>` and ordered headings?
- [ ] Are IDs meaningful and distinct enough to avoid collisions?
- [ ] Do `{@link ...}` tags point to real Java declarations?
- [ ] Is the page linked from `package-info.java` or a matching API class?
- [ ] Do relative links use `../` and `doc-files/` accurately?
- [ ] Do images have `alt` attributes and exist in output?
- [ ] Are `assets` files inside the copied subtree?
- [ ] Do `-docfilessubdirs`/exclude options match the Javadoc runtime?
- [ ] Are secrets/private files completely absent from the public docs tree?
- [ ] Is `--allow-script-in-comments` left disabled unless strictly vetted?
- [ ] Is UTF-8 encoding consistent from sources to output?
- [ ] Did `javadoc -Xdoclint:all` succeed?
- [ ] Was generated HTML inspected via browser/DOM/link checks?
- [ ] Does CI separate compilation errors from documentation build errors?
- [ ] When upgrading the JDK, were HTML structure and real links re-verified?
- [ ] Avoided relying on old no-op/unsupported flags?
- [ ] Is the page readable on mobile with proper headings and accessibility?

## 24. Review Questions and Answers

**1.** What is `doc-files` used for in Javadoc?

**Answer:** Storing supplementary documentation and assets tied to a package/module, such as HTML guides and images copied/processed during doc generation.

**2.** What is notable in Java 10 regarding HTML inside `doc-files`?

**Answer:** **JDK-8185985** made the Standard Doclet wrap HTML pages in `doc-files` with Javadoc headers/footers/navigation and process appropriate comment tags.

**3.** In JDK 25, where is HTML content taken from if `<main>` exists?

**Answer:** The content inside `<main>`.

**4.** What if the HTML file lacks `<main>`?

**Answer:** It uses the content of `<body>` per specification.

**5.** What should the first heading of a standalone `doc-files` HTML page be?

**Answer:** **`<h1>`**, per Javadoc specification guidance.

**6.** Can `{@link ...}` be processed inside `doc-files/guide.html`?

**Answer:** Yes, if the reference is valid and the doclet/JDK supports it.

**7.** From `Widget.html`, which relative URL links to the guide?

**Answer:** `doc-files/guide.html`.

**8.** From `doc-files/guide.html`, how do you link back to `Widget.html`?

**Answer:** `../Widget.html`.

**9.** Why was `-docfilessubdirs` needed in the test command?

**Answer:** To deep-copy assets inside subdirectories such as `assets/flow.svg` on the tested Javadoc.

**10.** Which option excludes a subdirectory of `doc-files`?

**Answer:** `-excludedocfilessubdir`, specifying the directory name to exclude.

**11.** Why not store secrets inside `doc-files` even when using an exclude option?

**Answer:** Because the source tree could be copied or published unintentionally in another build; keeping sensitive data out of the publication tree is safest.

**12.** Do `package-info.java` and `doc-files/guide.html` serve the same role?

**Answer:** No. `package-info.java` describes the package, whereas `guide.html` is a standalone guide page reached via links.

**13.** Does `-Xdoclint:all` guarantee 100% compliant HTML?

**Answer:** No. It checks common error groups; browser/HTML/link/accessibility QA is still needed.

**14.** Does JDK 17 process `doc-files/*.md` the same way JDK 25 does?

**Answer:** Never assume so. Markdown documentation support is a **JDK 23+** feature; verify the running tool.

**15.** What is `snippet-files` used for?

**Answer:** External snippet sources for `{@snippet}`, distinct from `doc-files` HTML documentation.

**16.** Must all HTML pages be packaged into the Java runtime JAR?

**Answer:** No. Javadoc HTML is usually a separate documentation artifact, not runtime bytecode.

**17.** Why might an asset appear on the build machine yet break when published?

**Answer:** Missing subtree copy, case-sensitive path differences, changed base URL, or non-portable absolute references.

**18.** If `javadoc` changes CSS layout between JDKs, is that necessarily a bug?

**Answer:** No. Verify content, links, and accessibility without coupling to internal HTML markup.

**19.** Should `--allow-script-in-comments` be enabled to embed arbitrary JavaScript?

**Answer:** No. Only consider it in security-reviewed environments with trusted doc sources; scripts are rarely needed for API guides.

**20.** Which results verify that this lesson's example succeeded?

**Answer:** `javac --release 17` and `javadoc -Xdoclint:all` exit code 0, `main` printing `rendered=doc-files`, and `DocFilesOutputCheck` printing 10 lines ending with `true`.

## 25. Advanced Practice Exercises

### Exercise 1: New HTML Page

Create `doc-files/errors.html` containing:
- `<main>` and `<h1>`;
- Section `<h2 id="invalid-input">`;
- One `{@link com.acme.docs.Widget#render(String)}`;
- One link back to `../Widget.html`.

Update `package-info.java` to link to `doc-files/errors.html` and run `javadoc`. Verify the file exists in output with no raw Javadoc tags left unrendered.

### Exercise 2: Link Checker

Write a Java program using `Files.readString`/an appropriate HTML parser to locate `doc-files/*.html` links in `Widget.html` and `package-summary.html`. Verify the link targets exist in the docs output.

Hint: the provided `DocFilesOutputCheck` program is a starting point. Expand to a proper parser rather than string `contains` for larger apps.

### Exercise 3: Testing Fallback

Remove `<main>` from a copy of `guide.html` while keeping `<body>`. Regenerate docs and inspect the content per specification. Never remove `<body>` as well and assume Javadoc can guess main content.

### Exercise 4: Excluding Assets

Create a dummy file `doc-files/private-not-for-publication/example.txt` and run docs with and without `-excludedocfilessubdir` in a **test workspace**. Compare outputs. Afterward, **delete the private file from the source documentation tree** rather than relying on the exclude flag as a strong security barrier.

### Exercise 5: Upgrading Toolchain

Run the project on two supported JDK versions. Inspect:
- `javadoc --version`;
- Number of generated pages;
- Method links inside `{@link ...}`;
- Whether images were copied;
- Accessibility warnings;
- DOM/CSS changes that test programs might depend on.

Do not blindly byte-diff all generated HTML and label every change a regression.

## 26. Official Sources

- [Oracle JDK 10 Release Notes — HTML Files in doc-files Subdirectories Wrapped with Standard javadoc Decorations (JDK-8185985)](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): Java 10 milestone adding standard page wrapping and processing Javadoc comment tags in HTML.
- [Oracle JDK 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): `doc-files/*.{html,md}`, `<main>`/`<body>` extraction, HTML5, and heading guidance.
- [Oracle JDK 25 — The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-d`, `-sourcepath`, `-docfilessubdirs`, `-excludedocfilessubdir`, `-encoding`, `-charset`, `-Xdoclint`, `--allow-script-in-comments`.
- [Oracle JDK 25 — JavaDoc Tool Guide](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-tool.html): Standard Doclet, HTML support, DocLint, and limits of HTML error fixing.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): Markdown docs and `doc-files/*.md` supported from JDK 23.
- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): Markdown addition context, distinct from HTML `doc-files` available since Java 10.
- [Oracle JDK 25 — Snippets](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): `{@snippet}` and external snippets; do not confuse with HTML pages.
- [JDK 25 — StandardDoclet Java API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.javadoc/jdk/javadoc/doclet/StandardDoclet.html): official Standard Doclet generating HTML documentation.

**End-of-lesson takeaway:** `doc-files` is the proper place for **HTML documentation and assets of a Java package**. Since the **Java 10 (JDK-8185985)** improvement, the Standard Doclet processes these HTML pages into **Javadoc pages with navigation/headers/footers**, while resolving appropriate comment tags. On modern JDKs, place content inside **`<main>`** (or `<body>` if `<main>` is absent), use `<h1>`, accurate relative links, `-Xdoclint:all`, verify assets, and exclude private content. **Always verify the actual generated output**, rather than merely checking that the `javadoc` command ran.
