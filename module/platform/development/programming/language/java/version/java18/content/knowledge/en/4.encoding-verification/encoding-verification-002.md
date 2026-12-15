# Creating a Verification Dataset with ASCII, Vietnamese, Emoji, Combining Characters, and Empty Lines

## 1. Purpose of the Dataset

In the **JAVA_VERSION_JAVA18** module, making **UTF-8 the default charset from Java 18** under [JEP 400](https://openjdk.org/jeps/400) makes many text-processing APIs more consistent across environments. However, correctness must be proven at the **byte ↔ character boundary**: files, classpath resources, child processes, and HTTP responses still require their own encoding contracts.

This lesson belongs to the **Encoding Verification** chapter and guides you through building a small test fixture capable of catching common bugs:

- Encoding ASCII properly while corrupting Vietnamese characters or emoji.
- Falsely equating two strings that look similar visually but contain different **code points**.
- Losing empty lines, silently stripping whitespace, or altering line endings during reads/writes.
- Implicitly using the host's charset, or replacing invalid UTF-8 bytes with replacement characters without raising an error.

The dataset is defined by **content, line order, UTF-8, LF line terminators (byte `0A`), and a trailing LF at the end of the file**. This is the test contract; it does not depend on the operating system's default charset or IDE configuration.

## 2. Designing the Dataset Intentionally

Create **eight data lines**, numbered from 0. Line 5 is genuinely empty, line 6 contains **exactly one space**, and line 7 serves as a sentinel to detect dropped empty lines.

| Line | Category | Expected value | Bug it can detect |
| --- | --- | --- | --- |
| 0 | ASCII | `ASCII|ABC xyz 123 !?` | Basic character corruption or delimiter issues. |
| 1 | Vietnamese | `VI_NFC|Tiếng Việt: cà phê, đường phố` | Wrong charset, corrupted Vietnamese diacritics. |
| 2 | Emoji | `EMOJI|🚀 👩‍💻` | Broken surrogate pairs or dropped emoji joiner characters. |
| 3 | Precomposed character (NFC) | `NFC|á` | Contrast with the canonically equivalent form on line 4. |
| 4 | Combining character (NFD) | `NFD|a\u0301`, i.e., `a` + U+0301 | Unintended Unicode normalization. |
| 5 | Empty line | Empty string `""` | Dropped by blank-line filtering steps. |
| 6 | Whitespace-only line | `" "` | Mistaken for empty due to `isBlank()` or `trim()`. |
| 7 | End sentinel | `END|DONE` | Detects missing or inserted lines earlier in the file. |

**Note on combining characters:** in Java code, `"a\u0301"` contains two code points: U+0061 (`a`) and U+0301 (COMBINING ACUTE ACCENT). Meanwhile, `"á"` contains one code point, U+00E1. The two representations can look identical yet **differ under `String.equals` and have different UTF-8 bytes**. `Normalizer.normalize(..., Normalizer.Form.NFC)` is an intentional normalization operation; the base fixture must preserve both representations to test data preservation.

### Independent Anchor Bytes to Know

| String | Code points | UTF-16 code units (`length()`) | UTF-8 hex |
| --- | --- | ---: | --- |
| `A` | U+0041 | 1 | `41` |
| `á` | U+00E1 | 1 | `c3 a1` |
| `a\u0301` | U+0061, U+0301 | 2 | `61 cc 81` |
| `🚀` | U+1F680 | 2 | `f0 9f 9a 80` |
| `👩‍💻` | U+1F469, U+200D, U+1F4BB | 5 | `f0 9f 91 a9 e2 80 8d f0 9f 92 bb` |
| `""` | No code points | 0 | No character bytes; **the line's LF** is still `0a`. |

An emoji can consist of multiple code points and be rendered as a single grapheme cluster: `👩‍💻` has three code points but usually displays as one joined emoji. Thus **`String.length()`, code point count, user-perceived character count, and byte count are not the same quantity**.

## 3. Choosing a Fixture Format for Repeatable Tests

To keep tests unambiguous, use a line-based text format with these rules:

1. Bytes are encoded with `StandardCharsets.UTF_8`. Do not write a byte order mark (BOM) at the start of the file.
2. Lines are separated by LF `\n` (U+000A, byte `0A`). Do not use `System.lineSeparator()` because it varies across platforms.
3. The file has **one trailing LF** after `END|DONE`. The empty line sits **between** populated lines, distinguishing an empty record from EOF.
4. Do not call `trim()`, `strip()`, `filter(String::isBlank)`, or apply NFC/NFD normalization while writing or reading the fixture, as those operations alter the data under test.
5. Keep valid fixtures separate from **invalid** UTF-8 byte test cases. Do not inject malformed bytes into the standard fixture file.

Verification flow diagram:

```text
List<String> (8 lines, including "" and " ")
      |
      | String.join("\n", rows) + "\n"
      v
String payload
      |
      | getBytes(UTF_8)
      v
expected byte[] ---- compare ----> Files.readAllBytes(file)
                                        |
                                        | CharsetDecoder: REPORT
                                        v
                                   re-read String
                                        |
                   exact comparison + line splitting
                                        |
                           List<String> of 8 lines
```

**Why check both bytes and lines?** A text-processing step can convert `\n` to `\r\n`, insert a BOM, or alter Unicode normalization. Comparing only displayed text lets many formatting bugs slip through. Conversely, comparing only byte lengths cannot catch every wrong byte.

## 4. Self-Generating and Verifying Java 18+ Fixture Program

Save the following as `UnicodeFixture.java` in UTF-8. It is a standalone Java program requiring no third-party libraries; APIs such as `HexFormat`, `Files.readString`, and `CharsetDecoder` are available on Java 18 and modern JDKs.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;

public final class UnicodeFixture {
    private static final Path OUTPUT = Path.of("fixture-utf8-lf.txt");

    // Line 5 = "", line 6 = " " (exact single space).
    private static final List<String> ROWS = List.of(
            "ASCII|ABC xyz 123 !?",
            "VI_NFC|Tiếng Việt: cà phê, đường phố",
            "EMOJI|🚀 👩‍💻",
            "NFC|á",
            "NFD|a\u0301",
            "",
            " ",
            "END|DONE"
    );

    public static void main(String[] args) throws Exception {
        // Enforce LF, including trailing LF, instead of OS newline.
        String expectedText = String.join("\n", ROWS) + "\n";
        byte[] expectedBytes = expectedText.getBytes(StandardCharsets.UTF_8);

        // Write exact bytes without relying on a Writer's default charset.
        Files.write(OUTPUT, expectedBytes);

        byte[] actualBytes = Files.readAllBytes(OUTPUT);
        check(Arrays.equals(expectedBytes, actualBytes),
                "Bytes on disk differ from expected UTF-8 bytes");

        // Verify strict decoding without silently replacing corrupted bytes.
        String decoded = decodeUtf8Strict(actualBytes);
        check(expectedText.equals(decoded),
                "Re-read content differs from original string");
        check(expectedText.equals(Files.readString(
                OUTPUT, StandardCharsets.UTF_8)),
                "Files.readString returned unexpected content");

        // Files.readAllLines strips line terminators and preserves middle empty lines.
        List<String> actualRows = Files.readAllLines(
                OUTPUT, StandardCharsets.UTF_8);
        check(ROWS.equals(actualRows),
                "Incorrect line count, order, or values");
        check(actualRows.size() == 8, "Fixture must have 8 lines");
        check(actualRows.get(5).isEmpty(), "Line 5 must be empty");
        check(actualRows.get(6).equals(" "),
                "Line 6 must contain exactly one space");

        // Byte-level: 8 LFs, no CRs; no leading UTF-8 BOM.
        int lfCount = 0;
        for (byte b : actualBytes) {
            if (b == 0x0A) lfCount++;
            check(b != 0x0D, "CR detected; fixture must use LF");
        }
        check(lfCount == ROWS.size(), "LF count must equal 8");
        check(actualBytes[actualBytes.length - 1] == 0x0A,
                "Missing trailing LF at end of file");
        boolean hasBom = actualBytes.length >= 3
                && (actualBytes[0] & 0xFF) == 0xEF
                && (actualBytes[1] & 0xFF) == 0xBB
                && (actualBytes[2] & 0xFF) == 0xBF;
        check(!hasBom, "BOM must not be inserted");

        checkUnicodeProperties();
        checkInvalidUtf8IsRejected();

        System.out.println("PASS: " + ROWS.size()
                + " lines, " + actualBytes.length + " UTF-8 bytes");
        System.out.println("Path: " + OUTPUT.toAbsolutePath());
    }

    private static void checkUnicodeProperties() {
        String nfc = "á";
        String nfd = "a\u0301";

        check(!nfc.equals(nfd), "NFC and NFD must differ in bytes/characters");
        check(Normalizer.normalize(nfd, Normalizer.Form.NFC).equals(nfc),
                "Both representations must match after NFC normalization");

        check(hex("A").equals("41"), "Invalid ASCII");
        check(hex(nfc).equals("c3a1"), "Invalid UTF-8 NFC");
        check(hex(nfd).equals("61cc81"), "Invalid UTF-8 combining mark");
        check(hex("🚀").equals("f09f9a80"), "Invalid rocket emoji");
        check(hex("👩‍💻").equals("f09f91a9e2808df09f92bb"),
                "Invalid joined emoji");

        check(nfc.codePointCount(0, nfc.length()) == 1,
                "NFC must have 1 code point");
        check(nfd.codePointCount(0, nfd.length()) == 2,
                "NFD must have 2 code points");

        String joinedEmoji = "👩‍💻";
        check(joinedEmoji.length() == 5,
                "Joined emoji must have 5 UTF-16 code units");
        check(joinedEmoji.codePointCount(0, joinedEmoji.length()) == 3,
                "Joined emoji must have 3 code points");
    }

    private static String hex(String value) {
        return HexFormat.of().formatHex(
                value.getBytes(StandardCharsets.UTF_8));
    }

    private static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static void checkInvalidUtf8IsRejected() throws Exception {
        byte[] broken = {(byte) 0xC3, 0x28};
        try {
            decodeUtf8Strict(broken);
            throw new AssertionError("Accepted invalid UTF-8 bytes");
        } catch (CharacterCodingException expected) {
            // PASS: strict decoder detected the malformed bytes.
        }
    }

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }
}
```

Run from the directory containing the source file on JDK 18 or newer:

```bash
javac -encoding UTF-8 UnicodeFixture.java
java UnicodeFixture
```

The program creates `fixture-utf8-lf.txt` in the working directory, then prints `PASS` along with the line count and byte count when all conditions hold. The `.java` file must be saved as UTF-8 to preserve the Vietnamese characters and emoji in the source code. The `-encoding UTF-8` flag on the compile command explicitly states this requirement even if the machine has a different configuration.

**Do not use Java `assert` as mandatory test assertions** unless `-ea` is enabled, because `assert` statements may be disabled by default. The code uses explicit `AssertionError` throws so checks always execute.

### Why Include Different Kinds of Checks?

| Check | What does it protect? | Key takeaway |
| --- | --- | --- |
| `Arrays.equals(expectedBytes, actualBytes)` | Bytes on disk match the expected format | Verifies at the byte level, including line endings. |
| `decodeUtf8Strict` | Data is genuinely valid UTF-8 | `new String(bytes, UTF_8)` may replace malformed byte sequences with U+FFFD. |
| `expectedText.equals(decoded)` | No characters lost or inserted during decoding | Preserves order as well as empty lines. |
| `Files.readAllLines(...).equals(ROWS)` | Exact eight-line structure | Distinguishes `""` from `" "`; line reading alone does not reveal original newline bytes. |
| Counting `0A`, rejecting `0D`, checking BOM | Newline format and file prefix | Separate from parsed line contents. |
| Hex comparison and `Normalizer` | Precomposed and combining forms remain intact | Detects unintended Unicode changes even when glyphs look identical. |

## 5. Subtle Bugs the Fixture Should Catch

### 5.1. NFC and NFD Must Not Be Silently Swapped

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;

String nfc = "á";
String nfd = "a\u0301";

System.out.println(nfc.equals(nfd)); // false
System.out.println(Arrays.equals(
        nfc.getBytes(StandardCharsets.UTF_8),
        nfd.getBytes(StandardCharsets.UTF_8))); // false
System.out.println(Normalizer.normalize(
        nfd, Normalizer.Form.NFC).equals(nfc)); // true
```

