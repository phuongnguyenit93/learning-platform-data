# Testing Vietnamese Data with Different Input and Output Charsets (Java 10+)

## 1. The Problem to Solve

A Java application may receive text files from system A in **UTF-8** yet need to output to system B in **UTF-16LE**; or read Vietnamese content over the network, validate it, and write a new UTF-8 file. Merely seeing "Tiếng Việt" display nicely on screen **is not enough** to conclude transcoding succeeded.

Vietnamese data makes a valuable test suite because it includes letters like `ă, â, ê, ô, ơ, ư, đ` and multiple tone marks. If a program reads bytes using the wrong charset, strings can turn into *mojibake* (garbled text), question marks, or throw decoding errors. Conversely, when a writer uses a charset unable to represent target characters, data can also be lost.

Since Java 10, we can use `Reader.transferTo(Writer)` to transfer data at the **character layer** from a Reader to a Writer; `Charset`, `Files.newBufferedReader`, `Files.newBufferedWriter`, and `CharsetDecoder/CharsetEncoder` remain the right tools in modern Java.

**Goal of this lesson:** execute and verify a concrete pipeline:

`UTF-8 file → decode properly → Java String/characters → encode UTF-16LE → new file → decode UTF-16LE → verify content → re-encode UTF-8 → verify bytes.`

The lesson also covers deliberate negative tests: wrong input charset, malformed byte data, output charset lacking Vietnamese support, Unicode normalization differences, and BOM scenarios.

After this lesson, you should be able to distinguish **text equality**, **byte equality**, **charset conversion**, **Unicode normalization**, and **encoding-error data loss**, and write environment-independent tests without relying on the host machine's default charset.

## 2. Charset Is the Byte ↔ Character Conversion Contract

`Charset` defines how bytes are interpreted into characters when **reading** and how characters become bytes when **writing**:

```text
INPUT BYTES --[CharsetDecoder: inputCharset]--> Java characters
Java characters --[CharsetEncoder: outputCharset]--> OUTPUT BYTES
```

Key takeaways:

1. Bytes do not carry guaranteed encoding information themselves. The sender must define the charset in protocol, metadata, or format specifications.
2. `String` in Java represents a sequence of Unicode characters, not the file's UTF-8 or UTF-16LE byte array. `String.length()` counts **UTF-16 code units**, not bytes or necessarily user-perceived characters.
3. Two files can use **different byte sequences** yet decode into **the exact same String**. That is the whole point of transcoding.
4. If a byte sequence is read using the wrong charset, the resulting `String` is already wrong upfront. Changing the charset **when writing** cannot reliably repair mis-interpreted data.
5. Charset does not normalize Unicode to NFC/NFD; **decoding bytes accurately** and **normalizing code points** are two separate operations.

Example:

```java
var text = "Tiếng Việt";
byte[] bytes = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
String restored = new String(bytes,
        java.nio.charset.StandardCharsets.UTF_8);

System.out.println(text.equals(restored)); // true
```

This example sits inside a method body. Using **the same charset** on both sides of a byte pipeline is the normal requirement for lossless text recovery.

## 3. Choosing Charsets: Input and Output Can Differ

Standard charsets guaranteed by Java SE and useful today:

| Charset | When to Use | Testing Notes |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | Recommended default for modern text exchange | Full Unicode support; byte count does not equal `char` count |
| `StandardCharsets.UTF_16LE` | When output format specifies little-endian UTF-16 | Two bytes per UTF-16 code unit; encoder does not emit BOM automatically |
| `StandardCharsets.UTF_16BE` | When format specifies big-endian UTF-16 | Opposite byte order from UTF-16LE; does not emit BOM automatically |
| `StandardCharsets.UTF_16` | When protocol specifies UTF-16 with BOM policy | Requires understanding this charset's BOM rules |
| `StandardCharsets.ISO_8859_1` | **Used only for negative tests in this lesson** | Cannot represent full Vietnamese; unsuitable as output for Vietnamese Unicode |

**There is no rule requiring input and output to share the same charset.** Transcoding UTF-8 → UTF-16LE is valid whenever both charsets can represent all data and the program uses the right charset at both boundaries.

Choose charsets by **the agreed format**, not by OS name, geographic region, or a `.txt` extension. If the receiver wants UTF-8, output UTF-8; if the spec mandates UTF-16LE, output UTF-16LE. A file opening nicely in an editor is not proof the right encoder was chosen.

### Default Charset and Java Versions

Java 18 made UTF-8 the default charset for many Java SE APIs under **JEP 400**; in Java 17 and earlier, the JVM's default charset can depend on the environment. Some runtime configurations still allow tuning via supported flags. Thus, even on modern JDKs, **code exchanging data between systems should choose charsets explicitly**.

```java
import java.nio.charset.StandardCharsets;

// READ with charset:
var reader = java.nio.file.Files.newBufferedReader(
        inputPath, StandardCharsets.UTF_8);

// WRITE with charset:
var writer = java.nio.file.Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_16LE);
```

