# Valid HTML Content in Modular Javadoc Comments (Java 9+)

## 1. Why Is HTML Needed in Javadoc?

When writing Java modules with JPMS (`module-info.java`), we do more than declare `requires`, `exports`, `opens`, `uses`, and `provides`—we can also **document the module's purpose, usage, limitations, and service relationships**. The `javadoc` tool reads the doc comment placed immediately before the `module` declaration and generates the `module-summary.html` page in the API documentation bundle.

In traditional Javadoc syntax, comments start with `/**` and end with `*/`. The description can contain **valid HTML5**, such as `<p>`, `<h2>`, `<ul>`, `<li>`, `<pre>`, `<table>`, links, and Javadoc tags like `{@code ...}` and `{@link ...}`. These APIs and conventions **remain supported in current JDKs**, including Java 17+, and are not an obsolete technique.

Because Javadoc generates **the surrounding HTML page**, comment authors supply only an **HTML content fragment suited to the insertion point**, never full page structure (`<html><head><body>`) inside `/** ... */`. Writing clean structure makes documentation easier to read, accessible to screen readers, and free of `doclint` warnings.

### Minimal Example

In `src/m.docs/module-info.java`:

```java
/**
 * Mô-đun cung cấp API lời chào.
 *
 * <p>Dùng {@link demo.api.Greeter} để lấy lời chào.</p>
 *
 * <h2 id="module-usage">Hướng dẫn</h2>
 * <ul>
 *   <li>Nhập {@code "vi"} để lấy tiếng Việt.</li>
 *   <li>Nhập mã khác để lấy giá trị mặc định.</li>
 * </ul>
 *
 * @since 1.0
 */
module m.docs {
    exports demo.api;
}
```

The opening sentence is the **summary sentence**; `<p>` creates a new paragraph; `<h2>` creates a heading; `<ul><li>` creates a list; `{@link demo.api.Greeter}` links to a Java type. `@since 1.0` is a **Javadoc block tag**, not an HTML tag.

## 2. Which Comments Does Javadoc Read?

The standard tool reads doc comments **immediately preceding the declaration** of a module, package, class/interface, constructor, method, or field. Plain comments like `// ...` or `/* ... */` **cannot replace** `/** ... */` when generating traditional Javadoc.

| Location | File / Declaration | Role |
| --- | --- | --- |
| Module | `module-info.java` before `module x.y { ... }` | Forms the description on the module page, explaining responsibilities, APIs, and services. |
| Package | `package-info.java` before `package x.y;` | Package documentation; may contain HTML and Javadoc links. |
| Public type | Before `public class`, `interface`, `record`, ... | Describes the API, usage, and invariants. |
| Member | Before method/constructor/field | Describes contracts, parameters, return values, and exceptions. |
| Supplementary docs | `doc-files/*.html` inside the package/module source tree | Auxiliary pages for long explanations linked from Javadoc. |

Example of proper placement:

```java
/**
 * Mô-đun cung cấp các phép biến đổi văn bản.
 *
 * <p>Các API được xuất qua {@code exports}.</p>
 */
module example.text {
    exports example.text.api;
}
```

The comment attaches directly to the **`module` declaration**. If a comment is placed elsewhere or another doc comment sits closer to the declaration, the intended Javadoc may not be used.

**Important:** for modules, `exports`/`requires`/`uses`/`provides` directives must still be written in **JPMS syntax inside `module { ... }`**. Writing HTML text like `<p>Module exports ...</p>` only creates documentation and does **not** alter compile-time access or dependencies.

## 3. Commonly Used HTML5 Tags and Proper Usage

In traditional Javadoc comments, HTML content should follow **HTML5** and remain compatible with the page structure produced by the standard doclet.

