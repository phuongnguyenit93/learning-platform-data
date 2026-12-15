# Combining Extracted Regions with Highlight, Link, and Replace Markup

## Lesson Objectives

An external snippet file can contain multiple examples, methods, or configuration sections. The `region` attribute of `{@snippet}` selects the slice to include in documentation; `@highlight`, `@link`, and `@replace` markup tags adjust how that slice is presented.

Two tasks work together:

1. **Content selection:** `@start region="..."` and `@end region="..."` markers identify the external segment that `{@snippet}` extracts.
2. **Content formatting:** markup comments inside the selected segment highlight text, link to APIs, or replace placeholders in the HTML output.

The snippet mechanism was introduced in Java 18 via JEP 413 and continues to be supported in modern JDKs. This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. The module explores Java 18 changes still useful on modern JDKs, including default UTF-8, Simple Web Server, and snippets in Javadoc; this lesson focuses on building reusable, readable, and verifiable API examples.

After this lesson, you will be able to:

- Select an external region with `{@snippet file="..." region="..."}`.
- Place `@highlight`, `@link`, and `@replace` directly inside the extracted region.
- Distinguish external-region extraction markers from regions opened as markup-action scopes.
- Combine multiple markup actions on different lines within the same snippet.
- Keep valid placeholders in source and replace them with clearer presentation text in HTML.
- Verify hyperlink targets and post-replacement content.
- Build Javadoc and compare the HTML against the original external file.

## 1. Two Tasks: Extracting a Slice and Formatting It

Suppose a source file has several parts:

~~~java
public class ApiExamples {
    public static void main(String... args) {
        String raw = args.length == 0 ? "  Java  " : args[0];
        String normalized = raw.strip();
        System.out.println(normalized);
    }

    public static void anotherExample() {
        // Another unrelated example
    }
}
~~~

Documentation needs only the normalization segment. We mark that slice with a region:

~~~java
// @start region="normalize"
String raw = args.length == 0 ? "  Java  " : args[0];
String normalized = raw.strip();
System.out.println(normalized);
// @end region="normalize"
~~~

In the documented class, use:

~~~java
/**
 * String normalization example:
 * {@snippet file="ApiExamples.java" region="normalize"}
 */
public class ApiDoc {
}
~~~

`region="normalize"` selects the content between the two markers. Lines outside the region are excluded from this snippet.

Once the right slice is selected, you can add markup comments to lines inside the external file:

~~~java
String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
System.out.println(normalized);   // @highlight substring="normalized" type=highlighted
~~~

Javadoc processes markup comments while building the snippet. They do not appear as comments in the rendered code.

| Mechanism | Question Solved |
| --- | --- |
| `@start region` / `@end region` and `{@snippet}`'s `region` attribute | Which part of the file is included in documentation? |
| `@highlight` | Which text should be emphasized? |
| `@link` | Which text should link to an API declaration? |
| `@replace` | Which text should be replaced with different presentation content? |

A single markup comment can contain multiple markup tags. When actions target different lines, putting the corresponding comment at the end of each line is readable; if a comment sits on its own line ending with a colon, its tags apply to the immediately following line.

## 2. Structure of an External Snippet with Markup

An external Java file can hold multiple regions and multiple markup comments. Example layout:

~~~text
src/
└── demo/
    ├── ApiDoc.java
    └── snippet-files/
        └── ApiExamples.java
~~~

File `ApiExamples.java`:

~~~java
package demo;

public final class ApiExamples {
    private ApiExamples() {
    }

    public static void main(String... args) {
        // @start region="normalize"
        String raw = args.length == 0 ? "  Java  " : args[0];
        String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
        String token = "placeholder"; // @replace substring='"placeholder"' replacement="..."
        System.out.println(normalized); // @highlight substring="normalized" type=highlighted
        // @end region="normalize"
    }
}
~~~

File `ApiDoc.java`:

~~~java
package demo;

/**
 * Normalizes input and displays the result:
 * {@snippet file="ApiExamples.java" region="normalize"}
 */