Use intentional normalization when the problem requires comparing or searching canonically equivalent Unicode text. For **byte-exact verification**, normalizing automatically before comparison hides data mutations. If a system has an NFC normalization contract, add a dedicated test for that contract while keeping the base fixture intact to detect where input bytes are transformed.

### 5.2. Empty Lines Differ from Whitespace-Only Lines and EOF

```java
"".isEmpty();      // true
" ".isEmpty();     // false
" ".isBlank();     // true
```

When reading lines, `readLine()` returns `""` for **an existing empty line** and `null` upon reaching EOF. Do not write `if (line.isBlank()) continue;` if the format allows empty lines or meaningful whitespace.

In the fixture, lines 5 and 6 sit between populated lines, so if a processing step drops a line, the position of `END|DONE` shifts and the list equality check fails. Note that `Files.readAllLines` **strips line terminators**: to preserve the exact original newline count and style, you must still inspect the raw `byte[]` or raw string.

### 5.3. Platform-Dependent Line Endings

```java
String portable = String.join("\n", List.of("A", "", "B")) + "\n";
// Expected UTF-8 bytes: 41 0a 0a 42 0a
```

Do not use `System.lineSeparator()` in canonical data where the format specifies LF. On some machines, that call produces CRLF (`0D 0A`), causing the same test to emit different byte files. When real-world data must accept both LF and CRLF, write **two separate fixtures with separate expected results**; do not accidentally normalize and overlook discrepancies.

