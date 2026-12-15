# Testing Read/Write Round Trips, Empty Content, and Unicode Data — Java 11 Text Files

## Learning Objectives

A file write operation that does not throw an exception is not enough to conclude that data was preserved. Bugs often hide in **encoded bytes**, **line endings**, **overwriting old content**, **empty file cases**, and Unicode data that looks indistinguishable on screen.

This lesson explains how to build a **round-trip** test suite (*write → read back → compare*) for small text files using Java 11 APIs that remain supported in current JDKs. After completing it, you can:

- Distinguish a non-existent file, a 0-byte file, a whitespace-only file, and a file containing empty lines.
- Verify the read-back `String` value, **actual UTF-8 bytes**, file size, and overwrite/append behavior.
- Preserve accented Vietnamese text, NFC/NFD Unicode forms, supplementary characters outside the BMP, non-breaking spaces, and zero-width spaces.
- Verify **LF, CRLF, and CR** line endings as well as trailing newlines at the end of a file.
- Create corrupted UTF-8 fixtures to verify decoding error handling, and define a policy for UTF-8 BOM.
- Use temporary files and self-contained assertions so tests run in CI without external libraries beyond the JDK.

## 1. Text Read/Write Contract in Java 11

### 1.1. `Files.writeString` and `Files.readString`

Two APIs introduced in Java 11:

~~~java
// Illustrative snippet: requires imports and IOException handling.
Files.writeString(path, text, StandardCharsets.UTF_8);
String readBack = Files.readString(path, StandardCharsets.UTF_8);
~~~

The overloads **without a charset parameter** also use **UTF-8**:

~~~java
Files.writeString(path, text);
String readBack = Files.readString(path);
~~~

`Files.writeString(Path, CharSequence, Charset, OpenOption...)` encodes characters into bytes using the chosen charset. `Files.readString(Path, Charset)` decodes bytes into a string. Reading and writing must share the charset **defined by the file contract**: for UTF-8 text, explicitly choose `StandardCharsets.UTF_8`; avoid relying on the default encoding of the OS, editor, or terminal.

`Files.writeString` writes the exact characters supplied, including line separators; it does not automatically append a trailing newline. `Files.readString` preserves existing line separators. Both operate on the whole content, making them suitable for small text files or sizes that fit comfortably in memory. For large files, switch to streaming and write corresponding tests.

### 1.2. Creating, overwriting, and appending

By default when **no `OpenOption` is passed**, `Files.writeString` behaves as if given three options:

- `CREATE` — creates a new file if it does not exist;
- `TRUNCATE_EXISTING` — erases existing content of an existing file before writing;
- `WRITE` — opens the file for writing.

Therefore:

~~~java
Files.writeString(path, "abcdef", StandardCharsets.UTF_8);
Files.writeString(path, "x", StandardCharsets.UTF_8);
// The file now contains only "x" (1 ASCII byte).
~~~

When passing `""`, the file still exists but has size **0 bytes**. When you want to append to an **existing file**, explicitly use `APPEND`:

~~~java
Files.writeString(path, "y", StandardCharsets.UTF_8,
        StandardOpenOption.APPEND);
~~~

After this, the content is `"xy"`. Do not combine `APPEND` and `TRUNCATE_EXISTING`. `APPEND` does not inherently guarantee atomicity when multiple threads or processes write concurrently; this test suite executes sequentially.

### 1.3. Four easily confused states

| State | Observation in Tests | Meaning |
| --- | --- | --- |
| **No file** | `Files.notExists(path) == true` on a fresh fixture; `Files.readString` throws `IOException`. | Data was never created, not an empty string. |
| **0-byte file** | `Files.exists(path)`; `Files.size(path) == 0`; reads back `""`. | File exists, with no characters. |
| **Spaces/TABs present** | Reads back `" \t"`; `isEmpty() == false`; `isBlank() == true`. | Bytes exist even though Java considers the text blank. |
| **Newlines only** | `"\n"` → 1 byte `0A`; `"\r\n"` → 2 bytes `0D 0A`. | File contains real characters; not identical to 0 bytes. |

`String.isEmpty()`, `String.isBlank()`, and `Files.size` answer **three different questions**. When testing byte preservation, never replace `String.equals()` with comparisons using `trim()` or `strip()`, as those methods strip whitespace and line separators that ought to be preserved.

