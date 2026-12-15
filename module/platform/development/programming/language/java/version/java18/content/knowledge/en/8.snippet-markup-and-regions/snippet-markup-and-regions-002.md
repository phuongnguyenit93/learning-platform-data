# `@highlight`: Highlighting an Entire Line or Selected Text

## Scope and Learning Outcomes

In Java 18, **JEP 413** added the `{@snippet}` tag to Javadoc. This feature remains standardized in the `javadoc` tool of modern JDKs. When writing API documentation, you often want readers to focus on an important statement, a variable, a string literal, or occurrences of an expression. The **`@highlight` markup tag** is designed for that job.

This lesson belongs to the **Markup and Regions** topic of module `JAVA_VERSION_JAVA18`. After studying it, you will be able to:

- Use `@highlight` to emphasize an **entire line** without modifying the example source code.
- Use `substring` when you know the exact text to highlight and `regex` when matching by a pattern.
- Choose presentation styles using `type=bold`, `type=italic`, or `type=highlighted`.
- Extend highlight scope across multiple lines using `region`, closing the region properly with `@end`.
- Read a trailing `:` on a markup comment to determine exactly **which line is affected**.
- Generate and inspect Javadoc output rather than guessing the effect from the source file.

This lesson covers only those `@snippet`/`@highlight` capabilities that remain useful and are documented by current JDK specifications. `@highlight` **only changes how a code fragment is presented in Javadoc HTML**; it does not alter Java code, program output, or runtime behavior.

## 1. Syntax and Application Rules

A Java markup comment typically follows a statement:

~~~java
int maxAttempts = 3; // @highlight substring="maxAttempts"
~~~

The `// @highlight substring="maxAttempts"` part is a directive to the documentation generator. When generating the HTML page, `javadoc` strips the **markup comment**, keeps the statement `int maxAttempts = 3;` visible, and highlights the text `maxAttempts`. Ordinary non-markup Java comments, such as `// Unit: attempts`, can still be preserved.

General syntax:

~~~text
// @highlight [substring="string" | regex="expression"] [type="style"] [region="region_name"]
~~~

The attributes have the following meanings:

| Component | Meaning | If Omitted |
| --- | --- | --- |
| `@highlight` | Requests marking the matching code portion in Javadoc output. | No highlighting is performed. |
| `substring="..."` | Selects **all occurrences** of a literal character string within the scope. | If `regex` is also omitted, the entire scope is highlighted. |
| `regex="..."` | Selects segments matching the regular expression (using `java.util.regex.Pattern` syntax). | If `substring` is also omitted, the entire scope is highlighted. |
| `type="bold"` | Renders matches in **bold** style. | The tool uses the default emphasis style. |
| `type="italic"` | Renders matches in *italic* style. | The tool uses the default emphasis style. |
| `type="highlighted"` | Marks matches using the `highlighted` style from the Javadoc stylesheet. | The tool uses the default emphasis style. |
| `region` or `region="name"` | Starts a **multi-line** scope extending to the matching `@end`. | Applies only to the line containing the markup comment, or the next line if `:` is present. |

`substring` and `regex` are **mutually alternative** ways to specify text; in typical examples, only one is used. When neither is given, `@highlight` applies to the **entire line** or the **entire region**.

**Key takeaway:** The default unit is **one line**. To make a directive span multiple lines, use `region` and pair it with the proper `@end` closing marker.

## 2. Approach 1 — Highlighting an Entire Line

When neither `substring` nor `regex` is present, the tool highlights the entire line of code.

Consider `HighlightLineDoc.java`:

~~~java
/**
 * Highlights a line that requires attention:
 *
 * {@snippet :
 *     boolean allowed = count > 0; // @highlight
 *     System.out.println(allowed);
 * }
 */
public class HighlightLineDoc {
}
~~~

Readers of the documentation will see the **text content** of the code block:

~~~java
boolean allowed = count > 0;
System.out.println(allowed);
~~~

The difference when viewed in a browser: **the entire line `boolean allowed = count > 0;` is highlighted**, whereas the `println` line keeps normal styling. The `boolean ...` line is retained; the `// @highlight` part disappears from the output.

Use this approach to emphasize a condition check, an initialization statement, or a key API call in a short example.

### Directive Line and the `:` Modifier

By default, `@highlight` applies to the **line containing the comment**:

~~~java
int timeout = 500; // @highlight
~~~

If you want the directive on its own line to affect the **immediately following line**, place a colon at the end of the markup comment:

~~~java
// @highlight :
int timeout = 500;
~~~

Both examples highlight the entire line `int timeout = 500;`. The control comment does not appear in the generated code block. If you omit `:` from the second example, do not expect `@highlight` to automatically move down to the next line: by default, it applies only to the line holding the comment itself.

## 3. Approach 2 — Selecting an Exact String with `substring`

