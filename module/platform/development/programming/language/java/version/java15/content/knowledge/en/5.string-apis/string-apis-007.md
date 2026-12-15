# Java 15 — Blank Lines, Common Indentation, and Newlines in `String.stripIndent()`

## 1. Lesson Goal

`String.stripIndent()` is a method on `java.lang.String` introduced in **Java 15** and still supported in modern Java. It processes **an existing string at runtime**: stripping common leading whitespace (*incidental indentation*), removing trailing whitespace on each line with content, and normalizing line-break characters. This mechanism is directly related to how the Java compiler processes **text blocks** (`"""..."""`), but there is an important difference between **a runtime string ending with a newline** and **the text content of a text block before its closing delimiter**.

This lesson focuses on three practical questions:

1. How do blank lines in the middle or at the end of a string affect the common indentation?
2. Why do `"    A\n    B"` and `"    A\n    B\n"` produce different results when calling `stripIndent()`?
3. When does the method preserve newline characters, normalize CR/CRLF to LF, or strip whitespace that the data actually needs?

**Learning target:** read and accurately predict the resulting `String`; use Java 17+ to verify with code; avoid using `stripIndent()` when byte/whitespace formatting must be strictly preserved. No preview flags are required to use this API.

## 2. Exact Algorithm of `stripIndent()`

According to the `String.stripIndent()` API contract, processing can be understood in four steps:

1. **Split the string into logical lines.** Recognized line terminators are `\n` (LF), `\r` (CR), and `\r\n` (CRLF). Line terminators themselves are not part of line content. If the string ends with a line terminator, **the last line in `stripIndent()`'s calculation is an empty line** after that terminator; if there is no terminator, the whole string is one line. For an empty string, the result is an empty string.
2. **Find the common indentation `min`.** Count leading whitespace characters on **each non-empty line in the sense of `isBlank() == false`**; at the same time, **always include the last line, even if it contains only whitespace or is empty**. `min` is the smallest count. Blank lines in the middle do not participate in finding `min`.
3. **Adjust line contents.** For each non-blank line, remove `min` leading whitespace characters and **all trailing whitespace**. Blank lines are replaced with the empty string `""`; they are **not removed from the line list**, so blank line positions are preserved.
4. **Join back with LF.** Use `\n` to separate lines. The number of **logical line terminators** is preserved; if the input ended with a line terminator, the result still ends with `\n`. CR and CRLF are normalized to LF.

Whitespace here follows `Character.isWhitespace`. Each leading whitespace character counts as **one unit**; **a tab (`\t`) is not expanded to 4 or 8 spaces** as editors typically display it. Therefore, do not predict indentation stripping merely by visually inspecting aligned columns in an IDE.

### 2.1. Common Indentation Only Counts Content Lines and the Last Line

Example input created via a Java string literal:

~~~java
String source = "    red\n   \n      green\n    blue";
String result = source.stripIndent();
~~~

This is a **code snippet placed inside a method**, not a standalone runnable program. Calculation:

| Line | Initial Content | Contributes to `min`? | Reason |
| --- | --- | --- | --- |
| 1 | 4 spaces + `red` | Yes: 4 | Non-blank line |
| 2 | 3 spaces | No | Blank line in the middle |
| 3 | 6 spaces + `green` | Yes: 6 | Non-blank line |
| 4 | 4 spaces + `blue` | Yes: 4 | Last line, also non-blank |

So `min = 4`. Exact output:

~~~text
red

  green
blue
~~~

The middle blank line **remains** after `stripIndent()`; its 3 spaces disappear because every blank line is replaced with `""`. Line `green` retains 2 intentional spaces representing relative indentation. `stripIndent()` is not a `filter` that removes blank lines.

### 2.2. A Blank Last Line Is an Easy-to-Miss Exception

Consider three strings with identical content lines but different endings:

| Input `String` (Java notation) | Computed Common Indent | Readable Output |
| --- | ---: | --- |
| `"    Alpha\n      Beta"` | 4 | `Alpha\n  Beta` |
| `"    Alpha\n      Beta\n"` | **0** | `    Alpha\n      Beta\n` |
| `"    Alpha\n      Beta\n  "` | **2** | `  Alpha\n    Beta\n` |

