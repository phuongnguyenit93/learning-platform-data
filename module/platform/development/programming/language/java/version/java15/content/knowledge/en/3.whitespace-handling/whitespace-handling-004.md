# Blank Lines, Final Line, and Left Margin in Java Text Blocks

## 1. Three Issues to Distinguish

Since Java 15, **text blocks** are Java's official syntax for writing multi-line `String` values using `"""` delimiters. This feature remains in active use in modern Java (Java 17 and later). When reading a text block, you need to distinguish:

1. **Blank lines**: lines with no content characters between lines of text. Blank lines introduce extra newline characters into the string value, even though spaces/tabs sitting alone on a blank line are normally stripped.
2. **Final line**: the position of the closing `"""` determines whether a trailing `\n` newline character is kept at the end of the string. Placing the closing delimiter on its own line typically preserves the `\n` of the preceding content line.
3. **Left margin**: Java strips common *incidental indentation*. When placed on its own line, the line containing the closing delimiter also affects how much indentation is stripped.

**Crucial distinction:** The line terminator **immediately after the opening `"""`** is syntactically required, yet **does not become a leading `\n` in the string**. Only actual blank lines *following* it can produce a leading `\n`.

## 2. In What Order Does Java Process Whitespace in a Text Block?

When compiling a text block, Java defines the content as running from **after the opening delimiter's line terminator** up to **immediately before the closing triple double quotes**. Java then processes it in order:

1. **Line terminator normalization:** CR and CRLF in the content are normalized to LF, i.e. the `\n` character in the Java value.
2. **Incidental whitespace stripping:** Java computes the common margin and removes the common indentation at the start of lines; trailing whitespace at the end of lines is removed. Whitespace-only lines are treated as blank lines when determining the common margin.
3. **Escape sequence translation:** Escapes such as `\n`, `\s`, or a line-continuation backslash (`\` right before a line break) are processed **after** the whitespace-stripping step.

This order explains why a space typed directly at the end of a line is usually not preserved, whereas `\s` preserves exactly one space. Likewise, whitespace used to align source code does not necessarily appear in the resulting string.

## 3. Blank Lines: One Blank Line Produces One Extra Newline

Consider the example:

~~~java
String message = """
        line A

        line B
        """;
~~~

Between `line A` and `line B`, there is **one blank line**. The actual string value is:

~~~text
line A\n\nline B\n
~~~

In the representation above, `\n` stands for **two visible characters** used to depict a real newline. Two consecutive `\n` characters between A and B mean: end of line A, then end of the blank line. The final `\n` exists because the closing delimiter is on the next line.

### Leading blank line

~~~java
String leadingBlank = """

        A""";
~~~

The value is `"\nA"`. The mandatory line terminator after the opening `"""` is not counted; the additional blank line directly beneath it creates the first `\n`.

### Blank lines containing only spaces or tabs

A line between two content lines that happens to contain a few spaces/tabs is still **blank in terms of content**. Java strips the excess whitespace characters on that line when processing the text block, while **keeping the newline character** that marks the end of the blank line.

If you truly want to keep a space on a blank line (or at the end of a line), use the `\s` escape intentionally; do not rely on trailing spaces that are hard to see in an IDE.

## 4. Final Line: The Closing Delimiter Decides the Trailing `\n`

Compare two ways of placing the closing delimiter:

~~~java
String withFinalNewline = """
        A
        B
        """;

String withoutFinalNewline = """
        A
        B""";
~~~

| Case | String value | Reason |
| --- | --- | --- |
| `withFinalNewline` | `"A\nB\n"` | After `B` there is a line terminator **before** the closing delimiter on its own line. |
| `withoutFinalNewline` | `"A\nB"` | The closing delimiter is placed directly after `B`; there is no line break between `B` and the closing delimiter. |

The closing `"""` placed on its own line is **not** a character belonging to the string; it is the line terminator of line `B` that produces the final `\n`. Placing the closing delimiter on the same line as the content likewise does not add a newline on its own.

A blank line right before the closing delimiter creates **one more `\n`**:

~~~java
String twoFinalNewlines = """
        A

        """;
~~~

The value here is `"A\n\n"`. If you only want `"A\n"`, do not insert an extra blank line.

### Empty text block and single-newline text block

~~~java
String empty = """
        """;

String oneNewline = """

        """;
~~~

`empty` has the value `""`, length 0. `oneNewline` has the value `"\n"`, length 1. Thus, a text block does not automatically contain at least one `\n`; the number of newlines depends strictly on the actual content lines.

### Keeping the closing delimiter on its own line while omitting the trailing `\n`

A **line-continuation** escape can remove the final physical newline from the content:

~~~java
String joined = """
        A
        B\
        """;
~~~

The value is `"A\nB"`. The `\` must sit **immediately before** the line terminator to act as line continuation; leave no spaces in between. When structure allows, placing the closing delimiter right after the content is often easier to read; line continuation is useful if you want to keep the closing delimiter formatted on its own line.

## 5. Left Margin: How Does Java Strip Common Indentation?

Java lets you indent a text block to fit the surrounding source code without forcing the resulting string to inherit all those spaces. To determine the common margin, Java considers:

- The number of leading whitespace characters on **non-blank content lines**.
- The number of whitespace characters before the closing delimiter **if the closing delimiter is on its own line**.
- Whitespace-only lines (other than the separately considered closing delimiter line) **do not reduce the common margin**.

Java takes the minimum indentation among the considered lines and strips that amount from the start of each content line. *Relative* indentation between lines is preserved.

### Closing delimiter aligned with the least-indented content

~~~java
String normal = """
        root
            child
        """;
~~~

The `root` line and the closing delimiter share the same left margin; `child` is indented four spaces deeper. The value is `"root\n    child\n"`: the common margin is removed, leaving the four relative spaces before `child`.

### Closing delimiter shifted left to intentionally keep margin in the string

~~~java
String keepLeft = """
        root
            child
    """;
~~~

This time the closing delimiter stands **four spaces to the left** of `root`. As a result, the stripped common margin is smaller, yielding `"    root\n        child\n"`. The four spaces before `root` and eight spaces before `child` are **part of the String value**.

Practical consequence: changing only the closing delimiter's position can alter the entire left margin of the result, even when the text lines stay unchanged. If both the content and the closing delimiter shift by the same indentation amount, relative whitespace usually stays the same.

**Note on tabs:** Java processes leading whitespace characters by character count, not by how wide tabs appear in an editor. To avoid subtle discrepancies, stick to spaces consistently when formatting text blocks.

## 6. Standalone Runnable Java 17+ Example and Exact Inspection

Create the file **`TextBlockWhitespaceDemo.java`** with all of the following code:

~~~java
public class TextBlockWhitespaceDemo {
    public static void main(String[] args) {
        String innerBlank = """
                A

                B
                """;

        String withFinal = """
                A
                B
                """;

        String noFinal = """
                A
                B""";

        String leadingBlank = """

                A""";

        String keepMargin = """
                left
                    deeper
            """;

        String trailingSpace = """
                X\s
                """;

        String noTrailingViaBackslash = """
                X\
                """;

        String empty = """
                """;

        show("innerBlank", innerBlank);
        show("withFinal", withFinal);
        show("noFinal", noFinal);
        show("leadingBlank", leadingBlank);
        show("keepMargin", keepMargin);
        show("trailingSpace", trailingSpace);
        show("noTrailingViaBackslash", noTrailingViaBackslash);
        show("empty", empty);
    }

    private static void show(String title, String value) {
        String visible = value.replace(" ", ".").replace("\n", "\\n");
        System.out.println(title + " = [" + visible + "]");
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 TextBlockWhitespaceDemo.java
java TextBlockWhitespaceDemo
~~~

Stdout result (verified with the Java compiler in language level 17):

~~~text
innerBlank = [A\n\nB\n]
withFinal = [A\nB\n]
noFinal = [A\nB]
leadingBlank = [\nA]
keepMargin = [....left\n........deeper\n]
trailingSpace = [X.\n]
noTrailingViaBackslash = [X]
empty = []
~~~

The `show` method makes the result easy to verify: each real space is replaced by a dot `.`, and each real newline character is displayed as `\n`. The method only transforms the **displayed output**; the original text block values are not modified.

Reading the results:

- `innerBlank`: there is one blank line between A and B; the string still has a trailing `\n`.
- `withFinal` / `noFinal`: identical A and B content, differing by exactly one trailing `\n`.
- `leadingBlank`: a blank line at the very start of content creates a leading `\n`.
- `keepMargin`: the closing delimiter sits further left than both content lines, so the string keeps four and eight spaces respectively.
- `trailingSpace`: `\s` keeps one space right before `\n`; this space is shown as `.`.
- `noTrailingViaBackslash`: the line-continuation escape removes the trailing `\n`.
- `empty`: has valid opening and closing delimiters, yet the string is completely empty.

## 7. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Treating the mandatory newline after opening `"""` as a leading `\n` | Misjudging line count and string length | Count only newlines inside the **content** after the opening delimiter. |
| Thinking a blank line between two text lines is stripped away | Missing one `\n` when predicting the result | Blank lines keep their line terminators; only excess whitespace on the line is stripped. |
| Moving the closing `"""` to its own line purely for aesthetics | Accidentally adding a trailing `\n` | Place the closing delimiter on the content line if no trailing `\n` is wanted. |
| Indenting the closing delimiter further left unintentionally | String keeps extra leading spaces on lines | Check the minimum margin across content lines and the closing delimiter line. |
| Mixing tabs and spaces for alignment | Visual margin may not match the number of characters stripped | Prefer spaces consistently and inspect the actual value. |
| Typing trailing spaces at the end of a line expecting them to stay | Those spaces are normally stripped during normalization | Use `\s` when needing to express trailing spaces explicitly. |
| Using `\` for line continuation followed by a space | The line break is not joined as intended | Place `\` flush against the line terminator. |

## 8. Quick Self-Check Rule

When unsure what string a text block produces, follow this sequence: **identify the actual content span** (excluding the opening and closing delimiters), **mark all blank lines and the final line break**, **determine the common indentation including the closing delimiter line**, and only then **apply escape sequences**. This check aligns with current text block semantics without relying on preview syntax or deprecated features.

Language standard reference: [Java Language Specification, §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.10.6).