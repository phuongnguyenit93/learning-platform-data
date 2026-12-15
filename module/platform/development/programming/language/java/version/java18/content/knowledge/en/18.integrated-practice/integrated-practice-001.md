# Building a UTF-8 Fixture Bank with Vietnamese, Emoji, Invalid Bytes, and Round-Trip Verification Results

> **Chapter:** Integrated Practice  
> **Scope:** Java 18 and later; JEP 400 sets UTF-8 as the default charset on conforming JDK implementations, but this exercise always specifies `StandardCharsets.UTF_8` so that results are independent of environment configuration. Only Java APIs still supported on modern JDKs are used.

## 1. Problem Statement and Deliverables

The development team needs a **fixture bank with deterministic byte data** to test text processing in APIs, file storage, import/export, and data pipelines. If you only test ASCII strings like `hello`, many encoding bugs will remain hidden. If you only read a pre-created file from the operating system, it is hard to prove whether the input is valid UTF-8 or an intentionally malformed byte sequence.

This exercise builds the fixture bank using **a pure Java program**. The program creates files under the `fixtures/` directory, reads back the stored bytes, verifies UTF-8 decoding with a strict decoder, tests round-tripping through `String`, and then writes `report.tsv` containing the SHA-256 hash and status of each case.

After this exercise, you will be able to:

- Create fixtures containing accented Vietnamese text, multi-code-point emoji, NFC/NFD text, and a file with a UTF-8 BOM.
- Create binary files containing invalid UTF-8 bytes without depending on a text editor or operating system encoding.
- Distinguish between **error-reporting** decoding (`CodingErrorAction.REPORT`) and **character-replacing** decoding (`U+FFFD`).
- Prove round-tripping for valid data using **two criteria**: unchanged string and unchanged bytes.
- Observe that round-tripping after replacing invalid data **does not preserve source bytes**.
- Write a report that can be compared across different JDKs without fabricating results or benchmarks.

## 2. Round-Trip Model and Boundaries

For a valid UTF-8 file, we verify:

```text
Input String
   |  encode UTF-8
   v
byte[] written to file
   |  read byte[]
   v
decode UTF-8 (REPORT)
   |
   v
Decoded String -- compared to input String
   |  encode UTF-8
   v
byte[] after round-trip -- compared to byte[] in file
```

For valid UTF-8, decoding and re-encoding with the same charset must preserve the Unicode string and the exact original valid byte sequence. The two checks serve different purposes:

| Verification | How to Check | Bugs Detected |
| --- | --- | --- |
| **Text round-trip** | `expected.equals(decoded)` | Dropped, added, altered, or unintentionally normalized Unicode characters |
| **Byte round-trip** | `Arrays.equals(original, decoded.getBytes(UTF_8))` | Lost bytes, altered BOM, line endings, or unintended encoding transformations |
| **Strict decoding** | Decoder with `onMalformedInput(REPORT)` | Invalid, truncated, or improperly encoded Unicode UTF-8 byte sequences |
| **Fixture integrity check** | SHA-256 hash of bytes on disk | File modified during saving, transfer, or commit |

For **invalid** byte sequences, there is no data-preserving Unicode round-trip along the replacement decoding path: invalid bytes may turn into the `U+FFFD` (replacement character) and then be encoded into a different UTF-8 byte sequence. That is useful error-handling behavior for display, **not a mechanism for preserving binary data**.

Distinguish test outcomes carefully: an invalid-byte case is marked **PASS when the strict decoder rejects it as expected**. Here, `PASS` does not mean the file is valid UTF-8 text.

## 3. Designing the Fixture Catalog

The fixture bank uses fixed filenames and policies for easy reuse:

| File | Input | Validity | What to Prove |
| --- | --- | --- | --- |
| `01-vietnamese-nfc.txt` | `Tiếng Việt: Xin chào, Hà Nội, Đắk Lắk, cà phê.` and LF | Valid | Vietnamese diacritics and multi-byte UTF-8 are preserved |
| `02-vietnamese-nfd.txt` | Same content in Unicode NFD | Valid | Canonically equivalent strings still have different bytes from NFC; each file round-trips independently |
| `03-emoji.txt` | `😀 🚀 👩‍💻 🇻🇳` with text | Valid | Non-BMP code points, ZWJ emoji sequences, regional indicator pairs |
| `04-mixed.txt` | Combined NFC Vietnamese and emoji | Valid | No lost characters or LF line breaks in mixed text |
| `05-bom.txt` | Leading `U+FEFF` character and Vietnamese text | Valid | BOM is preserved as a single code point / three bytes at the start of the fixture |
| `06-invalid-leading.bin` | `FF` | Invalid | Leading byte not valid in UTF-8 |
| `07-invalid-continuation.bin` | `C3 28` | Invalid | Byte after leading byte is not a continuation byte |
| `08-truncated.bin` | `E2 82` | Invalid | Three-byte sequence missing its final byte |
| `09-overlong.bin` | `C0 AF` | Invalid | Overlong representation rejected by modern UTF-8 |
| `10-surrogate.bin` | `ED A0 80` | Invalid | Direct encoding of an invalid surrogate in UTF-8 |

Choosing the `.bin` extension for invalid bytes discourages default viewers from treating them as text. `report.tsv` is a **verification record**, not input data. For a fixture bank under source control, keep both the data files and the report (if evidence needs to be stored), and check for hash changes when upgrading or switching environments.

### 3.1. Why Are Both NFC and NFD Needed?

Unicode allows certain accented characters to be represented as either **a precomposed code point** or **a sequence of a base code point and combining marks**. For example, the letter `é` can be `U+00E9` or `U+0065 U+0301`.

`Normalizer.normalize(text, Normalizer.Form.NFC)` and `NFD` convert Unicode representations according to normalization rules. Two strings may be canonically equivalent after normalization yet **not equal according to `String.equals` and not share the same UTF-8 bytes**. UTF-8 encoding/decoding by itself does not normalize Unicode.

In this exercise, each fixture is compared against **its own input string**, rather than forcing every file to NFC before comparison. If an application requires normalization, define it as a separate transformation step and test it separately.

### 3.2. Emoji and `String.length()`

In Java, `String.length()` counts **UTF-16 code units**, whereas `String.codePointCount(0, text.length())` counts **Unicode code points**. A non-BMP emoji typically occupies two UTF-16 code units; the sequence `👩‍💻` contains multiple code points joined by `U+200D` (ZWJ). Therefore, do not use `length()` as the count of emoji, user-perceived characters, or UTF-8 bytes.

To count actual bytes, use `text.getBytes(StandardCharsets.UTF_8).length`. To count grapheme clusters, you need Unicode rules appropriate to the application; do not assume one code point corresponds to one displayed emoji.

## 4. Program to Generate Fixtures and Report

Create a single file `Utf8FixtureBank.java` with the contents below. Save the **source file itself** as UTF-8; the compile command will use `-encoding UTF-8`. The program requires no external libraries and only writes to the `fixtures/` directory relative to where it is run.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;

public final class Utf8FixtureBank {
    private static final Charset UTF8 = StandardCharsets.UTF_8;
    private static final Path ROOT = Path.of("fixtures");
    private static final List<String> REPORT = new ArrayList<>();
    private static int failures;

