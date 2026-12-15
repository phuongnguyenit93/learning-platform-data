# Code Spans, Fenced Code Blocks, and Content Containing Java Comments in Javadoc Markdown

> **Chapter:** Javadoc Markdown  
> **Module:** `JAVA_VERSION_JAVA23` — examines improvements introduced around Java 23 that remain useful for modern Java, especially **Markdown Javadoc, tooling, and libraries**, while distinguishing standard features from preview/incubator ones to use mechanisms suitable for current JDKs.  
> **Currency:** Cross-checked on **29/11/2026** against **Oracle JDK 27** documentation and [JEP 467](https://openjdk.org/jeps/467). **Markdown Documentation Comments is an official feature since JDK 23, still usable on JDK 24–27**; requires no `--enable-preview` and depends on no incubator module. This lesson uses only mechanisms that still apply. Traditional `/** ... */` is compared to understand lexical pitfalls, **not** to recommend outdated workarounds.

## 1. Problem: API Docs Must Display Code Exactly as Written

When writing Javadoc for Java libraries, at least three kinds of content are easily misunderstood:

- **A short expression inside a sentence:** `List.of("a", "b")`, `@Override`, `{@link String}`, or pattern `.*/`. These must appear **verbatim, inline**—that is the job of a **code span**.
- **A multi-line program excerpt:** with indentation, `//`, `/* ... */` comments, Java annotations, braces, and `<` and `>` comparison operators. These must render as a **code block**; a Markdown fenced code block is a readable choice.
- **Content containing the block comment terminator `*/` itself:** a regular expression, glob, prose discussing Java comments, or a code sample containing `/** ... */`. Putting `*/` inside **traditional Javadoc `/** ... */`** causes the Java lexer to close the comment prematurely. **`///` Markdown documentation comments** avoid that limitation because each line is an end-of-line comment.

The lesson goal is to **distinguish the three processing layers** so you avoid fixing problems with unnecessary escaping hacks:

1. **Java lexer:** recognizes `///` as a single-line comment form and groups consecutive lines into a documentation comment.
2. **Markdown/CommonMark parser:** turns backtick code spans, fenced/indented code blocks, links, and headings into display content.
3. **Javadoc tag processor and Standard Doclet:** interprets `@param`, `@return`, `{@link ...}` **where permitted**, then produces HTML. **Tags inside code spans/code blocks are not interpreted** as Javadoc tags.

Remember: **neither the Java file name nor the editor decides whether code is treated as a tag**. Whether content sits **inside or outside a literal code region** decides that.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Write documentation comments using **contiguous** `///` lines, including internal blank lines.
2. Use **single-backtick** and **double-backtick** delimiters for code spans when content contains backticks.
3. Place Java snippets inside **fenced code blocks** with the `java` info string, preserving indentation and braces.
4. Accurately display `//`, `/* ... */`, `*/`, `///`, regex/glob patterns, and Javadoc tags as **literal code**.
5. Distinguish **Markdown code blocks** from **`{@snippet}`** when highlighting/links/testability are needed.
6. Use `javadoc`, DocLint, and HTML inspection to verify accurate results on JDK 23+.

## 2. How Did Java 23 Standardize Markdown Javadoc?

Before Java 23, API documentation was mainly written using **traditional documentation comments** `/** ... */` combining HTML and Javadoc tags. **JEP 467** adds **Markdown documentation comments** via sequences of `///` lines placed before declarations.

| Characteristic | Markdown Documentation Comment `///` | Traditional Documentation Comment `/** ... */` |
|---|---|---|
| Status | **Standard** from JDK 23; JDK 27 continues support. | Still supported; not legacy or removed. |
| Primary content | CommonMark + Javadoc tags/extended links. | HTML + Javadoc tags, appropriate escape sequences. |
| Short code | Backtick **code span**. | `{@code ...}` or HTML. |
| Multi-line code | Fenced code block (backticks or tildes), indented block, or `{@snippet}`. | `{@snippet}`; or older `<pre>{@code ...}</pre>`. |
| `*/` sequence in content | **Allowed**, because it does not close a block comment. | **Cannot be written directly** in comment: closes the block comment. |
| Special startup flags | **No** preview/incubator flags for JEP 467. | None. |

Both comment forms **can appear in the same Java file**. Migrating all old docs is not mandatory, yet when writing examples with `*/` or heavy Markdown, `///` reduces lexical error risk.

### 2.1. Minimal, Current-Syntax Example

~~~~java
/// Text **normalization** utility.
///
/// Returns the input as a string; method name is `echo(String)`.
public final class Echo {
    private Echo() {}

    /// Returns a non-null string.
    ///
    /// @param text content to validate
    /// @return the same string passed in
    public static String echo(String text) {
        return java.util.Objects.requireNonNull(text);
    }
}
~~~~

In the example, the `///` sequence right before the class creates Javadoc for the **class**; the `///` sequence right before the method creates Javadoc for the **method**. `@param` and `@return` are **real Javadoc block tags**, not literal code words, because they sit outside code spans/blocks.

Compile and generate docs with JDK **23 or newer**:

```bash
javac Echo.java
javadoc -d docs Echo.java
```

**Do not** pass `--enable-preview` for Javadoc Markdown. If a build system uses an older JDK toolchain, upgrade the **Javadoc toolchain** to JDK 23+ instead of trying to enable a nonexistent preview flag.

## 3. How `///` Lines Are Grouped into One Documentation Comment

Oracle describes the processing algorithm from JDK 23 through JDK 27:

1. Each line starts with **optional whitespace + three slashes** `///`.
2. The doclet strips the leading whitespace and those three slashes.
3. Then it strips the **minimum common leading indentation** across **non-empty** lines (similar to `stripIndent`).
4. It preserves remaining **relative indentation** and **trailing spaces**, because Markdown uses them for code and hard line breaks.
5. `///` lines must be **contiguous**; to include a blank line inside the description, you must still write **`///`** on that line.

### 3.1. Correct: Blank Line Belongs to the Same Comment

~~~~java
/// First paragraph.
///
/// Second paragraph, containing `Map<String, Integer>`.
///
/// - One item.
/// - Another item.
public final class TwoParagraphs {
    private TwoParagraphs() {}
}
~~~~

Between the two paragraphs, **the line containing only `///`** is a blank line **inside the Markdown comment**, because the entire comment sequence remains contiguous.

### 3.2. Wrong: Inserting a True Blank Line Between Two `///` Groups

The example below **compiles in Java** yet **does not generate one Javadoc comment with two paragraphs as intended**:

~~~~java
/// First paragraph that the author thinks is part of the same comment.

/// Only the group closest to the declaration is the documentation comment.
public final class BrokenContinuity {
    private BrokenContinuity() {}
}
~~~~

The blank line **without `///`** broke the documentation comment chain; the first comment became a **dangling documentation comment**, and only the group immediately before the declaration is used. On newer JDKs, `javac -Xlint:dangling-doc-comments` can help investigate.

**Similarly:** inserting a `// ordinary comment` or `/* block comment */` line between two `///` groups also breaks continuity. The fix is to bring wanted display content into `///` itself or rearrange comments before the declaration.

### 3.3. Whitespace and Indentation of Fenced Code

Example:

~~~~java
    /// Example using whitespace in a code block.
    ///
    /// ```java
    /// if (ready) {
    ///     System.out.println("OK");
    /// }
    /// ```
    public void run() {}
~~~~

Above, the triple backticks sit **inside the content** of `///`, not acting as Java block comment delimiters. Lines with four extra spaces inside the code preserve relative indentation after stripping common indent. HTML output must show `System.out.println` indented deeper than `if`.

**Note on lesson formatting:** the outer Markdown layer may use four tildes to display **literal source containing triple backticks**; in the actual `.java` file you create, copy only the `/// ...` lines, **not the surrounding lesson fence**.

## 4. Code Span: Short Code Inline Within a Sentence

In CommonMark, a **code span** is opened and closed with the same sequence of **backticks**. Content inside the span renders in code style (typically monospace) and **does not process inline Javadoc tags as Javadoc commands**.

| Markdown Source Inside `///` | Meaningful Content | What Not to Do |
|---|---|---|
| ``String.isBlank()`` | Method name as literal code. | Treat it as an auto-generated API link: this is **not a link**. |
| ``@Override`` | Java annotation displayed verbatim. | Place at line start outside code where it could be parsed as an `@...` tag. |
| ``{@link String}`` | Entire curly-brace expression is literal. | Expect Javadoc to link to `String`. |
| ``Map<String, Integer>`` | Keeps generic angle brackets; renders as code. | Write `<String>` raw in HTML prose without escaping. |
| ``/* comment */`` | Displays comment markers verbatim. | Worry `*/` closes **`///`**: that does not happen. |
| ``.*/`` | Displays regex/glob snippet containing `*/`. | Drop the slash or change the example's semantics. |

### 4.1. Code Spans and Javadoc Tag Syntax Are Completely Different

~~~~java
/// Use `String.isBlank()` to check strings.
///
/// Write `{@link String}` when wanting to **print the tag syntax**
/// rather than **creating a hyperlink**.
///
/// Use {@link String} when wanting Javadoc to **link to the API**.
///
/// In Java source, `@Override` is an annotation, not
/// a Javadoc block tag describing a parameter.
public final class CodeSpans {
    private CodeSpans() {}
}
~~~~

**Expected output:** three inline spans render as code, while **`{@link String}` outside backticks** becomes a **Javadoc API link**. This is a rule stated in the JavaDoc documentation-comment specification, not a syntax-highlighter heuristic.

### 4.2. What If Content Already Contains a Backtick?

CommonMark allows **code span delimiters of two or more backticks**. If content needs to display one backtick, wrap it with **two backticks**; for content containing two consecutive backticks, use three backticks, and so on.

~~~~java
/// Displaying a single backtick: `` `name` ``.
///
/// Displaying fence syntax too: `` ```java ``.
///
/// Normal text like `Map<String, Integer>` still works as usual.
public final class BacktickSpans {
    private BacktickSpans() {}
}
~~~~

**Explanation:** in the first example, **two backticks** form the delimiter and the portion with **one backtick** inside renders literally. When both ends of the content have a space, CommonMark typically strips **one** boundary space, which separates the delimiter from inner literal backticks.

**Do not** use a backslash to try escaping a backtick **inside a code span**, because CommonMark code spans keep content literal: pick a **longer delimiter** instead of altering the string data.

### 4.3. Code Spans with `@param` and `{@code ...}`

Given source:

~~~~java
/// In this library, `@param` is an example block tag,
/// while `{@code x < y}` is an example inline tag.
///
/// @param value non-null value
/// @return that exact value
public static String identity(String value) {
    return java.util.Objects.requireNonNull(value);
}
~~~~

**The first two regions are literal**, while `@param value` / `@return` at the end **are real tags**. This snippet extracts only a **method declaration** from an existing class; it is not a standalone compilation unit. Section 9 provides complete source.

## 5. Fenced Code Block: Multi-Line Java, Preserving Comments and Indentation

CommonMark lets you create code blocks with **at least three backticks** or **at least three tildes**. Open and close with the **same character type**; the closing fence must be **at least as long as** the opening fence.

Syntax inside `///`:

~~~~java
/// Example of a Java snippet.
///
/// ```java
/// int sum = 0;
/// for (int n : List.of(1, 2, 3)) {
///     sum += n; // Java comment inside code block
/// }
/// System.out.println(sum);
/// ```
~~~~

After Javadoc strips the leading three slashes, Markdown sees:

```java
int sum = 0;
for (int n : List.of(1, 2, 3)) {
    sum += n; // Java comment inside code block
}
System.out.println(sum);
```

**There is no chance `//` at the end of `sum += n` becomes a new documentation comment**: the Java lexer already treated the entire `/// ...` line as a comment; `//` **after the prefix** is just content. Likewise, `<`, `>`, `&`, `@`, and `{@...}` inside a fenced block render as literal code, never interpreted as HTML tags or Javadoc tags.

### 5.1. What Effect Does Writing `java` After the Fence Have?

| Source | Meaning | Conclusion |
|---|---|---|
| ```java` (3 backticks + `java`) | Opens fenced block with an **info string**. | Standard Doclet uses the first word to create a CSS class on the HTML code block; usable by a syntax highlighter. |
| ```` (3 backticks, no info) | Plain fenced block. | Still displays verbatim text without a language hint. |
| `~~~java` | Also a valid code fence. | Useful when content contains many backticks. |
| ````java` (4 backticks + `java`) | Opens a length-four fence. | Allows displaying a line containing three backticks **inside** without closing early. |

**Important:** writing `java` after the opening fence **does not mean Javadoc compiles, tests, or syntax-colors Java by default**. The JDK 27 doc-comment specification states the info string contributes a CSS class; **JavaScript/CSS highlighting libraries can be added** via `--add-script`/`--add-stylesheet` if the project actively manages them. **Do not load untrusted scripts** into API docs just for colorization.

### 5.2. Example: JavaDoc Tags Inside a Fence Are Plain Text

~~~~java
/// The lines below use `@Override` and `{@link String}` as **text**.
///
/// ```java
/// @Override
/// public String toString() {
///     // {@link String} is still only a Java comment in the illustration
///     return "hello";
/// }
/// ```
///
/// @return string produced when running the real method
public String toString() {
    return "real implementation";
}
~~~~

In this case, **no Javadoc link** is generated from `{@link String}` inside the block, and `@Override` at the top of the block **does not cause an unknown-tag error**. `@return` after closing the fence is a real method tag. For runnable Java code, this declaration must sit inside a class, and the method may need an `@Override` annotation **outside the documentation comment** depending on intent.

### 5.3. An Unclosed Fence Can Swallow Tags Below

This is a critical review bug:

~~~~java
/// **Wrong** example: forgot closing fence.
///
/// ```java
/// System.out.println("hello");
///
/// @param input parameter description
/// @return result
public static String broken(String input) {
    return input;
}
~~~~

The Markdown parser can treat `@param` and `@return` as **literal code** until the end of the documentation comment, rather than processing them as real tags. **Not every Markdown construct violating the author's intent produces a Javadoc error**; an unclosed fence may render unexpected content while CommonMark still treats it as a valid code block. The fix is adding the **closing fence before Javadoc block tags**, then re-checking HTML.

## 6. The Biggest Bottleneck: `*/` Inside Java Documentation

### 6.1. Why Cannot Traditional Block Comments Contain `*/`?

The Java lexer recognizes `/*` to open a block comment and **terminates on encountering `*/`**. This occurs **before** the JavaDoc/HTML/Markdown parser gets a chance to process inner content.

**Intentional counter-example (NOT valid Java source):**

```text
/**
 * Pattern example: ".*/"
 * Another line after pattern.
 */
public void sample() {}
```

As soon as the lexer sees **the two characters `*/` inside `".*/"`**, the block comment above closes. The closing quote `"` and following characters are parsed as Java code outside the comment, causing syntax errors or unintended behavior.

**Do not fix by placing `*/` inside a string literal inside `/** ... */`**: those are still characters of the **block comment** at the Java lexer layer. Nor can you assume `{@code ".*/"}` protects `*/`, because the Java lexer processes the comment terminator **before Javadoc inline tags**.

Traditional comments have escape sequences like `@/` or `{@snippet}`/external files for special cases, yet when writing new Markdown docs on JDK 23+, using **`///`** lets you write these characters **naturally and clearly** without escape tricks.

### 6.2. Correct: Place Samples Containing `*/` After the `///` Prefix

~~~~java
/// Checks a string for a trailing slash.
///
/// Pattern `.*/` matches a string ending with `/`.
///
/// ```java
/// // A single-line comment.
/// /* A block comment inside the example */
/// String pattern = ".*/";
/// boolean matched = "/tmp/".matches(pattern);
/// ```
///
/// @param input string to check
/// @return `true` if the string ends with a slash
public static boolean endsWithSlash(String input) {
    return input.matches(".*/");
}
~~~~

**Explanation in processing order:** the Java lexer sees only end-of-line comments starting with `///`. Any `*/` appearing after the prefix **is not a token closing an open comment**. Afterward, the Standard Doclet receives Markdown, creates a **code span** for the pattern and a **fenced block** for the Java example, and processes `@param`/`@return` **outside** the block.

This example is a **method member snippet**, not a standalone Java file; Section 9 has a complete program. Real code should validate `input != null` per API contract and document exceptions if needed.

### 6.3. Three Forms of Java Comments That Can Appear in Examples

| Want to Display | Documentation Comment Line | Result in Rendered Code |
|---|---|---|
| Single-line comment `//` | `/// // note` | `// note` |
| Block comment `/* ... */` | `/// /* explanation */` | `/* explanation */` |
| Javadoc comment `/** ... */` | `/// /** API docs */` | `/** API docs */` |
| `*/` sequence in regex | `/// String regex = ".*/";` | `String regex = ".*/";` |
| New Markdown comment `///` | `/// /// API guide` | `/// API guide` |

**Note:** the second column shows **one Java source documentation line**; if you want it to form a multi-line code block, place it **between two fences** or use an indented code block. Do not scatter `/// // ...` lines in Markdown prose expecting them to merge into a block automatically.

### 6.4. Globs/Paths Containing `*/`

Filesystem libraries, log analyzers, or pattern parsers often need to describe globs containing both an asterisk and a slash:

~~~~java
/// Illustrative glob pattern displayed verbatim:
///
/// ```text
/// /home/*/*.txt
/// // Explanation line: asterisk sits before slash.
/// ```
///
/// This pattern is illustrative text only; it must not be
/// assumed to represent a valid accessible path on the running host.
public final class GlobDocumentation {
    private GlobDocumentation() {}
}
~~~~

**Why `text` on the fence?** The content here explains a pattern, **not complete Java source**. Use an info string reflecting the illustrated language so optional CSS/syntax highlighters do not mislead readers into thinking it is a full Java snippet.

## 7. Code Fences Nesting Backticks: Avoiding Premature Block Closure

A Markdown tutorial often needs to **display triple backticks themselves** as content. If opening a block with **three backticks** and a line inside also has three backticks, the parser may interpret that line as the **closing fence**.

### 7.1. Use Four Backticks to Enclose Three Backticks

~~~~java
/// Introduces Markdown fenced code syntax.
///
/// ````text
/// ```java
/// int n = 42;
/// ```
/// ````
public final class FenceTeaching {
    private FenceTeaching() {}
}
~~~~

After stripping prefixes, Javadoc sees a **length-four opening fence**, two lines containing **length-three fences** purely as data, and the final **length-four fence** closing the block.

### 7.2. Use Tildes Instead of Backticks

~~~~java
/// Example printing backticks verbatim.
///
/// ~~~text
/// ```java
/// System.out.println("hello");
/// ```
/// ~~~
public final class TildeTeaching {
    private TildeTeaching() {}
}
~~~~

Here **`~~~text`** opens a fenced code block per CommonMark, so lines with triple backticks become content. **The closing fence character type must match the opening character type**: you cannot open with three tildes and close with backticks.

### 7.3. Do Not Confuse the Lesson Markdown's Fence with Fences in Java Files

Because this lesson itself is saved as **Markdown**, `///` source examples may be wrapped by **four tildes** on the outer layer to avoid conflicting with **triple backticks inside the source**. When copying source into `.java`, copy only what is inside the lesson's block, not the tutorial document's fence.

**General rule:** if content contains N consecutive backticks on one line, pick an opening/closing fence **longer than N** or use a **tilde fence**, and inspect rendered HTML rather than just looking at raw text.

## 8. Special Character Classes Commonly Appearing with Code

### 8.1. `<`, `>`, `&` in Java Generics and Expressions

In HTML/Javadoc prose, these characters can be treated as markup; inside **Markdown code spans and code blocks**, they are **literal text** and are escaped properly when generating HTML.

~~~~java
/// List has type `List<Map<String, Integer>>`.
///
/// ```java
/// Map<String, Integer> counts = Map.of("ok", 2, "fail", 1);
/// boolean valid = counts.size() > 0 && counts.get("ok") > 1;
/// ```
public final class GenericExamples {
    private GenericExamples() {}
}
~~~~

For **literal code**, there is no need to turn `<` into `&lt;` in source. If inserting real HTML **outside** code spans/blocks, you must obey HTML escaping, accessibility, and DocLint checks. Do not manually mix HTML `<code>`/`<pre>` with Markdown code fences when there is no specific need.

### 8.2. Javadoc Inline Tags, Block Tags, and Annotations in Code

| Where Placed | Example | How Doclet Handles It |
|---|---|---|
| In normal prose | `{@link String}` | Processed as a **Javadoc link** to the class. |
| Inside code span | ``{@link String}`` | **Kept literal**, no link created. |
| Inside fenced code | Line `/// {@link String}` between fences | **Kept literal**, no link created. |
| After description, outside fenced block | Line `/// @param name ...` | Processed as a **block tag**. |
| Inside fenced code | Line `/// @Override` | Java annotation text, not a Javadoc tag. |
| Inside code span | ``@param`` | Literal text “@param”, does not open parameter section. |

Pick the text form by **goal**:

- To **mention an API name** without linking: code span `List.of()`.
- To create a **real API link**: `{@link java.util.List}` or extended Markdown API link `[java.util.List]` outside literal code.
- To **display multi-line code**: fenced block.
- To **document parameters/exceptions** of a method: block tags `@param`, `@return`, `@throws` **after main description**, never inside a fence.

### 8.3. Starting `@param` Too Early

Javadoc rule: the **main description** ends upon hitting the **first block tag**. Hence put prose, examples, and code fences **before** `@param`, `@return`, `@throws`.

**Recommended layout:**

~~~~java
/// Short summary of the method in the first sentence.
///
/// Additional details and code span `value > 0`.
///
/// ```java
/// int value = 10;
/// System.out.println(value > 0);
/// ```
///
/// @param value input value
/// @return `true` when positive
public static boolean positive(int value) {
    return value > 0;
}
~~~~

**Mistake:** moving a code block **after** `@return` without intentionally designing it as **content of that block tag**. Doing so can place the example under “Returns” instead of the main description, making it hard to read.

## 9. Complete Lab Program: Javadoc Containing Real Java Comments

This lab combines **code spans, fenced Java code blocks, and content containing `*/`**. The files below are **sample source for learners to create themselves**, not new files generated by a worker in the module.

### 9.1. File `src/demo/DocumentedRegex.java`

~~~~java
package demo;

import java.util.Objects;

/// Utility checking for a **trailing slash on a string**.
///
/// The API uses regex `.*/`. The `*/` sequence here **does not**
/// close the documentation comment because the comment begins with `///`.
///
/// Examples of comment styles that can be written inside code:
///
/// ```java
/// // Line comment example.
/// /* Block comment example */
/// String regex = ".*/";
/// boolean ok = "/tmp/".matches(regex);
/// ```
///
/// If needing to display tag `{@link String}` **literally**,
/// use a code span; to create a real link, use [String#matches(String)].
public final class DocumentedRegex {

    private DocumentedRegex() {
        // Do not instantiate utility class.
    }

    /// Checks whether a string ends with a slash character.
    ///
    /// Samples `/tmp/` and `/home/user/` return `true`,
    /// whereas `/tmp` returns `false`.
    ///
    /// ```java
    /// // Comments inside a code block are not Javadoc tags.
    /// /* This is a valid Java block comment in the illustration. */
    /// String closingMarker = "*/"; // "*/" here is inside a string
    /// boolean valid = DocumentedRegex.endsWithSlash("/tmp/");
    /// ```
    ///
    /// @param path string path, must not be `null`
    /// @return `true` if the string ends with `/`
    /// @throws NullPointerException when `path` is `null`
    public static boolean endsWithSlash(String path) {
        return Objects.requireNonNull(path).matches(".*/");
    }

    /// Runs a **smoke test** for the example described in Javadoc.
    ///
    /// @param args command-line arguments, unused
    public static void main(String[] args) {
        System.out.println(endsWithSlash("/tmp/"));
        System.out.println(endsWithSlash("/tmp"));
    }
}
~~~~

**Special point to understand:** both `/// /* ... */` and `/// String closingMarker = "*/";` sit **after the `///` prefix**, so they never close the Java documentation comment. The illustrative code consists of **method statements/fragments**, not a full compilation unit; Javadoc only renders the code block and **does not compile it**. If a code sample is production logic needing automated testing, see Section 11 on `{@snippet}` and testing examples.

### 9.2. File `src/demo/package-info.java`

~~~~java
/// **Markdown Javadoc** examples using Java 23 or newer.
///
/// This package demonstrates code spans, fenced code blocks, and `*/` comments.
package demo;
~~~~

Using `package-info.java` is the current way to provide package descriptions. In real projects, Markdown pages can live under `doc-files`; do not use `package.html` when starting new docs.

### 9.3. Compile, Run, and Generate HTML Docs

```bash
# Run from the sample project directory with structure src/demo/...
# JDK23+; no --enable-preview and no incubator modules.
java -version
javac -encoding UTF-8 -d out \
  src/demo/package-info.java src/demo/DocumentedRegex.java

java -cp out demo.DocumentedRegex

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -d docs -sourcepath src -subpackages demo
```

Program output when run:

```text
true
false
```

Expect documentation generated at `docs/demo/DocumentedRegex.html` and `docs/demo/package-summary.html`. Open HTML in your practice machine's browser and check:

1. Package/class/method names display properly, with no lost docs due to non-contiguous comments.
2. Code spans for regex `.*/` and `{@link String}` render **verbatim**.
3. Extended Markdown link `[String#matches(String)]` **actually navigates to the API method**.
4. Fenced block preserves **Java `//`, `/* ... */`, `"*/"`**, generic text, and whitespace.
5. `@param path`, `@return`, and `@throws` sit inside **Parameters/Returns/Throws** sections rather than being printed raw inside the code block.
6. **No `--enable-preview`** needed on compiler, Java runtime, or javadoc.

**Do not conclude documentation is right just because `javac` succeeds.** The compiler ignores comments from a program standpoint, whereas **`javadoc` and a browser** reveal what actually gets rendered.

### 9.4. Automatable DocLint Checks

```bash
# Strict documentation pass (JDK23+ Standard Doclet).
javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -Xdoclint:all -Werror \
  -d docs-strict -sourcepath src -subpackages demo

# Check dangling /// comments in source where supported by the tool.
javac -Xlint:dangling-doc-comments \
  -d out \
  src/demo/package-info.java src/demo/DocumentedRegex.java
```

DocLint inspects **html, syntax, reference, accessibility, missing** groups, and `-Werror` turns warnings into build errors. When a project has libraries or APIs beyond the demo lacking docs, `missing` may flag many items to fill in; **do not disable all of DocLint to hide errors**. Apply doclint policies per group/package deliberately.

**DocLint limitation:** Markdown that is **wrong relative to author intent** yet still valid CommonMark (e.g., missing closing fence, code block appearing under Returns, or a split `///` line) may report no errors. Always **proofread HTML output** visually and check key points in the documentation.

## 10. Indented Code Block: Option Without Fences

CommonMark also has **indented code blocks**: text indented at least four spaces **after stripping incidental indentation** with an appropriate block boundary. Content is displayed **literally**, so Javadoc tags inside are not interpreted.

Example:

~~~~java
/// Example without a fenced code block:
///
///     // This is literal code.
///     /* Java comment containing */ 
///     String regex = ".*/";
///
/// @return example name
public String exampleName() {
    return "indented";
}
~~~~

**Pros:** no need to deal with backticks/closing fences. **Cons:** easy to get wrong with multiple indentation levels in Java source, nested lists, or blockquotes; lacks the convenient `java` language hint of fenced blocks.

For Java code of two or more lines, **fenced code blocks are usually easier to review**. Indented code blocks remain **standard CommonMark**, not a deprecated mechanism.

### 10.1. Keep Blank Lines Between Code and Prose

~~~~java
/// This is a description paragraph.
///
///     String a = "ok"; // code via four-space indent
///
/// This is ordinary prose again.
public final class IndentedCode {
    private IndentedCode() {}
}
~~~~

Dropping the empty `///` line or having insufficient indentation can prevent code from parsing as expected. Tabs/spaces may look alike in an IDE yet yield different Markdown output; check **HTML rendering**.

## 11. When to Use a Markdown Fence vs. `{@snippet}`?

**JEP 413** introduced the **`{@snippet}`** tag to Javadoc in JDK 18; it **remains supported** in JDK 27. **JEP 467** adds Markdown code spans and code blocks from JDK 23. They **complement each other**.

| Situation | Code Span | Fenced Code Block | `{@snippet}` |
|---|---|---|---|
| API name, pattern, annotation inline in prose | **Suitable** | Too verbose | Unnecessary |
| Multi-line Java code for illustration | No | **Suitable** | Suitable if extra features needed |
| Contains `*/`, `//`, `/* ... */`, regex/glob | For short text | **Very suitable** with `///` | Check embedding rules; external snippet is an option |
| `java` language hint for CSS/JS | No | Info string | `lang="java"` attribute |
| Highlight substrings, link elements, hide/replace regions | No | No snippet markup | **Has** snippet markup |
| Sample code pulled from real test file | No | Often copied manually | **External/hybrid snippet** |
| Automatically proves code compiles/runs | No | **No** | **Standard Doclet does not auto-compile either**; external snippet eases separate testing |

### 11.1. Javadoc Inline Snippet Example

~~~~java
/// An example using the **snippet tag**, distinct from a Markdown fence:
///
/// {@snippet lang="java" :
/// String text = "hello";
/// System.out.println(text.toUpperCase());
/// }
///
/// @return example description
public String upperExample() {
    return "HELLO";
}
~~~~

`{@snippet ...}` here sits **outside any code span/fence**, so Javadoc processes it as an inline tag. If placed verbatim **inside a fenced block**, it is just **literal text**, without activating snippet features.

### 11.2. External Snippets Are Easy to Tie to Real Tests

For long code, place examples in **real Java files** under `snippet-files` or a `--snippet-path` directory per Oracle docs; mark regions using snippet markup, and reference them from Javadoc.

**Conceptual example, working only when the matching file/region exists:**

~~~~java
/// An example managed independently in an external source file:
///
/// {@snippet class="ExternalExamples" region="lastSlash"}
///
/// @return result of the real API
public boolean supported() {
    return true;
}
~~~~

For this tag to work, the project **must have** the corresponding snippet file and `lastSlash` region; this excerpt is **not a standalone compilation unit**. It only illustrates external snippet syntax vs. CommonMark fences.

**Oracle confirms the Standard Doclet does not compile/test snippets automatically.** External snippets are easier to test because they live in files that the Java toolchain can compile and execute. If an example illustrates security, concurrency, or critical data-formatting logic, maintain separate **automated tests**.

### 11.3. Choose by Purpose, Not “Newer”

Inline snippets have specific rules around braces, markup comments, and embedding inside doc comments. For examples containing lots of Java comment/regex characters, **Markdown `///` + fenced code block** is a clean way to stay literal. When needing highlights, linked expressions, regions, or syncing examples with test code, **external/hybrid snippets** are more useful.

**Do not claim `{@snippet}` is obsolete** or that a fenced block inherently provides snippet features. Both mechanisms continue to be supported on current JDKs.

## 12. Style Guide Rules for Large Libraries

1. Open with a **complete summary sentence**; the Standard Doclet uses the initial description as the summary.
2. Use **code spans** for short identifiers/methods/paths/patterns; use separate **API links** when navigation is needed.
3. Use **fenced blocks with language hints** for multi-line code; do not assume automatic syntax highlighting.
4. **Never put secrets, internal endpoints, or customer identifiers** into documentation that could be published publicly.
5. Keep `///` lines **contiguous**; use `///` on blank lines; place `@param`/`@return`/`@throws` at the end.
6. **Do not manually insert HTML `<pre>`** when a Markdown fence suffices; use HTML only for specific needs.
7. Fences must be **closed**; if literal triple backticks appear, use four backticks or tildes.
8. For `*/`, use Markdown `///` or external snippets instead of mutating strings and falsifying examples.
9. Syntax highlighting is an **opt-in requiring security review**, not a guaranteed default from writing `java` after an opening fence.
10. Running **DocLint and inspecting HTML** is part of reviewing API doc changes.

### 12.1. Comment Template for a Public Method

~~~~java
/// [Concise description of the method's purpose].
///
/// Explain state and special semantics.
/// `List<String>` is a code span, while [String] is an API link.
///
/// ```java
/// // A Java example with a comment:
/// String regex = ".*/";
/// ```
///
/// @param input parameter meaning, nullability, and range
/// @return meaning of the result
/// @throws IllegalArgumentException when input is invalid
public static String sample(String input) {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("input is blank");
    }
    return input;
}
~~~~