`substring` takes a **literal string**, not a regular expression. If the selected text appears multiple times on the line, **every occurrence** within the scope is marked.

~~~java
/**
 * {@snippet :
 *     int size = 2; // @highlight substring="size"
 *     String sizeText = "size=" + size; // @highlight substring="size"
 * }
 */
public class HighlightSubstringDoc {
}
~~~

Rendered text in Javadoc:

~~~java
int size = 2;
String sizeText = "size=" + size;
~~~

On the first line, `size` is highlighted as the variable. On the second line, `size` appears **three times**: inside the name `sizeText`, inside the string `"size="`, and in the expression `+ size`. All three match `substring="size"`. The tool matches **source text**; it does not perform semantic analysis to tell a variable name apart from a string literal.

Some practical rules:

- `substring="count"` matches the exact character sequence `count`, including inside `counter` or `getCount` if the casing matches.
- Matching is case-sensitive in the standard way: `substring="ID"` does not match `substring="id"`.
- Use single or double quotes to wrap strings containing spaces, such as `substring='new value'`.
- If you need word boundaries or want to select names matching a pattern family, use `regex` as shown in the next section.

### Adding the `type` Display Style

~~~java
int size = 2; // @highlight substring="size" type="bold"
~~~

The `size` occurrences are marked with style `bold`. Valid choices are `bold`, `italic`, and `highlighted`. The display type is translated into a CSS class so the Javadoc stylesheet determines the exact rendering; background color or shading can vary by stylesheet and documentation theme.

When using multiple styles on one API page, use them consistently: for instance, `bold` for the method name being explained, and `highlighted` for a line or keyword needing strong visual attention.

## 4. Approach 3 — Selecting by Pattern with `regex`

When an example contains several similar variables with different suffixes, `regex` helps select only the portions matching the pattern.

~~~java
/**
 * {@snippet :
 *     int item1 = 10, item2 = 20; // @highlight regex='item[0-9]+'
 *     int total = item1 + item2;
 * }
 */
public class HighlightRegexDoc {
}
~~~

Text of the rendered code block:

~~~java
int item1 = 10, item2 = 20;
int total = item1 + item2;
~~~

On the first line, both `item1` and `item2` are highlighted. The second line is **not** affected because the markup comment is only on the first line and does not declare a `region`.

| What You Want to Select | Appropriate Directive | Why |
| --- | --- | --- |
| Every occurrence of the text `item`, including inside `item1` | `@highlight substring="item"` | Literal string match. |
| Names with prefix `item` followed by digits | `@highlight regex='item[0-9]+'` | `[0-9]+` requires one or more digits. |
| Either `error` or `warning` | `@highlight regex='error|warning'` | `|` represents two alternative branches. |
| The entire line | `@highlight` | No matching pattern needed. |

**Watch the breadth of your regex:** `regex='.*'` can match an entire line as well as empty strings, whereas `regex='item[0-9]+'` describes the target more precisely. Special regex characters such as dots, parentheses, and plus signs can change meaning if not properly escaped. When writing regexes for Javadoc, test with examples that have both matching and non-matching cases, then check the actual HTML documentation.

For example, to highlight only the expression `count + 1` on a line:

~~~java
int next = count + 1; // @highlight regex='count \+ 1'
~~~

Here `\+` in the regex means a **literal plus sign**. If you write `+` without escaping, the plus sign becomes a regex quantifier. Because this pattern sits inside a snippet markup comment rather than a Java string literal passed to a method, do not double backslashes as you would in Java strings.

## 5. Using `region` to Highlight Multiple Lines

If `@highlight` appears on a single line without `region`, subsequent lines are not automatically marked. `region` extends the scope to the matching `@end` marker.

### 5.1. Named Region

Here is an inline snippet example in `HighlightRegionDoc.java`:

~~~java
/**
 * Lines using the variable sum are highlighted:
 *
 * {@snippet :
 *     // @highlight region="sumCalc" substring="sum" :
 *     int sum = 0;
 *     sum += 5;
 *     System.out.println(sum);
 *     // @end region="sumCalc"
 *     System.out.println("done");
 * }
 */
public class HighlightRegionDoc {
}
~~~

Text content of the generated code block:

~~~java
int sum = 0;
sum += 5;
System.out.println(sum);
System.out.println("done");
~~~

Across the first three lines, every `sum` matching `substring="sum"` is marked. The line `System.out.println("done");` comes **after** `@end region="sumCalc"`, so it is outside the highlight scope. The opening and closing marker lines do not appear in the rendered code.

Distinguish the three components:

1. `@highlight region="sumCalc" ...` both starts a scope for `@highlight` itself and specifies the highlight behavior.
2. The trailing `:` on the comment starts the scope at the `int sum = 0;` line immediately following the directive.
3. `@end region="sumCalc"` ends the named region; subsequent lines are unaffected by that directive.

