# Generating HTML and Checking Layout, Links, and Readability

> **Chapter: Javadoc Markdown — Java 23.** Since **JDK 23**, **JEP 467 — Markdown Documentation Comments** allows `javadoc`'s standard doclet to convert `///` documentation lines into HTML while resolving links to Java elements and tags like `@param` and `@return`. This is an **official capability**, not preview, and does not require `--enable-preview`. This lesson focuses on the step many projects skip: **generating valid HTML → checking structure → verifying links → evaluating readability and accessibility → integrating checks into CI**. As of **29/11/2026**, this workflow still applies to **JDK 25 LTS and JDK 27** Javadoc; select a JDK/vendor still receiving security updates and check options against your running version.

## 1. Objectives and Completion Criteria

After this lesson, readers should be able to:

1. Generate an HTML documentation bundle via `javadoc` from classes, packages, `doc-files` Markdown files, and an overview page.
2. Distinguish **compiling Java source** from **building API documentation**; verify the exact toolchain so `///` comments are not dropped.
3. Understand output layout, navigation, type/member pages, summaries, and JDK/third-party links.
4. Validate Java links like `[List]`, `[String#strip()]`, and external Markdown links, including in offline builds.
5. Use `-Xdoclint:all` and `-Werror` deliberately, paired with inspecting HTML in a browser.
6. Evaluate **heading hierarchy, paragraphs, tables, code examples, contrast, keyboard navigation, and accessibility**.
7. Establish test gates for **layout, link integrity, readability, reproducibility, and maintainability**.
8. Diagnose issues: missing docs, broken links, code fences printed as plain text, lost paragraphs from split `///`, bad encoding, or HTML pages missing navigation.

### Acceptance Criteria

| Axis | Required Evidence | Insufficient to Declare PASS |
| --- | --- | --- |
| **Build** | `javadoc` command completes, HTML output exists, logs saved | `.java` source compiles cleanly alone |
| **Coverage** | Class, package, overview, and guide all have pages | An empty/sparse `index.html` |
| **Layout** | Header, headings, lists, code blocks, tables render cleanly | Seeing `///` in source only |
| **Links** | Type/member links, package navigation, external references work | Checking only that `href=` strings exist |
| **Readability** | API names, summaries, descriptions, examples, UTF-8 text are clear | Tool emitted zero warnings |
| **Accessibility** | Heading structure, keyboard navigation, alt text, semantic tables | `-Xdoclint:accessibility` silent without visual inspection |
| **Maintenance** | CI rebuilds docs with pinned JDK/tooling, human-reviewed | Run manually once and commit old HTML indefinitely |

## 2. Path from Source to Documentation Pages

```mermaid
flowchart TD
    A["Java source: ///, /** ... */, @tags"] --> D["Javadoc standard doclet JDK 23+"]
    B["package-info.java and doc-files/*.md"] --> D
    C["overview.md and compiler/module options"] --> D
    D --> E["Parse Java + resolve symbols + CommonMark"]
    E --> F["HTML, navigation, CSS, search index"]
    F --> G["DocLint / link validation"]
    G --> H["Browser: layout, accessibility, readability"]
    H --> I{"All gates pass?"}
    I -->|Yes| J["Publish tested versioned docs"]
    I -->|No| K["Fix source/docs options and regenerate"]
    K --> D
```

**Three levels to keep separate:**

- **Source compatibility:** `javac` compiles code using Java APIs matching `--release`. `///` is a documentation comment and never forces a program into a preview class-file format.
- **Documentation compatibility:** standard `javadoc` from **JDK 23 onward** reads `///`, CommonMark content, and Java element references. You can compile code targeting Java 21 while using a newer doc tool, once the pipeline is verified.
- **Output usability:** successful HTML generation does not prove good content. JavaDoc can render **Markdown that violates author intent as plain text without error**, requiring inspection of real output.

### 2.1. How Javadoc Accepts Markdown

- Use **contiguous `///` lines** right before declarations. To separate paragraphs, use an **empty `///` line**, never a physical blank line that splits the comment.
- Content follows **CommonMark**, plus JavaDoc extensions for **links to Java elements**, **block/inline tags**, and **GFM-style simple pipe tables**.
- Markdown files in `doc-files` build as supplemental package docs; `.md` files for **overview** are supported by the standard doclet.
- JavaDoc **is not a general-purpose Markdown static-site builder**: do not assume support for Pandoc YAML front matter, Mermaid renderers, all GFM extensions, or GitHub syntax-highlighting plugins.

### 2.2. Versions to Record

| Component | Example | Why Record It |
| --- | --- | --- |
| JDK/toolchain | `javadoc --version`, `javac --version` | Multiple side-by-side JDKs can invoke the wrong binary |
| Source release target | `javac --release 21` or `--release 25` | Bytecode target need not equal JavaDoc version |
| Doclet | **Standard Doclet** | Custom doclets may not handle Markdown identically |
| Source tree | `src/org/example/docs` | Determines package/class pages and asset paths |
| Encoding | `-encoding UTF-8`, `-charset UTF-8` | Prevents garbled Unicode/diacritics |
| External docs | `-link` / `-linkoffline` | Links to APIs outside the documented source tree |
| Visibility | `--show-types`, `--show-members` | Changes which declarations appear on the site |

## 3. Sample Project: A Small API with Full Page Coverage

This lab uses package **`org.example.docs`** containing one public class, a package comment, a supplemental Markdown guide, and an overview page.

```text
demo-javadoc/
├── src/
│   └── org/example/docs/
│       ├── TextLabels.java
│       ├── package-info.java
│       └── doc-files/
│           └── guide.md
├── docs/
│   └── overview.md
└── build/
    ├── classes/          (created by javac)
    └── apidocs/          (created by javadoc)
```

**These files are examples for learners to create themselves.** Within STEP_4 of this module, lessons live strictly in the assigned Markdown files; do not create external source files or directories here.

### 3.1. `src/org/example/docs/TextLabels.java`

~~~~java
package org.example.docs;

import java.util.List;
import java.util.Objects;

/// Provides label normalization using [String#strip()].
///
/// Method [#clean(List)] creates a new [List]:
///
/// - Strips leading and trailing whitespace from each label.
/// - Drops empty labels after normalization.
/// - Preserves order of remaining labels.
///
/// # Example
///
/// ~~~java
/// var labels = TextLabels.clean(List.of(" Lan ", "", "Minh "));
/// // labels.equals(List.of("Lan", "Minh")) == true
/// ~~~
///
/// Read more in [detailed guide][org.example.docs].
///
/// @since 1.0
public final class TextLabels {
    private TextLabels() { }

