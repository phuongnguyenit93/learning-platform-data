# Relationship Between Markdown, HTML, and Traditional Javadoc Comments

## 1. The Big Picture: Three Syntax Layers, One API Documentation Goal

**JEP 467 — Markdown Documentation Comments** was standardized in **JDK 23**. From then on, `javadoc`'s standard doclet supports both traditional `/** ... */` documentation comments and `///` Markdown documentation comments. This capability remains present in **JDK 24, 25 LTS, 26, and 27**; **no `--enable-preview` is needed**.

This lesson belongs to the **Javadoc Markdown** chapter in module `JAVA_VERSION_JAVA23`. The topic **“Relationship Between Markdown, HTML, and Traditional Javadoc Comments”** answers four questions: which syntax Java source uses; how the Javadoc parser interprets content; what structure generated HTML has; and which approach to choose on your current JDK.

API documentation has three distinct layers:

- **Documentation comment shell:** `/** ... */` or consecutive `///` lines. This determines which parser processes the description.
- **Markup language inside the description:** traditional style uses **HTML + text**; Markdown style uses **CommonMark + simple GFM pipe tables**, and **can still contain HTML**.
- **JavaDoc tags carrying Java semantics:** `@param`, `@return`, `@throws`, `{@link ...}`, `{@code ...}`, `{@inheritDoc}`, `{@snippet ...}`. They **work in both styles**, except inside regions treated as literal text such as Markdown code spans/fences.

Both documentation styles are turned by the standard doclet into **HTML**. Markdown is not an output format replacing `javadoc`'s HTML.

**Current usage direction:** prefer `///` when it makes paragraphs, lists, and code examples easier to read; keep `/** ... */` where existing comments are stable; use HTML inside `///` when needing captions, table structures, or HTML semantics that Markdown cannot express completely. Do not force an entire codebase to migrate all at once.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish traditional Javadoc, Markdown Javadoc, HTML, CommonMark, GFM, and JavaDoc tags.
2. Understand that `/** ... */` comments **do not automatically parse Markdown**, whereas `///` uses a Markdown parser.
3. Know that **both comment types can coexist in one source file**, while a declaration receives only **the single closest comment**.
4. Combine inline HTML and HTML blocks inside Markdown, avoiding placing Markdown inside an HTML block expecting it to render.
5. Convert paragraphs, emphasis, lists, links, code, headings, and tables from traditional style to Markdown.
6. Accurately preserve `@param`, `@return`, `@throws`, `{@link}`, and `{@inheritDoc}`.
7. Distinguish Java symbol reference links like `[String]` from code span text `String` and URL links.
8. Understand that Markdown `#` headings have their levels adjusted automatically by the doclet, unlike raw HTML headings.
9. Author `doc-files/*.md` docs, use `package-info.java`, and recognize support boundaries.
10. Run `javadoc -Xdoclint:all`, inspect generated HTML, and standardize a review workflow.

## 2. Quick Comparison of the Two Documentation Comment Styles

| Criterion | `/** ... */` (Traditional) | `///` (Markdown) |
| --- | --- | --- |
| Syntax shell | One block comment opening with `/**` and closing with `*/`. | Contiguous `///` lines before declaration. |
| Primary format | HTML 5, text, and Javadoc tags. | CommonMark, GFM pipe tables, HTML, and Javadoc tags. |
| Paragraphs | `<p>` or HTML structure. | Empty `///` line between paragraphs. |
| Emphasis | `<em>` and `<strong>`. | `*em*` and `**strong**`. |
| Inline code | `{@code text}` or `<code>text</code>`. | Backticks `code`; also supports `{@code ...}`. |
| Lists | `<ul><li>` and `<ol><li>`. | `- item` or `1. item`. |
| Link to Java element | `{@link java.util.List}`. | `[java.util.List]` or `{@link ...}`. |
| External URL | `<a href="...">...`. | `[text](https://...)` or HTML. |
| Headings | `<h2>`, `<h4>`: author sets exact level. | `#`, `##`: doclet adjusts level to fit the page. |
| Code blocks | `<pre>`/`{@snippet}` when appropriate. | Fenced/indented blocks or `{@snippet}`. |
| Tables | Full HTML table. | Simple GFM pipe table, or HTML. |
| Table with caption | HTML `<caption>`. | Prefer an HTML table. |
| JavaDoc block tags | `@param`, `@return`, `@throws`. | **Tags preserved unchanged**. |
| Output from standard doclet | HTML pages. | HTML pages. |
| Toolchain | Older JDKs still understand it. | `javadoc` **JDK 23+** or equivalent supporting tools. |

**Do not misinterpret:** JDK 23 introduced a **new writing style**, not a deprecation of the previous style. If a project continues using traditional comments, that does not make it obsolete.

### 2.1. Overall Pipeline

```mermaid
flowchart TD
    A["Java source declaration"] --> B{"Documentation comment style?"}
    B -->|"Traditional"| C["HTML + JavaDoc tags"]
    B -->|"Markdown"| D["CommonMark + HTML + JavaDoc tags"]
    C --> E["Standard javadoc doclet"]
    D --> E
    E --> F["Generated HTML pages"]
    F --> G["Browser / IDE / API website"]
    G --> H["Review semantics, links, accessibility"]
```

