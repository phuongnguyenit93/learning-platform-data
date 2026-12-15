# Headings, Paragraphs, Lists, and Simple Tables in Javadoc Markdown

## 1. Why Learn Javadoc Markdown on Modern Java?

**Javadoc Markdown** lets you write API documentation comments directly beside Java code using readable Markdown syntax: `#` for headings, blank lines for paragraphs, `-` or `1.` for lists, and `|` for tables. **JEP 467 — Markdown Documentation Comments** entered **Java 23 as a standard feature**, not preview. This capability remains valuable when writing libraries, SDKs, and API documentation on newer JDKs.

This lesson belongs to the **Javadoc Markdown** chapter of module **`JAVA_VERSION_JAVA23`**. The module examines improvements around Java 23 that remain useful for modern Java, especially tooling and documentation. Therefore, the lesson focuses on **stable syntax**, without assuming legacy tool behavior or non-standard Markdown extensions by default.

After this lesson, you will be able to:

1. Distinguish `///` documentation comments from `//` and `/** ... */`.
2. Write **ATX headings** (`#`, `##`) and **setext headings** (`===`, `---`), understanding heading-level rules in generated Javadoc pages.
3. Create **separate paragraphs**, breaks within the same paragraph, emphasis, and inline code without accidentally splitting comments.
4. Create **unordered**, **ordered**, and **nested** lists, and know when to use lists instead of tables.
5. Write **simple GFM pipe tables**; understand limitations around captions and accessibility.
6. Combine Markdown with JavaDoc tags such as `@param`, `@return`, `@since`, and Java API links.
7. Generate HTML using `javadoc`, inspect output yourself, and recognize common errors.
8. Apply this knowledge on current JDKs **without enabling preview** and without confusing Javadoc Markdown with ordinary Markdown files.

### 1.1. Version Milestone: Standardized Feature

| Technology | Java 23 | Java 24–27 | Recommended Practice |
| --- | --- | --- | --- |
| **Markdown documentation comments `///`** | **Standardized in JEP 467** | Continues to be supported | Use directly in Java source |
| **CommonMark headings, paragraphs, lists** | Supported by standard doclet | Remains valid | Use standard Markdown syntax, inspect real output |
| **Simple GFM pipe tables** | Supported | Continues to be supported | Use for small tables without captions/complexity |
| **`@param`, `@return`, `{@link}`** | Work inside Markdown docs | Still supported | Keep API contracts clear |
| **HTML tables with caption/scope** | Still embeddable when needed | Still the right choice | Use when tables need enhanced accessibility |

**No need** for `--enable-preview`, `--source 23`, or `--add-modules` just to use `///` Javadoc Markdown on **JDK 23 and newer**. Even if another program uses a preview feature, that is a **separate** decision of that program.

> **Long-term principle:** API comments are part of a library's usage contract. Prioritize accurate content, navigable headings, short paragraphs, clear lists, and well-structured tables. Markdown makes writing easier, yet **does not automatically prove documentation is complete, accessible, or accurate**.

## 2. Basic Structure of `///` Documentation Comments

### 2.1. Three Comment Styles Are Not Equivalent

```java
/// Describes the class with **Markdown** Javadoc.
public class CommentStyles {
    // Ordinary Java source comment; does not produce API docs.
    private final int first = 1;

    /** Traditional Javadoc: a simple method description. */
    public int traditional() {
        return first;
    }

    /// Markdown Javadoc: a method using `code` and **emphasis**.
    public int modern() {
        return first;
    }
}
```

Inside `/** ... */`, `#`, `-`, and `|` **do not automatically turn into Markdown under `///` rules**. Conversely, every line belonging to a Markdown documentation comment must start with **`///`** and the lines must be **contiguous**.

### 2.2. Empty `///` Lines Differ from True Blank Lines

Correct:

```java
/// Returns a greeting to a user.
///
/// This second paragraph describes how the user name is rendered.
///
/// - Works without any network call.
/// - Does not modify input data.
public final class GreetingGuide { }
```

**The `///` line in the middle** represents a **blank line inside the same documentation comment**. It helps Javadoc/Markdown recognize boundaries between two paragraphs and before a list.

Incorrect:

```java
/// This first part may become a dangling documentation comment.

/// This second part is the one adjacent to the declaration.
class BrokenBlankLine { }
```

Because of a **completely blank line not starting with `///`**, the two `///` groups are split; typically **only the group closer to the declaration** is used for docs, while the earlier part is ignored. Do not treat successful Java compilation as proof that full Javadoc was preserved.

### 2.3. Doc Comments Must Sit in the Right Position

```java
/// Describes the API element immediately below.
public class LocatedComment {
    /// Returns a constant.
    public int answer() {
        return 42;
    }
}
```

Documentation comments attach to the **following declaration** such as a module, package, type, method, constructor, or field; do not place them arbitrarily between statements expecting `javadoc` to generate docs. Each declaration has **one** recognized documentation comment; if multiple comments precede a declaration, only the valid comment closest to the declaration is used.

### 2.4. CommonMark + JavaDoc-Specific Extensions

The standard doclet uses **CommonMark** for Markdown content, adding:

- JavaDoc **inline tags**, e.g., `{@code value}`, `{@link java.util.List}`.
- JavaDoc **block tags**, e.g., `@param`, `@return`, `@throws`.
- Java-API-aware links, e.g., `[String]` or `[java.util.List]`.
- **Simple tables using GitHub Flavored Markdown syntax** (GFM), though this does not mean **every GFM extension** is supported as in a GitHub README.

