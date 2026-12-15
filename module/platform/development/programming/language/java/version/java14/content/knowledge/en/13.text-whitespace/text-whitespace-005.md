# Blank Lines, Tabs, and Trailing White Space in Java Text Blocks

## 1. Objectives and Applicable Java Versions

A text block is a `String` literal form using triple double quotes `"""` to write multiline text. Java **does not preserve every space, tab, and line break literally from the source**: the compiler performs several normalization steps. This lesson focuses on three topics:

1. **Blank lines:** How are blank lines in the middle, beginning, and end of a text block kept or removed?
2. **Tabs:** How does a physical tab character in a Java file differ from the `\t` escape? What happens when mixing tabs and spaces in indentation?
3. **Trailing white space:** Why are invisible spaces or tabs at the end of a source line stripped, and how do you keep white space characters that are genuinely part of the data?

Basic example:

~~~java
String greeting = """
    Xin chào,
    Java!
    """;
~~~

The result is equivalent to `"Xin chào,\nJava!\n"`. Leading white space used for code layout is stripped; the newline before the closing delimiter becomes part of the string.

**Version note:** Text blocks have been a **standard feature since Java 15 (JEP 378)**. Java 14 had text blocks in preview form, which is only historical development context. All runnable code in this lesson uses **Java 17+**, requires no `--enable-preview`, and teaches only syntax still used in modern Java.

## 2. Processing Order Is the Key

According to Java Language Specification §3.10.6, the compiler constructs a text block value in **three sequential steps**:

| Step | What the compiler does | Consequence |
| --- | --- | --- |
| 1. Normalize line terminators | Converts physical CRLF and CR into LF (`\n`) | Content does not depend on the editor's or OS's line-ending convention |
| 2. Strip incidental white space | Removes unnecessary common indentation and physical trailing white space, like `String.stripIndent()` | The text block does not literally include the white space used to align code |
| 3. Translate escapes | Processes `\t`, `\s`, `\n`, and line-continuation escapes | Escapes are translated after white-space removal, so they can introduce intentional tabs/spaces |

~~~text
Text block content in .java file
          |
          v
   CRLF / CR  --> LF
          |
          v
   Remove incidental indentation and trailing white space
          |
          v
   Translate escape sequences (\t, \s, \n, \ + newline)
          |
          v
    Runtime String value
~~~

**Most common confusion:** In source, `\t` consists of a backslash and the letter `t`; during indentation processing it is **not yet a real tab**. Likewise, `\s` is not yet a real space when the compiler strips trailing white space. Only in the final step do these two escapes become white space characters.

### Text block opening syntax

A text block must have a line terminator after the opening `"""`:

~~~java
// Valid:
String s = """
    A
    """;

// Invalid: opening delimiter and content are on the same line.
// String wrong = """A""";
~~~

The mandatory LF **immediately after the opening delimiter** serves only as a syntactic separator and **does not make the string start with `\n`**. If a blank line is needed at the start of the value, an actual blank line must be added after the opening line.

## 3. Blank Lines in the Middle of Content

~~~java
String lines = """
    alpha

    beta
    """;
~~~

The value has the exact escape representation:

~~~text
alpha\n\nbeta\n
~~~

Here `\n` in the explanation is a **visual notation** for one LF, not two characters stored in the string. The blank line between `alpha` and `beta` is preserved:

- The first LF terminates the `alpha` line.
- The second LF represents the blank line in the middle.
- The final LF follows `beta` because the closing `"""` is on its own line.
- `lines.length()` equals `12`: `alpha` (5) + two LFs (2) + `beta` (4) + LF (1).

**Blank lines are not deleted just because the compiler removes incidental white space.** Spaces/tabs sitting alone on a blank line may be stripped, but the newline character that creates that blank line is preserved.

### 3.1. Blank lines containing only spaces or tabs

In an editor, two situations may look identical:

~~~text
alpha
[line with completely no characters]
beta
~~~

and

~~~text
alpha
[line containing 4 spaces and 1 tab]
beta
~~~

The `[ ... ]` markers above are **diagram annotations**, not Java code. Both kinds of lines can become empty lines in the text block value: **physical white space on the blank line is stripped**, yet one LF still represents that line boundary.