| Purpose | Appropriate Tag | Points to Remember |
| --- | --- | --- |
| Paragraph | `<p>...</p>` | Separate ideas clearly; do not just leave blank lines in source expecting HTML to create paragraphs automatically. |
| Headings | `<h2>...</h2>`, `<h3>...</h3>` | In module/package/type descriptions, **start with `h2`**, then `h3` when needed. |
| Emphasis | `<em>...</em>`, `<strong>...</strong>` | Use semantically; do not use merely for decoration. |
| Unordered list | `<ul><li>...</li></ul>` | Each item has `<li>`; open and close tags cleanly. |
| Ordered list | `<ol><li>...</li></ol>` | For sequential steps. |
| Terms / definitions | `<dl><dt>...</dt><dd>...</dd></dl>` | Useful when explaining a module's public glossary. |
| Inline code | `<code>...</code>` or `{@code ...}` | Prefer `{@code ...}` so you do not have to escape `<` in Java code. |
| Multi-line code | `<pre>{@code ... }</pre>` | `<pre>` preserves line breaks/indentation; `{@code}` prevents code characters from being parsed as HTML. |
| Data tables | `<table>`, `<caption>`, `<tr>`, `<th>`, `<td>` | Tables with captions and headers improve accessibility and readability. |
| Web links | `<a href="https://...">...</a>` | Use reliable URLs with descriptive link text; avoid empty links. |
| Java API links | `{@link ...}` / `{@linkplain ...}` | Prefer Javadoc tags because references are type-checked and resolved to proper links. |

### Heading Levels Are Not Arbitrary

Javadoc-generated HTML pages already contain navigational headings. Under the current standard doclet specification:

- **Module, package, or type documentation:** start with `<h2>`; for subsections, use `<h3>` then `<h4>` in order.
- **Method, constructor, or field comments:** if headings are needed in the description, start with `<h4>`.
- **Standalone HTML pages in `doc-files`:** start headings with `<h1>`.
- **Author-defined IDs:** include a hyphen such as `id="module-usage"` to avoid colliding with anchor names generated by Javadoc.

Proper module-level example:

```java
/**
 * <p>Thư viện xử lý hóa đơn.</p>
 *
 * <h2 id="invoice-usage">Sử dụng</h2>
 * <p>Gọi các API công khai được mô-đun xuất.</p>
 *
 * <h3 id="invoice-input">Định dạng dữ liệu đầu vào</h3>
 * <ul>
 *   <li>Mã hóa UTF-8.</li>
 *   <li>Mã hóa dữ liệu đặc biệt trước khi gửi.</li>
 * </ul>
 */
module example.invoice {
    exports example.invoice.api;
}
```

This illustrates a hypothetical module with package `example.invoice.api`; compiling it standalone requires the corresponding classes/packages. Note: because the example uses Vietnamese, Java files should be saved as **UTF-8** and compiled/documented with `javac -encoding UTF-8` / `javadoc -encoding UTF-8`.

## 4. Character Escaping: The Most Common Bug in Javadoc HTML

Within HTML content, special characters to watch closely are:

| Display Goal | Write in HTML Text | Why |
| --- | --- | --- |
| `<` | `&lt;` | Avoids being interpreted as the start of a tag name. |
| `>` | `&gt;` | Avoids ambiguity inside expressions or HTML text. |
| `&` | `&amp;` | Prevents the parser from interpreting it as the start of an entity. |
| `"` inside a `"`-quoted HTML attribute | `&quot;` | Prevents closing the attribute value prematurely. |

Incorrect example:

```java
/**
 * Điều kiện a < b && b > c phải đúng.
 */
```

The `<` character may be read as HTML syntax, corrupting the description or triggering a `doclint` warning. There are three common ways to write this properly:

**Approach 1 — HTML entities**, suited for regular prose:

```java
/**
 * Điều kiện a &lt; b &amp;&amp; b &gt; c phải đúng.
 */
```

**Approach 2 — `{@code ...}`**, suited for expressions/code (recommended):

```java
/**
 * Kiểm tra biểu thức {@code a < b && b > c}.
 */
```

**Approach 3 — `{@literal ...}`**, displays characters as plain text:

```java
/**
 * Định dạng biểu thức: {@literal <item> & <value>}.
 */
```

`{@code}` renders in a code font, whereas `{@literal}` does not apply code formatting. **Inside both tags, strings like `<item>` are rendered verbatim rather than interpreted as HTML tags**. By contrast, writing `<code>List<String></code>` directly without escaping `<` readily causes errors; `{@code List<String>}` is shorter and clearer.

