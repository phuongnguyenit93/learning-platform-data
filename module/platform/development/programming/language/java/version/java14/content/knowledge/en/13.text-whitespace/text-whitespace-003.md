# Determining Common White Space Stripped in Java Text Blocks

A **text block** is a way of writing multiline strings in Java using the `"""` delimiter pair. When using a text block in indented source code, Java does not preserve all white space visible in the editor: the compiler automatically removes **incidental white space** (white space introduced for source-code alignment) while preserving **essential white space** (intentional indentation inside the text). Understanding exactly how the **common white space to strip** is found is crucial when storing HTML, JSON, SQL, message templates, or code snippets as strings.

For example, two HTML lines may be indented by 12 and 16 characters in a Java file, yet the actual string value has relative indentations of **0 and 4**. When the closing `"""` delimiter is shifted left or right, the number of characters stripped can also change.

Text blocks were standardized as an official feature in **Java 15** (JEP 378) and remain in use in Java 17+ and modern versions. This lesson focuses on semantics that still apply today; examples run on Java 17 or later without using preview syntax.

## 1. Understanding Text Blocks Before Computing Indentation

Basic syntax:

~~~java
String html = """
        <section>
            <p>Hello</p>
        </section>
        """;
~~~

In a Java program, the opening `"""` must be followed by a line terminator; you cannot write the entire text block content on the same line as the opening delimiter. The closing `"""` can be placed on its own line or immediately after the last character of the content line.

Key distinctions:

- **White space in source code:** space and tab characters preceding the lines of a text block in the `.java` file.
- **Common white space stripped:** the minimum number of leading characters determined by the algorithm to be *incidental*.
- **White space preserved:** the remaining indentation beyond the common margin; it represents the relative structure of the text.
- **Trailing white space:** spaces/tabs after content characters before a line break; usually removed as incidental white space.
- **Newline characters:** multiline text blocks usually contain `\n` characters; if the closing delimiter is on its own line, the string usually ends with a final `\n`.

The equivalent result of the example above is the string:

~~~java
"<section>\n    <p>Hello</p>\n</section>\n"
~~~

This is an **illustrative string expression**, not a standalone program. After processing, the opening and closing `<section>` lines have no indentation left, whereas the `<p>` line keeps **4 spaces** before it.

## 2. The Standard Rule: Taking the Minimum Indentation Across Eligible Lines

Java's processing pipeline is described in the Java Language Specification (JLS §3.10.6) in the following order:

1. **Normalize line terminators:** CRLF and CR line endings in the content are normalized to LF (`\n`).
2. **Remove incidental white space:** semantics equivalent to `String.stripIndent()` are applied to the normalized content.
3. **Interpret escape sequences:** only in the final step are escapes such as `\s`, `\040`, `\n`, or the line-continuation symbol processed.

To **determine the common indentation**, you can trace the algorithm through these steps:

1. Split the content into individual lines.
2. For **every non-blank line**, count the consecutive white space characters from the start of the line up to the first non-white-space character.
3. **The last line of the content** is also considered even if it consists solely of white space. When the closing `"""` is on its own line, the spaces preceding it form such a last line and **can determine the common indentation**.
4. Take the **minimum value** among the counts from steps 2–3: that is the **common indent**.
5. Remove up to that common-indent count of characters from the start of each non-blank line, and strip white space at the end of each line.
6. Lines containing only white space are turned into empty lines; the structure of newline counts is preserved.

**Practical definition:**

~~~text
commonIndent = min(
    number of leading white space characters of every non-blank line,
    number of leading white space characters of the last line (if the last line is blank)
)
~~~

This formula is a **conceptual description**, not a directly executable Java expression. If the closing delimiter is on its own line, you cannot ignore the indentation of the line containing the closing delimiter: that is the cause of many cases where "a text block unexpectedly keeps extra spaces."

### Worked Calculation Example

Suppose the source lines have the following counts of leading spaces:

| Component of the text block | Leading spaces in source code |
|---|---:|
| `<main>` | 12 |
| `<p>Hello</p>` | 16 |
| `</main>` | 12 |
| Closing `"""` on its own line | 12 |

The common margin is `min(12, 16, 12, 12) = 12`. After removing 12 spaces:

| Resulting line | Remaining spaces |
|---|---:|
| `<main>` | 0 |
| `<p>Hello</p>` | 4 |
| `</main>` | 0 |