A completely empty line is **not treated as a line with 0 indent that breaks the common indentation** of content lines. Otherwise, every blank line would nullify indentation stripping; Java is designed to prevent that.

### 3.2. Trailing blank line

~~~java
String endBlank = """
    x

    """;
~~~

The result is `"x\n\n"` and `endBlank.length() == 3`. There are two LFs: one ending the line containing `x`, and one representing the final blank line.

Conversely:

~~~java
String noEnd = """
    x""";
~~~

`noEnd` is just `"x"` with length `1`. A closing delimiter on the same line as the last character does not generate a trailing LF.

### 3.3. Leading blank line

~~~java
String startBlank = """

    alpha
    """;
~~~

The actual string is `"\nalpha\n"`. The mandatory LF of the opening delimiter does not count as content; the **additional blank line afterward** creates the first LF in the value.

## 4. How Does Common Indentation (*Incidental Indentation*) Relate?

Consider:

~~~java
String html = """
        <ul>
            <li>Java</li>
        </ul>
        """;
~~~

The `<ul>` and `</ul>` lines have 8 leading spaces in source; the `<li>` line has 12 spaces. With the closing delimiter aligned at 8 spaces, the compiler strips the common indent, so the equivalent value is:

~~~text
<ul>
    <li>Java</li>
</ul>
~~~

Only the **4 essential spaces** before `<li>` are preserved.

The compiler examines the amount of leading white space on content lines and on the line containing **the closing delimiter on its own line** when computing the indentation level. Blank lines do not force the indent level to zero.

### 4.1. Moving the closing delimiter to preserve extra indentation

~~~java
String indented = """
        first
            second
    """;
~~~

With the closing delimiter shifted left, part of the content lines' indentation is retained in the string. Therefore, changing the position of the closing `"""` can change the `String` value rather than merely changing source formatting.

When the closing delimiter sits **on the same line as the final content**, it creates no separate closing line for indentation calculation, and the content has no trailing LF. When intentionally representing multiline text with a terminating LF, place the closing delimiter on its own line and align consistently.

## 5. A Physical Tab Is Not Equivalent to Four or Eight Spaces

A tab is character U+0009. An editor may display it as 2, 4, 8, or another number of columns; **Java cannot rely on each editor's tab-width setting**.

When computing incidental indentation of a text block, **one physical tab counts as one white space character**, just like one space at the character-counting level—not as the number of columns the editor displays.

Diagram example, where `·` is one space and `⇥` is one real tab:

~~~text
Line A: ················wide    (16 spaces)
Line B: ⇥···short              (1 tab + 3 spaces = 4 white space characters)
~~~

If the minimum indentation in the text block is 4 characters, Java strips 4 leading white space characters: `wide` still has 12 spaces in front of it, while `short` has none left. Two lines can look aligned in an editor yet have **different actual indentation levels**.

**Recommendation:** For text blocks storing SQL, JSON, HTML, emails, or alignment-sensitive text, use **one consistent indentation convention** in source; avoid mixing tabs and spaces whenever possible.

### 5.1. The `\t` escape is safer than physical tabs in data

~~~java
String table = """
    Name\tScore
    Lan\t10
    """;
~~~

The result can be represented as:

~~~text
Name\tScore\nLan\t10\n
~~~

The `\t` notation in the diagram represents **one real tab**. The `\t` escape does not participate in the incidental indentation calculation because the compiler translates escapes only in the final step.

Use the escape when a tab is **desired content**, instead of using invisible physical tab characters for alignment in code.

### 5.2. Trailing tabs

A physical tab at the end of a source line is treated as **trailing white space** and stripped. However:

~~~java
String s = """
    X\t
    """;
~~~

preserves one real tab before LF, because `\t` is decoded after the strip step. The value of `s` is equivalent to `"X\t\n"` and has length `3` characters (X, tab, LF). Only add a trailing tab if the target format genuinely requires it.

## 6. Physical Spaces and Tabs at the End of a Line Are Removed

Consider:

~~~java
String removed = """
    red  
    blue
    """;
~~~

**Note:** The `red` line in the snippet above has **two physical spaces immediately after `d`**; they are hard to see and editors may delete them when copying. Java removes them from the text block value.