Distinguish **source code**, **parser**, **HTML output**, and **reader experience**. A comment that looks nice in an IDE is not guaranteed to render properly when the CI pipeline runs a different JDK or custom doclet.

## 3. Traditional `/** ... */` Comments and HTML

A traditional documentation comment must sit immediately before a Java declaration:

```java
/**
 * Sums two integers.
 *
 * <p>This is the second paragraph containing <strong>HTML</strong>.</p>
 *
 * @param left first addend
 * @param right second addend
 * @return sum, if no overflow occurs
 * @throws ArithmeticException if addition overflows
 */
public static int add(int left, int right) {
    return Math.addExact(left, right);
}
```

Key points:

- `<p>`, `<strong>`, `<em>`, `<ul>`, `<table>` are HTML markup.
- `{@code ...}`, `{@link ...}` are **inline JavaDoc tags**, not HTML tags.
- `@param`, `@return`, `@throws` are **block Javadoc tags**.
- Javadoc strips the `*` prefix in traditional style according to its own indentation rules.
- The `*/` sequence ends a Java block comment, so **it cannot be written verbatim inside** as arbitrary data.

### 3.1. Traditional Comments Do Not Automatically Support Markdown

```java
/**
 * This **very important** line contains Markdown asterisks.
 * This `value` line has backticks.
 */
public void sample() { }
```

This **is not equivalent** to writing `<strong>very important</strong>` and `{@code value}`. Traditional comments are interpreted as HTML/Javadoc and **do not activate CommonMark just because asterisks or backticks appear**.

To format properly while staying traditional:

```java
/**
 * This <strong>very important</strong> line uses HTML.
 * This {@code value} line uses an inline JavaDoc tag.
 */
public void sample() { }
```

Traditional Javadoc remains appropriate for libraries with long-standing documentation, complex HTML tables, or tooling that must support older compilers/Javadocs. On JDK 27 it is **not a deprecated legacy API**.

### 3.2. `/* ... */` Differs from `/** ... */`

```java
/* This is just an ordinary Java comment. */
private int counter;

/** This is a traditional documentation comment. */
public int counter() { return counter; }
```

One `*` versus two `*` characters after `/` determines how the compiler/doclet classifies the comment. Do not assume all block comments appear in Javadoc HTML.

## 4. Markdown `///`: Line Continuity and Indentation Preservation

Since JDK 23, contiguous Java line comments starting with `///` are recognized as Markdown documentation comments:

```java
/// Sums two integers.
///
/// This is a **Markdown** description:
///
/// - Operation uses `Math.addExact`.
/// - Addition detects overflow.
///
/// @param left first addend
/// @param right second addend
/// @return sum if valid
/// @throws ArithmeticException if overflow occurs
public static int add(int left, int right) {
    return Math.addExact(left, right);
}
```

Important rules:

1. Each line of the doc comment needs `///` after optional leading whitespace.
2. Blank lines **inside the documentation comment** must be written as their own `///`.
3. A plain blank line without `///` **breaks it into two distinct comments**.
4. After stripping the minimum common indentation, remaining whitespace **carries meaning** for Markdown lists, code blocks, and line breaks.
5. The comment must still sit immediately before the declaration, **before annotations and modifiers**.
6. A comment can contain both a main description and block tags, not merely plain Markdown prose.

### 4.1. Correct Example: Empty `///` Line

```java
/// First description.
///
/// Second description still belongs to the same comment.
///
/// @return result
public int answer() { return 42; }
```

### 4.2. Incorrect Example: Plain Blank Line Splits the Comment in Two

```java
/// This description is split from the section below.

/// Only this description is closest to the method.
/// @return result
public int answer() { return 42; }
```

When two groups exist, Javadoc uses only the comment closer to the declaration; the earlier part can become a **dangling documentation comment**. On supporting JDKs, run `javac -Xlint:dangling-doc-comments` to detect them.

### 4.3. Indentation Still Affects Content

```java
/// List:
///
/// - Level-1 item
///   - Level-2 item
///
///     Code indented inside the block.
public void nested() { }
```

Do not let a formatter strip all indentation/trailing spaces inside `///`, because Markdown relies on them for nesting and block types.

## 5. Both Comment Styles Can Coexist in One Java File

You can use a traditional comment on one method and Markdown on another:

```java
/**
 * Documentation version using <em>traditional HTML</em>.
 *
 * @return text
 */
public String oldStyle() { return "old"; }

/// Documentation version using *Markdown*.
///
/// @return text
public String newStyle() { return "new"; }
```

**You do not have to convert an entire repository to `///`.** On JDK 23–27, both styles are accepted by the standard doclet.

### 5.1. Only One Comment Takes Effect per Declaration

```java
/** First traditional comment. */
/// Second Markdown comment.
public void doWork() { }
```

Two comments **do not accumulate**. Only the comment closest to the declaration attaches to the method's documentation. When migrating from `/** ... */` to `///`, **transfer all meaningful content** and remove the old comment rather than stacking two comments expecting inheritance.

### 5.2. Comments Must Precede Annotations

```java
/// Describes converting the object to a string.
@Override
public String toString() {
    return "demo";
}
```

Correct: the comment precedes `@Override`. Placing the comment after `@Override` or between a modifier and the declaration can prevent attachment as intended. This is a general Javadoc placement rule, not a Markdown-specific bug.

## 6. Converting HTML Syntax to Markdown