When analyzing a text block, always note two numbers: **the number of leading characters in the source code** and **the number of characters remaining in the actual String**. Do not judge solely by editor appearance, because tabs and spaces can be rendered at different widths.

## 3. How Does the Closing Delimiter Determine the Left Margin?

### 3.1. Closing delimiter aligned with the least-indented line

~~~java
String text = """
        red
          blue
        """;
~~~

The minimum indentation is the indentation of `red` and the closing delimiter. Equivalent result:

~~~java
"red\n  blue\n"
~~~

`red` starts at column 0 of the **string**, while `blue` retains 2 spaces. This is the most common layout.

### 3.2. Closing delimiter shifted left: preserving extra spaces in the string

~~~java
String text = """
            red
              blue
        """;
~~~

In this example, the `red` line is indented **4 spaces more** than the closing delimiter, and `blue` is indented **6 spaces more**. Because the last line containing the closing delimiter has the smallest indentation, Java removes only the number of spaces corresponding to the closing delimiter. Result:

~~~java
"    red\n      blue\n"
~~~

**Why is this useful?** You can preserve an intentional amount of indentation, for instance if you want a JSON/HTML string to retain leading spaces when printed. Keeping the closing delimiter at a lower indentation than the content is a clear way to specify the left margin to preserve.

### 3.3. Closing delimiter at the start of the source line: no leading indentation stripped

The following diagram uses `·` to represent **one space**; the dots **do not appear in real Java source**:

~~~text
String text = """
········red
··········blue
""";
~~~

The closing delimiter is at column 0, so the common indent is 0: the spaces before `red` and `blue` will **be preserved**. This is an explicit way to preserve all indentation, though it often makes source code less tidy; use it only when the string requirement genuinely demands those exact spaces.

### 3.4. Closing delimiter indented deeper than the content

~~~java
String text = """
        red
          blue
            """;
~~~

The `red` line has fewer spaces than the line containing the closing delimiter. The common margin is still determined by `red`; the result remains:

~~~java
"red\n  blue\n"
~~~

The closing delimiter cannot force the algorithm to remove more white space than the minimum indentation of the non-blank content lines.

### 3.5. Closing delimiter immediately after the last content

~~~java
String text = """
        red
          blue""";
~~~

Equivalent result:

~~~java
"red\n  blue"
~~~

In this case there is **no trailing `\n` character** because there is no line break between `blue` and the closing delimiter. There is no longer a separate closing-delimiter line to pull the common margin down; the minimum is determined from the non-blank content lines. If you want to preserve a left margin while omitting the trailing newline, consider another string design or explicit `String.indent(...)`/string operations rather than guessing the effect of the closing delimiter.

**Remember:** Changing the position of the closing `"""` changes **the string data**, not just the formatting of the Java file.

## 4. How Do Blank Lines Affect Indentation?

A blank line in the **middle** of a text block should not be treated as a content line with indentation 0 and therefore force the common indent to 0. The incidental white space stripping algorithm **ignores ordinary blank lines when choosing the minimum indentation**; lines containing only white space become empty lines in the result.

Example:

~~~java
String text = """
        red

          blue
        """;
~~~

Equivalent result:

~~~java
"red\n\n  blue\n"
~~~

In sequence: the `red` line, an empty line, the `blue` line indented by 2 spaces, and then the trailing newline. The blank line in the middle **does not disable common-indent removal**.

If there is a line containing only spaces/tabs in the middle of the content, that line is also normalized to an empty line when stripping incidental white space. However, **a dedicated final line for the closing delimiter** is counted when computing the common indentation even if it consists solely of white space; this is a special case to distinguish.

### Computing Manually with a Table

| Line | Leading spaces | Participates in finding min? |
|---|---:|---|
| Line 1 containing `red` | 8 | Yes |
| Line 2 blank in the middle | 0 | No |
| Line 3 containing `blue` | 10 | Yes |
| Final line before `"""` | 8 | Yes |
| **Common indent** | **8** | Minimum value among participating lines |

After stripping the margin, `red` has 0 spaces before its content, `blue` keeps 2 spaces, and the blank line remains empty.

## 5. Trailing White Space and Escape Processing Order

Spaces or tabs **after a line's content** are normally treated as *incidental trailing white space* and deleted. This is intentional: many editors automatically delete trailing spaces, and text blocks should not silently depend on them.

