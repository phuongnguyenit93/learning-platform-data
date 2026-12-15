# Role of the Closing Delimiter Line in Java Text Block Indentation Calculation

> **Scope:** This lesson covers **Java text block whitespace**, specifically how the position of the closing `"""` line affects the number of indentation characters stripped and the number preserved in the `String`. Text blocks became an official Java syntax in **Java 15** and remain supported in modern JDKs (such as JDK 17, 21, and 25). This lesson uses only standardized mechanisms that remain applicable today.

## 1. What Does the Closing `"""` Line Mean?

A **text block** is a way of writing a multi-line `String` value. It begins with three double-quote characters `"""` and **must** be followed by a line break after the opening delimiter, followed by content and the closing three double-quote characters.

```java
String message = """
        Hello
          Java
        """;
```

- **Opening delimiter** `"""` begins the text block; the indentation of the opening delimiter **does not determine** how much whitespace is stripped.
- **Content lines** can contain leading whitespace that genuinely needs to be kept, such as a child line indented deeper than its parent.
- **Closing delimiter** `"""`, when placed on **its own line**, participates in determining the **common left margin** so Java can strip *incidental whitespace* (indentation used purely for source code formatting).
- Moving the closing line left or right can change the **actual content of the `String`**, even when the text lines stay in place.
- Whitespace before the closing delimiter does not turn into a blank content line of spaces: after indentation processing, it is stripped. However, the **newline immediately before the closing delimiter** usually remains in the result unless intentionally suppressed by placing the closing delimiter flush against the last line or using an appropriate escape.

The goal is to allow Java code to be indented cleanly for readability without accidentally pulling all source-code indentation into the string.

## 2. Indentation Processing Mechanism: The Closing Line as a Left-Margin Candidate

For the common case where the closing `"""` sits **alone on the last line**:

1. Java normalizes line terminators in the text block to `\n`.
2. It determines the number of **leading** whitespace characters on each **non-blank** content line. A line containing only the closing delimiter also has leading whitespace before `"""`, which is considered as a candidate for determining the common indentation.
3. It takes the **minimum value** among the considered indentations. This is the amount of *incidental indentation* to strip.
4. It strips up to that amount from the start of **each content line**; any remaining whitespace is **essential indentation** (meaningful indentation kept in the string). Trailing whitespace is handled according to text block rules.
5. Finally, escape sequences such as `\s` or a backslash immediately before a newline are translated.

You can remember this with a formula for examples using only spaces:

```text
n = min(indentation_of_non_blank_content_lines,
        indentation_of_closing_line_if_closing_delimiter_is_on_its_own_line)
remaining_indentation_on_line = initial_indentation - n
```

**More precisely:** The language specification describes the transformation as matching `String.stripIndent()`. The formula above is a convenient calculation for typical examples with a separate closing line and spaces only. Do not assume that visual alignment in an editor equals the character count the compiler uses when mixing tabs and spaces.

### Illustration: Three Positions of the Closing Line

Suppose line `A` has **16 spaces** at the start, and line `B` has **18 spaces**. Change only the position of `"""`:

| Closing delimiter position | Closing line indentation | Stripped amount `n` | Remaining margin of `A` and `B` |
| --- | ---: | ---: | --- |
| Aligned with `A` | 16 | 16 | `A`: 0; `B`: 2 spaces |
| Closing delimiter shifted 4 spaces left | 12 | 12 | `A`: 4; `B`: 6 spaces |
| Closing delimiter shifted 4 spaces right | 20 | 16 | `A`: 0; `B`: 2 spaces |

Observations:

- Moving the closing delimiter **to the left** of all content lines can **reduce the number of spaces stripped**, thereby **preserving more spaces** in the string value.
- Moving the closing delimiter **to the right** past the least-indented content line does **not** cause Java to strip more than the minimum indentation of the content lines.
- If you place the closing delimiter at **column 1** of the source code (0 whitespace characters before the closing delimiter), the common stripped amount can be 0: all leading spaces on the content lines are kept. This is valid, though it often makes source layout less tidy.

