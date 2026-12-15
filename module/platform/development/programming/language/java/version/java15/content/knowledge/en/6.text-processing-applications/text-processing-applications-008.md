# Keeping Formatting Stable When IDEs Auto-Indent: Java Text Blocks

## Objectives and Context

In Java 15+, **text blocks** (blocks of text written with triple double quotes `"""`) let you declare a multi-line `String` directly in source code. This has been a standard feature since Java 15 (JEP 378) and remains useful in modern Java, especially for writing JSON, SQL, HTML, XML, multi-line messages, or test fixtures.

However, an IDE can automatically re-indent code after you run *Reformat Code*, restructure a code block, or move the closing `"""` delimiter. If that edit alters the **relative indentation** between the content and the closing delimiter, the `String` value can change, even though visually it looks like a harmless code-formatting cleanup.

This lesson shows how to keep content stable when editing and formatting Java code. You will learn how to:

- Distinguish **source-code indentation** from **literal spaces belonging to the string value**.
- Understand how Java removes *incidental indentation*, closing delimiter placement, and trailing newlines.
- Represent intentional spaces explicitly using `\s`, and use trailing `\` when joining source lines.
- Write tests that detect accidental changes in spaces, line counts, and newline characters.
- Choose among text blocks, `String.join`, and `String.indent` when data requires exact formatting.

**Version scope:** All core techniques in this lesson rely on text blocks stabilized in Java 15 and `String` APIs still used in modern JDKs. The complete program runs on **JDK 17+**, with no preview flags required.

## 1. What Does Java Store from a Text Block?

Consider this snippet inside a method:

```java
String hierarchy = """
        root
          child
            leaf
        """;
```

The actual string value is:

```text
root
  child
    leaf
```

Written explicitly character-by-character using standard Java literal syntax, it is equivalent to:

```java
String expected = "root\n  child\n    leaf\n";
System.out.println(hierarchy.equals(expected)); // true
```

Java stripped the common indentation used to align source code, while keeping **two relative spaces before `child`** and **four spaces before `leaf`**. At the same time, the text block above has a trailing `\n` character because the closing delimiter sits on its own line.

IDE formatters often try to align lines cleanly. When all content lines and the closing delimiter shift together by the same amount, the result stays unchanged; when their relative positions change, the string may no longer be the same.

## 2. Three Phases of Text Block Whitespace Processing

Under Java language rules, text block content is computed through these key steps:

1. **Line terminator normalization:** source line terminators (CR or CRLF) are normalized to LF, i.e., `\n`.
2. **Incidental whitespace removal:** Java determines the common leading whitespace across non-blank content lines, also factoring in the closing delimiter's indentation when it sits on its own line. Incidental indentation and most trailing spaces on each line are stripped.
3. **Escape sequence interpretation:** escapes such as `\n`, `\t`, `\\`, `\s`, and the line-continuation escape `\` before a line terminator are processed after indentation stripping.

Because of this order, two nearly identical-looking code blocks can yield different values if an IDE shifts the closing delimiter or a single line's indentation.

**Note:** `String.stripIndent()` is a runtime string API whose rules mirror incidental indentation removal. Java strips indentation for **text block literals** when computing their value; you do not need to call `.stripIndent()` on every text block. Calling it again on data with intentional leading indentation can strip meaningful whitespace.

## 3. When Does IDE Auto-Indentation Leave the Value Unchanged?

These two text blocks have **the exact same value** when both the content and closing delimiter shift right together while relative indentation stays identical:

```java
String before = """
        alpha
          beta
        """;

String after = """
            alpha
              beta
            """;