The table below guides migration, **not a formula guaranteeing byte-for-byte identical DOM output**:

| Task | Traditional HTML/Javadoc | `///` Markdown |
| --- | --- | --- |
| Separate paragraphs | `<p>` | One empty `///` line. |
| Italics | `<em>text</em>` | `*text*`. |
| Bold | `<strong>text</strong>` | `**text**`. |
| Inline code | `{@code foo()}` / `<code>foo()</code>` | `foo()` between backticks. |
| Bullet list | `<ul><li>A</li><li>B</li></ul>` | `- A`, `- B`. |
| Numbered list | `<ol><li>...</li></ol>` | `1. ...`, `2. ...`. |
| HTTP link | `<a href="https://example.org">docs</a>` | `[docs](https://example.org)`. |
| API link | `{@link java.util.List}` | `[java.util.List]`. |
| API link, custom text | `{@linkplain java.util.List list}` | `[list][java.util.List]`. |
| Method heading | `<h4>Example</h4>` | `# Example` and the doclet adjusts automatically. |
| Code block | `<pre>` or `{@snippet}`. | `~~~java` fence or `{@snippet}`. |
| Small table | HTML `<table>`. | GFM pipe table. |
| Table with caption | HTML `<caption>`. | **Keep HTML**. |
| Contract tags | `@param`, `@return`, `@throws`. | **Keep unchanged**. |

Although Markdown cuts down repetitive HTML syntax, **raw HTML remains valid inside Markdown**. Do not convert all HTML if that HTML provides capabilities worth preserving.

### 6.1. Paragraphs Differ from Single Line Breaks

```java
/// Sentence on first line.
/// Sentence on second line is still the same paragraph.
///
/// Only this is the second paragraph.
public void paragraphs() { }
```

A regular newline in CommonMark does not necessarily turn into `<br>`. For prose documentation, prefer proper paragraphs instead of scattering `<br>` tags to force line breaks.

In traditional style:

```java
/**
 * This is the first paragraph.
 * <p>This is the second paragraph.</p>
 */
public void paragraphs() { }
```

When switching markup, inspect the generated HTML rather than merely counting lines in source.

## 7. JavaDoc Tags Stay Intact in Markdown

Common **inline tags**:

- `{@link ...}`: links to a Java symbol.
- `{@linkplain ...}`: links with text not forced into code font.
- `{@code ...}`: literal code.
- `{@literal ...}`: literal text.
- `{@inheritDoc}`: inherits documentation from a supertype.
- `{@snippet ...}`: code example with dedicated snippet support.
- `{@summary ...}`: helps define the opening summary sentence.
- `{@value ...}`: links/displays a constant field's value.

Common **block tags**:

- `@param`, `@return`, `@throws`/`@exception`.
- `@see`, `@since`, `@deprecated`.
- `@implSpec`, `@implNote`, and standard/custom tags supported by the doclet.

**Do not misunderstand:** Switching to Markdown does not turn `@param` into a bullet list item, nor does it invalidate `{@link}`.

### 7.1. Same Method Contract in Two Styles

Traditional:

```java
/**
 * Normalizes the input string.
 *
 * @param text string that must not be {@code null}
 * @return result with leading and trailing whitespace trimmed
 * @throws NullPointerException if {@code text} is {@code null}
 */
public static String normalize(String text) {
    return text.trim();
}
```

Markdown:

```java
/// Normalizes the input string.
///
/// @param text string that must not be `null`
/// @return result with leading and trailing whitespace trimmed
/// @throws NullPointerException if `text` is `null`
public static String normalize(String text) {
    return text.trim();
}
```

In the second example, `null` and `text` are wrapped in backticks in real content, forming code spans. Javadoc still processes the block tags as before.

### 7.2. Main Description Must Precede Block Tags

```java
/// Counts the number of elements.
///
/// @return total number of elements
/// This line continues @return's content,
/// and does not return to the main description.
public int count() { return 0; }
```

Once `@return` or `@param` begins, everything afterward is **tag content** until the next tag or the end of the comment. If you want an independent description paragraph, put it **before the first tag**.

### 7.3. `{@inheritDoc}` Supports Mixing Traditional and Markdown

```java
interface Processor {
    /**
     * Processes a string.
     *
     * @param value content
     */
    void process(String value);
}

final class ProcessorImpl implements Processor {
    /// {@inheritDoc}
    ///
    /// This implementation logs the received data.
    @Override
    public void process(String value) {
        System.out.println(value);
    }
}
```

Inheritance follows **method inheritance** rules rather than requiring parent and child to share the same comment format. Do not misuse `{@inheritDoc}` on methods without matching inherited documentation.

## 8. Link Syntax: URLs, Java Symbols, and Inline Code Are Not Alike

### 8.1. URL Links

```java
/// See [Java Documentation](https://docs.oracle.com/en/java/).
public void help() { }
```

This is a **Markdown URL link**. In traditional style, authors would write `<a href="...">...`.

### 8.2. Reference Links Automatically Recognize Java Symbols

```java
import java.util.List;

/// Returns a [List].
///
/// See also [String], [String#chars()], and [java.util.Map].
///
/// Can also write [a list][java.util.List].
///
/// @return list of names
public List<String> names() {
    return List.of("An", "Binh");
}
```

Explanation:

- `[List]` is a JavaDoc reference link to the type if resolved via import/package/context.
- `[String#chars()]` links to the method.
- `[a list][java.util.List]` uses custom prose, similar to `{@linkplain java.util.List a list}`.
- `[java.base/]` can link to a module, `[java.util]` to a package.
- `[text](https://...)` is a URL link, not an automatic symbol link.
- `List` inside backticks is just a **code span**, without creating a hyperlink.

Do not equate “looks like a class name” with “created a hyperlink.” In APIs, accurate links make documentation far more useful.

### 8.3. Escaping `[ ]` in Method Names Taking Arrays

A Java symbol reference to `String.copyValueOf(char[])` contains square brackets in type `char[]`. Inside a Markdown reference label, escape them per CommonMark:

```java
/// Call [String#copyValueOf(char\[\])] if holding a `char` array.
public void arrayLink() { }
```

Without escaping `[ ]`, the Markdown parser can misread the reference label boundary. When links fail to resolve, `-Xdoclint` and inspecting generated HTML catch the problem.

### 8.4. Explicit Reference Definitions Have Limited Scope

```java
/// Read the [team standard][guide].
///
/// [guide]: https://example.org/java-docs
public void seeGuide() { }
```

The `[guide]` definition must sit in **the same documentation comment**, not in another class/method's comment. A reference used in the main description cannot target a definition sitting inside `@return` or another tag. In the first summary sentence, avoid relying on user-defined reference labels defined later; use an inline link when needed.

## 9. HTML Inside `///`: Inline HTML Differs from HTML Blocks

Markdown Javadoc **allows embedding HTML**. That does not mean every combination of HTML and Markdown parses the same way.

### 9.1. Inline HTML

```java
/// Area measured in m<sup>2</sup>.
///
/// <span class="note">Note for readers.</span>
public void area() { }
```

Inline HTML suits HTML elements lacking a clean, concise Markdown equivalent. Keep it simple, avoiding complex inline CSS coupled tightly to a Javadoc theme.

### 9.2. Markdown Does Not Parse Inside an HTML Block

```java
/// <div>
/// **This line inside an HTML block is not parsed as Markdown strong.**
/// </div>
///
/// **This line** sits outside the HTML block and becomes Markdown strong.
public void mixed() { }
```

Per **CommonMark HTML block** rules, Markdown syntax inside an HTML block is treated as raw text rather than turning into `<strong>` or a Markdown list. Therefore **never put `**bold**` or pipe tables inside `<div>`/`<table>` expecting the doclet to interpret them**.

To put a list inside an HTML block, write an HTML list:

```java
/// <div>
/// <ul>
/// <li>Step one</li>
/// <li>Step two</li>
/// </ul>
/// </div>
public void htmlList() { }
```

Or drop the HTML block and use a Markdown list:

```java
/// Steps:
///
/// - Step one
/// - Step two
public void markdownList() { }
```

### 9.3. Do Not Nest a GFM Table Inside `<table>`

**Wrong purpose**:

```java
/// <table>
/// | Name | Value |
/// | --- | --- |
/// | A | 1 |
/// </table>
public void wrongTable() { }
```

This does not build an HTML table with rows/columns matching the GFM table, because the parser is inside an **HTML block**. Write either a **pure GFM table** or a **pure HTML table**.

### 9.4. Raw HTML Must Be Reviewed

Whether using traditional or Markdown style:

- Write valid, semantic HTML 5.
- Avoid creating `id`s colliding with JavaDoc-generated anchors.
- Check links, heading hierarchy, captions, and screen-reader support.
- Never embed HTML/JS sourced from unvetted data.
- Do not assume the standard doclet automatically fixes/sanitizes all broken HTML.

**`javadoc` is not a full HTML validator.** Doclint helps catch errors, yet always inspect HTML output when raw markup is present.

## 10. Headings: Markdown `#` Levels Differ from Raw HTML `<h2>`

In traditional HTML documentation comments, the specification recommends:

- For module/package/type descriptions, headings inside comments start at **`<h2>`**.
- For method/constructor/field descriptions, headings start at **`<h4>`**.
- For standalone HTML pages in `doc-files`, headings may start at **`<h1>`**.

Those are heading levels inside the **generated HTML page**, where the standard doclet has already emitted headings for the module/class/method.

### 10.1. Traditional Method Comment

```java
/**
 * Computes length.
 *
 * <h4>Example</h4>
 * <p>Call this method from the client application.</p>
 */
public int length() { return 1; }
```

### 10.2. Markdown Method Comment

```java
/// Computes length.
///
/// # Example
///
/// Call this method from the client application.
///
/// ## Note
///
/// This is sub-heading content.
public int length() { return 1; }
```

Inside `///`, Markdown headings **start at `#` for the top-level heading**; Javadoc shifts it to the right heading level when generating HTML. **Do not mechanically turn `<h4>` into `####`**, because the doclet already adjusts for context.

### 10.3. HTML Headings Inside Markdown

```java
/// Computes length.
///
/// <h4>HTML Example</h4>
/// <p>Raw HTML heading whose level is chosen by the author.</p>
public int length() { return 1; }
```

Raw `<h4>` **is not adjusted like Markdown `#`**. The author must ensure a proper heading hierarchy manually. When creating anchors to headings, inspect the generated HTML rather than hardcoding IDs before seeing actual output.

## 11. Tables: Simple GFM, HTML When Accessibility Demands It