Thus, this lesson uses **CommonMark for most content** and **GFM pipe tables** specifically for tables. Do not add extensions specific to another Markdown renderer expecting Java's standard doclet to behave identically.

## 3. Headings: Navigation Rather Than Decoration

### 3.1. ATX Headings: From `#` to `######`

In Markdown Javadoc, the following syntax creates headings:

```java
/// Provides utility operations for formatted reports.
///
/// # Overview
/// General behavior and terminology appear here.
///
/// ## Inputs
/// Description of accepted inputs.
///
/// ## Outputs
/// Description of generated values.
///
/// ### Exceptional cases
/// Description of unusual conditions.
public final class ReportGuide { }
```

**How to read:**

| Markdown in `///` | Logical Meaning | Usage Rule |
| --- | --- | --- |
| `# Overview` | **Level 1** heading in Markdown comment | First level of comment content |
| `## Inputs` | **Level 2** heading | Subsection under level 1 |
| `### Details` | **Level 3** heading | Detailed section under level 2 |
| `#### Examples` | Level 4 heading | Use only when content is sufficiently deep |
| `###### Notes` | Level 6 heading | Usually avoid overly nested docs |

In **Markdown documentation comments**, headings should **start at level 1** and increase according to the comment's content structure. When generating HTML, **the standard doclet adjusts the heading level** to fit the comment's position (class, method, package, etc.) on the API page; **do not start at `##` or `####` yourself just because the outer Javadoc page already has an `h1`**. This is an important difference from writing raw HTML headings.

For example, `/// # Overview` in a class comment does not necessarily emit `<h1>`: the doclet maps it to the appropriate heading level in the class page.

### 3.2. Space After `#`

```java
/// # Valid heading
/// ## Also valid
///
/// #InvalidAsHeading
/// This line is plain text, not an ATX heading.
class HeadingSyntax { }
```

To form an ATX heading with `#`, **there must be appropriate whitespace after `#`**. Do not confuse `#tag` inside a paragraph with a heading.

### 3.3. Setext Headings

CommonMark also allows placing equals signs or hyphens beneath a line of text:

```java
/// Operational notes
/// =================
///
/// Constraints
/// -----------
///
/// This section describes the constraints.
class SetextGuide { }
```

`===` creates a level-1 equivalent heading, while `---` under a line of text creates a level-2 equivalent heading. **This is not merely a horizontal rule** when the preceding line qualifies as heading text. During reviews, check whether someone accidentally turned prose into a heading.

### 3.4. Headings Should Follow the Opening Summary Sentence

```java
/// Formats a report summary for display.
///
/// # Usage
/// Call the formatter after validating the input.
public final class DocumentedFormatter { }
```

Javadoc uses the first **summary sentence** of a comment to build overview pages and API listings. Therefore, start with **one short, meaningful descriptive sentence**, and then follow with headings. Do not open a comment with a decorative heading that omits or breaks the API summary sentence.

### 3.5. Avoid Chaotic Heading Hierarchy

Avoid:

```java
/// Describes a complicated operation.
///
/// # Configuration
/// #### Timeout
/// # Logging
/// #### Exceptions
public final class JumpingLevels { }
```

Jumping from level 1 to level 4 makes the outline confusing. For typical API documentation, **one or two heading levels are enough**. If a method requires too many sections, consider moving long guides to `doc-files/*.md` and keeping method Javadoc focused on the contract.

## 4. Paragraphs: Separating Ideas While Keeping Comments Contiguous

### 4.1. Physical Lines Differ from Paragraphs

```java
/// A short summary of the operation.
/// This second source line still belongs to the same paragraph.
///
/// This is a new paragraph after the blank documentation line.
/// It adds an operational detail.
class ParagraphGuide { }
```

In **CommonMark**, two adjacent content lines **normally belong to the same paragraph**; the renderer may convert the source line break into a **space**. To start a **new paragraph**, add an **empty `///` line**. Do not add `<p>` tags to every paragraph when Markdown already expresses it.

**Writing clear meaning** matters more than wrapping lines prettily in an editor. A long sentence can wrap across multiple source lines and still form one HTML paragraph.

### 4.2. Example Writing Two Paragraphs About Contract

```java
/// Normalizes a display label for a UI component.
///
/// The input is trimmed and converted to uppercase using
/// a locale-independent rule.
///
/// The method does not perform input authorization.
/// Callers must validate whether a label may be displayed.
public final class LabelGuide { }
```

Splitting paragraphs like this separates **normal behavior** from **API limitations**, instead of cramming every detail into a huge opening sentence or using unnecessary `<p>` tags.

### 4.3. Emphasis and Inline Code

```java
/// This operation is **deterministic** for the same input.
///
/// Treat an empty string as _valid input_.
/// The literal `null` is **not** a supported value.
///
/// Callers may use `String.isBlank()` before invoking the operation.
class InlineGuide { }
```

Above, `**bold**` emphasizes important rules, `_italic_` highlights terms, and single backticks render **literal code**.

In real code samples, backticks inside `///` are Markdown characters, **not** Java language syntax. When copying code out into a Java file, ensure backticks stay **inside doc comments**, not in executable code.

### 4.4. Representing Special Line Breaks

If a line break is truly needed inside the **same paragraph**, CommonMark provides **hard line breaks** via two trailing spaces or a trailing backslash. However, trailing spaces are easily stripped by editors/formatters, so **do not rely on them for API page layout**.

Prefer **two separate paragraphs** or a **list** when points should be separated. Use HTML `<br>` only when line-break control is genuinely needed, keeping rendered HTML safe and accessible.