If you want to **talk about an HTML-like string**, show it as data:

```java
/**
 * Mã HTML ví dụ: {@code <strong>Xin chào</strong>}.
 */
```

If you want **actual HTML rendered in bold**, write:

```java
/**
 * Chú ý: <strong>Không lưu mật khẩu trong source code.</strong>
 */
```

The two snippets have **different meanings**: one prints the literal characters `<strong>`, while the other applies `<strong>` formatting.

### Avoiding Two Non-HTML Pitfalls in Javadoc

- A `@` at the start of a line can be parsed as a **block tag** like `@since`, `@see`, `@param`, etc. If you need to output a line starting with literal `@` as text, use entity `&#064;` or rephrase the line.
- The sequence `*/` **terminates a Java comment** regardless of whether it appears inside a `<pre>` example. For examples containing `*/`, move them to a separate snippet/source file or phrase them differently; never embed a raw comment-closing sequence inside `/** ... */`.

## 5. Distinguishing Javadoc Tags from HTML Tags

Both can appear together in a description, yet they are processed differently.

| Syntax | Handled By | Example |
| --- | --- | --- |
| `<p>`, `<ul>`, `<table>` | HTML of the Javadoc output | Creates paragraphs, lists, tables. |
| `{@code text}` | Javadoc inline tag | Displays literal text in code style. |
| `{@literal text}` | Javadoc inline tag | Displays literal text. |
| `{@link demo.api.Greeter}` | Javadoc inline tag | Links to an API element. |
| `{@linkplain demo.api.Greeter label}` | Javadoc inline tag | Like `link`, but renders the label in plain text font. |
| `@since 1.0`, `@see ...` | Javadoc block tag | Generates metadata or See Also entries. |
| `@uses T`, `@provides T` | Javadoc block tag for **modules** | Documents JPMS services declared in the module. |

`{@link ...}` is preferable to hand-writing `<a href=".../Greeter.html">` because the tool validates the Java reference and computes the relative path to the target page. For links to external web docs, use `<a href="https://example.org/spec">standard specification</a>`; link text should clearly state the destination.

### Block Tags Must Follow the Main Description

The main Javadoc description runs from the beginning of the comment up to the first block tag. Once `@since`, `@see`, or `@uses` begins, **do not continue writing main-description paragraphs as if still in the opening body**.

Proper layout:

```java
/**
 * Module tính phí vận chuyển.
 *
 * <p>Chứa các API được công bố để tính phí.</p>
 *
 * @since 1.0
 * @see java.lang.Module
 */
module example.shipping {
    exports example.shipping.api;
}
```

This is a structural example; package `example.shipping.api` must exist in a real compilation. Block tags `@param`, `@return`, and `@throws` belong on **appropriate methods/constructors**, not in `module-info.java`. For modules, `@uses` and `@provides` are allowed when documenting services; each tag must match the module's actual `uses`/`provides` directives.

Example illustrating **a module that consumes a service**:

```java
/**
 * Dùng bộ nạp bản dịch do các module khác cung cấp.
 *
 * <p>Tra cứu bản dịch qua {@link java.util.ServiceLoader}.</p>
 *
 * @uses java.util.spi.ResourceBundleProvider
 *     Provider cung cấp ResourceBundle cho ứng dụng.
 */
module example.client {
    uses java.util.spi.ResourceBundleProvider;
}
```

This illustrates **tag and module-directive syntax**; real applications must verify the exact service interface and usage scope in the target API. Javadoc `@uses` adds documentation text, whereas the `uses` directive is what declares the service at runtime. Do not confuse those two lines.

## 6. Complete Example: Generating HTML Javadoc from a Named Module

Sample module `m.docs` provides API `demo.api.Greeter`. The example uses:

- `<p>`, `<h2>`, and `<ul><li>` in `module-info.java`.
- `{@link}`, `{@code}`, `{@literal}`, and the `&lt;` entity.
- `<pre>{@code ...}</pre>` to display multi-line code examples in type Javadoc.
- A `<table>` with `<caption>` and `<th scope="col">` to present data cleanly.
- `@param` and `@return` in method descriptions; `@since` in the module description.

**Directory structure:**

