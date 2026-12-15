# Diagnosing Invalid Opening, Closing, or Newline Behavior in Java Text Blocks (Java 15+)

A text block is an expression that produces a multi-line `String`, written between two delimiters of **three consecutive double quotes** (`"""`). When diagnosing issues, distinguish between two categories: **syntax errors that prevent `javac` from compiling** and **strings that compile cleanly yet contain unexpected newlines or whitespace**. This feature has been official Java syntax since Java 15 and continues to apply in current JDKs.

## 1. Identifying the Two Delimiters Correctly

A valid text block has the form:

```java
String message = """
        Xin chào
        Java
        """;
```

- **Opening delimiter**: exactly three `"` characters, optionally followed by horizontal whitespace, but **mandatorily followed immediately by a line terminator**. Content must not be written on the same line as the opening delimiter. The line terminator after the opening delimiter is a syntactic component and **does not automatically produce a leading `\n` in the string**.
- **Closing delimiter**: exactly three `"` characters; it may be on its own line or at the end of a content line. No newline is required after the closing delimiter. The `;` ends the assignment statement and is not part of the string.
- Single `"` or pairs `""` **are permitted inside** a text block. A sequence of three consecutive double quotes in the content must be escaped so it is not parsed as the closing delimiter.

The example above produces a string equivalent to `"Xin chào\nJava\n"`: there is an LF (`\n`) **after** `Java` because the closing delimiter is on the next line.

## 2. Opening Delimiter Error: Missing Newline After Triple Quotes

**Invalid – does not compile:**

```java
String title = """Xin chào""";
```

`"""` immediately before `Xin` does not form a valid opening delimiter: the compiler requires an **actual line terminator** after the opening delimiter. Writing `\n` as the two characters backslash and `n` on the opening line does not satisfy this rule either; escapes are processed only once the text block itself is syntactically valid.

**Valid:**

```java
String title = """
        Xin chào""";
```

The value is `"Xin chào"` (no trailing LF). If the string is just a simple single line, `String title = "Xin chào";` is also appropriate and readable.

**How to spot it:** When `javac` reports an error near `"""` on the declaration line, first check whether there is a **physical newline** between the opening triple quotes and the content. Do not edit the closing delimiter before fixing the opening delimiter.

## 3. Closing Delimiter Errors: Missing, Extra, or Closed Too Early

**Invalid – missing triple double-quote closing delimiter:**

```java
String data = """
        first
        second
        ""; // only two double quotes
```

The final two quotes `""` do not close the text block. The compiler may keep reading subsequent lines as content until it encounters three double quotes or reaches end-of-file and reports an error. Trace the actual delimiter pairs rather than looking solely at the line underlined by the compiler.

**Valid:**

```java
String data = """
        first
        second
        """;
```

The opposite issue is **three consecutive double quotes appearing inside the content**: they can be treated as an early closing delimiter, leaving the code that follows outside the string. For one or two double quotes, no escaping is needed:

```java
String quote = """
        Người dùng nói: "OK".
        """;
```

If you want to produce **the exact three characters `"""`** in the string value, escape **at least one** double quote in that sequence:

```java
String marker = """
        Dấu phân cách là \"""
        """;
```

The value is equivalent to `"Dấu phân cách là \"\"\"\n"`. Do not carelessly place `\` before the actual closing delimiter: it can turn part of the closing delimiter into content and leave the text block unclosed.

## 4. Newline Errors: Compiles Cleanly but Produces an Unexpected String

### 4.1. Trailing LF Depends on Closing Delimiter Position

```java
String withLf = """
        A
        B
        """;

String withoutLf = """
        A
        B""";
```

- `withLf` equals `"A\nB\n"`: the newline at the end of `B` is **inside** the text block because the closing delimiter is on the next line.
- `withoutLf` equals `"A\nB"`: the closing delimiter sits immediately after `B`, so there is **no trailing LF**.

This is a frequent cause of failures when checking `equals`, comparing JSON/text, reading snapshots, or writing content to files. `println` also appends its own newline, so visually inspecting printed output alone can mislead you.

### 4.2. A Blank Line After the Opening Delimiter Is Real Content

```java
String value = """

        A
        """;