public final class ApiDoc {
}
~~~

In this example, `normalize` is the extracted region. Three markup comments inside the region perform three separate tasks:

- `@link` attaches a link on `strip()` to the `String.strip()` method.
- `@replace` substitutes the `"placeholder"` string literal with an ellipsis in HTML.
- `@highlight` highlights `normalized` in the print statement.

The source remains valid Java code. Region markers and markup comments are processed during documentation generation; the external file on disk is never edited.

## 3. Combining `@highlight` Inside an Extracted Region

`@highlight` can highlight a literal string via `substring` or a pattern via `regex`. Without a selector, the whole line is highlighted.

Example in the external file:

~~~java
// @start region="validation"
if (input == null) {
    throw new IllegalArgumentException("input");
}
if (input.isBlank()) {
    throw new IllegalArgumentException("blank input");
}
// @end region="validation"
~~~

To emphasize the variable name and occurrences of `input`, place markup comments inside the region:

~~~java
// @start region="validation"
if (input == null) { // @highlight substring="input" type=bold
    throw new IllegalArgumentException("input");
}
if (input.isBlank()) {
    throw new IllegalArgumentException("blank input");
}
// @end region="validation"
~~~

Javadoc reference:

~~~java
{@snippet file="ValidationExamples.java" region="validation"}
~~~

The output still includes all validation lines; spans matching the selector on the marked line are highlighted. A markup comment applies only to its own line unless the action opens a region.

### 3.1. Highlighting Multiple Occurrences on the Same Line

~~~java
System.out.println("input=" + input); // @highlight substring="input" type=highlighted
~~~

The `substring` selector matches all occurrences of the specified string within the action's scope on that line. To match a flexible pattern, use `regex`:

~~~java
System.out.println("status=ready"); // @highlight regex='".*"' type=italic
~~~

The regex in this example matches the string literal between double quotes. When using regex, open the HTML after building Javadoc to confirm the exact span selected.

### 3.2. Using a Region for a Markup Action's Scope

To apply highlighting across multiple lines inside snippet content, the markup action can open its own region:

~~~java
// @highlight region="names" substring="input" type=bold :
if (input == null) {
    throw new IllegalArgumentException("input");
}
boolean blank = input.isBlank();
// @end region="names"
~~~

This is the **highlight action's region**. It bounds where `@highlight` searches for selectors. When the external snippet also needs an extraction slice, keep a separate `@start region="validation"` marker so `{@snippet region="validation"}` extracts content. Do not expect an action's region name to automatically act as a `@start` marker for external snippet extraction.

## 4. Combining `@link` to Link to APIs

`@link` creates hyperlinks from snippet text to API declarations. The `target` attribute uses the same reference syntax as the inline Javadoc `{@link ...}` tag.

External example:

~~~java
// @start region="normalization"
String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
String upper = normalized.toUpperCase(Locale.ROOT);
// @end region="normalization"
~~~

Javadoc:

~~~java
{@snippet file="TextExamples.java" region="normalization"}
~~~

When generating HTML:

- The `normalized` declaration line remains visible.
- `strip()` becomes a hyperlink to `String.strip()`.
- The rest of the line stays unchanged.

### 4.1. Selecting the Exact Text to Link

Use `substring` to select the exact API name:

~~~java
var result = String.join(" ", values); // @link substring="String.join" target="java.lang.String#join(java.lang.CharSequence, java.lang.CharSequence[])"
~~~

If the target is overloaded, write the exact parameter list. Do not include parameter names or return types in the reference. For APIs in other modules or packages, use fully qualified class names to avoid ambiguity.

Example targets:

~~~text
java.lang.String#strip()
java.util.List#of(java.lang.Object[])
java.lang.String#join(java.lang.CharSequence, java.lang.CharSequence[])
~~~

Method names and parameter types must match the API declaration. Javadoc resolves targets by reference rules, not from runtime argument values.

### 4.2. When a Target Fails to Resolve