```text
src/
└── m.docs/
    ├── module-info.java
    └── demo/
        └── api/
            └── Greeter.java
```

### 6.1. File `src/m.docs/module-info.java`

```java
/**
 * Module minh họa Javadoc HTML5.
 *
 * <p>Xem {@link demo.api.Greeter}.</p>
 * <h2 id="usage-guide">Cách sử dụng</h2>
 * <ul><li>Nhập {@code "vi"} để lấy lời chào.</li></ul>
 * <p>Điều kiện: {@literal 2 < 5 && 3 > 1}.</p>
 * @since 1.0
 */
module m.docs {
    exports demo.api;
}
```

Here, `{@literal 2 < 5 && 3 > 1}` renders the expression text without letting the HTML parser misinterpret the characters. `@since` follows the description; headings start at `h2`; `id="usage-guide"` uses a `-` to avoid colliding with doclet-generated anchor IDs.

### 6.2. File `src/m.docs/demo/api/Greeter.java`

```java
package demo.api;

/**
 * API minh họa.
 *
 * <h2 id="examples-list">Ví dụ</h2>
 * <pre>{@code
 * System.out.println(Greeter.greet("vi"));
 * }</pre>
 * <table>
 * <caption>Kết quả</caption>
 * <tr><th scope="col">Đầu vào</th><th scope="col">Đầu ra</th></tr>
 * <tr><td>vi</td><td>Xin chào</td></tr>
 * </table>
 */
public final class Greeter {
    private Greeter() {}

    /**
     * Trả về lời chào.
     *
     * @param code mã ngôn ngữ
     * @return lời chào
     */
    public static String greet(String code) {
        return "vi".equals(code) ? "Xin chào" : "Hello";
    }

    /**
     * In lời chào.
     *
     * @param args đối số chưa dùng
     */
    public static void main(String[] args) {
        System.out.println(greet("vi"));
    }
}
```

The class Javadoc starts headings at `<h2>`; multi-line code uses `<pre>{@code ...}</pre>`. The table includes a caption and semantic headers rather than forcing readers to guess what each column means. `@param` covers only actual method parameters; `@return` is added for methods that return a value.

### 6.3. Compiling and Running on Java 17+

In the directory containing `src`, using Bash/Zsh:

```bash
mkdir -p mods/m.docs

javac -encoding UTF-8 --release 17 -d mods/m.docs \
  src/m.docs/module-info.java \
  src/m.docs/demo/api/Greeter.java

java --module-path mods --module m.docs/demo.api.Greeter
```

**Exact stdout:**

```text
Xin chào
```

Java execution does not care about `javadoc` content: HTML and comments exist for readers and documentation tools and create no runtime logic.

### 6.4. Generating Javadoc and Checking HTML

```bash
javadoc -quiet -Xdoclint:all \
  -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  --module-source-path src \
  -d docs \
  --module m.docs
```

If there are no errors, the output includes (depending on JDK UI layout):

```text
docs/
└── m.docs/
    ├── module-summary.html
    └── demo/
        └── api/
            └── Greeter.html
```

Open `docs/m.docs/module-summary.html` in a browser to inspect the module description and link to the API. Open `docs/m.docs/demo/api/Greeter.html` to check the table, caption, code snippet, and `@param`/`@return`. Depending on the JDK version, Javadoc generates additional HTML/CSS/JS/index resources under `docs`; the tree above shows only **the two key pages**, not the full list of output files.

Options:

| Option | Effect |
| --- | --- |
| `--module-source-path src` | Tells Javadoc the source tree containing modules organized in directories by module name. |
| `--module m.docs` | Specifies the module to document. |
| `-d docs` | Sets the HTML output directory. |
| `-encoding UTF-8` | Reads Javadoc source files using UTF-8. |
| `-docencoding UTF-8`, `-charset UTF-8` | Generates HTML text and charset declaration in UTF-8. |
| `-Xdoclint:all` | Checks a range of Javadoc issues such as HTML syntax, links, completeness, and accessibility, catching errors before release. |
| `-quiet` | Suppresses progress messages; does **not** silence important warnings. |

