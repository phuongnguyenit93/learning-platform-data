# Handling Indentation and Incidental Whitespace for Clean Code Display

## 1. Objectives

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature remains supported in modern JDKs, helping present structured code examples in API documentation. When using an inline snippet, code can end up indented too deeply, lose necessary indentation, or look different from how it appears in the source file.

Javadoc processes an inline snippet body using rules equivalent to `String.stripIndent()`. Understanding this rule helps preserve Java block structure, control displayed indentation, and avoid relying on invisible trailing spaces.

After this lesson, you will be able to:

- Identify the exact content extracted from an inline snippet.
- Explain how minimum indentation is calculated.
- Control displayed left margin using the position of the final `}`.
- Recognize the impact of blank lines, trailing whitespace, tabs, and leading asterisks.
- Choose clear ways to present whitespace when whitespace is a meaningful part of data.

## 2. What Counts as Snippet Content?

For an inline snippet, content is taken from the **first newline after the colon** up to the right curly brace closing the tag.

~~~java
/**
 * Example:
 *
 * {@snippet :
 *     int quantity = 3;
 *     int total = quantity * 5;
 *     System.out.println(total);
 * }
 */
~~~

Javadoc strips incidental indentation from the content according to the rules of `String.stripIndent()`. The indentation of the tag-opening line does not automatically dictate the margin of the displayed code.

The final `}` also has an **indentation position**. Whitespace preceding this brace forms the last line of the content and can participate in determining how much indentation is stripped. Therefore, moving the tag's closing brace can change how the code looks on the documentation page.

## 3. The stripIndent Rule

`String.stripIndent()` removes common indentation from a multi-line block of text. Javadoc applies the same processing to inline snippet content.

You can understand the process in four steps:

1. For each non-blank line, count the number of leading whitespace characters.
2. Find the smallest count among those indentation levels. The last line is also counted even if it is a blank line containing only whitespace.
3. Strip that minimum number of whitespace characters from the start of every non-blank line; also strip trailing whitespace from non-blank lines.
4. Blank lines become empty lines; lines are joined with LF newline characters.

The symbol `·` below represents a single space. The dots are only for illustration, not characters in source code.

~~~text
····int count = 2;
····if (count > 0) {
········System.out.println(count);
····}
····
~~~

The minimum indentation of the content lines is four spaces. The last line also has four spaces, so the common indentation stripped is four. Result:

~~~text
int count = 2;
if (count > 0) {
    System.out.println(count);
}
~~~

Relative indentation inside the block is preserved. Javadoc removes the shared margin, without flattening code structure.

### Blank Lines

Blank lines in the middle of a snippet become empty lines after processing. However, a **blank final line** plays a special role: the amount of whitespace before the tag's closing brace can affect the minimum indentation calculated.

Thus, intermediate blank lines do not preserve alignment spaces, while the position of the final `}` can change how much margin is stripped.

## 4. Controlling Margin with the Final Closing Brace

Suppose code lines are indented three spaces relative to the tag opener. If the tag closing brace is in the first column:

~~~java
{@snippet :
   int value = 10;
   int doubled = value * 2;
   System.out.println(doubled);
}
~~~

The last line has zero indentation. The common indentation may stay at 0, so the displayed code still retains three leading spaces on every line.

If you move the final `}` to align with the code lines:

~~~java
{@snippet :
   int value = 10;
   int doubled = value * 2;
   System.out.println(doubled);
   }
~~~

The blank final line now has three spaces. The common indentation is three, so Javadoc strips three leading spaces from the code lines. The result starts flush left:

~~~text
int value = 10;
int doubled = value * 2;
System.out.println(doubled);
~~~

| Position of Final Closing Brace | Typical Result |
| --- | --- |
| In the first column | Retains the existing indentation of the snippet code. |
| Aligned with the least-indented code line | Strips the common margin; code starts flush left. |
| Indented deeper than the code's minimum margin | Strips no more than the minimum indentation of the non-blank lines. |

