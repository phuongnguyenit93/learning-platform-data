# Official Markdown Documentation Comments from Java 23

> **Chapter: Javadoc Markdown — Java 23 module.** **JEP 467 — Markdown Documentation Comments** was introduced in **JDK 23 (September 2024)** as an **official feature of the JavaDoc tool**, allowing API documentation to be written directly in Java code using consecutive lines starting with `///`. The Standard Doclet understands **CommonMark**, adding simple tables, reference links to Java elements, and traditional JavaDoc tags. This is **not a preview feature**, does not require `--enable-preview`, and does not change the runtime logic of a program. As of **29/11/2026**, JDK 25 LTS and JDK 27 still support this mechanism; for new projects, use a **maintained JDK/vendor**, and verify the version of **`javadoc` that actually generates the documentation**, rather than relying on preview examples or discontinued tools.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **JEP 467 Markdown JavaDoc** from `//` comments, Markdown READMEs, and traditional `/** ... */` JavaDoc.
2. Write valid **contiguous** `///` syntax, understanding the effects of blank lines, indentation, and where to place documentation comments.
3. Use **CommonMark formatting**: emphasis, lists, inline code, fenced code, headings, and simple tables.
4. Create **JavaDoc-style links** to modules, packages, types, fields, methods, sections, and external links.
5. Combine with **`@param`, `@return`, `@throws`, `@since`, `@see`, `{@inheritDoc}`, `{@snippet}`** when appropriate.
6. Build HTML documentation with error checking using **`javadoc` 23+**, DocLint, and visual inspection.
7. Consider migrating legacy documentation to Markdown **selectively** without breaking links, accessibility, docs builds, or the minimum JDK.
8. Understand why **a Markdown mistake does not necessarily cause the tool to report an error** and know how to configure CI accordingly.

### Expected Outcomes of the Lab

| What Needs to Be Proven | Evidence |
| --- | --- |
| `///` comments are recognized | Generated HTML contains the API description instead of dropping the comment |
| Markdown is rendered | Paragraphs, lists, and code blocks have the expected layout |
| Java element links are valid | Type/method links navigate to the right page/element |
| JavaDoc tags are valid | `@param`/`@return`/`@throws` appear with the right content |
| Toolchain is stable | `javac` and `javadoc` on JDK 23+; no preview required |
| CI is reliable | DocLint and `-Werror` when appropriate; HTML is inspected further |
| Lesson does not use outdated knowledge | Does not recommend automatically converting all `/**...*/` or using unnecessary preview flags |

## 2. What Problem Does JEP 467 Solve?

Java API documentation has traditionally been written in classic JavaDoc style:

```java
/**
 * Returns a list of normalized names.
 *
 * <p>Example:
 * <pre>{@code
 * var names = Names.normalize(List.of(" An ", " B "));
 * }</pre>
 *
 * @param raw the input strings
 * @return the normalized list
 */
```

This style **remains fully supported**. However, when documentation contains many paragraphs, lists, and code examples, authors have to coordinate HTML, `{@code}`, `{@link}`, and opening/closing tags that can easily become unbalanced.

With **JEP 467**, the equivalent can be written in Markdown:

~~~~java
/// Returns a list of normalized names.
///
/// Example:
///
/// ```java
/// var names = Names.normalize(List.of(" An ", " B "));
/// ```
///
/// @param raw the input strings
/// @return the normalized list
~~~~

A `///` line is a **line documentation comment**: the text sits right next to the source code, is collected by JavaDoc, and is rendered into HTML. Several practical benefits:

- **Readable in an editor** even before HTML documentation is generated.
- **Lists, code, and headings** have cleaner syntax than raw HTML.
- Still has **JavaDoc-style links**, resolving Java declarations by symbol reference rather than just URL links.
- Still preserves **block/inline tags** such as `@param`, `@return`, and `{@inheritDoc}`.
- Can **mix multiple comment styles across declarations** in one source file; does not force an entire codebase to migrate at once.

### Properly Positioning the Feature in Java 23

| Property | Status |
| --- | --- |
| JEP | **467 — Markdown Documentation Comments** |
| First supported in | **JDK 23** |
| Component | **tools / javadoc**, involving comment syntax and the Compiler Tree API |
| Status in Java 23 | **Delivered / standard**, not preview or incubator |
| Requires `--enable-preview`? | **No** |
| Requires `--add-modules`? | **No** for JavaDoc Markdown |
| Signature syntax | Consecutive `///` lines placed immediately before the declaration to document |
| Current support | **Javadoc JDK 23–27**, depending on build and pipeline |
| What does not change | Java language semantics, Java bytecode, runtime GC/JIT, and program APIs |

**Do not confuse JEP 467 with** Java 23 JEPs that were still preview, such as **Module Import Declarations (JEP 476)**, **Scoped Values (JEP 481)**, or **Stream Gatherers (JEP 473)**. JavaDoc Markdown was already official in the release where it was introduced; those other APIs/syntaxes have different lifecycles.

## 3. `///` Syntax: Exact Rules and Pitfalls

### 3.1. Multiple Consecutive `///` Lines Form One Documentation Comment

~~~~java
/// One-line summary.
///
/// This is the second paragraph, after an empty `///` line.
///
/// - First item.
/// - Second item.
public class Greeting {
}
~~~~

**Rules:**

- Each line begins with **optional whitespace**, followed by **three slashes `///` identifying a Markdown comment**; the content after the prefix is processed as documentation text.
- Lines belonging to **the same documentation comment must be adjacent**. If you need a **blank line in the documentation**, write an empty `///`.
- A **true physical blank line** inserted in between will **split it into two separate comments**; the part farther from the declaration may **not be included in the documentation**.
- The comment must sit **immediately before the declaration** being documented (package, module, class, method, constructor, field, etc.) rather than arbitrarily between statements.
- When multiple documentation comments appear consecutively for the same declaration, **only one comment is recognized** according to the doclet rules; avoid placing two overlapping descriptions thinking they will be merged.
- One source file can use both `/** ... */` and `///`, **on different declarations**.

