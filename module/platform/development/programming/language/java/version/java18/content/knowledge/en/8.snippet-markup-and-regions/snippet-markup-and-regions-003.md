# The `type` Attribute of `@highlight` and Choosing the Right Emphasis Style

## Lesson Objectives

Java 18 introduced `{@snippet}` into API documentation through **JEP 413**. This feature continues to be supported by the `javadoc` tool in modern JDKs. When documentation includes code examples, the `@highlight` markup tag helps readers notice key parts. The **`type`** attribute determines the *presentation style* of the selected part.

This lesson is part of the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. The focus is on capabilities that remain applicable: distinguishing the three values of `type`, choosing a style suited to the API explanation goal, understanding stylesheet dependence, and verifying on your current JDK.

After this lesson, you will be able to:

- Write `@highlight type=bold`, `@highlight type=italic`, and `@highlight type=highlighted` with proper syntax.
- Explain why `type` only determines the **emphasis style**, while `substring`, `regex`, and `region` determine **which content is emphasized**.
- Read examples where `type` is omitted and understand the default style in the standard doclet.
- Choose appropriate emphasis levels when explaining variable names, API calls, execution branches, and lines needing attention.
- Check CSS classes and readability of code fragments in generated Javadoc, including when a project uses a custom stylesheet.

> **Scope:** This syntax belongs to markup inside Javadoc `{@snippet}`. It is not an annotation, not a Java keyword, and not an instruction that alters program runtime behavior.

## 1. Recap: `@highlight` Consists of Two Independent Decisions

When adding a `@highlight` directive, the author effectively answers two questions:

1. **Which text to emphasize?** Select the current line, a substring on the line using `substring`, a pattern match using `regex`, or span multiple lines using `region`.
2. **How to emphasize it?** Choose `type=bold`, `type=italic`, or `type=highlighted`.

General syntax:

~~~text
// @highlight [substring="text" | regex="expression"] [region="name"] [type=bold|italic|highlighted]
~~~

In Java, markup appears inside end-of-line comments. For example:

~~~java
int attempts = 3; // @highlight substring="attempts" type=bold
~~~

When generating documentation:

- The content `int attempts = 3;` still appears.
- The word `attempts` receives the `bold` emphasis style.
- The `// @highlight ...` part is stripped from the code block seen by readers.

If neither `substring` nor `regex` is given, the emphasized part is the **entire line** by default scope. If `region` is present, the same text selection rule applies across the lines in that region. **`type` does not change the selection scope.**

To avoid confusion, visualize the processing pipeline as follows:

~~~text
Snippet content
      |
      v
Determine scope: line / region
      |
      v
Determine selected span: full scope / substring / regex
      |
      v
Apply style: bold / italic / highlighted
      |
      v
Code block in Javadoc HTML
~~~

## 2. Three Valid Values of `type`

According to the **JavaDoc Documentation Comment Specification** for the standard doclet, the valid values are **`bold`, `italic`, and `highlighted`**. The style name is converted into a **CSS class** in the generated HTML; the Javadoc stylesheet or project stylesheet determines the final appearance.

| Value | Typical Effect with Standard Stylesheet | When to Use | What to Watch Out For |
| --- | --- | --- | --- |
| `type=bold` | Selected text renders in **bold**. | Key API names or expressions readers should spot immediately. | If too long a span is bolded, visual hierarchy suffers. |
| `type=italic` | Selected text renders in *italic*. | Light emphasis for a name, parameter, or term being explained on a line. | Italic in monospace fonts can be hard to read at small sizes; use sparingly. |
| `type=highlighted` | Selected part receives prominent styling, typically via background color or contrast. | A decisive line, an easily overlooked step, or a difference to notice while skimming. | Exact colors depend on stylesheet and theme, so check contrast. |

This table describes **recommended usage**, not a mandatory language rule. Javadoc does not inherently know that `bold` means "method name", `italic` means "parameter", or `highlighted` means "warning". Pedagogical meaning comes from the accompanying explanation and consistent usage in your documentation.

