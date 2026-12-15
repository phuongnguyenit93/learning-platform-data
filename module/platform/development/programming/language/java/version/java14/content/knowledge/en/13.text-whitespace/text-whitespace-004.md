# Role of the Closing Delimiter Line in Java Text Block Indentation

> **Context:** Java 14 → *Text Whitespace* → **Role of the Closing Delimiter Line in Indentation**. Text blocks (`"""`) appeared in Java 13–14 as preview features, but **have been a standard feature since Java 15 (JEP 378)**. The content below uses only syntax and rules that **still apply in modern Java**, with programs compilable on Java 17+ using `javac --release 17`, without enabling preview flags.

## 1. Objective: Why Does the Position of the Trailing `"""` Matter?

Look at a text block:

~~~java
String message = """
        Hello
          Java
        """;
~~~

This snippet sits inside a method. The leading spaces make the Java code readable, yet Java **does not necessarily include all of them in the resulting `String`**. The compiler automatically strips indentation considered *incidental indentation*.

**The line containing the closing triple quotes `"""`, when placed on its own line, participates in determining the indentation boundary to be removed.** Consequently, simply moving the closing delimiter left or right can in some cases change the string content itself, even though the `Hello` and `Java` lines do not change.

After this lesson, you should be able to:

1. Distinguish the opening and closing delimiters of a text block, as well as a closing-delimiter line standing on its own versus a closing delimiter on the same line as content.
2. Determine the number of stripped indentation characters from the **least-indented content line** and the **closing-delimiter line when applicable**.
3. Predict the remaining leading spaces when moving the closing delimiter left, level with, or right of the content.
4. Distinguish the effect of closing-delimiter placement on **indentation** from its effect on the **trailing newline**.
5. Write text blocks representing HTML, JSON, SQL, or formatted text without accidentally altering important white space.

## 2. Opening Delimiter, Content, and Closing Delimiter: Three Distinct Positions

Basic structure:

~~~java
String text = """
        first line
          second line
        """;
~~~

- **Opening delimiter** is the `"""` after `=`. It must be followed by a line terminator (only valid white space is allowed before that line terminator). Content begins **after** that line terminator.
- **Content** consists of the characters between the opening delimiter's line terminator and the first `"` of the closing triple quotes. Content may span multiple lines.
- **Closing delimiter** is the final `"""`; the three double quotes themselves **do not become characters in the string**.
- If the closing delimiter stands **on its own line**, the white space preceding it is counted as a final line containing no content characters, affecting the common-indentation calculation.
- If the closing delimiter sits **immediately after the content on the final line**, there is no white-space-only final line before the closing delimiter to serve as an indentation anchor.

The opening delimiter may be at a different column than the closing delimiter. **Do not automatically use the opening delimiter's column as the reference margin.** What decides is the lines in the **content** and the white-space-only final line before the closing delimiter according to the standard algorithm.

An **intentionally invalid** example because there is no newline after the opening delimiter:

~~~java
String invalid = """Hello"""; // Text block syntax error
~~~

Do not try to fix the error above by moving the closing delimiter arbitrarily; you must first place a line terminator after the opening `"""`.

## 3. Algorithm for Stripping Incidental Indentation

JLS §3.10.6 describes the processing order of a text block:

1. **Normalize line endings** in the content: `CRLF` and `CR` become `LF` (`\n`).
2. **Strip incidental white space**, semantically equivalent to calling `String.stripIndent()` on the normalized content.
3. **Interpret escape sequences** such as `\n`, `\t`, `\s`, or a trailing `\` at the end of a line according to Java rules.

In step 2, picture the process:

- Find the number of leading white space characters on **each line with non-white-space content**.
- If the content ends with a **blank final line** (typically the white space before a closing `"""` on its own line), include the indentation of that final line as well.
- Take the **minimum value** among the relevant indentation levels; call it `m`. Intermediate blank lines do not pull `m` down to 0 simply by being empty.
- Remove up to `m` leading white space characters from each line; the **remaining** indentation becomes part of the `String` value. Trailing white space at the end of each line is stripped according to standard text block rules.

Quick calculation model:

~~~text
m = min(
    indentation of non-blank content lines,
    indentation of the final line before the closing delimiter if that final line is blank
)

preserved leading indentation = original indentation - m
                                (if the line has at least m characters)
~~~

**Note:** This is a simplified explanation for examples using only spaces. In real code, tabs and spaces are distinct white space characters; the compiler does not infer an editor's visual tab width.

### Worked Calculation by Hand

Suppose two content lines `A` and `B` are indented by **16** and **18** spaces respectively. Place the closing delimiter on its own line:

| Indentation of closing `"""` line | Minimum `m` | Spaces remaining before `A` | Before `B` |
| --- | --- | --- | --- |
| 16 spaces | 16 | 0 | 2 |
| 12 spaces | 12 | 4 | 6 |
| 18 spaces | 16 | 0 | 2 |
| 0 spaces | 0 | 16 | 18 |

Two important conclusions:

- **Shifting the closing delimiter left** relative to the least-indented content line can **preserve extra leading spaces** on the left in the resulting `String`.
- **Shifting the closing delimiter right** past the least-indented content line **cannot force Java to strip more** white space, because `m` remains bounded by the least-indented content line.

Do not assume that "however far the closing delimiter is indented, the compiler always strips that exact amount"; the exact rule is to take the **minimum** across all participating lines.

## 4. Runnable Example: Moving the Closing Delimiter and Inspecting Every Character

The following program compares five cases with the **same A/B content**. The `visible` method turns each space into `.` and each `LF` into the two characters `\` and `n`, making indentation and line breaks readable directly in the console.

**Save as `TextBlockMarginDemo.java`**. Keep the exact space positions in the sample code when copying:

~~~java
public class TextBlockMarginDemo {
    static String visible(String s) {
        return s.replace(" ", ".").replace("\n", "\\n");
    }

    public static void main(String[] args) {
        // Content A: 16 spaces; B: 18 spaces.
        // Closing delimiter indented 16 spaces.
        String aligned = """
                A
                  B
                """;

        // Closing delimiter indented only 12 spaces.
        String left = """
                A
                  B
            """;

        // Closing delimiter indented 18 spaces, more than A.
        String right = """
                A
                  B
                  """;

        // Closing delimiter on the same line as B.
        String sameLine = """
                A
                  B""";

        // Closing delimiter at column 0: preserves all leading indentation.
        String zero = """
                A
                  B
""";

        System.out.println("aligned=" + visible(aligned));
        System.out.println("left=" + visible(left));
        System.out.println("right=" + visible(right));
        System.out.println("sameLine=" + visible(sameLine));
        System.out.println("zero=" + visible(zero));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockMarginDemo.java
java TextBlockMarginDemo
~~~

**Exact stdout** (each `.` in the output below represents **one space** in the original string):

~~~text
aligned=A\n..B\n
left=....A\n......B\n
right=A\n..B\n
sameLine=A\n..B
zero=................A\n..................B\n
~~~

### Explanation of Each Case

**`aligned` – closing delimiter aligned with A.** Line A and the closing delimiter have 16 spaces, B has 18 ⇒ `m = 16`. The string is `"A\n  B\n"`. B keeps two leading spaces, and there is a trailing `\n` because the closing delimiter follows a line terminator.

**`left` – closing delimiter shifted left by four columns.** The closing-delimiter line's indentation is 12 ⇒ `m = 12`. A keeps four spaces and B keeps six spaces. The string content **has changed**, even though the two lines A and B did not move.

**`right` – closing delimiter shifted right.** Line A has only 16 spaces, less than the closing delimiter's 18 ⇒ `m` remains 16. The result is **identical to `aligned`**, losing no extra white space. This case is easy to misread by eye.

**`sameLine` – closing delimiter on the same line as B.** There is no standalone closing-delimiter line as an anchor. A and B determine `m = 16`, so `A` has no leading white space left and `B` keeps two spaces. After B there is **no `\n` character** because the closing delimiter immediately follows B.

**`zero` – closing delimiter at the start of the source line.** The closing-delimiter line has 0 spaces ⇒ `m = 0`. All 16/18 spaces before A/B are preserved, along with a trailing `\n`. Use this when you genuinely need to keep all indentation, while understanding that moving the closing delimiter merely "to look tidy" can alter data.

### Why Do Runnable Code Examples Matter?

In programming text, one or two spaces can carry meaning. If you embed structured YAML, Python code, a column-aligned document snippet, or a string used for exact-match testing, the difference between `"A\n  B\n"` and `"    A\n      B\n"` is a **data** difference, not just a display difference.

When reviewing Java code changes, moving the closing `"""` line should be evaluated as a change that can affect the **compiled string value**.

## 5. Distinguishing Indentation from the Trailing Newline

Separate **two questions**:

1. Which leading spaces are stripped? → Check the **minimum indentation anchor**, which can be determined by the closing-delimiter line.
2. Is there an `\n` at the end of the `String`? → Check whether **the closing delimiter follows a line terminator or sits immediately after the final content**, or whether a line-continuation escape is present.

Illustrative results:

~~~java
String withNewline = """
        red
        blue
        """;

String withoutNewline = """
        red
        blue""";

String escapedNewline = """
        red
        blue\
        """;
~~~

This is a **snippet placed inside a method**, not a standalone program. The results are respectively:

- `withNewline`: `"red\nblue\n"`.
- `withoutNewline`: `"red\nblue"`; the closing delimiter is on the same line as `blue`, with no trailing `LF`.
- `escapedNewline`: `"red\nblue"`; the `\` immediately before the line break **continues the line**, eliminating the trailing newline while still keeping the separate closing-delimiter line as the indentation anchor.

**`\` line continuation** is useful when you want to control white space using a separate closing-delimiter line while **omitting the trailing `\n`**. It is processed during the escape step after Java has computed and stripped incidental indentation.

### Runnable Program to Verify Newlines

Save as **`TextBlockEndingsDemo.java`**:

~~~java
public class TextBlockEndingsDemo {
    static String visible(String text) {
        return text.replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String normal = """
                red
                blue
                """;

        String sameLine = """
                red
                blue""";

        String escaped = """
                red
                blue\
                """;

        System.out.println(visible(normal));
        System.out.println(visible(sameLine));
        System.out.println(visible(escaped));
        System.out.println(normal.endsWith("\n"));
        System.out.println(sameLine.endsWith("\n"));
        System.out.println(escaped.equals(sameLine));
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 TextBlockEndingsDemo.java
java TextBlockEndingsDemo
~~~

~~~text
red\nblue\n
red\nblue
red\nblue
true
false
true
~~~

Note: the `\` at the end of the source line in `blue\` is **Java escape syntax**, not a literal backslash character to be kept in the resulting `String`. `escaped.equals(sameLine)` is `true` here because both strings contain `red`, one newline, and `blue`.

### Effect of the Same-Line Closing Delimiter Case

If you close on the same line as the last character, you **can no longer use the closing delimiter's position on an empty line to preserve extra indentation**. For example:

~~~java
String value = """
        red
        blue""";
~~~

The two lines `red` and `blue` establish the minimum margin themselves; the snippet above yields `"red\nblue"`. When you need both to preserve some leading spaces and omit the trailing newline, you can use a separate closing-delimiter line together with the line-continuation escape:

~~~java
String value = """
            red
            blue\
        """;
~~~

This is **another independent illustrative snippet**, in which the two content lines are indented 12 spaces and the closing-delimiter line is indented 8 spaces ⇒ after stripping 8, each line retains **4 spaces**. The equivalent string is `"    red\n    blue"`, **with no trailing newline**.

## 6. Blank Lines, Trailing White Space, and Processing Order

### 6.1. A blank line in the middle is not a minimum-margin anchor

~~~java
String poem = """
        first

          second
        """;
~~~

The empty line between `first` and `second` does not force the minimum indentation to 0. In this example, the compiler strips 8 spaces from the content lines and the closing delimiter; the result is `"first\n\n  second\n"`.

If you insert invisible spaces on a blank line between lines, do not rely on them as meaningful content. Under text block rules, trailing white space on every line is stripped during processing. When exact data verification is needed, compare the actual string rather than just looking at the editor.

### 6.2. Trailing white space is not preserved just because it was typed in source

In text blocks, invisible spaces and tabs at the **end of a source line** are normally stripped when the compiler removes incidental white space. When you genuinely need to preserve a trailing space in the string, use the `\s` escape:

~~~java
String text = """
        code\s
        next
        """;
~~~

After processing, the result is `"code \nnext\n"` (**one space** between `code` and the newline). Because `\s` is translated into a space character **after** incidental indentation removal, the space you want to keep is not treated as trailing white space at stripping time.

There is no need to insert `\s` for every space: it is only appropriate when the content genuinely requires a trailing space. For JSON/YAML/SQL, prefer producing clear output and testing the exact required data format.

### 6.3. Tabs and spaces do not share the same visual width

The compiler computes indentation by **the count of white space characters**, not by the number of columns a tab occupies in an editor. One tab counts as one character, not automatically 4 or 8 spaces.

When some lines use tabs and others use spaces, the stripped margin may not match what you see visually. Therefore:

- Use **one consistent indentation style** for text block content and the closing-delimiter line.
- Avoid "eyeball alignment" between tab-indented lines and space-indented lines.
- You can enable related compiler warnings with `javac -Xlint:text-blocks` to get warnings about suspicious white space situations. This is a diagnostic aid, not a substitute for string comparisons in tests.

## 7. Practical Example: Preserving Intentional Indentation

Suppose you need a configuration snippet with relative indentation:

~~~java
String yaml = """
        service:
          enabled: true
          replicas: 2
        """;
~~~

The closing-delimiter line aligns with `service:`; `m` equals the indentation of `service:`. Result:

~~~yaml
service:
  enabled: true
  replicas: 2
~~~

The two spaces before `enabled` and `replicas` are **essential indentation**, remaining intact after Java removes the common incidental indent.

If an API requires the entire YAML block to be **indented by four additional spaces** to sit inside a larger document, you can **keep the closing-delimiter line at a smaller indent than the content** instead of embedding hidden spaces into each string:

~~~java
String yaml = """
            service:
              enabled: true
              replicas: 2
        """;
~~~

The content lines are indented 4 characters deeper than the closing-delimiter line, so the result keeps **4 spaces before `service:`** and **6 spaces before the child keys**:

~~~text
    service:
      enabled: true
      replicas: 2
~~~

There is no contradiction: Java strips the common indentation, while the extra indentation intentionally created by the author is preserved.

**Protocol warning:** When text has a schema (JSON, YAML, SQL, HTML, etc.), use a proper parser/serializer or configuration API when data validity must be guaranteed, and avoid concatenating untrusted data directly into SQL. A text block is a **way to represent a `String`** in source code; it does not validate YAML/JSON syntax and does not escape input values.

## 8. Common Misconceptions

| Misconception / Action | Actual Effect | Correct Understanding |
| --- | --- | --- |
| "Only content lines determine indentation." | A closing-delimiter line **on its own line** can be the smallest margin. | Include the final white-space line before `"""` when determining `m`. |
| "Moving `"""` to the right always strips more spaces." | If a content line is less indented, `m` does not change. | The stripped amount is the **min** of participating lines. |
| "Moving `"""` to the left only makes code look ugly." | It can preserve extra spaces in the `String`. | Check the string value whenever reformatting code. |
| "The opening `"""` defines the reference margin." | The opening delimiter's position does not directly determine `m`. | Margin is determined from the content and the relevant closing-delimiter line. |
| "`"""` on the same line as the final content has the same margin role as on its own line." | There is no separate final line as an anchor; the trailing newline is also usually omitted. | Distinguish same-line and own-line cases. |
| "A closing delimiter at column 0 always yields a string with no spaces." | Usually `m = 0`, preserving **all** leading white space. | Choose column 0 only when preserving original indentation is intended. |
| "An empty blank line in the middle makes `m = 0`." | Intermediate blank lines are not used to lower the minimum that way. | Compute from content lines and the eligible final line. |
| "`\s` gets stripped just like trailing spaces in source." | Escapes are translated after indentation stripping. | Use `\s` when trailing spaces are genuinely needed. |
| "A tab counts as 4 or 8 spaces in the algorithm." | The compiler counts white space characters. | Keep a consistent indentation convention. |
| "Text blocks automatically have no trailing newline." | Closing on its own line after content normally **has** a trailing `\n`. | Place the closing delimiter on the final content line or use line continuation. |
| "Calling `stripIndent()` again is always harmless." | It is a new transformation on the already created `String` and can change the result. | Call it again only if the application actually intends to process indentation. |

## 9. How to Test to Avoid Invisible Discrepancies

In tests or libraries requiring an exact match, test the **final `String` value**:

~~~java
String actual = """
        alpha
          beta
        """;
String expected = "alpha\n  beta\n";
System.out.println(actual.equals(expected)); // true
~~~

This is an **illustrative snippet placed inside a method**. Checking with `String.equals` ensures both spaces and newlines are right. For structured text blocks, you can add checks for length, line count, or compare against a canonical output document.

If you want to visualize white space while debugging, use:

~~~java
static String visible(String value) {
    return value.replace(" ", "·").replace("\n", "\\n");
}
~~~

The method above is strictly an **inspection tool**. The `·` mark is an illustrative symbol, not a real space. If logs contain sensitive data, avoid printing the entire content just to inspect white space.

### Review Checklist

- [ ] Does the text block use stable Java 15+ syntax; does the project target JDK 17+ as in the examples?
- [ ] Is the closing-delimiter line on its own line or on the last content line?
- [ ] Which content line has the least leading white space?
- [ ] Is the closing-delimiter line's indentation smaller than that level?
- [ ] Is the indentation **intended to be kept** preserved after computing `m`?
- [ ] Does the string have or omit a trailing `\n` as required by the contract?
- [ ] Are `\s` or `\` line-continuation escapes needed?
- [ ] Are blank lines, trailing white space, and tabs/spaces consistent?
- [ ] If a formatter moves `"""`, will tests detect a changed `String`?
- [ ] For config, HTML, JSON, or SQL, are parsing/validation and input handling correct?

## 10. Practice Exercises

1. Given A indented 10 spaces, B indented 13 spaces, and the closing delimiter on its own line indented 8 spaces, calculate `m` and the remaining leading spaces. Try moving the closing delimiter to column 10 and column 14.
2. Create the text block `"one\ntwo\n"` with a separate closing-delimiter line. Then create `"one\ntwo"` in **two ways**: closing delimiter on the final content line and trailing `\` escape, and verify with `equals`.
3. Copy `TextBlockMarginDemo` and shift only the closing delimiter of `left` two spaces to the right. Predict the new string before running.
4. Write two text blocks with the same content lines, one closed at column 0 and one closed at the same level as the content lines. Print with `visible` to compare.
5. Insert a blank line between A and B; explain why it does not necessarily make `m = 0`. Add spaces to the end of a line and observe whether they are preserved.
6. Create a YAML snippet with a child block indented by two spaces. Use the closing delimiter's position to preserve four extra spaces for the whole block. Compare against the expected string.
7. Try mixing tabs and spaces in a text block, enable `-Xlint:text-blocks`, and observe the warning; fix it to be consistent.
8. Explain why a change that only moves the position of `"""` can break a snapshot test, even though the human eye sees the same text.

## 11. Official Documentation

- [Java Language Specification SE 25 – §3.10.6, Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): definition of opening/closing delimiters, line terminator transformation, incidental white space, and escape sequences.
- [Oracle – Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): examples of closing-delimiter placement, preserving white space, and trailing newlines.
- [JEP 378 – Text Blocks](https://openjdk.org/jeps/378): semantics of text blocks standardized since Java 15.
- [Java SE 17 String API – `stripIndent()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#stripIndent()): rules for incidental indentation removal at the API level.

**Key takeaway:** The closing `"""` line does more than mark the end. **When on its own line**, the white space before the closing delimiter can become the minimum margin, determining how many leading spaces Java strips across the entire text block. Placing the closing delimiter to the left usually **preserves more spaces**, while placing it to the right past the smallest margin usually has no effect; placing it on the same line as the last content also affects the trailing newline. Understanding this rule helps write and maintain multiline strings accurately in modern Java.