    /// Removes empty labels and returns normalized data.
    ///
    /// @param raw labels; neither list nor any element may be `null`
    /// @return new list without empty strings
    /// @throws NullPointerException if `raw` or an element is `null`
    public static List<String> clean(List<String> raw) {
        Objects.requireNonNull(raw, "raw");

        return raw.stream()
                .map(s -> Objects.requireNonNull(s, "element").strip())
                .filter(s -> !s.isEmpty())
                .toList();
    }
}
~~~~

**Checkpoints in the example:** `[String#strip()]`, `[#clean(List)]`, `[List]` links, prose, list, code fence, and `@param`, `@return`, `@throws` tags. `1.0` in `@since` is the **illustrative library version**, not Java SE 1.0.

**Note:** `[org.example.docs]` in the comment above is interpreted by the standard doclet as a package reference. To link to a specific guide file, use a **relative URL verified after HTML generation**, rather than expecting a package name to navigate to `doc-files/guide.html` automatically.

### 3.2. `src/org/example/docs/package-info.java`

~~~~java
/// Small, easily testable text-processing utilities.
///
/// - Main API is [TextLabels].
/// - Usage examples live in supplemental documentation.
///
/// Package description is written in **Javadoc Markdown**.
package org.example.docs;
~~~~

`package-info.java` is the right place for package descriptions. Do not create a new `package.html` just because legacy docs used that format; `package.html` remains for historical compatibility while `package-info.java` is current practice.

### 3.3. `src/org/example/docs/doc-files/guide.md`

~~~~markdown
# Using TextLabels

This page supplements documentation for package `org.example.docs`.

- Input is a list of labels.
- Normalization does not mutate the original list.
- `null` elements are rejected.

## Example

```java
var values = org.example.docs.TextLabels.clean(
        java.util.List.of(" Lan ", "", "Minh "));
```

See API type [TextLabels][org.example.docs.TextLabels].

Do not store secret keys or internal operational details in this file.
~~~~

**Why use an outer `~~~~markdown` fence?** The guide contains an inner ```java` code fence. Inside this lesson, differing fences ensure nested Markdown examples display accurately. In the real `guide.md` file, copy only **the content inside the block**, not the `~~~~markdown` wrapper.

Javadoc supports `doc-files/*.md` and derives the **page title from the first heading**, without relying on YAML front matter. This page helps test readability of documentation longer than a method comment.

### 3.4. `docs/overview.md`

~~~~markdown
# TextLabels Documentation

This is the overview of the illustrative library.

## Getting Started

Read package [org.example.docs] and class
[org.example.docs.TextLabels] for the main API.

## Scope

The library performs only standard Java string processing; it uses no
Java 23 preview features.
~~~~

The overview file is supplied via **`-overview docs/overview.md`** to the standard doclet; do not drop it arbitrarily into `src/.../doc-files` if intending a library-wide overview page.

## 4. Generating HTML with `javac` and `javadoc`

### 4.1. Verify the Toolchain

```sh
java --version
javac --version
javadoc --version
```

**Requirement:** use JDK **23+** for JavaDoc Markdown. For real deployments in late 2026, prefer **JDK 25 LTS** or a vendor-maintained JDK; when specifically studying Java 23, use JDK 23 in a dedicated lab. No `--enable-preview` is needed just for `///` comments.

### 4.2. Compile Java Source with an Explicit Release Target

Example commands for Bash/POSIX, run from `demo-javadoc/` root:

```sh
mkdir -p build/classes

# If compiler is JDK 25 yet still supporting runtime 21:
javac --release 21 -encoding UTF-8 \
  -d build/classes \
  src/org/example/docs/TextLabels.java \
  src/org/example/docs/package-info.java
```

**Limitation:** `--release 21` checks language/API/class-file target—it **does not make JavaDoc 21 understand `///`**. Javadoc still requires JDK 23+ to render. When adopting APIs introduced in JDK 25, deliberately raise both release target and minimum runtime.

### 4.3. Generate HTML with Strict Checks Enabled

```sh
mkdir -p build/apidocs

javadoc \
  -encoding UTF-8 \
  -charset UTF-8 \
  -Xdoclint:all \
  -Werror \
  -d build/apidocs \
  -sourcepath src \
  -overview docs/overview.md \
  -doctitle "TextLabels API" \
  org.example.docs
```

**Option breakdown:**

| Option | Meaning | When Used |
| --- | --- | --- |
| `-encoding UTF-8` | Reads Java source and content with explicit encoding | When Unicode/diacritics exist |
| `-charset UTF-8` | Charset of output HTML | Needed for accurate browser rendering |
| `-Xdoclint:all` | Enables `accessibility, html, missing, reference, syntax` checks | Serious doc verification |
| `-Werror` | Turns `javadoc` warnings into errors | Release gate once doc debt is cleared |
| `-d build/apidocs` | Output location for HTML/assets | Separates output from source cleanly |
| `-sourcepath src` | Where to find Java packages | Non-modular project, simple source layout |
| `-overview docs/overview.md` | Uses Markdown as overview | When providing a library-wide intro |
| `-doctitle "TextLabels API"` | Title for overview/group page | Helps orient users on the site |
| `org.example.docs` | Package included in documentation | Scopes docs to protect public API |

**Not every project can turn on `-Xdoclint:all -Werror` immediately:** if existing source lacks JavaDoc across many public/protected members, fix warnings or phase checks in gradually. Disabling all of DocLint just to make CI green is not recommended.

### 4.4. Sample Output (Relative Structure)

Once the standard doclet completes, expect common entry points:

```text
build/apidocs/
├── index.html
├── overview-summary.html
├── org/example/docs/
│   ├── package-summary.html
│   ├── TextLabels.html
│   └── doc-files/
│       └── guide.html
├── index-all.html or corresponding index pages
├── search.html / index metadata (depends on JDK)
└── doclet-generated scripts/styles/assets
```

**Do not hardcode every supporting file:** CSS/JS/search indices and navigation paths can change across JDKs/doclets. Check **core content pages** and real links rather than comparing full directory listings.

### 4.5. What Is Not Proven by Exit Code 0?