If Javadoc reports that a target cannot be found:

1. Check class and package names.
2. Check method name and casing.
3. If the method is overloaded, check parameter count, types, and order.
4. Use fully qualified names like `java.lang.String` if short names fail to resolve.
5. Regenerate Javadoc and check the hyperlink in HTML.

A snippet line can render visually fine while its link target is still wrong. Inspect both code text and anchor URLs.

## 5. Combining `@replace` to Substitute Placeholders

`@replace` substitutes text in the rendered snippet. This keeps source valid while presenting a symbolic value or ellipsis to readers.

External example:

~~~java
// @start region="configuration"
String endpoint = "https://api.example.test"; // @replace substring='"https://api.example.test"' replacement="BASE_URL"
int timeoutSeconds = 30; // @replace substring="30" replacement="DEFAULT_TIMEOUT"
// @end region="configuration"
~~~

Javadoc:

~~~java
{@snippet file="ConfigExamples.java" region="configuration"}
~~~

Displayed content takes the form:

~~~java
String endpoint = BASE_URL;
int timeoutSeconds = DEFAULT_TIMEOUT;
~~~

The external file retains both original literals. Replacement affects only the text rendered in HTML.

### 5.1. Using a Valid Placeholder to Display an Ellipsis

~~~java
String token = "placeholder"; // @replace substring='"placeholder"' replacement="..."
~~~

Result:

~~~java
String token = ...;
~~~

`"placeholder"` is a valid string literal in source. The ellipsis in the rendered output signals that the concrete value is not the example's focus.

### 5.2. Using Regex Replacement

When the text to replace follows a varying pattern, `@replace` can use `regex`:

~~~java
String version = "release-18"; // @replace regex='release-([0-9]+)' replacement="$1"
~~~

Rendered result:

~~~java
String version = "18";
~~~

`$1` references the first capture group under Java regex replacement rules. When using dollar signs or backslashes in replacements, follow replacement escaping rules rather than confusing them with Java string literal syntax.

### 5.3. Replacement Does Not Edit Source and Does Not Hide Secrets

`@replace` transforms presentation only. The external file still contains the original source; therefore, never use empty replacements or ellipses to hide passwords, tokens, private keys, or sensitive data. Remove secret values from source before including the file in documentation.

## 6. Combining All Three Markup Actions in One Extracted Region

Here is a combined example. One external region is selected once; inside the region, each line carries its corresponding markup action.

File `TextExamples.java`:

~~~java
package demo;

public final class TextExamples {
    private TextExamples() {
    }

    public static void main(String... args) {
        // @start region="text-flow"
        String raw = args.length == 0 ? "  Java  " : args[0];
        String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
        String label = "placeholder"; // @replace substring='"placeholder"' replacement="DISPLAY_LABEL"
        System.out.println(normalized + ": " + label); // @highlight substring="normalized" type=bold
        // @end region="text-flow"
    }
}
~~~

File `TextApiDoc.java`:

~~~java
package demo;

/**
 * Normalizes and displays a value:
 * {@snippet file="TextExamples.java" region="text-flow"}
 */
public final class TextApiDoc {
}
~~~

The three markup actions coordinate as follows:

| Line in Source | Markup | Presentation Result |
| --- | --- | --- |
| `String normalized = raw.strip();` | `@link substring="strip()" target="java.lang.String#strip()"` | `strip()` becomes a link to the API. |
| `String label = "placeholder";` | `@replace substring='"placeholder"' replacement="DISPLAY_LABEL"` | Literal is replaced with a symbolic name. |
| `System.out.println(normalized + ": " + label);` | `@highlight substring="normalized" type=bold` | `normalized` is highlighted. |

Displayed code content looks like:

~~~java
String raw = args.length == 0 ? "  Java  " : args[0];
String normalized = raw.strip();
String label = DISPLAY_LABEL;
System.out.println(normalized + ": " + label);
~~~

In actual HTML, beyond the code text there are also highlight styling and anchor hyperlinks. The code block above shows only the text after replacement; it cannot depict typography or link URLs.