    // Fresh decoder for each verification to avoid sharing state.
    private static String strictDecode(byte[] input)
            throws CharacterCodingException {
        return UTF8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(input))
                .toString();
    }

    private static String sha256(byte[] input) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(input);
        return HexFormat.of().formatHex(hash);
    }

    private static String yesNo(boolean value) {
        return value ? "YES" : "NO";
    }

    private static void addResult(
            String name, String kind, byte[] stored, String strict,
            String textEqual, String byteEqual, String replacement,
            boolean passed) throws Exception {

        REPORT.add(String.join("\t",
                name, kind, Integer.toString(stored.length),
                strict, textEqual, byteEqual, replacement,
                sha256(stored), passed ? "PASS" : "FAIL"));

        if (!passed) {
            failures++;
        }
    }

    private static void valid(String name, String expected)
            throws Exception {
        Path file = ROOT.resolve(name);
        Files.writeString(file, expected, UTF8);
        byte[] stored = Files.readAllBytes(file);

        // Strict decode; failure on a VALID case fails the exercise.
        String decoded = strictDecode(stored);
        boolean textEqual = expected.equals(decoded)
                && expected.equals(Files.readString(file, UTF8));
        boolean byteEqual = Arrays.equals(
                stored, decoded.getBytes(UTF8));
        boolean sourceBytesEqual = Arrays.equals(
                stored, expected.getBytes(UTF8));

        addResult(name, "VALID", stored, "OK",
                yesNo(textEqual), yesNo(byteEqual), "NO",
                textEqual && byteEqual && sourceBytesEqual);
    }

    private static void invalid(String name, byte[] expectedBytes)
            throws Exception {
        Path file = ROOT.resolve(name);
        Files.write(file, expectedBytes);
        byte[] stored = Files.readAllBytes(file);

        boolean rejected;
        try {
            strictDecode(stored);
            rejected = false;
        } catch (CharacterCodingException expected) {
            rejected = true;
        }

        // This constructor replaces broken byte sequences with U+FFFD.
        String lenient = new String(stored, UTF8);
        boolean replacement = lenient.indexOf('\uFFFD') >= 0;
        boolean byteEqual = Arrays.equals(
                stored, lenient.getBytes(UTF8));
        boolean storedUnchanged = Arrays.equals(stored, expectedBytes);

        // PASS = invalid data properly rejected, replacement present, byte identity lost.
        boolean passed = rejected && replacement
                && !byteEqual && storedUnchanged;
        addResult(name, "INVALID", stored,
                rejected ? "REJECTED" : "UNEXPECTED_OK",
                "N/A", yesNo(byteEqual), yesNo(replacement), passed);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 0) {
            throw new IllegalArgumentException("Run without arguments");
        }
        Files.createDirectories(ROOT);

        String vietnamese =
                "Tiếng Việt: Xin chào, Hà Nội, Đắk Lắk, cà phê.\n";
        String nfc = Normalizer.normalize(
                vietnamese, Normalizer.Form.NFC);
        String nfd = Normalizer.normalize(
                vietnamese, Normalizer.Form.NFD);
        String emoji = "Emoji: 😀 🚀 👩‍💻 🇻🇳\n";

        // Self-check that the NFC/NFD pair serves its intended purpose.
        if (Arrays.equals(nfc.getBytes(UTF8), nfd.getBytes(UTF8))
                || !Normalizer.normalize(
                        nfd, Normalizer.Form.NFC).equals(nfc)) {
            throw new AssertionError("NFC/NFD fixture assumption failed");
        }

        REPORT.add("# java=" + Runtime.version());
        REPORT.add("# defaultCharset=" + Charset.defaultCharset().name());
        REPORT.add("file\tkind\tbytes\tstrict_utf8\ttext_equal\t"
                + "byte_equal\treplacement\tsha256\tstatus");

        valid("01-vietnamese-nfc.txt", nfc);
        valid("02-vietnamese-nfd.txt", nfd);
        valid("03-emoji.txt", emoji);
        valid("04-mixed.txt", nfc + emoji + "Kết thúc.\n");
        valid("05-bom.txt", "\uFEFFBOM: Xin chào.\n");

        invalid("06-invalid-leading.bin",
                new byte[] {(byte) 0xFF});
        invalid("07-invalid-continuation.bin",
                new byte[] {(byte) 0xC3, (byte) 0x28});
        invalid("08-truncated.bin",
                new byte[] {(byte) 0xE2, (byte) 0x82});
        invalid("09-overlong.bin",
                new byte[] {(byte) 0xC0, (byte) 0xAF});
        invalid("10-surrogate.bin",
                new byte[] {(byte) 0xED, (byte) 0xA0, (byte) 0x80});

        Files.writeString(ROOT.resolve("report.tsv"),
                String.join("\n", REPORT) + "\n", UTF8);

        REPORT.forEach(System.out::println);
        int total = 10;
        System.out.printf("TOTAL=%d PASS=%d FAIL=%d%n",
                total, total - failures, failures);
        if (failures != 0) {
            System.exit(1);
        }
    }
}
```

### 4.1. Why Does the Code Intentionally Avoid the Default Charset?

JEP 400 standardizes UTF-8 as the default charset starting in Java 18 under normal configurations, but verification code must make its data assumptions explicit. `Files.writeString(file, text, UTF8)`, `Files.readString(file, UTF8)`, `getBytes(UTF8)`, and `new String(bytes, UTF8)` use **the same explicitly specified charset**. This keeps the documentation and fixtures meaningful even when the program runs in an environment with a customized default charset.

The `defaultCharset` info in the report is only for **observing the environment**; case correctness is never evaluated based on this value. There is no need to change the locale or use custom JVM properties to force a PASS result.

### 4.2. Why Must the Decoder Be in `REPORT` Mode?

`new String(bytes, UTF8)` chooses to replace invalid sequences; it is **not** suitable when the task is to validate whether input data is valid UTF-8. For strict verification, use:

```java
String decoded = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
```

Here `bytes` is the byte array read from the file. The decoder will throw `CharacterCodingException` (such as `MalformedInputException`) when encountering invalid data. For invalid-byte fixtures, **throwing the exception** is the right behavior and counts as a PASS case. Do not compare exception messages verbatim, because the wording may vary across JDK versions.

### 4.3. Why Include `sha256` in the Report?

SHA-256 lets you confirm whether the actual bytes of a fixture remain unchanged after saving or transferring across systems. A hash is only meaningful when computed on the **bytes of the file**, not on a decoded and normalized string. Two NFC and NFD files can represent equivalent text yet have different hashes due to differing byte sequences.

Do not assume that two files having the same hash necessarily came from the same business source; hashes serve data integrity checks and do not replace Unicode contract tests.

## 5. Compiling, Running, and Inspecting Generated Files

JDK 18 or later and a writable working directory are required. Save the Java source in UTF-8 format because the source contains actual Vietnamese characters and emoji.

```bash
javac -encoding UTF-8 Utf8FixtureBank.java
java Utf8FixtureBank
```

In Windows PowerShell, the same `javac` and `java` commands work as shown above. The program creates the `fixtures` directory relative to **the directory where the command is run**; no Gradle, Maven, network, or external libraries are needed.

```text
fixtures/
  01-vietnamese-nfc.txt
  02-vietnamese-nfd.txt
  03-emoji.txt
  04-mixed.txt
  05-bom.txt
  06-invalid-leading.bin
  07-invalid-continuation.bin
  08-truncated.bin
  09-overlong.bin
  10-surrogate.bin
  report.tsv