- Markdown tables can parse as plain paragraphs if the separator row is missing.
- An unclosed code fence can turn everything after it into **one giant code block**.
- External URLs can point to moved sites or restricted access.
- API summaries can be overly long or vague on the *Summary* page even when method details are complete.
- A non-contiguous `///` block can drop almost all of its description.
- HTML might read poorly on narrow screens, when zoomed, or via screen readers.

**Therefore, the pipeline requires an actual HTML inspection step.**

## 5. Checking Layout After Generating HTML

### 5.1. Start from the Page Readers Open, Not Direct Filenames

After running `javadoc`, open `build/apidocs/index.html` in a browser and traverse via **the documentation's navigation**:

1. From overview to package `org.example.docs`.
2. From package summary to class `TextLabels`.
3. From class summary to member `clean(List)`.
4. From the type page back to package, then to `doc-files/guide.html` if linked.
5. Return to overview and test Index/Search and keyboard navigation.

**Confirm:** someone unfamiliar with the codebase can locate a public method in a few clicks, understand what it does, and return to the surrounding context without guessing HTML filenames.

### 5.2. Inspecting Each Page Region

| Region | PASS Evidence | Issues to Catch |
| --- | --- | --- |
| **Page title** | Browser tab and heading identify library/type accurately | Generic site title, wrong version |
| **Navigation** | Overview, Package, Class, Index/Search go to right places | Hidden menus, dead links, wrong package targets |
| **Package summary** | Package overview and public API list complete | `package-info.java` omitted from docs |
| **Type summary** | `TextLabels` summary sentence is concise and accurate | Long text overflowing cards/lists or missing summary |
| **Member summary** | `clean(List)` links to details | Wrong overload link, unresolved method name |
| **Member detail** | Param/return/throws carry accurate content | Missing tags or raw tag syntax printed |
| **Markdown headings** | “Example” heading sits at proper level and spot | HTML heading jumped levels in doclet context |
| **Code samples** | Indentation, line breaks, and code symbols display accurately | Missing closing fence, text collapsed onto one line |
| **Tables** | Columns distinct, no lost content on mobile | Excessively wide columns, missing captions/headers |
| **Guide** | Markdown from `doc-files` became supplemental page | Guide not copied/converted |
| **Overview** | Clear purpose, starting points, and API links | Blank landing page or overly long overview |
| **Footer/version** | Doc version, copyright, or relevant metadata clear | Updated site still advertising old APIs |

### 5.3. Important Viewports and Modes

Do not stop at one desktop screenshot. Check at least:

- **Standard desktop**: summary lists, signatures, and navigation.
- **Narrow window width**: no clipped links, controls, or truncated prose.
- **200% zoom**: code blocks scroll horizontally sensibly without overlapping text.
- **Light/dark theme** if supported: text, code, links, and focus indicators remain legible.
- **Keyboard-only**: Tab through menus, links, and search; Enter activates; focus indicator visible.
- **Screen reader or semantic inspector** when the site serves public users or carries accessibility requirements.

If docs use **custom CSS**, repeat these checks. A tiny CSS tweak can break layout/responsiveness without emitting a single DocLint warning.

### 5.4. API Summaries Are Part of Layout

On JavaDoc API pages, the opening sentence of a declaration's description also acts as the **summary** in listing tables. Write the first sentence **short, self-contained, and focused on the main result/contract**.

Examples:

| Summary | Assessment |
| --- | --- |
| “Normalizes labels by stripping whitespace and dropping empty elements.” | Understandable standing alone |
| “This method processes data.” | Too vague to help readers pick an API |
| “First checks null, then ... (lists 20 steps)” | Too long, mixes implementation details with contract |
| “Returns immutable data.” | True only if the implementation guarantees it; never guess |

Place **preconditions, side effects, nullability, exception contracts, and concurrency properties** in the detailed body. Readers glance at method summaries to decide whether to open the full details.

## 6. Checking Links: Java Symbols, Anchors, External URLs

Links break most easily when docs span **multiple releases, modules, overloads, or external dependencies**.

### 6.1. Link Types and Verification Methods

| Kind | Example in `///` | How to Verify |
| --- | --- | --- |
| **Type** | `[List]` or `[java.util.List]` | Links to Java SE `java.util.List` page |
| **Method** | `[String#strip()]` | Links to exact method anchor, not just `String` class |
| **Same-class method** | `[#clean(List)]` | Links to `TextLabels.clean(List)` |
| **Field** | `[String#CASE_INSENSITIVE_ORDER]` | Links to field, not mistaken for method |
| **Package** | `[org.example.docs]` | Links to package summary |
| **Module** | `[java.base/]` | Links to module documentation |
| **Custom caption** | `[description][List]` | Clear text and valid resolved destination |
| **Array-parameter method** | `[String#copyValueOf(char\[\])]` | Escaped brackets so Markdown parser handles it cleanly |
| **Relative page** | Link to `doc-files/guide.html` where in scope | Verify real URL after build |
| **External web** | `[OpenJDK](https://openjdk.org/)` | Returns live page without requiring internal auth |

**Do not judge link correctness merely by blue color or underlining.** Follow the link and check **page title, method signature, and anchor**. A URL can return HTTP 200 yet land on the wrong version, class, or overload.

### 6.2. When Short Names Become Ambiguous

Suppose `List` is properly imported from `java.util` so `[List]` resolves. Yet when multiple types share a simple name across packages, short names invite confusion.

Remedies:

- Use **fully qualified** `[java.util.List]` on key references when ambiguous.
- For overloaded methods, include **parameter types** to pick precisely.
- Check source `import`s, module readability, and dependency paths used when building docs.
- When linking outside the documented source set, configure **external docs links** properly.

### 6.3. Linking to Java SE and Third-Party Libraries

Modern Javadoc generates **default platform API links** for Java SE classes unless disabled with `--no-platform-links`. For third-party libraries, point `-link` to the **root of the published JavaDoc bundle**, not a single class page.

Illustrative example with a **placeholder** URL:

```sh
javadoc \
  -d build/apidocs \
  -sourcepath src \
  -link https://docs.example.org/library/api/ \
  org.example.docs
```

**Notes:**

- `https://docs.example.org/library/api/` **is only a placeholder**—replace it with the real docs root; the build host needs network access if `-link` fetches external docs metadata.
- `-link` expects Javadoc-published metadata (such as `element-list`), not an arbitrary HTML site.
- Using `--no-platform-links` stops automatic Java SE link generation. Only disable it for a clear reason, and check for link regressions.
- When bridging old and new dependency APIs, **ensure the URL matches the version you support** so links do not target removed methods.

