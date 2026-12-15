# How to Determine the Common Indentation of a Java Text Block

In Java, a **text block** is the syntax for declaring a multi-line `String` using a pair of `"""` delimiters. Since Java 15, this syntax is a permanent feature and continues to be supported in modern Java versions. Text blocks allow formatting text to match the source code's indentation without forcing all of those leading spaces into the `String` value.

To understand the exact characters contained in a text block, you need to grasp how Java computes the **common indentation** (*common/incidental indentation*): the number of leading whitespace characters that the compiler can uniformly remove while preserving relative indentation among content lines.

## 1. Distinguishing Incidental Whitespace from Essential Whitespace

Example:

```java
String html = """
        <main>
          <p>Hello</p>
        </main>
        """;
```

The `<main>`, `</main>`, and closing `"""` lines are all indented by 8 spaces in the source code; the `<p>` line is indented by 10 spaces.

- **The common 8 spaces** are *incidental indentation*, which Java removes automatically.
- **The remaining 2 spaces** before `<p>` are *essential indentation*, which are preserved because they represent nesting structure.
- With the closing delimiter placed on its own line as above, the final value of `html` is `"<main>\n  <p>Hello</p>\n</main>\n"`. The string **does not have 8 spaces at the beginning of each line**.

This is compile-time processing. A `String` produced from a processed text block has deterministic content, just like a `String` created from a traditional string literal.

## 2. Algorithm for Computing Common Indentation

In practice, you can determine the value using the following steps:

1. **Split into content lines**: line terminators in the text block are normalized to LF (`\n`) before indentation processing. The mandatory newline immediately after the opening `"""` does not give the string a leading blank line.
2. **Count leading whitespace characters on each line**: count from the left edge up to the first non-whitespace character. For commonly used indentation characters, a space and a tab each count as **one character**; a tab is not automatically counted as 4 or 8 spaces.
3. **Select the lines that participate in determining the common level**: take all lines containing non-whitespace content (**non-blank content lines**), **plus the final line immediately before the closing delimiter**, even if that final line contains only whitespace. When the closing delimiter stands on its own line, the indentation before `"""` is the indentation of that final line.
4. **Take the minimum** among the counted values. That is the common indentation to remove. Intermediate blank lines do not pull the common level down to 0.
5. **Strip the common indentation from the beginning of each line**, and also strip trailing whitespace at the end of lines. Only afterward does Java translate escapes such as `\t`, `\s`, and `\n` in the content.

Key point to remember: **the common level is the minimum, not the average, and not by default equal to the first line's indentation**.

### Line-by-line calculation for the HTML example

| Line in source code | Number of leading whitespace characters | After stripping common level 8 |
| --- | ---: | --- |
| `<main>` | 8 | 0 |
| `<p>Hello</p>` | 10 | 2 |
| `</main>` | 8 | 0 |
| Line of closing `"""` | 8 | Produces no additional content characters |

Thus the common level equals `min(8, 10, 8, 8) = 8`. After stripping 8 characters from the start of each line, the HTML structure inside the string still retains its 2-space nesting.

## 3. Why Does Closing Delimiter Placement Change the Result?

For a text block whose closing delimiter is **on its own line**, the margin before the closing delimiter participates in computing the common indentation. If you shift the closing delimiter to the left, Java removes fewer whitespace characters from the content lines:

```java
String aligned = """
        A
          B
        """;

String shiftedLeft = """
        A
          B
    """;

String inlineClosing = """
        A
          B""";
```

Analysis:

| Variable | Participating indentation counts | Common level | String value, using `\n` to represent newline |
| --- | --- | ---: | --- |
| `aligned` | 8, 10, 8 (closing line) | 8 | `A\n  B\n` |
| `shiftedLeft` | 8, 10, 4 (closing line) | 4 | `    A\n      B\n` |
| `inlineClosing` | 8, 10 (no separate closing line) | 8 | `A\n  B` |

Two important details:

- Placing the closing delimiter **less indented** than the content lines is an intentional way to preserve leading whitespace in the string. For example, `shiftedLeft` keeps four spaces before `A`.
- If the closing delimiter is placed immediately after the last character of content, there is no separate closing delimiter line to participate in the minimum calculation. This form also **does not preserve a trailing `\n`** at the end of the string. If you want to add leading spaces in that case, you can explicitly add them after creating the string, while accounting for the line-ending behavior of whichever method you apply.

The **opening** `"""` must be followed by a newline, yet the horizontal position of the opening delimiter is **not directly a candidate in the common indentation calculation**. Do not use the opening delimiter's column in place of the content lines' or closing delimiter's margin.

## 4. Blank Lines, Trailing Spaces, and Tabs

### Intermediate blank lines

```java
String paragraph = """
        red

          blue
        """;
```

Intermediate blank lines are not used when taking the minimum indentation. The common level remains 8; the result is `"red\n\n  blue\n"`. Even if an intermediate line contains only whitespace, it is treated as blank when calculating the common level, and its meaningless whitespace is stripped.

**Final-line exception:** If the closing delimiter is on its own line, that final blank line where the closing delimiter sits still participates in the calculation. This is why moving the closing delimiter to column zero (indentation 0) can preserve the leading indentation of all content lines.

### Trailing whitespace