## 7. Multiple Extracted Regions in One File, Each with Its Own Markup

One external file can define multiple regions. Each `{@snippet}` tag picks a different region; markup comments inside each region apply when building the corresponding snippet.

Example file `WorkflowExamples.java`:

~~~java
package demo;

public final class WorkflowExamples {
    public static void main(String... args) {
        // @start region="prepare"
        String raw = args.length == 0 ? "  Java  " : args[0];
        String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
        // @end region="prepare"

        // @start region="display"
        String label = "placeholder"; // @replace substring='"placeholder"' replacement="DISPLAY_LABEL"
        System.out.println(normalized + ": " + label); // @highlight substring="normalized" type=highlighted
        // @end region="display"
    }
}
~~~

Documentation file:

~~~java
/**
 * Prepare data:
 * {@snippet file="WorkflowExamples.java" region="prepare"}
 *
 * Display result:
 * {@snippet file="WorkflowExamples.java" region="display"}
 */
public class WorkflowApiDoc {
}
~~~

Each snippet has its own scope:

- `prepare` shows the normalization step and links to `String.strip()`.
- `display` shows the substituted placeholder and highlighted variable name.
- Lines outside the selected region do not appear in the corresponding snippet.

This organization helps when one file holds a complete example while documentation explains each step across separate sections.

## 8. Distinguishing Extraction Regions from Markup-Action Regions

In an external snippet, the two kinds of regions serve different roles:

| Syntax | Role |
| --- | --- |
| `@start region="text-flow"` ... `@end region="text-flow"` | Marks an external slice for `{@snippet region="text-flow"}` to extract. |
| `@highlight region="focus"` ... `@end region="focus"` | Opens a multi-line scope for a highlight action to match selectors. |
| `@replace region="details"` ... `@end region="details"` | Opens a multi-line scope for a replace action to match content. |
| `@link region="apiCalls"` ... `@end region="apiCalls"` | Opens a multi-line scope for a link action to match text. |

Do not use an action region's name in place of the region name selected by `{@snippet}`'s `region` attribute. When both mechanisms are needed, give them distinct names and keep start/end markers clear.

Example:

~~~java
// @start region="whole-example"
String raw = input.strip(); // @link substring="strip()" target="java.lang.String#strip()"
// @highlight region="variable-uses" substring="raw" type=bold :
String normalized = raw;
System.out.println(raw);
// @end region="variable-uses"
String result = normalized;
// @end region="whole-example"
~~~

In this example:

- `whole-example` is the external region selected by `{@snippet file=... region="whole-example"}`.
- `variable-uses` is the action region used to highlight occurrences of `raw`.
- Both names serve different purposes and have their own marker pairs.

## 9. Comments and Markers Must Match the File Format

Markup comments follow the comment syntax of the snippet's language or format.

| Format | Region Markers and Markup Comments |
| --- | --- |
| Java | `// @start region="name"`, `// @end region="name"`, `// @highlight ...` |
| Properties | `# @start region="name"`, `# @end region="name"`, `# @replace ...` |
| XML | `<!-- @start region="name" -->`, `<!-- @end region="name" -->` |
| HTML | `<!-- @start region="name" -->`, `<!-- @end region="name" -->` |

For non-Java files, reference via `file` and set `lang` appropriately if needed to specify the display language. Never insert Java comment syntax into properties or XML if it is not a valid comment in that format.

Properties file example:

~~~properties
# @start region="server"
# @highlight substring="localhost" type=bold :
server.host=localhost
server.port=8080
server.protocol=https
# @end region="server"
~~~

Javadoc:

~~~java
{@snippet lang="properties" file="application.properties" region="server"}
~~~

The `# @highlight ... :` line is a standalone markup comment. The colon shifts the action to the immediately following property line; the comment and markers do not appear in the rendered code block.

Note: each format's comment syntax may impose rules on where comments can sit. Place markup comments in valid positions and inspect actual output. In properties, `#` starts comments; do not use `//` as in Java.