```

**Note:** Re-running the program overwrites files of the same name in `fixtures/` with the exact exercise data. Use a separate working directory if you need to preserve fixtures added by someone else. In a real repository, you can restrict the output file set or add checks to avoid accidental overwrites.

### 5.1. Meaning of `report.tsv` Columns

| Column | Meaning |
| --- | --- |
| `file` | Fixture name, the key for locating the file under test |
| `kind` | `VALID` or `INVALID` according to the case's objective |
| `bytes` | File size in bytes, not `String` length |
| `strict_utf8` | `OK` if strict decoding succeeded; `REJECTED` if the decoder rejected it; `UNEXPECTED_OK` if invalid data was accepted |
| `text_equal` | Whether the decoded string exactly equals the expected input; `N/A` for invalid data |
| `byte_equal` | Whether the file bytes equal the bytes after decoding and re-encoding |
| `replacement` | For invalid files, whether replacement decoding produced `U+FFFD`; `NO` for the valid files generated in this exercise |
| `sha256` | Hash of the bytes read from the file |
| `status` | `PASS` if the result matches the fixture type's contract; `FAIL` if wrong |

The `# java=...` and `# defaultCharset=...` lines record the environment; everything after them is tab-delimited. You can open the file in a text editor or TSV viewer to inspect each case.

### 5.2. Expected Results Table