`removed` is equivalent to `"red\nblue\n"`, length `9` characters. There are no spaces after `red`.

This is **compile-time text block processing**, not a rule that Java automatically strips trailing white space from every `String`:

~~~java
String normal = "red  ";
System.out.println(normal.length()); // 5, because the two spaces remain.
~~~

Reason for stripping source trailing white space: spaces/tabs at line ends are invisible, easily altered accidentally by editors or formatters, and often merely editing artifacts.

### 6.1. Preserving intentional spaces with `\s`

Java supports the `\s` escape to represent **a single space character**. Because it is decoded after incidental white space removal, it helps preserve trailing spaces:

~~~java
String kept = """
    red  \s
    green\s
    """;
~~~

Visualized result with `·` representing one space and `\n` representing LF:

~~~text
red···\ngreen·\n
~~~

Explanation:

- After `red`, there are **two physical spaces before the `\s` escape** plus **one space produced by `\s`** → **3 spaces** total.
- After `green`, there is only one `\s` → **1 space**.
- Closing delimiter on its own line → trailing LF present.
- `kept.length()` is `14`.

The two source spaces before `\s` are not considered trailing white space because the source line ends with the character `s` of the escape, not with spaces. The compiler translates `\s` into a space **after** the strip step.

If you want multiple spaces without relying on source spaces, you can place multiple `\s` escapes consecutively; prefer a presentation clear enough that readers know the intended length.

### 6.2. Other ways to preserve trailing white space

- Use `\t` when a **trailing tab** is real data; the escape is translated after stripping.
- `\040` remains a valid space escape in Java, though `\s` is usually clearer when preserving spaces.
- You can use a marker character and `replace` it after creating the text block, though that is usually more cumbersome than `\s` and requires ensuring the marker cannot legitimately appear in the data.

**Do not use `\u0020` to bypass trailing white space stripping.** Unicode escapes are translated very early when reading source code, so the resulting space can still be treated as physical white space. `\s` differs in that it is decoded during the text block escape phase.

### 6.3. Do not use `trim()` to "fix" every text block

Calling `trim()` or `strip()` at runtime can also delete **essential** LFs or spaces at the beginning/end of the entire string, not just source incidental white space. Call them only when the data contract genuinely requires stripping leading/trailing white space from the value.

## 7. Controlling the Final LF Character

When the closing delimiter is on its own line:

~~~java
String withFinalLf = """
    red
    blue
    """;
~~~

the result has a trailing LF: `"red\nblue\n"`.

There are two ways to produce `"red\nblue"` **without a trailing LF**:

~~~java
String inlineClose = """
    red
    blue""";

String lineContinued = """
    red
    blue\
    """;
~~~