Example **broken by a line break**:

~~~~java
/// Important description that will not be merged with the part below.

/// Description actually adjacent to the declaration.
public class BrokenDocs {
}
~~~~

The physical blank line splits the block into two documentation comments. **Correct** is:

~~~~java
/// First description.
///
/// Next description after a blank Markdown line.
public class CorrectDocs {
}
~~~~

### 3.2. Distinguishing `//`, `///`, and `/** ... */`

| Syntax | Read by Standard JavaDoc as API Docs? | Role |
| --- | --- | --- |
| `// note` | **No** (just an ordinary source comment) | Internal note |
| `/// description` | **Yes**, from JDK 23 | JavaDoc Markdown |
| `/** description */` | **Yes**, long-standing | Traditional JavaDoc |
| `/* note */` | **No** as traditional JavaDoc | Regular block comment |
| `# README` in an arbitrary file | **Does not automatically become API docs** | Repo docs; `doc-files/*.md` can be used when placed properly |

**Do not treat `///` as a JavaScript/Kotlin comment and expect `javadoc` to process it.** This syntax belongs to the Java toolchain and the JDK's standard doclet.

### 3.3. Handling Spaces and Indentation

According to the JavaDoc documentation:

1. Strip leading whitespace on the line and the three `///` slashes.
2. Remove the common indentation of **non-blank lines**, so that the least-indented line starts at column 0.
3. **Preserve** the remaining relative indentation spaces and trailing spaces on lines, because they can affect Markdown, especially code blocks.

Example:

~~~~java
/// ## Example
///
///     int x = 42;
///     System.out.println(x);
public class IndentExample {
}
~~~~

After normalization, the content still has a **four-space indented code block**. If configuring automatic code formatting, you must check whether the tool strips required Markdown indentation. For long examples, **fenced code** is usually easier to control.

### 3.4. Placement of Documentation Comments

JavaDoc only attaches comments to eligible declarations. Example:

~~~~java
/// Documentation for the class.
@Deprecated
public class Decorated {
    /// Documentation for the constant.
    public static final int LIMIT = 10;

    /// Returns the limit.
    /// @return the limit value
    public int limit() {
        return LIMIT;
    }
}
~~~~

The comment stands **before annotations** belonging to the declaration. If placed **after annotations or between modifiers and the declaration name**, the tool may not attach it to the element as intended. Good practice is to place JavaDoc immediately before the entire declaration.

## 4. Supported Markdown: Writing for Expected HTML

The **content standard** of JavaDoc Markdown is **CommonMark**, plus JavaDoc-specific extensions for **Java references, tags**, and **GFM pipe tables** (simple tables). Do not claim it supports *every* GitHub Flavored Markdown extension or every Markdown plugin such as Mermaid automatically.

| Syntax in `///` | Typical Result | Notes |
| --- | --- | --- |
| `*emphasis*`, `**bold**` | Italic/bold text | Per CommonMark |
| ``inline code`` | Code span | `@param` and `{@...}` inside are **literal text**, not processed as tags |
| `- item` or `1. item` | Unordered/ordered list | Lines must be contiguous `///` |
| `> note` | Blockquote | Preserve indentation |
| `# Details` | Heading | The doclet automatically adjusts the heading level when placed in the API page |
| Fenced ```java` | Code block | The info string produces a CSS class; **JS syntax highlighting is not guaranteed** |
| `[List]` | Java element link | Must resolve the symbol in source context |
| `[docs](https://example.org)` | Regular URL link | Inspect and verify external links |
| GFM `\| col \| col \|` | Simple table | Tables needing captions and accessibility require considering HTML |
| Inline HTML, HTML entities | Structures hard to express in Markdown | Markdown usually **does not parse inside an HTML block** |

### Headings and Page Layout

In `///` comments, start Markdown headings at **`#`**, then use `##` / `###` when nesting levels. **Javadoc adjusts heading levels in the generated HTML** to fit the API page structure. Do not hardcode `<h4>` headings in every comment just to match one current layout.

### When to Use a Markdown Table?

Simple table example:

~~~~java
/// | Level | Meaning |
/// |-------|---------|
/// | LOW   | Accept  |
/// | HIGH  | Needs review |
public enum RiskLevel { LOW, HIGH }
~~~~

**Drawback to know:** JavaDoc's GFM pipe table syntax **does not provide captions or advanced accessibility capabilities like HTML tables**. When public API documentation needs captions/structured headers/complex semantics, use HTML intentionally and check WCAG/DocLint, rather than forcing every table into Markdown.

### Do Not Mix Markdown and Raw HTML Arbitrarily

CommonMark distinguishes **inline HTML** from **HTML blocks**. Markdown is not automatically parsed inside an HTML block the way authors sometimes expect. If you need to combine them, keep Markdown in separate blocks and inspect the generated HTML.

**Preference:** simple text → Markdown; special structure → valid HTML; Java element references → JavaDoc link syntax; code with auxiliary features → `{@snippet}` when genuinely needed.

## 5. Linking to Java Elements: How It Differs from Regular Markdown

When writing technical documentation, a handwritten URL to a specific HTML file easily breaks when a library changes packages/modules or JavaDoc versions. JEP 467 provides **extended Markdown reference links** to point directly to Java elements using JavaDoc syntax.

### 5.1. Quick Links Using Symbol Names

| Intent | Syntax in `///` Comment | Notes |
| --- | --- | --- |
| Module | `[java.base/]` | The `/` denotes a module reference |
| Package | `[java.util]` | Package reference |
| Class | `[java.lang.String]` or `[String]` | Can be shortened if resolved by JavaDoc |
| Imported class | `[List]` | Requires `import java.util.List;` when using the short name |
| Field | `[String#CASE_INSENSITIVE_ORDER]` | Field reference |
| Method | `[String#chars()]` | Parameterless method reference |
| Method with array argument | `[String#copyValueOf(char\[\])]` | Escape `[`/`]` inside the link label |
| Heading/section anchor | `[details section][SomeType##section-id]` | Link to generated ID/anchor |
| External URL | `[CommonMark](https://spec.commonmark.org/)` | Standard Markdown URL |