### 2.1. `type=bold`: Clear Yet Compact Emphasis

For example, suppose we want to point out the method that normalizes a string before validating data:

~~~java
/**
 * Normalizes a string before checking:
 * {@snippet :
 *     String normalized = input.strip(); // @highlight substring="strip" type=bold
 *     boolean empty = normalized.isBlank();
 * }
 */
public class BoldSnippetDoc {
}
~~~

Text displayed in the documentation:

~~~java
String normalized = input.strip();
boolean empty = normalized.isBlank();
~~~

On the HTML page, `strip` is rendered bold. The remaining line keeps standard styling. `String.strip()` and `String.isBlank()` are stable APIs since Java 11 and remain useful in modern JDKs.

The `bold` style works well when you want readers to **identify the exact method or variable name** without highlighting the whole line.

### 2.2. `type=italic`: Light Emphasis on One Component

Suppose the documentation illustrates converting an input name into a value for storage:

~~~java
/**
 * {@snippet :
 *     String input = "  Hello ";
 *     String normalized = input.strip(); // @highlight substring="normalized" type=italic
 *     System.out.println(normalized);
 * }
 */
public class ItalicSnippetDoc {
}
~~~

On the second line, `normalized` is rendered in the stylesheet's *italic* style. The third line is unaffected because the directive declares no region.

`italic` is useful when introducing an intermediate variable. However, if the goal is to draw attention to an error-prone operation or something that must be spotted quickly, `bold` or `highlighted` is usually easier to notice. Use `italic` after checking whether the UI monospace font distinguishes italic text clearly from upright text.

### 2.3. `type=highlighted`: Creating a Visual Focal Point

~~~java
/**
 * {@snippet :
 *     String normalized = input.strip();
 *     if (normalized.isBlank()) { // @highlight type=highlighted
 *         throw new IllegalArgumentException("empty");
 *     }
 * }
 */
public class HighlightedSnippetDoc {
}
~~~

In the generated code block, only the line `if (normalized.isBlank()) {` receives the `highlighted` class. The two lines inside the `if` block do not automatically inherit the class just because they sit inside curly braces.

`highlighted` suits conditional checks worth noticing, steps with major impact on control flow, or differences between two ways of using an API. The effect may use color, and you should not assume a specific page color from the name `highlighted`.

## 3. What Happens If `type` Is Omitted?

In the standard doclet, **the default highlight style is `bold`**. Therefore, the following two directives aim to produce the same emphasis style for `strip`:

~~~java
String value = input.strip(); // @highlight substring="strip"
~~~

~~~java
String value = input.strip(); // @highlight substring="strip" type=bold
~~~

In many cases, omitting `type` keeps the comment shorter. Writing `type=bold` explicitly can be helpful when the same example or set of docs also uses `italic` and `highlighted`: maintainers can immediately see the formatting intent.

**Do not equate the default style with `highlighted`.** All three style names are valid choices, while the standard doclet defaults to `bold`. When a project customizes CSS, the actual appearance of `bold` can still be redefined.

If internal documentation uses a custom stylesheet, the most reliable approach is to generate HTML with the exact deployment configuration and inspect it directly.

## 4. A Single Example Comparing All Three Styles

Create `HighlightTypesDoc.java` with one Javadoc comment containing all three styles:

~~~java
/**
 * Focal points when validating user input:
 *
 * {@snippet :
 *     String normalized = raw.strip();                  // @highlight substring="strip" type=bold
 *     boolean missing = normalized.isBlank();           // @highlight substring="isBlank" type=italic
 *     if (missing) {                                    // @highlight type=highlighted
 *         throw new IllegalArgumentException("empty");
 *     }
 * }
 */
public class HighlightTypesDoc {
}
~~~

This is an **illustrative code fragment** where variable `raw` is assumed to be declared in an outer context; a snippet does not have to be a standalone compilable Java program.

Text content presented by Javadoc:

~~~java
String normalized = raw.strip();
boolean missing = normalized.isBlank();
if (missing) {
    throw new IllegalArgumentException("empty");
}
~~~

Three independent effects:

1. `strip` is rendered **bold** because of `substring="strip" type=bold`.
2. `isBlank` is rendered *italic* because of `substring="isBlank" type=italic`.
3. The entire line `if (missing) {` receives the `highlighted` style because neither `substring` nor `regex` is specified.

The control comments do not appear in the code block. The `throw` statement and closing `}` on the next two lines do not receive `highlighted`, because no region extends over them.

The strength of this example lies in **visual hierarchy**: the primary method name gets clear emphasis, the helper call gets light emphasis, and the branching statement is highlighted at the full-line level. Another document might prioritize differently; before choosing, decide what the reader needs to notice.

## 5. Combining `type` with `substring`, `regex`, and Full Lines

`type` chooses only the **style**; the remaining attributes determine the **text**:

| Markup Comment Example | Selected Part | Style |
| --- | --- | --- |
| `// @highlight type=bold` | Entire line containing the comment. | `bold` |
| `// @highlight substring="strip" type=italic` | Every occurrence of literal `strip` on the line. | `italic` |
| `// @highlight regex='get[A-Z][a-z]+' type=bold` | Segments matching the regex pattern on the line. | `bold` |
| `// @highlight substring="null" type=highlighted` | Every occurrence of `null` on the line. | `highlighted` |
| `// @highlight substring="value"` | Every occurrence of `value` on the line. | Default `bold` |

### 5.1. With `substring`: No Awareness of Java Syntax

~~~java
String statusText = "status=" + status; // @highlight substring="status" type=italic
~~~

`substring="status"` matches inside the identifier `statusText`, inside the string `"status="`, and at the variable `status`. The tool selects **text**, without checking Java token kinds.

If you need to select an exact name by specific rules, use a regex to narrow matches, or simply adjust the example so the target appears unambiguously.

### 5.2. With `regex`: Match a Pattern, Then Apply a Style

~~~java
String id1 = "A", id2 = "B"; // @highlight regex='id[0-9]+' type=bold
~~~

Both `id1` and `id2` are styled `bold` because both match the pattern. Choosing `type` **does not alter the regular expression**. If you write `type=italic`, the same two spans are italicized.

For complex regexes, pay attention to `java.util.regex.Pattern` syntax and how markup attribute quotes are placed. Always test examples with both matching and non-matching cases.

### 5.3. With Full Lines: Highlighting More Than Needed Creates Noise