This illustrates code needing `inputPath/outputPath` inside a method handling `IOException` and closing resources. The full version in Section 11 uses `try-with-resources`.

**Exact note:** the no-charset overloads `Files.newBufferedReader(path)` and `Files.newBufferedWriter(path)` have used **UTF-8** since Java 8, so never claim all no-charset APIs follow the platform default. Other Java APIs have their own rules. For clarity in tests and avoidance of confusion, still pass `StandardCharsets.UTF_8` explicitly at every important boundary.

## 4. Designing Highly Discriminating Vietnamese Test Data

A test containing only `"Hello"` or unaccented text almost **cannot detect** choosing among ASCII-compatible charsets wrongly. Test data should cover several groups:

- Tone marks and vowels: `á, à, ả, ã, ạ; ă, â, ê, ô, ơ, ư`.
- Letter `đ/Đ`: quickly exposes transcoding bugs in Vietnamese sources.
- Complex accented words/phrases: `Tiếng Việt`, `Trường học`, `Hà Nội`, `Cần Thơ`, `đậm đà`, `Ước mơ`.
- Non-ASCII punctuation and symbols: e.g., en-dash `–`.
- Non-BMP characters: emoji `😀` to verify surrogate pair handling and character counting.
- Line breaks and whitespace: verify formatting and transcoding do not accidentally alter content.
- When relevant: both Unicode **NFC/NFD** forms to catch false assumptions about combining marks.

Test payload in the full runnable example:

```java
private static final String SAMPLE =
        "Tiếng Việt: Trường học, Hà Nội, Cần Thơ, đậm đà – \uD83D\uDE00\n" +
        "Dòng hai: Ước mơ và tiếng nói.";
```

In Java source, `\uD83D\uDE00` represents the surrogate pair of the emoji, and `\n` is newline. Never guess character counts by eyeballing line display width.

**Test fixtures must be controlled.** Save test source files in UTF-8 and, when compiling in uncertain default environments, pass `javac -encoding UTF-8`. If the sample fixture is corrupted right inside source code, later round-trip checks merely validate an already broken string.

## 5. Proper Transcoding: Decode Input, Encode Output

Basic pattern for converting UTF-8 → UTF-16LE:

```java
static long convert(
        java.nio.file.Path source,
        java.nio.file.Path target) throws java.io.IOException {

    try (var reader = java.nio.file.Files.newBufferedReader(
                 source, java.nio.charset.StandardCharsets.UTF_8);
         var writer = java.nio.file.Files.newBufferedWriter(
                 target, java.nio.charset.StandardCharsets.UTF_16LE)) {

        return reader.transferTo(writer); // Java 10+
    }
}
```

Key properties:

1. `newBufferedReader(source, UTF_8)` interprets **the source file's UTF-8 bytes** into Java characters.
2. `Reader.transferTo(writer)` transfers **characters**, not "copy raw bytes". That lets the target charset **differ** from the source charset.
3. `newBufferedWriter(target, UTF_16LE)` encodes received characters into little-endian UTF-16 bytes.
4. `try-with-resources` closes both Reader and Writer even on exceptions. Notably, closing Writer flushes buffers per resource contract.
5. `transferTo` returns **the number of characters transferred** (Java `char` units), not byte counts in input or output.
6. If I/O or encode/decode fails, the operation may have written **a partial target file**; never publish that file as a successful conversion.

Same principle in reverse, UTF-16LE → UTF-8:

```java
try (var reader = java.nio.file.Files.newBufferedReader(
             utf16File, java.nio.charset.StandardCharsets.UTF_16LE);
     var writer = java.nio.file.Files.newBufferedWriter(
             backUtf8File, java.nio.charset.StandardCharsets.UTF_8)) {
    reader.transferTo(writer);
}
```

This assumes paths are validly declared. Never read a UTF-16LE file as `UTF_8` expecting a UTF-8 Writer to "fix" it. **Input charset must be right** before any business logic touches the text.

## 6. Choosing the Right Verification: String Equality or Byte Equality?

There are **two distinct test questions**:

**A. Did transcoding to another charset alter Unicode content?**

```java
String sourceText = readText(utf8Source, StandardCharsets.UTF_8);
String convertedText = readText(utf16Target, StandardCharsets.UTF_16LE);

boolean contentPreserved = sourceText.equals(convertedText);
```

For a transcoding pass without content transformation, `contentPreserved` must be `true`.

**B. Does converting back to the original charset restore the exact bytes?**

```java
byte[] before = java.nio.file.Files.readAllBytes(utf8Source);
byte[] after = java.nio.file.Files.readAllBytes(backToUtf8);

boolean bytesPreserved = java.util.Arrays.equals(before, after);
```

If input and output use the same UTF-8 rules, the source has no differently handled metadata/BOM, content is not normalized/newline-rewritten, and input bytes are valid, we can expect round-trip bytes to **match identically**. This is a strong test.