### 5.4. Do Not Measure Byte Size with `String.length()`

```java
String rocket = "🚀";
System.out.println(rocket.length());                 // 2 UTF-16 units
System.out.println(rocket.codePointCount(0, 2));    // 1 code point
System.out.println(rocket.getBytes(
        StandardCharsets.UTF_8).length);             // 4 bytes
```

Any size declared in bytes in a protocol or file format must be based on the **encoded bytes**. Even for ASCII, `String.length()` only happens to equal the UTF-8 byte count when the content is pure ASCII.

### 5.5. Wrong Encoding Where Content Tests Still "Look Right"

Writing and reading back with **the same wrong charset** is not enough: both ends may round-trip the same string in a test environment while violating the data contract with an external system. The fixture should therefore include **independent anchor bytes** (such as `c3a1`, `61cc81`, and `f09f9a80`), together with an explicit UTF-8 requirement, to verify the output specification.

If you are receiving bytes from a peer, validate the incoming bytes themselves using `CharsetDecoder` with `CodingErrorAction.REPORT`. A string whose invalid sequences have already been replaced with `�` cannot be used to recover the original malformed bytes; errors must be detected before or at the decoding point.

## 6. Reusing the Same Fixture Across Boundaries

This dataset is most useful when used **verbatim in multiple places**. The reference values for comparison are always `expectedText` and `expectedBytes` generated by the code in Section 4.