**Important:** When on its own line, the closing line acts like a **margin adjustment marker**, not a "mirror of the opening line." You should not use the column of the opening delimiter to deduce how many spaces will be stripped.

## 3. Runnable Java Example: Seeing Exact Spaces and Newlines

Create the file `ClosingIndentDemo.java` with the **entire** content below. Keep the leading whitespace on the lines inside each text block intact: if an editor auto-formats it, the results may differ.

```java
public class ClosingIndentDemo {
    private static String visible(String value) {
        return value.replace(" ", "·").replace("\n", "\\n");
    }

    public static void main(String[] args) {
        // Closing line aligned with A: strips 16 spaces.
        String aligned = """
                A
                  B
                """;

        // Closing line 4 spaces left of A: strips only 12 spaces.
        String movedLeft = """
                A
                  B
            """;

        // Closing line 4 spaces right of A: still strips only 16 spaces.
        String movedRight = """
                A
                  B
                    """;

        // Closing delimiter on the same line as B: no trailing newline.
        String inlineClose = """
                A
                  B""";

        // Separate closing line and escape to suppress the trailing newline.
        String noFinalNewline = """
                    A
                      B\
                """;

        System.out.println("aligned=[" + visible(aligned) + "]");
        System.out.println("left=[" + visible(movedLeft) + "]");
        System.out.println("right=[" + visible(movedRight) + "]");
        System.out.println("inline=[" + visible(inlineClose) + "]");
        System.out.println("noFinal=[" + visible(noFinalNewline) + "]");
    }
}
```

Use **JDK 17 or newer** (for example 21 or 25); open a terminal in the folder containing the file and run:

```bash
javac -encoding UTF-8 ClosingIndentDemo.java
java ClosingIndentDemo
```

**Exact stdout** when the example's indentation is preserved:

```text
aligned=[A\n··B\n]
left=[····A\n······B\n]
right=[A\n··B\n]
inline=[A\n··B]
noFinal=[····A\n······B]
```

Here, `·` represents **one space**, and the two visible characters `\n` represent **one actual newline character**. The `visible` method is purely for observation; the original text block does not contain middle dots or literal backslash-plus-`n` pairs.

From the first three outputs:

- `aligned`: `A` is unindented, `B` is indented 2 spaces, and there is a trailing newline.
- `movedLeft`: `A` retains 4 spaces, `B` retains 6 spaces; the relative offset remains 2 spaces.
- `movedRight`: equivalent to `aligned` because line `A` sets a lower bound of 16 spaces on the stripped amount.

The last two outputs illustrate a **different** concern from the number of spaces stripped: **the presence of a trailing newline**.

## 4. When the Closing Delimiter Is on the Last Content Line

A text block can end by placing `"""` immediately after the final character:

```java
String colors = """
        red
        green
        blue""";
```

The value is equivalent to the ordinary string:

```java
String expected = "red\ngreen\nblue";
```

There is no `\n` after `blue` because there is **no source line break** between `blue` and the closing delimiter. In this case, the closing delimiter is **no longer on a separate line** to adjust the margin. The incidental indentation is derived solely from the content lines; attempting to "shift the closing delimiter left" on the `blue` line itself is not a way to preserve spaces for the whole string.

Conversely:

```java
String colors = """
        red
        green
        blue
        """;
```

Here there is an extra `\n` after `blue`. The closing delimiter sits on its own line and can establish a common indentation marker.

**Do not confuse the two options:**

