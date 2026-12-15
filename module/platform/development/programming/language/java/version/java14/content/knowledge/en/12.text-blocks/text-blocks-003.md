# Triple Double-Quote Delimiters in Java Text Blocks

## Objectives

A **text block** is a way to write a `String` value using **three consecutive double quotes** (`"""`) at the start and end. This syntax is especially useful when source code needs to contain multiple lines of text, HTML, JSON, SQL, or another code snippet with many `"` characters, instead of concatenating multiple string literals with `+` and `\n`.

The most important point: **the opening triple double quotes and closing triple double quotes play different roles**, especially regarding the first newline, the final newline, and indentation whitespace. Understanding the delimiters accurately lets you control the exact `String` value Java produces.

After this lesson, you will be able to:

- Identify the **opening delimiter** `"""` and **closing delimiter** `"""`, including the mandatory newline rule after the opening delimiter.
- Distinguish placing the closing delimiter **on its own line** versus **immediately after the last content character**, accurately predicting the trailing `\n`.
- Understand why a single `"` or pair `""` can be written directly inside a text block, while **three consecutive quotes `"""`** in content require proper escaping.
- Analyze the effect of the closing delimiter's position on **incidental indentation**, trailing spaces, and the actual string value.
- Compile and run **Java 17+** examples and avoid common syntax errors.

