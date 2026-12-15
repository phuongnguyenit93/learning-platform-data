# Closing Delimiter Position and Trailing Newline in a Java Text Block

## 1. Meaning of the Closing `"""` Position

A **text block** is a `String` literal form that can span multiple lines, making it easier to express SQL, JSON, HTML, template text, and multiline strings without concatenating many string literals. The position of the **closing triple double quotes** (`"""`) directly affects the `String` content produced.

Typical example:

~~~java
String lines = """
    red
    green
    blue
    """;
~~~

The content of `lines` is equivalent to:

~~~java
String lines = "red\ngreen\nblue\n";
~~~

There is **a trailing newline character at the end of the string** right after `blue`. It is not a newline added by `System.out.println`; it is already **inside the String value**.

Placing the closing delimiter at the end of the last content line:

~~~java
String lines = """
    red
    green
    blue""";
~~~

makes the string equivalent to:

~~~java
String lines = "red\ngreen\nblue";
~~~

**There is no longer a trailing `\n`.** Both forms are valid in modern Java, yet they **do not produce the same String value**.

Text blocks became an official feature in **Java 15 (JEP 378)**. Thus, although this lesson sits in the Java 14 track, the concepts and examples use the stabilized semantics of **Java 17+**, without using the old preview flags.

## 2. Syntax Rules: Mandatory Newline on Opening, Flexible Closing

General syntax:

~~~java
String message = """
    Dòng thứ nhất
    Dòng thứ hai
    """;
~~~

- **Opening `"""`:** must be followed by a line terminator after the opening delimiter (permitted whitespace may appear before the line break). The newline immediately after the opening delimiter **is not included at the beginning of the string**.
- **Content:** starts immediately **after** the opening delimiter's newline and ends **immediately before** the first quote of the closing delimiter.
- **Closing `"""`:** can sit **on its own line** or at the **end of a line containing content characters**. The closing delimiter is not three characters added to the String.
- **`;` after the closing delimiter:** terminates the assignment/return statement; it is not part of the String content.

Intentionally **non-compilable** code:

~~~java
// Wrong: missing the mandatory newline after the opening delimiter.
String invalid = """hello""";
~~~

Valid code even when the value contains only one line:

~~~java
String valid = """
    hello""";
~~~

The value of `valid` is `"hello"` (without a trailing `\n`). However, if the content is only a single line, a regular `"hello"` literal can be simpler and easier to read.

### The First Line Does Not Start with an Automatic `\n`

The code:

~~~java
String title = """
    Welcome
    """;
~~~

produces `"Welcome\n"`, **not** `"\nWelcome\n"`. The first newline serves to **separate the opening delimiter from content**, so it does not become the first character of the value.

If you want a blank line at the start, explicitly add **a blank content line**:

~~~java
String title = """

    Welcome
    """;
~~~

The result is `"\nWelcome\n"`. This is helpful when testing line counts: distinguish between a **syntactic newline** and a **content newline**.

## 3. Comparing the Two Closing Delimiter Positions

Placing the strings side by side (standalone examples usable inside a method):

~~~java
String keepFinalLf = """
    alpha
    beta
    """;

String omitFinalLf = """
    alpha
    beta""";
~~~

| Property | Closing Delimiter on Its Own Line | Closing Delimiter Right After Last Word |
| --- | --- | --- |
| Form of final line | `beta` then newline, then `"""` | `beta"""` on the same line |
| String value | `"alpha\nbeta\n"` | `"alpha\nbeta"` |
| `endsWith("\n")` | `true` | `false` |
| `length()` | `11` | `10` |
| Use when | Content should end with LF | Final line should end right at the last character |

Length calculation: `"alpha"` = 5 characters, `\n` = 1, `"beta"` = 4. The string without a trailing `\n` has `5 + 1 + 4 = 10` characters; the string with a trailing `\n` has **11**.

This is an **actual data** difference:

~~~java
System.out.println(keepFinalLf.equals(omitFinalLf)); // false
System.out.println(keepFinalLf.length() - omitFinalLf.length()); // 1
~~~

If the string is fed into a digital signature, exact snapshot comparison, file export, or byte-checking protocol, an extra or missing `\n` can produce a completely different result.

## 4. Complete Java 17+ Example and Verified Output

The program below focuses on **trailing newlines**, **closing delimiter placement**, **actual blank lines**, and **indentation margins**.

Save as **`TextBlockClosingDemo.java`**, UTF-8 encoded:

~~~java
public class TextBlockClosingDemo {