| Goal | How to achieve it |
| --- | --- |
| Adjust how much indentation is preserved | Put the closing `"""` on **its own line**, choosing the appropriate margin position |
| Keep the trailing newline | Leave a real newline before the closing `"""` line |
| Omit the trailing newline while still using the closing line to control indentation | Place `\` right before the line break after the last character, keeping the closing delimiter on its own line |
| Omit the trailing newline in the shortest way | Place the closing `"""` directly at the end of the last content line; in this case there is no separate closing margin marker |

### Using `\` to simultaneously preserve spaces and omit the trailing newline

The following standalone example has a separate closing line and **no trailing newline**:

```java
String value = """
            first
              second\
        """;
```

The `first` line has 12 source spaces, `second` has 14 spaces, and the closing line has 8 spaces. The stripped amount is 8, so the string value is equivalent to:

```java
String expected = "    first\n      second";
```

The `\` combined with the line break is a **line continuation** escape, so the result contains no trailing `\n`. This approach preserves the closing line's role in determining indentation and avoids modifying the string after creation.

## 5. Practical Example: Indenting Nested Text

When embedding HTML, JSON, SQL, or a structured text snippet, **keeping or stripping part of the leading spaces** can affect output formatting, string assertions, and data sent to external systems.

A readable HTML text block in Java:

```java
String html = """
        <ul>
          <li>Java</li>
          <li>Text block</li>
        </ul>
        """;
```

The closing line aligns with `<ul>`, so the source-code margin is stripped; the `<li>` lines still keep **2 relative spaces**. The actual string is:

```text
<ul>
  <li>Java</li>
  <li>Text block</li>
</ul>
```

plus a trailing newline after `</ul>`.

If you want the entire HTML block to actually be indented by 4 spaces when emitted into a nested structured document, indent the content 4 spaces deeper than the closing line:

```java
String html = """
            <ul>
              <li>Java</li>
              <li>Text block</li>
            </ul>
        """;
```

Now both `<ul>` and `</ul>` retain **4 leading spaces**, and `<li>` retains **6 spaces**. This is a direct way to control indentation without adding whitespace later via string concatenation.

**Note:** If you pass the string to a JSON parser, SQL engine, or a protocol requiring exact values, you must check leading whitespace and the trailing newline against the receiver's requirements. Do not assume whitespace is purely cosmetic; for certain formats and protocols, it is real data.

## 6. Blank Lines, Tabs, and Spaces: Common Pitfalls

### Blank lines and trailing whitespace

Text block rules apply across the **entire content** (not just the first two lines), including blank-line handling and stripping **trailing** whitespace. Therefore:

- Do not intuitively treat a blank line made solely of spaces in the middle of the content as the "minimum margin"; Java's incidental indentation algorithm has specific rules for blank lines.
- A closing delimiter on its own line affects the margin; the `"""` characters themselves never appear in the `String` value.
- If an application needs spaces **at the end of a line**, do not rely on spaces typed after the last character in the source code because the compiler may strip them. Use the `\s` escape per Java's guidelines if you genuinely need a trailing space.

### Mixing tabs and spaces

Java counts **whitespace characters**, not the number of columns a tab appears to occupy in an editor. Thus, one tab character may render as wide as several spaces, yet it is not equivalent to that many space characters in the indentation calculation.

For practical work, **choose one consistent indentation style**, preferably all spaces across both the text block content and the closing line. If an example prints differently than expected, check whether the editor converted spaces to tabs or automatically realigned the `"""` line.

### Checking compiler warnings

On modern JDKs, you can enable warnings related to text blocks:

```bash
javac -Xlint:text-blocks -encoding UTF-8 ClosingIndentDemo.java
```

Depending on the content, the compiler may warn about **inconsistent whitespace indentation** or **trailing whitespace that will be removed**. Do not treat the absence of warnings as proof that the generated string matches your intent; observe it directly by printing marked spaces/newlines or comparing against an expected string.

## 7. Distinguishing Three Ways to Control Indentation

| Mechanism | When does it run? | When to use it? |
| --- | --- | --- |
| Moving the closing `"""` position (on its own line) | **During compilation** of the text block | When you need to keep or strip part of the indentation through source layout |
| `String.stripIndent()` | **When calling the method on a string** | When you need to normalize indentation of existing `String` data; note that it can alter whitespace |
| `String.indent(int n)` | **When calling the method on a string** | When you need to intentionally add or remove indentation with an explicit operation |

Example illustrating post-creation processing:

```java
String text = """
        A
          B""";