## 5. Lists: When to Use Bullets vs. Numbers?

### 5.1. Unordered Lists

```java
/// The formatter supports:
///
/// - Plain text input.
/// - Unicode characters.
/// - Empty strings.
public final class SupportedInputGuide { }
```

`-`, `*`, and `+` are all unordered list markers in CommonMark, though you should **standardize on one style** across a project for easier review.

**Good fit:** listing capabilities, independent conditions, constraints, equivalent choices, or groups of items without execution order.

### 5.2. Ordered Lists

```java
/// To create a normalized label:
///
/// 1. Validate the input.
/// 2. Remove leading and trailing spaces.
/// 3. Convert the label to uppercase.
/// 4. Display the result.
public final class WorkflowGuide { }
```

Use **`1.`, `2.`, `3.`** when execution order matters. Ordered lists prevent readers from assuming steps can be reordered arbitrarily.

### 5.3. Nested Lists

```java
/// The component has two operating modes:
///
/// - Development mode
///   - Writes a console log.
///   - Uses a local test configuration.
/// - Production mode
///   - Sends metrics to the approved endpoint.
///   - Avoids logging sensitive values.
public final class ModeGuide { }
```

**Indentation must be sufficient** for child items to belong to the right parent item. The standard doclet strips common indentation across the entire `///` comment while keeping **relative** indentation, so indentation within each list matters.

Avoid letting code formatters delete spaces or re-indent list lines on their own without previewing Javadoc output. If a list nests deeper than three levels, consider splitting into small headings.

### 5.4. A Long Multi-Line Item

```java
/// Validation rules:
///
/// - The input must be UTF-8 text.
///   Additional details about encoding remain in this list item.
/// - The result must not contain control characters.
///   Validation is performed before formatting.
class ListWrappingGuide { }
```

The continuation line is **indented** to show it remains part of the preceding item. Do not place a sentence accidentally at column 0 where the parser treats it as a paragraph outside the list.

### 5.5. Choosing a List or a Table?

| Content | Prefer | Why |
| --- | --- | --- |
| Set of independent capabilities | Bullet list | Easy to read without needing multiple columns |
| Steps users must follow | Numbered list | Sequence of actions is clear |
| An item with sub-groups | Nested list | Expresses hierarchy |
| Comparing the same attributes across options | Simple table | Easy to scan by row/column |
| Data requiring captions, complex headers, or cell spanning | Accessible HTML table | GFM pipe tables cannot express enough |

## 6. Simple Tables in Javadoc Markdown

### 6.1. JavaDoc Supports GFM Pipe Tables

**The JavaDoc standard doclet since Java 23** supports **simple tables** using **GitHub Flavored Markdown** syntax. Inside `///` comments, every table row still needs `///`:

```java
/// Supported return codes:
///
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
/// | 1    | RETRY   |
/// | 2    | ERROR   |
public final class ReturnCodeGuide { }
```

**Three required parts of a simple table:**

1. **Header row**: column names separated by `|`.
2. **Delimiter row**: minimum `-` dashes for each column, separated by `|`.
3. **Body rows**: values for each column, matching header order.

In **the Markdown of this lesson** (without `///` prefixes), the table above corresponds to:

| Code | Meaning |
| --- | --- |
| 0 | OK |
| 1 | RETRY |
| 2 | ERROR |

**Do not confuse `|` with Java bitwise OR.** Inside `///`, these characters belong to **documentation comments**, not Java expressions.

### 6.2. Left, Center, and Right Alignment with Colons

```java
/// A quick view of documented values:
///
/// | Option | Meaning | Timeout (ms) |
/// |:-------|:-------:|-------------:|
/// | fast   | Low     |           50 |
/// | safe   | High    |          500 |
public final class AlignmentGuide { }
```

In **GFM**, `:` on the left of the delimiter aligns left; on **both ends** centers; on the **right** aligns right. Alignment is presentational; it does not turn cells into numeric types or alter the Java contract.

For small tables, prioritize readability: short column headers, few rows, no repeated long prose, and avoid cramming multi-line logic into a single cell.

### 6.3. Including a `|` Character Inside a Cell

An unescaped `|` can be interpreted by the parser as a **column separator**:

```java
/// Common expressions:
///
/// | Expression    | Meaning |
/// |---------------|---------|
/// | `a \| b`     | logical OR example |
/// | `x + y`      | addition |
class EscapedPipeGuide { }
```

In this example, `\|` (backslash then pipe) demonstrates **escaping a pipe** in a Markdown table; when writing real JavaDoc, inspect the generated HTML to ensure the parser preserves column count. When cells contain complex code, line breaks, nested pipes, or HTML, **consider using a list or an HTML table** instead of making a GFM table unreadable.

### 6.4. Important Limitation: Captions and Accessibility

**Simple GFM pipe tables do not support captions or complex structural features needed for accessibility** (per official JavaDoc documentation). They are not a full substitute for an **HTML table** with:

- `<caption>` to describe the table's purpose.
- `<th scope="col">` or `<th scope="row">` to associate headers properly.
- `colspan`/`rowspan` and multi-level structures if required.

When a large table genuinely needs a caption and `scope`, **use an HTML table** inside the `///` comment:

```java
/// <table>
/// <caption>Operation status codes</caption>
/// <thead>
///   <tr><th scope="col">Code</th><th scope="col">Description</th></tr>
/// </thead>
/// <tbody>
///   <tr><td>0</td><td>Completed</td></tr>
///   <tr><td>1</td><td>Retry later</td></tr>
/// </tbody>
/// </table>
public final class AccessibleTableGuide { }
```