In `inlineClose`, the closing `"""` sits immediately after `blue`, so there is no final line terminator in the content. In `lineContinued`, the backslash **immediately before the line terminator** creates a line-continuation escape; that `\` and line terminator produce no characters in the value.

Do not place other characters after a line-continuation backslash and expect it to remain valid. When you want a **literal** backslash in the value, use the `\\` escape, not line continuation.

## 8. Runnable Java 17+ Example and Exact Stdout

To make white space characters visible, the program converts:
- each space to `·`;
- a real tab to the visible sequence `\t`;
- a real LF to the visible sequence `\n`;
- a backslash to `\\` to distinguish it from escape notation.

Save the entire contents to **`TextBlockWhitespaceDemo.java`**:

~~~java
public final class TextBlockWhitespaceDemo {
    private static String visible(String text) {
        return text.replace("\\", "\\\\")
                   .replace(" ", "·")
                   .replace("\t", "\\t")
                   .replace("\n", "\\n");
    }

    private static void show(String label, String text) {
        System.out.println(label + ": [" + visible(text) + "] length=" + text.length());
    }

    public static void main(String[] args) {
        String blank = """
            alpha

            beta
            """;
        String blankEnd = """
            x

            """;
        String trailingRemoved = """
            red  
            blue
            """;
        String trailingKept = """
            red  \s
            green\s
            """;
        String escapedTabs = """
            A\tB
            C\tD
            """;
        String noFinal = """
            red
            blue""";
        String continued = """
            red
            blue\
            """;

        show("Blank", blank);
        show("Blank-end", blankEnd);
        show("Trailing removed", trailingRemoved);
        show("Trailing preserved", trailingKept);
        show("Tabs", escapedTabs);
        show("No final LF", noFinal);
        show("Backslash line continuation", continued);
        System.out.println("NoFinal equals Continued: " + noFinal.equals(continued));
    }
}
~~~

The `red` line in `trailingRemoved` has **two intentional trailing spaces**; an editor might trim them automatically. That **does not change the program output** because the compiler strips those spaces anyway.

Compile/run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 --release 17 TextBlockWhitespaceDemo.java
java TextBlockWhitespaceDemo
~~~

**Exact verified stdout** (the `\n` and `\t` in the output are two visible characters produced by `visible`):

~~~text
Blank: [alpha\n\nbeta\n] length=12
Blank-end: [x\n\n] length=3
Trailing removed: [red\nblue\n] length=9
Trailing preserved: [red···\ngreen·\n] length=14
Tabs: [A\tB\nC\tD\n] length=8
No final LF: [red\nblue] length=8
Backslash line continuation: [red\nblue] length=8
NoFinal equals Continued: true
~~~

### 8.1. Explaining the Output Lines

1. `Blank`: There are **two LFs between `alpha` and `beta`**, showing the blank line is kept; the final LF comes from the closing delimiter on its own line.
2. `Blank-end`: The trailing blank line adds one extra LF.
3. `Trailing removed`: The two trailing spaces on the `red` line in source are stripped.
4. `Trailing preserved`: `\s` keeps the intended number of spaces; the `·` symbol lets us count them.
5. `Tabs`: The two `\t` escapes have become real tabs. Each tab has `length` equal to 1 UTF-16 unit, not multiple spaces.
6. `No final LF`: The closing delimiter immediately after `blue` leaves the string with no trailing LF.
7. `Backslash line continuation`: `\` at the end of the `blue` line suppresses the LF, producing the same value.
8. Comparing with `equals` yields `true` because the two ways of omitting the trailing LF are equivalent.

### 8.2. Lint Helps Detect Hard-to-See White Space

If you want compiler warnings about text block formatting:

~~~bash
javac -encoding UTF-8 --release 17 -Xlint:text-blocks TextBlockWhitespaceDemo.java
~~~

If the source still contains physical trailing spaces, the compiler may warn `trailing white space will be removed`. For indentation lines mixing tabs and spaces inconsistently, the warning may be `inconsistent white space indentation`.

These are **compiler warnings**, not runtime exceptions; when the text block is valid, the program still compiles successfully. Do not rely on warnings as a substitute for unit tests on `String` contents.

## 9. Testing White Space Accurately in Applications

### 9.1. Use `equals` against a string with explicit escapes

~~~java
String actual = """
    one

    two
    """;

String expected = "one\n\ntwo\n";
System.out.println(actual.equals(expected)); // true
~~~

This is an illustrative snippet placed inside a method. Direct comparison catches extra or missing LFs that a terminal does not clearly reveal.

### 9.2. Use `length()` and `charAt()`

~~~java
String data = "A\tB\n";
System.out.println(data.length());        // 4
System.out.println((int) data.charAt(1));  // 9: tab U+0009
System.out.println((int) data.charAt(3));  // 10: LF U+000A
~~~

`String.length()` counts UTF-16 code units; in this ASCII-only example, every printable or control character has length 1. Therefore a real tab is **not** counted as four or eight spaces.

### 9.3. Splitting lines without losing trailing empty segments

~~~java
String data = "a\n\nb\n";
String[] parts = data.split("\n", -1);
System.out.println(java.util.Arrays.toString(parts));
// [a, , b, ]
~~~

The `-1` parameter retains trailing empty elements; omitting it can cause you to lose track of a trailing LF while debugging.

### 9.4. Distinguishing text block stripping from `stripTrailing()`

~~~java
String ordinary = "abc  ";
System.out.println(ordinary.length());                 // 5
System.out.println(ordinary.stripTrailing().length()); // 3
~~~

`stripTrailing()` is a **method called at runtime**. Text block incidental white space processing occurs **when creating the literal**, and does not affect every `String` or strings concatenated later.

## 10. Common Mistakes

| Misconception | Reality | How to Avoid |
| --- | --- | --- |
| Blank lines in a text block are always deleted | Blank-line count is kept; physical white space on blank lines is stripped | Check the `\n\n` representation |
| The LF after opening `"""` is the string's first LF | It is a required part of the opening syntax | Add a content blank line if a leading LF is desired |
| A closing delimiter on its own line adds no LF | The LF before the closing delimiter is content | Use `equals` to verify trailing LF |
| A closing delimiter on the same line as the last text still adds an LF | No LF is generated automatically after the last character | Place the closing delimiter appropriately |
| A tab always equals 4 spaces | Physical tabs count as one character during indent processing | Do not mix tabs and spaces |
| Physical trailing tabs at line ends are always preserved | Treated as trailing white space | Use `\t` when a tab is data |
| Physical trailing spaces at line ends remain | Stripped by the compiler in text blocks | Use `\s` to preserve them |
| `\s` gets stripped like a real space | The escape is translated after the stripping step | Keep the exact spaces needed |
| `\u0020` substitutes for `\s` to keep spaces | Unicode escapes are processed early | Use `\s` |
| `trim()` only strips incidental indentation | It can strip leading/trailing data characters | Trim only according to the input contract |
| `println` is enough to check space counts | Terminals hide trailing white space | Use `visible` and `length` |
| Java 14 preview must be enabled | Text blocks have been standard since Java 15 | Use Java 17+ normally |

## 11. Exercises and Answers

### Exercise 1 — Count newline characters

~~~java
String s = """
    A

    B

    """;
~~~

**Question:** Value and length?

**Answer:** `"A\n\nB\n\n"`, containing two letters and four LFs, total length **6**.

### Exercise 2 — Keep exactly three trailing spaces on a line

In text block source, produce the line `ID: 1` followed by **three spaces** and an LF. Do not rely on a lone physical space at the end.

**Answer:**

~~~java
String s = """
    ID: 1  \s
    """;
~~~

After `ID: 1` are two spaces before the escape and one space generated by `\s`: `"ID: 1   \n"`.

### Exercise 3 — How long is a tab?

~~~java
String s = """
    A\tB
    """;
~~~

**Answer:** `s.length() == 4` because it has `A`, tab, `B`, LF. `s.charAt(1) == '\t'` is `true`.

### Exercise 4 — Write two ways without a trailing LF

Required exact string `"red\nblue"`.

**Answer:**

~~~java
String first = """
    red
    blue""";

String second = """
    red
    blue\
    """;
~~~

Both variables have the same content; the second form keeps the closing delimiter on its own line.

### Exercise 5 — Why does a blank line not break the indentation level?

A text block has `<p>`, a blank line, and `</p>`; the content lines share eight common spaces in source.

**Answer:** A blank line is not treated as a zero-indent line for deciding how much incidental white space to strip. The compiler still removes the eight common spaces while **preserving the LF** of the blank line. The value has two LFs between `<p>` and `</p>`.

## 12. Summary

- **Blank lines**: preserve LF count, while removing unnecessary physical spaces/tabs on blank lines.
- **Indentation**: removes the common source indent; closing-delimiter placement affects the result.
- **Physical tabs**: counted per character, not by editor display width; avoid mixing with spaces.
- **Physical trailing white space**: stripped; to keep data spaces/tabs, use **`\s` / `\t`**.
- **Order matters**: normalize CR/LF → strip incidental white space → translate escapes.
- **Trailing LF**: same-line closing delimiter, own-line closing delimiter, and line-continuation escape produce different results.
- Verify with `equals`, `length`, `charAt`, and hidden-character visualizers when exact data accuracy is required.
- All rules covered here are **standard in Java 15+** and stable on Java 17+.

**Official documentation:**
- [Java SE 17 Language Specification — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6).
- [Java SE 17 Language Specification — §3.10.7 Escape Sequences](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.7).
- [Oracle Java SE 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html).
- [OpenJDK JEP 378 — Text Blocks (Java 15)](https://openjdk.org/jeps/378).