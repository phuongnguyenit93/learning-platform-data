# Testing Content Across Operating Systems — Java Text Blocks and Text Whitespace

> **Module:** Java 14 → **Text Whitespace**. Topic: **Testing Content Across Operating Systems**. Text blocks first appeared as a preview in Java 13, continued as a preview in Java 14, and became **standard in Java 15 (JEP 378)**. This lesson uses only knowledge still applicable to modern Java: handling line endings, spaces, tabs, UTF-8 characters, and testing strings/files on Windows, Linux, and macOS. Examples use a current JDK (such as 21 or 25), compiled for Java 17 language level. No old JDK 14 installation or `--enable-preview` flag is needed.

## 1. The Practical Problem: Same Source Code, Different Operating Systems — What Can Differ?

An application may be developed on Windows, tested inside a Linux container, and run on macOS. The code contains a text block:

~~~java
String message = """
        Alpha
        Beta
        """;
~~~

Across all three environments, **the `String` value of the text block above remains `"Alpha\nBeta\n"`**, provided the Java source preserves the same content and indentation rules. Java normalizes line terminators inside text blocks to **LF**. However, operations involving files, consoles, or external systems **are not automatically normalized the same way**.

Three distinct layers commonly cause confusion:

1. **`.java` source code**: editors/Git may store lines with LF (`\n`), CRLF (`\r\n`), or more rarely CR (`\r`).
2. **`String` value in the program**: the text block has been processed by Java, applying line-terminator normalization, incidental white space stripping, and escape sequence translation.
3. **Runtime bytes/files/output**: governed by file-writing APIs, charsets, actual data, and sometimes `System.lineSeparator()`; not necessarily matching how `.java` source lines end.

**Testing goal:** every test must state whether it verifies **`String` character content**, **file content after reading/writing**, or **exact bytes**. Do not use one kind of comparison as a stand-in for all of them.

## 2. Learning Outcomes

After completing this lesson, you will be able to:

- Explain LF, CRLF, and CR, and why Java text blocks yield consistent content when source files move across operating systems.
- Distinguish **source newlines**, **newlines inside a `String`**, **newlines produced by file-writing APIs**, and **newlines displayed by a console**.
- Write assertions checking exact `\n`, `\r`, final newlines, leading/trailing spaces, and tabs.
- Test text block values containing indentation, blank lines, and trailing spaces preserved with `\s`.
- Read/write files using `Files.readString`/`Files.writeString` with an explicit charset; know when to compare `Files.readAllBytes`.
- Use line-ending normalization **only when permitted by the contract**, without masking bugs in byte-exact formats.
- Design golden-file tests and CI running across Windows, Linux, and macOS to catch real discrepancies.
- Handle the effects of IDE/Git settings, console encodings, and fixture files without confusing them with Java syntax.

## 3. Official Mechanism: Text Blocks Have Three Processing Steps

According to Java Language Specification §3.10.6, text block content is processed in this order:

1. **Normalize line terminators** in the content: `\r\n` → `\n`, and `\r` → `\n`.
2. **Strip incidental white space**: compute and remove unnecessary indentation and process trailing white space using an algorithm equivalent to `String.stripIndent()`.
3. **Interpret escape sequences**: such as `\n`, `\t`, `\s`, `\\`, and backslash line continuation.

This order is crucial. In particular, the `\s` escape is interpreted **after** incidental white-space processing, so it can introduce a trailing space that cannot be stripped in the earlier phase.

| Symbol | Unicode | Explanation |
| --- | --- | --- |
| LF, `\n` | U+000A | One *line feed* character. |
| CR, `\r` | U+000D | One *carriage return* character. |
| CRLF, `\r\n` | U+000D + U+000A | **Two consecutive characters**, typically one line break in Windows files. |
| Space, ` ` | U+0020 | One ordinary space. |
| Tab, `\t` | U+0009 | Tab character; rendered width depends on the tool. |
| Nonbreaking space | U+00A0 | Non-breaking space; not equivalent to ASCII space in all operations. |

A program may run on Windows where `System.lineSeparator()` is `"\r\n"`, yet an ordinary text block still has `\n` in its value. **Do not use `System.lineSeparator()` as the default expectation for a text block's value.**

### Quick illustrative example

~~~java
String block = """
        A
        B
        """;
String expected = "A\nB\n";
~~~

Both variables hold **the same content**. The line break right after the opening `"""` is a required part of the syntax and **does not automatically create a leading `\n`**. The closing delimiter on its own line gives the value a trailing `\n`.

## 4. Standalone Runnable Example: Verifying Text Block Stability Across Operating Systems

Create **`CrossPlatformTextBlockDemo.java`**:

~~~java
public class CrossPlatformTextBlockDemo {
    public static void main(String[] args) {
        String actual = """
                Alpha
                  Beta
                Gamma
                """;

        String expected = "Alpha\n  Beta\nGamma\n";

        System.out.println(actual.equals(expected));
        System.out.println(actual.startsWith("\n"));
        System.out.println(actual.endsWith("\n"));
        System.out.println(actual.indexOf('\r') == -1);
        System.out.println(
                actual.replace(" ", "·").replace("\n", "|"));
    }
}
~~~

Compile with a current JDK (specifying UTF-8 ensures consistent source reading for Vietnamese characters and special symbols):

~~~bash
javac -encoding UTF-8 --release 17 CrossPlatformTextBlockDemo.java
java CrossPlatformTextBlockDemo
~~~

**Exact stdout:**

~~~text
true
false
true
true
Alpha|··Beta|Gamma|
~~~

Analysis:

- `expected` uses `\n` escapes to specify **the exact characters required**.
- `actual.equals(expected)` is `true`, independent of `System.lineSeparator()`.
- `startsWith("\n")` returns `false` even though the text block opening delimiter requires a line break.
- `endsWith("\n")` returns `true` because the closing delimiter is on its own line.
- `indexOf('\r') == -1` confirms there is no CR in the content.
- After replacing spaces with `·` and LF with `|`, you can see the `Beta` line retains **two essential spaces** of indentation while source indentation was stripped.

This example tests the **runtime value**. It does not assert that `.java` files on every machine have identical bytes; source can use LF or CRLF, and when compiled properly, the text block value is normalized.

## 5. Why Must You Check the Trailing Newline?

Two text blocks are both valid yet produce different values:

~~~java
String withFinalLf = """
        one
        two
        """;
~~~

Value: `"one\ntwo\n"`.

~~~java
String withoutFinalLf = """
        one
        two""";
~~~

Value: `"one\ntwo"`.

**The difference is not the operating system**, but **the position of the closing `"""`**. Golden files, snapshots, SQL text, and output formats may require strictly having or omitting a trailing newline; if assertions only compare line by line, that difference is easy to miss.

### Standalone runnable example

Create **`FinalNewlineTestDemo.java`**:

~~~java
public class FinalNewlineTestDemo {
    public static void main(String[] args) {
        String withFinalLf = """
                one
                two
                """;

        String withoutFinalLf = """
                one
                two""";

        System.out.println(withFinalLf.equals("one\ntwo\n"));
        System.out.println(withoutFinalLf.equals("one\ntwo"));
        System.out.println(withFinalLf.endsWith("\n"));
        System.out.println(withoutFinalLf.endsWith("\n"));
        System.out.println(withFinalLf.lines().count());
        System.out.println(withoutFinalLf.lines().count());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 FinalNewlineTestDemo.java
java FinalNewlineTestDemo
~~~

**Exact stdout:**

~~~text
true
true
true
false
2
2
~~~

`String.lines()` returns 2 lines for both strings; it **does not create an extra empty line after a trailing line terminator**. Therefore counting lines is **not enough** to check for a trailing newline. Use `equals` or `endsWith("\n")` when exactness is required.

## 6. Testing White Space: Spaces, Tabs, and Line Ends

Cross-OS pitfalls are not limited to `\r\n` vs. `\n`. IDEs can convert tabs to spaces, Git can flag trailing white space, or a formatter can change alignment. Distinguish:

- **Incidental indentation**: white space used to align Java code, normally removed by Java from the text block.
- **Meaningful white space in content**: spaces between words, extra JSON/HTML indentation, literal tab characters, or trailing spaces that must be preserved.
- **Invisible trailing spaces**: extra white space after the last character on a line, normally stripped by text blocks unless an appropriate escape is used.
- **Blank lines**: can be part of the value and must be counted separately from the line terminator after the opening delimiter.

According to official guidance, the indentation algorithm treats **each tab character as one white space character** when determining indentation; it does not simulate an editor's 4- or 8-column tab width. Consequently, source code mixing tabs and spaces can **look aligned in one editor** while producing unexpected results.

**Convention to follow:** pick one consistent indentation style for text blocks; when white space is part of a protocol or format requiring exactness, write tests verifying actual characters rather than just inspecting source code.

### Preserving a trailing space with `\s`

~~~java
String text = """
        A\s
        B
        """;
~~~

Expected value: `"A \nB\n"` — containing **one space between A and the newline**. Because the `\s` escape is interpreted after incidental white-space stripping, that space is preserved.

### Standalone runnable example: spaces and tabs

Create **`WhitespaceEscapeTestDemo.java`**:

~~~java
public class WhitespaceEscapeTestDemo {
    public static void main(String[] args) {
        String trailingSpace = """
                A\s
                B
                """;

        String containsTab = """
                A\tB
                """;

        System.out.println(trailingSpace.equals("A \nB\n"));
        System.out.println(trailingSpace.contains("A \n"));
        System.out.println(containsTab.equals("A\tB\n"));
        System.out.println(containsTab.indexOf('\t') == 1);
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 WhitespaceEscapeTestDemo.java
java WhitespaceEscapeTestDemo
~~~

**Exact stdout:**

~~~text
true
true
true
true
~~~

`\t` in content produces a real tab, not an equivalent number of spaces. `String.replace(" ", "·")` will not reveal tabs; when inspection is needed, display `\t` with a distinct marker or print character code points.

**Do not "fix" every white-space mismatch with `trim()` or `strip()`:** they can remove valid characters that tests must preserve, especially in fixed-column data, checksummed files, multiline code snippets, or white-space-sensitive formats.

## 7. Testing Leading and Trailing Blank Lines

The line terminator after the opening `"""` only ends the opening delimiter. To produce an `\n` **at the start of the value**, there must be **an actual blank line** right after the opening delimiter line:

~~~java
String withLeadingEmptyLine = """

        Header
        """;
~~~

The value is `"\nHeader\n"`. If a blank line is accidentally added or removed while editing on another OS, the source still compiles, yet the runtime content changes.

Appropriate check:

~~~java
if (!withLeadingEmptyLine.equals("\nHeader\n")) {
    throw new AssertionError("unexpected leading/trailing blank lines");
}
~~~

This is a **statement snippet** inside a method where `withLeadingEmptyLine` is in scope. Asserting the full value is clearer than checking `lines().count()` or inspecting console output, because some terminals do not make trailing blank lines obvious.

**Distinguish two policies:**

- Flexible text content: some blank-line or margin variations are allowed by the contract.
- Protocol structures, snapshots, API payloads, or signed data: every character, including white space, may have to **match exactly**.

Do not turn an exact-match test into a comparison after `strip()` if the contract does not allow it.

## 8. Text Blocks Normalize Source; Files Read from Disk Do Not Necessarily Do So

A `String` compiled from a text block normally uses LF. By contrast, `Files.readString(path, UTF_8)` reads **characters from the actual bytes in a file**. If the file has CRLF, the resulting string contains CRLF. This API **does not automatically normalize line endings like the text block compiler**.

Example:

~~~java
String fromTextBlock = """
        A
        B
        """;
String fromCrLfFile = "A\r\nB\r\n";
~~~

`fromTextBlock.equals(fromCrLfFile)` is **`false`**, even though in a typical editor both snippets may look identical.

There are two different testing strategies:

1. **Exact comparison:** use `expected.equals(actual)` or byte comparison when CRLF/LF is part of the contract.
2. **Logical comparison after normalization:** only when the format specification **allows** LF, CRLF, or CR as equivalent line breaks, normalize them to LF before comparing.

Do not choose strategy 2 merely to make tests "green" if real data requires exactness.

### Method for normalizing line endings per contract

~~~java
static String normalizeToLf(String text) {
    return text.replace("\r\n", "\n").replace('\r', '\n');
}
~~~

This is a **method snippet**. Replacing `\r\n` before `\r` is important: it prevents turning one CRLF into two LFs. The method handles only **CRLF and CR**, and does not convert spaces, tabs, form feeds, or arbitrary Unicode line separators.

### Standalone runnable example: simulating three file styles

Create **`LineEndingNormalizationDemo.java`**:

~~~java
public class LineEndingNormalizationDemo {
    static String normalizeToLf(String text) {
        return text.replace("\r\n", "\n").replace('\r', '\n');
    }

    public static void main(String[] args) {
        String lf = "A\nB\n";
        String crlf = "A\r\nB\r\n";
        String cr = "A\rB\r";

        System.out.println(normalizeToLf(lf).equals(lf));
        System.out.println(normalizeToLf(crlf).equals(lf));
        System.out.println(normalizeToLf(cr).equals(lf));
        System.out.println(crlf.equals(lf));
        System.out.println(lf.lines().count());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 LineEndingNormalizationDemo.java
java LineEndingNormalizationDemo
~~~

**Exact stdout:**

~~~text
true
true
true
false
2
~~~

The fourth line `false` proves there is a **real character difference** before normalization. The normalization helper returns identical content when the input carries any of the three permitted newline styles.

Note: **`String.lines()` recognizes `\n`, `\r`, and `\r\n` as line breaks while stripping the line separators**. Therefore, comparing lists of lines can discard separator types and final newlines. If you need to detect those differences, **do not compare only `lines()`**.

## 9. When Writing Files, Distinguish `Files.writeString` and `Files.write(lines)`

Two Java NIO APIs are very easy to confuse:

| API | Key line-ending rule |
| --- | --- |
| `Files.writeString(path, text, UTF_8)` | Writes characters **exactly as present in `text`**, including LF or CRLF; does not append a separator. |
| `Files.readString(path, UTF_8)` | Reads characters back from the file's real bytes, preserving line endings in the file. |
| `Files.write(path, Iterable<CharSequence>, UTF_8)` | Writes **each line** and appends the **platform line separator** after each line. |
| `Files.readAllLines(path, UTF_8)` | Reads a list of lines, **stripping separators**; unsuitable when line endings must be verified verbatim. |
| `Files.readAllBytes(path)` | Returns **actual bytes**; use when checking encoding, BOM, LF/CRLF, or byte-exact golden files. |

Because `Files.writeString` does not convert LF to CRLF according to the OS, you can generate an identical LF UTF-8 file across Windows, Linux, and macOS. However, with `Files.write` taking a list of lines, when operating systems have different `System.lineSeparator()` values, the **bytes can differ** even when every line's data is identical.

Use the API suited to your goal rather than relying on a blanket belief that "Java converts line endings by OS automatically."

### Standalone runnable example: `writeString` preserves the `String` verbatim

Create **`WriteStringRoundTripDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class WriteStringRoundTripDemo {
    public static void main(String[] args) throws Exception {
        String content = """
                Cà phê
                Java
                """;

        Path file = Files.createTempFile("tb-roundtrip-", ".txt");
        try {
            Files.writeString(file, content, StandardCharsets.UTF_8);

            String restored =
                    Files.readString(file, StandardCharsets.UTF_8);
            byte[] expected =
                    content.getBytes(StandardCharsets.UTF_8);
            byte[] actual = Files.readAllBytes(file);

            System.out.println(restored.equals(content));
            System.out.println(Arrays.equals(actual, expected));
            System.out.println(restored.indexOf('\r') == -1);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 WriteStringRoundTripDemo.java
java WriteStringRoundTripDemo
~~~

**Exact stdout when file write/read succeeds:**

~~~text
true
true
true
~~~

What was verified:

- `Files.writeString` writes the exact content in UTF-8 without adding OS-specific CRLF.
- `Files.readString` reads back the exact characters, including the trailing `\n`.
- `Arrays.equals` confirms the **actual bytes in the file** match encoding `content` directly with UTF-8.
- `finally` cleans up the temporary file after the test so no artifact is left on disk.

The program uses Java's temporary directory; if the environment disallows creating files, the test fails due to I/O conditions—**not because of text block semantics**. In CI, ensure appropriate temporary file permissions for the runner environment.

### Standalone runnable example: line list uses the platform separator

Create **`WriteLinesPlatformDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class WriteLinesPlatformDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("line-api-", ".txt");

        try {
            Files.write(file, List.of("A", "B"),
                    StandardCharsets.UTF_8);

            String actual =
                    Files.readString(file, StandardCharsets.UTF_8);
            String expected = "A" + System.lineSeparator()
                    + "B" + System.lineSeparator();

            System.out.println(actual.equals(expected));
            System.out.println(actual.endsWith(
                    System.lineSeparator()));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 WriteLinesPlatformDemo.java
java WriteLinesPlatformDemo
~~~

**Exact stdout when I/O succeeds:**

~~~text
true
true
~~~

`System.lineSeparator()` reflects the Java environment's line separator at startup: typically `"\r\n"` on Windows and `"\n"` on Linux/macOS. The program **does not print the separator value**, so the boolean outputs look the same; file bytes across OSes can still differ.

If the **file contract specifies fixed LF**, use `Files.writeString` with a string already containing `\n`, rather than calling `Files.write` with a list of lines and expecting identical bytes across every OS.

## 10. Charset and Unicode Are Also Part of Cross-Platform Testing

Many bugs that look like "wrong white space" are actually **wrong charset** issues, especially with Vietnamese or special characters. Rules to apply:

- Save `.java` source files as **UTF-8** and configure the build explicitly; `javac -encoding UTF-8 --release 17` ensures non-ASCII characters are handled consistently.
- When writing/reading test files, specify `StandardCharsets.UTF_8`. The Java 11+ `Files.readString(path)`/`Files.writeString(path, text)` overloads default to UTF-8, yet writing the charset explicitly makes the contract clear to readers.
- Do not infer from console output. Console encoding, fonts, and terminals can display Vietnamese characters differently while `String.equals` or UTF-8 bytes remain accurate.
- Determine whether fixtures have a **BOM** (byte-order mark). A U+FEFF character at the start of data can break comparisons. Do not strip BOM automatically if the format requires byte preservation.
- **Unicode normalization (NFC/NFD) differs from newline normalization.** Two ways of representing Vietnamese diacritics can look identical yet have different code point sequences; Java does not normalize to NFC just because you used a text block. Apply `java.text.Normalizer` only when specified by the data contract.
- `String.length()` counts **UTF-16 code units**, not UTF-8 byte count or user-perceived characters. When testing Unicode content, compare with `equals` and specify the encoding standard.

### Checking bytes when high stability is required

~~~java
byte[] expectedBytes =
        expected.getBytes(java.nio.charset.StandardCharsets.UTF_8);
byte[] actualBytes = java.nio.file.Files.readAllBytes(path);
boolean same = java.util.Arrays.equals(
        expectedBytes, actualBytes);
~~~

This is a **snippet inside a method** with `expected` as a `String` and `path` as a `Path`. Byte comparison is useful for snapshot files, signed payloads, or protocols requiring exact encoding + line endings. If the rule only concerns logical content, `String` checks can be easier to read.

**Caution:** signed, hashed, checksummed data or reproducible artifacts generally require **exact byte comparison** without normalizing line endings after reading, as doing so can mask critical discrepancies.

## 11. Exact Comparison vs. Normalized Comparison: Choosing the Right Contract

| Situation | Appropriate test type | Why |
| --- | --- | --- |
| Text block used for static SQL/HTML/JSON in code | `String.equals(expected)` when white space matters | Verifies real line breaks and indentation. |
| Human-readable content where LF/CRLF are both acceptable | Normalize CRLF/CR to LF, then compare | Eliminates differences **permitted by the contract**. |
| Export file specified as **LF** | Exact String/byte comparison with LF | Detects output violating LF. |
| File output must use the OS's native separator | Expect `System.lineSeparator()` when genuinely required | Avoids hardcoding CRLF/LF contrary to the contract. |
| Fixture file verified by checksum or signature | Compare raw bytes without normalization | A single differing byte must fail. |
| Content requiring trailing spaces preserved | Compare bytes/`equals`; test `\s` and spaces | `strip()` can remove meaningful information. |
| Comparing content read via `readAllLines` | Only when line endings do not need preservation | The API returns lines without separators. |
| Checking start/end of string | Use `startsWith`, `endsWith`, or `equals` | `lines().count()` does not verify a trailing newline. |

**Do not use `actual.trim().equals(expected.trim())` as a default solution.** It discards leading/trailing characters that may be important and lets tests miss bugs. `String.strip()` is not a universal fix either. Normalization should only affect **differences defined as equivalent**.

If a test normalizes line endings, add a comment/README explaining why the contract allows it. Otherwise, future maintainers may mistake normalization for a mandatory Java technical requirement rather than a business choice.

## 12. Techniques for Making Invisible White Space Visible

When an assertion fails, an `expected != actual` message sometimes fails to pinpoint the differing character. You can render them with explicit symbols:

~~~java
static String visible(String text) {
    return text
            .replace("\r", "␍")
            .replace("\n", "␊\n")
            .replace("\t", "⇥")
            .replace(" ", "·");
}
~~~

This is a **method snippet** for diagnostics. For `"A \r\nB\t"`, it displays space as `·`, CR as `␍`, LF as `␊`, and tab as `⇥`. The symbols do not mutate the original `String`; they merely create a presentation string to spot discrepancies.

Additional tips:

- Check the first differing index rather than dumping huge contents (especially with confidential fixtures).
- Use `codePointAt` or iterate over characters to print Unicode values such as U+000D, U+000A, U+0009, U+0020.
- Display `expected.length()`/`actual.length()`, remembering those are UTF-16 code unit counts, **not byte counts**.
- Log the index of the mismatch and a short window around it, avoiding printing sensitive payloads to CI logs.
- For files, use a hex viewer or compare `Files.readAllBytes` to see bytes `0D 0A` vs. `0A`.

### Standalone runnable example: clearly diagnosing CRLF vs. LF differences

Create **`WhitespaceVisualizerDemo.java`**:

~~~java
public class WhitespaceVisualizerDemo {
    static String visible(String value) {
        return value.replace("\r", "␍")
                .replace("\n", "␊")
                .replace("\t", "⇥")
                .replace(" ", "·");
    }

    public static void main(String[] args) {
        String lf = "A \nB";
        String crlf = "A \r\nB";

        System.out.println(visible(lf));
        System.out.println(visible(crlf));
        System.out.println(lf.equals(crlf));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 WhitespaceVisualizerDemo.java
java WhitespaceVisualizerDemo
~~~

**Exact stdout if the terminal renders Unicode properly:**

~~~text
A·␊B
A·␍␊B
false
~~~

On terminals that do not support `·`/`␍`/`␊` glyphs, the visual appearance may vary, yet `lf.equals(crlf)` is still `false`. Therefore tests should assert **values**, not rely on terminal screenshots.

## 13. Golden Files / Snapshots: Where Multiple Operating Systems Often Cause Test Flakiness

A *golden file* is a reference file used as the expectation. When Git or an editor flips LF ↔ CRLF, a byte comparison can fail even though line-by-line text looks unchanged; conversely, line-only tests can miss bugs they should catch.

Safe workflow:

1. **Define the expected standard**: does the fixture require fixed LF, or may each OS use its own separator?
2. **Define the charset**: for text content, prefer UTF-8 and specify whether a BOM is allowed.
3. **Choose the right comparison API**: `Files.readString` to preserve separator characters; `readAllBytes` if bytes must match; `readAllLines` only when separators do not matter.
4. **Check the trailing newline**: many formatters/editors append a trailing newline by policy; if it must be preserved, assert `endsWith("\n")` or compare the entire file.
5. **Check tabs/spaces and trailing white space**: text blocks run an indentation-stripping algorithm, whereas fixture files do not automatically apply that algorithm.
6. **Lock down Git conversion policies**: if fixtures mandate LF, configure `.gitattributes` for those file types; if fixtures require immutable bytes, do not enable text conversion.
7. **Run tests across multiple OSes** and record results; on failure, compare code points/bytes before updating expectations.

**Illustrative** policy example in a Git repository's `.gitattributes`:

~~~gitattributes
*.java text eol=lf
*.golden text eol=lf
*.bin -text
~~~

- `.java` and `.golden` files are assigned LF line endings in the working tree in Git environments supporting this setting.
- `.bin` files are treated as binary data without text line-ending conversion.
- This is a **source-control convention**, not Java syntax, and **does not replace tests**. Audit existing fixture files before changing policies, especially Windows-specific files that require CRLF.

**Avoid a blanket "every test normalizes LF" rule**: for a file with exact byte requirements, that hides discrepancies. Conversely, if the contract treats CRLF and LF as equivalent, a test failing solely due to fixture line endings is overly strict.

## 14. Self-Contained Test Example: Independent of JUnit or OS

When learning, you can use `main` with `AssertionError` to demonstrate conditions. In real projects, move to JUnit or your supported test framework while keeping the same expectation logic. The benefit of standalone examples is that they run on any machine with a suitable JDK without downloading dependencies.

Create **`CrossPlatformAssertionsDemo.java`**:

~~~java
public class CrossPlatformAssertionsDemo {
    private static void requireEqual(
            String expected, String actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label + " mismatch");
        }
    }

    private static String normalizeToLf(String input) {
        return input.replace("\r\n", "\n").replace('\r', '\n');
    }

    public static void main(String[] args) {
        String report = """
                Name: Java
                Count: 2
                """;

        requireEqual("Name: Java\nCount: 2\n",
                report, "text block");

        String windowsFile = "Name: Java\r\nCount: 2\r\n";
        requireEqual(report, normalizeToLf(windowsFile),
                "line ending equivalent by contract");

        String withSpace = """
                X\s
                """;
        requireEqual("X \n", withSpace,
                "trailing space");

        if (!report.endsWith("\n")
                || report.indexOf('\r') != -1) {
            throw new AssertionError("unexpected line ending");
        }

        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 CrossPlatformAssertionsDemo.java
java CrossPlatformAssertionsDemo
~~~

**Exact stdout:**

~~~text
all checks passed
~~~

Explanation of each check:

- `requireEqual` compares the **entire string** to preserve white space, line endings, and the trailing newline.
- `report` is a Java text block with LF normalized by the compiler.
- `windowsFile` simulates CRLF file content; it is treated as equivalent only after applying the chosen **`normalizeToLf` policy**.
- `withSpace` verifies the `\s` escape preserves one trailing space on the line.
- The final assertion ensures the text block ends with LF and contains no CR.

This pattern works well as a first step before migrating to a full testing framework. **Do not print raw failing payloads** in systems handling confidential data; use labels, mismatch indices, or safe diagnostic markers.

## 15. Test Matrix Across Windows, Linux, and macOS

Writing accurate tests is not enough; when file formats, buffers, or external tools are involved, run the same test suite on at least two distinct OSes if the project actually targets multiple platforms.

| Item | Linux | Windows | macOS | What to observe |
| --- | --- | --- | --- | --- |
| `String` from the same text block | Run | Run | Run | **Identical LF values** when source is equivalent. |
| `String` read from a CRLF fixture | Run | Run | Run | `Files.readString` preserves actual CRLF in the file. |
| `Files.writeString(..., UTF_8)` from LF string | Run | Run | Run | File bytes are identical for identical input. |
| `Files.write(..., lines, UTF_8)` | Run | Run | Run | Uses the **running OS's** line separator; test per contract. |
| Fixtures and golden files | Run | Run | Run | Did Git/editor policies change LF/CRLF, BOM, or trailing spaces? |
| Console encoding | Observe | Observe | Observe | Unicode rendering may differ; **do not replace assertions with visual console checks**. |
| Paths/temporary files | Run | Run | Run | Use `Path.of`/`Files.createTempFile`; avoid hardcoding OS-specific slashes/backslashes. |

Commands to run the examples:

~~~bash
javac -encoding UTF-8 --release 17 CrossPlatformTextBlockDemo.java
java CrossPlatformTextBlockDemo

javac -encoding UTF-8 --release 17 FinalNewlineTestDemo.java
java FinalNewlineTestDemo

javac -encoding UTF-8 --release 17 WhitespaceEscapeTestDemo.java
java WhitespaceEscapeTestDemo

javac -encoding UTF-8 --release 17 LineEndingNormalizationDemo.java
java LineEndingNormalizationDemo

javac -encoding UTF-8 --release 17 WriteStringRoundTripDemo.java
java WriteStringRoundTripDemo

javac -encoding UTF-8 --release 17 WriteLinesPlatformDemo.java
java WriteLinesPlatformDemo

javac -encoding UTF-8 --release 17 WhitespaceVisualizerDemo.java
java WhitespaceVisualizerDemo

javac -encoding UTF-8 --release 17 CrossPlatformAssertionsDemo.java
java CrossPlatformAssertionsDemo
~~~

Each example belongs in a **separate file**, whose filename matches its `public class`. You do not need to run `.java` files using an absolute Windows or Linux path; simply run the commands from the directory containing the files.

If using a CI matrix, you can execute these same commands in Linux/Windows/macOS jobs. When testing OS-specific behavior, **do not override `line.separator` inside one JVM and assume you have reproduced all of Windows**: OSes also differ in filesystems, permissions, locales, shells, and I/O configuration. A real matrix remains necessary when a product supports multiple platforms.

## 16. Pitfalls Not to Confuse with Text Block Bugs

### 16.1. A JSON template does not mean valid JSON

A text block containing JSON looks tidy, yet Java **does not automatically parse JSON**. If you add user data via string concatenation, you still must escape JSON with an appropriate serializer. A text block is just a way to declare a `String`, not a safe JSON builder.

### 16.2. SQL is not automatically safe inside a text block

Text blocks make SQL queries easier to read, yet dynamic data should still be passed using **prepared statements/parameters**. Do not concatenate raw input into SQL and think `"""` reduces SQL injection risk.

### 16.3. Console output is not proof of bytes

`System.out.println(text)` can append the **operating system's line separator** after the content. If `text` already has a trailing LF, the console may display an extra blank line or two consecutive newline styles. Test using `String.equals` or file bytes rather than inferring by eye from the console. Specifically, `System.out.println` appends a separator based on `PrintStream` configuration; this behavior is **separate** from text blocks.

### 16.4. Path separator differs from line separator

`Path.of("data", "expected.txt")` lets Java handle paths properly for the OS. `System.lineSeparator()` gets the environment's line break; `File.separator` or `/` and `\` in paths have **nothing to do** with LF/CRLF inside file content. Do not call `replace("\\", "/")` on text data just to "run on Linux."

### 16.5. The compiler and when normalization happens

Text blocks process line endings **when compiling source into a string**, not whenever any `String` object is created. Strings received over a network, read from files, environment variables, or command-line arguments are not automatically text-block-normalized.

### 16.6. Blank lines and `String.lines()`

`String.lines()` strips line terminators and does not create a new empty line merely because a string ends with a newline. If you need to distinguish `"A\n"` from `"A"`, use `equals`/`endsWith` or bytes rather than just counting lines.

### 16.7. Invisible Unicode characters

BOMs, zero-width characters, nonbreaking spaces, and Unicode combining-mark forms can cause differences even when text looks identical to the viewer. When testing character-sensitive values, **specify exact code point sequences or byte encodings**; do not call `Normalizer.normalize` or `strip` automatically unless the contract permits it.

## 17. Diagnostic Checklist When a Test Fails on Only One OS

| Question | How to verify |
| --- | --- |
| Was the String created from a text block or read from a file? | Trace the value's origin. Text blocks are normalized by the compiler; files are not automatically normalized. |
| Does the `.java` source use LF or CRLF? | Inspect the source file/CI/Git if needed; text blocks normalize content. |
| Does the fixture file contain real CRLF? | Use `Files.readAllBytes` or check `indexOf('\r')` after reading. |
| Did the test accidentally compare `System.lineSeparator()` against a text block's LF? | Review `expected` against the text block contract. |
| Was `Files.writeString` or `Files.write(lines)` called? | The former writes the exact string; the latter adds the platform separator per line. |
| Is there a trailing newline or leading blank line? | Use `startsWith("\n")`, `endsWith("\n")`, and full-string comparison. |
| Are there tabs, trailing spaces, CR, or unusual Unicode characters? | Use a white-space visualizer or safe byte/code-point dump. |
| Is the charset consistent? | Specify `UTF_8` when reading/writing files and `-encoding UTF-8` for the compiler. |
| Did Git/an editor change fixture line endings? | Check `.gitattributes`, formatter policies, and actual file bytes. |
| Is the test checking exact bytes or logical content? | Normalize only when the contract permits; do not silence failures on byte-exact files. |
| Does only console display differ? | Compare with `equals`/bytes before concluding the program produces different data. |
| Do you need to test across multiple real OSes? | Run a matrix if APIs, paths, memory, locales, or external tools depend on the OS. |

If a test fails, record **non-sensitive synthetic input**, comparison type, expected/actual lengths, first differing character, and OS/JDK/charset. Once the root cause is found, fix it at the **right layer**: source code, Git config, file-writing API, expected value, or normalization policy.

## 18. Exercises with Guided Answers

### Exercise 1 — Predict the exact text block content

~~~java
String s = """
    red
      blue
    """;
~~~

Answer: `"red\n  blue\n"`. There are two spaces before `blue` and a trailing LF, with no leading LF. Explain in order: normalization → incidental indentation → escapes.

### Exercise 2 — Why do two line-count tests both PASS?

A value `"A\nB\n"` and a value `"A\nB"` both have `lines().count() == 2`. Write assertions using `endsWith("\n")` or `equals` to distinguish them. Answer: the `lines` method does not create an extra empty line after a trailing separator.

### Exercise 3 — Testing a Windows fixture on Linux

The fixture read from disk is `"A\r\nB\r\n"` while the expected text block is `"A\nB\n"`. If the contract treats LF and CRLF as equivalent, use `normalizeToLf` before comparing; if the contract mandates fixed LF, **do not normalize**—let it fail properly so the fixture is fixed.

### Exercise 4 — Can a UTF-8 file still have CRLF?

Even when read/written with `StandardCharsets.UTF_8`, a file can still contain `0D 0A` bytes because **charset** defines character encoding, **not line-separator rules**. Point to the file-writing API and input content to explain where CRLF originates.

### Exercise 5 — Trailing space on a line

Create a text block with value `"X \n"`, containing one space after `X`. Use `\s` and write the assertion `equals("X \n")`. Do not use `trim` when comparing, as it deletes the exact character under test.

### Exercise 6 — File round-trip

Use `Files.writeString` with UTF-8 to write a text block containing Vietnamese text and LF. Read it back with `Files.readString`, compare strings and bytes, and delete the temporary file afterward. Explain why the proper API and charset must be used instead of merely checking console output.

### Exercise 7 — Designing tests for two purposes

Specify two checks for the same file:
- **Logical content:** if permitted by contract, normalize newlines then compare `String`.
- **Exact artifact:** compare `Files.readAllBytes` with expected UTF-8 bytes.

Explain why you must not use logical-check results to claim the bytes are exact.

### Exercise 8 — Running multi-OS CI

Design a Windows/Linux/macOS matrix using the same supported LTS JDK and identical build/test commands. If only one OS fails, gather the file-writing method, separator, charset, and fixture bytes instead of rushing to drop assertions. State clearly whether tests expect **identical** or **permissibly different** output across OSes.

## 19. Still-Applicable Official References

1. [JLS 25 — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): rules for normalizing line terminators, processing incidental white space, and escapes in exact order.
2. [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): explains cross-platform LF/CRLF, tabs/spaces, trailing white space, `\s`, and practical examples.
3. [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks standardized since Java 15 and design goals for readability and stability.
4. [Java SE 25 API — `String.lines()`, `stripIndent()`, `indent()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): line semantics, white-space operations, and effects on line endings.
5. [Java SE 25 API — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `write` with lines, `readAllLines`, and `readAllBytes`.
6. [Java SE 25 API — `System.lineSeparator()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#lineSeparator()): system-dependent separator, to be used per output contract rather than confused with text block LF.
7. [Java SE 25 API — `StandardCharsets.UTF_8`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html#UTF_8): standard UTF-8 charset identifier for explicit file reading/writing.

**Key takeaway:** text block source may use LF, CRLF, or CR depending on the machine, yet **the `String` value is normalized by the compiler to LF**. Files read and written do not automatically follow that rule: `readString` preserves actual separators in the file, `writeString` writes the string verbatim, while `write(lines)` uses the platform separator. Good tests must choose **exact comparison or normalized comparison** according to the contract, specify UTF-8, and thoroughly check spaces, tabs, blank lines, and trailing newlines.