### 6.4. Offline Builds with `-linkoffline`

When CI has no Internet yet maintains a **cached, version-controlled `element-list` or `package-list`**, use:

```sh
javadoc \
  -d build/apidocs \
  -sourcepath src \
  -linkoffline https://docs.example.org/library/api/ vendor-docs/ \
  org.example.docs
```

Here:

- The **first argument** is the **root URL** embedded into HTML links.
- The **second argument** points to the directory holding pre-existing **`element-list`/`package-list`**, not the current HTML output directory.
- `vendor-docs/` is a **sample path**: supply real metadata matching the library version and layout.
- **A passing offline build does not prove the external website is online.** Upon publishing, verify external links from a networked environment or dedicated link-checking step.

Never hand-edit `element-list` or `package-list` to “silence tool errors.” They are Javadoc-generated metadata; mismatches with the live site break links after publish.

### 6.5. Linking to Sections via Anchors/IDs

JavaDoc Markdown has syntax for linking to anchors on generated pages, e.g.:

```text
[access mode restrictions][MemoryLayout##access-mode-restrictions]
```

When using section anchors:

1. Verify the exact ID in HTML output; never assume Unicode/casing normalizes identically to another renderer.
2. Avoid relying on anchors derived from volatile heading text.
3. Prefer linking to stable Java elements whenever possible.
4. Add click/resolution checks for critical anchors.

### 6.6. What Failures Should a Link Checker Report?

| Check | Verdict |
| --- | --- |
| `href` points to missing local HTML file | **FAIL** |
| Link fragment `#method-id` absent in target HTML | **FAIL** |
| JavaDoc symbol reference unresolved | **FAIL or warning** per configured DocLint level |
| External URL returns 404/410 during check | **FAIL or triage** per policy |
| External URL returns 403/429 due to auth/rate-limit | **Do not auto-declare broken**; flag for deliberate review |
| External URL redirects 301/302 | Consider updating canonical URL, verify destination content matches |
| Link returns HTTP 200 yet lands on wrong version | **Logic error** despite 200 status |
| Link points to internal auth-gated page | Separate public/private sites by audience |

A link checker may need a **base URL** or static web server to resolve relative paths. Do not assume opening `index.html` over `file://` guarantees every URL works when hosted under a subpath or CDN.

## 7. Readability and Accessibility: Beyond Pure DocLint

### 7.1. Readability Checklist

A solid method page typically has:

- **Clear functional summary**, free of vagueness.
- **Input/Output contract**: parameter meanings, return value, `null`/empty-list behavior, and exceptions.
- **Short, API-accurate examples**, avoiding dumping internal implementation details.
- **Short paragraphs**, lists for grouping, and ordered headings.
- **Balanced linking**, without turning every noun into visual noise.
- **Consistent terminology**, defining acronyms and units.
- **No reliance on color alone** to convey warnings/errors.
- **Copyable code/commands**, marking placeholders and environment limits.
- **Proper Unicode and diacritics**, free of HTML encoding corruption.

**Practical test:** hand the page to a developer **unfamiliar with the source code** and ask them to find “how to call the method,” “what happens on empty input,” and “when it throws.” If they cannot answer quickly, improve the docs even if DocLint is silent.

### 7.2. Heading Levels, Tables, Images, and Code

| Element | Practice | What to Check |
| --- | --- | --- |
| Headings | Start at `#` in Markdown comments and step down gradually | JavaDoc adjusts heading levels into page structure; do not hardcode `<h4>` to compensate |
| Simple tables | GFM pipe tables | Columns/headers readable on mobile; sufficient accessibility |
| Complex tables | HTML table with `<caption>`, proper headers | Never trade semantics for shorter Markdown |
| Diagrams | Meaningful alt text | `![diagram ...](...)` or `<img alt="...">`; never omit `alt` |
| Pure decoration | Avoid pointless images or mark alt appropriately | Do not force screen readers to read raw filenames |
| Code blocks | Fences with info strings, noting API versions | Long lines scroll/read cleanly |
| Links | Labels describe the target | Avoid repeated contextless “click here” |
| Status icons | Paired with text | Non-color-dependent comprehension |

**Javadoc GFM pipe tables are simple**: they do not support captions or advanced accessibility features. When tables require explicit headers/associations/captions, write a **semantic HTML table** and verify with DocLint.

### 7.3. Keyboard, Zoom, and Assistive Support

Run a manual verification pass:

1. Press **Tab** from the top of the page through method links to footer navigation.
2. Check **focus outlines** and logical tab order.
3. Press **Enter** on links/search without requiring mouse clicks.
4. Zoom to **200%**; check overflow of code blocks and tables.
5. On a narrow window, confirm navigation menus do not disappear.
6. Run a screen reader / semantics inspector if site policy requires it; headings must announce in proper hierarchy.
7. Switch themes (if supported) and check code/comment contrast and link hover/focus states.
8. Verify Unicode/diacritics and special symbols like `<`, `>`, `&` inside code text.

**DocLint does not certify full WCAG compliance**, nor does it test keyboard focus order, color contrast, or custom JavaScript behavior. For public/regulated docs, use dedicated accessibility audits alongside manual review.

### 7.4. Customizing CSS Without Breaking Layout

Javadoc provides default CSS. To add custom rules, **prefer `--add-stylesheet`** for controlled additions/overrides:

```sh
javadoc -d build/apidocs \
  --add-stylesheet docs/extra.css \
  -sourcepath src org.example.docs
```

**The sample CSS is a project-supplied file**, not created in this STEP_4 lesson. For sweeping theme replacements, `--main-stylesheet` swaps the entire stylesheet, carrying higher risk of dropping default responsive styles.

Do not add `--add-script` and third-party JavaScript just for code coloring unless necessary. If custom scripts/CSS are used, review source security, permissions, CSP compatibility, keyboard navigation, and JDK upgrade impact. Some modern JDKs also provide **`--syntax-highlight`** for snippets and supported HTML code blocks; check `javadoc --help` on your exact JDK instead of bolting on old plugins.

## 8. DocLint: Checking Within Scope, Not Equating with Browser Review

**DocLint** is a feature of Javadoc and `javac` that catches common mistakes in documentation comments. The standard doclet enables default checks; **`-Xdoclint:all` explicitly requests every check group**, making CI policy unambiguous.

### 8.1. Five Check Groups