In the second case, the trailing `\n` creates **an empty last line with indentation 0**. Because the last line is always included when determining `min`, the common indentation is 0; the two content lines **do not have their leading indent stripped**. Trailing whitespace on each line may still be removed.

In the third case, the string **does not end with a newline**, but ends with two spaces. This blank last line has 2 whitespace characters, pulling `min` down to 2. After the last line is turned into `""`, the preceding `\n` separator still exists. Hence **the result ends with `\n`**, even though the input string ended with spaces rather than directly with a newline.

**Remember:** "ending with a newline" differs from "having a last line containing spaces"; both affect `min`. When diagnosing indent issues, inspect the exact final characters of the string.

## 3. Hands-On Program: Observing All Cases

Save the code below into **`StripIndentDemo.java`**. This is a standalone program using standard APIs and running on **Java 17 or later**. The `show(...)` method replaces spaces with dots, tabs with `<TAB>`, and line breaks with `<LF>`/`<CR>`, so stdout does not hide whitespace differences.

~~~java
public class StripIndentDemo {
    static void show(String label, String value) {
        String visible = value
                .replace(" ", ".")
                .replace("\t", "<TAB>")
                .replace("\r", "<CR>")
                .replace("\n", "<LF>");
        System.out.println(label + "=[" + visible + "]");
    }

    public static void main(String[] args) {
        String internal = "    Alpha  \r\n      Beta\t\r\n\r\n    Gamma ";
        show("internal", internal.stripIndent());

        String withLF = "    Alpha\n      Beta\n";
        show("withLF", withLF.stripIndent());

        String withoutLF = "    Alpha\n      Beta";
        show("withoutLF", withoutLF.stripIndent());

        String lastBlank = "    Alpha\n      Beta\n  ";
        show("lastBlank", lastBlank.stripIndent());

        String allBlank = " \t\r\n  \r\n";
        show("allBlank", allBlank.stripIndent());

        String mixed = "    A\n\tB\n    C";
        show("mixed", mixed.stripIndent());

        show("indentMinus4", withLF.indent(-4));

        String textBlock = """
            Alpha
              Beta
            """;
        show("textBlock", textBlock);
        show("textBlockStripped", textBlock.stripIndent());

        String withSpace = """
            tail\s
            """;
        show("textBlockSpace", withSpace);
        show("textBlockSpaceStripped", withSpace.stripIndent());

        System.out.println("withLF.length=" + withLF.stripIndent().length());
        System.out.println("withoutLF.length=" + withoutLF.stripIndent().length());
    }
}
~~~

Compile and run in the directory containing the source file:

~~~bash
javac --release 17 -Xlint:all StripIndentDemo.java
java StripIndentDemo
~~~

**JDK-verified stdout output:**

~~~text
internal=[Alpha<LF>..Beta<LF><LF>Gamma]
withLF=[....Alpha<LF>......Beta<LF>]
withoutLF=[Alpha<LF>..Beta]
lastBlank=[..Alpha<LF>....Beta<LF>]
allBlank=[<LF><LF>]
mixed=[...A<LF>B<LF>...C]
indentMinus4=[Alpha<LF>..Beta<LF>]
textBlock=[Alpha<LF>..Beta<LF>]
textBlockStripped=[Alpha<LF>..Beta<LF>]
textBlockSpace=[tail.<LF>]
textBlockSpaceStripped=[tail<LF>]
withLF.length=21
withoutLF.length=12
~~~

### 3.1. Explaining `internal`: Blank Lines and Newline Normalization

Input `internal` is:

~~~java
"    Alpha  \r\n      Beta\t\r\n\r\n    Gamma "
~~~

- `Alpha` has 4 leading spaces and 2 trailing spaces; `Beta` has 6 leading spaces and a trailing tab; `Gamma` has 4 leading spaces and a trailing space.
- Between `Beta` and `Gamma` there is a blank line (two consecutive `\r\n` sequences). It **is preserved** as two consecutive `<LF>` markers in the output representation.
- The last line `Gamma` is non-blank and has 4 leading spaces, so `min = 4`; `Beta` keeps 2 spaces.
- Trailing whitespace after `Alpha`, the trailing tab after `Beta`, and the trailing space after `Gamma` are all removed.
- All CRLF sequences are converted to LF; the resulting string has no CR characters.