| Boundary | How to pass the fixture across the boundary | Evidence to compare |
| --- | --- | --- |
| File | Use `Files.write(path, expectedBytes)`, then `Files.readAllBytes(path)` | Output bytes, BOM, and LF match; lines are not truncated. |
| Classpath/JAR | Package the fixture file as a resource, open via `Class.getResourceAsStream(...)` | Resource bytes match prepared bytes; encoding is not altered during build. |
| Child process | Have the child emit the exact fixture bytes to `stdout`; parent reads `Process.getInputStream()` | Pipe bytes match. Manage `stderr` to prevent pipe deadlock. |
| HTTP | Server returns fixture bytes, e.g., `text/plain; charset=utf-8`; client uses `BodyHandlers.ofByteArray()` | Byte payload and metadata match; do not use `String` length for body length. |

If you must use a format with its own transformations (such as JSON escaping, HTTP compression, or CSV quoting rules), determine the **expected bytes after transformation according to that format**. Do not compare bytes directly across two different data layers. The base fixture data is still used to verify the decoded result after unwrapping the transport layer.

## 7. Extended Exercises with Clear Pass Criteria

1. **Vietnamese text test:** modify the word `đường` on line 1, regenerate the fixture, and verify UTF-8 using both the decoded string and raw bytes. Try decoding with an incorrect charset to observe the failure and state the exact cause.
2. **Combining Unicode test:** change `NFD|a\u0301` to `NFD|á` while keeping the NFD anchor bytes. The byte check must fail; only comparison **after NFC normalization** should report equivalence.
3. **Empty line test:** remove the `""` line or replace `" "` with `""`. The eight-line structural check must fail. Replace `\n` with `\r\n`: the newline byte check must fail.
4. **Corrupted byte test:** feed bytes `c3 28` to the strict decoder. The expected outcome is a `CharacterCodingException`; these malformed bytes do not belong in the valid fixture.
5. **Cross-environment test:** run the same program on a modern JDK across two different operating systems; the UTF-8/LF bytes of the output file must be identical, even if fonts or terminals render characters differently.

**Completion criteria:** you have a deterministic fixture containing ASCII, Vietnamese, emoji, both NFC/NFD forms, an empty line, and a space-only line; the generate-and-read program preserves exact UTF-8 bytes, eight lines, and eight LFs; and the checks reject invalid bytes while exposing unintended Unicode mutations. This provides a solid foundation for verifying the effect of Java 18's default UTF-8 on modern JDKs instead of relying on console display behavior.

**References:** [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400), [Java `Normalizer` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html), [Unicode Normalization Forms (UAX #15)](https://www.unicode.org/reports/tr15/).