## 10. File Paths and Lookup Configuration for External Snippets

External files normally reside in a `snippet-files` directory under the package containing the class with documentation comments.

Example layout:

~~~text
src/
└── demo/
    ├── TextApiDoc.java
    └── snippet-files/
        ├── TextExamples.java
        └── application.properties
~~~

In Javadoc:

~~~java
{@snippet file="TextExamples.java" region="text-flow"}
{@snippet file="application.properties" region="server"}
~~~

Run Javadoc from the root directory:

~~~bash
javadoc -d docs -sourcepath src demo
~~~

If external files live in a separate directory, use `--snippet-path`:

~~~text
project/
├── src/
│   └── demo/
│       └── TextApiDoc.java
└── snippets/
    └── TextExamples.java
~~~

~~~bash
javadoc -d docs -sourcepath src --snippet-path snippets demo
~~~

The path in the `file` attribute is relative to the searched snippet directories. Do not put arbitrary absolute paths in the tag.

## 11. Output Verification Workflow

When combining extraction and markup, verify three things: the right region was selected, the right markup applied, and the source still satisfies its purpose.

### 11.1. Compiling External Java Files

From the root directory:

~~~bash
javac -d out src/demo/snippet-files/TextExamples.java
~~~

If the command succeeds, the external source is a valid Java compilation unit. Markup comments do not alter program syntax because the compiler treats them as comments.

### 11.2. Generating Javadoc

~~~bash
javadoc -d docs -sourcepath src demo
~~~

If Javadoc cannot find the file, check:

- Is the file inside `snippet-files` under the right package?
- Does the `file` attribute match the exact filename and extension?
- If using a separate directory, was `--snippet-path` passed?
- Does the `region` name in `{@snippet}` match `@start`/`@end`?

### 11.3. Inspecting HTML

Open `docs/demo/TextApiDoc.html` and confirm:

1. Only content between `@start region="text-flow"` and `@end region="text-flow"` is extracted.
2. Region-selection markers do not appear in the code block.
3. `strip()` has a hyperlink whose target URL points to the `String.strip()` declaration.
4. The `"placeholder"` literal is replaced with `...`.
5. `normalized` is highlighted.
6. Lines outside region `text-flow` do not appear in the snippet.
7. The external file on disk keeps its original source.

In a browser, use Inspect to check anchors and `href` attributes. To verify replacement content, compare the HTML against the original external file.

### 11.4. If Any Markup Does Not Work

- **No highlight:** check the selector, spelling, and which line holds the markup comment.
- **No hyperlink:** check `target`, the parameter list if the method is overloaded, and links in HTML.
- **No replacement:** check whether `substring`/`regex` matches exact source text and whether replacement is valid.
- **Wrong slice extracted:** check `region` in `{@snippet}` against the `@start`/`@end` pair.
- **Markup comment appears as code:** check that the comment syntax matches the language and the markup tag name is recognized.

Javadoc reports errors when a markup tag is recognized yet has invalid attributes or syntax. If a comment begins with an unrecognized name instead of a known markup tag, it may be kept as an ordinary comment in output. Always verify tag spelling and regenerate docs after each edit.

## 12. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using `@highlight region` to select an external region for `{@snippet}`. | Action regions and extracted regions have different roles. | Use `@start region`/`@end region` for external slices; place markup actions inside. |
| Placing a markup comment outside the extracted region. | The markup falls outside the selected snippet content. | Move the comment inside the matching external marker pair. |
| Using the wrong name in the `region` attribute. | Javadoc cannot find a matching named region. | Compare `@start`, `@end`, and `{@snippet region=...}`. |
| Using `@replace` with a non-matching selector. | Source text may differ in quotes, whitespace, or casing. | Copy the exact string to replace or use a tested regex. |
| Using `@link` with a target pointing to the wrong overload. | Method name matches, yet parameter list does not match the declaration. | Check parameter types and order; use fully qualified class names. |
| Thinking replacement edits the external file. | Replacement affects only HTML output. | Open the source file to verify it remains untouched. |
| Using replacement to hide secrets. | Original values remain in the external file. | Remove secrets from source before generating documentation. |
| Using `//` in properties files. | Properties files use `#` to start comments. | Use `# @start`, `# @end`, and `# @highlight`/`# @replace` as appropriate. |
| Checking only source without opening HTML. | Source alone does not prove Javadoc extracted and formatted properly. | Build Javadoc and inspect anchors, highlights, and replacements in HTML. |