You **do not need** to add another `@start region="sumCalc"` for this example. `@highlight` with a `region` attribute already opens the region to highlight; adding another opening marker with the same name makes region pairs harder to track.

### 5.2. Unnamed Region

If you do not need to reference the region by name, you can write it concisely:

~~~java
/**
 * {@snippet :
 *     int result = 1; // @highlight region type="bold"
 *     result += 2;
 *     System.out.println(result);
 *     // @end
 *     System.out.println("completed");
 * }
 */
public class AnonymousRegionDoc {
}
~~~

Because there is no `substring`/`regex`, the **entire content inside the region** is highlighted with `bold`: the `result` declaration line, the addition line, and the print line. The line `System.out.println("completed");` lies outside the region and is not highlighted.

An unnamed `@end` closes the most recently opened unclosed region. In documents with multiple regions, using descriptive names makes verification easier.

### 5.3. Distinguishing Two Kinds of `region`

There are two common uses and they are not identical:

| Syntax | Role |
| --- | --- |
| `{@snippet file="Example.java" region="part"}` | **Selects which lines** from an external file are included in the rendered code block. |
| `// @highlight region="focus" substring="value"` … `// @end region="focus"` | **Selects the scope where highlighting applies** within the snippet content. |

Selecting a region on `{@snippet}` determines **which content is extracted**. Opening a region with `@highlight` determines **the formatting** of the corresponding portion of content. If you need both to extract part of a file and to highlight certain words, the two mechanisms can be combined; manage named markers carefully to avoid confusing scopes.

## 6. An External Snippet Example That Can Be Verified Separately

For real-world library examples, external snippet files are useful because they can be compiled separately while keeping API descriptions concise.

Suppose the directory structure is:

~~~text
HighlightDoc.java
snippet-files/
└── CounterExample.java
~~~

File `HighlightDoc.java`:

~~~java
/**
 * Demonstrates how to increment a counter:
 *
 * {@snippet file="CounterExample.java" region="increment"}
 */
public class HighlightDoc {
}
~~~

File `snippet-files/CounterExample.java`:

~~~java
public class CounterExample {
    public static int next(int input) {
        // @start region="increment"
        int current = input + 1; // @highlight substring="current" type="bold"
        return current;         // @highlight substring="current" type="bold"
        // @end region="increment"
    }
}
~~~

When generating documentation for `HighlightDoc`, the extracted **code text** is:

~~~java
int current = input + 1;
return current;
~~~

Both occurrences of `current` are highlighted with `bold` on their respective lines. The class/method declaration lines, the `@start`/`@end` marker pair, and the `@highlight` comments do not appear in the documentation code block.

In this example:

- `region="increment"` on `{@snippet}` selects the code section named `increment`.
- The two `@highlight` directives are independent, each marking **one line**.
- `CounterExample.java` preserves the complete class and method structure, making it suitable for standalone compilation with `javac`. The content extracted into Javadoc can be just a **code fragment**.

Do not judge correctness solely from the rendered view: with external snippets, you can validate the complete example file independently and then verify the extracted fragment and highlighting in HTML.

## 7. When the Trailing `:` Is Especially Useful

Some formats do not allow comments after data on the same line. For example, `.properties` files only support comments starting at the beginning of a line with `#`. For snippets with `lang="properties"`, place `:` at the end of the control comment line:

~~~java
/**
 * {@snippet lang="properties" :
 *     # @highlight substring="localhost" :
 *     service.host=localhost
 *     service.port=8080
 * }
 */
public class PropertiesHighlightDoc {
}
~~~

Text result in Javadoc:

~~~properties
service.host=localhost
service.port=8080
~~~

Only `localhost` on the `service.host` line is highlighted. The `:` shifts the markup comment's effect to the **next line**, matching `.properties` syntax. When inserting markup into snippets of other formats, use the comment syntax appropriate for that format; Java normally uses `//`.

`:` can be used on comments for other snippet markup tags as well; in this lesson specifically, it determines **which line gets highlighted** without altering the data line itself.

## 8. Common Mistakes and How to Fix Them