| Group | Meaning | Example |
| --- | --- | --- |
| **`syntax`** | JavaDoc/tag syntax and characters needing handling | Malformed tag, invalid sequence in comment |
| **`reference`** | References to Java elements and tag targets | Nonexistent method link; misspelled `@param` |
| **`html`** | Common HTML structural bugs | Block inside inline, unclosed tag |
| **`accessibility`** | Certain accessibility issues in HTML output | Image missing `alt`, HTML table lacking required markup |
| **`missing`** | Missing descriptions/JavaDoc tags per visibility | Public method missing `@return` or summary |

**DocLint emits warnings or errors** depending on kind. Not everything “looking wrong” violates Markdown syntax: CommonMark accepts many sequences as literal text.

For example, forgetting a space after `#` when intending a heading renders verbatim inside a paragraph. **No compiler error is guaranteed.** Likewise, an unclosed fence can turn the remainder into code.

### 8.2. Enabling Comprehensive Checks

```sh
javadoc -Xdoclint:all -Werror \
  -d build/apidocs -sourcepath src org.example.docs
```

If an older codebase has many undocumented items and you want to **start with critical defects**, stage a short transition with:

```sh
javadoc -Xdoclint:syntax,reference,html,accessibility \
  -Werror -d build/apidocs \
  -sourcepath src org.example.docs
```

Then add `missing` once doc debt is cleared. Assign an owner and deadline; **never make `-Xdoclint:none` the production default**.

### 8.3. Understanding `-Werror` Properly

`-Werror` turns **warnings into errors** during doc builds. This prevents regressions, yet:

- Cannot discover external URLs that redirected or fail from production networks.
- Cannot catch “valid CommonMark yet wrong visual rendering” mistakes.
- Does not verify whether Java examples in code fences compile or run.
- Is not a full WCAG/accessibility certification.
- Can fail CI on **pre-existing warnings in legacy docs**; policy changes need rollout planning.

**Rule:** read the message, locate the real warning, and fix the source or doc scope; never disable checks to work around a broken link.

### 8.4. Difference from `javac -Xdoclint`

`javac` supports DocLint to a degree when scanning Java source, yet **does not replace `javadoc` generating HTML**. You need all three:

1. Source compilation to verify Java APIs, class-file targets, and dependencies.
2. `javadoc` to parse comments and build HTML.
3. Link checkers and browser/accessibility review to verify **output**.

Do not run `javac -Xdoclint:all` alone and claim HTML layout checking is finished. Never pass `--enable-preview` for `///` comments unless the source actually uses a preview feature.

## 9. CI Pipeline: Four Independent Gate Layers

A maintainable pipeline separates **source code**, **API docs**, **links**, and **readability/accessibility**.

```mermaid
flowchart LR
    A["Commit source/docs"] --> B["Compile / tests"]
    B --> C["javadoc -Xdoclint:all -Werror"]
    C --> D["Check HTML pages and internal links"]
    D --> E["Check external links per policy"]
    E --> F["Visual + accessibility review"]
    F --> G["Versioned publish"]
```

### 9.1. Gate A — Compile and Unit Tests

**Input:** Java source, compiler release target, dependencies.

**PASS:** valid source, tests for documented methods pass. Example:

```sh
javac --release 21 -encoding UTF-8 \
  -d build/classes \
  src/org/example/docs/TextLabels.java \
  src/org/example/docs/package-info.java
```

Do not equate a **code sample inside a JavaDoc comment** with a unit test. For important examples, maintain tests or testable external `{@snippet}` sources verified by compilation.

### 9.2. Gate B — Build Documentation

**Input:** pinned JDK/vendor/patch, sources/doc-files, JavaDoc options.

**PASS:** Javadoc exits 0 under `-Werror`, zero unresolved symbols, output contains key pages.

```sh
javadoc \
  -encoding UTF-8 -charset UTF-8 \
  -Xdoclint:all -Werror \
  -d build/apidocs -sourcepath src \
  -overview docs/overview.md \
  -doctitle "TextLabels API" \
  org.example.docs
```

Add **non-empty artifact checks**, e.g., in POSIX CI:

```sh
test -s build/apidocs/index.html
test -s build/apidocs/org/example/docs/package-summary.html
test -s build/apidocs/org/example/docs/TextLabels.html
test -s build/apidocs/org/example/docs/doc-files/guide.html
```

**Note:** `test -s` only checks file existence and non-zero size, not HTML layout; missing prose still requires the next gates.

### 9.3. Gate C — Link and Version Verification

**PASS when:**

- Zero missing internal HTML file/anchor references.
- Java element links navigate to exact types/methods/fields.
- External links reach matching versions and contracts; 403/429 responses handled per policy.
- `-linkoffline` uses release-matched dependency metadata.
- Site tested under the **real base path** when deployed to a subpath/CDN.

**Running external Internet link checks on every commit is not mandatory** if CI networking is restricted: split an **internal link gate** on PRs from a scheduled **external link monitor** with clear allowlists and timeouts. Before public release, still audit key external references.

### 9.4. Gate D — Visual, Readability, and Accessibility

**PASS when:**

- Overview, package, type/member, and guide pages all hold accurate content.
- Heading hierarchy, typography, code blocks, and tables read cleanly on desktop/mobile/zoom.
- Navigation and key links work via keyboard.
- Diagrams have alt text; complex tables have semantic captions/headers.
- Summary sentences and examples are clear.
- No stray raw Markdown syntax or unclosed code fences appear.

This is a **specialist output review**, not guaranteed by `-Werror`. When automated screenshot/DOM regression tools are absent, use a checklist with an assigned reviewer and recorded outcome.

### 9.5. Gate E — Publish and Audit Trail

- Package docs into a **versioned artifact** per library release instead of overwriting released versions without policy.
- Record **JDK toolchain**, commit hash, source revision, external link configs, and doclet options.
- Verify the site at its **final published URL**, not just the local filesystem.
- Maintain rollback to the previous HTML artifact if a new site breaks navigation/links.
- Never publish secrets or private internal APIs in public docs or logs.
- Separate **build artifacts** from source: CI should regenerate docs cleanly from source.

### 9.6. Reproducible Output and Timestamps

Modern Javadoc supports `-notimestamp` to omit changing timestamps between builds; some releases also support `--date` with ISO-8601. **Do not pass both simultaneously.**

```sh
javadoc -notimestamp \
  -d build/apidocs -sourcepath src \
  org.example.docs
```

**Do not claim output will be bit-for-bit identical across vendors/JDKs** merely from dropping timestamps: HTML markup, CSS, search indices, metadata ordering, and templates can vary across doclets. When comparing snapshots, **pin exact JDK/toolchain** and separate meaningful diffs from template changes.