This is the **theoretical expectation**, not execution output captured while authoring the lesson. Byte counts and SHA-256 values for each file will be computed by the program from actual data:

| Fixture | `strict_utf8` | `text_equal` | `byte_equal` | `replacement` | `status` |
| --- | --- | --- | --- | --- | --- |
| `01-vietnamese-nfc.txt` | OK | YES | YES | NO | PASS |
| `02-vietnamese-nfd.txt` | OK | YES | YES | NO | PASS |
| `03-emoji.txt` | OK | YES | YES | NO | PASS |
| `04-mixed.txt` | OK | YES | YES | NO | PASS |
| `05-bom.txt` | OK | YES | YES | NO | PASS |
| `06-invalid-leading.bin` | REJECTED | N/A | NO | YES | PASS |
| `07-invalid-continuation.bin` | REJECTED | N/A | NO | YES | PASS |
| `08-truncated.bin` | REJECTED | N/A | NO | YES | PASS |
| `09-overlong.bin` | REJECTED | N/A | NO | YES | PASS |
| `10-surrogate.bin` | REJECTED | N/A | NO | YES | PASS |

With an unmodified fixture set, the program is **expected** to finish with `TOTAL=10 PASS=10 FAIL=0` and exit code `0`. If a discrepancy is detected, the program records `FAIL` and exits with code `1`. If the program terminates early due to an I/O exception or an anomaly in a `VALID` case, resolve that exception before treating the report as complete.

## 6. Analyzing Misleading Edge Cases

### 6.1. NFD/NFC: Equivalent After Normalization, Different Bytes

The input `02-vietnamese-nfd.txt` is normalized using `Normalizer.Form.NFD`. If you arbitrarily call `Normalizer.normalize(decoded, NFC)` before comparing bytes, the result will differ from the NFD fixture data. That is an **intentional text transformation**, not a UTF-8 bug. When verifying encoding, keep the input string as-is; when verifying normalization, write a separate case and state the exact criteria.

### 6.2. BOM: The Leading Three Bytes Are Not an Error

In `05-bom.txt`, `U+FEFF` appears at the beginning of the string. When encoded as UTF-8, this character has the byte sequence `EF BB BF`. In the example's processing path, the data is decoded into the `U+FEFF` character and re-encoded into the original three bytes.

Do not strip the BOM by default in your program and still compare bytes against the original file; if the product requires **stripping the BOM**, that is a transformation that must have its own specification, expected data, and separate test.

### 6.3. Replacement Is Not a Byte Round-Trip

For `07-invalid-continuation.bin`, the data `C3 28` has a UTF-8 leading byte followed by `(` instead of a continuation byte. A decoder using `REPORT` rejects the input. When using `new String(bytes, UTF8)`, the invalid portion may be replaced with `U+FFFD` and then encoded into the replacement character's bytes. The output is **not** equal to the original two bytes.

Do not extrapolate the number of replacement characters from a single case and treat it as a guarantee for all broken byte sequences. Verification here requires two durable pieces of evidence: the strict decoder **rejects** it, and the replacement path **does not preserve byte identity**.

### 6.4. Invalid Data Cannot Be Fixed by Switching Charsets

A `.bin` file intentionally containing invalid bytes is a negative fixture. Replacing UTF-8 with another charset just to make the file readable can hide the problem or produce wrong characters. For real user data, the handling policy must be stated explicitly: reject the import, return an error with position, or use replacement if the business rules tolerate data loss.

### 6.5. Line Endings, Clipboard, and Editing Tools

Editors can convert LF to CRLF, automatically add/remove BOMs, or auto-normalize Unicode. For a byte-verified fixture bank, such operations will alter `sha256`. Keep binary fixture data under version control and compare hashes, rather than editing files manually and assuming text that "looks the same" is sufficient.

## 7. Extending Tests for `String`-Side Errors

The bank above verifies **invalid input bytes**. Another issue is that a Java `String` can contain an unpaired UTF-16 surrogate, such as `"\uD83D"`, without forming a valid Unicode scalar value. To verify output encoding in strict mode, use a dedicated `CharsetEncoder`:

```java
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;

String brokenUtf16 = "\uD83D"; // high surrogate without low surrogate
try {
    StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(brokenUtf16));
    throw new AssertionError("Expected malformed input");
} catch (MalformedInputException expected) {
    // PASS: reject invalid UTF-16 string instead of silently losing data.
}
```

This is an **illustrative snippet placed inside a method/test with appropriate exception handling**, not a standalone Java file. `String.getBytes(UTF_8)` uses the replacement policy for invalid input; if the contract forbids data loss, choose `CharsetEncoder` with `REPORT` and handle errors explicitly.

## 8. Integrating Fixtures into Application Tests

When bringing the fixture bank into a test suite, read the file as **bytes** first and decide the decoding policy afterward:

```java
Path fixture = Path.of("fixtures", "07-invalid-continuation.bin");
byte[] raw = Files.readAllBytes(fixture);

try {
    StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(raw));
    throw new AssertionError("Must reject malformed UTF-8");
} catch (CharacterCodingException expected) {
    // PASS for the negative case.
}
```

In the snippet above, import `Path`, `Files`, `ByteBuffer`, `StandardCharsets`, `CodingErrorAction`, and `CharacterCodingException` from the standard Java API. In real testing, let the test framework verify the exception and error message produced by **the application itself**, rather than relying solely on a standalone example.

For valid files, call `Files.readString(fixture, UTF_8)` and compare against the expected string; when BOM, normalization, or line endings must be preserved, use the byte checks in the report or compare `Files.readAllBytes` against a verified snapshot.

## 9. Acceptance Criteria Table

| ID | Criterion | Expected Evidence |
| --- | --- | --- |
| U01 | All 10 fixtures created with exact names, no network needed | 5 valid text files and 5 invalid byte files exist |
| U02 | UTF-8 specified explicitly in every conversion operation | Uses `StandardCharsets.UTF_8`, independent of default charset |
| U03 | Vietnamese and emoji round-trip | Both text and byte are `YES` |
| U04 | NFC and NFD are distinguished | Two different byte sets that normalize to the same NFC string |
| U05 | BOM is verified | Leading `EF BB BF` bytes preserved in round-trip |
| U06 | Invalid bytes rejected by strict decoder | `strict_utf8=REJECTED` |
| U07 | Replacement for invalid data does not preserve source bytes | `replacement=YES`, `byte_equal=NO` |
| U08 | Per-file checksum recorded | Non-empty SHA-256 column for every fixture |
| U09 | Summary report covers all 10 cases | `TOTAL=10 PASS=10 FAIL=0` with unmodified data |
| U10 | Re-runnable on target JDK | Record `java -version`, save `report.tsv`, and compare hashes |

To use the report as JDK upgrade evidence, save the run command, JDK version, `report.tsv`, and process exit status. Do **not** conclude that two JDKs behave differently solely because `defaultCharset` or metadata differs: first examine `strict_utf8`, `text_equal`, `byte_equal`, and the hash of the same fixture.

## 10. Self-Check Questions

1. Why is `new String(bytes, UTF_8)` not enough to prove a file contains valid UTF-8?
2. When can text round-tripping succeed while hash comparison reveals that the source data was altered at another step?
3. Why can two Vietnamese strings that look identical still differ under `String.equals` and at the byte level?
4. Why are `String.length()`, code point count, and UTF-8 byte size not always equal?
5. What does it mean when an invalid-byte file is marked `PASS`? Is it a valid UTF-8 file?
6. When is `CharsetEncoder` with `REPORT` needed instead of just `String.getBytes(UTF_8)`?
7. If Git or an editor changes line endings or BOM, which part of the report helps detect it?

**Takeaway:** Treat fixtures as **byte sequences with explicit contracts**, verifying valid and invalid inputs separately. Strict decoding, text comparison, byte comparison, and SHA-256 provide complementary evidence; default UTF-8 under JEP 400 does not replace explicit charset declarations when data must be reproducible. References to consult on your current JDK: JEP 400, Javadoc for `StandardCharsets`, `CharsetDecoder`, `CharsetEncoder`, `Files`, `Normalizer`, and `String`.