The result `Alpha<LF>..Beta<LF><LF>Gamma` accurately shows **blank line position**, **relative indent level**, and **normalized newlines**.

### 3.2. Explaining `withLF` and `withoutLF`: One Character Changes the Entire Common Indent

`withLF` has a trailing newline, so `min = 0`; `withoutLF` has no trailing newline, so `min = 4`. The two strings have identical visible text, yet the remaining space counts differ completely. Their lengths confirm this:

- `withLF.stripIndent().length() == 21`: 4 spaces remain before `Alpha`, 6 before `Beta`, and one trailing LF.
- `withoutLF.stripIndent().length() == 12`: no spaces remain before `Alpha`, only 2 spaces before `Beta`, and no trailing LF.

With ordinary `System.out.println(result)`, this difference is very hard to spot. When writing tests, use `equals(...)`, `length()`, `endsWith("\n")`, or a whitespace visualizer like `show(...)`.

### 3.3. Explaining `lastBlank` and `allBlank`

`lastBlank` ends with two spaces after `\n`. Those two spaces make `min = 2`, producing `..Alpha<LF>....Beta<LF>`. None of the last line's content is kept, but the line break preceding it remains.

`allBlank` consists of two lines containing only whitespace and ending with CRLF. After processing, the whitespace disappears, while both line breaks are preserved as LF. The result is `<LF><LF>`, **not an empty string**. When the input string is truly empty `""`, `stripIndent()` returns `""`.

### 3.4. Explaining `mixed`: A Tab Does Not Equal Multiple Spaces

`mixed` has four spaces before `A` and `C`, but only one tab before `B`. The common indent counted by characters is 1. Thus `A` and `C` retain three spaces after stripping. A tab is not automatically converted to 4 spaces, even if an editor renders it four columns wide.

## 4. `stripIndent()` vs. Text Blocks: Same Rules, Different Input

Text blocks are a standardized language syntax since Java 15; **the compiler** normalizes line endings, strips incidental whitespace, and then processes escape sequences to produce a `String`. The `stripIndent()` method operates on **a `String` value already existing at runtime**. Therefore, you cannot take a raw string ending with a newline and assume stripping it will match a text block containing visually similar text.

Consider the text block in the Section 3 program:

~~~java
String textBlock = """
    Alpha
      Beta
    """;
~~~

The closing delimiter sits on its own line, and the closing delimiter's indentation is counted when the compiler analyzes the source content. The compiler strips 4 common spaces and produces a string with value `"Alpha\n  Beta\n"`. Calling `textBlock.stripIndent()` afterward sees a runtime string **already ending with `\n`**, so `min = 0`; no further indentation is stripped.

Conversely, a runtime string written directly:

~~~java
String manual = "    Alpha\n      Beta\n";
String result = manual.stripIndent();
~~~

retains **all** 4 and 6 spaces before its lines. Because it ends with `\n`, `min = 0` and both indents stay intact. This is not an API bug: **the compiler already processed the text block source before generating the `String`, whereas the runtime method is processing a different value**.

If you only want a text block assigned to a variable in Java code, you usually **do not need to call `stripIndent()` a second time**; check the closing delimiter's position to control indentation and trailing newline. `stripIndent()` shines when normalizing a multiline string **read from a file, request, template engine, or other runtime source**, provided the data policy permits modifying whitespace.

### 4.1. Text Block Closing Delimiter Position Affects Trailing LF

The snippet below illustrates a text block with a trailing newline:

~~~java
String withFinalLF = """
    A
    B
    """;
~~~

The string has value `"A\nB\n"`. Placing the closing delimiter immediately after `B`:

~~~java
String withoutFinalLF = """
    A
    B""";
~~~

gives `"A\nB"`. Both snippets only illustrate **the value generated by the compiler**, not standalone programs. The distinction can matter if the string is sent over a protocol requiring an exact payload.