## 10. Layout, Link, and Readability Test Matrix

| Test ID | Action | Expected | Gate Type |
| --- | --- | --- | --- |
| **DOC-01** | `javadoc --version` | JDK 23+ matching vendor/patch | Environment |
| **DOC-02** | Generate overview from `overview.md` | Overview HTML page and title exist | Coverage |
| **DOC-03** | Build `package-info.java` | Package summary has description | Coverage |
| **DOC-04** | Build `TextLabels.java` | Class/detail pages have full descriptions | Coverage |
| **DOC-05** | Build `doc-files/guide.md` | Guide HTML created from Markdown | Coverage |
| **DOC-06** | Traverse overview→package→class | Smooth navigation | Navigation |
| **DOC-07** | Click summary `clean(List)` | Reaches exact method detail | Anchor |
| **DOC-08** | Click `[List]` | Reaches Java SE `List` | Java reference |
| **DOC-09** | Click `[String#strip()]` | Reaches exact method | Java reference |
| **DOC-10** | Test `[#clean(List)]` | Does not land on wrong overload | Java reference |
| **DOC-11** | Test `doc-files/guide.html` link | Reaches guide page | Relative path |
| **DOC-12** | Run `-linkoffline` in offline CI | Links use valid metadata | External API |
| **DOC-13** | Check internal HTML `href`s | Zero missing target files/anchors | Link checker |
| **DOC-14** | Check key external URLs | Right site and version | External link |
| **DOC-15** | Enable `-Xdoclint:all -Werror` | Zero unhandled warnings/errors | Static check |
| **DOC-16** | Break a Java member reference | Test errors or link check catches it | Negative |
| **DOC-17** | Drop `///` on a middle blank line | Output check detects lost content | Negative |
| **DOC-18** | Drop a closing code fence | Visual review spots overflowing code | Negative |
| **DOC-19** | View code blocks on mobile | No clipped text/unreadable code | Layout |
| **DOC-20** | Zoom 200% | No overlapping/hidden navigation | Layout |
| **DOC-21** | Tab keyboard over links/search | Clear focus, logical order | Accessibility |
| **DOC-22** | Tables with captions/headers | Accurate semantics for complex tables | Accessibility |
| **DOC-23** | Images with useful alt text | Screen readers need not guess | Accessibility |
| **DOC-24** | Verify UTF-8 text/diacritics | No garbled accents/special characters | Readability |
| **DOC-25** | Compare docs built on same JDK/commit | No significant regression | Reproducibility |
| **DOC-26** | Publish under real base path | Navigation and assets load completely | Deployment |
| **DOC-27** | Read as a first-time user | Can find API and contract accurately | Human review |

**Usage:** Each test requires **owner, environment, artifact URL, result, and evidence** (screenshots, reports, logs, diffs). A table marked PASS without evidence is insufficient for release review.

### Sample Test Record

```text
lesson=java23-javadoc-html
jdk.version=25.x
jdk.vendor=<vendor>
source.revision=<commit>
doclet=standard
docs.artifact=build/apidocs
doclint=all
warnings=0
internal-links=PASS
external-links=PASS / NEEDS-REVIEW
desktop-layout=PASS
mobile-layout=PASS
keyboard-navigation=PASS
accessibility-review=PASS / NEEDS-REVIEW
release-gate=PASS / BLOCK
```

`<vendor>` and `<commit>` are **placeholders**; replace with real data and never pretend it is raw output from `javadoc`.

## 11. Negative Exercises: Checking Whether the Process Catches Real Bugs

Good CI does not only prove “good code passes”; it must also catch **intentionally broken code**.

### 11.1. Nonexistent Java Member Link

In `TextLabels`'s comment, change `[#clean(List)]` to a nonexistent method reference, e.g., `[#missingMethod()]`.

**Expected:** JavaDoc reference diagnostics (when syntax is recognized) or output checks detect the broken link. Do not fix by disabling all of DocLint.

### 11.2. Splitting `///` with a Physical Blank Line

Temporarily create:

~~~~java
/// This is the opening section written earlier.

/// This is the section adjacent to the declaration.
public final class MissingParagraph { }
~~~~

Per JEP 467 rules, non-contiguous `///` lines belong to two distinct comments; the last part closest to the declaration may be the only one kept.

**Expected:** HTML inspection catches the **lost opening section**; fix with an **empty `///` line**. This may not emit a compiler/Javadoc error.

### 11.3. Missing Closing Code Fence

~~~~java
/// # Example
///
/// ~~~java
/// System.out.println("Hello");
/// This explanation accidentally landed inside the code block.
public final class MissingClosingFence { }
~~~~

**Expected:** visual review catches the example and prose rendering wrongly, even though CommonMark may not treat it as a syntax error. Fix by adding `/// ~~~` on the closing fence line.

### 11.4. External Link to the Wrong Version

Point `-link` to library 1.x docs while source uses 2.x APIs; links may land on pages missing methods or entirely different APIs.

**Expected:** external link/version checks catch the mismatch; update metadata URL to match the release. Do not simply point `-linkoffline` at an arbitrary folder to silence warnings.

### 11.5. Custom CSS Hiding Content

CSS customization can cause horizontal overflow on code blocks or hide focus outlines.

**Expected:** mobile/zoom/keyboard checks fail and get fixed; Javadoc exiting 0 does not override these failures. Never release a theme after inspecting only one desktop screenshot.