### 11.1. GFM Pipe Table

```java
/// Result codes:
///
/// | Code | Meaning |
/// | --- | --- |
/// | 200 | Success |
/// | 404 | Not found |
public void codes() { }
```

Simple GFM pipe tables are supported by the standard doclet in `///`. They suit small tables with minimal nested content and no merged cells.

### 11.2. HTML Table with `<caption>` and Headers

```java
/// Result codes:
///
/// <table>
/// <caption>Status codes and meanings</caption>
/// <thead>
/// <tr><th scope="col">Code</th>
///     <th scope="col">Meaning</th></tr>
/// </thead>
/// <tbody>
/// <tr><td>200</td><td>Success</td></tr>
/// <tr><td>404</td><td>Not found</td></tr>
/// </tbody>
/// </table>
public void codes() { }
```

Per the Oracle Javadoc Guide, **GFM tables lack captions and several accessibility capabilities**. When documentation requires `<caption>`, `scope`, merged cells, multi-row headers, or specialized table semantics, an HTML table is the right choice.

**Markdown and HTML complement one another**—the new style does not force discarding all old mechanisms.

## 12. Code Spans, Code Fences, and `{@snippet}`

### 12.1. Inline Code Differs from JavaDoc Links

Traditional:

```java
/**
 * Call {@code Math.max(a, b)} to get the larger number.
 */
public void explain() { }
```

Markdown:

```java
/// Call `Math.max(a, b)` to get the larger number.
public void explain() { }
```

In the Markdown sentence above, `Math.max(a, b)` is wrapped in backticks in the source file, creating a **code span**. It does not generate a JavaDoc link automatically. To link, use `[Math#max(int, int)]` or `{@link Math#max(int, int)}`.

### 12.2. Fenced Code Blocks

```java
/// Example:
///
/// ~~~java
/// int larger = Math.max(5, 9);
/// System.out.println(larger); // 9
/// ~~~
public void example() { }
```

Fences can use **three backticks** or **three tildes**. Info string `java` indicates the snippet's language; **there is no guarantee every Javadoc output automatically syntax-colors like an IDE**. CSS/scripts may be added per doclet/site configuration.

### 12.3. JavaDoc Tags Inside Code Spans/Fences Are Literal

```java
/// Tag syntax is *displayed* only, not processed:
///
/// `{@link java.lang.String}`
///
/// ~~~text
/// {@link java.lang.String}
/// @Override
/// ~~~
///
/// Real link sits outside the code block: [String].
public void tagLiteral() { }
```

Inside a Markdown code span or fenced/indented code block, `{@link ...}` or `@Override` **is not recognized as a JavaDoc tag**. This is a practical advantage when documenting examples of Javadoc syntax itself.

### 12.4. `{@snippet}` Has Its Own Value

`{@snippet ...}` was standardized in **JDK 18 (JEP 413)** and remains usable in both traditional and Markdown documentation comments. It helps when needing:

- Links inside code snippets to API elements.
- Highlights/regions/replacements.
- External snippet sources, suited for catching drift against real code.
- Structured presentation of complex example programs.

Fenced code blocks are simple, yet **are not automatically compiled/verified by the compiler**. Do not treat a `java` code fence as a unit test.

### 12.5. `*/` Sequences in Examples

A traditional block comment terminates if literal `*/` appears. In Markdown `///`, because each line is a Java line comment, you can write:

```java
/// Pattern example:
///
/// ~~~text
/// .*/
/// ~~~
public void pattern() { }
```

The `.*/` sequence does not close `///`. This is a practical benefit when documenting regexes, globs, or source snippets containing Java comments.

## 13. Escaping and JavaDoc Tag Parsing Boundaries

### 13.1. An `@` at Line Start Can Become a Block Tag

A block tag such as `@param` appears at the start of a content line after stripping the comment prefix/whitespace. To write literal `@something` at the start of a line, use a code fence or HTML entity `&#064;` instead of hoping Javadoc ignores it as a tag.

```java
/// This is the description.
///
/// @param user the user
/// @return result
public String hello(String user) {
    return "Hello " + user;
}
```

Description lines **after `@return`** continue `@return`'s section rather than returning to the main description before the end of the comment.

### 13.2. Escaping Is Not Identical

- **Markdown `///`**: CommonMark supports punctuation escapes, code spans, code fences, and HTML entities.
- **Traditional `/** ... */`**: JavaDoc has contextual escapes such as `@@`, `@/`, and `@*` for special cases.
- **Both**: can use HTML entities like `&lt;`, `&gt;`, `&amp;`, and `&#064;` when needed.
- **Java source**: whether traditional or Markdown, documentation must still live inside **valid Java comments**.

Do not replace escapes via simple search-and-replace without re-verifying parsing semantics.

### 13.3. HTML and Documentation Security

Raw HTML is useful yet also introduces accessibility/markup mistakes or risks if doc inputs come from untrusted sources. The standard doclet **does not guarantee automatically sanitizing or fixing** HTML that may contain executable content. When publishing public API docs, review embedded scripts/styles/external resources per your organization's security policy.

## 14. Standalone Java Example: One Class with Both Styles

Create **`src/lesson/docs/DocStyles.java`** in your practice directory:

```java
package lesson.docs;

import java.util.List;

/// # Arithmetic Operations Suite
///
/// Example class using **Markdown Javadoc**.
///
/// See [List] and [Math#multiplyExact(int, int)].
///
/// <span class="note">Inline HTML note.</span>
public final class DocStyles {

    private DocStyles() {
    }

    /**
     * Doubles an integer.
     *
     * <p>This method uses <strong>traditional HTML</strong>.</p>
     *
     * @param value input integer
     * @return doubled result
     * @throws ArithmeticException if overflow occurs
     */
    public static int traditionalDouble(int value) {
        return Math.multiplyExact(value, 2);
    }

    /// Doubles an integer.
    ///
    /// This method uses **Markdown**, while still having a
    /// [link to the traditional method][#traditionalDouble(int)].
    ///
    /// # Example
    ///
    /// ~~~java
    /// int result = DocStyles.markdownDouble(21);
    /// System.out.println(result); // 42
    /// ~~~
    ///
    /// | Input | Result |
    /// | --- | --- |
    /// | 21 | 42 |
    ///
    /// @param value input integer
    /// @return doubled result
    /// @throws ArithmeticException if overflow occurs
    public static int markdownDouble(int value) {
        return Math.multiplyExact(value, 2);
    }

    /// Prints results of **two differently documented methods**.
    ///
    /// @param args command-line arguments, unused
    public static void main(String[] args) {
        System.out.println(traditionalDouble(21));
        System.out.println(markdownDouble(21));
    }
}
```

Key takeaways:

- The class uses `///`; the first method uses `/** ... */`; the second uses `///`.
- `@param`, `@return`, and `@throws` preserve identical contracts.
- `[Math#multiplyExact(int, int)]` is a JavaDoc symbol link.
- `[link to the traditional method][#traditionalDouble(int)]` demonstrates alternate link text.
- `<span>` is valid inline HTML inside Markdown.
- `# Example` is a Markdown heading whose level is adjusted automatically by the doclet.
- The GFM table and code fence sit inside the Markdown method comment without extra libraries.
- No `--enable-preview` needed because JEP 467 is final.

### 14.1. Compile and Run

With JDK 23 or newer:

```bash
java --version
javac --version
javadoc --version

javac --release 23 -d build/classes \
  src/lesson/docs/DocStyles.java

java -cp build/classes lesson.docs.DocStyles
```

Expected:

```text
42
42
```

Paths are examples for Bash/Linux/macOS; on Windows PowerShell, put the command on one line. `javac --release 23` selects the Java 23 language/API/class-file target, **not a flag enabling Markdown**.

### 14.2. Generate Javadoc HTML with the Standard Doclet

```bash
javadoc -d build/docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  src/lesson/docs/DocStyles.java
```

After generating docs, open the typical page:

```text
build/docs/lesson/docs/DocStyles.html
```

Inspect visually:

1. Both methods have descriptions.
2. `@param`/`@return`/`@throws` appear under the right method.
3. Links to `Math.multiplyExact` and `traditionalDouble` go to accurate destinations.
4. The code fence, table, and paragraphs display properly.
5. The Markdown heading inside the method **did not become a page-level HTML `<h1>`**.
6. Inline HTML `<span>` renders properly.
7. Zero warnings/errors for JavaDoc tags or unresolved links.

**Distinction to keep clear:** use JDK 23+ `javadoc` to read `///`; if an application must run on Java 21, a newer compiler can still compile source with **`--release 21`** when source and dependencies only use Java 21 APIs. This is a **tooling** capability, and does not make Java 23 a mandatory minimum runtime just because of `///` docs.

## 15. `package-info.java` and `doc-files/*.md`

Javadoc does not only document classes and methods. Package documentation belongs in `package-info.java`, while multi-page guides can live in `doc-files`.

### 15.1. Package Documentation

Create **`src/lesson/docs/package-info.java`**:

```java
/// # Example Package
///
/// Provides methods for learning **JavaDoc Markdown**.
///
/// See [lesson.docs.DocStyles].
package lesson.docs;
```

This applies `///` right before the package declaration. No need to go back to historical `package.html` just for a package overview paragraph.

### 15.2. Standalone Markdown Page

Example structure:

```text
src/
└── lesson/
    └── docs/
        ├── DocStyles.java
        ├── package-info.java
        └── doc-files/
            └── guide.md
```

Contents of `guide.md`:

```markdown
# Usage Guide

This document is standalone Markdown, needing no `///` prefix.

- Call `DocStyles.traditionalDouble(21)`.
- Call `DocStyles.markdownDouble(21)`.