**Never compare bytes directly between a UTF-8 file and a UTF-16LE file** and report a "bug" because they differ: different bytes **are the point** of transcoding. Here:

- UTF-8 input vs. UTF-16LE output: **text equality**.
- UTF-8 input vs. round-tripped UTF-8: **byte equality** under controlled test conditions.
- Character equality does not mean all file metadata or byte representations are identical. Files can differ in BOM, newlines, normalization, or outer framing if extra processing occurred.

## 7. Why "Right Output Charset" Is Not Enough If Input Was Mis-Decoded

Suppose we take UTF-8 bytes of `"Tiếng Việt"` and decode them as ISO-8859-1:

```java
var original = "Tiếng Việt";
byte[] utf8Bytes = original.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

var incorrect = new String(utf8Bytes,
        java.nio.charset.StandardCharsets.ISO_8859_1);

System.out.println(original.equals(incorrect)); // false
```

This is a **negative test** intentionally using the wrong charset. ISO-8859-1 can decode any byte value yet cannot detect that input was UTF-8. The outcome is called *mojibake*.

Writing `incorrect` out as UTF-8 creates **valid UTF-8 bytes of the corrupted text**, without restoring the original Vietnamese. Therefore:

1. Pick the right charset at **the bytes-to-characters entry boundary**.
2. Compare text against a **trusted reference sample** after decoding.
3. Never treat an exception-free decode as proof the charset is right.
4. Never run arbitrary chains of "encode/decode with other charsets" to rescue corrupted data.
5. In real integrations, require partners to state the exact input charset in specifications or trusted metadata.

When a byte stream lacks charset metadata, "encoding guessing" algorithms are merely heuristics and can be ambiguous. For APIs demanding integrity, enforce an explicit-declaration or reject-unknown policy rather than guessing and silently losing Vietnamese diacritics.

## 8. Checking Bad Byte Data: Strict Decoder Instead of Silent Replacement

Two error categories exist:

- **Malformed input:** byte sequence invalid under the selected charset's rules. For example, `C3 28` is invalid UTF-8 because `C3` requires a properly formed continuation byte.
- **Unmappable character:** a character cannot be represented in the destination charset, such as many Vietnamese letters when writing to ISO-8859-1.

Convenience APIs and decoder pipelines can apply differing error policies. For instance, `new String(bytes, charset)` **replaces** invalid sequences; when zero data loss is required, configure a decoder/encoder with:

```java
import java.nio.charset.CodingErrorAction;

var decoder = java.nio.charset.StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
```

When invalid bytes occur:

```java
byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};

try {
    decoder.decode(java.nio.ByteBuffer.wrap(invalidUtf8));
} catch (java.nio.charset.CharacterCodingException ex) {
    System.out.println(ex.getClass().getSimpleName());
    // MalformedInputException for this byte sample.
}
```

If you need a strict stream Reader, use `InputStreamReader(InputStream, CharsetDecoder)` with the configured decoder. The full runnable program has `decodeStrict(...)` demonstrating exactly that.

**Note:** `Files.newBufferedReader(path, charset)` also specifies throwing `IOException` on malformed/unmappable byte sequences; `Files.newBufferedWriter(path, charset)` reports `IOException` when a character cannot be encoded in the charset. Due to buffering, write errors can surface at `write`, `flush`, **or `close`**. Never catch errors around a single `write` call and assume the file is complete.

### When to Use `REPORT` Instead of `REPLACE`?

- Records, identifiers, proper names, or Vietnamese content needing exact preservation: **REPORT** and halting/flagging the error is the safe choice.
- Display documents where continuing matters more than exactness may allow replacement under explicit policy, while disclosing **data loss** and testing acceptance criteria.
- Never use `?` or `` as a silent "workaround" when transcoding is expected to preserve content.

## 9. Testing Output Charsets Unable to Represent Vietnamese

`CharsetEncoder` can be configured to catch unsupported characters:

```java
var encoder = java.nio.charset.StandardCharsets.ISO_8859_1
        .newEncoder()
        .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);

try {
    encoder.encode(java.nio.CharBuffer.wrap("Tiếng Việt"));
    System.out.println("unexpected success");
} catch (java.nio.charset.CharacterCodingException ex) {
    System.out.println(ex.getClass().getSimpleName());
    // UnmappableCharacterException.
}
```

ISO-8859-1 serves strictly as a **negative example demonstrating encoding limits**, not a recommended charset for storing Vietnamese. For multilingual data, prefer UTF-8 unless a protocol dictates otherwise.

A good negative test **expects failure**: if unrepresentable characters silently turn into `?`, the file looks valid while losing content. For data that must not lose accents, test by verifying the encoder reports an error or text round-trip mismatches the original per project policy.

## 10. Unicode Normalization: Differing in Code Points Despite Looking Identical

Accented Vietnamese can be represented in:

- **NFC:** precomposed characters wherever possible, e.g., composed accented letters.
- **NFD:** decomposed into base characters plus *combining marks*.

Two strings can **look identical** on screen yet have different code point sequences, causing `String.equals()` to return `false`. Example:

```java
import java.text.Normalizer;

String nfc = "Tiếng Việt";
String nfd = Normalizer.normalize(nfc, Normalizer.Form.NFD);

System.out.println(nfc.equals(nfd)); // false for this sample
System.out.println(nfc.equals(
        Normalizer.normalize(nfd, Normalizer.Form.NFC))); // true
```

**Do not confuse normalization with charset conversion.** UTF-8 validly encodes both NFC and NFD. Converting UTF-8 → UTF-16LE **does not automatically change** normalization form. If an app needs consistent Vietnamese searching, matching, or deduplication, choose a normalization policy **independently**.

Testing pattern:

1. Normalize input and output to the same form (usually NFC) **only when business rules permit**.
2. Compare text after normalization to verify canonical equivalence.
3. If **verbatim preservation** is required, keep `String.equals()` or byte round-trip tests to catch unintended normalization changes.
4. When handling identifiers, digital signatures, hashing, or verbatim files, **do not normalize arbitrarily**, because doing so alters byte sequences and can invalidate data contracts.

Wrong-charset negative cases and NFC/NFD negative cases must be categorized separately; applying `Normalizer` is not a fix for *mojibake*.

## 11. Complete Verified Java 10+ Program

Create **`VietnameseCharsetIoDemo.java`** and save as **UTF-8**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.io.Writer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;

public final class VietnameseCharsetIoDemo {
    private static final String SAMPLE =
            "Tiếng Việt: Trường học, Hà Nội, Cần Thơ, đậm đà – \uD83D\uDE00\n" +
            "Dòng hai: Ước mơ và tiếng nói.";

    static void require(boolean condition, String reason) {
        if (!condition) {
            throw new AssertionError(reason);
        }
    }

    static String readAll(Reader reader) throws IOException {
        char[] buffer = new char[512];
        var result = new StringBuilder();
        for (int count; (count = reader.read(buffer)) != -1;) {
            result.append(buffer, 0, count);
        }
        return result.toString();
    }

    static String readText(Path file, Charset charset) throws IOException {
        try (var reader = Files.newBufferedReader(file, charset)) {
            return readAll(reader);
        }
    }

    static long transcode(Path from, Charset inputEncoding,
                          Path to, Charset outputEncoding) throws IOException {
        try (var reader = Files.newBufferedReader(from, inputEncoding);
             var writer = Files.newBufferedWriter(to, outputEncoding)) {
            return reader.transferTo(writer);
        }
    }

    static String decodeStrict(byte[] bytes, Charset charset) throws IOException {
        var decoder = charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        try (var reader = new InputStreamReader(
                new ByteArrayInputStream(bytes), decoder)) {
            return readAll(reader);
        }
    }