### 4.2. The `\s` Escape Can Be Stripped If `stripIndent()` Is Called Again

Inside a text block, `\s` preserves a trailing space because escapes are interpreted **after** the compiler strips incidental whitespace:

~~~java
String withSpace = """
    tail\s
    """;
~~~

The compiler-generated value is `"tail \n"` (one space before LF). However, `withSpace.stripIndent()` is a **new runtime call**; per the method's contract, trailing whitespace on non-blank lines is stripped, yielding `"tail\n"`. The Section 3 program verified both outputs:

~~~text
textBlockSpace=[tail.<LF>]
textBlockSpaceStripped=[tail<LF>]
~~~

**Consequence:** do not tack `.stripIndent()` onto a text block that intentionally contains meaningful trailing spaces and expect `\s` to be preserved. Decide on **the exact desired string format** before normalizing.

## 5. Distinguishing from Other `String` Methods

| API | Core Rule | Effect on Lines and Newlines |
| --- | --- | --- |
| `stripIndent()` (Java 15+) | Computes common indent from non-blank lines and last line; strips common indent, trims end of each line | **Preserves number of logical line breaks**, normalizes CR/CRLF to LF; blank lines keep their positions |
| `indent(int n)` (Java 12+) | Adds `n` spaces if `n > 0`; if `n < 0`, strips up to `-n` leading whitespace chars from **each line** | Normalizes line endings; **every output line ends with LF**, even if input originally had no trailing LF |
| `strip()` (Java 11+) | Strips whitespace at **both ends of the entire string**, does not compute common line indent | May drop newlines/blank lines at **start and end of string**; does not strip internal indentation |
| `stripLeading()` / `stripTrailing()` | Only strips whitespace at one end of **the entire string** | Not for removing common indentation of a multi-line block |
| `lines()` (Java 11+) | Returns stream of lines without line terminators | **Does not emit a trailing empty element after a final terminator**; does not preserve newlines when rejoined |

The `withLF.indent(-4)` example in Section 3 produced `Alpha<LF>..Beta<LF>`, even though `withLF.stripIndent()` kept the 4 and 6 spaces. The two methods have different goals: `indent(-4)` is instructed to drop up to four leading characters from **each line**, whereas `stripIndent()` must **compute `min` itself** and is affected by the empty last line.

When you know the exact number of spaces to remove and want to handle strings ending in a newline, `indent(-4)` can be more suitable, though remember it **can also add a trailing newline** to a string that originally had none. When preserving exact payload bytes, do not swap the two methods without testing.

One subtle point: `String.lines()` normally does not yield a final empty element when a string ends with `\n`, whereas `stripIndent()`'s rules still consider the empty last line when computing `min`. Therefore, writing `stream = source.lines()...` and stripping indentation from those elements can produce a **different** result from `source.stripIndent()`. If implementing it manually, document and test the trailing-newline policy explicitly.

## 6. Practical Usage Scenarios

### 6.1. Normalizing Multi-Line Text Before Display

An application receives a multi-line description from a file or external system. If business rules allow **dropping common leading indentation and trailing line spaces**, `stripIndent()` preserves relative nesting and blank lines. Test samples with/without trailing LF, CRLF, middle blank lines, and whitespace-only last lines.

**Note:** If input always ends with LF and you want to strip indentation, `stripIndent()` may **not** do what you expect because `min = 0`. Decide the newline policy first; do not blindly chain `strip()`, because `strip()` can remove meaningful newlines/blank lines.

### 6.2. Handling JSON, YAML, SQL, or Templates

Blank lines and space counts can carry meaning:

- **YAML or code blocks:** relative indent levels can alter interpretation; test the processed string with the appropriate parser.
- **Multi-line SQL:** `stripIndent()` only formats strings; it **does not prevent SQL injection**; dynamic values still require parameterization via `PreparedStatement`.
- **JSON:** use a proper standard serializer/parser for dynamic data rather than treating indent stripping as validation or escaping.
- **Markdown, email, text templates:** trailing newlines and blank lines can affect rendering; do not strip them if the product needs them preserved.

### 6.3. Data Requiring Strict Integrity