String shifted = text.indent(4);
```

`text` has no trailing newline, whereas `indent(4)` returns a transformed string and processes lines according to `String.indent`'s rules (under which the result may gain a trailing newline). Therefore, **do not blindly** replace moving the closing delimiter with `indent` and assume every character, especially the trailing newline, will remain identical.

In most tasks needing multi-line text, prefer placing the closing delimiter on **its own line**, aligned with the least-indented content line. When output requires preserved leading spaces on every line, indent the content lines further relative to the closing delimiter or handle it explicitly with an appropriate API.

## 8. Common Errors and How to Fix Them

| Symptom | Common cause | Fix |
| --- | --- | --- |
| String loses all leading spaces even though source code looks deeply indented | Closing line is aligned with or deeper than the least-indented content line | Shift the closing line left (on its own line) if leading spaces are data to keep |
| String keeps unwanted leading spaces | Closing line is too far to the left, making the stripped amount too small | Align the closing delimiter with the least-indented content line to strip source indentation |
| Content has an unexpected trailing `\n` | Closing delimiter is on its own line after a newline on the last content line | Put the closing delimiter on the last content line or place `\` right before the final newline |
| Changing closing delimiter position has no effect on preserving spaces | Closing delimiter is at the end of the **content line itself**, with no separate marker line | Move the closing delimiter to its own line; if you want to drop the trailing newline, use line-continuation escape |
| Output differs after copying to another IDE | Tabs/spaces were converted or auto-format changed the closing `"""` margin | Show whitespace in the editor, standardize on spaces, and compare strings with `visible` |
| Expecting trailing spaces at the end of a line to be preserved | Text blocks automatically strip incidental trailing spaces | Use `\s` when needing to keep a trailing space, then inspect the actual value |
| Stripping indentation again with `stripIndent()` | Mistakenly thinking Java did not normalize text block indentation | Call extra processing only when intending to modify the compiler-produced value |

## 9. Self-Check Exercises (with Solutions)

**Exercise 1.** Line `X` has 10 spaces, line `Y` has 13 spaces, and the closing delimiter on its own line has 6 spaces. What are the common stripped amount and remaining margins?

- Stripped amount: `min(10, 13, 6) = 6`.
- `X` keeps **4 spaces**, `Y` keeps **7 spaces**; the 3-space relative difference is preserved.

**Exercise 2.** With the same two content lines, what if the closing delimiter is moved to 12 spaces?

- Stripped amount: `min(10, 13, 12) = 10`.
- `X` keeps **0 spaces**, `Y` keeps **3 spaces**. You cannot "strip more than 10 spaces" from line `X` merely by pushing the closing delimiter to the right.

**Exercise 3.** You need to keep 2 leading spaces and **no trailing newline** for the whole block. How should you place the closing delimiter?

- Put the closing delimiter on **its own line** with 2 fewer spaces of indentation than the least-indented content line; place a `\` escape at the very end of the last content line before the line break. Check the output with a `visible` helper to avoid confusing spaces and newlines.

### Checklist

- [ ] I know that a closing `"""` on its own line participates in determining the stripped indentation.
- [ ] I distinguish **stripped source indentation** from **preserved essential indentation**.
- [ ] I know that shifting the closing delimiter **left** can preserve more spaces; shifting **right** cannot go past the minimum indentation of the content.
- [ ] I check the **trailing newline** separately and use the line-continuation escape when needed.
- [ ] I use spaces consistently, verify the actual result, and use only standardized text block syntax.

## Official Documentation

1. [Oracle — Text Blocks, Java 25 Language Updates](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): syntax, closing line, incidental whitespace, newlines, escapes, and formatting guidelines.
2. [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): usage examples and style recommendations.
3. [Java Language Specification, Java SE 25, §3.10.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): order of line terminator normalization, indentation stripping, and escape translation.
4. [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): specification of the feature finalized in Java 15.

**Remember:** If a closing `"""` sits on its own line, its indentation position can determine **how many spaces actually remain in the `String`**. Always verify both leading whitespace and the trailing newline; never infer a string's value merely from how the source code looks.