**Java version:** Text blocks were standardized in **Java 15** under [JEP 378](https://openjdk.org/jeps/378). Although this topic sits in the Java 14 track, the material is presented using the **standard syntax applicable to modern Java**. Examples run with `javac --release 17`; `--enable-preview` is not needed and preview-only rules are not used.

## 1. Complete Structure of a Text Block

Typical form:

~~~java
String message = """
    Hello,
    Java!
    """;
~~~

This is a valid Java expression; it has **type `String`**. There are three parts:

1. **Opening delimiter**: the trio of `"""` immediately after `=`.
2. **Content**: the characters after the opening delimiter's line terminator, spanning one or more lines of content.
3. **Closing delimiter**: the trio of `"""` at the end, followed by the statement's `;`.

The JLS specification can be summarized structurally as:

~~~text
""" [permitted whitespace] <line terminator>
<content, which may include line breaks>
"""
~~~

The `<line terminator>` and `<content>` tokens in the block above are **explanatory notation only**, not literal Java source code to copy verbatim.

### Opening Delimiter: Triple Double Quotes + Mandatory Line Break

Exact definition of the **opening delimiter**:

- Starts with **exactly three consecutive `"` characters**.
- May be followed by **zero or more permitted whitespace characters** before the line break (space, tab, form feed).
- **Must end with a line terminator**: LF, CR, or CRLF. Content characters must not be placed immediately after `"""` on the opening line.
- **The line terminator after the opening delimiter does not automatically become a leading `\n` in the content**. Content begins **after** that line terminator.

Valid example:

~~~java
// VALID: content starts on the next line.
String ok = """
    first
    second
    """;
~~~

The following examples are **invalid** and shown to illustrate the rules—do **not** put them into the runnable Java 17 program later:

~~~java
// WRONG: no newline after the opening delimiter.
String wrong1 = """Hello""";

// WRONG: content "Hello" is on the opening line.
String wrong2 = """Hello
    world
    """;

// WRONG: a comment right after the opening delimiter is not permitted whitespace.
String wrong3 = """ // comment
    Hello
    """;
~~~

Having a few spaces after `"""` in source code before the line break **is still valid**. However, for consistency and to avoid invisible spaces, place the opening delimiter **at the end of the declaration line** and break the line immediately.

> **Remember:** There is no such thing as `"""Hello"""` as a valid single-line text block. If you only need a short single-line string, use a regular string literal: `"Hello"`.

## 2. Closing Delimiter: Triple Double Quotes Mark Where Content Ends

The **closing delimiter** is the trio `"""`. Content stops **immediately before the first double quote of the closing delimiter**. Because where you place the closing delimiter determines which characters belong to the content, two similar-looking pieces of code can yield different strings.

### 2.1. Closing Delimiter on Its Own Line: Keeps Trailing `\n`

~~~java
String withNewline = """
    A
    B
    """;
~~~

The actual value, after stripping incidental source-code indentation, is equivalent to:

~~~java
String withNewline = "A\nB\n";
~~~

Both lines `A` and `B` have a newline after them. The newline after `B` belongs to the **content**, because the closing delimiter sits on the following line.

When creating multiline JSON/HTML/SQL, this style is often easy to read because it aligns the closing delimiter with the content margin; **deliberately** accept the trailing `\n` or strip it when the contract requires.

### 2.2. Closing Delimiter Immediately After the Last Character: No Trailing `\n`

~~~java
String withoutNewline = """
    A
    B""";
~~~

Equivalent to:

~~~java
String withoutNewline = "A\nB";
~~~

Here the closing delimiter appears immediately after `B`, so there is no line terminator between `B` and the closing delimiter. This **does not remove** the newline between `A` and `B`; it only avoids including the **final** newline in the string.

Comparison:

| Text Block Source | Processed `String` Value | Trailing LF? |
|---|---|---|
| Opening `"""`, line `A`, line `B`, closing `"""` on its own line | `"A\nB\n"` | **Yes** |
| Opening `"""`, line `A`, `B"""` closing on the `B` line | `"A\nB"` | **No** |
| Opening `"""`, next line immediately closing `"""` | `""` | **No** |

The table describes **delimiter positions**, not compilable Java code snippets inside table cells.

### 2.3. Empty Text Blocks Are Also Valid

~~~java
String empty = """
    """;
~~~

The value of `empty` is `""`, with length `0`. The opening delimiter must still end with a newline; no content line lies between the opening line and the closing line.

If you add an **actual blank line** before the closing delimiter, the number of newline characters included in the result changes. Do not rely solely on counting visible lines in the editor; verify the string with `length()` or by comparing with `"\n"`.

### 2.4. Closing a Text Block Is Not the End of the Java Statement

In `String text = """ ... """;`, the closing `"""` **only ends the literal**, while `;` ends the Java statement. When a text block appears inside a method call, the `)` or comma outside the literal belongs to the call syntax, not the string content.

~~~java
String name = """
    demo
    """.stripTrailing();

System.out.println(name);
~~~

This snippet is valid because a text block is a `String`, so `String` methods can be invoked right after the closing delimiter. However, **`stripTrailing()` can alter the trailing newline**, so do not use it as a substitute for understanding closing delimiter placement.

## 3. Double Quotes Inside Content

### 3.1. One or Two `"` Characters Do Not Need Escaping

In a regular string literal, `"` must be written as `\"`. In a text block, ordinary double quotes do not need escaping:

~~~java
String json = """
    {
      "id": "A-1",
      "active": true
    }
    """;
~~~

The `"` characters surrounding property names and JSON values **are content**, and do not terminate the text block. This makes JSON, HTML attributes, and Java code snippets embedded inside a `String` much easier to read than legacy concatenated strings.

Equivalent but harder-to-read example:

~~~java
String json = "{\n" +
        "  \"id\": \"A-1\",\n" +
        "  \"active\": true\n" +
        "}\n";
~~~

Both produce a `String` containing JSON; a text block **does not automatically parse, validate, or escape JSON from input data**. It only produces character content.

### 3.2. Three Consecutive `"""` in Content: Must Be Distinguished from the Closing Delimiter

If you want the inner text to contain **three consecutive double quotes**, you cannot write `"""` directly at will: the Java parser may interpret them as the **closing delimiter**.

The solution is to escape **at least one `"` in the content trio**. The example below compiles and runs on Java 17:

~~~java
String tripleQuote = """
    token: \"""
    """;
~~~

Actual output:

~~~text
token: """
~~~

along with a trailing `\n` because the closing delimiter is placed on its own line.

**Counting explanation:** `\"""` in the source content represents **three `"` characters as data**: the first is written with the `\"` escape, and the next two stand directly. Because of the escape, these three quotes are not mistaken for the closing delimiter.

Another presentation if you want everything explicit is to use appropriate `\"` escapes, but do not automatically escape every single double quote in a text block unnecessarily. What matters is **preventing three consecutive `"` characters in content from being parsed as the literal's closing boundary**.

### 3.3. A Text Block Containing Examples of Other Text Block Syntax

When you want to store a Java source snippet containing `"""` inside a text block, you must escape the triple double quotes located **inside the content**. This frequently happens when writing documentation, code generators, or educational examples.

~~~java
// Illustrative snippet, not a standalone program.
String source = """
    String nested = \"""
        hello
        \""";
    """;
~~~

The `source` string contains **Java code text**; it does not create a "nested text block" at runtime. The outer Java source still has only one text block, and the triple double quotes of the contained code inside the `String` value must be escaped.

## 4. Closing Delimiter Position and Indentation (Incidental Whitespace)

Java processes **incidental indentation** so you can indent code cleanly without forcing all that indentation into the `String`. The position of the closing line helps determine which indentation is **incidental** and which is **actual content**.

Example:

~~~java
String indent = """
        A
          B
      """;
~~~

Here:

- Line `A` is indented **2 spaces** more than the closing delimiter line.
- Line `B` is indented **2 additional spaces** relative to line `A`.
- After Java strips incidental indentation whitespace, the string keeps two spaces before `A` and four spaces before `B`.

To make the spaces visible, you can replace spaces with `·` when printing:

~~~text
··A
····B
~~~

The display lines above are a **visible representation of whitespace**, not literal `·` characters.

### Why Does Closing Delimiter Placement Matter?

When the closing delimiter lies **on its own line**, the indentation level of that line can influence how much incidental whitespace is stripped. Moving the closing delimiter further left can preserve more leading spaces in the content.

When the closing delimiter lies **immediately after the last content**, there is no separate closing delimiter line to participate in determining how much indentation to remove. Therefore, do not treat shifting the closing delimiter as a purely cosmetic change; it can change the `String` value.

### Formatting Advice

Typically, place:

- The opening delimiter at the end of the declaration/call line.
- The text block content indented consistently with the code structure.
- The closing delimiter **on its own line** aligned with the desired text margin, if you want to keep a trailing newline.

If you **do not** want a trailing newline, place the closing delimiter immediately after the last content character. Always verify the string value when alignment matters (e.g., snapshot tests, whitespace-significant file formats).

## 5. Delimiters, Newlines, and Escapes Are Not the Same Thing

### 5.1. Java Normalizes Line Terminators in Content

Java source may use LF (`\n`) or CRLF (`\r\n`) depending on the OS and editor. In a text block, line terminators in the content are **normalized to LF `\n`** per language rules.

This does not mean the result always ends with `\n`; that also depends on **the closing delimiter position** as in Section 2. If you must output a file with protocol- or OS-specific line-ending rules, handle that at the I/O boundary instead of silently relying on source-code formatting.

### 5.2. Trailing Spaces on a Line and the `\s` Escape

By default, Java strips **incidental trailing whitespace** in text blocks. If a trailing space on a line is actually significant, use the `\s` escape to represent an exact space after indentation stripping completes:

~~~java
String trailing = """
    X\s
    """;
~~~

The string value consists of `X`, **one space**, and then `\n`—not `X` followed by the two characters `\` and `s`.

In the runnable example in Section 6, this space is displayed as `·` for visibility:

~~~text
trailing=[X·\n]
~~~

Note: `\s` here is a **Java string escape** supported in text blocks, not a whitespace token in a regex being parsed.

### 5.3. Trailing `\` to Join Content Across Lines

Text blocks support **line continuation**: when `\` is the last character of a content source line, the line break after it is removed from the result:

~~~java
String joined = """
    first \
    second
    """;
~~~

With the lines above, `joined` equals `"first second\n"`: the space before `\` remains, while there is **no** newline between `first` and `second`.

This operation is **different** from placing the closing delimiter immediately after `second`:

- Line continuation with `\` can remove a newline **in the middle** of content.
- Placing the closing `"""` on the last line removes the newline **after the final content character**.

Both are modern syntax; use them only when you intentionally want to control the resulting string.

### 5.4. Text Blocks Are Not Completely Raw Strings

Text blocks reduce the need to escape `"` and newlines, yet **still interpret valid escapes** such as `\n`, `\t`, `\"`, `\\`, `\s`, and line continuation. If the content is a regex pattern or a file path containing many `\` characters, count escapes just as with an ordinary `String`.

Example:

~~~java
String path = """
    C:\\temp\\file.txt
    """;
~~~

The result contains the backslashes of the Windows path, along with a trailing newline because the closing delimiter is on its own line. When writing regex literals, keep the proper number of escape layers (Java source → `String` → regex engine); text blocks do not eliminate that requirement.

## 6. Complete Java 17 Example with Exact Output Verification

Create a file **`TextBlockDelimiterDemo.java`** with the content:

~~~java
public final class TextBlockDelimiterDemo {

    private static String show(String input) {
        return "[" + input.replace(" ", "·").replace("\n", "\\n") + "]";
    }

    public static void main(String[] args) {
        String withNewline = """
            A
            B
            """;

        String withoutNewline = """
            A
            B""";

        String empty = """
            """;

        String quotes = """
            value: "Hi"
            """;

        String tripleQuote = """
            token: \"""
            """;

        String indent = """
                A
                  B
              """;

        String trailing = """
            X\s
            """;

        String joined = """
            first \
            second
            """;

        System.out.println("withNewline=" + show(withNewline));
        System.out.println("withoutNewline=" + show(withoutNewline));
        System.out.println("emptyLength=" + empty.length());
        System.out.println("quotes=" + show(quotes));
        System.out.println("tripleQuote=" + show(tripleQuote));
        System.out.println("indent=" + show(indent));
        System.out.println("trailing=" + show(trailing));
        System.out.println("joined=" + show(joined));
    }
}
~~~