Read more in [Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/).
```

The standard doclet supports **`doc-files/*.md` and `doc-files/*.html`**. Markdown files are processed as Markdown documentation; the **title** is inferred from the first heading. JavaDoc tags can be processed in these files per doclet rules.

**Do not assume a root `README.md` is automatically imported into Javadoc.** Files must sit under `doc-files` or use appropriate options/doclets. **Pandoc-style YAML front matter is not supported by the standard doclet.**

## 16. Migration Workflow from Traditional to Markdown

There is no reason to convert all source code at once. Migration should proceed selectively where benefits are clear:

1. Record the **JDK of `javadoc`/IDE/CI**. Using `///` requires JDK 23+ support.
2. Generate **baseline HTML** of traditional comments before editing.
3. Convert simple markup: `<p>` → empty `///` line, `<em>` → `*...*`, `<strong>` → `**...**`.
4. Convert lists to Markdown when lacking complex nested HTML semantics.
5. Keep `@param`, `@return`, `@throws`, `@implSpec`, `{@inheritDoc}`, and key tags.
6. Convert API links selectively: `{@link SomeClass}` → `[SomeClass]` when resolvable, otherwise keep the JavaDoc tag.
7. Keep HTML tables with captions/semantic headers; do not stuff a GFM table inside `<table>`.
8. Adjust headings to **Markdown `#`**, without mechanically copying `<h4>` to `####`.
9. Use code fences for simple examples; keep `{@snippet}` when specialized features are needed.
10. Verify escaped HTML entities, raw HTML blocks, and `*/` inside example code.
11. Run `javadoc -Xdoclint:all`, inspect generated HTML, links, headings, tables, and code.
12. Review changes in **small verifiable diffs**, never mixing with unrelated code refactors.

### 16.1. When Not to Convert

Keep traditional comments when docs are short and already clear, when the project still runs older doclets, or when tightly controlled complex HTML tables are used. **`/** ... */` is not deprecated just because `///` exists.** The goal is accurate, maintainable, testable documentation—not hitting 100% `///`.

## 17. Testing Javadoc Quality in CI

**Successful Java compilation** does not prove documentation renders properly or links are valid. Include checks:

```bash
# Compiler: catch comments not attached to a declaration.
javac -Xlint:dangling-doc-comments \
  -d build/classes src/lesson/docs/DocStyles.java

# Javadoc: check tags and many HTML issues.
javadoc -Xdoclint:all \
  -encoding UTF-8 \
  -d build/docs \
  src/lesson/docs/DocStyles.java
```

**Do not use `-Xdoclint:none` to hide warnings and pretend documentation is fine.** When tools report errors, read the cause and fix the source. Since Javadoc does not catch every kind of HTML/Markdown issue, add **visual review** and accessibility/link checks.

| Item | How to Check | Why |
| --- | --- | --- |
| Doc comment attached | `-Xlint:dangling-doc-comments` and generated HTML. | Misplaced comments are ignored. |
| Summary and blocks | Check opening sentence, paragraphs/lists. | Markdown line breaks differ from HTML `<p>`. |
| Java symbol links | Open `[Class]`/`{@link}` in output. | Unresolved names become broken references. |
| HTML blocks | Check whether `<div>`/`<table>` displays raw text or markup. | Markdown does not parse inside HTML blocks. |
| Headings | Check hierarchy on types/methods/fields. | Raw HTML levels differ from doclet-adjusted Markdown levels. |
| Tables | GFM vs. HTML captions/headers. | Accessibility differs. |
| Code samples | Check indentation, literal tags, and content. | Source snippets can render wrongly or go stale. |
| `doc-files/*.md` | Check generated pages and navigation. | Wrong directory yields missing docs. |
| Raw HTML | HTML 5, IDs, and scripts. | Doclet does not auto-sanitize/fix all mistakes. |
| Cross-JDK | JDK 23/25/27 if project requires. | Output and diagnostics can vary by toolchain. |

A pipeline can use **JDK 25 LTS to generate Markdown Javadoc** while Java code is built with **`--release 21`** and tested on Java 21. Document toolchain versions so Javadoc capabilities are never confused with class-file targets.

## 18. Common Misconceptions

| Misconception / Symptom | Explanation |
| --- | --- |
| “Markdown replaced `/** ... */` in JDK 23.” | False: both remain supported through JDK 27. |
| “Writing `**bold**` in a traditional comment becomes HTML strong.” | Markdown is not automatically parsed inside traditional comments. |
| “`///` is just an ordinary Java comment ignored by Javadoc.” | Since JDK 23, contiguous `///` before a declaration is a Markdown doc comment. |
| “A blank line without `///` still belongs to the same doc comment.” | False: it breaks the comment; only the comment closest to the declaration takes effect. |
| “Two consecutive comments are combined by Javadoc.” | False: each declaration receives only the closest comment. |
| “`@param` is no longer needed inside `///`.” | False: Javadoc tags retain their contract role. |
| “`{@link}` inside a code fence still becomes a link.” | False: literal code does not parse tags. |
| “`<div>**bold**</div>` definitely renders bold.” | No; Markdown does not parse inside an HTML block. |
| “Wrapping a GFM table in `<table>` builds a valid HTML table.” | False: Markdown inside an HTML block does not generate rows. |
| “GFM tables always cover captions and accessibility.” | No; use an HTML table when those are required. |
| “`#` in method docs emits literal HTML `<h1>`.” | No: Javadoc adjusts levels automatically. |
| “`<h4>` gets adjusted like a Markdown heading.” | Raw HTML heading levels are set directly by the author. |
| “Backticks around `String` link to the API.” | No: that is a code span; use `[String]` or `{@link String}`. |
| “`[String]` always resolves everywhere.” | Symbol resolution depends on imports/package/context. |
| “Putting `java` on a code fence guarantees syntax highlighting.” | Not guaranteed; depends on styles/scripts/site. |
| “`{@inheritDoc}` forces parent and child to share comment styles.” | No; traditional and Markdown can be mixed between supertype and subtype. |
| “`README.md` automatically appears in Javadoc.” | No; use `doc-files/*.md` or explicit options. |
| “YAML front matter works in `doc-files/*.md`.” | Not supported by the standard doclet. |
| “Passing compilation guarantees Javadoc HTML is accurate.” | Requires `javadoc -Xdoclint:all` and output review. |
| “Markdown Javadoc requires `--enable-preview`.” | False: JEP 467 is final since JDK 23. |
| “The standard doclet sanitizes all untrusted HTML.” | No such guarantee; review is mandatory. |