## 2. Input Data Matrix to Test

A useful test matrix must cover **both success and failure cases**, with concrete inputs and machine-verifiable outcomes.

### 2.1. Empty content and control characters

| Fixture | Expected After Round Trip | Expected UTF-8 Bytes |
| --- | --- | --- |
| `""` | Preserves empty string; file still exists. | 0 bytes |
| `" "` | Preserves single SPACE. | `20` |
| `"\t"` | Preserves TAB. | `09` |
| `"\n"` | Preserves LF and empty line. | `0A` |
| `"\r\n"` | Preserves CRLF, not converted to LF. | `0D 0A` |
| `"A\n"` | Distinct from `"A"`. | `41 0A` |
| `"A\r\nB\nC\r"` | Preserves mixed CRLF, LF, and trailing CR. | Verify `Arrays.equals(expectedBytes, actualBytes)` |

**Common pitfall:** `Files.readAllLines` or `String.lines` returns logical lines and is not meant to preserve raw line endings verbatim. Do not use those line-splitting APIs to verify a byte-exact round trip.

### 2.2. Vietnamese and accented Unicode

| Fixture | What Must Be Preserved |
| --- | --- |
| `"Ti\u1EBFng Vi\u1EC7t"` | Accented Vietnamese text, properly UTF-8 encoded. |
| `"\u1EAF"` | Precomposed letter **ắ**, one Unicode code point. |
| `"a\u0306\u0301"` | Decomposed form `a + combining breve + combining acute`, three code points. |
| `"\u0111"` | Letter **đ**; must not be silently turned into `d`. |
| `U+1F642` via `Character.toChars(0x1F642)` | 2 UTF-16 `char` units, yet 1 Unicode code point and 4 UTF-8 bytes. |
| `"\u00A0|\u200B|\u202F|\u3000"` | Non-breaking space, zero-width space, narrow NBSP, and ideographic space. |

The two strings `"\u1EAF"` and `"a\u0306\u0301"` may look nearly identical, yet **are not equal under `String.equals`**. `Normalizer.normalize(text, Normalizer.Form.NFC)` proves canonical equivalence; however, `Files.writeString`/`readString` **do not auto-normalize** strings. A data-preservation test must preserve the exact original sequence of code points unless application rules require conversion.

Characters that resemble whitespace must also be verified by code points and bytes. In particular, `U+00A0` is non-breaking space and `U+200B` is zero-width space; `String.isBlank()` does not consider them Java whitespace, yet they are genuine data that must survive writing and reading.

### 2.3. Error cases and leading file bytes

- **Missing file:** `Files.readString(path)` throws `IOException`, rather than returning `""`.
- **Malformed UTF-8:** the byte sequence `C3 28` is invalid UTF-8; `Files.readString(path, UTF_8)` throws `IOException` instead of producing a valid string.
- **UTF-8 BOM:** leading bytes `EF BB BF` decode to `U+FEFF`. When using `Files.readString`, this character remains in the read string, so define a clear rule for keeping or stripping BOM.
- **Overwrite:** writing `"abcdef"` then `"x"` must leave strictly `"x"`, with no leftover old bytes.
- **Writing empty string:** writing `""` over a file with content must reduce file size to 0.
- **Explicit APPEND:** after having `"A"`, appending `"B"` must yield `"AB"`.

## 3. Complete Runnable Test Suite in Java 11

Create the file **TextFileRoundTripTest.java**. Each case operates inside **a dedicated temporary directory for the run**, touching no user files. The `verify` helper throws `AssertionError` on failure, so tests still execute even without Java `-ea` enabled. `finally` cleans up temporary files even when a test fails.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.text.Normalizer;
import java.util.Arrays;