Run commands:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockDelimiterDemo.java
java TextBlockDelimiterDemo
~~~

**Exact output verified with a Java 17 target compiler and runtime execution:**

~~~text
withNewline=[A\nB\n]
withoutNewline=[A\nB]
emptyLength=0
quotes=[value:·"Hi"\n]
tripleQuote=[token:·"""\n]
indent=[··A\n····B\n]
trailing=[X·\n]
joined=[first·second\n]
~~~

**How to read the output representation:**

- `show(...)` **does not print literal newlines**; it turns each real LF character into **two characters** `\` and `n`, each ordinary space into `·`, and wraps the result in `[ ]`.
- Therefore `withNewline=[A\nB\n]` contains **two LFs** in the underlying string, while `withoutNewline=[A\nB]` has only **one LF**.
- `quotes` shows that individual `"` characters in a text block remain data.
- `tripleQuote` demonstrates that `\"""` in Java source produces an actual `"""` sequence in the result.
- `indent` confirms the two and four **meaningful** spaces remaining after incidental indentation is removed.
- `trailing` confirms `\s` produces an actual space at the end of the line.
- `joined` proves line continuation removes the newline between `first` and `second`, while retaining the trailing newline because the closing delimiter is on its own line.

**An equivalence check you can add to `main`:** `withNewline.equals("A\nB\n")` returns `true` and `withoutNewline.equals("A\nB")` also returns `true`. Printing those checks is unnecessary because the program already displays each newline visibly.

## 7. Common Errors with `"""` Delimiters

| Error | Symptom / Cause | Fix |
|---|---|---|
| Writing `"""Hello"""` | Missing line terminator after opening delimiter → compile error | Use `"Hello"` for a single-line string, or open the text block and break the line |
| Placing JSON or HTML right after opening triple quotes | Opening delimiter requires a line break before content | Move content to the next line |
| Writing a `// ...` comment after the opening delimiter on the same line | `//` is not permitted whitespace in the opening delimiter | Place comments outside the text block |
| Forgetting the closing triple quotes | Unterminated literal → parse error | Add `"""` where you want content to stop |
| Moving the closing delimiter from its own line to the end of the last line without checking output | Loses trailing `\n`, potentially affecting snapshots/tests or file output | Decide whether a trailing newline is needed and place the closing delimiter accordingly |
| Shifting the closing delimiter left/right thinking it is harmless formatting | Can change incidental indentation | Use tests displaying whitespace and exact `String` comparisons |
| Escaping every `"` in JSON | Cluttered code, losing the benefit of text blocks | Write single/paired `"` directly; escape when `"""` is needed consecutively |
| Wanting `"""` in content and typing it unescaped | Can terminate the text block early | Escape at least one quote, e.g., `\"""` |
| Assuming text blocks keep all trailing spaces | Compiler strips incidental trailing whitespace | Use `\s` or another intentional mechanism |
| Using trailing `\` when a newline is wanted | Line continuation removes that newline | Omit `\` if an actual newline is desired |
| Thinking text blocks do not process escapes | `\n`, `\t`, `\\`, etc. are still processed | Count Java source escapes properly |
| Using text blocks to build SQL or JSON by concatenating user data | Data is not escaped/validated for the protocol | Use prepared statements for SQL; use a serializer/mapping library for JSON |
| Passing preview flags to use text blocks in Java 17 | Feature has been standard since Java 15 | Use Java 17+ normally without preview flags |

**Tip to avoid confusion:** When an error involves delimiters, first count the **three double quotes**, check whether **the opening line ends with a newline**, and then look at **where the closing delimiter appears**. Only after that examine escapes and whitespace.

## 8. When to Use a Text Block Instead of a Regular String Literal?

**Use a text block** when data is multiline text or contains many `"` characters: sample JSON, HTML, static SQL, long message blocks, documentation, or source code snippets in tests.

**Think twice before using one** for very short strings, especially when you would have to spend a separate opening line and place the closing delimiter beside the last character. For example, `String greeting = "Hi";` is usually more compact and clearer than a multiline text block in source code.

**Consider byte/character exactness** when working with protocols, digital signatures, golden files, hashes, or snapshot comparisons. Text blocks perform indentation and line-terminator normalization steps; edits that look like "reformatting Java" can alter the output value. In those cases, write exact string comparison tests or store external resources outside source code when formatting must be preserved verbatim.

## 9. Self-Check Exercises

**Question 1.** Is this snippet valid?

~~~java
String s = """hello""";
~~~

**Answer:** No. A line terminator must follow the opening delimiter `"""`. If you only need `hello`, use `"hello"`.

**Question 2.** How do the two `String` values below differ?

~~~java
String a = """
    x
    y
    """;

String b = """
    x
    y""";
~~~

**Answer:** `a.equals("x\ny\n")` is `true`; `b.equals("x\ny")` is `true`. The difference is the trailing LF in the string.

**Question 3.** In a text block containing JSON, do you have to write `\"id\"` instead of `"id"`?

**Answer:** No. Individual `"` or paired `""` can appear directly. Only when producing **three consecutive `"""`** inside content do you need to escape so it is not parsed as the closing delimiter.

**Question 4.** What is the length of `String t = """` followed by a newline and immediately `""";` on the next line?

**Answer:** `0`. The opening delimiter's line terminator is part of the opening syntax and does not itself become content.

**Question 5.** Why can `String s = """` with the closing delimiter on its own line produce different leading whitespace than when the closing delimiter is at the end of the last line?

**Answer:** When the closing delimiter is on its own line, that line's indentation participates in the incidental indentation rule; when it is at the end of a content line, indentation is determined from the content lines. Thus both the trailing LF and the number of retained leading spaces can differ.

**Question 6.** To store the exact characters `"""` as text inside a text block, what should you do?

**Answer:** Escape at least one `"` of the trio, such as `\"""` in Java source; check the output to confirm three `"` characters are produced.

**Question 7.** How do `\s` and a line-ending `\` differ?

**Answer:** `\s` produces a space in the `String`, whereas `\` at the end of a text block source line creates a line continuation and **removes the newline** after it. Neither bypasses the mandatory newline rule after the opening delimiter.

## 10. Official References

- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standardization of text blocks in Java 15; syntax, examples, and whitespace handling.
- [Java Language Specification SE 17 — `3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6): opening delimiter, closing delimiter, and exact content boundaries.
- [Java Language Specification SE 17 — `3.10.7 Escape Sequences](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.7): `\s`, line continuation, and escapes in strings/text blocks.
- [Oracle — Programmer's Guide to Text Blocks (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): closing delimiter placement, trailing newlines, indentation, double quotes, and formatting guidance.
- [Oracle — Java 17 Text Blocks language guide](https://docs.oracle.com/en/java/javase/17/language/text-blocks.html): fundamental language rules and practical examples.

**Key takeaway:** The opening delimiter is `"""` **plus a mandatory line terminator**; the closing delimiter is `"""` wherever you want content to stop. Placing the closing delimiter **on its own line** typically keeps a trailing `\n`; placing it **immediately after the final character** adds no trailing newline. Ordinary `"` characters are content, while `"""` sequences require escaping if they must appear as data inside.