**Verification result:** this example compiled under `--release 17` and generated Javadoc cleanly with `-Xdoclint:all` on OpenJDK 24.0.2; `module-summary.html` was actually produced. Thus, the primary Java and HTML snippets in this example are verified rather than predicted.

**Windows PowerShell:** place both `javac` and `javadoc` commands on **one line** or use PowerShell backticks for line continuation; `\` line continuations from Bash examples are not PowerShell continuation syntax. Do not mistakenly substitute `--module-path` for `--module-source-path` when Javadoc needs to read module sources.

## 7. Checking HTML with `doclint` Without Misreading the Results

`javadoc -Xdoclint:all` is a good choice for CI when verifying API documentation quality. Typical issue categories include:

- **HTML:** invalid tag names, mismatched open/close tags, invalid nesting, invalid entities.
- **Reference:** `{@link ...}` / `@see` pointing to elements that cannot be resolved cleanly.
- **Missing:** required descriptions within the scope `doclint` checks, such as parameter docs on public methods.
- **Accessibility:** structural flaws that make docs hard to navigate, such as invalid heading levels or tables lacking semantic markup.

However, `doclint` is **not a full HTML5 validator**, nor does it replace opening pages in a browser or running dedicated accessibility tools. A zero-error Javadoc run **does not prove** that the business prose is accurate, that every external URL is live, that images have useful `alt` text, or that pages read well on mobile screens.

HTML to avoid:

```java
/**
 * <p>Phần một.
 * <ul><li>Mục A
 * <li>Mục B</ul>
 * <h5>Chi tiết</h5>
 */
```

This can trigger structural or heading warnings. Use explicit closing tags and proper heading levels:

```java
/**
 * <p>Phần một.</p>
 * <h2 id="section-details">Chi tiết</h2>
 * <ul>
 *   <li>Mục A</li>
 *   <li>Mục B</li>
 * </ul>
 */
```

Although HTML5 rules allow omitting certain closing tags, **writing them explicitly in Javadoc** makes comments easier for maintainers to read and less error-prone to edit.

## 8. Tables, Links, and Accessibility

For tables explaining APIs, include a `<caption>` describing purpose and `<th>` elements identifying column/row headers:

```java
/**
 * <h2 id="module-capabilities">Năng lực</h2>
 * <table>
 *   <caption>Các API công khai</caption>
 *   <tr>
 *     <th scope="col">Package</th>
 *     <th scope="col">Chức năng</th>
 *   </tr>
 *   <tr>
 *     <td>{@code demo.api}</td>
 *     <td>Tra cứu lời chào</td>
 *   </tr>
 * </table>
 */
```

The table above is an **illustrative Javadoc snippet**. For complex relational data, consider adding `scope="row"` on row headers. Do not use tables purely for decorative column layout; let the standard doclet's CSS govern overall presentation.

Preferred way to link to Java documentation:

```java
/**
 * Xem {@link java.util.ServiceLoader ServiceLoader}.
 * <p>Thông tin chi tiết ở
 * <a href="https://docs.oracle.com/en/java/">
 * trang tài liệu Java chính thức</a>.</p>
 */
```

`{@link}` enables Java reference checking; `<a>` is suited for linking to external websites. **Do not** hardcode internal Javadoc paths like `../../api/Type.html` when `{@link}` can express the reference; HTML paths can shift if modules or packages are reorganized.

If documentation includes images (such as a module relationship diagram), provide alternative text describing the meaning of the image:

```html
<img src="doc-files/architecture.png"
     alt="Mô-đun m.docs xuất gói demo.api cho ứng dụng khách">