**This is not going back to a legacy Javadoc mechanism**: CommonMark supports raw HTML; the JavaDoc standard doclet allows using **appropriate HTML** when Markdown cannot express enough structure. **Do not insert JavaScript or untrusted markup** into documentation HTML content.

### 6.5. Why Not Use Tables for Everything?

A table in Javadoc is a **presentational data structure**, not a spreadsheet or schema validator. When a cell holds whole paragraphs, multi-step procedures, or multi-level lists, readability on narrow screens and screen readers suffers.

**Practical rule:** use a table when **rows share the same set of attributes and column meanings**. When needing multiple paragraphs per option, pick **small headings + bullet lists**, adding a very brief summary table if helpful.

## 7. Integrated Example: Documenting a Status API

To connect the four skills learned, write a **compilable Java class**. The illustrative API accepts an integer state code and returns a display label; it performs no network I/O or data mutation.

### 7.1. Complete Code `MarkdownStatusGuide.java`

In a learner-managed practice directory, create **`MarkdownStatusGuide.java`**:

```java
/// Converts numeric operation states into short display labels.
///
/// # Supported states
///
/// The mapping is **deterministic** and independent of locale.
/// Codes outside the table are returned as `UNKNOWN`.
///
/// | Code | Label   | Retryable |
/// |:----:|---------|:---------:|
/// | 0    | `OK`    | No        |
/// | 1    | `RETRY` | Yes       |
///
/// # Usage
///
/// 1. Read a trusted operation result code.
/// 2. Convert it by calling [#label(int)].
/// 3. Display the returned text to the user.
///
/// # Notes
///
/// - An unknown code returns `UNKNOWN`.
/// - Only code `1` is retryable in this example.
/// - This utility **does not** make an authorization decision.
///
/// @since 1.0
public final class MarkdownStatusGuide {
    private MarkdownStatusGuide() {
        // Utility class: no instances.
    }

    /// Returns a short label for an operation state.
    ///
    /// The method accepts **any integer** and never returns `null`.
    ///
    /// | Input | Result    |
    /// |------:|-----------|
    /// | 0     | `OK`      |
    /// | 1     | `RETRY`   |
    /// | other | `UNKNOWN` |
    ///
    /// @param code operation state to format
    /// @return one of `OK`, `RETRY` or `UNKNOWN`
    public static String label(int code) {
        return switch (code) {
            case 0 -> "OK";
            case 1 -> "RETRY";
            default -> "UNKNOWN";
        };
    }

    /// Indicates whether an operation should be retried.
    ///
    /// - `true` for code `1`
    /// - `false` for all other codes
    ///
    /// @param code operation state to check
    /// @return whether this sample marks the code retryable
    public static boolean isRetryable(int code) {
        return code == 1;
    }

    /// Prints a few examples of the documented mapping.
    ///
    /// @param args command-line arguments (unused)
    public static void main(String[] args) {
        for (int code : new int[] {0, 1, 2}) {
            System.out.println(code + " -> " + label(code)
                + ", retry=" + isRetryable(code));
        }
    }
}
```

**Points to read in the source:**

- `/// Converts...` is the **summary sentence** of the class.
- `# Supported states`, `# Usage`, and `# Notes` are three **peer headings**, whose HTML levels the doclet adjusts automatically.
- Empty `///` lines separate **paragraphs** and Markdown blocks.
- Tables have a header, delimiter row, and body; `:` sets per-column alignment.
- `1.`, `2.`, `3.` form an **ordered list**.
- `-` represents a **bullet list** of notes.
- `[#label(int)]` is a **Java member link** processed by Javadoc, not an ordinary web URL.
- `@since 1.0`, `@param`, and `@return` remain JavaDoc tags; they sit at the **end of each comment's main description**.
- The `switch` expression in `label` is a **standard Java feature from before Java 23**, requiring no preview flag.

**`@since 1.0` is the demo library's version**, not a claim that the class is part of Java SE since Java 1.0.

### 7.2. Compile and Run

On **JDK 23 or newer**:

```bash
java --version
javac --version
javac --release 23 -encoding UTF-8 MarkdownStatusGuide.java
java MarkdownStatusGuide
```

Expected output:

```text
0 -> OK, retry=false
1 -> RETRY, retry=true
2 -> UNKNOWN, retry=false
```

**Version note:** `javac --release 23` requires a compiler supporting release 23. On **OpenJDK 25.0.1**, the stable syntax above was tested without `--enable-preview`. When using future JDKs, check `javac --help` to see if that target is still supported; do not assume every compiler keeps every old `--release` forever.

### 7.3. Generate Javadoc HTML

In the new practice directory, run:

```bash
# No --enable-preview needed for JEP 467.
javadoc -d docs \
    -encoding UTF-8 \
    -docencoding UTF-8 \
    -charset UTF-8 \
    -Xdoclint:all \
    MarkdownStatusGuide.java
```

