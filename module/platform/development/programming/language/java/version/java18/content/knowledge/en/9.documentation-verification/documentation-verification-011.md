# Comparing Copied Snippet Content with Displayed Output and the Intent of `@replace`

## 1. Why Check Both Displayed Content and Copied Content?

A Javadoc snippet may use valid source code to illustrate a general idea. For example, the real code might use an empty string as a placeholder value, while the documentation wants readers to see an ellipsis indicating an omitted detail. The `@replace` markup lets the Standard Doclet substitute placeholders with presentational text in HTML.

This creates three versions of content to distinguish:

1. **Original source code:** the Java file containing valid placeholders that can be compiled and tested.
2. **Displayed content:** the text after Javadoc applies `@replace`, `@highlight`, and other markup directives.
3. **Clipboard content:** the exact string placed onto the clipboard when a reader clicks the snippet's Copy button.

These three versions may differ intentionally. The source can hold `""` so the program executes, while HTML displays `...` to signal omitted details. Readers typically expect the Copy button to copy the exact content they see. Therefore, paste the clipboard text into an inspectable place and compare it against the generated HTML.

JDK 25 documentation confirms that the Standard Doclet provides a **Copy to Clipboard** button for snippets and that `@replace` transforms text in the displayed output. The specification defines text-transformation rules; it does not specify every detail of browser clipboard implementations. Accordingly, test actual behavior on generated HTML in target browsers.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. We will create an external snippet with a valid placeholder, replace the placeholder with an ellipsis using `@replace`, generate Javadoc, compile the original source, and then compare source, HTML, and pasted clipboard text. All features used remain supported on modern JDKs.

### Learning Objectives

After this lesson, you will be able to:

- Explain why `@replace` makes rendered content differ from the source file.
- Scope replacements to the current line or a named region.
- Use `substring`, `regex`, and `replacement` properly.
- Verify rendered HTML text and actual copied clipboard text.
- Recognize when copied content is intentionally uncompilable.
- Use external snippets and hybrid snippets to keep source examples synchronized with documentation.
- Verify browser Copy behavior and handle failures caused by clipboard permissions or runtime environments.

## 2. How `@replace` Markup Works

`@replace` transforms text within a specified scope. This markup sits inside a trailing line comment in the snippet or the comment syntax of the file's language. Markup comments do not appear in the displayed code block.

Key attributes:

| Attribute | Meaning |
| --- | --- |
| `substring` | Literal substring to replace. Every occurrence within the selected scope is replaced. |
| `regex` | Regular expression used to match text to replace. |
| `region` | Region defining a multi-line replacement scope. |
| `replacement` | Replacement text. |

Without `region`, the default scope is the line containing the markup comment. With `region`, matching and replacement apply across that region up to its matching end marker.

If neither `substring` nor `regex` is specified, the entire scope is replaced by `replacement`. To delete text, use an empty replacement. To insert text, place an inert placeholder in code (such as a `//` comment or empty `;` statement) at the insertion point and replace that placeholder.

When using `regex`, the replacement can reference capture groups with `$1`, `$2`, or named groups following `String.replaceAll` rules. Test the pattern against the exact snippet line or region; an overly broad regex can alter unintended parts of the code.

## 3. Example: Keeping Source Compilable While Rendering an Ellipsis

### 3.1. Project Structure

Create a minimal project:

```text
demo/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── text/
                        ├── JoinApi.java
                        └── snippet-files/
                            └── JoinExample.java
```

API file `src/main/java/com/example/text/JoinApi.java`:

```java
package com.example.text;

/**
 * String utility operations.
 *
 * <p>Example joining elements:</p>
 * {@snippet class=JoinExample region=join}
 */
public final class JoinApi {
    private JoinApi() {
    }

    /**
     * Joins elements using a delimiter.
     *
     * @param delimiter separator string
     * @param values elements to join
     * @return resulting string
     */
    public static String join(String delimiter, String... values) {
        return String.join(delimiter, values);
    }
}
```

External snippet file `src/main/java/com/example/text/snippet-files/JoinExample.java`:

```java
package com.example.text;

public class JoinExample {
    public static void main(String[] args) {
        // @start region=join
        var delimiter = " "; // @replace substring='" "' replacement="..."
        var result = JoinApi.join(delimiter, "Java", "18");
        System.out.println(result);
        // @end region=join
    }
}
```