When data is being digitally signed, hashed, checksummed, sent over a protocol requiring CRLF, or contains meaningful trailing whitespace, **do not silently call `stripIndent()`**. The method can convert `\r\n` to `\n`, drop trailing whitespace, and alter encoded bytes. If a system requires canonicalization, all parties must agree on the algorithm, encoding, and timing, then verify the final bytes before signing/verifying.

## 7. Common Mistakes and Diagnostics

**Mistake 1 — "`stripIndent()` always brings the least-indented line to column 0."**  
False for strings ending with a newline: the empty last line makes `min = 0`. Check `endsWith("\n")`, `endsWith("\r")`, or `endsWith("\r\n")`; inspect length and trailing characters.

**Mistake 2 — "A blank line in the middle of a block makes common indent 0."**  
Incorrect. Blank lines **in the middle** do not participate in computing `min`; only **the last line** is considered even when blank. Even so, blank lines remain as empty lines in the output.

**Mistake 3 — "`stripIndent()` deletes blank lines completely."**  
No. It turns blank line contents into `""`, while preserving the number of logical terminators. For `" \t\r\n  \r\n"`, the result is `"\n\n"`.

**Mistake 4 — "The output preserves the original CRLF."**  
No. The method normalizes `\n`, `\r`, and `\r\n` line terminators to LF. If a protocol requires CRLF, format it at the protocol layer and test actual bytes.

**Mistake 5 — "A tab renders as 4 spaces, so indent counts as 4."**  
No. When computing indentation, a tab is **one whitespace character**. Enable visible whitespace in your IDE and write tests if sources mix tabs and spaces.

**Mistake 6 — "`\s` in a text block is always kept even if `stripIndent()` is called."**  
No. `\s` preserves a space during **the compiler's text block step**, but a **subsequent** runtime `stripIndent()` call strips trailing spaces on non-blank lines.

**Mistake 7 — "`stripIndent()` is the same as `strip()` or `indent(-n)`."**  
Wrong in both indent calculation and newline behavior. Choose the right API for the requirement, especially when input ends with a line terminator.

**Mistake 8 — "Just looking at `println` output shows exact whitespace."**  
Whitespace is usually invisible in a terminal. Use `equals(...)`, `length()`, `codePoints()`, or a character-rendering helper like `show(...)`; for sensitive files/protocols, compare bytes under an explicit encoding.

## 8. Self-Check Exercises

**Question 1.** What is the common indent of `"   A\n     B".stripIndent()`, and what does it produce?  
**Answer:** `min = 3`; result `"A\n  B"`, with no trailing newline.

**Question 2.** What happens if `\n` is appended to the end of the string in Question 1?  
**Answer:** The empty last line makes `min = 0`; the result preserves indentation: `"   A\n     B\n"`.

**Question 3.** In `"   A\n \n     B"`, does the middle line consisting of one space pull `min` down to 1?  
**Answer:** No, because it is a blank line **in the middle**. `min = 3`, result `"A\n\n  B"`.

**Question 4.** What does `" \r\n \r\n".stripIndent()` return?  
**Answer:** `"\n\n"`, because the two terminators are preserved while blank lines become empty strings.

**Question 5.** Why can `"   A\n     B\n".indent(-3)` produce a different result from `stripIndent()`?  
**Answer:** `indent(-3)` removes up to three leading characters on each line as requested; `stripIndent()` computes common indent automatically and includes the empty last line, so it strips no indentation in this example.

**Question 6.** When needing to sign raw data containing CRLF, should you call `stripIndent()` before computing the signature without agreement from both parties?  
**Answer:** No. The method normalizes line endings and can alter content; signatures/checksums must use the same agreed byte representation.

## 9. Official Documentation

- [Java SE 26 — `String.stripIndent()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#stripIndent()) — contract on blank lines, determining `min`, LF normalization, trailing newline, and `Since: 15`.
- [Java SE 26 — `String.indent(int)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#indent(int)) — to distinguish explicit indentation rules and trailing newline behavior.
- [Java SE 25 — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html) — how the compiler processes incidental whitespace, closing delimiter position, and newlines.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378) — design description when text blocks became a standard feature in Java 15.