```

The value is `"\nA\n"`. The mandatory newline **immediately after** opening `"""` is not in the value; the **following blank line** creates the leading LF. If an extra leading LF appears, check whether there is an actual blank line right after the opening delimiter.

### 4.3. Source Line Endings Are Normalized to LF

Regardless of whether the `.java` file uses CRLF (Windows), CR, or LF, line endings **in text block content** are normalized to `\n` (LF). Do not assume a text block uses `System.lineSeparator()`. If an API truly requires OS-specific line endings, convert intentionally at the output boundary, such as `value.replace("\n", System.lineSeparator())` when content does not contain LF with another meaning.

### 4.4. A Backslash Immediately Before a Newline Joins Two Lines

```java
String joined = """
        Alpha\
        Beta""";
```

The value is `"AlphaBeta"`. A `\` immediately before a **line terminator** is line continuation syntax, removing that newline. Distinguish clearly:

- Actual newline in content: normally produces `\n`.
- Escape `\n` (backslash + letter `n` in source): produces an LF in the value during escape processing.
- Backslash `\` immediately before an actual newline: **removes** the newline at that position.
- `\s`: produces a space and is useful when you need to preserve a trailing space on a line.

### 4.5. Indentation and Trailing Spaces Are Stripped

Java strips **incidental indentation** (common indentation) and excess trailing whitespace on lines in a text block. When the closing delimiter is on its own line, its indentation also participates in determining the common indentation.

```java
String plain = """
        text
        """;

String fourSpaces = """
            text
        """;
```

`plain` is `"text\n"`; `fourSpaces` is `"    text\n"` (the four leading spaces of the content remain). If copying code alters leading whitespace or mixes tabs with spaces, the string value can change even though the delimiters remain valid. When you need to preserve a trailing space, write `\s` at the desired position instead of relying on invisible spaces in an editor:

```java
String trailingSpace = """
        A\s
        """;
```

The value is `"A \n"`: one space after `A`, followed by LF.

## 5. Quick Diagnostic Table

| Symptom | Common Cause | How to Verify and Fix |
|---|---|---|
| Compile error right at opening `"""` | Content placed on the same line as opening delimiter; missing physical newline | Move content to the next line; keep exactly three double quotes |
| Unclosed string error reported near end of file | Missing closing `"""`, or closing delimiter was accidentally escaped | Match triple double-quote pairs sequentially from the opening delimiter |
| Java lines after the string report syntax errors | A `"""` sequence in content closed the string early | Escape one quote in the triple-quote sequence you want to keep |
| `equals(...)` returns `false` even though text looks identical | Extra/missing trailing LF, leading LF, or whitespace | Check `length()`, `endsWith("\n")`, and print control characters visibly |
| Text block has LF even though source file uses CRLF | Java normalizes line terminators to LF | Compare against `"\n"`, and convert to OS line separator only when needed |
| Two lines are merged into one | Backslash immediately precedes the newline | Remove the `\` line-continuation marker if you want to keep LF |
| Trailing space on a line disappears | Java strips trailing whitespace | Use `\s` when trailing space is meaningful data |
| Leading spaces remain or disappear unexpectedly | Common indentation and closing delimiter position determine stripping | Align content/closing delimiter, check tabs vs. spaces; enable `-Xlint:text-blocks` when helpful |

`javac` error messages can differ across versions or reflect secondary errors; **the first error location and actual delimiter pairs** are more reliable than guessing from a single diagnostic message.

## 6. Self-Contained Verification Program (Java 17+)

Save with the **exact filename** `TextBlockCheck.java`. This is a standalone program; the snippets marked *Invalid* above are only for recognizing errors and must **not** be placed in this file.

```java
public class TextBlockCheck {
    private static String visible(String value) {
        return value.replace("\\", "\\\\")
                .replace("\r", "\\r")
                .replace("\n", "\\n")
                .replace("\t", "\\t");
    }

    public static void main(String[] args) {
        String withLf = """
                Alpha
                Beta
                """;

        String withoutLf = """
                Alpha
                Beta""";

        String joined = """
                Alpha\
                Beta""";

        String quotes = """
                Marker: \"""
                """;

        System.out.println("withLf=" + visible(withLf));
        System.out.println("withoutLf=" + visible(withoutLf));
        System.out.println("joined=" + visible(joined));
        System.out.println("quotes=" + visible(quotes));
        System.out.println("withLf.endsWithLF=" + withLf.endsWith("\n"));
        System.out.println("withoutLf.endsWithLF=" + withoutLf.endsWith("\n"));
    }
}
```

Compile and run in the directory containing the file using JDK 17 or later:

```bash
javac TextBlockCheck.java
java TextBlockCheck
```

**Exact stdout:**

```text
withLf=Alpha\nBeta\n
withoutLf=Alpha\nBeta
joined=AlphaBeta
quotes=Marker: """\n
withLf.endsWithLF=true
withoutLf.endsWithLF=false
```

The `visible` method converts backslashes, CR, LF, and TAB into visible representations. This makes `"A\n"` clearly distinct from `"A"`; `println`'s own appended newline no longer obscures the string's true final character. For indentation issues, you can also inspect `value.length()` or `value.codePoints().toArray()` to observe whitespace characters.

## 7. Project Troubleshooting Workflow

1. **Compile first**: run `javac TextBlockCheck.java` or your project's build command; fix syntax errors first. Do not debug string comparison failures before the code compiles.
2. **Check the opening delimiter**: three double quotes, followed by a real newline; no content characters on the same line.
3. **Check the closing delimiter**: three double quotes in the intended position; scan content for any triple double-quote sequences and escape if needed.
4. **Determine trailing/leading LF**: closing on its own line vs. right after the last character; check whether there is a blank line after the opening delimiter.
5. **Check escapes and whitespace**: inspect `\` at line ends, `\n`, `\s`, closing delimiter indentation, and mixed tabs/spaces. You can run `javac -Xlint:text-blocks TextBlockCheck.java` to receive whitespace-related compiler warnings when detected.
6. **Compare actual values**: use `visible`, `endsWith("\n")`, `equals`, or targeted tests; do not judge from screenshots or visual inspection.
7. **Re-verify downstream impact**: if the string is JSON, SQL, HTML, or file content, confirm what trailing LF and indentation the target format expects. Adjust the text block according to the expected data contract.

**Key takeaway:** The opening delimiter must be followed by a newline; the closing delimiter governs the trailing LF; triple double quotes in content must be escaped; and indentation/escapes can make the actual value differ from what appears on screen. These are the text block rules still used in current Java.

Official references: [Oracle — Text Blocks (Java 25)](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html) and [Java Language Specification §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6).