System.out.println(before.equals(after)); // true
```

Both evaluate to `"alpha\n  beta\n"`.

The key condition is that Java still computes **the same amount of incidental indentation to strip and the same content indentation to keep**. Moving an entire block into a new nesting level—such as wrapping a declaration inside an `if` or method—is usually safe when the IDE shifts content and closing delimiter in lockstep.

Do not take this as a guarantee that *every* Reformat Code action is harmless. Changes in formatter settings, tab/space usage, or manual edits can alter relative positions. Verify the output whenever a string must be character-exact.

## 4. Moving the Closing `"""` Can Change String Content

The closing delimiter affects how much incidental indentation Java removes. Compare:

```java
String normal = """
        alpha
          beta
        """;

String closingMovedLeft = """
        alpha
          beta
      """;

System.out.println(normal.equals("alpha\n  beta\n")); // true
System.out.println(closingMovedLeft.equals("  alpha\n    beta\n")); // true
```

In `closingMovedLeft`, the closing delimiter was shifted **two spaces to the left** relative to `alpha`. Consequently, Java strips a smaller margin and keeps two leading spaces on every line.

| Source Code Layout | Actual Content |
| --- | --- |
| Closing delimiter aligned with `alpha` | `"alpha\n  beta\n"` |
| Closing delimiter shifted two spaces left | `"  alpha\n    beta\n"` |

If an IDE or contributor moves the closing delimiter to a different column, that difference can show up in generated files, snapshot tests, or request bodies.

**Recommended convention:** When you do not want leading indentation on the first column, align the closing `"""` **with the least-indented content line**. When refactoring code structure, move the content and closing delimiter together as a unit. If you genuinely need leading spaces on every line, represent them explicitly instead of relying on a left-shifted closing delimiter.

## 5. Preserving Meaningful Spaces with the `\s` Escape

The `\s` escape (introduced in Java 15+) represents **a single ASCII space U+0020**. It is very useful when you need **trailing spaces** on a line that text blocks normally strip, or when you want to make **leading spaces** explicit so formatters do not obscure them to readers.

### 5.1. Leading Spaces

```java
String explicitLeading = """
        \s\skey
        """;

System.out.println(explicitLeading.equals("  key\n")); // true
```

Two `\s` escapes produce exactly two spaces before `key` after text block processing. Even if the IDE shifts the whole block uniformly, those two spaces remain in the value regardless of how many spaces are used purely to indent the Java source.

Use `\s` when you want to make one or a few **intentional** spaces unmistakable. There is no need to write `\s` for ordinary spaces inside prose; doing so only hurts readability.

### 5.2. Trailing Spaces

Ordinary whitespace at the end of a text block line is typically stripped:

```java
String noTrailingSpace = """
        X
        """;
System.out.println(noTrailingSpace.equals("X\n")); // true
```

When you need to preserve an actual trailing space on a line:

```java
String explicitTrailing = """
        X\s
        """;
System.out.println(explicitTrailing.equals("X \n")); // true
```

Here the space is produced **after trailing-whitespace stripping**. This is the explicit way when an output format requires trailing spaces. Never type an invisible trailing space after `X` and hope the IDE keeps it.

**Note:** Some formats (such as Markdown) assign meaning to trailing line spaces, while many others strip them. Confirm the actual requirement before intentionally preserving trailing whitespace.

## 6. Keeping or Removing the Trailing Newline

The closing delimiter position and escapes determine whether the string ends with a newline. IDEs often manage end-of-file newlines; distinguish **the `.java` file's trailing newline** from **the newline inside a text block**.

Closing delimiter on its own line:

```java
String withFinalNewline = """
        alpha
        beta
        """;

System.out.println(withFinalNewline.equals("alpha\nbeta\n")); // true
```

Closing delimiter immediately after the last content character:

```java
String withoutFinalNewline = """
        alpha
        beta""";

System.out.println(withoutFinalNewline.equals("alpha\nbeta")); // true
```

Or keep the closing delimiter on its own line while using the line-continuation escape `\` at the end of the content line:

```java
String sameResult = """
        alpha
        beta\
        """;