Java also automatically strips accidental whitespace at the **end of lines** in a text block. This is separate from the common indentation at the start of lines. When you genuinely need a trailing space, you can use the `\s` escape (which is translated after the whitespace-stripping step):

```java
String trailingSpace = """
        X\s
        """;
```

The value of `trailingSpace` is `"X \n"`: there is one space between `X` and the newline character. Writing invisible spaces directly at the end of a line is easily stripped by editors, so `\s` is clearer and more reliable.

### Do not mix tabs and spaces

Java counts **whitespace characters**, rather than guessing the visual display width of a tab. For instance, five leading tabs count as 5 characters, which differs from 20 spaces, even if an editor aligns them similarly. Mixing tabs and spaces can cause the common indentation to be calculated lower than intended, producing misaligned leading whitespace in the resulting string.

You should consistently use either spaces or tabs for all indentation in a text block. Related compiler warnings can be enabled via `javac -Xlint:text-blocks`, for example to detect inconsistent indentation or trailing whitespace that will be removed.

## 5. Complete, Compilable, and Runnable Java 17+ Example

Save to `CommonIndentDemo.java` with UTF-8 encoding:

```java
public class CommonIndentDemo {
    private static String show(String value) {
        // Replace spaces with "·"; display newlines as "\n".
        return value.replace(" ", "·").replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String aligned = """
                A
                  B
                """;

        String shiftedLeft = """
                A
                  B
            """;

        String inlineClosing = """
                A
                  B""";

        String blankLine = """
                red

                  blue
                """;

        String trailingSpace = """
                X\s
                """;

        System.out.println("aligned=" + show(aligned));
        System.out.println("shiftedLeft=" + show(shiftedLeft));
        System.out.println("inlineClosing=" + show(inlineClosing));
        System.out.println("blankLine=" + show(blankLine));
        System.out.println("trailingSpace=" + show(trailingSpace));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 CommonIndentDemo.java
java CommonIndentDemo
```

**Exact output** (the `·` symbol represents **one space**, and `\n` is printed as two characters for visibility):

```text
aligned=A\n··B\n
shiftedLeft=····A\n······B\n
inlineClosing=A\n··B
blankLine=red\n\n··blue\n
trailingSpace=X·\n
```

Explanation: in this runnable example, `aligned` has indentations 16, 18, and 16 so 16 characters are removed from the start of each line; `shiftedLeft` has indentations 16, 18, and 12 so 12 are removed; `inlineClosing` has no separate closing line so the common level is taken from the two lines 16 and 18. The two-space difference between lines `A` and `B` is still preserved.

**Note:** The `·` symbol in the program is a substitute printed by the `show` helper to inspect the output, not a character added by Java to the text block.

## 6. Practical Rules When Authoring Text Blocks

- Place the closing delimiter on **its own line aligned with the outermost content line** when you want the value to have no extra margin while preserving relative indentation between lines.
- Place the closing delimiter **further left than the content** when you intentionally want to keep a number of spaces at the start of every line. Verify the actual result instead of relying solely on how the editor displays it.
- Place the closing delimiter **right after the final character** when you do not want a trailing newline at the end of the string; in that case, the closing delimiter does not act as a separate blank line in the indentation calculation.
- Use one consistent kind of indentation character. Do not leave invisible spaces at the end of lines unless you intentionally used an escape such as `\s`.
- When exact verification is needed, replace spaces/newlines with visible symbols like the `show` function above. Checking purely by eye can miss invisible characters.
- Keep the indentation of HTML, SQL, or JSON inside the string faithful to your desired structure. Java only removes the common margin; it does not format the embedded language's content.

## 7. Common Mistakes

| Misconception | Actual result | How to handle |
| --- | --- | --- |
| Averaging the leading indentations | Java chooses the **minimum**, not the average | List every participating line and take `min(...)` |
| Assuming the first line's indentation is always used | Another line or the closing line may have smaller indentation | Include the closing line if it is on its own line |
| Assuming an intermediate blank line has 0 indentation so common level becomes 0 | Blank lines between paragraphs do not determine the common level | Ignore intermediate blank lines when finding the minimum |
| Ignoring a separate closing delimiter line | The string may keep more leading spaces than expected | Count the whitespace before `"""` on the closing line |
| Treating tabs as a fixed width of 4/8 spaces | Each tab counts as one whitespace character | Do not mix tabs and spaces |
| Assuming Java preserves all trailing whitespace | Trailing whitespace is normally stripped | Use `\s` when intentionally keeping a trailing space |
| Thinking an inline closing delimiter still has its own indentation to count | There is no separate closing line, and usually no trailing `\n` | Distinguish the two closing delimiter placements |

## 8. Self-Check

Without running the program, determine the exact string produced by:

```java
String answer = """
          one

            two
        """;
```

- How many spaces precede `one` and `two` in the `String` value?
- What is the common indentation level?
- Does the trailing newline character at the end of the string exist?

**Answer:** The two content lines have 10 and 12 leading spaces; the closing delimiter line has 8, and the intermediate blank line is ignored when finding the common level. Hence the common level is `min(10, 12, 8) = 8`. The value of `answer` is `"  one\n\n    two\n"`: 2 spaces before `one`, 4 before `two`, one blank line in between, and one trailing `\n` at the end of the string.

**Still-applicable reference documentation:** [Oracle — Text Blocks (Incidental White Space)](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html) and [Java Language Specification §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6).