~~~java
if (input == null) { // @highlight type=highlighted
~~~

Without `substring`/`regex`, the whole line `if (input == null) {` is highlighted. This is appropriate when the explanation focuses on the **guard condition itself**, rather than just the word `null`.

If you only want readers to notice the `null` value check:

~~~java
if (input == null) { // @highlight substring="null" type=bold
~~~

The two forms differ in both **selected span** and **style**. Authors should choose just enough emphasis to convey the point rather than highlighting entire lines by default in every example.

## 6. Combining `type` with Multi-Line Scope

When you want to apply the same style across multiple locations, use `region` to open a scope and `@end` to close it. In the following example, every occurrence of `normalized` in the region is bolded:

~~~java
/**
 * {@snippet :
 *     // @highlight region="normalize" substring="normalized" type=bold :
 *     String normalized = input.strip();
 *     boolean blank = normalized.isBlank();
 *     System.out.println(normalized);
 *     // @end region="normalize"
 *     System.out.println("finished");
 * }
 */
public class HighlightRegionTypeDoc {
}
~~~

Displayed text:

~~~java
String normalized = input.strip();
boolean blank = normalized.isBlank();
System.out.println(normalized);
System.out.println("finished");
~~~

The three occurrences of `normalized` on the first three lines are bolded; the `"finished"` line outside the region is unaffected by the markup. The `@highlight ... :` and `@end ...` comment lines are stripped from the rendered code.

Two important details:

- `region="normalize"` controls the **scope** of `@highlight` up to the `@end region="normalize"` marker.
- The trailing `:` on the markup comment starts the region on the **next line**. This lets the control comment sit on its own readable line in source code.

When applying `highlighted` over a multi-line region, consider how much content gets marked. Highlighting too many lines keeps the important part from standing out.

### Content-Selecting Regions vs. Style-Applying Regions

An external snippet can use `{@snippet file="Example.java" region="example"}` to **choose which code fragment is included in documentation**. Meanwhile, `@highlight region="focus" type=bold` uses `region` to **extend where emphasis is applied**.

They solve two different problems. The `type` attribute of `@highlight` does not change which code fragment `{@snippet}` extracts from an external file.

## 7. Practice: Deciding Emphasis Style by Communication Goal

There is no single `type` right for every example. Choose based on **what the reader needs to see first**:

| Goal of the Explanation | Suggested Choice | Example Content |
| --- | --- | --- |
| Point out one newly introduced method | `type=bold` with `substring`. | Highlight `strip` in `input.strip()`. |
| Mention an intermediate variable without letting it dominate attention | `type=italic` with `substring`. | Highlight `normalized` in an assignment statement. |
| Point out a decisive branch or easily missed step | `type=highlighted`, often on the full line. | Highlight the line `if (normalized.isBlank()) {`. |
| Mark the same name appearing multiple times in a region | `type=bold` with `region` and `substring`. | Highlight `normalized` across three lines. |
| Repeated API patterns with varying suffixes | `type=bold` or `italic` with `regex`. | Highlight `getName`, `getAge` when matched intentionally. |
| A page with many examples and multiple levels of importance | Define a shared convention and apply it consistently. | Emphasize APIs with `bold`, critical steps with `highlighted`. |

A simple selection workflow:

1. Write the explanatory sentence before the code: "What should the reader pay attention to?".
2. Pick the narrowest scope that conveys the idea: a substring, one line, or a multi-line region.
3. Pick the `type` matching the desired emphasis level and stay consistent with surrounding examples.
4. Generate Javadoc, inspect the result, and adjust if the focal point is not clear enough.

For example, if the goal is explaining how to handle empty strings, **`isBlank`** is the focus:

~~~java
boolean empty = normalized.isBlank(); // @highlight substring="isBlank" type=bold
~~~

If the goal is reminding readers to perform a check **before proceeding**, highlighting the full conditional line may be clearer:

~~~java
if (normalized.isBlank()) { // @highlight type=highlighted
~~~

The same API with a different message leads to a different choice of `type` and scope.

## 8. Why `type` Maps to CSS and the Effect of Themes

The standard doclet translates each `type` value into the corresponding **CSS class name**. The Javadoc HTML output specification lists the `bold`, `italic`, and `highlighted` classes used inside snippets.

You can picture the rendering idea like this:

~~~html
<pre class="snippet">
  <code>String value = input.<span class="bold">strip</span>();</code>
</pre>
~~~

The HTML above **only illustrates the CSS class idea**; it is not a guarantee of the exact surrounding HTML structure produced by every JDK version. The class names and style meanings defined by the specification are the stable facts to know; exact wrapper elements are decided by the standard doclet.

### 8.1. Changing Visual Appearance Without Editing Comments

Suppose the documentation uses the default setup:

~~~java
String value = input.strip(); // @highlight substring="strip" type=highlighted
~~~

Even with identical source code, `highlighted` can look different when the site uses a custom stylesheet, light/dark themes, or CSS from another JDK version. You should not describe this feature as "`type=highlighted` always paints a yellow background", because the specification guarantees no fixed color.

If customization is needed on modern JDKs, you can add CSS without replacing the entire Javadoc stylesheet. For example, a project-specific `snippet-emphasis.css` file:

~~~css
/* Example only for customizing highlight colors; verify on the actual theme. */
.snippet .highlighted {
    background-color: #ffe9a6;
    color: #202020;
}
~~~

Once the custom CSS file exists, you can run:

~~~bash
javadoc --add-stylesheet snippet-emphasis.css -d docs HighlightTypesDoc.java
~~~

`--add-stylesheet` adds a stylesheet alongside the default stylesheet. For this task, it is preferable to replacing the main stylesheet altogether with `--main-stylesheet`. This gives control over appearance when consistent product branding is genuinely required.

Not every project needs custom CSS: Javadoc defaults are usually sufficient for most API documentation. Customize when your organization has color standards and you have tested readability.

### 8.2. Accessibility Considerations

Emphasis styles are **supplementary visual cues**; they should never be the sole means of communicating an important requirement.

- For `type=highlighted`, check text/background contrast in both light and dark themes.
- For `type=italic`, inspect in monospace fonts and on small screens to ensure italic strokes remain distinguishable.
- For every `type`, write explicit prose such as "This line validates input data" rather than "See the yellow line".
- Use few emphasis styles within one code block so readers can discern priority.

This also ensures documentation keeps its meaning when stylesheets change or when viewed in environments with different display capabilities.

## 9. Verifying on Your Current JDK

Create `HighlightTypesDoc.java` in your working directory with the following example:

~~~java
/**
 * Demonstrates emphasis styles in Javadoc snippets.
 *
 * {@snippet :
 *     String input = "  sample  ";
 *     String value = input.strip();         // @highlight substring="strip" type=bold
 *     boolean empty = value.isBlank();      // @highlight substring="isBlank" type=italic
 *     if (empty) {                          // @highlight type=highlighted
 *         throw new IllegalArgumentException("blank");
 *     }
 * }
 */
public class HighlightTypesDoc {
}
~~~

Run with a current JDK that supports `@snippet`:

~~~bash
javadoc -d docs HighlightTypesDoc.java
~~~

Open the generated `docs/HighlightTypesDoc.html` page and check:

1. The code block displays the statements verbatim from the example; the `@highlight` comments no longer appear as code comments.
2. `strip` is rendered `bold` and `isBlank` is rendered `italic`.
3. The line `if (empty) {` receives the `highlighted` style; the `throw` statement is not automatically highlighted because it is on another line.
4. Compare appearance between the default stylesheet and a custom stylesheet if the project has custom styling.
5. In the HTML source or browser Inspect tool, look for the `bold`, `italic`, and `highlighted` classes on the respective code spans.

**Distinguish two checks:** `javac` compiles Java classes; `javadoc` builds and validates API documentation. `{@snippet}` examples are processed during documentation generation, so simply running the Java program will not tell you whether the emphasis styles are right.

If the tool reports errors caused by `type` names, attribute syntax, regexes, or regions, fix the markup and regenerate the page. Using emphasis types alone requires no frameworks or tools outside the standard JDK.

## 10. Common Mistakes

| Misconception | What Actually Happens | Resolution |
| --- | --- | --- |
| Thinking `type=highlighted` is the default value. | The standard doclet's default style is `bold`. | Write `type=highlighted` explicitly when you want that style. |
| Using `type=underline`, `type=red`, or custom names. | These are not among the three valid `type` values in the spec. | Use only `bold`, `italic`, `highlighted`; customize appearance via CSS if needed. |
| Using `type=bold` expecting only a variable name to be bolded. | Without `substring`/`regex`, the whole line/region scope is emphasized. | Add `substring` or `regex` to limit the text span. |
| Placing `// @highlight type=italic` on its own line intending to style the next line. | By default, a directive applies to the line containing the comment. | Put the comment at the end of the target line, or append `:` to the markup comment. |
| Using `region` without closing `@end`. | The highlight scope is not validly terminated. | Add the matching `@end` or `@end region="..."`. |
| Assuming `highlighted` always has a specific color. | The stylesheet determines the actual color. | Check both the default stylesheet and project theme. |
| Using `italic` across a long block of code. | Many italicized lines can reduce readability. | Select only short spans or prefer `bold`/`highlighted` depending on intent. |
| Treating `type` as a Java semantic directive. | `type` only controls presentation in Javadoc. | Pair it with clear explanatory prose outside the snippet. |
| Thinking changing `type` edits the source code. | Only Javadoc HTML presentation changes; the Java file stays unchanged. | To change runtime code, edit the source and test separately. |

## 11. Self-Check Exercises

### Exercise 1 — Identify the `type` Value

Suppose you want to emphasize the **entire** check line below using the style typically rendered with a highlighted background:

~~~java
if (input == null) {
~~~

**Suggested answer:** Append `// @highlight type=highlighted` at the end of the line. Because there is no `substring`/`regex`, the whole line is selected. The exact color is controlled by the stylesheet.

### Exercise 2 — Differences Between Styles

Consider two lines:

~~~java
String normalized = input.strip(); // @highlight substring="strip" type=italic
boolean empty = normalized.isBlank(); // @highlight substring="isBlank" type=bold
~~~

**Answer:** Only `strip` receives class `italic` and only `isBlank` receives class `bold`. Changing `type` alters only the presentation style, not the text spans selected by `substring`.

### Exercise 3 — When `type` Is Omitted

~~~java
int attempts = 3; // @highlight substring="attempts"
~~~

**Answer:** `attempts` is emphasized with the standard doclet's default style, namely `bold`. It is not automatically interpreted as `highlighted`.

### Exercise 4 — Multi-Line Region

~~~java
// @highlight region="validation" substring="valid" type=bold :
boolean valid = input != null;
if (valid) {
    System.out.println("valid");
}
// @end region="validation"
System.out.println("done");
~~~

**Answer:** Occurrences matching `valid` inside region `validation` are bolded: `valid` in the declaration, `valid` in the condition, and `valid` inside the string literal. The last line with `"done"` is outside the region; control markers are stripped from the code block. `substring` matches text and therefore does not distinguish variable names from string literals.

### Exercise 5 — Choosing a Style for Readers

When documenting guidance to avoid passing empty strings to an API, choose one of the two options below and explain why:

~~~java
boolean invalid = input.isBlank(); // @highlight substring="isBlank" type=bold
~~~

~~~java
if (input.isBlank()) { // @highlight type=highlighted
~~~

**Reference answer:** Both are reasonable but carry different focal points. When explaining **which API to call**, emphasize `isBlank`. When explaining **the validation step required before processing**, highlighting the `if` line is clearer. The selection criterion is communicative intent; there is no single fixed style for all situations.

## Summary

- `@highlight` supports three valid `type` values: **`bold`, `italic`, `highlighted`**.
- `type` specifies the **presentation style**, while `substring`, `regex`, the current line, and `region` specify **which code is selected**.
- When `type` is omitted, the standard doclet uses **`bold`** by default.
- Each `type` name is rendered as a **CSS class**; actual appearance depends on the Javadoc stylesheet and project theme configuration.
- Choose styles according to the learning objective and verify via the HTML page generated by `javadoc`. This documentation behavior remains applicable on modern JDKs.

## Official References

1. [Oracle — JavaDoc Documentation Comment Specification, JDK 26, section Highlighting](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html#snippet): valid `type` values, scope selection, and mapping styles to CSS classes.
2. [Oracle — JavaDoc Output Generated by the Standard Doclet, JDK 25, section Snippets](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/std-doclet-output.html#snippets): `bold`, `italic`, and `highlighted` CSS classes in HTML.
3. [Oracle — JavaDoc CSS Themes, JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-css-themes.html): customizing styles with `--add-stylesheet` and themes.
4. [Oracle Java Magazine — Snippets add a lot of value to Java’s Javadoc facility](https://blogs.oracle.com/javamagazine/java-javadoc-snippet/): practical examples and default `bold` highlight style.
5. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): foundation of the snippet feature in Java 18.