## 13. Self-Check Exercises

### Exercise 1 — Select a Region and Highlight

External file:

~~~java
// @start region="usage"
String normalized = input.strip();
System.out.println(normalized);
// @end region="usage"
~~~

Extract the region and highlight `normalized` on the print line. How should you write the `{@snippet}` tag and markup comment?

**Answer:**

~~~java
// @start region="usage"
String normalized = input.strip();
System.out.println(normalized); // @highlight substring="normalized" type=bold
// @end region="usage"
~~~

~~~java
{@snippet file="Examples.java" region="usage"}
~~~

### Exercise 2 — Add an API Link

Link `strip()` to the method on `java.lang.String`:

**Answer:**

~~~java
String normalized = input.strip(); // @link substring="strip()" target="java.lang.String#strip()"
~~~

### Exercise 3 — Replace a Placeholder While Keeping Source Valid

Source contains:

~~~java
String token = "placeholder";
~~~

Make HTML display an ellipsis:

**Answer:**

~~~java
String token = "placeholder"; // @replace substring='"placeholder"' replacement="..."
~~~

### Exercise 4 — Why Did the Snippet Fail to Extract?

Documentation comment uses:

~~~java
{@snippet file="Examples.java" region="main"}
~~~

Yet the external file has only `@start region="usage"` and `@end region="usage"`.

**Answer:** Region names do not match. Change the attribute to `region="usage"` or update the marker names in the external file consistently.

### Exercise 5 — Distinguishing Two Kinds of Regions

Do `@start region="example"` and `@highlight region="focus"` perform the same job?

**Answer:** No. `@start region` marks external content for `{@snippet region=...}` to extract. `@highlight region` opens the scope where a highlight action searches for selectors. Both regions can coexist, though they should use distinct names.

### Exercise 6 — Checking Source and Output

After Javadoc builds HTML, the line `String token = ...;` fails to compile. Does this prove the external file is broken?

**Answer:** No. `@replace` can substitute a valid literal in source with an ellipsis in HTML. Compile the original external file with `javac` and check rendered output separately with `javadoc`.

## Summary

- `{@snippet file=...}`'s `region` attribute selects the external slice to display; `@start region`/`@end region` pairs delimit that slice.
- `@highlight`, `@link`, and `@replace` markup comments can sit inside the extracted region to customize presentation.
- `@highlight` selects text via `substring` or `regex`; `@link` uses `target` to link to API declarations; `@replace` swaps placeholders in HTML.
- Extraction regions and markup-action regions serve distinct roles. When combining them, assign clear names and markers to avoid scoping mistakes.
- An external file can contain multiple regions, each with its own markup; multiple `{@snippet}` tags can reference the same file across different documentation sections.
- Markup comments must use the comment syntax of the snippet's language or format.
- `@replace` does not edit source and does not conceal secrets; original source remains intact.
- Use `javac` to check external Java files, `javadoc` to generate docs, and inspect HTML to confirm regions, highlights, hyperlinks, and replacements.

## Official References

1. [Oracle — JavaDoc Guide: Snippets, JDK 26, section External Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): combining selected external regions with markup comments to modify displayed text.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 26, section External snippets, Markup tags, and Regions](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): external snippet syntax, markup tags, and role of regions.
3. [Oracle — JavaDoc Guide, JDK 26, chapter External Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-guide.pdf): examples selecting named regions and placing `@replace` inside external regions.
4. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): the snippet feature introduced in Java 18 and still supported in modern JDKs.