Align the closing brace according to your desired output and inspect the generated HTML. Formatters or editors changing the indentation of `}` can alter how the snippet displays even though the Java statements remain unchanged.

## 5. Whitespace After the Asterisk of a Javadoc Comment

In traditional documentation comments, lines typically look like:

~~~java
/**
 * API description.
 *
 * {@snippet :
 *     int value = 10;
 *     System.out.println(value);
 *     }
 */
~~~

Javadoc strips the leading line decoration consisting of whitespace before the asterisk and the leading `*` itself. **Whitespace after the asterisk is not automatically deleted**; it remains in the processed comment text. Then, inline snippet content undergoes `stripIndent()` processing.

For instance, a line like ` *     int value = 10;` has one space after the comment asterisk, followed by the indentation the author intentionally added for the code. This shared whitespace can be stripped when Javadoc computes the minimum indentation.

To avoid confusion:

- Keep one standard space after the comment asterisk so the source stays readable.
- Use consistent additional spaces to indent the code.
- Place the tag closing brace at the position reflecting the margin you want to keep.
- Inspect the actual code on the HTML page, not only in the source editor.

## 6. Tabs and Spaces

`stripIndent()` counts whitespace by **character count**, not by visual display width in an editor. A tab character counts as one whitespace character, just like a single space. It does not automatically expand tabs into four or eight spaces before counting.

Illustrative example:

~~~text
····String first = "A";
⇥String second = "B";
········System.out.println(first + second);
~~~

Where `·` denotes a space and `⇥` denotes a single tab character.

An editor may display a tab as wide as several spaces, but the algorithm does not count visual columns. When mixing tabs and spaces, the minimum indentation can differ from what the human eye expects, producing misaligned lines.

**Recommendation:** use spaces consistently inside snippet content, especially with nested Java blocks. If a project uses tabs in source files, inspect the HTML after Javadoc generates the documentation.

## 7. Trailing Whitespace

`stripIndent()` removes trailing whitespace from non-blank lines. Blank lines are replaced with empty strings. Therefore, trailing whitespace in an inline snippet is not a reliable way to represent meaningful data.

`·` represents a space:

~~~text
String label = "ready";··
String state = "open";
····
System.out.println(label);
~~~

After processing, the trailing spaces on the first line and the whitespace-only blank line are no longer preserved as visible data. If an example needs to show a value with trailing whitespace, express it explicitly in code:

~~~java
String label = "ready ";
System.out.println("[" + label + "]");
~~~

For configuration or text data where trailing whitespace on a line is significant, place the content in a suitable external file and verify the resulting HTML. If the goal is to teach about whitespace, visible markers like `·` or `<space>` are clearer than invisible spaces at the end of a line.

## 8. Complete Example

Suppose an API normalizes status names and returns an uppercase string. The documentation wants to show an example with a check block:

~~~java
package example;

/** Normalizes status names. */
public final class StatusNames {
    private StatusNames() {
    }