System.out.println(sameResult.equals("alpha\nbeta")); // true
```

**Behavior to control:** If a formatter moves the closing delimiter from its own line onto the end of the content line (or vice versa), the string gains or loses a trailing newline. For multi-line text, an extra or missing `\n` is a real difference in `equals()` comparisons or file writes.

Use `\` + line terminator only where you intentionally want to **join two source lines into one continuous line**: it suppresses that newline and **does not insert a space**. When you want a space between the two parts, keep a space before `\` or use `\s` as covered in the line-continuation escape rules.

## 7. Blank Lines, Relative Indentation, and Tabs

### 7.1. Blank Lines Can Carry Meaning

```java
String text = """
        top

          indented
        """;

System.out.println(text.equals("top\n\n  indented\n")); // true
```

A blank line between two content lines produces an extra `\n` in the value. If an IDE removes this blank line while formatting source, the payload changes; adjusting spaces before the closing `"""` does not replace a content blank line.

### 7.2. Relative Indentation Remains Preserved

The value of:

```java
String nested = """
        parent
            child
        """;
```

is `"parent\n    child\n"` (four spaces before `child`). So adding or removing an indentation level on just the `child` line changes the result even without moving the closing delimiter.

### 7.3. Do Not Mix Tabs and Spaces When Precision Matters

Tabs do not have a fixed display width across all editors: an IDE may *display* one tab as several columns, and a formatter may convert tabs to spaces depending on configuration. Java's indentation algorithm operates on actual whitespace characters in source, not on how many visual columns appear on screen.

For whitespace-sensitive text blocks, use **spaces consistently for indentation**. If the runtime value must genuinely contain a tab character, write `\t` explicitly and test the resulting string; never rely on how an IDE renders literal tabs.

## 8. Practical Use Cases: JSON, SQL, HTML, and Snapshots

### 8.1. JSON: Data Indentation Can Still Matter to Tests

```java
String json = """
        {
          "name": "Lan",
          "active": true
        }
        """;
```

For valid JSON, whitespace outside JSON strings generally does not alter the parsed data. Yet the **raw string** above still contains specific spaces and newlines. A verbatim snapshot test will fail if an IDE alters the indentation. Rather than guessing from visual appearance, write explicit expectations or parse the JSON and compare structure **when the actual goal is testing JSON semantics**.

In systems producing dynamic JSON, use an appropriate serializer/decoder library. Text blocks are a source-code string syntax; they do not escape input data and do not replace a JSON serializer.

### 8.2. SQL: Readability or Fixed Value?

```java
String sql = """
        SELECT id, name
        FROM employees
        WHERE department_id = ?
        ORDER BY name
        """;
```

In SQL, extra spaces and newlines are accepted by the engine without altering query semantics. Even so, systems that store query snapshots, compare raw strings, or hash queries can notice whitespace changes. Use `PreparedStatement` to bind parameters; text block formatting is not a SQL injection defense.

### 8.3. HTML, Emails, and Layout-Sensitive Text

For plain-text emails, Markdown, or indentation-sensitive templates, newlines and spaces can affect rendering. When character-exact formatting is required, define an explicit expected string and write tests. If documents must be generated dynamically or involve complex template logic, consider a template library/engine rather than cramming all logic into text blocks.

## 9. Alternatives When Exact Formatting Is Required

Text blocks make multi-line content **readable**, yet when every whitespace character is part of a protocol or test expectation, an API that states the content directly can be clearer.

### 9.1. Use `String.join` to Control Delimiters Explicitly

```java
String exact = String.join("\n", "alpha", "  beta");
System.out.println(exact.equals("alpha\n  beta")); // true
```

There is no trailing newline here because the two elements are joined with a single `\n`. The two spaces before `beta` sit inside an ordinary string literal, clearly visible in each element. Choose `String.join` when assembling a string from lines with explicit control over separators.

### 9.2. Use `String.indent` for Intentional Output Indentation

```java
String indented = """
        x
        y
        """.indent(2);

System.out.println(indented.equals("  x\n  y\n")); // true
```

`String.indent(2)` prepends two spaces to each line of the result. This API also normalizes line terminators and can ensure a trailing newline after the last line, so understand its output before using it for exact formats. When fixed output indentation is needed, an explicit post-processing step can be clearer than shifting the closing delimiter left to keep spaces.

Similarly, `String.stripIndent()` should only be called when you **intentionally** want to remove excess indentation from a string; calling it mechanically can delete meaningful indentation. Both `indent` and `stripIndent` operate on **runtime string values**, not directly on IDE source-formatting settings.

### 9.3. When Data Is a Machine Specification

If a system requires a byte-for-byte fixed payload (signatures, checksums, protocol fixtures), make sure charset, newlines (LF/CRLF), spaces, and trailing content are explicitly defined. Test the exact characters or bytes. For long documents or separately managed source files, consider storing fixtures as resources and reading them with appropriate APIs; then Java file formatters cannot touch fixture contents directly.

## 10. Safe Workflow When IDE Auto-Formatting Is Enabled

1. **Adopt a consistent project formatter configuration** (spaces/tabs, indent size, text block handling). Different tools may align text blocks differently; never rely on an IDE screenshot to infer a string value.
2. **Shift content and closing delimiter together.** When moving code blocks, verify the closing delimiter stays at the intended indentation level.
3. **Represent meaningful whitespace explicitly.** Use `\s` for spaces that must be preserved, `\t` for tabs that must be preserved, and explicitly decide whether a trailing `\n` belongs there.
4. **Do not mistake display changes for data changes.** A line looking like three spaces may hold a tab; a newline seen in terminal output may come from `println`.
5. **Re-run value checks after reformatting.** For fixed data, compare verbatim with `equals` or unit tests; for structured data, choose raw or semantic comparison based on the test goal.
6. **Review diffs on text blocks holding critical data.** Inspect closing delimiters, whitespace characters, and newlines whenever a PR includes automated formatting changes.

Avoid disabling the formatter project-wide just for one tricky string. Instead, choose a string representation that makes preserved data explicit and keep formatter settings consistent. For strict strings, the strongest safeguard remains **testing the actual compiled value**.

## 11. Complete Runnable Java Program

Create the file **`TextBlockIndentDemo.java`** with UTF-8 encoding. The program checks results with `equals()` so it does not depend on how a terminal displays spaces or newlines.

```java
public class TextBlockIndentDemo {
    public static void main(String[] args) {
        String original = """
                alpha
                  beta
                """;

        String shiftedTogether = """
                    alpha
                      beta
                    """;

        String closingMovedLeft = """
                alpha
                  beta
              """;

        String explicitLeading = """
                \s\skey
                """;

        String explicitTrailing = """
                X\s
                """;

        String withFinalNewline = """
                alpha
                beta
                """;

        String noFinalNewline = """
                alpha
                beta\
                """;

        String blankLine = """
                top

                  indented
                """;

        String joined = String.join("\n", "alpha", "  beta");

        String indented = """
                x
                y
                """.indent(2);

        System.out.println("sameRelativeIndent="
                + original.equals(shiftedTogether));
        System.out.println("baseMatches="
                + original.equals("alpha\n  beta\n"));
        System.out.println("closingMovedLeft="
                + closingMovedLeft.equals("  alpha\n    beta\n"));
        System.out.println("explicitLeading="
                + explicitLeading.equals("  key\n"));
        System.out.println("explicitTrailing="
                + explicitTrailing.equals("X \n"));
        System.out.println("finalNewline="
                + withFinalNewline.endsWith("\n"));
        System.out.println("noFinalNewline="
                + noFinalNewline.equals("alpha\nbeta"));
        System.out.println("blankLine="
                + blankLine.equals("top\n\n  indented\n"));
        System.out.println("joinExact="
                + joined.equals("alpha\n  beta"));
        System.out.println("indentAddsNewline="
                + indented.equals("  x\n  y\n"));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 TextBlockIndentDemo.java
java TextBlockIndentDemo
```

**Exact stdout:**

```text
sameRelativeIndent=true
baseMatches=true
closingMovedLeft=true
explicitLeading=true
explicitTrailing=true
finalNewline=true
noFinalNewline=true
blankLine=true
joinExact=true
indentAddsNewline=true
```

Interpretation: identical relative indentation produces the same `String`; shifting the closing delimiter left can **retain extra spaces** in the result; `\s` preserves meaningful spaces; trailing `\` removes the newline; blank lines are part of the content; and `String.join` and `String.indent` build indentation and separators via explicit APIs. Boolean assertions make single-space mismatches much easier to spot than visually inspecting raw printed text.

## 12. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| After Reformat Code, snapshots differ despite identical text | Relative indentation or closing delimiter position changed | Check the closing delimiter, deeper-indented lines, and compare strings verbatim |
| First line unexpectedly gains leading spaces | Closing `"""` sits to the left of content indentation, causing Java to strip less | Align the closing delimiter with the least-indented line or represent actual indentation with `\s` |
| Trailing spaces disappear | Text blocks strip most trailing whitespace | Use `\s` to explicitly mark spaces that must stay |
| Trailing newline appears/disappears when editing closing delimiter | Closing delimiter on its own line vs. flush against content yields different values | Check `endsWith("\n")`; use trailing `\` when intentionally omitting the newline |
| Tabs look like spaces and cause misalignment | Tabs render differently across IDEs/configs | Use spaces consistently for indentation; use `\t` when a tab character is genuinely required |
| Assuming calling `stripIndent()` is always safe | It can strip indentation that actually needs to stay | Call only with a clear requirement to strip indentation, paired with expected-value tests |
| Printing with `println` hides differences | Terminals obscure trailing spaces and `println` appends a newline | Use `equals`, `length`, escaped representations, or byte checks |
| Dynamic JSON/SQL breaks inside a text block | A text block is just a `String`, not an escaper or binder | Use a JSON serializer, `PreparedStatement`, or dedicated template/API |

## 13. Self-Check Exercises

**Exercise 1.** Does the value of the snippet below have two spaces before `B`?

```java
String value = """
        A
          B
        """;