```

This is an **HTML fragment**; the actual image file must be supplied at the path where Javadoc will copy/package it. `doc-files/architecture.png` is just an example resource filename and does not exist by default in the sample project.

## 9. How HTML in `module-info.java` Differs from Package/Class Documentation

`module-info.java` is the documentation entry point for the entire module. It should answer: what the module does, what API it exports, who should call it, which modules/services it needs, and what limitations callers should know. Even though `javadoc` automatically lists JPMS directives, HTML descriptions remain valuable for explaining **their meaning**.

| Documentation Location | What to Focus On |
| --- | --- |
| `module-info.java` | Module role, overview, getting-started guidance, `requires`/`exports`/`uses`/`provides` relationships. |
| `package-info.java` | Package functional scope, data conventions, interaction flows across types. |
| `class`/`interface` comments | Type contract, usage preconditions, small examples, and related links. |
| `method` comments | Parameter meanings, return values, exceptions, preconditions/postconditions. |
| `doc-files/*.html` | Long guides, diagrams, algorithm walkthroughs, or multi-part documentation. |

A module should have a concise summary at the top and move longer content under `h2`/`h3` headings or supplementary pages. Avoid duplicating individual method descriptions into module Javadoc, which creates repetition and drift when code changes; linking from the module to types with `{@link}` is sufficient in most cases.

### Clear Example of `requires`/`exports` Without Mixing Syntaxes

```java
/**
 * Module xử lý hóa đơn.
 *
 * <h2 id="invoice-dependencies">Phụ thuộc</h2>
 * <p>Module dùng API logging của {@link java.logging/}.</p>
 *
 * <h2 id="invoice-api">API công khai</h2>
 * <p>Chỉ export package chứa contract dành cho client.</p>
 */
module example.invoice {
    requires java.logging;
    exports example.invoice.api;
}
```

This example illustrates the proper **boundary between description and declaration**; compiling it in practice requires package `example.invoice.api`. The reference `java.logging/` inside `{@link}` uses Javadoc's module-reference syntax. Do not write `requires java.logging;` **only** in HTML and expect JPMS to gain a dependency.

## 10. HTML5 Javadoc vs. New Markdown Syntax: Choosing for Your JDK Version

Since **JDK 23**, the standard doclet has also supported Markdown documentation comments using consecutive **`///`** comment lines; this is a **current** option where Markdown and occasional HTML can be used. However, projects that still support Java 9/11/17/21 cannot assume this Markdown syntax and continue building docs with those older `javadoc` versions.

Example **for JDK 23+ `javadoc` only**:

```java
/// Module cung cấp API lời chào.
///
/// ## Cách dùng
///
/// Gọi [Greeter][demo.api.Greeter] để lấy lời chào.
module m.docs {
    exports demo.api;
}
```

This is an **illustration of Javadoc Markdown syntax**—do not mix it directly into the Java 17 example module. When you must stay compatible with JDK 17/21, use `/** ... */` with HTML5 and inline tags `{@code}`/`{@link}` as demonstrated; that remains the standard approach. In `///` Markdown comments, headings start at `#`, unlike traditional module-level HTML comments which start at `<h2>`; the standard doclet translates Markdown heading levels to fit the output layout.

For **complex code snippets**, JDK 18+ also supports `{@snippet ...}` in Javadoc. If docs must be generated with JDK 17, use `<pre>{@code ...}</pre>` and verify escaping; do not put `{@snippet}` into a Javadoc 17 pipeline expecting support. Choose syntax based on the **JDK running the documentation generator**, which may differ from the runtime JDK used to deploy the application.

## 11. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `javadoc` reports `unexpected end tag` / `element not closed` | Incorrect tag nesting/closing. | Check HTML5 structure; explicitly close `<p>`, `<li>`, `<table>`, `<pre>`. |
| Text `List<String>` loses part of its text | Wrote raw `<String>` as HTML. | Use `{@code List<String>}` or `List&lt;String&gt;`. |
| Text `&&` renders abnormally | `&` starts an HTML entity. | Use `{@code a && b}` or `&amp;&amp;`. |
| Table of contents / heading hierarchy is broken | Used `<h1>` at module level or skipped levels `h2 → h5`. | At module/type level start with `h2`, increasing to `h3` as needed. |
| Java type link does not work | Hardcoded `href` is wrong or target type could not be resolved. | Use `{@link ...}`; enable `doclint` and configure module/source paths properly. |
| Module description is missing | Comment is not immediately before `module`, wrong module selected, or missing source. | Place `/** ... */` in the right spot; run `javadoc --module-source-path ... --module ...`. |
| Vietnamese text has garbled diacritics | Wrong file encoding or tool/output encoding. | Save in UTF-8; pass `-encoding`/`-docencoding`/`-charset UTF-8`. |
| Javadoc reports an error for `@param` on module | Block tag used in the wrong scope. | `@param` belongs on methods/constructors/type parameters; modules use `@since`/`@uses`/`@provides` as appropriate. |
| Table is hard to read with a screen reader | Missing caption or semantic headers. | Add `<caption>`, `<th scope="col">`, and clear row/column relationships. |
| HTML works in a browser but breaks in Javadoc | Content uses `<html>/<body>` or alters page-wide layout. | Write HTML5 fragments in comments; let the doclet generate the page template. |
| `javadoc -Xdoclint:all` succeeds yet page is hard to read | Doclint does not check all layout, UX, or accessibility aspects. | Open generated HTML in a browser and check with accessibility tools. |
| Using `///` on JDK 17 produces no description | Markdown comments were added in JDK 23. | On Javadoc 17, use traditional `/** ... */` HTML5 comments. |
| Long Javadoc contains code with `*/` | `*/` closes the Java comment before Javadoc parses it. | Move complex code to separate examples or escape/rephrase safely. |