public class TextFileRoundTripTest {
    private static void verify(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    private static Path roundTrip(Path dir, String name, String expected)
            throws IOException {
        Path file = dir.resolve(name + ".txt");
        verify(Files.notExists(file), "file should not exist: " + name);

        Files.writeString(file, expected, StandardCharsets.UTF_8);
        verify(Files.isRegularFile(file), "file not created: " + name);

        String actual = Files.readString(file, StandardCharsets.UTF_8);
        verify(expected.equals(actual), "text changed: " + name);
        verify(Arrays.equals(expected.codePoints().toArray(),
                actual.codePoints().toArray()), "code points changed: " + name);

        byte[] bytes = expected.getBytes(StandardCharsets.UTF_8);
        verify(Arrays.equals(bytes, Files.readAllBytes(file)),
                "UTF-8 bytes changed: " + name);
        verify(Files.size(file) == bytes.length,
                "byte length changed: " + name);
        verify(expected.equals(Files.readString(file)),
                "default UTF-8 read changed: " + name);
        return file;
    }

    private static void testEmpty(Path dir) throws IOException {
        Path empty = roundTrip(dir, "empty", "");
        verify(Files.exists(empty), "empty file should exist");
        verify(Files.size(empty) == 0, "empty file must have 0 bytes");
        verify(Files.readString(empty).isEmpty(), "empty string expected");

        String blanks = Files.readString(roundTrip(dir, "spaces", " \t"));
        verify(!blanks.isEmpty(), "whitespace is not empty text");
        verify(blanks.isBlank(), "space and TAB are Java whitespace");

        Path line = roundTrip(dir, "newline-only", "\n");
        verify(Files.size(line) == 1, "LF must occupy one byte");

        Path nbsp = roundTrip(dir, "nbsp", "\u00A0");
        verify(Files.size(nbsp) == 2, "NBSP UTF-8 byte count");
        verify(!Files.readString(nbsp).isBlank(),
                "NBSP is not Java whitespace");
    }

    private static void testUnicode(Path dir) throws IOException {
        String vietnamese = "Ti\u1EBFng Vi\u1EC7t";
        String composed = "\u1EAF";
        String decomposed = "a\u0306\u0301";
        String emoji = new String(Character.toChars(0x1F642));
        String specialSpaces = "\u00A0|\u200B|\u202F|\u3000";
        String input = vietnamese + "|" + composed + "|" + decomposed
                + "|" + emoji + "|" + specialSpaces;

        String actual = Files.readString(roundTrip(dir, "unicode", input));
        verify(actual.contains(decomposed), "decomposed Unicode lost");
        verify(!composed.equals(decomposed), "distinct representations");
        verify(Normalizer.normalize(decomposed, Normalizer.Form.NFC)
                .equals(composed), "NFC canonical equivalence");
        verify(emoji.length() == 2, "UTF-16 surrogate pair");
        verify(emoji.codePointCount(0, emoji.length()) == 1,
                "one supplementary code point");
        verify(emoji.getBytes(StandardCharsets.UTF_8).length == 4,
                "four UTF-8 bytes for supplementary character");
        verify(actual.contains(emoji), "supplementary code point lost");
        verify(actual.contains("\u200B") && actual.contains("\u202F"),
                "special whitespace lost");
    }

    private static void testLineEndings(Path dir) throws IOException {
        String mixed = "A\r\nB\nC\r";
        Path file = roundTrip(dir, "mixed-newlines", mixed);
        verify(mixed.equals(Files.readString(file)),
                "CRLF, LF or trailing CR changed");

        Path noLf = roundTrip(dir, "no-final-newline", "A");
        Path withLf = roundTrip(dir, "with-final-newline", "A\n");
        verify(Files.size(noLf) == 1, "extra newline was added");
        verify(Files.size(withLf) == 2, "final newline was removed");
    }

    private static void testOverwrite(Path dir) throws IOException {
        Path file = dir.resolve("overwrite.txt");
        Files.writeString(file, "abcdef", StandardCharsets.UTF_8);
        Files.writeString(file, "x", StandardCharsets.UTF_8);
        verify(Files.readString(file).equals("x"),
                "default write must truncate");

        Files.writeString(file, "", StandardCharsets.UTF_8);
        verify(Files.exists(file), "file should still exist");
        verify(Files.size(file) == 0, "empty overwrite must truncate");

        Files.writeString(file, "A", StandardCharsets.UTF_8);
        Files.writeString(file, "B", StandardCharsets.UTF_8,
                StandardOpenOption.APPEND);
        verify(Files.readString(file).equals("AB"),
                "APPEND must preserve original content");

        Path defaultUtf8 = dir.resolve("default-charset.txt");
        String text = "Ti\u1EBFng Vi\u1EC7t";
        Files.writeString(defaultUtf8, text);
        verify(text.equals(Files.readString(defaultUtf8)),
                "default UTF-8 round trip");
        verify(Arrays.equals(text.getBytes(StandardCharsets.UTF_8),
                Files.readAllBytes(defaultUtf8)), "default UTF-8 bytes");
    }

    private static void testMissing(Path dir) throws IOException {
        Path missing = dir.resolve("missing.txt");
        verify(Files.notExists(missing), "missing fixture");
        boolean failed = false;
        try {
            Files.readString(missing, StandardCharsets.UTF_8);
        } catch (IOException expected) {
            failed = true;
        }
        verify(failed, "missing file must cause IOException");
    }

    private static void testInvalidUtf8(Path dir) throws IOException {
        Path invalid = dir.resolve("invalid-utf8.bin");
        Files.write(invalid, new byte[] { (byte) 0xC3, (byte) 0x28 });
        boolean failed = false;
        try {
            Files.readString(invalid, StandardCharsets.UTF_8);
        } catch (IOException expected) {
            failed = true;
        }
        verify(failed, "malformed UTF-8 must cause IOException");
    }

    private static void testBom(Path dir) throws IOException {
        Path file = dir.resolve("bom.txt");
        Files.write(file, new byte[] {
                (byte) 0xEF, (byte) 0xBB, (byte) 0xBF, (byte) 'A'
        });
        String actual = Files.readString(file, StandardCharsets.UTF_8);
        verify(actual.equals("\uFEFFA"), "UTF-8 BOM must be preserved");
    }

    private static void cleanup(Path dir) throws IOException {
        try (DirectoryStream<Path> files = Files.newDirectoryStream(dir)) {
            for (Path file : files) {
                Files.deleteIfExists(file);
            }
        }
        Files.deleteIfExists(dir);
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("text-roundtrip-");
        try {
            testEmpty(dir);
            System.out.println("PASS empty and whitespace");

            testUnicode(dir);
            System.out.println("PASS Unicode UTF-8");

            testLineEndings(dir);
            System.out.println("PASS exact line endings");

            testOverwrite(dir);
            System.out.println("PASS overwrite and append");

            testMissing(dir);
            System.out.println("PASS missing file");

            testInvalidUtf8(dir);
            System.out.println("PASS malformed UTF-8");

            testBom(dir);
            System.out.println("PASS UTF-8 BOM");

            System.out.println("ALL TEXT FILE TESTS PASSED");
        } finally {
            cleanup(dir);
        }
    }
}
~~~

### Compiling and running

From the directory containing the source file:

~~~bash
javac --release 11 -encoding UTF-8 TextFileRoundTripTest.java
java TextFileRoundTripTest
~~~

Expected output when all conditions pass:

~~~text
PASS empty and whitespace
PASS Unicode UTF-8
PASS exact line endings
PASS overwrite and append
PASS missing file
PASS malformed UTF-8
PASS UTF-8 BOM
ALL TEXT FILE TESTS PASSED
~~~

`--release 11` checks Java 11-compatible syntax and public APIs, even if the machine uses a newer compiler. If a product must support a Java 11 runtime, CI should run a pass on a **real JDK/JRE 11**; compile-time checking does not replace full runtime testing.

The test suite intentionally uses `\uXXXX` escapes for characters easily altered by copying and `Character.toChars` for supplementary characters. The program does not rely on display fonts, default line endings, or OS encoding. Generated files live inside an isolated temporary directory and are deleted after running. The `cleanup` method is suitable only for directories created by the program itself containing regular files; do not use it to delete user directories.

## 4. Explaining How Real Bugs Are Caught

### 4.1. Comparing both strings and bytes

Key verification snippet:

~~~java
String actual = Files.readString(file, StandardCharsets.UTF_8);
verify(expected.equals(actual), "text changed");

byte[] actualBytes = Files.readAllBytes(file);
byte[] expectedBytes = expected.getBytes(StandardCharsets.UTF_8);
verify(Arrays.equals(expectedBytes, actualBytes), "bytes changed");
~~~

**Why both?** If a system accidentally uses the same wrong charset on both sides, a `String` round trip can still pass while the file violates the UTF-8 interchange contract. Comparing against bytes produced with `StandardCharsets.UTF_8` catches that protocol error. Checking `Files.size(file)` additionally verifies 0-byte files or confirms no trailing bytes remained from a previous write.

Do not check only `Files.readString(file).isBlank()`: `""`, `"\n"`, and `" \t"` are all blank in Java yet have different file sizes. For text data that must remain intact, use exact `equals` rather than comparing after `trim/strip`.

### 4.2. Checking Unicode properly

The letter **ắ** can be one code point `U+1EAF` or three code points `U+0061 U+0306 U+0301`. Having `Normalizer.normalize(decomposed, NFC).equals(composed)` evaluate to `true` proves canonical equivalence; it does **not** mean the reader/writer may silently normalize when the contract requires byte-exact preservation.

A supplementary character such as `U+1F642` has `length() == 2` (two UTF-16 code units), yet `codePointCount() == 1` and occupies 4 bytes when UTF-8 encoded. Tests checking only `length` can miss bugs that split surrogate pairs.

The characters `U+00A0`, `U+200B`, `U+202F`, and `U+3000` are fixed with escapes so copy/paste cannot turn them into ordinary SPACEs. They can be hard to see, yet must be written and read back accurately. Do not strip them during read/write loops unless business logic explicitly permits it.

### 4.3. Preserving line endings

`Files.writeString` writes all characters in the `CharSequence` and `Files.readString` preserves line separators. Therefore, tests must distinguish `\r\n`, `\n`, and `\r`, as well as presence or absence of a trailing newline. Merely counting lines or calling `String.lines()` is not enough to verify separator integrity.

If a data source requires normalizing all lines to LF, that is an **explicit business transformation step** and needs its own test: compare against the specified post-normalization output rather than assuming Java does it automatically.

### 4.4. Testing error branches instead of only the happy path

A non-existent file must fail to read. For programs needing a default config when a file is absent, application logic may catch the exception and choose an alternate path, but **tests of `Files.readString`** must not accept an empty string in place of a missing file.

The byte sequence `C3 28` is not valid UTF-8. The Javadoc for `Files.readString(Path, Charset)` specifies `IOException` for malformed/unmappable bytes. The program creates bad data via `Files.write` to verify that reading does not silently "repair" the error and report success. Other byte-to-String conversions may substitute `U+FFFD` for bad data; do not treat those APIs as equivalent in error-reporting policy.

When a UTF-8 BOM `EF BB BF` is present, `Files.readString` retains `U+FEFF` at the beginning of the result in this example. If a system wants to strip BOMs, define explicitly to strip only at the **start of the file** and test both with-BOM and without-BOM branches. Do not rely on `strip()` to remove a BOM implicitly.

## 5. Integrating the Test Suite into a Project

When a project already uses **JUnit Jupiter**, you can turn each `test...` method into a test method and manage directories with `@TempDir`. Keep fixtures with exact code points and use the framework's assertions. If using data-driven tests, give each row in the input matrix a clear name so failures immediately reveal which character or charset failed.

At the real application layer, besides testing `Files` directly, also test **data paths through services**. For instance, a service might call `strip` or `Normalizer` before writing, or handle a missing file with a default value; those decisions must be explicitly specified and tested, not conflated with the JDK's default behavior.

Recommendations for CI:

- Run `javac --release 11` or equivalent Maven/Gradle configuration, and run tests on a Java 11 runtime if Java 11 is the baseline.
- Specify UTF-8 explicitly for source/test resources as well as I/O calls with a UTF-8 contract. Do not depend on the machine's default encoding.
- Use isolated temporary files per run; never overwrite fixtures checked into the repository or user data.
- Test all newline and Unicode variants with real characters or exact escapes, without guessing from how fonts render.
- For large files or power-loss durability requirements, design **separate tests** for streaming, resource lifecycle, flushing, temp-write/rename, and failure modes; `readString/writeString` tests only prove round-trip correctness for small fixtures.

### Common mistakes

| Mistake | Why Is It Dangerous | How to Avoid |
| --- | --- | --- |
| Tests check only `Files.exists`. | The file may contain wrong content. | Verify String, bytes, and size. |
| Using `isBlank` to check for a 0-byte file. | Files containing only LF/SPACE are also blank. | Check `Files.size == 0` and String `isEmpty`. |
| Writing then reading with the same wrong charset. | Can break interoperability with other systems. | Compare against UTF-8 bytes per contract. |
| Skipping NFC/NFD and emojis. | Can lose accents, alter combining sequences, or split surrogates. | Use Unicode fixtures with specific code points. |
| Normalizing newlines with `trim/lines` before comparing. | Hides CRLF changes or trailing newline changes. | Compare exact String/bytes. |
| Not testing a second write. | Easy to leave leftover bytes or accidentally wipe data. | Test truncate and append separately. |
| Not testing missing files/malformed bytes. | Covers only the happy path; hides wrong error policy. | Negative tests expecting `IOException`. |
| Ignoring BOM. | `U+FEFF` can break parsing or equality checks. | Define BOM rules and test both present/absent. |
| Using fixed file names in the same directory in parallel runs. | Flaky tests and risk of overwriting real data. | `Files.createTempDirectory` or `@TempDir`. |
| Using Java `assert` without enabling `-ea`. | Checks may be silently disabled. | Explicit `AssertionError` or JUnit. |

## 6. Review Questions

**1.** Does writing `Files.writeString(path, "")` and then reading behave the same as a file that never existed?

**Answer:** No. The file exists with 0 bytes; `readString` returns `""`. Reading a non-existent file throws `IOException`.

**2.** Writing `"abcdef"` followed by `"x"` with default `Files.writeString` produces what content?

**Answer:** `"x"`, because the default options include `TRUNCATE_EXISTING`.

**3.** Why are both `expected.equals(actual)` and UTF-8 byte comparison useful?

**Answer:** `equals` verifies String integrity; comparing bytes against `expected.getBytes(StandardCharsets.UTF_8)` verifies encoding matches the interchange contract and byte length.

**4.** Does `"a\u0306\u0301"` automatically turn into `"\u1EAF"` after `writeString/readString`?

**Answer:** No. Read/write APIs do not perform Unicode normalization; if such transformation occurs, it must be defined by application rules and tested separately.

**5.** Why is `"A\r\nB"` not considered equal to `"A\nB"` in this test suite?

**Answer:** The line separators have different character and byte counts; round-trip testing aims to preserve content verbatim.

**6.** Is a file containing only a single `0A` byte considered empty?

**Answer:** No. It contains one LF character and reads back as `"\n"`; `isBlank()` may be true, while `isEmpty()` is false.

**7.** Should reading a file with bytes `C3 28` as UTF-8 silently return a string with replacement characters and report PASS?

**Answer:** No. With `Files.readString(..., UTF_8)`, expect `IOException` for malformed data; replacement handling is only used if the application explicitly defines a different policy.

**8.** If a file has a UTF-8 BOM, what is the first character in the example's read output?

**Answer:** `U+FEFF`. Whether to keep or strip the BOM must be decided and tested separately.

## Completion Checklist

- [ ] Tested missing files, 0-byte files, whitespace-only files, and newline-only files.
- [ ] Tested String, code points, UTF-8 bytes, and file size.
- [ ] Tested precomposed and combining Vietnamese characters, supplementary Unicode, and non-breaking/zero-width spaces.
- [ ] Tested CRLF/LF/CR, trailing newlines, and absence of trailing newlines.
- [ ] Tested default truncation, writing an empty string, and explicit `APPEND`.
- [ ] Tested malformed UTF-8 and BOM per the read contract.
- [ ] Executed the example with `javac --release 11`, verified assertions actually run, and cleaned up temporary files.
- [ ] Distinguished testing `Files` correctness from testing application-specific rules.

## Official Documentation

- [Java SE 11 — java.nio.file.Files: readString, writeString, readAllBytes, createTempDirectory](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 11 — StandardOpenOption: CREATE, TRUNCATE_EXISTING, APPEND](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/StandardOpenOption.html)
- [Java SE 11 — StandardCharsets.UTF_8](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE 11 — String: length, codePoints, isBlank](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html)
- [Java SE 11 — Normalizer: Unicode NFC/NFD](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/text/Normalizer.html)
- [Java SE 27 API Specification — reference for APIs maintained in current JDKs (November 2026)](https://docs.oracle.com/en/java/javase/27/docs/api/)