The source line `var delimiter = " ";` is valid Java. The markup replaces `" "` with `...` in documentation. Readers see:

```java
var delimiter = ...;
var result = JoinApi.join(delimiter, "Java", "18");
System.out.println(result);
```

The ellipsis is a presentational cue indicating the delimiter value was omitted from the example. It is not a valid Java expression in a variable initializer. This is a deliberate distinction between testable code and explanatory code.

### 3.2. Compiling and Running the Original Source

From project root `demo/`, compile the API alongside the snippet file:

```bash
mkdir -p build/classes build/docs

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/text/JoinApi.java \
  src/main/java/com/example/text/snippet-files/JoinExample.java

java -cp build/classes com.example.text.JoinExample
```

Expected output:

```text
Java 18
```

This step checks the real source code, where delimiter is a single-space string. It does not check the replaced text in HTML. The Standard Doclet neither compiles nor runs snippets during Javadoc generation; external snippets sit in separate files so build tools can verify them independently.

### 3.3. Generating Javadoc

Run:

```bash
javadoc --release 18 -encoding UTF-8 -charset UTF-8 \
  --source-path src/main/java \
  -Xdoclint:all -Werror \
  -d build/docs \
  com.example.text
```

The class page is generated at:

`build/docs/com/example/text/JoinApi.html`

Open the page in a browser and locate the snippet for region `join`. The line declaring `delimiter` should display `...` instead of `" "`. If `" "` still appears, check whether the markup comment syntax is valid and whether `substring` matches the source text exactly.

## 4. Comparing All Three Versions of Content

For Section 3's example, construct a comparison table:

| Inspection point | Content on the delimiter line | Purpose |
| --- | --- | --- |
| `JoinExample.java` file | `var delimiter = " ";` with `@replace` comment | Valid code for compiling and running. |
| Rendered HTML | `var delimiter = ...;` | Explains that the specific value is omitted. |
| Clipboard after clicking Copy | Paste to verify; matching presentation intent means seeing `var delimiter = ...;` | What the reader actually receives. |

For documentation readers, the most useful Copy result is usually the transformed text matching what they see on screen. Never guess from the button appearance or CSS class names alone. Click Copy, paste into a plain-text editor, and compare line-by-line against HTML.

### 4.1. Manual Verification Steps

1. Open the freshly generated `JoinApi.html`, avoiding stale cached HTML.
2. Locate the snippet containing `var delimiter`.
3. Note the exact rendered text, including spaces, semicolons, and ellipsis.
4. Click the Copy to Clipboard button on that specific snippet.
5. Paste into a new text file or editor in plain-text mode.
6. Compare the delimiter line and all surrounding lines against the HTML.
7. Repeat after rebuilding Javadoc to ensure results do not depend on cache.

Do not paste into a field with auto-formatting for code or Markdown and eyeball it. Editors may alter quotes, indentation, or whitespace. When precision matters, save clipboard text into a UTF-8 file and compare bytes or exact characters.

### 4.2. Interpreting Results

| Observation | Meaning | Action |
| --- | --- | --- |
| Clipboard matches transformed HTML | Copy delivers the exact presentation shown to readers. | Confirm this matches the snippet's intended behavior. |
| Clipboard contains original `" "` placeholder | Clipboard differs from displayed text; may surprise readers. | Inspect Copy behavior on the target JDK/browser and decide whether presentation should change. |
| Clipboard misses lines or loses indentation | Wrong selection target, text serialization bug, or clipboard bug. | Compare DOM text against pasted output. |
| Clipboard does not update | Copy failed or browser denied write permission. | Inspect Console, clipboard permissions, and page context. |
| HTML itself did not replace placeholder | Markup did not match or fell outside processed scope. | Inspect `substring`, `regex`, `region`, and comment syntax. |

Javadoc docs document the Copy button, and the `@replace` spec defines how output text is transformed. The specification does not guarantee an independent contract for exact clipboard strings across every browser. Therefore, if clipboard text differs from HTML, record it as a behavior difference in the tested JDK/browser and evaluate against product requirements; never assume the source file is always what Copy puts on the clipboard.

## 5. Controlling Replacement Scope with `substring`, `regex`, and `region`

### 5.1. `substring`: Replacing a Literal String

With:

```java
var delimiter = " "; // @replace substring='" "' replacement="..."
```