This is a **member template**, not a standalone class. For real public APIs, **sample code, nullability, `@throws`, and implementation must agree**. Never write polished example code in documentation whose logic is wrong or uses removed APIs.

### 12.2. API Links Differ from Code Spans

In `///` Markdown, extended links can point to Java elements:

~~~~java
/// Use [List] for ordered collections, [String#isBlank()]
/// to check strings, and `List.of(...)` for literal code.
///
/// Do not place [String#isBlank()] **inside a code span**
/// if you want a link generated.
public final class ApiLinks {
    private ApiLinks() {}
}
~~~~

| How Written | Result |
|---|---|
| `[String#isBlank()]` outside code literal | Javadoc tries to resolve as a **reference link**. |
| `String#isBlank()` inside code span | **Literal** only, no hyperlink. |
| `{@link String#isBlank()}` outside code literal | **Inline Javadoc link tag**. |
| ``{@link String#isBlank()}`` inside code span | Only prints the tag syntax. |

DocLint can catch unresolved reference links, whereas a **code span does not require an existing symbol name**, as it is just text.

## 13. Diagnostic Flowchart by Exact Error Layer

```mermaid
flowchart TD
  A["Java source with /// Javadoc Markdown"] --> B{"Does javac compile?"}
  B -->|"No"| C["Check Java lexer, quotes, */ in traditional block comments"]
  B -->|"Yes"| D{"Does javadoc/DocLint report errors?"}
  D -->|"Yes"| E["Check @param/@return tags, HTML syntax, API references"]
  D -->|"No"| F{"Does HTML render properly?"}
  F -->|"No"| G["Check /// continuity, code spans, closing fences, indentation"]
  F -->|"Yes"| H{"Are code examples tested?"}
  H -->|"Not yet or failing"| I["Create external snippet / separate Java test source"]
  H -->|"Yes"| J["Review complete"]
```

**Order of troubleshooting:** if `javac` reports a syntax error after a `/** ... */` block containing `*/`, do not start by tweaking Javadoc CSS. If HTML is missing the opening docs, check `///` continuity. If `@param` renders as code, check fences. If code renders accurately yet the sample fails to run, **test the code**—no Javadoc flag automatically turns an example into a unit test.

## 14. Common Errors Table

| Symptom | Cause | Correct Fix |
|---|---|---|
| Compiler reports string/syntax error after traditional comment | `*/` inside `/** ... */` closed comment early. | Switch example to `///` Markdown or external snippet. |
| Opening description vanished | A true blank line split two `///` groups. | Use an empty `///` line inside the comment. |
| `@param`/`@return` appear inside code block | Unclosed fence or tags placed inside block. | Close fence before block tags. |
| `{@link String}` does not create a link | Placed inside a code span/fence. | Move Javadoc link outside literal code. |
| `{@link String}` is resolved even though meant to print syntax | Placed outside literal code. | Wrap in backticks/fence. |
| `@Override` flagged as unknown tag | Annotation text placed at start of doc line, outside code literal. | Put into code span or fenced code block. |
| Java code loses indentation | Wrong relative offset when stripping incidental indentation. | Use spaces consistently, inspect rendered HTML. |
| Fence closes too early | Literal triple backticks match length-3 opening fence. | Use 4+ backticks or tildes. |
| Code fence has no Java color | `java` info string only creates CSS class/hint. | Use a separately reviewed highlighter if needed; do not assume default. |
| `List<String>` renders wrong | Angle brackets used outside code literal/HTML without escaping. | Code span/fence, or HTML escape in prose. |
| Java compiles cleanly yet HTML docs are wrong | Compiler does not check Markdown intent. | Javadoc + visual review + DocLint. |
| Docs build succeeds yet examples do not run | Doclet does not auto-compile/test fenced code or snippets. | External/hybrid snippet or separate test fixture. |
| Javadoc tool ignores `///` | Using pre-JDK 23 toolchain / incompatible custom doclet. | Upgrade to JDK 23+ Standard Doclet and test toolchain. |
| Tables/headings in doc-files render differently from GitHub | Standard Doclet uses CommonMark + specific extensions. | Check Oracle docs; do not assume all GFM features are supported. |
| Docs HTML contains unsafe content | Raw HTML/JS or CSS from unvetted sources. | Perform security review; never put untrusted data into docs. |

### 14.1. Negative Fixtures Help Verify Rules

In an **independent experimental** project, you can intentionally craft cases expected to fail or render differently:

1. A traditional comment containing `"*/"`, verifying the compiler reports an error.
2. Two `///` groups separated by an unprefixed blank line, verifying the first group does not attach to the declaration.
3. A fenced code block missing its closing marker, verifying a trailing `@return` appears as **literal** text.
4. The same `{@link String}` placed **inside** and **outside** a code span, comparing HTML links.
5. A reference `{@link MissingType}` outside literal code, verifying DocLint reports a reference error.

**Do not ship intentionally broken source** in production apps. Keep negative fixtures in a dedicated job with explicit expected exit codes/outputs. These fixtures test **Javadoc mechanics**, not how to disable DocLint.

## 15. Integration into Build and Review Workflows

### 15.1. Adoption Process When Adding Markdown Javadoc

| Step | Action | PASS Criteria |
|---|---|---|
| **1. Toolchain** | Select `javadoc` from a vendor-maintained JDK 23+, verify exact version in CI. | Do not use Javadoc before JEP 467. |
| **2. Source quality** | Write contiguous `///` before declarations, full summary/tags, no broken comments. | `javac` compiles, `-Xlint:dangling-doc-comments` reports no unexpected errors. |
| **3. Literal code** | Use proper code spans/fences displaying `*/`, `@Override`, `{@link ...}` as intended. | Does not swallow tags or close fences unexpectedly. |
| **4. DocLint** | `javadoc -Xdoclint:all -Werror`, reviewed exceptions only. | No critical reference/syntax/html/accessibility/missing errors. |
| **5. HTML** | Open HTML pages and inspect rendered blocks. | Proper heading order, code indentation, links, and tags. |
| **6. Example tests** | Compile/run real source examples or external snippets when suitable. | Code produces output matching descriptions. |
| **7. Publish** | Scan for sensitive content, version links, metadata; archive docs build artifact. | No leaked secrets; generated docs tied to release code. |

### 15.2. Do Not Evaluate Markdown with Only One Tool

`javac` only guarantees **Java source** validity; comments with flawed Markdown intent still compile. `javadoc` turns source into documentation, and **CommonMark Markdown rarely errors** on constructs an author thinks are malformed. `DocLint` helps catch HTML/tag/reference mistakes yet **does not guarantee all aesthetic rendering requirements**. Browser/manual review or snapshot assertions for critical docs form a sensible extra layer.

For production libraries:

- Enabling `-Werror` helps prevent new warnings.
- Avoid setting `-Xdoclint:none` globally just because of one bad fence.
- Use the **Standard Doclet** for Oracle-documented behavior; custom doclets **may differ**.
- When moving JDK 23 → 25/27, **regenerate docs and review** because the HTML generator/CSS can improve, though **no preview flag needs enabling**.
- Version documentation alongside the artifact/library so links resolve properly.

### 15.3. Snapshot/Assertion Strategy Usable in CI

Instead of snapshotting entire raw HTML (noisy due to timestamps/layout), assert **semantic conditions**:

```text
DocumentedRegex.html exists.
Class description contains "Utility checking for a trailing slash on a string".
Regex code span displays full characters .*/
Code block displays //, /* ... */, and string "*/".
@param path description appears under Parameters.
@return description appears under Returns.
Javadoc link String#matches(String) resolves to right target.
No "invalid @code", "unknown tag", or broken HTML appears.
```

**Warning:** `<`/`>`/`&` characters in HTML can be **entity-escaped**, so do not rely on naive raw-code substring searches to decide whether an element rendered. When writing snapshot checkers, parse the DOM/rendered text or assert selectively, avoiding parsers overly coupled to internal CSS classes.

## 16. Practice Exercises

### Exercise 1 — Choose Code Spans

Write Markdown Javadoc for method `parse(String)` displaying `List<Map<String, Integer>>`, `@Override`, and `{@link String}` verbatim in one sentence. Prove all three expressions **do not** become unintended HTML tags or Javadoc links.

**Pass criteria:** valid backticks, accurate HTML rendering, no preview needed.

### Exercise 2 — Code Span with Literal Backticks

In API docs, display a single backtick or a snippet ``code`` containing backticks inside. Why is a pair of single backticks insufficient when content already contains a backtick?

**Pass criteria:** choose a delimiter longer than any internal backtick run, per CommonMark code-span rules.

### Exercise 3 — Fenced Java Code Block

Write a `///` comment with a Java fenced block: a `for` loop, a `//` comment, a `/* ... */` comment, and a line containing `@Override` as text. Ensure a real `@param` sits after the closing fence.

**Pass criteria:** indentation preserved; Javadoc tags in code are literal, tags outside are processed.

### Exercise 4 — `*/` Sequence

Explain why `"/home/*/*.txt"` or `".*/"` can break traditional `/** ... */`. Rewrite the example using Markdown `///` **without altering the pattern**.

**Pass criteria:** understand the difference between Java lexer and Markdown parser, with compilable source.

### Exercise 5 — Longer Fence

An API doc teaches how to write triple backticks. Choose **four backticks** or **tildes** so the outer code block holds literal triple-backtick lines.

**Pass criteria:** does not close block early; HTML displays all three backticks properly.

### Exercise 6 — Proper Blank Lines

Write a comment with three paragraphs, one fenced block, and two `@param`/`@return` tags. Intentionally replace one empty `///` line with an unprefixed blank line in a fixture, then compare HTML output.

**Pass criteria:** explain why the documentation comment split and how to fix it.

### Exercise 7 — Javadoc Link vs. Literal

Compare:

```text
/// Use {@link String} to create a link.
/// Use `{@link String}` to print raw syntax.
```

**Pass criteria:** know that content inside a code span **does not trigger Javadoc tags**, while outside code spans links are processed.

### Exercise 8 — Convert Fenced Block to External Snippet

A 40-line Java excerpt was copied into docs and repeatedly drifted out of sync with real source. Should you keep a fenced block or switch to `{@snippet}`? Propose how to place a testable file, region, and build tests.

**Pass criteria:** use external/hybrid snippets for code needing execution sync, without claiming Javadoc compiles code automatically.

### Exercise 9 — DocLint and HTML Inspection

Build the project per Section 9, run `javac` and `javadoc -Xdoclint:all -Werror`, and open the HTML page. List at least five check criteria: code spans, fences, `*/`, API links, tag placement.

**Pass criteria:** distinguish source compilation from docs rendering, with evidence from HTML.

### Exercise 10 — Security Review

A docs code block displays a real token, while the Javadoc config uses a syntax-highlighting script from an untrusted source. Propose replacing test data, an audit process, and a JavaScript/CSS policy.

**Pass criteria:** examples contain no secrets; only reviewed scripts/assets are used.

### Exercise 11 — Multi-JDK Compatibility

A runtime library targets Java 17 while the docs team wants to use JEP 467. Show how to separate the **Javadoc generation toolchain** (JDK 23+) from the **compiler/runtime target** of Java source, and which tests to run to guarantee backward compatibility.

**Pass criteria:** do not treat Markdown Javadoc as a preview class-file feature; still test actual bytecode/API targets.

### Exercise 12 — Diagnose Broken Javadoc

A class has contiguous `///` docs, yet after a fenced example `@param` and `@return` appear as raw code. Identify the likely cause, verification steps, and fix **without using `-Xdoclint:none`**.

**Pass criteria:** inspect closing fence, CommonMark parsing, and HTML before adjusting tags.

## 17. Reference Answers and Self-Check

| Exercise | Core Answer |
|---|---|
| **1–2** | Backtick code spans stay literal; internal backticks need a longer delimiter rather than arbitrary escaping. |
| **3** | `java` fence with proper closing; `@Override`/`//`/`/* */` inside are code, while `@param` outside is a block tag. |
| **4** | The Java lexer terminates traditional block comments at `*/`; `///` has no such limit. |
| **5** | Use ≥4 backticks or `~~~` to enclose literal triple backticks. |
| **6** | `///` lines must be contiguous; internal blank lines must have the `///` prefix. |
| **7** | `{@link String}` outside literal code creates a link; inside backticks it prints literal text. |
| **8** | Code needing compilation/testing/sync usually fits external/hybrid snippets; the doclet does not auto-test. |
| **9** | `javac` + `javadoc` + DocLint + HTML render review are distinct verification layers. |
| **10** | Never put secrets/untrusted JS into docs; review assets and publish paths. |
| **11** | JEP 467 is stable for the Javadoc toolchain from 23, though Java code's runtime target still requires separate building/testing. |
| **12** | Likely forgot closing fence or placed tags inside code block; fix layout and inspect HTML without disabling lint. |

## 18. Checklist Before Merging Markdown Javadoc Changes

```text
[ ] Confirmed current JDK/Javadoc Standard Doclet 23+.
[ ] Did not enable --enable-preview for stable JEP467.
[ ] Every Markdown documentation comment is written with contiguous /// lines.
[ ] Blank lines inside comments still begin with ///.
[ ] Main description appears before block tags.
[ ] Short code is placed in code spans, not parsed as HTML/tags.
[ ] Code spans containing backticks use sufficiently long delimiters.
[ ] Multi-line code uses valid fences or indented code blocks.
[ ] Every fence is closed with matching character and sufficient length.
[ ] java info string is treated only as a language hint, not guaranteed highlighting.
[ ] //, /* ... */, /** ... */, and */ lines display accurately.
[ ] */ sequences are protected by using /// rather than mutating patterns.
[ ] JavaDoc tags inside code spans/blocks remain literal as intended.
[ ] Real JavaDoc @param/@return/@throws sit outside code blocks.
[ ] API links actually resolve when using {@link ...} or [Type#member()].
[ ] No untrusted raw HTML/scripts/secrets included in API documentation.
[ ] Source compiles with the proper JDK/compiler target.
[ ] javadoc -Xdoclint:all -Werror and rendered HTML have been reviewed.
[ ] Examples requiring testing are placed into Java tests/external snippets.
[ ] Docs files are versioned alongside the API/library release.
```

## 19. Quick Q&A: What Actually Changed in Java 23?

| Question | Exact Answer per JDK 27 |
|---|---|
| **Was Javadoc Markdown preview in Java 23?** | **No.** JEP 467 was delivered officially in JDK 23. |
| **Can `///` be used instead of `/** ... */`?** | **Yes.** Both doc forms are supported and can coexist in the same source file. |
| **Does a true blank line belong to the same `///` comment?** | **No.** To create a blank line inside a comment, write a `///` line. |
| **Can literal `*/` be written in Markdown docs?** | **Yes**, when using end-of-line documentation comments `///`, not traditional block comments. |
| **Does a code span resolve `{@link String}` into a link?** | **No.** Inside a code span, it is literal text. |
| **Does a fenced block process `@param`?** | **No** inside the code block; write real tags outside. |
| **What markers do fenced blocks use?** | Three or more backticks; or three or more tildes. |
| **Does writing `java` after a fence automatically color syntax?** | **Not necessarily.** The doclet uses the info string as a CSS class/hint; a highlighter must support it. |
| **Was `{@snippet}` replaced by Markdown fences?** | **No.** Supported since JDK 18 and useful for regions, highlighting, and linked examples. |
| **Does Javadoc auto-compile/test Java snippets?** | **No.** The Standard Doclet does not automatically compile/test snippets or Markdown code blocks. |
| **Does `javac` succeeding prove Javadoc is correct?** | **Not yet.** You must run `javadoc` and check HTML/DocLint. |
| **Should all HTML/traditional Javadoc be converted to Markdown?** | **Not mandatory.** Convert selectively when it improves readability, avoids `*/` issues, and fits the style guide. |

## 20. Practical Conclusion

**JEP 467 is a stable Javadoc improvement since Java 23, not preview.** With modern JDKs, you can use `///` Markdown documentation comments to write readable API descriptions while **preserving literal code**:

- Use **code spans** for method names, generic types, annotation names, patterns, and Javadoc-tag syntax meant to print as text.
- Use **fenced code blocks** for multi-line Java examples, including lines with `//`, `/* ... */`, `/** ... */`, `*/`, and `{@link ...}`. They render verbatim without starting extra Java comments or Javadoc tags.
- Remember `///` lines must be **contiguous**, internal blank lines need `///`, and `@param`/`@return`/`@throws` tags must sit **outside literal regions** when the doclet should process them.
- Use sufficiently long fences/tildes if examples contain backticks; the `java` language hint provides CSS metadata yet **does not automatically compile or syntax-highlight**.
- When needing to test/reuse real examples, consider **external/hybrid `{@snippet}`** and automated tests; plain Markdown fences handle presentation only.
- Combine **source compilation, DocLint, HTML inspection, and code example tests** before merging API documentation.

**Most importantly:** the `*/` failure in traditional comments happens in the **Java lexer**, which cannot be fixed later with Markdown styling. Using `///` in the right place is the standard solution, still supported in **JDK 27**, requiring no preview flags and no new legacy mechanisms.

## 21. Official Sources and Further Reading

1. **OpenJDK [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467)** — feature delivered in JDK 23, not preview; distinguishes `///` from `/** ... */`, supports Markdown.
2. **[Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html)** — overview, `///` syntax, whitespace/blank lines, code spans, fenced code blocks, `*/`, JavaDoc tags, rendered HTML.
3. **[Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html)** — Standard Doclet rules, Markdown/CommonMark, CSS info strings, code literals, tag boundaries, escape sequences.
4. **[Oracle JDK 24 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html)** — cross-check of JEP 467 stability right after Java 23.
5. **[Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html)** — `-d`, `-encoding`, `-docencoding`, `-charset`, `-Werror`, `-Xdoclint:all`, `--add-script`, and standard options.
6. **[Oracle JDK 27 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html)** — doclet pipeline, DocLint, HTML review, HTML checking limits, and custom doclets.
7. **[Oracle JDK 27 — Snippets](https://docs.oracle.com/en/java/javase/27/javadoc/snippets.html)** — `{@snippet}`, inline/external/hybrid snippets, regions, markup, testing snippets.
8. **OpenJDK [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413)** — snippet tags available since JDK 18 and still compatible alongside Markdown.
9. **[CommonMark 0.31.2 — Code Spans](https://spec.commonmark.org/0.31.2/#code-spans)** — backtick delimiters, literal backticks, whitespace handling in code spans.
10. **[CommonMark 0.31.2 — Fenced Code Blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks)** — backticks/tildes, info strings, opening/closing fence lengths.
11. **[CommonMark 0.31.2 — Indented Code Blocks](https://spec.commonmark.org/0.31.2/#indented-code-blocks)** — indented literal code.
12. **[Java Language Specification 27 §3.7 — Comments](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.7)** — lexer distinction between end-of-line comments, traditional comments, and `*/`.
13. **[Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)** — when distinguishing preview language features from standardized **Javadoc tooling**.

> **Scope note for STEP 4:** This document provides instructions, sample source, and commands for learners to execute themselves; the worker **did not run builds, javadoc, or tests in the workspace**, and has not performed a **Content QA specialist STEP 6** pass. Described HTML outputs are **expected results to verify when running**, not executed benchmark/test outcomes.