Example documentation for a method:

~~~~java
/// Normalizes elements of a [List] using [String#strip()].
///
/// To learn how to work with strings, read [String].
///
/// See [Java SE API][java.base/] and
/// [the CommonMark spec](https://spec.commonmark.org/).
public static List<String> normalize(List<String> input) {
    // ...
}
~~~~

This is a **documentation comment illustration snippet**; `// ...` is a placeholder, not a standalone complete method. For compilable code, see the example in Section 7.

### 5.2. Showing a Custom Label: `[text][element]`

- `[List]`: the default displayed text is the element name, in JavaDoc's monospace style.
- `[a list][List]`: the displayed text is **“a list”**; the target is still `java.util.List`.
- `[whitespace stripper][String#strip()]`: displays readable text while the link still points to the actual method.

Do not confuse:

- `[name](https://example.org)`: Markdown **URL link**.
- `[name][List]`: Javadoc extended **Java element link**, when `List` resolves.
- `[name][my-label]` + `[my-label]: https://...`: **standard Markdown reference link**, using an author-defined label.

**Label scope limitation:** a Markdown reference definition used in the **main description** is not automatically looked up from the content of a `@param`/`@return` tag; the same label must be defined in the appropriate comment section per the Javadoc spec. When generating large docs, prefer **simple Java element links** to avoid scope risks.

### 5.3. Overloads and Parameter Types

When multiple overloads exist, you must point to the exact signature. A link like `[String#copyValueOf(char\[\])]` contains an array parameter, so the square brackets `[`/`]` inside the link must be **escaped** with `\` to prevent the Markdown parser from misinterpreting the link structure.

If referencing classes/methods from external libraries, generated documentation may require appropriate **`-link`/`-linkoffline`, classpath/module-path** options to construct links. Before releasing API docs, open the real URLs of important overloaded methods and check DocLint.

### 5.4. Internal Links to Sections and Stability

JavaDoc supports `##` notation to link to an ID or anchor in generated documentation. However, **generated anchors may depend on the heading name, Unicode handling, and the doclet**.

For long-lived important links, prefer:

1. Linking to stably named Java members/types.
2. If a section is needed: use an intentional ID/anchor and **inspect the output HTML**.
3. Avoid hardcoding relative paths like `SomeClass.html#...` without regression tests.

**Not every `[...]` in a README is treated as a Java symbol by JavaDoc.** This extension belongs to the **JavaDoc Markdown standard doclet**; general-purpose Markdown renderers do not understand Java type references.

## 6. JavaDoc Tags Still Work Inside `///`

Markdown **does not replace the entire JavaDoc tag system**. API documentation still needs precise relationships between params/returns/exceptions and Java declarations.

### 6.1. Block Tags

| Tag | Purpose | Usage in `///` |
| --- | --- | --- |
| `@param` | Meaning of parameter/generic type | Placed after the main description |
| `@return` | Describes the return value | Required for methods with a relevant return value |
| `@throws` or `@exception` | Exception contract | Document the throwing condition, not just the exception name |
| `@since` | Version when the **library API** appeared | Do not default to “23” just because the comment uses JDK 23 |
| `@see` | Cross-reference to other APIs | Can coexist with Markdown links |
| `@implSpec` / `@implNote` | Implementation requirements/notes | Content can use Markdown |
| `@deprecated` | Migration info for deprecated APIs | Coordinate with `@Deprecated` annotation when needed |

An example for a method:

~~~~java
/// Creates a safe label for display.
///
/// @param name the input name; must not be `null`
/// @return value with leading/trailing whitespace removed
/// @throws NullPointerException if `name` is `null`
public static String label(String name) {
    return java.util.Objects.requireNonNull(name).strip();
}
~~~~

**Special boundary:** **the main description ends when the first block tag begins**. Do not place a new description paragraph after `@return` expecting it to render as part of the main description; if you want to add more, put it inside the corresponding tag's content or write it above the block tags.

### 6.2. Inline Tags

Inline tags such as:

- `{@inheritDoc}`: pulls inherited documentation from the overridden method.
- `{@link java.util.List}`: still supported if authors prefer traditional JavaDoc.
- `{@code ...}`, `{@literal ...}`: handles special literals/formatting; for simple text, Markdown code spans can be used.
- `{@snippet : ... }`: code sample with richer metadata/markup than fenced code.
- `{@summary ...}`: controls the summary included in API listing tables in special cases.

**Key point:** inside a **Markdown code span** and **fenced/indented code block**, sequences like `{@inheritDoc}`, `@param`, or `{@link ...}` are treated as **literal text**, without triggering JavaDoc tags. To make a tag active, place it **outside the code block/span**.

Literal example:

~~~~java
/// To write the literal text `{@inheritDoc}` in an example:
///
/// ~~~text
/// {@inheritDoc}
/// @param sample
/// ~~~
///
/// The code block above does not perform documentation inheritance.
public void printExample() { }
~~~~

### 6.3. Reusing Documentation When Overriding

~~~~java
interface LabelSource {
    /// Returns the current label.
    /// @return the label string
    String currentLabel();
}

final class CachedLabelSource implements LabelSource {
    /// {@inheritDoc}
    @Override
    public String currentLabel() {
        return "ready";
    }
}
~~~~

JavaDoc can inherit documentation between **Markdown** and **traditional** comments without requiring both declarations to use the same format. However, `{@inheritDoc}` must still appear in a **valid method-override context** and follow JavaDoc rules; do not use it as a mechanism to include an entire Markdown file.

### 6.4. Fenced Code vs. `{@snippet}`: Which to Choose?

**Fenced code**:

- Great for short blocks illustrating usage.
- Easy to read directly in source.
- Can include an **info string** such as `java` or `text`; JavaDoc can generate a CSS class for separate presentation tools to perform syntax highlighting.
- **Does not guarantee compiling/testing** the example inside the comment.

**`{@snippet}`**:

- Suitable when you need links to Java declarations inside code, marked regions, line highlighting, or pointing to external snippet sources.
- Has its own syntax and rules; not all text in `{@snippet}` compiles automatically.
- Should be used when you already have a process to **test code samples** to prevent documentation from drifting out of sync with the implementation.

Do not arbitrarily add JavaScript highlighting libraries to public documentation pages; if using `javadoc --add-script` or a custom stylesheet, there must be a review for provenance, CSP/security, and accessibility.

## 7. Complete Lab: A Java Class Using `///`

Create the directory (this is a **template for learners to practice on their own**; STEP_4 does not create separate example files):

```text
src/
  com/
    example/
      docs/
        Labels.java
        package-info.java
        doc-files/
          usage.md
```

### 7.1. File `src/com/example/docs/Labels.java`

~~~~java
package com.example.docs;

import java.util.List;
import java.util.Objects;

/// Normalizes a [List] of display labels.
///
/// Each element is processed with [String#strip()] and blank
/// elements are removed. Input order is preserved.
///
/// # Example
///
/// ~~~java
/// var result = Labels.normalize(List.of(" An ", "", "B "));
/// // result.equals(List.of("An", "B")) == true
/// ~~~
///
/// Read more in [List documentation][List] or [java.base/].
///
/// @since 1.0
public final class Labels {

    private Labels() { }

    /// Returns a new list containing non-blank labels.
    ///
    /// @param input the input list; neither the list nor any element
    ///              may be `null`
    /// @return list of labels with whitespace stripped and empty strings removed
    /// @throws NullPointerException if `input` or an element is `null`
    public static List<String> normalize(List<String> input) {
        Objects.requireNonNull(input, "input");

        return input.stream()
                .map(s -> Objects.requireNonNull(s, "element").strip())
                .filter(s -> !s.isEmpty())
                .toList();
    }
}
~~~~

**Explanation of the example:**

- `Labels` is a public API type, with the doc comment placed before the class.
- `[List]` resolves thanks to `import java.util.List;`.
- `[String#strip()]` points to a Java SE method available since Java 11.
- `///` on blank lines ensures the description is not split.
- The `~~~java` code fence in the source is supported by CommonMark. In this lesson's Markdown file, an outer `~~~~java` fence is used to avoid nested fence confusion when rendering.
- `@since 1.0` indicates the **example library's version**, not that the method was added in Java SE 1.0.
- The code uses stable Java APIs; **no preview features are used**.

### 7.2. File `src/com/example/docs/package-info.java`

~~~~java
/// Provides label-sanitizing utilities for the application.
///
/// The API is documented using **Javadoc Markdown**.
///
package com.example.docs;
~~~~

`package-info.java` is the **recommended way** for package descriptions; do not create a new `package.html` just to imitate the old system. Package annotations can be added if needed according to Java syntax.

### 7.3. File `src/com/example/docs/doc-files/usage.md`

~~~~markdown
# Guide to Using Labels

Input labels are processed without modifying the original list.

Example:

```java
var normalized = com.example.docs.Labels.normalize(
        java.util.List.of(" An ", "", "B "));
```

Use an API link to [com.example.docs.Labels].
~~~~

**This is a standalone Markdown document**; do not add `///` before each line. `javadoc` supports `doc-files/*.md`, processing it into an additional page for the package, with the title taken from the first heading. Links and JavaDoc tags in the file can be processed by the standard doclet mechanism; links must be checked after generating HTML.

**Do not use Pandoc-style YAML front matter** in `doc-files/*.md` expecting JavaDoc to understand that metadata. Javadoc Markdown is not synonymous with an arbitrary static-site generator.

### 7.4. Compiling and Building HTML

On **JDK 23+** with both `javac` and `javadoc`:

```sh
java --version
javac --version
javadoc --version

# Compile Java source normally. No --enable-preview needed.
javac --release 23 -encoding UTF-8 -d out \
    src/com/example/docs/Labels.java \
    src/com/example/docs/package-info.java

# Build documentation for the package, catching common errors.
javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d build/docs \
    -sourcepath src com.example.docs
```

**Conditions for using the commands above:**

- The `src/com/example/docs` directory contains the exact Java/package sources illustrated.
- The shell example is Bash/POSIX, using `\` for line continuation; on PowerShell, write it on one line or use PowerShell's line continuation.
- JDK 23+ supports `///`. If using an older `javac`/`javadoc`, results may differ or documentation may be lost.
- `-Xdoclint:all` detects common syntax/reference/missing/accessibility/HTML issues, while `-Werror` turns warnings into build failures.
- If a project currently lacks docs for other public APIs, `-Werror` can fail the build; fixing docs should follow policy rather than disabling checks globally.
- These commands are **instructions to run yourself**, not executed during the Knowledge authoring step.

### 7.5. Output to Verify

After running `javadoc`, open:

```text
build/docs/index.html
build/docs/com/example/docs/package-summary.html
build/docs/com/example/docs/Labels.html
```

In the browser, confirm:

1. The `Labels` class section has the description, without losing the first half due to a blank line.
2. The “Example” heading and code fence render properly, without exposing `~~~` markers as raw text.
3. The `List` and `String#strip()` links navigate to valid APIs.
4. The `normalize` method has `@param`, `@return`, and `@throws` with accurate content.
5. The package page displays the introduction.
6. The `doc-files/usage.md` file is processed into supplemental documentation; actual output paths and links should be inspected rather than guessed blindly.
7. There are no broken links, HTML lacking semantic headings, accessibility errors, or Markdown content printed raw.

**Compiling alone without running `javadoc` does not test JEP 467.** Conversely, generated docs with broken HTML layout are not a passing test either.

## 8. `@snippet`, Code Fences, and Keeping Examples in Sync with Source

When a comment contains an example:

~~~~java
/// Quick example:
///
/// ~~~java
/// var result = Labels.normalize(List.of(" A ", ""));
/// ~~~
~~~~

`javadoc` **displays** that block, but **does not automatically prove it compiles or matches real behavior**. Current options:

| Option | Advantage | Testing Responsibility |
| --- | --- | --- |
| Markdown code fence | Fast, readable, suited for 1–10 lines of usage | CI verifies via unit tests or a snippet test harness if needed |
| Inline `{@snippet}` | Supports region marking/highlighting and JavaDoc semantics | Ensure valid tag syntax and compilable content |
| External `{@snippet file=...}` | Can share testable source files with docs | Manage snippet paths, versions, and CI |
| `doc-files/*.md` | Suitable for long guides, diagrams, explanations | Test navigation, links, HTML/accessibility |
| Traditional `/** ... */` | Suitable for codebases needing legacy compatibility | No forced migration to `///` |

**Minimal inline snippet example** (used in a real method comment, replacing `Labels` with the appropriate API):

~~~~java
/// Usage example:
///
/// {@snippet :
/// var values = java.util.List.of(" A ", "");
/// var normalized = Labels.normalize(values);
/// }
public void demo() { }
~~~~

Javadoc has rules for balancing curly braces and processing content for `{@snippet}`. **Do not place snippet content inside a fenced Markdown code block** if you want JavaDoc to actually process the inline tag; inside a code block it will be literal text.

**Distinguishing the info string from highlighting tools:** a `~~~java` or ```java` line lets JavaDoc generate CSS class metadata, but does not mean the browser comes with a complete syntax highlighter. When customizing docs UI, prefer trusted tools and review embedded code/scripts.

## 9. Controlled Migration from Traditional JavaDoc to Markdown

**There is no mandatory requirement to convert every `/** ... */` into `///`.** JEP 467 explicitly set the goal of **not breaking how old comments are interpreted**, while not promising an automated conversion tool.

### 9.1. Classifying Comments Before Editing

| Comment Type | Keep or Convert? | Reason |
| --- | --- | --- |
| Short method docs with many valid `{@link}` tags | Can **keep as-is** | Already works well; little benefit from changing |
| Newly written docs with many lists and code samples | Prefer **`///` Markdown** | Easy to read in source |
| Old Javadoc with complex HTML tables, captions, `scope`, `headers` | Keep HTML or refactor separately | Avoid losing accessibility when converting to pipe tables |
| Public API docs covered by snapshot tests | Convert in **small batches**, with snapshot comparison | Protect HTML content and links |
| Comments with `<p>`, `<pre>`, `{@code}` in many places | Can convert if output is equivalent | Reduces syntax noise, but requires checking escaping |
| Source that must be compiled **and have docs built** by JDK 17/21 | **Check pipeline first** | Javadoc older than 23 does not support `///` as documentation |
| Custom doclet/plugin/AST parser | Upgrade parser/tooling before migrating | Markdown comments are also represented in the Compiler Tree API |
| Comments that are just maintainer notes, not API contracts | Keep `//` or `/* */` | Internal notes should not leak into public docs |

### 9.2. Common Syntax Mapping

| Traditional JavaDoc | `///` Markdown | Notes |
| --- | --- | --- |
| `<p>` | Empty `///` line between paragraphs | Do not insert a physical blank line |
| `<b>bold</b>` | `**bold**` | CommonMark |
| `<em>emphasis</em>` | `*emphasis*` | CommonMark |
| `{@code value}` | ``value`` | When only inline code is needed |
| `<pre>{@code ... }</pre>` | Fenced code `~~~java` | Must preserve proper escaping/indentation |
| `{@link java.util.List}` | `[java.util.List]` | Java element link |
| `{@linkplain List description}` | `[description][List]` | Link with custom display label |
| `<ul><li>...` | `- ...` | Easy to read in source |
| `<table>...` | GFM pipe table **when simple** | Keep HTML if captions/accessibility are needed |
| `@param` / `@return` | **Keep JavaDoc tags** | Do not turn them into Markdown list labels |

### 9.3. Reviewable Migration Steps