PowerShell, placed on one line:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all MarkdownStatusGuide.java
```

In the standard output, find the class page (typically **`docs/MarkdownStatusGuide.html`** for a class in the default package). If the code sits inside a package, the HTML path follows the **package path**. Open the HTML in a browser and confirm headings, paragraphs, lists, tables, and parameter docs.

**These options serve different roles:**

| Option | Role |
| --- | --- |
| `-d docs` | Output directory for generated Javadoc HTML |
| `-encoding UTF-8` | Encoding when reading Java source |
| `-docencoding UTF-8` | Encoding for HTML output |
| `-charset UTF-8` | Charset declared in HTML |
| `-Xdoclint:all` | Asks Javadoc to check content across doclint groups |

**`javadoc` is not `javac`**: it generates **HTML docs**, not a JAR to run an application. Compilable Java source does not guarantee all Markdown renders as the author imagines. You must **open the HTML page to verify**.

### 7.4. What to Look For in HTML

After opening the generated page, verify in order:

1. Summary sentence `Converts numeric operation states...` displays cleanly at the top of the class docs.
2. All three headings **Supported states**, **Usage**, **Notes** appear with a clear outline.
3. The paragraph `The mapping is deterministic...` does not merge into the heading or table.
4. The **Code/Label/Retryable** table has **exactly three columns** and two data rows.
5. The **Usage** list has three ordered steps; **Notes** has three bullet items.
6. Link `label(int)` navigates to the corresponding method.
7. Method `label(int)` has the **Input/Result** table and **Parameters/Returns** sections generated by JavaDoc tags.
8. All three public methods have clear descriptions; no doclint errors, broken links, unclosed HTML, or unreasonably overflowing tables.

If automating HTML verification later, you can add docs build checks in CI. However, **this lesson does not treat a grep command over HTML as a substitute for checking accessibility or API accuracy**.

### 7.5. Quick Check with Source-File Mode

If you only want to run the program without generating `.class` files first:

```bash
java MarkdownStatusGuide.java
```

Since Java 23, source-file mode remains handy for small examples: the launcher can compile and execute source. However, **it does not generate Javadoc HTML**; to see Markdown rendered into tables/headings, you still need `javadoc`.

## 8. Combining Markdown with JavaDoc Tags Properly

### 8.1. Main Description First, Block Tags Last

In a Javadoc comment, **the main description ends when the first block tag is encountered**. Hence:

```java
/// Returns a normalized value.
///
/// # Details
/// Trimming happens before returning the value.
///
/// @param input the value to normalize
/// @return the normalized value
public static String normalize(String input) {
    return input.trim();
}
```

Place `@param` and `@return` **after** paragraphs, headings, lists, and tables belonging to the general description. Do not write another `# More details` heading after `@return` expecting it to return to the main description; that text can become **content of the nearest block tag**.

**The `normalize` example is a method snippet that must sit inside a class when run yourself**, not a standalone source file.

### 8.2. Markdown Still Works Inside Block Tag Content

```java
/// Returns a display label.
///
/// @param code the numeric code; use `0` for **success**
/// @return `OK`, `RETRY`, or `UNKNOWN`
public static String statusName(int code) {
    return code == 0 ? "OK" : code == 1 ? "RETRY" : "UNKNOWN";
}
```

Per the specification, text inside `@param` and `@return` can contain **Markdown markup** inside `///` documentation comments. Some JavaDoc block tags can span multiple lines; when using lists inside a parameter description, maintain indentation and verify it stays inside the right tag.

### 8.3. Backticks Are Not JavaDoc Links

```java
/// Invokes `List.of()` to create an immutable list.
///
/// See also [java.util.List] for the API contract.
class ReferenceGuide { }
```

`List.of()` in backticks is **literal code**. `[java.util.List]` is a **Java API link** enabled by the standard doclet extension. Depending on your goal:

- Use **backticks** when only highlighting a token/literal name.
- Use a **JavaDoc link** when readers need to navigate to an actual type/method.
- Use `{@link ...}` if compatibility or explicitness favors it, without replacing every Markdown link with HTML `<a>`.

### 8.4. Code Spans and Fenced Code Do Not Process JavaDoc Tags Inside

In a CommonMark code span:

```java
/// The literal expression `{@link String}` is shown as text, not a link.
class CodeSpanGuide { }
```

JavaDoc **does not** execute/interpolate `{@link String}` inside a Markdown **code span** or **fenced code block**. To create a real link, move the tag outside the code span or use JavaDoc link syntax:

```java
/// See [String] for more information.
class WorkingLinkGuide { }
```

Another common mistake is wrapping `@param` at the start of a line in backticks expecting Javadoc to generate a Parameters section. **That is only displayed text**, not a block tag.

## 9. Common Mistakes: Syntactically Valid Markdown Is Not Guaranteed to Display as Intended

### 9.1. Forgetting `///` on an Empty Line

**Incorrect:**

```java
/// Describes the service.

/// # Configuration
/// Configuration details follow.
class SplitDescription { }
```

**Correct:**

```java
/// Describes the service.
///
/// # Configuration
/// Configuration details follow.
class ConnectedDescription { }
```

The incorrect case creates **two documentation comment groups**. The first section does not merge automatically just because a blank line sits in between. If the IDE warns of **dangling doc comments**, do not merely silence the warning; fix the structure.

Depending on the compiler, you can enable checking:

```bash
javac -Xlint:dangling-doc-comments MarkdownStatusGuide.java
```

This option exists on supporting JDKs, yet **does not detect all Markdown layout mistakes**. Pair it with HTML inspection.

### 9.2. Missing Space After Heading Marker

| Written in `///` | Parser Interpretation | Fix |
| --- | --- | --- |
| `# Overview` | Level-1 heading | Keep |
| `## Examples` | Level-2 heading | Keep |
| `#Overview` | Plain text | Add space after `#` |
| `Overview` then `===` | Level-1 setext heading | Keep if actually intending a heading |
| `Overview` then `---` | Level-2 setext heading | Ensure not mistaken for a divider |
| `#### Details` right after `# Overview` | Heading level jumps too far | Use `## Details` if direct sub-level |