## 12. Real-World Troubleshooting and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `javadoc` ignores `///` | Toolchain older than JDK 23 or unsupported custom doclet | Check `javadoc --version`, switch to standard doclet 23+ |
| Class page appears yet lacks description | Comment not attached to declaration or physical blank line | Check contiguous `///` lines immediately before class |
| Only final description paragraph generated | Two `///` groups split by unprefixed line | Replace physical blank line with empty `///` |
| `index.html` exists yet class missing | Package omitted from command, limited visibility | Check package arguments, `-sourcepath`, `--show-types` |
| `package-summary.html` lacks intro | `package-info.java` missing or wrong package | Put matching `package` declaration and JavaDoc comment |
| `doc-files/guide.md` did not turn into HTML | Wrong folder, older version/tooling, or uncopied | Put in `src/<package-path>/doc-files/`, run Javadoc 23+ |
| Overview page missing content | Wrong `-overview` path, filename, or extension | Verify `overview.md` and working directory |
| UTF-8 / accented characters corrupted | Mismatched read/write encodings | Verify UTF-8 in source, `-encoding`/`-charset` |
| `[List]` renders as text, no link | Unresolved JavaDoc reference or wrong Markdown context | Import `java.util.List` / use FQN and run DocLint |
| Method link goes to class instead of right overload | Missing/wrong signature | Write parameter types, verify anchor |
| Reference with array parameter misparsed | `[`/`]` conflicted with Markdown | Escape as `char\[\]` in link label |
| `-link` fails to fetch metadata | Wrong root URL or offline CI | Check `element-list`, switch to `-linkoffline` with both arguments |
| `-linkoffline` builds green yet external URL 404s | Local metadata only generates `href`s | Verify external URL/site independently |
| Markdown table prints as text | Bad GFM pipe separator, incompatible context | Fix syntax, inspect HTML; use HTML table if semantics needed |
| Code fence turns everything below into code | Forgot closing fence | Use matching fence type/length, review HTML |
| JavaDoc tag prints literally | Tag sits inside code span/fenced code | Move `@param`/`{@snippet}` outside literal block |
| `@return` missing | Placed in invalid spot or misparsed block tags | Move tag after main description, check method return type |
| `-Xdoclint:all -Werror` fails build | `missing` doc debt, broken references, or bad HTML | Categorize warnings and fix by group; do not disable wholesale |
| Page looks fine yet example code fails to run | Fenced code does not compile by default | Add unit/snippet integration tests |
| Menus/code blocks clip on mobile | New CSS/theme broke responsiveness | Test narrow viewports and zoom; fix CSS |
| Links break only after publishing | Wrong base path/rewrites/CDN caching | Inspect live site at final URL and asset paths |
| Navigation exposes internal details | `-private`, `-linksource`, or overly broad doc scope | Review visibility and sensitive data before publish |
| Older Markdown docs differ on newer JDK | Standard doclet/CSS/search template changed | Pin toolchain and compare semantic snapshots, not bit-for-bit HTML |
| External docs require login | Public site links to private docs | Separate public/private docs, fix link per audience |

### 12.1. Avoid Outdated Workarounds

- **Do not enable `--enable-preview` to fix Javadoc Markdown errors**: JEP 467 has been official since JDK 23.
- **Do not pass `--no-frames` to “switch to modern layout”**: old JavaDoc frame options are obsolete; current commands warn that those options are unsupported.
- **Do not copy the entire CSS directory from an old JDK** to “freeze styling”: current doclet CSS/HTML differs. Use `--add-stylesheet` deliberately.
- **Do not abuse `-nocomment`** for fast builds when checking layout/content: that option **strips comment descriptions** from docs.
- **Do not pass `-linksource` casually in public docs**: it can generate source HTML and expose implementation details API users need not see.
- **Do not treat non-LTS JDK 23 as the default production runtime** just because examples come from Java 23. Use Javadoc 25 LTS or a current vendor-supported JDK.

## 13. Working with Maven, Gradle, or Large Modules

Plain `javadoc` commands explain the fundamentals. In larger systems, builds are usually managed via **Maven/Gradle plugins**. What endures is not one specific 2024 plugin version, but **an output contract and build-tool-independent gates**.

### 13.1. Maven/Gradle: What Must Be Passed to the Tool

Regardless of plugin, ensure:

- Javadoc executable and Java toolchain version are the **right version** (23+; prefer maintained JDKs).
- Accurate source sets/roots, module path, and dependencies for **symbol resolution**.
- UTF-8 encoding for both source and HTML.
- DocLint configuration and warning policy matching `-Xdoclint:all -Werror`.
- `package-info.java`, `doc-files/*.md`, and overview are included in output.
- Doc artifacts and logs are stored under CI-managed paths with versions and checksums if needed.
- External docs URLs and offline metadata are managed by dependency/version, never fetched arbitrarily.

**Avoid hardcoding outdated plugin versions in recommendations**: check official Maven Javadoc Plugin / Gradle Javadoc task docs at build time.

### 13.2. Modular JPMS Projects

If the library uses `module-info.java`, specify:

- Which modules are selected for documentation.
- Which modules are readable and which packages are exported.
- Dependent libraries placed properly on **`--module-path`** when Javadoc resolves references.
- Cross-module package/type links backed by proper metadata.
- Visibility scope does not accidentally expose non-exported/private implementations.

**Do not reuse the non-modular lab's `-sourcepath src org.example.docs` command on a JPMS project** and conclude JavaDoc lacks module support. Instead, read `javadoc --help` on your target JDK for **`--module-source-path`, `--module`, and `--module-path`** and configure a module-aware job.

### 13.3. Windows PowerShell Example

From `demo-javadoc`, with `JAVA_HOME` pointing to JDK 25 containing `javadoc.exe`:

```powershell
New-Item -ItemType Directory -Force -Path build/classes | Out-Null
New-Item -ItemType Directory -Force -Path build/apidocs | Out-Null

& "$env:JAVA_HOME\bin\javac.exe" --release 21 -encoding UTF-8 `
  -d build/classes `
  src/org/example/docs/TextLabels.java `
  src/org/example/docs/package-info.java

& "$env:JAVA_HOME\bin\javadoc.exe" `
  -encoding UTF-8 -charset UTF-8 `
  -Xdoclint:all -Werror `
  -d build/apidocs `
  -sourcepath src `
  -overview docs/overview.md `
  -doctitle "TextLabels API" `
  org.example.docs
```

In PowerShell, a **backtick at the end of a line** is the line continuation character; **there must be no trailing space after it**. Before running, select a JDK containing those executables. In CMD/Batch or Bash, line-continuation syntax differs.

**Commands are not executed during STEP_4:** this is a guide, not a live build or specialist QA execution.

## 14. Review Questions

**Q1 — Why did JavaDoc Markdown debut in Java 23, yet Java 21 projects can still benefit?**

`///` syntax is read by **Javadoc 23+** to generate documentation. A program using only stable Java 21 APIs can compile with `--release 21`, then have docs built by a **newer Javadoc**. Verify compatibility separately for code, dependencies, and docs pipeline; **Javadoc 21 itself does not understand `///` as Markdown docs**.

**Q2 — Does a passing `javac` prove the generated HTML is right?**

No. The Java compiler checks source code; JavaDoc's standard doclet converts Markdown and builds pages. Afterward you must inspect layout, links, and readability.