1. Pick **one package or new API**, do not change the entire codebase.
2. Use **JDK 23+** for JavaDoc; for production today, prefer a maintained JDK such as **25 LTS**.
3. Save **old HTML**/screenshots or a link map for comparison.
4. Convert paragraphs, lists, and code fences; keep **JavaDoc tags** in context.
5. Switch appropriate type/method links to **`[JavaElement]`**, without recklessly altering external URLs.
6. Run **`javadoc -Xdoclint:all -Werror`** (or the project's approved policy).
7. Inspect the rendered HTML: headings, code, tables, package navigation, links, Unicode.
8. Merge only when API contract content has not disappeared; update custom doclets/IDEs/build plugins if needed.

**Common pitfall:** When converting `<pre>` or code spans, sequences like `{@link ...}` inside code can become **literal text** instead of active tags. This may be right for a code sample, but verify that any intended live link sits outside the literal block.

## 10. Building CI for Documentation: Automated Checks and Visual Inspection

A reliable pipeline needs **source compilation, docs generation, link checking, and accessibility review**; Markdown is easy to write but does not eliminate documentation bugs.

### 10.1. Basic Commands

With the sample source in Section 7, on JDK 23+:

```sh
# Verify the actual toolchain in use, especially when multiple JDKs are installed.
java --version
javac --version
javadoc --version

# Check for dangling doc comments in the compiler when needed.
javac --release 23 -Xlint:dangling-doc-comments \
    -encoding UTF-8 -d out \
    src/com/example/docs/Labels.java \
    src/com/example/docs/package-info.java

# Generate HTML and enable DocLint groups.
javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d build/docs -sourcepath src com.example.docs
```

**Do not use `--disable-line-doc-comments`** if you want `///` lines to be understood as Markdown documentation comments. This option appears in modern `javac`/`javadoc` versions to **disable** line documentation comments; it is not a flag needed to enable a new feature.

### 10.2. What Does DocLint Check?

| Group | Risk Category |
| --- | --- |
| **`syntax`** | Problems with documentation/tag syntax |
| **`reference`** | Symbol/tag references fail to resolve properly |
| **`missing`** | Missing docs or tags for APIs that should be documented |
| **`html`** | Malformed HTML structure, invalid tag nesting |
| **`accessibility`** | Common accessibility issues, such as images lacking descriptive text or unsuitable tables |

`-Xdoclint:all` requests checking all corresponding groups; `-Werror` treats warnings as errors during the docs build step. For large libraries, `-Xdoclint:reference,syntax,html,accessibility` can be used initially to avoid hitting all `missing` debt at once, then expanded when resources allow. This is a **group policy choice**, not a limitation of JavaDoc Markdown.

### 10.3. Crucial Limitation: Broken Markdown May **Not Report Any Error**

Oracle notes that, aside from JavaDoc tag usage, many sequences that authors consider bad Markdown are still treated by CommonMark as valid content and rendered **as verbatim text**.

Example:

~~~~java
/// ## Heading
///
/// ```java
/// System.out.println("Example but forgot to close fence");
public class MissingFence {
}
~~~~

You cannot rely solely on `javadoc` returning a non-zero exit code. You must inspect the generated HTML to catch **semantic and layout errors**: missing code blocks, broken tables, wrong links, unusual heading levels.

**CI policy should have two layers:**

- **Automated:** compile + Javadoc DocLint, broken internal links, HTML checker, unit/snippet tests.
- **Content review:** preview HTML after every major change; check summaries, code samples, accessibility, and key links.

### 10.4. Reproducible Docs Generation and Diff Testing

- Pin the **JDK vendor/patch and plugin version** generating the docs.
- Keep `-encoding UTF-8` and `-charset UTF-8` consistent.
- When reproducibility is needed, use JavaDoc options supported by the JDK to manage timestamps (for example `-notimestamp` or `--date` depending on version); do not copy HTML generated by an old JDK without rebuilding.
- Diff meaningful content elements, avoiding treating cosmetic/stylesheet changes as API contract failures.
- Check external links with a dedicated tool when needed, because DocLint **is not a web crawler verifying every Internet URL**.
- Do not publish build logs containing sensitive paths/private API descriptions if the docs are not public.

### 10.5. Security Risks of HTML and Scripts in Docs

Markdown allows **a degree of raw HTML**, and JavaDoc can be customized with CSS/JavaScript. This **does not make all inputs safe** if taking comments from untrusted sources. For public documentation systems, avoid embedding uncontrolled scripts and require review of HTML, content sanitization, link targets, and the docs viewer.

Javadoc source is a form of **website build input**. If building docs from unvetted contributions, treat it as part of supply-chain review, not merely code that has no runtime impact.

## 11. Compatibility from Java 23 to Current JDKs

JEP 467 entered **JDK 23 as an official feature**, so using it on JDK 24/25/27 has no preview → final transition. However, **toolchain support, minimum runtime, and compiler release target** are three distinct concerns.

| Scenario | Correct Handling |
| --- | --- |
| Java source running on JDK 23, using `///` | Use `javadoc` 23+, no preview needed |
| Codebase minimum runtime Java 21 | Can keep API/language target at 21; `///` docs are only guaranteed when built with Javadoc 23+ |
| Building with JDK 25 LTS | Use JDK 25's `javac`/`javadoc`; do not enable preview just for docs |
| Building docs with JDK 27 | JavaDoc Markdown continues to be supported; check custom docs tooling |
| Developers running old IDEs/extensions | Upgrade syntax/highlighting/parser support, inspect actual generated docs |
| A module uses preview primitive patterns/Structured Concurrency | That is a separate dependency; JavaDoc Markdown **does not make preview code final** |
| Project has a custom doclet or Compiler Tree API plugin | Must handle Markdown doc comment nodes properly, test compatibility |
| Existing docs use traditional comments | Can keep them as-is; there is no removal deadline just because JEP 467 arrived |

### 11.1. Distinguishing Documentation Version from Class File Version

Example on JDK 25:

```sh
# Java API only uses features suitable for Java 21.
javac --release 21 -d out src/com/example/docs/Labels.java

# Use Javadoc 25 to render Markdown docs.
javadoc -sourcepath src -d build/docs com.example.docs
```

If the Java code in the example only uses APIs available in Java 21, the **bytecode target can be 21** even though the documentation comments are processed by a newer Javadoc. However, **do not rely on assumptions to skip JVM 21 tests**: dependencies and packaging must also be compatible.

### 11.2. No Preview Minor Class-File Version Just Because of `///`

Java code using `///` without **using preview APIs/features** compiles into normal class files with `minor version 0` per the release target. **`///` does not produce a 67.65535 class file**. Conversely, code using JDK 23 preview language/APIs can produce preview class files and be subject to that release's restrictions.

### 11.3. When Should You Not Migrate to `///` Immediately?

- The team must support **generating documentation with a JDK below 23**.
- Custom doclets or AST inspection plugins **do not yet handle Markdown doc comments**.
- Existing docs depend on complex HTML where Markdown tables would lose semantics.
- Migration lacks regression tests for generated HTML.
- Switching formats creates no real benefit over keeping working `/** ... */` comments.

**Recommendation:** when starting a new API on a supported JDK, pick the format easiest to maintain; for legacy code, decide based on **benefit, tooling, and evidence**, not trends.

## 12. Common Errors and Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Javadoc does not see `///` description | Using Javadoc before 23 or `--disable-line-doc-comments` | Run `javadoc --version`, remove the disable flag |
| Only the **last part** of the description appears | A **physical blank line** split the `///` sequence | Use an empty `///` instead of a real blank line |
| Comment appears on an unintended declaration | Comment placed in the wrong position relative to annotations/declaration | Move immediately before the entire declaration |
| JavaDoc drops one of two adjacent comments | Multiple documentation comments before one declaration | Use only **one** complete comment |
| Literal `**bold**` appears verbatim | Wrong Markdown context, code block, or HTML block | Review CommonMark parsing/indentation |
| Fence does not become a code block | Missing closing fence or wrong indentation | Add fence and inspect rendered HTML |
| `@param` does not appear as a tag | Placed inside a code span/fenced block | Move the tag outside the literal region |
| Paragraph added after `@return` is not in main description | Main description ended at the first block tag | Move description before block tags or into the tag |
| Link `[List]` does not navigate to API | Missing import / symbol does not resolve | Use `[java.util.List]` or add import |
| Overloaded method link is wrong | Missing signature or unescaped array brackets | Write full link and inspect HTML |
| Table renders but lacks a caption | Simple GFM table has no caption | Keep a semantic HTML table if needed |
| `{@snippet}` renders as literal text | Inside a Markdown code span/fence | Place the inline JavaDoc tag outside the code block |
| `doc-files/*.md` renders as plain text | Wrong file location or old toolchain | Place under package `doc-files` directory, use Javadoc 23+ |
| YAML front matter renders as text | JavaDoc does not support Pandoc-style metadata | Remove front matter, use headings/docs options |
| `javadoc` generates HTML with broken URLs | DocLint does not crawl every external link | Add a link checker / CI HTML review |
| `-Werror` fails the docs build | DocLint warnings exist in other docs | Fix missing docs or scope checks carefully |
| Source with `///` compiles on JVM 21 but old docs are lost | `javac` compilation and `javadoc` rendering are separate tools | Pin Javadoc 23+ for docs, test compiler/runtime separately |
| Passing `--enable-preview` still leaves docs broken | Preview is unrelated to JEP 467 | Fix syntax/docs pipeline rather than adding flags |
| Custom doclet breaks after JDK upgrade | Parser/AST API does not yet support line comments | Upgrade custom doclet, write tests for each comment form |

**Do not disable all of DocLint to hide one broken link.** Distinguish between Markdown parsing, JavaDoc reference resolution, Java source compilation, and HTML accessibility issues; each has its own verification tool.

## 13. Lab Test Matrix

| Test ID | Content | PASS Evidence | Why Needed? |
| --- | --- | --- | --- |
| **DOC-01** | Confirm JDK/Javadoc ≥ 23 | Prints accurate `javadoc --version` | Avoid mistaking `///` being ignored by older JavaDoc |
| **DOC-02** | `///` immediately before class | Class page has summary | Confirm comment attaches to right declaration |
| **DOC-03** | Blank line using `///` | All paragraphs present in HTML | Prevent splitting comment |
| **DOC-04** | Markdown list / bold / inline code | Renders as semantically valid HTML | Do not check tool exit code alone |
| **DOC-05** | Fenced code with info string | Code block renders, preserves whitespace | Avoid code appearing as plain text |
| **DOC-06** | Java type link `[List]` | Link navigates to `java.util.List` | JavaDoc symbol resolution |
| **DOC-07** | Method link `[String#strip()]` | Link targets exact method | Not just text in square brackets |
| **DOC-08** | Array method reference | `char\[\]` escaped, link resolves | Avoid Markdown parser conflict |
| **DOC-09** | `@param` / `@return` / `@throws` | Method docs have all three sections accurately | Clear API contract |
| **DOC-10** | `{@inheritDoc}` on override | Docs inherited from interface | Does not require both sides to share comment format |
| **DOC-11** | `package-info.java` | `package-summary.html` shows intro | Standard package documentation |
| **DOC-12** | `doc-files/usage.md` | Supplemental doc page appears | Extended documentation |
| **DOC-13** | DocLint reference/syntax | No unresolved errors/warnings | Protects links and tags |
| **DOC-14** | `-Werror` per policy | CI fails on warnings | Prevent silently shipping errors |
| **DOC-15** | Visual HTML check | Headings/lists/code/tables accurate | Catches CommonMark mistakes that throw no exceptions |
| **DOC-16** | Build code with `--release 21` if needed | Class target/runtime tests pass | Separates docs from Java language compatibility |
| **DOC-17** | Project with custom doclet | Renders both `///` and `/**...*/` properly | Ensures tooling does not skip the new form |
| **DOC-18** | CI on a maintained JDK | Reproducible docs build and links | Ensures knowledge remains valid across JDK upgrades |

**Do not mark PASS merely because an HTML directory was produced.** There must be **content inspection**, especially for Java element links and code examples. DocLint is a supporting tool, not a certification of all HTML or prose quality.

### Self-Practice Exercises

**Exercise A — Controlled syntax switch.** Write a `sum` method with `/**...*/` containing `@param`, `@return`, and a code sample. Convert it to `///`. Compare HTML before/after. **Expected:** no contract content is lost, and the code block is easy to read.

**Exercise B — Blank lines.** Insert a physical blank line between two `///` groups; build docs, then fix it to an empty `///` line. **Expected:** only the contiguous version contains both description paragraphs.

**Exercise C — Java references.** In `Labels` docs, write `[List]`, `[String#strip()]`, and `[String#copyValueOf(char\[\])]`. **Expected:** valid type/method links, no raw syntax printed.

**Exercise D — Code samples.** Compare fenced code with `{@snippet}`, try a real API example, and verify the code compiles through a separate test. **Expected:** docs render properly, and the unit test confirms behavior.

**Exercise E — Documentation for packages.** Create `package-info.java` and `doc-files/usage.md`, then build API docs. **Expected:** package page and supplemental doc are linked, without needing YAML frontmatter.

**Exercise F — Negative link test.** Change `[String#strip()]` to a nonexistent method; enable DocLint. **Expected:** a diagnostic or broken link is caught via docs checks; do not release unfixed artifacts.

**Exercise G — Backward support.** Compile source with a newer JDK using `--release 21`, build docs with `javadoc` 25, and run unit tests on JVM 21. **Expected:** runtime target 21 does not mean “must use Javadoc 21 to render `///`”.

## 14. Review Questions and Answers

**Q1 — Since which version are Markdown documentation comments official?**

**JDK 23**, per **JEP 467**. This is a **standard doclet** feature, not preview. Newer JDK releases continue to support it.

**Q2 — Why is `///` different from `//`?**

`//` is a regular comment; a contiguous sequence of `///` lines immediately before a declaration is a **Markdown documentation comment** recognized by JavaDoc.

**Q3 — How do you write a new paragraph without making JavaDoc lose part of the comment?**

Insert an **empty `///` line**, not a **physical blank line**, inside the sequence.

**Q4 — Does JavaDoc Markdown remove `/** ... */`?**

No. **Both remain supported** and can coexist in the same source file on different declarations. There is no mandatory conversion deadline.

**Q5 — How does `[List]` differ from `[List](https://...)`?**

`[List]` is a **JavaDoc element reference** resolved via symbol context; `[List](https://...)` is a Markdown URL link with an explicit destination.

**Q6 — Can `@param` and `{@inheritDoc}` be used inside `///`?**

Yes. JavaDoc block/inline tags still work **outside literal regions** of code spans/fenced code. `{@inheritDoc}` also works between traditional and Markdown comments on eligible method overrides.

**Q7 — When should you use an HTML table instead of a GFM pipe table?**

When you need captions, header associations, or special layout/semantics/accessibility that simple pipe tables cannot express fully.

**Q8 — Why can a `javadoc` build succeed while still having Markdown mistakes?**

Because many sequences that are wrong relative to the author's intent are still valid plain text in CommonMark. An unclosed code fence may only break HTML layout without raising a JavaDoc tag error.

**Q9 — Are `--enable-preview` or an incubator module needed for JEP 467?**

No. This is standard JavaDoc tooling from JDK 23. Preview/incubator flags only matter if the **source actually** uses another corresponding feature.

**Q10 — Does minimum runtime 21 mean docs must be generated with Javadoc 21?**

No. You can choose **compiler release target 21** and **Javadoc 23+** to build docs; however, you must test tooling, source, dependencies, and runtime per your support process.

## 15. Project Adoption Checklist

- [ ] Know the exact **JDK/Javadoc actually running**; JDK 23 or newer.
- [ ] Do not call JEP 467 a preview feature; do not add `--enable-preview` just for `///`.
- [ ] All documentation comment lines start with `///` and are **contiguous**.
- [ ] Blank lines inside comments still have the `///` prefix.
- [ ] Comments sit immediately before declarations, before annotations/modifiers.
- [ ] No two JavaDoc comments sit adjacent to each other causing part of the description to be dropped.
- [ ] First summary sentence is concise and reflects the API contract.
- [ ] Markdown headings start appropriately with a clear hierarchy.
- [ ] Code blocks have closing fences and preserved indentation.
- [ ] JavaDoc tags sit **outside code spans/blocks** when they must execute.
- [ ] `@param`, `@return`, `@throws` describe real method conditions.
- [ ] Java element links to classes, fields, and methods have been verified.
- [ ] Links to array-parameter methods have proper escaping when using reference syntax.
- [ ] Complex tables have accessibility checks; do not force every table into GFM.
- [ ] `{@snippet}` and external snippets are tested alongside source when possible.
- [ ] `package-info.java` and `doc-files/*.md` sit in the right places in the source tree.
- [ ] Do not use Pandoc YAML frontmatter to store JavaDoc metadata.
- [ ] Do not use `--disable-line-doc-comments` in docs builds that use `///`.
- [ ] CI has `-Xdoclint:all` / equivalent policy and handles warnings.
- [ ] Generated HTML is reviewed: layout, navigation, anchors, links, Unicode.
- [ ] External links are checked with a separate tool if needed.
- [ ] No untrusted scripts/HTML are used on the docs site.
- [ ] For codebases still running Java 21, separate **runtime compatibility** from the **docs toolchain**.
- [ ] Custom doclets/IDEs/build plugins already support `///`.
- [ ] Production/docs pipelines select a JDK/vendor **still receiving security patches**; do not keep non-LTS JDK 23 as a long-term target.

## 16. Conclusion and Current Usage Direction

**JEP 467 made Markdown documentation comments an official JavaDoc capability starting in Java 23.** The `///` syntax lets you write clearer docs closer to modern technical prose while remaining compatible with JavaDoc tags and links to Java declarations. This feature is **not preview** and **does not force replacing** stable traditional JavaDoc comments.

Sustainable usage on current JDKs:

- **Write new docs with `///`** when it makes source/docs easier to maintain.
- **Keep `/**...*/`** when legacy code is already good and toolchain constraints exist.
- **Use Java element references** to avoid hardcoding URLs.
- **Build docs with a maintained JDK 23+**, enable DocLint, and inspect actual HTML.
- **Test code examples** independently; readable Markdown does not guarantee accurate examples.
- **Upgrade docs tooling in a controlled way**, without carrying unrelated preview/legacy flags into the build.

This lesson belongs to the **Java 23 module**, but the knowledge remains applicable through **JDK 25 LTS and JDK 27**. When working on a specific project, always consult the **JavaDoc Guide, doc-comment specification, and Javadoc command manual for the exact target JDK/vendor**, because rendering/IDE/plugin capabilities can evolve across releases.

## Official References

- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — official proposal, delivered in JDK 23; `///` syntax and Compiler Tree API.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — Java 23 release feature list.
- [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — confirms inclusion of JavaDoc Markdown in JDK 23.
- [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — line contiguity, links, tables, tags, code, headings, HTML, and doc-files.
- [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — confirms syntax and support in current JDKs.
- [Oracle Java 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — parsing details, reference tags, block tags, and standalone docs.
- [Oracle Java 26 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html) — cross-check newer doclet rules.
- [Oracle Java 23 — javadoc Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — `-sourcepath`, `-encoding`, `-Xdoclint`, `-Werror`, `--disable-line-doc-comments`.
- [Oracle Java 23 — javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — compiler release target and dangling-doc-comments checks.
- [CommonMark Specification](https://spec.commonmark.org/) — Markdown parsing rules, code fences, links, and block contexts.
- [GitHub Flavored Markdown — Tables Extension](https://github.github.com/gfm/#tables-extension-) — pipe tables (Javadoc supports the simple form).
- [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html) — using the feature on JDK 25 LTS.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing a distribution/JDK still receiving security updates.