**Most Markdown mistakes do not make the compiler emit an error.** The standard doclet treats many unintended sequences as **ordinary text**. Therefore, passing `javac`/`javadoc` alone does not prove headings were created properly.

### 9.3. Confusing Physical Newline with Paragraph Break

```java
/// First idea.
/// Second idea.
class SameParagraph { }
```

In CommonMark, the two lines above usually display inside **one paragraph**.

```java
/// First idea.
///
/// Second idea.
class SeparateParagraphs { }
```

An empty `///` line creates a clear paragraph boundary. Do not add trailing spaces to force separate paragraphs when a blank documentation line expresses it cleanly.

### 9.4. Broken Columns or Unrecognized Tables

**Incorrect or unpredictable:**

```java
/// Code | Name
/// 0 | OK
/// 1 | RETRY
class MissingDelimiterRow { }
```

Here **there is no delimiter row** per GFM, so `|` characters alone do not build a valid table.

**Correct:**

```java
/// | Code | Name  |
/// |------|-------|
/// | 0    | OK    |
/// | 1    | RETRY |
class ValidPipeTable { }
```

**Additional notes:**

- Every row needs matching column counts. GFM may pad/drop cells under specific rules, yet **do not rely on error-recovery behavior** in API docs.
- If a cell contains `|`, escape appropriately and **inspect HTML output**.
- If needing complex tables, multi-level headers, or captions, switch to an **HTML table with semantic markup**.
- Do not type a spreadsheet-style tab-delimited table expecting the doclet to recognize a GFM pipe table.

### 9.5. Markdown Inside HTML Blocks Does Not Work as Expected

CommonMark distinguishes **inline HTML** from **HTML blocks**. Inside certain HTML blocks, inner text **is not re-parsed as Markdown**.

Example:

```java
/// <table>
///   <tr><td>**This may remain literal Markdown text**</td></tr>
/// </table>
class HtmlBlockExample { }
```

Once choosing an **HTML table**, write **valid HTML** for cell contents and `scope`, rather than mixing `**bold**` expecting GitHub-style rendering. Use `<strong>` when emphasis inside an HTML block is truly needed.

### 9.6. Placing `@param` Before a Table/Heading Meant for the General Description

```java
/// Returns a result.
///
/// @param code the input code
/// # Supported codes
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
public static String wrongPlacement(int code) {
    return code == 0 ? "OK" : "UNKNOWN";
}
```

In Javadoc, once **block tag `@param`** appears, subsequent content may be parsed **as part of that tag's explanation**, no longer belonging to the main description.

Better:

```java
/// Returns a result.
///
/// # Supported codes
///
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
///
/// @param code the input code
/// @return the display label
public static String correctPlacement(int code) {
    return code == 0 ? "OK" : "UNKNOWN";
}
```

Both method fragments must be placed **inside a class** during practice. They are shown to compare documentation layout, not as standalone source files.

### 9.7. Table Without Caption: Valid Syntax, Insufficient Accessibility

**Do not treat GFM pipe tables as the answer to every accessibility requirement.** For critical business-rule tables, multi-row headers, or caption needs, choose an HTML table with `<caption>` and `<th scope=...>`. If Javadoc output is public, inspect using a browser and assistive screen-reader checks when required.

### 9.8. Markdown Comment Not Attached to a Declaration

```java
/// This documentation is before an unrelated statement.
class ExamplePlacement {
    void run() {
        // A documentation comment here will not describe the class.
        int value = 1;
        System.out.println(value);
    }
}
```

Not every comment belongs to Javadoc API docs. A `///` comment must be a **valid documentation comment before a declaration** to appear in documentation pages. A comment inside a method body explaining internal logic should normally use `//`.

## 10. Suitable Verification Workflow for CI and Code Review

### 10.1. Three Verification Layers

| Layer | Tool / Method | Catches Well | Does Not Prove Alone |
| --- | --- | --- | --- |
| **Java syntax** | `javac` on JDK 23+ | Valid Java code, runnable class | Accurate heading/table rendering |
| **Doclet generation** | `javadoc -Xdoclint:all` | Certain tag, link, HTML, and doc structure mistakes | All Markdown syntax and accessibility issues |
| **Rendered documentation** | Open HTML in browser + accessibility review | Layout, heading outline, tables, line wrapping, links | Accuracy of every API behavior claim |

**Code review** still must verify that the API contract matches the implementation, tests, and target version documentation. Markdown simplifies writing, not reviewing.

### 10.2. Checklist for Each JavaDoc Comment

```text
[ ] Comment uses ///, contiguous lines without ordinary blank lines inserted
[ ] Short, complete summary sentence precedes headings and block tags
[ ] First heading uses # and subsequent levels are logical
[ ] Empty /// line separates paragraphs rather than relying on plain newlines
[ ] Lists use consistent markers and proper relative indentation
[ ] Ordered lists are used for sequential procedures
[ ] Tables have header row + delimiter row + matching column count
[ ] Tables do not need complex captions/scopes; otherwise use HTML table
[ ] Does not rely on extensions beyond CommonMark/GFM simple tables
[ ] @param/@return/@throws have right names and sit after main description
[ ] Links to Java types/members resolve properly in generated HTML
[ ] No secrets leaked in examples/logs/illustrative configs
[ ] javadoc succeeds and HTML is inspected in a browser
[ ] No --enable-preview needed just for JEP 467
[ ] Correct JDK and standard doclet used when verifying Javadoc Markdown
```