## 19. Exercises and Checklist

### 19.1. Practice Exercises

1. Create two methods with the same contract—one traditional and one Markdown—and compare generated HTML.
2. Write `**strong**` inside a traditional comment; compare against `<strong>`.
3. Convert three traditional `<p>` tags into Markdown paragraphs using empty `///` lines.
4. Put a plain blank line between two `///` groups and observe the dangling comment warning.
5. Add `@param`, `@return`, `@throws` to a Markdown method and verify the doclet processes all of them.
6. Place `{@link String}` inside a code span and outside a code span; compare literal vs. link.
7. Convert `{@link java.util.List}` to `[java.util.List]` and inspect the output.
8. Create a link to `String.copyValueOf(char[])` with escapes inside the Markdown reference label.
9. Place `**bold**` inside `<div>` vs. outside an HTML block; compare rendering.
10. Convert a two-column HTML table to a GFM pipe table, then add a caption requirement so HTML is chosen.
11. Compare Markdown heading `#` against traditional method heading `<h4>`.
12. Write a `~~~java` code fence containing an example with `*/`.
13. Write a traditional interface and a Markdown implementation using `{@inheritDoc}`.
14. Move a doc comment below `@Override` and observe loss of attachment to the declaration.
15. Create `package-info.java` and `doc-files/guide.md`, then generate package docs.
16. Put a Markdown reference label definition in another comment, then fix it to sit in the same comment.
17. Compare using a code fence against `{@snippet}` in a tutorial excerpt.
18. Run `javadoc -Xdoclint:all` on JDK 25 or 27 and fix every meaningful diagnostic.
19. Plan migrating 100 traditional comments: pick scope, review links/HTML/code, and preserve tags.
20. Propose a reviewer checklist for modified comments: placement, syntax, links, tags, HTML blocks, and accessibility.

### 19.2. Pre-Release Documentation Checklist

- [ ] `javadoc` tool is JDK **23+** when `///` is used.
- [ ] Understand `/** ... */` remains supported and is not removed.
- [ ] Do not expect Markdown inside traditional comments to parse automatically.
- [ ] `///` sequences are contiguous; internal blank lines are written as `///`.
- [ ] Comments sit before annotations/modifiers of the declaration.
- [ ] No two documentation comments precede one declaration expecting combined content.
- [ ] Contract tags `@param`/`@return`/`@throws` are complete and match signatures.
- [ ] Distinguished `[Class]` API links from `Class` code spans.
- [ ] Links and reference definitions are in proper scope.
- [ ] Markdown headings use `#` and HTML headings use intentional levels.
- [ ] Markdown is not placed inside HTML blocks when it should be parsed.
- [ ] HTML tables include `<caption>`/headers when accessibility requires them.
- [ ] Code spans/fences keep literal content without accidentally triggering tags.
- [ ] `doc-files/*.md` sit in the right place without YAML front matter.
- [ ] `javadoc -Xdoclint:all` passes and generated HTML has been reviewed.
- [ ] Avoid unreviewed raw HTML/scripts in public docs.
- [ ] Do not use `--enable-preview` for Markdown Javadoc final since JDK 23.

## 20. Official Sources and Key Takeaways

### 20.1. Specifications and Guides

- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): JDK 23 final.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): original guide.
- [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): **current** guide on `///`, HTML, headings, links, tables, and `doc-files`.
- [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): cross-reference for traditional `/** ... */`, Markdown `///`, JavaDoc tags, and parsing rules.
- [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): reference at the time JEP 467 launched.

### 20.2. Related Tools and Syntax

- [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): standard doclet, doclint, and dangling comments.
- [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments`.
- [OpenJDK JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): `{@snippet}` support for code examples.
- [CommonMark Specification](https://spec.commonmark.org/): HTML blocks, inline syntax, links, whitespace, and escapes.
- [GitHub Flavored Markdown Tables](https://github.github.com/gfm/#tables-extension-): simple pipe tables.
- [Oracle JDK 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html): overview of current Javadoc usage.

### 20.3. Conclusion

**Remember:** Since **JDK 23**, you can use **`///` Markdown Javadoc** alongside **`/** ... */` traditional Javadoc**. Traditional uses **HTML + JavaDoc tags**, while Markdown uses **CommonMark + GFM pipe tables + HTML + JavaDoc tags**. Both can **coexist in one Java file**, though **a declaration takes only the single closest comment**, never accumulating them. Use Markdown for readable paragraphs, lists, code, links, and headings; use HTML when needing semantic tables/captions or constructs absent from Markdown. **Markdown does not parse inside HTML blocks**; `#` adjusts heading levels automatically, unlike raw HTML `<h4>`. `@param`, `@return`, `@throws`, and `{@inheritDoc}` keep their roles. On JDK 25 LTS / JDK 27, run the right `javadoc`, enable `-Xdoclint:all`, inspect resulting HTML, and migrate **selectively** without treating traditional comments or HTML as obsolete.