    static String visible(String text) {
        return "[" + text.replace("\n", "\\n") + "]";
    }

    public static void main(String[] args) {
        String keep = """
            red
            green
            blue
            """;

        String inline = """
            red
            green
            blue""";

        String continued = """
            red
            green
            blue\
            """;

        String blank = """
            red

            """;

        String margin = """
            red
            green
        """;

        System.out.println("keep=" + visible(keep));
        System.out.println("inline=" + visible(inline));
        System.out.println("continued=" + visible(continued));
        System.out.println("blank=" + visible(blank));
        System.out.println("margin=" + visible(margin));

        System.out.println("keep-final-lf=" + keep.endsWith("\n"));
        System.out.println("inline-final-lf=" + inline.endsWith("\n"));
        System.out.println(
                "continued-final-lf=" + continued.endsWith("\n")
        );
        System.out.println("inline-equals-continued="
                + inline.equals(continued));
        System.out.println(
                "length-difference=" + (keep.length() - inline.length())
        );
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 TextBlockClosingDemo.java
java TextBlockClosingDemo
~~~

Exact output:

~~~text
keep=[red\ngreen\nblue\n]
inline=[red\ngreen\nblue]
continued=[red\ngreen\nblue]
blank=[red\n\n]
margin=[    red\n    green\n]
keep-final-lf=true
inline-final-lf=false
continued-final-lf=false
inline-equals-continued=true
length-difference=1
~~~

**Explanation:**

1. `keep`: closing delimiter is on its own line, the `blue` line has a newline before the closing delimiter; the trailing LF **is kept**.
2. `inline`: closing delimiter is placed directly after `blue`, so no line terminator exists between the final word and the closing delimiter; **no trailing LF**.
3. `continued`: closing delimiter stays on its own line, yet the **backslash immediately before the line terminator** escape (`\` at the end of the `blue` line) keeps that LF **out of the String**. The result equals `inline`.
4. `blank`: adding an **actual** blank line before the closing delimiter produces **two trailing LFs**: one after `red`, one after the blank line.
5. `margin`: the closing delimiter is shifted 4 columns left relative to the content lines, so the incidental indentation removal rule **keeps 4 spaces at the start of each line**.
6. `visible` turns each LF into two clearly visible characters `\` and `n`. Because the example values themselves contain no literal backslash, the displayed output is unambiguous.
7. `System.out.println(...)` **always appends a newline after what it prints**. Use `visible`, `equals`, `endsWith`, or `length` to inspect String contents rather than relying on apparent spacing in the console.

The lines are indented to the exact columns shown in the Java sample; changing **the closing delimiter's indentation** or using inconsistent content indentation can also alter `margin` under the indentation-processing rules.

## 5. Closing Delimiter on Its Own Line: What Determines the Trailing LF?

With the typical style:

~~~java
String message = """
    one
    two
    """;
~~~

the source text has a newline **after `two` and before the closing delimiter**. That newline belongs to the **content** of the text block, because content is measured up to immediately before the closing delimiter. After normalization, it becomes `\n` at the end of the String.

However, **not** every case with the closing delimiter on its own line automatically adds a trailing LF. Examine the exceptions clearly:

- If the content line before the closing delimiter ends with the line-continuation escape `\`, that line terminator is removed per the escape rule.
- If the text block has no content characters before the closing delimiter, do not infer a trailing LF merely because the closing delimiter appears on a separate line.
- An intentional **blank** line before the closing delimiter adds an additional line terminator rather than merely changing the closing delimiter's placement.

**Accurate phrasing:** a String value contains a trailing LF when **the processed content** still has an LF right before the closing delimiter position. In the common case, placing the closing delimiter on its own line preserves the last content line's LF; placing the closing delimiter directly after the final character omits that LF.

## 6. Another Way to Omit the Trailing LF: Backslash + Line Terminator Escape

If you want the closing delimiters of multiple text blocks aligned consistently on **their own lines** without keeping a trailing LF character, you can write:

~~~java
String noLastLf = """
    first
    second\
    """;
~~~

The value is `"first\nsecond"`.

This is the **line-continuation escape**: a `\` placed **immediately before a line terminator in source code**. When escapes are processed, that `\` together with the line terminator are omitted from the String value.

Contrast with:

~~~java
String explicitLf = """
    first
    second\n""";
~~~

The value here is `"first\nsecond\n"`, because `\n` is an **escape producing LF** right before the closing delimiter on the same line.

| Case | Placement / Syntax | Value |
| --- | --- | --- |
| Natural end-of-line LF | `second` then newline, closed on its own line | `"first\nsecond\n"` |
| No trailing LF | `second"""` | `"first\nsecond"` |
| Line continuation, omitting trailing LF | `second\` then newline, closed on its own line | `"first\nsecond"` |
| Explicit LF | `second\n"""` | `"first\nsecond\n"` |

**Avoid subtle errors:** the line-continuation backslash must appear **immediately before** the line terminator; adding a space after `\` or another character changes the syntax and may prevent the source from compiling. During review, enable visible trailing whitespace in your editor if using this style.

Line continuation can also be used on intermediate lines inside a text block. When joining lines, remember that the source newline is stripped, so two segments of text may run together unless an intentional space is present.

## 7. Closing Delimiter Position Also Affects Indentation

Beyond the trailing LF, the **horizontal** position of the closing delimiter on its own line can determine **which leading spaces are preserved**.

Text blocks have an **incidental white space** removal step so source code can be indented along with classes/methods without pulling all that indentation into the data. The compiler computes common indentation based on non-blank content lines and, when the closing delimiter is on its own line, the margin of the closing delimiter line as well.

Example:

~~~java
String aligned = """
        A
          B
        """;
~~~

The result is `"A\n  B\n"`, where line `B` keeps **two meaningful spaces** relative to line `A`. The closing delimiter shares the same margin as `A`, so the common margin is stripped.

Moving the closing delimiter 4 columns to the left:

~~~java
String preserved = """
        A
          B
    """;
~~~

The result is `"    A\n      B\n"`: each line keeps 4 extra spaces. This differs from placing the closing delimiter at the **end of line `B`**, because in that case **there is no separate closing-delimiter line** participating in determining the common indentation margin.

### Visualizing Indentation with Markers

Using `println(aligned)` alone makes leading spaces hard to inspect. You can replace each space with `·` when testing:

~~~java
System.out.println(aligned.replace(" ", "·")
                          .replace("\n", "\\n"));
System.out.println(preserved.replace(" ", "·")
                            .replace("\n", "\\n"));
~~~

Output:

~~~text
A\n··B\n
····A\n······B\n
~~~

**Note:** in this snippet the `·` character is only a **display** marker for spaces; the real string still contains normal space characters. Do not replace spaces with dots when creating real payloads.

### Practical Rules for the Closing Delimiter and Margins

- If you want content margins stripped cleanly while **keeping the trailing LF**, put the closing delimiter on its own line aligned with the least-indented content.
- If you want to preserve some **leading** spaces as data, put the closing delimiter on its own line **less indented** than the content by the number of columns to keep, or design an explicit string transformation.
- If you close immediately after the last character of the last line, that last segment has no natural line terminator; per Oracle's guide, using the closing delimiter line to control indentation **does not apply in the same way** when the last line does not end with a newline. When a fixed margin without a trailing LF is truly needed, consider `String.indent(...)` after creating the text block or arrange the content differently for predictability.
- Preferably indent consistently with **spaces** and avoid mixing tabs and spaces across source lines; editors may display them identically while Java's whitespace algorithm processes raw characters.

Each line can retain **relative whitespace** as intended, such as HTML bodies or data trees. Text blocks do not reformat HTML/JSON/SQL structure; they simply process whitespace according to literal rules.

## 8. Processing Order of Line Terminators, Whitespace, and Escapes

Java processes text block content in three phases that directly impact this topic:

1. **Normalize line terminators**: source line endings (LF, CR, CRLF) in the text block are normalized to **LF `\n`**.
2. **Strip incidental white space**: common indentation and incidental trailing spaces are handled according to text block rules.
3. **Translate escape sequences**: for instance, `\n` produces an LF, `\s` produces a space, and `\` immediately before a line terminator joins lines.

Therefore:

- A text block in CRLF source on Windows **does not mean** the String ends with CRLF; by default, text block line terminators are normalized to `\n`.
- `\n` explicitly written in source is an escape producing an LF in the final step, distinct from an actual LF separating two source lines yet yielding the same LF character in the String.
- `\` right before a line terminator **removes** the corresponding line terminator from the String, because escapes are translated after normalization.
- To preserve meaningful trailing spaces on a line, do not rely on invisible trailing spaces in source. Use the `\s` escape (processed after trailing-whitespace removal), or construct the data differently.

Standalone example for a trailing space:

~~~java
String line = """
    hello\s
    """;
~~~

The value is `"hello \n"`: one space after `hello` followed by LF. If a literal space sits unprotected at the end of a source line before the line terminator, it may be stripped under the incidental trailing whitespace rule.

**Key point:** `\s` preserves an intentional space; it is not a tool for removing a trailing LF. Removing a trailing LF requires closing inline, using the line-continuation escape, or processing the String afterward.

## 9. Reliable Practices for Checking the Trailing LF

Newlines are control characters and hard to see directly. Use targeted checks:

~~~java
String payload = """
    {"ok":true}
    """;

System.out.println(payload.endsWith("\n")); // true
System.out.println(payload.equals("{\"ok\":true}\n")); // true
System.out.println(payload.length());        // 12
~~~

Length count: `{"ok":true}` has **11** characters including braces and quotes; adding the trailing `\n` makes **12**. Do not mistake quotes inside JSON for the text block closing delimiter: only **three consecutive double quotes** can be a closing delimiter; individual `"` inside JSON work normally.

To print special characters in visible form:

~~~java
static String showLf(String text) {
    return text.replace("\\", "\\\\")
               .replace("\r", "\\r")
               .replace("\n", "\\n");
}
~~~

This is a helper method snippet for debugging. It displays `\n` as the two characters `\` and `n`, distinct from literal backslashes and `\r`. Unlike `println(payload)`, this method reveals LFs belonging to the content.

### Do Not Judge Solely by `println`

~~~java
String value = """
    hi
    """;

System.out.println(value);
~~~

There is an **LF inside `value`**, and then `println` appends a **system line separator**. You may see a blank line in the terminal, which does not mean the String holds two trailing LFs. Checking `value.endsWith("\n")` or comparing directly is far more reliable.

### `lines()` Is Not a Trailing-LF Test

`String.lines()` splits a string into lines in a way that does not necessarily emit a separate empty element for **a single trailing line terminator**. Therefore, relying on `lines().count()` is not enough to determine whether a text block has a trailing `\n`. To test for a trailing LF, use `endsWith("\n")`, or inspect the last character if the String is non-empty.

### Snapshot / Golden File Tests

When testing text block data, assert the **expected String value**, not just the line count:

~~~java
String expected = "red\ngreen\nblue\n";
String actual = """
    red
    green
    blue
    """;

if (!expected.equals(actual)) {
    throw new AssertionError("Text block differs");
}
~~~

In practice, if a system normalizes whitespace during comparison, decide that policy **explicitly**. Do not blindly call `strip()` or `trim()` in tests if the contract requires preserving the trailing newline.

## 10. Choosing Closing Delimiter Placement by Data Purpose

| Scenario | Typically Reasonable Choice | Reason |
| --- | --- | --- |
| Multiline HTML/SQL/templates requiring LF-terminated strings | Closing delimiter on its own line, aligned with content margin | Readable, clear trailing LF |
| JSON payload that must match byte-for-byte with a fixture having no trailing LF | Inline closing delimiter after the final character | Avoids adding an LF character to the value |
| Keeping all closing delimiters on their own lines while omitting trailing LF | `\` at the end of the content line before closing delimiter | Keeps source layout uniform; requires care with trailing spaces |
| Preserving 4 leading spaces on each content line | Place closing delimiter on its own line 4 columns less indented | Expresses margin via incidental whitespace rules |
| Requiring an actual blank line at the end | Add a blank content line before closing delimiter | Adds one more LF in the String |
| File output requiring CRLF | Build String with clear line-ending rules and convert on output | Text blocks normalize source line terminators to LF |
| Short single-line string | Use regular `"text"` literal | Concise and avoids closing-delimiter pitfalls |

**Design rule:** priority order is **desired String value** → **closing delimiter placement** → **exact testing**. Do not choose a closing delimiter position solely to make code look tidy without checking the data contract.

With SQL and JSON, parsers typically ignore some whitespace outside syntactic tokens, yet that does not mean every system ignores LF: hashes, digital signatures, checksums, cache keys, snapshot tests, and HTTP bodies can still distinguish the two strings.

## 11. Common Mistakes

| Misconception | Reality and How to Handle |
| --- | --- |
| "Text blocks automatically add a newline at the end." | Not always: it depends on the content before the closing delimiter and escapes. |
| "Putting the closing delimiter on its own line doesn't affect data." | Normally it retains the final line's LF; it can also affect incidental indentation. |
| "The opening delimiter adds an LF at the start of the String." | The line terminator after the opening delimiter is syntactically required, not placed at the start of content. |
| "Indenting the closing delimiter deeper or shallower only changes source formatting." | On its own line, it can alter the number of leading spaces kept in the String value. |
| "CRLF in the source file guarantees the String uses CRLF." | Text blocks normalize source line terminators to LF. |
| "`println` shows the exact number of trailing LFs in the String." | `println` appends its own line separator. Use `endsWith` or escape visualization. |
| "`\s` removes the trailing LF." | `\s` produces a space, not LF removal. |
| "`\n` and a line-ending `\` are the same." | `\n` inserts an LF; `\` + source line terminator removes the line terminator. |
| "Changing only the `"""` position leaves the value untouched." | It can change the trailing LF, indentation, or both; always test. |
| "`String.lines().count()` proves there is a trailing LF." | Not a valid test for trailing LF; use `endsWith("\n")`. |
| "`strip()`/`trim()` is always good practice." | They can strip valid whitespace; only use when the contract permits normalization. |

## 12. Text Block Review Checklist

1. Does the opening `"""` have the mandatory line terminator after it? Was a text block accidentally written on one line?
2. Should the value **have or omit a trailing `\n`**? Is the closing delimiter on its own line or on the last content line?
3. Is there any `\` immediately before a line terminator or explicit `\n` that changes the intended result?
4. Is there an intentional blank line right before the closing delimiter causing **multiple trailing LFs**?
5. Which column is the own-line closing delimiter placed in? Does that indentation change the desired content?
6. Does the source mix tabs/spaces or have trailing spaces that make results unpredictable?
7. Are there OS line-ending differences or file-export requirements?
8. Have `equals`, `endsWith("\n")`, and length been checked where byte/character exactness matters?
9. Is anything accidentally relying on visual `println` output or parser whitespace normalization?
10. If it is just a simple single-line string, would a regular `"..."` literal be more appropriate?

## 13. Exercises with Answers

### Exercise 1 — Predict Both Results

~~~java
String a = """
    A
    B
    """;

String b = """
    A
    B""";
~~~

**Question:** What is `a.equals(b)`, and what is `a.length() - b.length()`?

**Answer:** `false` and `1`. The two strings differ by exactly one trailing LF: `a` is `"A\nB\n"`, `b` is `"A\nB"`.

### Exercise 2 — One or Two Trailing LFs?

~~~java
String a = """
    x
    """;

String b = """
    x

    """;
~~~

**Answer:** `a` = `"x\n"`; `b` = `"x\n\n"`. The blank content line right before the closing delimiter is a real line, not decorative spacing.

### Exercise 3 — Comparing Inline and Line Continuation

~~~java
String inline = """
    hello""";

String continuation = """
    hello\
    """;
~~~

**Answer:** both equal `"hello"`; `inline.equals(continuation)` is `true`. They differ in source formatting but produce the same result after processing.

### Exercise 4 — Preserved Margin

~~~java
String value = """
        one
          two
    """;
~~~

**Question:** Does `value` keep leading spaces on its lines?

**Answer:** yes. The closing delimiter is indented 4 spaces less than the content lines, so the value is `"    one\n      two\n"`. Verification: `value.replace(" ", "·").replace("\n", "\\n")`.

### Exercise 5 — Why Did the Test Fail?

Someone wrote:

~~~java
String expected = "{\"ok\":true}";
String actual = """
    {"ok":true}
    """;
System.out.println(expected.equals(actual));
~~~

**Answer:** it prints `false` because `actual` is `"{\"ok\":true}\n"` whereas `expected` has no trailing LF. Fix it by moving the closing delimiter onto the same line as the closing `}`, or update expected if a trailing LF is part of the contract. Do not blindly call `trim()` just to force the test to pass when exact comparison is required.

### Exercise 6 — Different Output on Windows?

A text block in source code uses CRLF, yet the test expects `"a\nb\n"`. Is this necessarily a bug?

**Answer:** no. The compiler normalizes line terminators in text blocks to LF. If the output file must use CRLF, convert at the file-writing boundary according to formatting policy; do not depend on editor line terminators.

## 14. Official and Current References

- [Oracle — Text Blocks (Java 26)](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html): syntax, closing delimiter placement, "That Final New Line", incidental whitespace, line terminator normalization, and escapes.
- [Oracle — Programmer's Guide to Text Blocks (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): guide to using text blocks and practical examples.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): design specification for the feature finalized in Java 15, including newline and indentation handling.
- [Java Language Specification, §3.10.6 — Text Blocks (Java 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): exact content boundaries between opening/closing delimiters and lexical rules of text blocks.
