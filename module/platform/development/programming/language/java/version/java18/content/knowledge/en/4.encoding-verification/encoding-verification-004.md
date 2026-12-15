# Using Byte Values and Unicode Code Points as Evidence When Terminals Misrender

## 1. Objective

In the **JAVA_VERSION_JAVA18** module, Java 18 makes UTF-8 the default charset for many Java APIs under [JEP 400](https://openjdk.org/jeps/400). However, this does not guarantee that every byte emitted to a terminal will be decoded and rendered properly. The terminal may use a different charset, an IDE may forward data through its own layer, and fonts may lack glyphs.

This lesson belongs to the **Encoding Verification** chapter. Two independent kinds of evidence will be used:

- **Hex bytes:** reveal the actual bytes, for example **c3 a9** is the UTF-8 encoding of U+00E9 (**é**).
- **Unicode code points:** reveal which values a Java string actually holds, for example U+0065 U+0301 is **e** plus a combining acute accent, distinct from U+00E9 even though they typically look alike.

Do not conclude that data is corrupted merely because the glyph on screen looks wrong. Check the code points in the **String**, the encoded bytes, the output stream's charset, and the actual bytes at the destination before modifying the program.

## 2. Four Layers to Distinguish

```text
Source code / input data
        |
        v
Java String (UTF-16 code units, Unicode code points)
        |
        | PrintStream.encode using the stream's charset
        v
Bytes on stdout / stderr
        |
        | terminal or consumer decodes bytes
        v
Characters received by terminal
        |
        | font, shaping, glyph coverage
        v
Visual image seen by user
```

| Layer | Symptom | Evidence |
| --- | --- | --- |
| Source code / input data | String is already wrong before printing | Code points, source bytes, how the file was read |
| Java output stream | PrintStream encodes inappropriately | System.out.charset(), System.err.charset() |
| Terminal / consumer | Bytes are right, decoding is wrong | Terminal charset, locale/code page, byte capture |
| Font / text renderer | Bytes and string are right, but boxes or broken emoji appear | Glyph coverage, font fallback, text shaping |

**These charsets are not the same:**

- **Charset.defaultCharset()** is the JVM's default charset. Since Java 18, the default is UTF-8 under typical configurations per JEP 400.
- **System.out.charset()** and **System.err.charset()** report the charset of each PrintStream. The **PrintStream.charset()** method was added in Java 18.
- **System.console().charset()** reports the Console's charset when a console is present. **Console.charset()** was added in Java 17; **System.console()** may return null in an IDE, service, or headless environment.
- The charset of a terminal or pipe consumer governs how the consumer decodes bytes. Java cannot infer available fonts solely from **Charset.defaultCharset()**.

Therefore, a UTF-8 default charset does not prove that System.out, the terminal, and the font all handle UTF-8 properly.

## 3. Code Points Are Not Glyphs

Java String uses UTF-16 code units. A non-BMP code point uses a surrogate pair, so String.length() is not the code point count. A user-perceived glyph may also consist of multiple code points.

| String | Code points | UTF-16 length | UTF-8 hex |
| --- | --- | ---: | --- |
| A | U+0041 | 1 | 41 |
| Precomposed é | U+00E9 | 1 | c3 a9 |
| e + combining acute | U+0065 U+0301 | 2 | 65 cc 81 |
| 🚀 | U+1F680 | 2 | f0 9f 9a 80 |
| 👩‍💻 | U+1F469 U+200D U+1F4BB | 5 | f0 9f 91 a9 e2 80 8d f0 9f 92 bb |

👩‍💻 has three code points yet is typically rendered as a single joined emoji. U+200D is ZERO WIDTH JOINER. A terminal or font that does not support this sequence may render multiple separate figures even though both the string and bytes are valid.

NFC and NFD also differ:

```java
String composed = "é";           // U+00E9
String decomposed = "e\u0301";   // U+0065 U+0301

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.codePointCount(0, composed.length())); // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
```

If two forms look alike yet equals returns false, you cannot conclude the terminal is broken. Normalize with Normalizer only when the data contract requires it; during diagnostics, record the original code points before normalizing.

## 4. Diagnostic Program on Java 18+

Save the code below as **TerminalEncodingDiagnostic.java** in UTF-8. The program prints the default charset, stdout/stderr charsets, and Console charset if available; writes a UTF-8 report file using an explicit API; verifies bytes and decodes strictly; and prints code points alongside hex bytes using ASCII characters.

```java
import java.io.Console;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;
import java.util.Locale;

public final class TerminalEncodingDiagnostic {
    private static final String SAMPLE =
            "VI|Tiếng Việt"
            + "|NFC=é"
            + "|NFD=e\u0301"
            + "|ROCKET=🚀"
            + "|DEV=👩‍💻";

    private static final Path REPORT = Path.of("terminal-encoding-report.txt");

    public static void main(String[] args) throws Exception {
        byte[] expectedUtf8 = SAMPLE.getBytes(StandardCharsets.UTF_8);
        String reportText = SAMPLE + "\n";

        Files.writeString(REPORT, reportText, StandardCharsets.UTF_8);
        byte[] reportBytes = Files.readAllBytes(REPORT);
        String restored = decodeUtf8Strict(reportBytes);

        require(reportText.equals(restored),
                "UTF-8 file read back differs from original string");
        require(reportBytes[reportBytes.length - 1] == 0x0A,
                "Report file is missing trailing LF byte");

        requireHex("é", "c3a9");
        requireHex("e\u0301", "65cc81");
        requireHex("🚀", "f09f9a80");

        // Send raw bytes in a separate run to avoid mixing two encodings.
        if (args.length > 0 && args[0].equals("raw-utf8")) {
            System.out.write(expectedUtf8);
            System.out.write(0x0A);
            System.out.flush();
            return;
        }

        System.out.println("DEFAULT_CHARSET="
                + java.nio.charset.Charset.defaultCharset().name());
        System.out.println("STDOUT_CHARSET=" + System.out.charset().name());
        System.out.println("STDERR_CHARSET=" + System.err.charset().name());

        Console console = System.console();
        System.out.println("CONSOLE_CHARSET="
                + (console == null ? "<no-console>" : console.charset().name()));

        System.out.println("SAMPLE_CODE_POINTS=" + codePointReport(SAMPLE));
        System.out.println("SAMPLE_UTF8_HEX=" + HexFormat.of().formatHex(expectedUtf8));
        System.out.println("FILE_UTF8_HEX=" + HexFormat.of().formatHex(reportBytes));
        System.out.println("FILE_ROUND_TRIP=PASS");
        System.out.println(SAMPLE);
        System.out.println("REPORT_PATH=" + REPORT.toAbsolutePath());
    }

    private static String codePointReport(String value) {
        StringBuilder result = new StringBuilder();
        value.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
            String name = Character.getName(cp);
            if (name != null) result.append('[').append(name).append(']');
        });
        return result.toString();
    }

    private static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static void requireHex(String value, String expectedHex)
            throws CharacterCodingException {
        String actualHex = HexFormat.of().formatHex(
                value.getBytes(StandardCharsets.UTF_8));
        if (!actualHex.equals(expectedHex)) {
            throw new AssertionError("Wrong UTF-8 vector: " + actualHex);
        }
    }

    private static void require(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
    }
}
```

Compile on JDK 18 or newer:

```bash
javac -encoding UTF-8 TerminalEncodingDiagnostic.java
java TerminalEncodingDiagnostic
```

The **-encoding UTF-8** flag explicitly tells the compiler the source code's charset. If the .java file was saved in the wrong encoding or the compiler reads it with the wrong encoding, String SAMPLE can already be corrupted before the program begins printing.

### How to Read the Output

- **DEFAULT_CHARSET** is typically UTF-8 from Java 18 per JEP 400.
- **STDOUT_CHARSET** is the actual charset of the PrintStream writing to stdout. **STDERR_CHARSET** may differ, so inspect it separately if error logs render differently from normal logs.
- **CONSOLE_CHARSET=<no-console>** means the JVM has no Console object; this is common when running inside an IDE, service, or headless environment. Do not treat this as a program bug.
- **SAMPLE_CODE_POINTS** shows what the String actually contains. Accented characters or emoji rendering incorrectly while code points are right points to an output/terminal/font layer issue.
- **SAMPLE_UTF8_HEX** shows the expected UTF-8 bytes generated from SAMPLE; **FILE_UTF8_HEX** shows the bytes read back from disk.
- **FILE_ROUND_TRIP=PASS** proves the report file is intact according to the program's checks. It does not prove the terminal is decoding or rendering glyphs properly.

**PrintStream.charset()** is a public API since Java 18. It can be used directly on modern JDKs to inspect the stream's own charset instead of relying on internal JVM properties.

## 5. Checking Bytes Without Trusting the Terminal

The program above writes **terminal-encoding-report.txt** using Files.writeString with explicit UTF-8 and verifies it with Files.readAllBytes. This is file-level evidence independent of how the terminal draws characters.

If you need to inspect external files, use a byte-display tool:

```powershell
Format-Hex -Path terminal-encoding-report.txt
```

On Linux or macOS, you can use:

```bash
xxd -g 1 terminal-encoding-report.txt
# or
od -An -tx1 -c terminal-encoding-report.txt
```

These tools reveal the actual bytes. For UTF-8 content with Vietnamese or emoji, look for known anchor bytes rather than reading the tool's character-preview column. For instance, precomposed é must appear as c3 a9; emoji 🚀 must appear as f0 9f 9a 80.

To inspect stdout bytes, you can run the program with output redirected to a binary file in an appropriate shell, then view the file with a hex tool. Note that some shells/IDEs have their own redirection or file-writing mechanisms; verify which tool receives stdout and whether it transcodes it. The report file written directly by Files.writeString in the program is a simpler baseline.

### Raw UTF-8 Mode

Run:

```bash
java TerminalEncodingDiagnostic raw-utf8
```

This mode uses System.out.write(byte[]) to send UTF-8 bytes directly, bypassing PrintStream's character encoder. Compare against the normal run:

- If println mode renders cleanly while raw-utf8 does not, PrintStream's charset and how the terminal decodes raw UTF-8 may not match.
- If println fails while raw UTF-8 succeeds, inspect STDOUT_CHARSET and the charset the terminal expects.
- If both render improperly while the UTF-8 file and code points are right, focus on the terminal/consumer and font.
- If SAMPLE_CODE_POINTS or file bytes are already wrong, the issue occurred before the terminal layer: check source encoding, compiler encoding, or input decoding.

Do not mix text writes and raw byte writes on the same production stream without a clear contract. Raw mode here is strictly a diagnostic check.

## 6. Distinguishing Charset Bugs from Font and Shaping Issues

Once you have confirmed that the String's code points are right, the emitted bytes match the agreed charset, and the consumer decodes bytes using that charset, any remaining discrepancy likely lies in the font or text-shaping engine.

| Symptom | Likely cause | Verification direction |
| --- | --- | --- |
| Vietnamese becomes Tiáº¿ng Viá»‡t | UTF-8 bytes decoded as another charset (mojibake) | Compare STDOUT_CHARSET, terminal charset, and actual bytes |
| Emoji becomes ? or � | Charset encoder cannot represent data or invalid bytes were replaced | Check code points, encoder, hex bytes; use a REPORT encoder when needed |
| Emoji becomes boxes/tofu | Font lacks glyph or fallback is not working | Choose a font with glyph coverage; test the same content in another terminal/font |
| e and acute accent appear detached | Font or shaping fails to combine combining mark; or string is not in the expected form | Check if code points are U+0065 U+0301; test another font |
| 👩‍💻 splits into multiple emoji | Terminal/font lacks proper ZWJ emoji sequence support | Check U+200D and test a terminal/font supporting emoji sequences |
| Vietnamese lines wrong in IDE but UTF-8 file reads cleanly | IDE console has its own configuration/decoder | Compare with an external terminal and inspect IDE encoding settings |

**Mojibake** is typically a sign of decoding bytes with the wrong charset. **Tofu** (empty boxes) is typically a sign of missing glyph coverage. The two symptoms can look similar in some fonts, so hex bytes and code points are still needed to draw a conclusion.

Valid code points do not guarantee every terminal can render the character. Unicode can contain combining marks, variation selectors, zero-width joiners, and emoji sequences; combining them into one glyph depends on the capabilities of the font and text-shaping engine.

## 7. Inspecting the Terminal Environment and Receiving Stream

### Windows

In Command Prompt or PowerShell, the following command displays the active console code page:

```powershell
chcp
```

The console code page tells you something about how the console handles text; it does not tell you whether the font has a glyph. Windows Terminal, the PowerShell host, IDEs, and piped programs can have different configuration layers. Do not blindly change the code page before checking what bytes the program is emitting.

### Linux and macOS

Check the environment's locale/charset:

```bash
locale
locale charmap
```

LANG, LC_CTYPE, and LC_ALL can affect how some native tools handle text. If Java runs over SSH, in a container, or in a pipeline, inspect both the environment of the Java process and the user-side terminal. A UTF-8 locale on the local machine does not automatically prove the remote environment uses UTF-8.

### IDEs, Log Collectors, and Pipelines

When System.console() is null, the program may be writing to an IDE, test runner, log collector, or pipe. That consumer may use a different decoder than an external terminal. Check:

- System.out.charset() and System.err.charset() of the Java process.
- Console encoding settings in the IDE or test runner.
- The charset the log viewer uses to read the log file/stream.
- Actual bytes after passing through a pipeline or SSH, if applicable.

Do not assume every tool uses the same charset simply because the Java program runs on JDK 18+.

## 8. Evidence-Based Diagnostic Procedure

When encountering a display error, follow this sequence to isolate it:

1. **Check the string before printing:** log code points with String.codePoints() and names with Character.getName. If wrong, trace back to where the String was created or input was decoded.
2. **Check expected bytes:** encode with StandardCharsets.UTF_8, print hex, and compare against reference vectors or a golden file.
3. **Check the output encoder:** read System.out.charset()/System.err.charset() on Java 18+; if a console exists, check System.console().charset().
4. **Check bytes at the destination:** write a UTF-8 file using Files.writeString or capture raw stdout, then read with Files.readAllBytes/hex viewer.
5. **Check the consumer:** verify that the terminal, shell, IDE, SSH, or log collector decodes with the right charset.
6. **Check the font:** only after both code points and bytes are right, inspect glyph coverage, font fallback, and combining mark/emoji shaping.

Decision flow:

```text
Are the String's code points right?
   |-- No --> Bug in source/input/decode before printing.
   |
   +-- Yes
        |
        v
Do the output bytes match the contract?
   |-- No --> Check PrintStream charset/encoding.
   |
   +-- Yes
        |
        v
Does the consumer decode with the right charset?
   |-- No --> Fix terminal/IDE/pipeline configuration.
   |
   +-- Yes
        |
        v
Is the glyph still wrong?
   |-- Yes --> Check font, fallback, and text shaping.
   +-- No --> Display is verified.
```

If strings undergo Unicode normalization or business transformations before printing, establish your comparison baseline prior to the transformation step. Do not treat NFC/NFD as an encoding bug if the contract permits both equivalent forms; likewise, do not normalize automatically when byte preservation is required.

## 9. Exercises

1. Run TerminalEncodingDiagnostic and record DEFAULT_CHARSET, STDOUT_CHARSET, STDERR_CHARSET, and CONSOLE_CHARSET.
2. Compare SAMPLE_CODE_POINTS and SAMPLE_UTF8_HEX. Confirm that é is U+00E9/c3a9, whereas e + acute accent is U+0065 U+0301/65cc81.
3. Open terminal-encoding-report.txt in a hex viewer. Verify the file has exact UTF-8 bytes and ends with 0a.
4. Run raw-utf8 mode and compare it with println mode. Note any differences and explain them using stream and terminal charsets.
5. Open the same file or run the same program in a different terminal/font. If bytes and code points stay unchanged while glyphs change, that proves a font/rendering issue.
6. Try adding a string with combining marks or a ZWJ emoji to the fixture. Check code points first before evaluating glyph appearance.

**Completion criteria:** you can use hex bytes and Unicode code points to prove whether a Java string is right; inspect the charsets of PrintStream and console when present; distinguish encode/decode bugs from font issues; and provide evidence at the right layer instead of guessing at default charset settings. This skill remains essential on modern JDKs even though UTF-8 has been the default charset since Java 18.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in Java 18 and its scope.
- [Java SE PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): charset() reports the charset used by the stream; available since Java 18.
- [Java SE Console](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html): console charset and reader/writer.
- [Java SE String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): codePoints() and string representation.
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme cluster boundaries and Unicode text segmentation.