Javadoc finds the literal string `" "` and replaces every occurrence within the active scope. If two identical literals appear on the same line, both can be replaced. Choose a specific enough substring so you do not inadvertently rewrite unrelated code.

### 5.2. `regex`: Replacing via Regular Expression

Suppose you want to replace every integer on a line with a placeholder:

```java
int retryLimit = 3; // @replace regex='\b\d+\b' replacement="N"
```

Rendered output:

```java
int retryLimit = N;
```

This merely illustrates regex rules; `N` may not be a valid Java expression everywhere. If a regex matches more of a line than intended, tighten the pattern or switch to a literal `substring`.

When a regex uses capture groups, the replacement can reference `$1`, `$2`, or named groups. Group substitution follows `String.replaceAll` rules; test the regex in isolation before putting it into Javadoc.

### 5.3. `region`: Replacing Across Multiple Lines

To replace a placeholder across a multi-line block, define a named region:

```java
var host = "localhost";
var port = 8080; // @replace region=configuration substring="8080" replacement="PORT"
var endpoint = host + ":" + port;
// @end region=configuration
```

Here, `@replace region=configuration` itself starts the `configuration` region, and `@end region=configuration` closes it. Replacement scope thus spans the `port` line and subsequent lines inside the region. If you want a region independent of replacement markup, pair `@start region=configuration` with `@end region=configuration` and place `@replace` separately over the desired lines.

Avoid using a region when you only need to replace one substring on a single line; an unnecessarily wide scope increases accidental matches.

### 5.4. Deleting or Inserting Content

An empty replacement removes text from output:

```java
String debugLabel = "internal"; // @replace substring=' "internal"' replacement=""
```

To insert text, put a no-op marker in source and replace that marker with the text to display:

```java
// @replace substring="// DOC_PLACEHOLDER" replacement="// configuration provided by application" :
// DOC_PLACEHOLDER
```

Ensure the marker is valid syntax in the snippet's language and the replacement makes sense in display context.

## 6. When Copied Content No Longer Compiles

This is often an intentional consequence of `@replace`. For instance:

```java
var delimiter = " "; // @replace substring='" "' replacement="..."
```

The source compiles cleanly, yet the rendered output:

```java
var delimiter = ...;
```

cannot be executed directly as a Java statement. The ellipsis means "this part was omitted," not a runnable expression.

Before writing a snippet, decide what readers need to copy it for:

- If the goal is **explaining an idea**, an ellipsis helps; copied text may be an abbreviated illustration rather than a complete program.
- If the goal is **copy-and-run immediately**, avoid replacing required syntax with invalid placeholders, or provide an additional link to a complete example.
- If the goal is **keeping testable source while showing concise docs**, use an external snippet with valid placeholders in the file and `@replace` for display; compile the source file separately.

Do not automatically treat non-compilable clipboard text as a bug. Compare it against the author's intent first. A tutorial snippet may intentionally omit details; a snippet advertised as "copy, paste, and run" must be verified against that stricter standard.

## 7. Using Hybrid Snippets to Keep Source and Docs Synchronized

A hybrid snippet combines inline content inside Javadoc with a reference to an external file. The Standard Doclet processes both forms and reports an error if their post-processed outputs diverge. This catches drift between what developers see in source comments and what comes from the external file.

Example external file with valid compilable source:

```java
// @start region=join
var delimiter = " "; // @replace substring='" "' replacement="..."
var result = JoinApi.join(delimiter, "Java", "18");
System.out.println(result);
// @end region=join
```

The hybrid Javadoc tag can be written as:

```java
/**
 * String joining example:
 * {@snippet class=JoinExample region=join :
 *     var delimiter = ...;
 *     var result = JoinApi.join(delimiter, "Java", "18");
 *     System.out.println(result);
 * }
 */
```

The inline content is written in its transformed form so readers of the source comment see the intended presentation. The external file preserves a compilable placeholder; `@replace` produces matching output. If the two processed outputs differ, Javadoc reports a mismatch error.

Hybrid snippets shine once an example stabilizes and you want to guard both in-source readability and the tested file. During early development, start with a pure external snippet and add the inline body once stable to avoid updating two copies prematurely.

## 8. Inspecting Snippet HTML and DOM

After generating Javadoc, inspect the HTML file before testing the clipboard:

1. Locate `JoinApi.html` in the output directory.
2. Locate the snippet element containing `var delimiter`.
3. Confirm the text was replaced with `...`.
4. Confirm the `@replace` markup comment does not appear in rendered code.
5. Confirm the Copy button sits within the right snippet container.
6. Click the button in a browser and paste into a text file.

DevTools helps inspect the DOM and text content of rendered snippet elements. Avoid coupling to every internal DOM detail of one JDK version; markup structure can evolve. Verify high-level traits: right snippet text, right Copy button, pasted text matching the chosen criterion.

### 8.1. Distinguishing Markup Errors from Clipboard Errors

| Check | If wrong | Where the problem lies |
| --- | --- | --- |
| Did HTML replace the placeholder? | No | `@replace`, substring/regex, or region. |
| Did HTML preserve expected line breaks and spaces? | No | Snippet content, stripIndent, or output rendering. |
| Is the Copy button attached to the right snippet? | No | HTML/Standard Doclet or custom templates. |
| Does clicking Copy put data on the clipboard? | No | Browser permissions, secure context, or JavaScript. |
| Does pasted text match displayed text? | No | Difference between DOM output and clipboard payload. |
| Does pasted text compile? | No | May be intentional from placeholders; check snippet goal. |

When pages are served over HTTP/HTTPS, browser clipboard APIs may be subject to secure-context and write-permission restrictions. Test on localhost or HTTPS, trigger clicks via genuine user gestures, and inspect Console errors if copying fails. Never conclude `@replace` is broken based on a single failed clipboard write.

## 9. Recommended Verification Workflow

A thorough verification suite should assert three independent groups:

### A. Source Checks

- External file contains valid placeholders.
- `javac` compiles both the API and example.
- Running the example produces expected output.
- Region markers open and close cleanly without syntax errors.

### B. Javadoc Output Checks

- Javadoc succeeds cleanly with DocLint.
- HTML contains the expected replacement text.
- Markup comments do not leak into rendered code.
- Lines surrounding the placeholder remain intact.
- When using hybrid snippets, Javadoc reports no inline/external mismatch.

### C. Clipboard Checks

- Copy button works on the generated page.
- Pasted text is captured for comparison.
- Clipboard string matches displayed output if product criteria require it.
- If copied text differs, record the difference and decide whether it aligns with snippet goals.
- If copied text is expected to run as-is, compile the clipboard text itself as a separate check.

Do not collapse these three groups into a single check. Source can be valid while HTML is wrong; HTML can be right while Copy fails; clipboard can match HTML while the snippet was intentionally not a full program.

### Practice Exercises

1. Replace `""` with `...` via `@replace`. Verify source compiles and HTML renders the ellipsis.
2. Omit the `replacement` attribute. Observe Javadoc's diagnostic.
3. Change `substring` to a non-existent string. Check output and explain why the placeholder stays unchanged.
4. Apply `@replace` across a multi-line region and check whether it replaces every occurrence inside the scope.
5. Use a regex with a capture group to retain part of the matched text. Compare output with `String.replaceAll` rules.
6. Click Copy and paste into a text editor. Compare character-for-character with rendered content.
7. Intentionally write a hybrid snippet whose inline output differs from external output. Observe the mismatch error.
8. Compile copied text containing `...`. Explain why the outcome differs from compiling the original source file.

## 10. Official References

- [Snippets — Javadoc Guide (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): `@replace` examples, replacement text, Copy to Clipboard, external snippets, hybrid snippets, and testing snippets.
- [Javadoc Documentation Comment Specification for the Standard Doclet (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): line/region replacement scope, `substring`, `regex`, `replacement`, regex groups, and hybrid snippet rules.
- [JavaDoc Output Generated by the Standard Doclet (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/std-doclet-output.html): output structure and CSS classes for snippets and the Copy button.
- [String.replaceAll (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#replaceAll(java.lang.String,java.lang.String)): regex replacement and capture group references.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): goals and design of the snippet feature in Java 18.

**Key Takeaway:** `@replace` transforms what Javadoc displays without modifying the source file. Compile original placeholders, verify replaced HTML, then click Copy and paste to confirm clipboard output aligns with the snippet's intent. If an ellipsis makes the displayed example uncompilable, that may be deliberate presentation; keep and test the complete source separately when readers need runnable code.