If the data needs **actual trailing spaces**, use escapes that are interpreted after the white-space stripping algorithm runs:

~~~java
String text = """
        red\s
        blue\040
        """;
~~~

- `\s` is the escape representing a space.
- `\040` is the octal escape corresponding to a space.
- Both escapes **are interpreted after** incidental white space removal, so the spaces created by these escapes are not stripped in that step.

Equivalent result:

~~~java
"red \nblue \n"
~~~

The string above has **one space before each `\n`**. If you only type physical spaces at the end of lines in the source text block, they will generally be removed.

### Three Phases in Exact Order

~~~text
(1) Normalize line endings to LF
         ↓
(2) strip incidental indentation and trailing white space
         ↓
(3) Interpret escape sequences (\s, \040, \n, \t, ...)
         ↓
    Final String value
~~~

Avoid confusing `\s` with `\u0020`. Unicode escapes are processed very early while reading source code; `\u0020` can become a physical space before the incidental white space removal step runs, so it is **not** an equivalent solution to `\s` for preserving trailing white space.

As for joining lines with a single backslash immediately before a line terminator, the line-continuation escape is processed in the final step to intentionally suppress a newline character. This is a different mechanism from indentation calculation; do not use it as a trick for computing common indent.

## 6. Runnable Java 17+ Example: Seeing Every Remaining Space

To avoid having the terminal interface hide spaces and newline characters, the program below renders:

- Each **space** as the `·` symbol.
- Each **line feed** as the two visible characters `\n`.
- Tabs are not used in the sample literals so character counts stay stable and easy to inspect.

Create **`TextBlockWhitespaceDemo.java`**:

~~~java
public class TextBlockWhitespaceDemo {