```

**Answer:** Yes. The value is `"A\n  B\n"`, including two spaces before `B` and a trailing newline.

**Exercise 2.** If both the content lines and closing `"""` are shifted four spaces to the right, must the string change?

**Answer:** No. If **relative** indentation stays unchanged, Java strips the corresponding common margin and the value remains the same. However, changing a single line or only the closing delimiter can alter the value.

**Exercise 3.** Write a text block whose exact value is `"  key\n"` without shifting the closing delimiter left.

```java
String value = """
        \s\skey
        """;
```

**Answer:** Two `\s` escapes produce exactly two leading spaces, and the closing delimiter on its own line keeps the trailing newline.

**Exercise 4.** Why can `String.join("\n", "a", "b")` be more suitable than a text block when no trailing newline is allowed?

**Answer:** You explicitly specify the separator between elements; `join` never adds a separator after the final element. With text blocks, the author must watch the closing delimiter position or add a trailing line-continuation escape.

**Exercise 5.** Why should successful JSON parsing not be treated as proof that a text block is byte-unchanged?

**Answer:** JSON can represent the exact same data structure when whitespace outside strings changes. To check byte-for-byte equality, compare the raw strings or actual bytes, not just parsed structures.

## Key Takeaways

To keep text stable when IDEs auto-indent, **identify precisely which whitespace is source indentation and which whitespace is data**. Common text block indentation is stripped; relative indentation and closing delimiter placement affect content; `\s` makes significant spaces explicit; trailing newlines must be chosen deliberately. When data must stay invariant down to every character, the reliable approach is **testing the post-compile value** and choosing the right representation API.

### Current Official Documentation

- [OpenJDK JEP 378 — Text Blocks (standard since Java 15)](https://openjdk.org/jeps/378)
- [Oracle — Text Blocks, Programmer's Guide (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html)
- [Java Language Specification — Text Blocks, Section 3.10.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6)
- [Java SE 21 — String API: indent, stripIndent, translateEscapes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