## 12. Review Checklist Before Publishing Module Documentation

1. Place `/** ... */` immediately before `module` in `module-info.java`, opening with **one short, meaningful summary sentence**.
2. Use **HTML5 fragments**, separating paragraphs with `<p>` and starting headings at `h2`; avoid skipping heading levels arbitrarily.
3. For generics/expressions, use `{@code}` or `{@literal}`; in plain HTML text, escape `<` and `&`.
4. For multi-line code, use `<pre>{@code ...}</pre>` and ensure the content does not accidentally contain `*/`.
5. Link Java symbols with `{@link}`/`{@linkplain}`; link web pages with `<a href>` and descriptive link text.
6. Give tables `<caption>` and `<th>`; give images `alt` text; avoid decorative-only headings.
7. Place block tags (`@since`, `@see`, `@uses`/`@provides`) after the main description and only on valid element kinds.
8. Compile module sources with `javac`; run `javadoc -Xdoclint:all` to validate Javadoc contents.
9. Open `module-summary.html`, click through links, and inspect UTF-8 rendering, headings, tables, and preformatted code.
10. If the project spans multiple JDK versions, choose syntax compatible with the **JDK running `javadoc`**, not just the runtime JDK.

## 13. Knowledge Check

1. **In `module-info.java`, at which heading level should HTML descriptions start?**  
   At `<h2>` according to the standard doclet specification for traditional comments.

2. **Why is `/** Formats List<String> */` prone to errors?**  
   Because `<String>` can be parsed as an HTML tag. Write `{@code List<String>}` or escape it as `List&lt;String&gt;`.

3. **How do you generate a link to a Java type?**  
   Use `{@link package.Type}` or `{@linkplain package.Type label}` in the comment and make sure the referenced type is resolvable by the tool.

4. **Does a `/** ... */` comment right before `module` change `exports` permissions or `requires` dependencies?**  
   No. It is purely descriptive; only the directives inside the module body configure JPMS.

5. **What does a Javadoc table need to be understandable and accessible?**  
   At minimum, a descriptive `<caption>` and semantic `<th>` headers; use `scope` where appropriate.

6. **Why run `-Xdoclint:all` if a browser can still display the page?**  
   Because browsers auto-repair broken HTML; doclint catches markup errors, broken links, missing descriptions, and structural flaws early that are easy to miss visually.

7. **Can `///` completely replace `/** ... */` when building docs with JDK 17?**  
   No. Markdown doc comments (`///`) are supported starting in JDK 23; on JDK 17 you should use traditional comments.

## 14. Current Official References

- [JDK 26 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): HTML5, headings, escaping, inline/block tags, module documentation, and `///` Markdown syntax.
- [JDK 26 — The javadoc Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): `--module-source-path`, `--module`, `-Xdoclint`, encoding, and doc-generation options.
- [JDK 26 — javadoc Tool Guide](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/javadoc.html): content structure and guide to generating API docs with the standard doclet.
- [JDK 26 — Module System, java.lang.Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): modules and runtime reflection API (do not confuse with Javadoc content).
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` syntax introduced in JDK 23; use when the toolchain version supports it.