    private static String visible(String value) {
        return value.replace(" ", "·")
                .replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String aligned = """
                <main>
                    <p>Hello</p>
                </main>
                """;

        String preserved = """
                    red
                      blue
                """;

        String inlineClose = """
                red
                  blue""";

        String withBlank = """
                red

                  blue
                """;

        String trailing = """
                red\s
                blue\040
                """;

        System.out.println("aligned=" + visible(aligned));
        System.out.println("preserved=" + visible(preserved));
        System.out.println("inline=" + visible(inlineClose));
        System.out.println("blank=" + visible(withBlank));
        System.out.println("trailing=" + visible(trailing));

        String expected = "<main>\n    <p>Hello</p>\n</main>\n";
        System.out.println("matches=" + aligned.equals(expected));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 TextBlockWhitespaceDemo.java
java TextBlockWhitespaceDemo
~~~

**Exact standard output:** the `\n` sequences below are **two printed characters**, not actual newline characters.

~~~text
aligned=<main>\n····<p>Hello</p>\n</main>\n
preserved=····red\n······blue\n
inline=red\n··blue
blank=red\n\n··blue\n
trailing=red·\nblue·\n
matches=true
~~~

### How to Verify

1. **`aligned`:** the three non-blank lines and the line containing the closing delimiter share the same minimum indentation; the `<p>` line has 4 extra relative spaces. The value ends with LF because the closing delimiter is on its own line.
2. **`preserved`:** the two content lines sit **farther right** than the closing delimiter by 4 and 6 spaces; those spaces remain in the result.
3. **`inlineClose`:** the closing delimiter immediately follows `blue`; therefore the string has no trailing `\n`. The `blue` line is still indented 2 spaces deeper than `red`.
4. **`withBlank`:** the blank line between `red` and `blue` does not create a 0 indent for the min calculation. The blank line is still represented by two consecutive `\n`s.
5. **`trailing`:** after stripping physical white space, `\s` and `\040` produce a space at the end of each line; `visible` displays them as `·`.
6. **`matches=true`:** direct comparison with an ordinary string containing `\n` confirms the exact value of the `aligned` text block.

Use the `visible` helper when writing unit tests to understand the actual string, instead of merely printing the String to the console and guessing white space by eye.

## 7. Spaces Differ from Tabs and the Pitfall of Inconsistent Indentation

A tab (`\t` when represented as an escape) can look like 2, 4, or 8 columns in an editor depending on configuration. However, the incidental white space algorithm treats **each leading white space character as one unit**; a tab is not converted to "4 spaces" or "8 spaces" based on editor display width.

Illustrative example, where `·` is a space and `⇥` is a tab, **not real Java code**:

~~~text
········alpha       (8 leading spaces)
⇥⇥⇥⇥beta          (4 leading tabs)
········gamma       (8 leading spaces)
~~~

If these lines appear together in a text block and there is no closing-delimiter line with a smaller indent, the minimum by **character count** can be `4` from the line with 4 tabs. When 4 leading characters are stripped from each line, the space-indented lines still have 4 spaces left, while the tab-indented line has none. The visual alignment can shift unexpectedly.

To avoid confusion:

1. Use a consistent indentation convention inside text blocks, preferring **spaces** if the team needs predictable layout output.
2. Do not calculate the common indent using **visual column width**.
3. Enable compiler warnings when helpful:

~~~bash
javac --release 17 -Xlint:text-blocks TextBlockWhitespaceDemo.java
~~~

The `-Xlint:text-blocks` option helps detect issues such as inconsistent white space indentation across white space characters or physical trailing white space at risk of removal. Not every confusing alignment triggers a warning; unit tests comparing actual strings remain essential.

## 8. When Should You Use String.stripIndent() and String.indent()?

- **Compile-time margin stripping:** text blocks process incidental white space as part of literal semantics; there is **no need** to call `stripIndent()` manually.
- **Runtime margin stripping:** `String.stripIndent()` is a Java method for processing text already in `String` form (from files, user input, dynamic sources, etc.). Its behavior can differ depending on whether the string **already** ends with a line terminator, so do not assume "calling it one more time always matches the compiler."
- **Adding or adjusting indentation:** `String.indent(int)` can be used when the application wants to explicitly manipulate the indentation level of a `String`. For example, configuring indentation at runtime instead of trying to control it via the closing delimiter's position in source code.

Example:

~~~java
String text = """
        red
          blue
        """;
String shifted = text.indent(2);
~~~

This is an illustrative snippet inside a method or class. `text` has already had incidental white space stripped by the compiler; `indent(2)` adds 2 leading spaces to each line in the resulting `String`. Only use `indent` if the added margin is **part of the desired data**, not to mask misunderstandings about the common indent.

### Should Every Multiline String Be Written as a Text Block?

Not necessarily. Text blocks are ideal when multiline structure and relative indentation matter. Single-line strings, small data values, or content requiring exact character-by-character control via escapes are sometimes easier to read as ordinary string literals. What matters is that maintainers understand the **final String value**, rather than merely looking at pretty Java source.

## 9. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Computing the common margin from the shortest line by content character count | Wrong count; the algorithm inspects **leading white space**, not text length | Count leading spaces/tabs at the start of lines |
| Ignoring the indent of a closing delimiter on its own line | Can strip too much white space and mispredict output | Include the final line before the closing `"""` |
| Assuming a blank line inside a text block has indent 0, preventing stripping | Predicted result is misaligned | Ordinary blank lines do not participate in finding the min |
| Shifting the closing delimiter left just to make Java formatting look nicer | Can increase the number of spaces preserved in the `String` | Treat the closing delimiter's position as a content decision |
| Putting the closing delimiter right after content while still assuming a trailing LF | Wrong trailing newline in the string | Distinguish a closing delimiter on its own line from an inline closing delimiter |
| Keeping physical spaces at line ends to build output | Those spaces are usually deleted | Use `\s`, `\040`, or an equivalent explicit solution |
| Using `\u0020` to try to preserve trailing spaces | Unicode escapes are processed early, so spaces can still be stripped | Use ordinary escapes interpreted after margin stripping |
| Mixing tabs and spaces and counting by visual columns | The compiler counts white space characters, not tab stops | Standardize indentation or test explicitly |
| Calling `stripIndent()` unconditionally on an already processed text block | Can introduce unintended changes on other text | Apply only when you genuinely want to transform a runtime `String` |
| Using historical Java 14 preview flags for new code | Unnecessary and version-fragile | Use Java 17+ where text blocks have been standard since Java 15 |

## 10. Checklist for Reviewing Text Blocks in Code Review

For a text block that must match exact output:

1. **Check syntax:** does the opening `"""` have an immediate line break after it? Is the closing delimiter on its own line or inline?
2. **Count real indent:** count leading white space characters, not the width rendered by the editor.
3. **Find common indent:** take the min of non-blank lines and the final line (when applicable).
4. **Compute preserved part:** subtract the common indent from each line's indent; the least-indented content lines will start at column 0 of the `String`.
5. **Check blank lines:** ensure the number of empty lines and required LFs are not miscounted.
6. **Check line ends:** check whether physical spaces/tabs are stripped and which escapes produce real white space afterward.
7. **Verify transformation order:** line ending normalization → strip incidental white space → translate escapes.
8. **Compare strings:** use `equals` or unit tests that make white space visible, especially for JSON, HTML, SQL, Markdown, or snapshot messages.
9. **Check editor/formatter:** moving the closing delimiter alone, converting tabs to spaces, or re-aligning individual lines can change the string value.
10. **Lock in formatting policy:** code formatters should preserve the relative alignment between content and closing delimiter when `String` data must be preserved.

### Quick Quantitative Checklist

| Question | What to Answer |
|---|---|
| What is the lowest indent among non-blank lines? | e.g., 8 characters |
| How many indent characters does the final line with the closing delimiter have? | e.g., 4 characters |
| What is the **common indent**? | `min(8, 4) = 4` |
| How much remains on a content line indented by 8? | `8 - 4 = 4` |
| How much remains on a content line indented by 12? | `12 - 4 = 8` |
| Is there a trailing LF in the string? | Yes, if the closing delimiter is on its own line after a line terminator |
| Is there trailing white space to preserve? | If yes, use an appropriate escape/approach |

## 11. Self-Check

**Question 1.** A text block has content lines indented by 10, 14, and 10 spaces respectively. The closing-delimiter line on its own line is indented by 8 spaces. What is the common margin?

**Answer:** `8` spaces. After processing, the content lines retain 2, 6, and 2 spaces respectively.

**Question 2.** Two content lines have indents of 6 and 10 spaces; the closing delimiter on its own line is indented by 12 spaces. What is the common margin?

**Answer:** `6` spaces because a content line is less indented than the closing delimiter. The two lines retain 0 and 4 spaces after processing.

**Question 3.** An empty line sits between two content lines indented by 8 and 12 spaces. The closing delimiter is indented by 8. Does the empty line make the common indent 0?

**Answer:** No. Empty lines do not participate in the ordinary min selection; the common margin is 8. The second line retains 4 spaces.

**Question 4.** Given `String s = """` followed by a newline and a final content line `blue""";`, is a trailing LF automatically appended to the string?

**Answer:** No. Because the closing delimiter sits **immediately after `blue`**, there is no trailing newline character before it.

**Question 5.** A line in a text block contains a physical space character after the word `red`, followed by a newline. Is this space guaranteed to be preserved?

**Answer:** No. Incidental trailing white space is normally removed. If a real trailing space is needed, use `\s` or `\040` in the text block source.

**Question 6.** How many white space units does one tab at the start of a line count as in the min calculation, if the editor displays tabs as 8 columns wide?

**Answer:** **One white space character**, not 8. Visual display can differ across editors, but the compiler rule is not based on tab stops.

**Question 7.** Why does `\s` preserve a trailing space while `\u0020` is unreliable for this purpose?

**Answer:** `\s` is an escape interpreted **after** incidental white space stripping; Unicode escapes such as `\u0020` are processed early into a source space and can be removed during margin stripping.

**Question 8.** A Java text block snippet has its entire source shifted, including both content and closing delimiter, each increased by 4 spaces. Does the String value necessarily change?

**Answer:** Not necessarily. If all relevant indentation levels increase uniformly and content characters/line endings do not change, the common indent usually increases correspondingly so relative indentation is preserved. However, if **only** the content or **only** the closing delimiter shifts, the result may differ; recalculate to be sure.

## 12. References

- [Java Language Specification 17, §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6): three-phase content processing, line normalization order, incidental white space stripping, and escape decoding.
- [Oracle Java 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): closing delimiter placement, indentation handling, final newlines, tabs, trailing white space, and escapes.
- [Java SE 17 API — String.stripIndent()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#stripIndent()): rules for counting min indentation, blank lines, and white space stripping.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standard text block feature since Java 15.

**Key takeaway:** **The common indentation stripped equals the minimum across non-blank content lines and the final line containing the closing delimiter when it stands on its own line.** The closing delimiter affects margin calculation; ordinary blank lines do not pull the common margin down to 0; physical trailing white space is normally stripped; escapes are processed last. When exact output matters, calculate by character count and verify the actual `String`.