### 10.3. Positive and Negative Tests

| ID | Step | Expected |
| --- | --- | --- |
| **T01** | Compile `MarkdownStatusGuide.java` on JDK 23+ | No preview needed, code runs |
| **T02** | Run `MarkdownStatusGuide.main` | Prints 3 accurate status lines |
| **T03** | Generate `javadoc` | HTML page for class exists |
| **T04** | Open class HTML | **Supported states**, **Usage**, **Notes** headings appear |
| **T05** | Check class-level table | Has 3 columns, 2 rows |
| **T06** | Check table in `label(int)` | Has **Input**, **Result**, 3 rows |
| **T07** | Check lists | 3 ordered steps and 3 bullet notes |
| **T08** | Check `label(int)` | Has `@param code`, `@return` in appropriate sections |
| **T09** | Remove `///` on a blank line | Preceding section splits into another comment, missing from expected docs |
| **T10** | Delete delimiter row of a table | No longer a valid GFM table |
| **T11** | Change `# Usage` to `#Usage` | No longer a valid heading |
| **T12** | Use HTML table with caption/scope | More accessible HTML table structure |

In **negative tests T09–T11**, some cases **do not trigger compiler/doclet errors**, yet are **output defects relative to lesson requirements**. CI can record test passes when *detecting the expected difference*, not only when commands return non-zero exit codes.

### 10.4. Limits When Comparing HTML Across JDK Releases

Avoid writing tests dependent on exact space counts, HTML attribute ordering, CSS classes, or specific `hN` levels for every heading. The standard doclet is allowed to adjust outlines based on position and JDK release.

Prioritize verifying:

- **Logical content** (summary, heading text, row/column counts, parameter semantics).
- **Accessibility and usability** (navigation, links, captions when needed).
- **No lost content** from split comments.
- **No broken structure** from unrecognized tables or lists.

When upgrading the JDK or changing Javadoc theme/doclet, **re-verify actual HTML**, without assuming byte-for-byte output stays identical.

## 11. When to Move Long Content to `doc-files/*.md`?

An API class should not hold dozens of headings and huge tables just to explain an operational procedure. JavaDoc can process **standalone Markdown files** under a **`doc-files`** directory to create supplemental documentation attached to a package.

Example **learner-created** project structure:

```text
src/main/java/
  demo/
    MarkdownStatusGuide.java
    package-info.java
    doc-files/
      status-codes.md
```

The `status-codes.md` file can be written in **direct Markdown**, without `///` prefixes on each line:

```markdown
# Status code reference

The status codes describe **display labels**, not access rights.

## Valid codes

| Code | Label |
|------|-------|
| 0    | OK    |
| 1    | RETRY |

## Handling

1. Validate the incoming value.
2. Convert it to a display label.
3. Log unexpected values without exposing secrets.
```

This separates **long guides** from **concise API contracts**. Per JDK 23 docs, `doc-files/*.md` content is processed as Markdown; the page title is normally derived from the **first heading**. **Do not assume YAML/Pandoc-style front matter is supported by the standard doclet**—official Javadoc documentation explicitly states such metadata is **not supported**.

**Keep distinctions clear:**

| Content Location | How Written | Purpose |
| --- | --- | --- |
| Comment beside Java declaration | Every line starts with `///` | API docs for class/method/field |
| `package-info.java` | `///` on comment before `package` declaration | Package overview |
| `doc-files/topic.md` | Normal Markdown | Long guide belonging to the package |
| Standalone `README.md` | Depends on README renderer | Repository guide, **not automatically exported into Javadoc** |

To link from API docs to `doc-files`, use a relative URL matching the published layout; after running `javadoc`, open the real link in a browser to verify the path. Do not treat a path working in a GitHub README as proof that the same path works in Javadoc HTML.

### 11.1. Headings in Standalone Markdown

In `doc-files/*.md` documents, starting with `# Status code reference` is reasonable for setting the page title. In `///` comments attached to a type or method, still place a **summary sentence first**, then `#` headings so the doclet adjusts levels to the HTML page. Both cases serve **different purposes**, even though both use CommonMark.

### 11.2. JDK and Editor Compatibility

When writing new documentation:

- Use **JDK 23 or newer** with the standard doclet or a doclet with verified compatibility.
- Check whether your IDE and CI actually process `///` Markdown docs rather than highlighting them like ordinary `//` comments.
- Avoid forcing preview flags just to render docs—**JEP 467 is a standard feature**.
- For important docs, standardize one `javadoc` build profile in CI with encoding/charset, and keep review/preview artifacts.
- If the codebase still compiles for **Java 17 or 21**, do not assume JDK 17/21 `javac` tools understand `///` as Javadoc Markdown. Adjust toolchain and documentation policy according to target runtime/compiler.

## 12. Exercises and Reference Answers

### Exercise 1 — Create Two Paragraphs

Turn the following description into **two paragraphs** inside **one `///` documentation comment**:

```text
Builds a label for display.
The output uses uppercase characters.
Do not use this method to authorize a user.
```

**Suggested answer:**

```java
/// Builds a label for display.
/// The output uses uppercase characters.
///
/// Do not use this method to authorize a user.
class ParagraphExercise { }
```

The first two lines form one paragraph, and the warning is a separate paragraph. To make three paragraphs, add an empty `///` between the first two sentences.

### Exercise 2 — Write a Meaningful Outline

Create three headings for **Input**, **Output**, and **Errors** in one comment, with **Output detail** as a subsection of Output.