**Q3 — Does enabling `-Xdoclint:all -Werror` catch all Markdown mistakes?**

No. CommonMark can treat malformed Markdown as valid plain text, and DocLint is not a complete HTML/WCAG validator. Inspect HTML and check links independently.

**Q4 — Why is `[String#strip()]` different from a regular URL link?**

It is a **Java element reference** resolved by the standard doclet against Java symbols, linking directly to the method. A regular Markdown URL does not understand signatures or module graphs.

**Q5 — When should you use `-linkoffline` instead of `-link`?**

When builds cannot access external doc metadata over the network yet have **`element-list`/`package-list` in a suitable local directory**. Embedded URLs still require the live site when users open them in browsers after publish.

**Q6 — Why test layout on mobile or when zoomed?**

Because HTML/CSS can overflow lines, hide navigation, or make code/tables unreadable even when DocLint reports zero errors. Documentation quality is actual user experience.

**Q7 — Do Markdown tables guarantee accessibility?**

No. Pipe tables only handle simple tables; when captions/headers/complex semantics are needed, use an HTML table and run accessibility checks.

**Q8 — When should you use `--add-stylesheet`?**

When adding CSS on top of the default theme with regression tests. It is usually far less risky than replacing the whole stylesheet via `--main-stylesheet`.

**Q9 — Should you run `-linksource` on public docs so users can read source?**

Only after reviewing publication scope, because this option can expose **source/implementation contents** in generated HTML, not just method signatures.

**Q10 — What evidence should be saved before publishing docs?**

JDK/tool versions, source revision, HTML artifact, DocLint report, internal/external link checks, visual/keyboard/accessibility review results, and final deployment URL.

## 15. Pre-Publish Documentation Checklist

- [ ] Authored knowing **JEP 467 is final in JDK 23**, not preview.
- [ ] Toolchain uses JDK 23+ `javadoc`; production doc builds use a maintained JDK/vendor.
- [ ] `///` source lines are contiguous; blank lines carry `///`.
- [ ] No doc comment attached to the wrong declaration or confused with `//`.
- [ ] Class/method summaries are concise and accurate to the API contract.
- [ ] JavaDoc tags `@param`, `@return`, `@throws` carry accurate content.
- [ ] Example code in blocks is verified separately by tests when important.
- [ ] `package-info.java` is included in docs and the package has an overview.
- [ ] `doc-files/*.md` sit in the right place and supplemental pages convert to HTML.
- [ ] `-overview` points to the right `.md` with starting points and navigation links.
- [ ] Source/HTML use UTF-8; accented characters and code symbols render cleanly.
- [ ] `index.html`, package summary, and type pages contain content.
- [ ] Internal links target existing files and anchors, not merely non-empty `href`s.
- [ ] Java links `[List]`, `[String#strip()]`, and overloads were clicked and verified.
- [ ] External doc links match the **exact API version** and live published site.
- [ ] `-linkoffline` (if used) has accurate metadata and a live-site check plan.
- [ ] DocLint checks syntax/reference/html/accessibility/missing groups.
- [ ] `-Werror` or equivalent policy enforced, with warning debt owned.
- [ ] Visual HTML review performed, since bad Markdown does not always emit diagnostics.
- [ ] Heading hierarchy, lists, code blocks, and tables render accurately.
- [ ] Complex tables have proper captions/headers and screen-reader review.
- [ ] Images have meaningful alt text, without relying solely on color to convey info.
- [ ] Keyboard focus and tab order are usable.
- [ ] Docs remain readable at narrow widths and high zoom levels.
- [ ] Custom CSS/JS has security/accessibility review and regression tests.
- [ ] Sensitive source/implementation details are not exposed via `-private`/`-linksource`.
- [ ] CI pins JDK/doclet version, source revision, and doc options.
- [ ] Site verified after publishing under the real base path/CDN.
- [ ] Versioned artifact and site rollback plan exist in case of bad release.

## 16. Conclusion

**Generating HTML is only the starting point.** With official Markdown Javadoc since Java 23, the biggest payoff comes from turning readable `///` comments into **trustworthy API documentation**: clear summaries, clean navigation, accurate Java element links, testable code examples, and proper accessibility.

Sustainable workflow on current JDKs:

1. **Write clean source** with JavaDoc Markdown and tags.
2. **Generate HTML via the standard doclet** on a maintained JDK/vendor.
3. **Catch static issues** with DocLint and warning policies.
4. **Verify internal/external links** against real files, anchors, and versions.
5. **Inspect HTML in a browser** across desktop/mobile, zoom, and keyboard navigation.
6. **Evaluate readability/accessibility and snippet correctness**.
7. **Record artifact/version/commit** and publish with a regression/rollback plan.

Do not pass Java 23 preview flags for JEP 467, do not rely on obsolete frame layouts or old CSS templates, and never treat a silent `javadoc` run as proof that documentation has been thoroughly verified.

## Official and Current References

- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — delivered in Java 23, `///` syntax, CommonMark/JavaDoc integration.
- [OpenJDK — JDK 23](https://openjdk.org/projects/jdk/23/) — original Java 23 release details.
- [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html) — `///` line rules, Java references, tables, tags, `doc-files`, and Markdown pitfalls.
- [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — cross-check support on current JavaDoc.
- [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html) — markup, block/inline tags, JavaDoc links, and markdown files.
- [Oracle Java 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — updated standard doclet rules.
- [Oracle Java 25 — javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html) — `-sourcepath`, `-overview`, `-link`, `-linkoffline`, `-Xdoclint`, `-Werror`, CSS.
- [Oracle Java 27 — javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — newer tool options and behavior.
- [Oracle Java 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — JavaDoc tool, CSS themes, snippets, Markdown.
- [Oracle Java 27 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html) — standard doclet, DocLint, HTML checking scope.
- [Oracle Java 26 — JavaDoc CSS Themes](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-css-themes.html) — `--add-stylesheet`, custom properties, and theme customization.
- [Oracle — How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html) — rules for summaries and selective linking; cross-check with target JDK Javadoc.
- [CommonMark Specification](https://spec.commonmark.org/) — parsing block/inline Markdown and HTML blocks.
- [GitHub Flavored Markdown — Tables Extension](https://github.github.com/gfm/#tables-extension-) — simple pipe table format.
- [W3C — Web Content Accessibility Guidelines](https://www.w3.org/WAI/standards-guidelines/wcag/) — evaluating accessibility beyond DocLint.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing a JDK/vendor still receiving security updates.