| Issue | Symptom or Cause | Resolution |
| --- | --- | --- |
| Writing `// @highlight` on its own line while forgetting `:`. | The line below does not receive the directive because by default a comment applies to its own line. | Place the comment at the end of the line to highlight, or append `:`. |
| Wanting to emphasize variable `count` but using `substring="c"`. | Many unrelated parts may be selected. | Pick a sufficiently specific string or use `regex`. |
| Wanting to match standalone `id` but using `substring="id"`. | Can also match `id` inside longer names. | Use a regex with appropriate boundaries, then inspect the output. |
| Writing `regex='error+'` to match both `error` and `errors`. | `+` only repeats the preceding `r`; it does not express an optional `s` suffix. | Use an appropriate pattern such as `errors?`. |
| Using `region` without closing `@end`. | The region lacks a valid closing pair; Javadoc may report an error. | Close the region immediately after the last target line. |
| Using `@start region="x"` thinking the whole region is highlighted by default. | `@start` only marks a region; by itself it does not request highlighting. | Add `@highlight` with the desired scope and attributes. |
| Using `@highlight` expecting variable `count` to take a different value. | `@highlight` only changes presentation in documentation. | To change runtime behavior, edit the Java code; to change displayed text in a snippet, see `@replace`. |
| Choosing an invalid `type`. | `javadoc` may report a markup error. | Use only `bold`, `italic`, or `highlighted`. |
| Reading source code and assuming visual highlighting is already right. | Regexes, regions, or stylesheets may behave differently than expected. | Generate Javadoc and inspect the actual page. |

Regarding documentation quality: highlight only the points needed to convey your message. If every line is emphasized, readers struggle to tell which operations matter; for long snippets, consider narrowing the region and using specific `substring`/`regex` selectors.

## 9. Hands-On Verification with `javadoc`

Create `HighlightDoc.java` with the following code:

~~~java
/**
 * Example demonstrating how to select text to emphasize.
 *
 * {@snippet :
 *     int retryCount = 3; // @highlight substring="retryCount" type="bold"
 *     int delayMs = 100;   // @highlight
 *     System.out.println(retryCount);
 * }
 */
public class HighlightDoc {
}
~~~

In a terminal in the directory containing the file, run:

~~~bash
javadoc -d docs HighlightDoc.java
~~~

Then open `docs/HighlightDoc.html`. Verify three things:

1. The `int retryCount = 3;` line remains verbatim, and `retryCount` is emphasized with `bold`.
2. The `int delayMs = 100;` line is highlighted across the whole line.
3. The `System.out.println(retryCount);` line is not highlighted because the two markup tags above affect only their own lines.

Also verify that the code block on the HTML page no longer contains `// @highlight ...` comments. This is **direct proof** that markup comments only direct presentation.

To test the external snippet from Section 6, arrange the two files in the structure shown and generate:

~~~bash
javadoc -d docs HighlightDoc.java
~~~

In that directory, replace `HighlightDoc.java` with the **external** version from Section 6 before running, to avoid duplicate class declarations. To verify that the example file compiles on its own, you can run:

~~~bash
javac snippet-files/CounterExample.java
~~~

Generating Javadoc and compiling Java serve **two independent checks**: the documentation must display the right emphasized parts, while the example source should be valid if designed as a complete Java file.

## 10. Self-Check Questions

### Question 1 — Which Line Is Emphasized?

~~~java
int retries = 2; // @highlight
int delay = 100;
~~~

**Answer:** Only the line `int retries = 2;` is highlighted in full; the `delay` line has no directive so it is not highlighted.

### Question 2 — How Many Locations Are Emphasized?

~~~java
String codeText = "code=" + code; // @highlight substring="code"
~~~

**Answer:** There are three occurrences of the string `code` on this line: in `codeText`, inside `"code="`, and in the variable `code`. All three are marked; `substring` does not distinguish variable names from string literals semantically.

### Question 3 — How Does a Named Region Work?

~~~java
// @highlight region="calc" regex='value[0-9]+' :
int value1 = 1;
int value2 = 2;
// @end region="calc"
int value3 = 3;
~~~

**Answer:** `value1` and `value2` are highlighted. The final line containing `value3` lies outside region `calc` so it is unaffected. The opening and closing markers are excluded from the rendered code block.

### Question 4 — What Is the Difference Between `@highlight` and `@replace`?

**Answer:** `@highlight` emphasizes text while preserving the displayed character content. `@replace` substitutes part of the text in the **rendered output** of the snippet. Neither modifies the Java source file itself.

## Summary

- `@highlight` is a **Javadoc snippet markup tag**, introduced in Java 18 and still supported in modern JDKs.
- Without `substring`/`regex`, it emphasizes the **entire line**; with `substring`, it emphasizes literal strings; with `regex`, it emphasizes pattern matches.
- `type` selects the emphasis style: `bold`, `italic`, `highlighted`.
- The default scope is **one line**. `region` combined with `@end` allows highlighting **multiple lines**; `:` shifts the directive to the next line.
- Inspect the HTML documentation generated by `javadoc`, because source code only holds directives and does not visually render the emphasis style.

## Official References

- [Oracle — JavaDoc Documentation Comment Specification, JDK 26, section Snippet/Highlighting](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html#snippet): syntax and scope of `@highlight`, `substring`, `regex`, `region`, and `type`.
- [Oracle — JavaDoc Guide: Snippets, JDK 26](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): inline/external examples, comment handling, `:`, and regions.
- [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): origin of `{@snippet}` in Java 18.