    /**
     * Converts a status name to uppercase.
     *
     * <p>Example:
     *
     * {@snippet id="normalize-status" lang="java" :
     * String result = StatusNames.normalize(" ready ");
     * if (!"READY".equals(result)) {
     *     throw new AssertionError(result);
     * }
     *     }
     *
     * @param value status name; must not be null or blank
     * @return trimmed status name converted to uppercase
     * @throws IllegalArgumentException if value is null or blank
     */
    public static String normalize(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value must not be blank");
        }
        return value.strip().toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

The snippet closing brace is placed deeper than the margin of the statements so that the blank final line allows stripping the common indentation. Relative indentation inside the `if` block is preserved.

The prose description and `@param`, `@return`, and `@throws` tags still define the API contract. The snippet merely illustrates how to call and check the result. Javadoc **does not compile or run inline snippets**; if an example shows an expected result, test it separately on the project's JDK.

Documentation can be generated with JDK 18 or later:

~~~sh
javadoc -encoding UTF-8 -d build/docs src/main/java/example/StatusNames.java
~~~

After running, open the `StatusNames` documentation page and check:

- Does the code start at the left margin as intended?
- Are the statements inside the `if` block still indented?
- Are there any unwanted blank lines or trailing spaces?
- Does the snippet copy button copy the exact expected code?

If the output is not right, adjust the final `}` or standardize spaces/tabs and re-run Javadoc.

## 9. Whitespace Handling Workflow

1. **Identify snippet boundaries:** find the opening colon and the closing `}` brace.
2. **Check the enclosing comment:** identify leading asterisks and any whitespace remaining after them.
3. **Use spaces consistently:** avoid mixing tabs and spaces within the same block.
4. **Find the least-indented line:** this determines the base common margin stripped.
5. **Check the last line:** whitespace before the final `}` can affect the minimum indentation.
6. **Remove unnecessary trailing whitespace:** do not use end-of-line spaces to convey data.
7. **Generate Javadoc:** inspect the actual HTML and check both layout and copied text.
8. **Test the example:** compile/run the code or put an external snippet under unit tests if behavior needs verification.

### Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Code stays indented despite alignment. | Final `}` is in the first column, making common indentation 0. | Move the closing brace to the indentation level you want stripped. |
| Code is pushed all the way to the left margin. | The last line or least-indented lines caused more stripping than intended. | Inspect all lines, especially the final closing brace. |
| Nested blocks are misaligned. | Lines mix tabs and spaces inconsistently. | Normalize to spaces and regenerate Javadoc. |
| Blank lines lose whitespace. | Blank lines are turned into empty lines by `stripIndent`. | Use visible markers if whitespace is data to explain. |
| Trailing whitespace disappears. | `stripIndent` strips trailing whitespace from non-blank lines. | Express whitespace explicitly with literals or escapes. |
| Editing comment asterisks shifts snippet indentation. | Whitespace after the asterisk remains part of content before `stripIndent`. | Keep comment formatting consistent and inspect HTML. |

## 10. Hands-On Practice

### Exercise 1: Predict the Output

Given the snippet:

~~~text
{@snippet :
····String name = "Java";
····if (!name.isEmpty()) {
········System.out.println(name);
····}
}
~~~

Where `·` is a space. Predict how many leading spaces remain on each line after processing. Explain the role of the last line having indentation 0.

### Exercise 2: Adjust the Closing Brace

Move the final `}` to align at four spaces matching the first code line. Predict the output after `stripIndent`, then open the Javadoc HTML to confirm.

### Exercise 3: Spot Tabs vs. Spaces

Line one has four spaces; line two has one tab. Since the algorithm counts every whitespace character as one, what is the minimum indentation of the two lines? Why might an editor lead you to expect a different result?

### Exercise 4: Trailing Whitespace

Write a snippet displaying a string with one trailing space using the literal `"ready "`. Compare that with placing a physical space at the end of a source line. Explain why the first approach is clearer and more reliable.

**Self-check:** can explain `stripIndent`; identify the role of the final closing brace; distinguish whitespace after comment asterisks from decorative asterisks; avoid mixing tabs/spaces; avoid relying on trailing whitespace to convey data; verified Javadoc HTML.

## 11. Key Takeaways

- **Inline snippets follow rules equivalent to `String.stripIndent()`.** Common indentation is stripped, trailing whitespace is removed, and blank lines become empty.
- **The final closing brace participates in controlling margins.** Whitespace before it can determine the minimum indentation removed.
- **A tab counts as one whitespace character**, not expanded by editor column width; mixing tabs and spaces easily produces unexpected alignment.
- **Whitespace after the asterisk of a traditional comment is preserved** before applying `stripIndent` rules to the snippet.
- **Inspecting generated HTML is essential.** How code looks in a source editor does not always match the processed snippet content.

## Official References

- [Oracle – JDK 26 Javadoc Snippets Guide, Indentation section](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – Java SE 26 String.stripIndent() API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#stripIndent()).
- [Oracle – JDK 26 Documentation Comment Specification, Traditional Documentation Comments and snippet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