    public static void main(String[] args) throws Exception {
        Path folder = Files.createTempDirectory("vn-charset-");
        Path utf8File = folder.resolve("source-utf8.txt");
        Path utf16File = folder.resolve("converted-utf16le.txt");
        Path backFile = folder.resolve("back-utf8.txt");

        try {
            Files.write(utf8File, SAMPLE.getBytes(StandardCharsets.UTF_8));
            long moved = transcode(utf8File, StandardCharsets.UTF_8,
                    utf16File, StandardCharsets.UTF_16LE);

            String restored = readText(utf16File, StandardCharsets.UTF_16LE);
            require(SAMPLE.equals(restored), "UTF-8 to UTF-16LE text changed");
            require(moved == SAMPLE.length(), "Character count changed");
            System.out.println("utf8ToUtf16le=" + SAMPLE.equals(restored));
            System.out.println("charsMoved=" + moved
                    + ", codePoints=" + SAMPLE.codePointCount(0, SAMPLE.length()));
            System.out.println("utf8Bytes=" + Files.size(utf8File)
                    + ", utf16leBytes=" + Files.size(utf16File));

            long movedBack = transcode(utf16File, StandardCharsets.UTF_16LE,
                    backFile, StandardCharsets.UTF_8);
            byte[] originalBytes = Files.readAllBytes(utf8File);
            byte[] finalBytes = Files.readAllBytes(backFile);
            require(Arrays.equals(originalBytes, finalBytes),
                    "UTF-8 round-trip bytes changed");
            System.out.println("roundTripUtf8Bytes="
                    + Arrays.equals(originalBytes, finalBytes));
            System.out.println("reverseCharsMoved=" + movedBack);

            String wrong = new String(originalBytes, StandardCharsets.ISO_8859_1);
            System.out.println("wrongInputCharsetSameText=" + SAMPLE.equals(wrong));

            var strictUtf8 = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
            byte[] malformed = {(byte) 0xC3, (byte) 0x28};
            try {
                strictUtf8.decode(java.nio.ByteBuffer.wrap(malformed));
                System.out.println("malformedUtf8=unexpected-success");
            } catch (CharacterCodingException expected) {
                System.out.println("malformedUtf8=" + expected.getClass().getSimpleName());
            }

            var strictLatin1 = StandardCharsets.ISO_8859_1.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
            try {
                strictLatin1.encode(CharBuffer.wrap(SAMPLE));
                System.out.println("unmappableOutput=unexpected-success");
            } catch (CharacterCodingException expected) {
                System.out.println("unmappableOutput=" + expected.getClass().getSimpleName());
            }

            String nfd = Normalizer.normalize(SAMPLE, Normalizer.Form.NFD);
            System.out.println("sameTextNfdByEquals=" + SAMPLE.equals(nfd));
            System.out.println("sameAfterNfc=" + SAMPLE.equals(
                    Normalizer.normalize(nfd, Normalizer.Form.NFC)));

            byte[] utf16Bytes = Files.readAllBytes(utf16File);
            System.out.println("utf16leStartsWithTAndNull="
                    + (utf16Bytes[0] == (byte) 'T' && utf16Bytes[1] == 0));
            System.out.println("strictUtf8Valid=" + SAMPLE.equals(
                    decodeStrict(originalBytes, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(backFile);
            Files.deleteIfExists(utf16File);
            Files.deleteIfExists(utf8File);
            Files.deleteIfExists(folder);
        }
    }
}
```

Compile and run on a JDK supporting `--release 10`:

```bash
javac -encoding UTF-8 --release 10 VietnameseCharsetIoDemo.java
java VietnameseCharsetIoDemo
```

`-encoding UTF-8` here enforces **the Java source file's encoding**, distinct from the data file charsets chosen explicitly inside the program. The example has been verified to compile and run at Java 10 language level.

**Verified exact stdout:**

```text
utf8ToUtf16le=true
charsMoved=83, codePoints=82
utf8Bytes=116, utf16leBytes=166
roundTripUtf8Bytes=true
reverseCharsMoved=83
wrongInputCharsetSameText=false
malformedUtf8=MalformedInputException
unmappableOutput=UnmappableCharacterException
sameTextNfdByEquals=false
sameAfterNfc=true
utf16leStartsWithTAndNull=true
strictUtf8Valid=true
```

Meaning of each line:

1. `utf8ToUtf16le=true` proves text decoded from the UTF-16LE file matches **exactly** the original Unicode sample.
2. `charsMoved=83, codePoints=82` shows Java counts an emoji as **two surrogate `char`s**, yet **one code point**. `Reader.transferTo` returns the number of UTF-16 code units transferred here.
3. `utf8Bytes=116, utf16leBytes=166` confirms two encodings store the same text using **different byte counts**, which is not an error.
4. `roundTripUtf8Bytes=true` and `reverseCharsMoved=83` prove reverse transcoding and exact byte preservation on a controlled sample.
5. `wrongInputCharsetSameText=false` is a negative test: decoding UTF-8 bytes with another charset alters text without necessarily throwing.
6. `malformedUtf8=MalformedInputException` proves the strict decoder rejects invalid bytes.
7. `unmappableOutput=UnmappableCharacterException` proves an output charset unable to represent Vietnamese diacritics reports an error.
8. `sameTextNfdByEquals=false`, `sameAfterNfc=true` separates **Unicode normalization** from charset choice.
9. `utf16leStartsWithTAndNull=true` confirms the first two bytes of UTF-16LE starting with `T` are `54 00` in hex, with no automatic BOM.
10. `strictUtf8Valid=true` is a positive control: the same strict decoder accepts valid UTF-8 bytes.

The test creates files in a temporary directory, reads/writes with explicit charsets, checks assertions, and deletes them in `finally`. It needs no network access or libraries outside Java SE. Results only validate checks on **the stated sample fixture**, not replacing integration testing on real partner data.

## 12. Tips for Isolating Root Causes When Vietnamese Text Looks Corrupted

When `"Tiáº¿ng"`, question marks, or replacement characters appear, inspect step by step in order:

**Step 1 — Verify original bytes.** Collect byte size, a non-sensitive hex sample, file hash, and sender-declared charset metadata. Never open and immediately re-save the file in an editor, as editors may silently rewrite charset/BOM/newlines.

**Step 2 — Verify input charset.** What charset does the protocol specify? UTF-8, UTF-16LE, or UTF-16BE? If the file has a BOM, was it handled per format policy? Never guess from the OS.

**Step 3 — Decode strictly.** For UTF-8, test with a `REPORT`-configured decoder or `Files.newBufferedReader(path, UTF_8)` to catch invalid byte sequences. If strict decode succeeds yet text is wrong, it may be **the wrong charset whose bytes happen to be valid**, or already corrupted at the source.

**Step 4 — Check text before writing.** Compare `String` against a reference sample with `equals()`, inspect code points at suspect offsets, and test NFC/NFD **only to classify** differences from combining marks.

**Step 5 — Verify output charset.** Was the Writer created with the exact charset the receiver requires? Can that charset represent every character? When integrity matters, report unmappable errors rather than substituting characters.

**Step 6 — Read back the output file.** Open the file with the same output charset and compare text. If transcoding is reversible and data is controlled, convert back to the original encoding and compare bytes.

**Step 7 — Check layers outside charset.** Editors/terminals, HTTP Content-Type, database clients, CSV parsers, newline converters, or downstream systems may interpret text differently. A Java program processing UTF-8 cleanly does not guarantee a console screen renders UTF-8; never rely solely on a terminal screenshot to prove file data is right.

## 13. BOM: UTF-16 Differs from UTF-16LE and UTF-16BE

A **Byte-Order Mark (BOM)** is a marker that can appear at the start of certain Unicode streams to indicate byte order or signal encoding identity.

Per `StandardCharsets` specifications:

- `UTF_16LE`: little-endian encoding; encoder **does not emit a BOM automatically**.
- `UTF_16BE`: big-endian encoding; encoder **does not emit a BOM automatically**.
- `UTF_16`: encoder uses big-endian and writes a BOM; decoder can use a leading BOM to determine byte order, and without a BOM, the decoder's default is typically big-endian per the charset.
- `UTF_8`: needs no BOM to distinguish byte order; handle BOM only if input relies on a specific data/parser contract—never add or strip it arbitrarily.

The test in Section 11 writes UTF-16LE; starting with `T`, the first two bytes are `54 00` (hex). This is verified behavior; never assume every UTF-16 file from another producer lacks a BOM.

If the receiver requires **UTF-16LE without BOM**, choose `UTF_16LE` and test leading bytes. If the receiver requires **UTF-16 with BOM**, pick and test the mode matching their spec. BOM mismatches can cause files to display oddly or carry an unexpected `U+FEFF` character.

Do not mistake a BOM byte sequence for "corrupted Vietnamese characters"; distinguish whether it belongs to **encoding metadata** or entered text content.

## 14. Java String, char, Code Point, and Byte Count: Three Distinct Measures

The sample string includes a non-BMP emoji. Java represents it with a **UTF-16 surrogate pair**:

```java
String text = "Hi \uD83D\uDE00";

int charUnits = text.length(); // 5
int codePoints = text.codePointCount(0, text.length()); // 4
int utf8Bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8).length; // 7
int utf16leBytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_16LE).length; // 10
```

For `text`:

- 5 `char`/UTF-16 code units.
- 4 Unicode code points.
- 7 UTF-8 bytes.
- 10 UTF-16LE bytes.

For the full `SAMPLE` in the program, actual counts are `83 chars`, `82 code points`, `116 UTF-8 bytes`, and `166 UTF-16LE bytes`. These are exact measurements for **this specific sample**, not a universal formula like "every Vietnamese character takes N UTF-8 bytes".

When business logic enforces **maximum byte length**, measure after encoding with the target charset. When enforcing **visual character length**, Unicode grapheme clusters are even subtler than code points; never treat `String.length()` as human-perceived letter count. Choose explicit units in APIs, DB columns, quotas, and tests.

## 15. Newlines, Whitespace, and Multi-Line Text Data

`Reader/Writer` when reading/writing characters does not automatically rewrite all newlines into OS format; however, some line-oriented APIs or application steps can alter line endings.

Example:

```java
String text = "Line one\nLine two";
```

When tests require **byte equality** after round-trip, avoid inadvertently rewriting `\n` to `\r\n` or vice versa. Also preserve trailing spaces, tabs, Unicode combining marks, and field delimiters.

Testing strategies:

- Test both `\n` and `\r\n` if the real system supports both variants.
- If the software **intentionally normalizes newlines**, separate that test from **charset conversion** and do not demand byte equality when newlines were deliberately changed.
- When calling `BufferedReader.readLine()` followed by `Writer.write(line)`, remember `readLine()` strips line terminators; define how newlines are written back. When the goal is preserving source characters verbatim, `Reader.transferTo` or buffered char loops are usually better.
- For CSV/JSON/XML, specify the charset at the byte layer and let parsers handle structure; never use manual string replacements to "fix Vietnamese encoding" before diagnosing where corruption actually happened.

## 16. Designing a Test Matrix for Real-World Integration

A meaningful test suite should cover both success and failure paths.

| Test Case | Input | Expected Output | Verification |
| --- | --- | --- | --- |
| T1 — same charset | Valid UTF-8 | UTF-8 | Both text and byte round-trip match |
| T2 — different charset | Valid UTF-8 | UTF-16LE | Text decoded from output matches input |
| T3 — reverse direction | Valid UTF-16LE | UTF-8 | Text matches, and original UTF-8 bytes are restored on controlled fixtures |
| T4 — wrong input charset | UTF-8 bytes decoded as ISO-8859-1 | Wrong string | Negative test detects text mismatch without necessarily throwing |
| T5 — malformed bytes | Bytes `C3 28` read as strict UTF-8 | Error | `MalformedInputException` or suitable decoding error |
| T6 — insufficient output charset | Vietnamese Unicode → strict ISO-8859-1 | Error | `UnmappableCharacterException`, no silent replacement |
| T7 — NFC/NFD | Two visually identical strings with differing code points | Per policy | Distinguish exact equality from canonical equivalence |
| T8 — emoji/non-BMP | Contains emoji | Preserved | Does not slice or corrupt surrogate pairs |
| T9 — newline/whitespace | Multiple lines and whitespace | Per spec | No unintended content modifications |
| T10 — BOM | Input/output with/without BOM per spec | Per spec | Check leading bytes and decoder rules |
| T11 — large source | Many Vietnamese characters and emojis | Preserved | Streaming and proper resource bounds |
| T12 — I/O failure | Reader/Writer throws IOException | No partial result published | Cleanup and handling of partially written files |

Notes when building test automation:

- Name/string/character tests must have **expected values from a trusted independent source**, not generated by calling the very function under test if you want to catch bugs in that function.
- Never use `System.out.println(text)` as the sole assertion; consoles or fonts can display wrongly even when the in-memory string is right.
- Verify **actual bytes** with `Files.readAllBytes`/hex/hash when file preservation matters, and **actual Strings** when content preservation matters.
- When testing `IOException`, confirm the output file **is not published** if transcoding did not finish.
- For HTTP systems, inspect charset headers, actual payload format, and body bytes; do not infer correctness from browser rendering.
- For databases, verify charset/collation at the storage layer and driver per supported protocol; valid Java Unicode in one layer does not fix wrong encoding in another layer.

## 17. Practices That Cause Data Corruption to Avoid

### 17.1. Uncontrolled Default Charset Usage

```java
// Avoid when source spec specifies UTF-8 while host machines may vary:
// new InputStreamReader(inputStream);
// text.getBytes();
```

Write instead:

```java
new java.io.InputStreamReader(
        inputStream, java.nio.charset.StandardCharsets.UTF_8);

text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

These illustrative expressions belong in a valid context. The key is that the charset **is stated directly**.

### 17.2. Choosing UTF-8 for Output While Reading Input with the Wrong Encoding

Decoding wrongly and then writing properly produces byte-valid corrupted data. Fix it by determining the right input charset; if unknown, report uncertainty instead of "guessing".

### 17.3. Comparing Bytes Across Two Different Charsets

UTF-8 and UTF-16LE produce different byte sequences for the same content. In transcoding tests, compare **text** after decoding, not input bytes directly against output bytes.

### 17.4. Allowing Unrequested Replacement

When a Vietnamese character is absent from the target charset, some APIs insert a replacement character. For proper names or business data, that is unrecoverable data loss. Use a strict encoder and test the exception.

### 17.5. Assuming Every Vietnamese Character Takes One Byte or One char

False. UTF-8 is variable-length; Java Strings use UTF-16 code units; combining marks and emojis complicate counting further.

### 17.6. Assuming BOM in UTF-16LE and UTF-16 Are Identical

False: UTF-16LE/BE and UTF-16 have different BOM/byte-order rules. Pick the charset and verify bytes per spec.

### 17.7. Using Normalizer to "Cure Mojibake"

Normalizer changes Unicode forms; it cannot recover the original charset of mis-decoded data. Normalize only when canonical equivalence policies require it.

### 17.8. Writing Directly to Production Target Files Before Verification

If a writer fails mid-write, the file can be left incomplete or truncated. For critical data, write to a **temporary file in the same storage area**, verify the output, and only then publish using an appropriate file-replacement mechanism; verify atomicity of the move on the actual filesystem/provider.

### 17.9. Forgetting to Close Reader/Writer or Ignoring Close Errors

When output is buffered, encoding errors may surface only at flush/close. Use `try-with-resources` and let exceptions propagate per contract instead of swallowing end-of-stream failures.

### 17.10. Testing Only with ASCII Strings

A test case like `"Hello World"` does not exercise the character classes forming Vietnamese. Use fixtures with tone marks, `đ`, non-BMP characters, newlines, and normalization forms.

## 18. Checklist for Code Review and QA

- [ ] Determine **input charset** from the source contract, never guessing from file extension.
- [ ] Determine **output charset** from the target contract; is a BOM required?
- [ ] Use `StandardCharsets` or an explicit Charset at every critical read/write boundary.
- [ ] Tests cover full Vietnamese accents, `đ/Đ`, uppercase/lowercase, newlines, and non-BMP characters where supported.
- [ ] Include a **positive test** UTF-8 → UTF-16LE → decode UTF-16LE using `String.equals()`.
- [ ] Include a **round-trip test** back to UTF-8 with byte comparison when verbatim preservation is expected.
- [ ] Include negative tests for wrong input charset even when the decoder throws no error.
- [ ] Include tests for malformed UTF-8 and unmappable output in strict mode.
- [ ] Do not confuse byte differences due to charset with Unicode normalization differences.
- [ ] Clear NFC/NFD policy, especially for search/comparison and identifiers.
- [ ] Count in the right units: bytes, UTF-16 code units, code points, or grapheme clusters.
- [ ] With temporary files and buffered Writers, handle close/`IOException` and never publish partial files.
- [ ] Tests are independent of default charset, locale, editors, or console fonts.
- [ ] Verify documentation, metadata/BOM, and parsers at both integration ends.
- [ ] All expected/actual variants are verified via assertions or error-detection logic, never merely eyeballing the console.

## 19. Self-Check Questions and Answers

**Question 1.** A UTF-8 file contains `"Tiếng Việt"`; a program reads it as UTF-16LE and writes UTF-8. Is the target text guaranteed to be right?

**Answer:** No. Mis-decoding input causes errors or garbled text. You must decode using UTF-8 before writing in the target charset.

**Question 2.** When converting UTF-8 → UTF-16LE, comparing the two files' bytes shows differences. Is that a bug?

**Answer:** No. The two charsets encode the same characters into different byte sequences. Check text equality after decoding the output as UTF-16LE.

**Question 3.** For UTF-8 → UTF-16LE → UTF-8 on controlled fixtures, what should you verify?

**Answer:** Text equality after each decoding step and byte equality between the original UTF-8 file and final UTF-8 file, assuming no normalization, added BOM, or newline changes.

**Question 4.** Why can `new String(utf8Bytes, ISO_8859_1)` return a string without throwing yet corrupt Vietnamese text?

**Answer:** That charset can decode every byte into a character yet misinterprets UTF-8 bytes. One error-free decode is insufficient to prove the input charset is right.

**Question 5.** What does `CodingErrorAction.REPORT` help with?

**Answer:** It makes the decoder/encoder report malformed or unmappable errors instead of silently substituting characters. That is the right choice when data preservation is mandatory.

**Question 6.** Is ISO-8859-1 a charset you should use to write all modern Vietnamese text?

**Answer:** No. It cannot represent all Vietnamese characters; the lesson uses it as a negative test. Prefer UTF-8 unless a protocol specifies otherwise.

**Question 7.** How many Java `char` units, Unicode code points, and UTF-8 bytes are in `"Hi 😀"`?

**Answer:** **5**, **4**, and **7**, respectively. The emoji is one code point yet consists of a UTF-16 surrogate pair.

**Question 8.** Can two strings looking like `"Tiếng Việt"`, one NFC and one NFD, differ under `equals()`?

**Answer:** Yes. Their code point sequences differ. If business rules allow canonical equivalence, normalize both to the same form before comparing; never normalize arbitrarily when original bytes must stay untouched.

**Question 9.** Does `UTF_16LE` emit a BOM by default like `UTF_16`?

**Answer:** No. The UTF-16LE encoder does not prepend a BOM; UTF-16 mode follows different rules. Verify against the receiving system's spec.

**Question 10.** Why save Java test files in UTF-8 and pass `javac -encoding UTF-8`?

**Answer:** So Vietnamese characters directly inside source literals are interpreted properly by the compiler regardless of the build environment's default charset.

**Question 11.** If a Writer uses a charset not supporting a Vietnamese character, when might the failure be detected?

**Answer:** With `Files.newBufferedWriter`, the encoding `IOException` can appear during write, flush, or close due to buffering. Handle the entire lifecycle.

**Question 12.** Can you conclude output bytes are correct just because the terminal prints a Vietnamese sentence that looks normal?

**Answer:** No. Terminal, console charset, and fonts are a separate layer. Inspect file bytes, declared charset, and re-decoded text.

## 20. Official Documentation Still Applicable

- [Java SE — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8, UTF-16, UTF-16BE, UTF-16LE, and guaranteed standard charsets.
- [Java SE — `Charset` and BOM rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): charset, decoder/encoder, and UTF-16 behavior.
- [Java SE — `Files.newBufferedReader/newBufferedWriter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): choosing read/write charset, malformed/unmappable error reporting, and buffering.
- [Java SE — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding bytes to characters and error-handling policies.
- [Java SE — `CharsetEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): controlling unencodable characters.
- [Java SE — `CodingErrorAction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, `IGNORE`.
- [Java SE — `Reader.transferTo`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): transfers remaining characters from Reader to Writer since Java 10.
- [Java SE — `Normalizer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms NFC/NFD.
- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since Java 18.
- [Oracle — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): impact of default charsets across Java generations.

**Conclusion:** When reading and writing Vietnamese across **different charsets**, specify charsets explicitly at **both boundaries**, verify **Strings after decoding**, and perform **byte round-trips** where conditions allow. Add strict decoding/encoding, accented and emoji fixtures, NFC/NFD, BOM, and file error policies to ensure transcoding genuinely preserves content—rather than merely looking right on screen.