**Answer:** use `# Input`, `# Output`, `## Output detail`, `# Errors` after the summary sentence; do not jump straight to level 4.

### Exercise 3 — Switch Bullet List to Ordered

An API has a procedure:

```text
validate, normalize, save
```

**Answer:** use:

```java
/// To process the input:
///
/// 1. Validate the input.
/// 2. Normalize the value.
/// 3. Save the result.
class OrderedExercise { }
```

**Why?** These are **ordered steps**, not three unordered peer traits.

### Exercise 4 — Nested Lists

Given modes `FAST` and `SAFE`, each with two characteristics, write a **two-level** bullet list.

**Hint:** each parent item starts with `/// - FAST` / `/// - SAFE`; child points use `///   - ...` with enough indentation for the parser to nest them under the parent item. Preview HTML to confirm.

### Exercise 5 — Fix a Table Missing Its Delimiter Row

```java
/// | Name | Value |
/// | FAST | 1     |
/// | SAFE | 2     |
class MissingTableHeaderSeparator { }
```

**Answer:** insert `/// |------|-------|` between the header row and data rows; optionally add an empty `///` line before the table to separate paragraphs.

### Exercise 6 — Align Numeric Data

Write a table with two columns **Mode** and **Timeout (ms)**, with the second column **right-aligned**.

**Suggested answer:**

```java
/// | Mode | Timeout (ms) |
/// |------|-------------:|
/// | fast |           50 |
/// | safe |          500 |
class NumericTableExercise { }
```

Explanation: `:` on the **right** of the delimiter for the second column.

### Exercise 7 — Table Needing a Caption

A team needs a table with **Code**, **Meaning** plus the caption “Public operation statuses” to meet accessibility rules. Can you use only a GFM pipe table?

**Answer:** you should not. Simple GFM tables lack full caption syntax per Javadoc; use HTML `<table>`, `<caption>`, and `<th scope="col">` inside `///` docs.

### Exercise 8 — Paragraph Lost When Generating Docs

```java
/// Describes an operation.

/// # Notes
/// Additional information.
class LostDocs { }
```

**Answer:** replace the real blank line with **`///`** so all content forms **one** Markdown documentation comment. Open output HTML to verify the summary did not vanish.

### Exercise 9 — JavaDoc Block Tag Placement

A method has `@param` followed by `# Examples`. Why might the heading appear in the wrong place?

**Answer:** block tags **end the main description**; subsequent lines can fall inside the text of the nearest block tag. Move headings/paragraphs/lists/tables **before** `@param` and `@return`.

### Exercise 10 — Which Comment Needs Preview?

A Java 23 program only uses `///` Markdown docs, standard `switch` expressions, and `List.of`. Do you need `--enable-preview`?

**Answer:** **no**. JEP 467 is a standard feature since Java 23; the remaining APIs/syntax were already stable earlier. Do not apply preview flags to solve an unrelated issue.

### Exercise 11 — Verifying on a Current JDK

You generate docs with JDK 25 and see a heading emitted with a different HTML tag than an older project on JDK 23. Is that necessarily a bug?

**Answer:** no. The standard doclet **adjusts heading levels by position** and HTML/CSS output can evolve. Check **logical outline**, content, links, and accessibility rather than pinning a specific `hN` tag across all releases.

### Exercise 12 — Build a Complete Mini API Documentation

Write `PriorityLabel.java` with method `label(int priority)`. Requirements:

1. Clear summary sentence.
2. Two headings `# Values` and `# Examples`.
3. A paragraph explaining out-of-range codes.
4. A GFM table with **3 columns** and **at least 3 rows**.
5. A numbered list with **3 steps**.
6. `@param` and `@return` at the end of the method comment.
7. `javac` and `javadoc -Xdoclint:all` without preview; HTML renders properly.

**Self-grading criteria:** API content must **match the implementation**, in addition to containing all Markdown elements. Use empty `///` lines to separate paragraphs/lists/tables, check column counts, and open generated HTML to verify.

## 13. Official Documentation for Cross-Checking

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): JEP standardizing Javadoc Markdown in **Java 23**, goals and scope.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): `///` syntax, paragraphs, headings, links, GFM tables, tags, and output verification.
- [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): rules for comment placement, summary, JavaDoc tags, Markdown headings, and tables.
- [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): CLI for generating API docs, encoding, doclint, and dangling documentation comment warnings.
- [Oracle JDK 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): confirms continued support on JDKs newer than Java 23.
- [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): cross-check syntax and rules remaining valid in current JDKs.
- [CommonMark Specification](https://spec.commonmark.org/0.31.2/): heading, paragraph, list, indentation, and code span rules.
- [GitHub Flavored Markdown Specification — Tables extension](https://github.github.com/gfm/#tables-extension-): pipe `|` table syntax, delimiter rows, and alignment. JavaDoc commits only to supporting **simple tables** from this extension, not every GitHub ecosystem feature.
- [Oracle JDK 25 — `javadoc` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): documentation tool and options still supported on newer JDKs.

**Summary:** Since **Java 23**, Javadoc supports Markdown comments starting with **`///`** via **standardized JEP 467**, so **`--enable-preview` is not needed**. Inside a valid comment, use **`#`/`##`** for headings, **empty `///`** to separate paragraphs, **`-` and `1.`** for lists, and **GFM `|` tables** for simple data. When tables need **captions or enhanced accessibility**, use HTML tables. Always put **general descriptions before `@param`/`@return`**, generate HTML with `javadoc`, and **inspect real output**; compiler/build success does not prove Markdown renders as intended.
