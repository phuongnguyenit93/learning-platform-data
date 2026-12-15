# Converting an Input File with an Explicitly Known Charset to UTF-8 and Verifying Output Bytes

## 1. Objective: Transcoding According to the Source File's Contract

In the **JAVA_VERSION_JAVA18** module, Java 18 makes UTF-8 the default charset for many Java APIs under [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400). However, when converting a legacy file to UTF-8, the JVM's default charset tells you nothing about how the bytes in the source file are currently encoded.

This lesson belongs to the **Encoding Verification** chapter. The conversion workflow must specify explicitly:

1. The source file's charset, based on format specification, metadata, or the contract of the producing system.
2. How source bytes are decoded into Unicode, and whether invalid bytes must be rejected.
3. How the String is encoded into UTF-8, and whether invalid character replacement is permitted.
4. The actual bytes after writing, and whether they match the expected content and UTF-8 contract.

Throughout this lesson, we use a legacy Windows-1252 file containing `café €`. The source bytes are `63 61 66 E9 20 80`; after proper decoding and UTF-8 encoding, the target bytes must be `63 61 66 C3 A9 20 E2 82 AC`.

The goal is not merely producing a file that a UTF-8 decoder accepts. You must also prove that the converted text preserves the original meaning, the output bytes are well-formed, and no characters were silently replaced.

## 2. Determining the Source Charset Before Reading

A plain text file stores bytes. The filename, extension, and creating operating system are insufficient to determine the charset. Look for evidence from:

- Format specification or documentation of the exporting system.
- Headers, metadata, or charset declarations accompanying the payload.
- Integration configuration agreed upon between sender and receiver.
- Byte Order Mark (BOM), if the format specifies one and BOM interpretation rules are defined.

Do not infer a charset solely from a few bytes or from an editor happening to display text nicely. Multiple charsets can decode the same byte sequence into different text. For example, byte `E9` represents `é` in Windows-1252, yet is not a valid standalone UTF-8 sequence.

### 2.1. The Source Charset Must Be Passed Explicitly

In Java, obtain standard charsets from `StandardCharsets`:

```java
Charset sourceCharset = StandardCharsets.ISO_8859_1;
```

For charsets supported by canonical name or runtime alias, use `Charset.forName`:

```java
Charset sourceCharset = Charset.forName("windows-1252");
```

`Charset.forName` can throw `IllegalCharsetNameException` if the name is syntactically invalid or `UnsupportedCharsetException` if the runtime lacks support. Validate charset names at application startup configuration rather than letting arbitrary names reach the transcoding pipeline.

Do not use `Charset.defaultCharset()` to guess a legacy file's charset. JEP 400 makes UTF-8 the default for many Java APIs on JDK 18+, yet does not rewrite legacy bytes, attach metadata to files, or convert external system formats.

### 2.2. Distinguishing Charset from BOM and Newlines

A BOM is a leading marker in certain formats, not universal metadata for all files. If the source contains a BOM, handle it per contract: retain U+FEFF as content, strip only the leading BOM, or reject it if forbidden by the format. Do not strip every U+FEFF inside the text.

Newlines are also content: `LF` is U+000A, `CRLF` is U+000D U+000A. A pure charset conversion workflow should preserve them as-is. If newline normalization is needed, that is a separate content transformation and must be requested explicitly.

## 3. Conversion Model: Source Bytes → Unicode → UTF-8 Bytes

Transcoding has two independent steps:

```text
source bytes
    |
    | decode using identified source charset
    v
String / Unicode
    |
    | encode using StandardCharsets.UTF_8
    v
UTF-8 bytes
    |
    | write file and read back
    v
verify bytes, content, and target contract
```

Do not treat charset conversion as ad-hoc byte-table substitution. The decoder must first interpret source bytes under the true charset; the encoder then generates UTF-8 bytes from the decoded Unicode characters.

Two bugs can arise at the two boundaries:

- **Error on read:** using the wrong source charset corrupts the String immediately upon decode. Encoding that String to UTF-8 merely yields valid UTF-8 bytes for the wrong text.
- **Error on write:** the String is right, yet the encoder/Writer uses a non-UTF-8 charset or replaces unrepresentable characters.

To prevent data loss, configure both decoder and encoder with `CodingErrorAction.REPORT` when the contract demands exact conversion. `REPLACE` substitutes invalid bytes/characters with replacement values; `IGNORE` drops invalid portions. Both can lose information.

## 4. Strict Decoding and Strict UTF-8 Encoding

### 4.1. Decoder with REPORT

Use `CharsetDecoder` when invalid bytes under the source charset must be rejected:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;

static String decodeStrict(byte[] bytes, Charset sourceCharset)
        throws CharacterCodingException {
    return sourceCharset.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

`decode(ByteBuffer)` processes the entire buffer as complete input. If trailing bytes form an incomplete sequence or a malformed sequence exists, a `REPORT` decoder throws `CharacterCodingException` (typically `MalformedInputException` or `UnmappableCharacterException` depending on charset and situation).

This decode pattern is for files already read in full. For chunked streams, use the streaming API and signal EOF only when the source truly ends; do not treat incomplete bytes at the end of a chunk as an error if more data follows.

### 4.2. Encoder with REPORT

Once you have a valid String, encode explicitly as UTF-8:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeUtf8Strict(String text)
        throws CharacterCodingException {
    ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text));

    byte[] result = new byte[encoded.remaining()];
    encoded.get(result);
    return result;
}
```

UTF-8 can represent every Unicode scalar value. The encoder still needs `REPORT` to catch Java `String`s containing unpaired surrogates rather than silently substituting a replacement character or byte.

### 4.3. Why Avoid String Constructors or Default `getBytes()`?

`new String(bytes, charset)` and `text.getBytes(charset)` are convenience APIs; when encountering invalid data, they may replace invalid portions per API/charset rules. When you must validate source data and guarantee zero character loss, use a decoder/encoder configured with `REPORT`.

Never use `new String(sourceBytes)` or `text.getBytes()` to execute a specific transcoding contract. Those overloads rely on the JVM default charset; default UTF-8 since Java 18 does not mean a source file is guaranteed to be UTF-8.

## 5. Complete Example: Converting Windows-1252 to UTF-8

The sample source file contains `café €`. Under the Windows-1252 contract, its bytes are:

```text
63 61 66 E9 20 80
```

Expected UTF-8 output:

```text
63 61 66 C3 A9 20 E2 82 AC
```

The class below accepts three arguments: input path, output path, and source charset name. The output file must differ from the input file. The program reads bytes, decodes strictly, encodes strictly as UTF-8, writes the file, reads bytes back, and verifies.

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;

public final class ConvertFileToUtf8 {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: ConvertFileToUtf8 <input> <output> <source-charset>");
        }

        Path input = Path.of(args[0]).toAbsolutePath().normalize();
        Path output = Path.of(args[1]).toAbsolutePath().normalize();

        if (input.equals(output)) {
            throw new IllegalArgumentException(
                    "Input and output must be separate files");
        }

        Charset sourceCharset = Charset.forName(args[2]);
        byte[] sourceBytes = Files.readAllBytes(input);

        String text = decodeStrict(sourceBytes, sourceCharset);
        byte[] utf8Bytes = encodeUtf8Strict(text);

        // Files.write creates or overwrites the target file without touching source.
        Files.write(output, utf8Bytes);

        // Re-read bytes from disk to verify written contents.
        byte[] actualBytes = Files.readAllBytes(output);
        if (!Arrays.equals(utf8Bytes, actualBytes)) {
            throw new IllegalStateException(
                    "Output bytes differ from encoded bytes");
        }

        String verifiedText = decodeStrict(
                actualBytes, StandardCharsets.UTF_8);
        if (!text.equals(verifiedText)) {
            throw new IllegalStateException(
                    "Re-read content does not match");
        }

        writeAscii("SOURCE_CHARSET=" + sourceCharset.name());
        writeAscii("OUTPUT_CHARSET=UTF-8");
        writeAscii("SOURCE_BYTES=" + hex(sourceBytes));
        writeAscii("OUTPUT_BYTES=" + hex(actualBytes));
        writeAscii("OUTPUT_UTF8_VALID=true");
        writeAscii("TEXT_ROUND_TRIP_MATCH=true");
        writeAscii("CODE_POINTS=" + codePoints(verifiedText));
    }

    private static String decodeStrict(byte[] bytes, Charset charset)
            throws CharacterCodingException {
        return charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static byte[] encodeUtf8Strict(String text)
            throws CharacterCodingException {
        ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(text));

        byte[] result = new byte[encoded.remaining()];
        encoded.get(result);
        return result;
    }

    private static String hex(byte[] bytes) {
        return HexFormat.ofDelimiter(" ").withUpperCase().formatHex(bytes);
    }

    private static String codePoints(String value) {
        StringBuilder result = new StringBuilder();
        value.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
        });
        return result.toString();
    }

    private static void writeAscii(String value) throws Exception {
        System.out.write(value.getBytes(StandardCharsets.US_ASCII));
        System.out.write('\n');
        System.out.flush();
    }
}
```

Compile on JDK 18 or newer:

```bash
javac -encoding UTF-8 ConvertFileToUtf8.java
```

Run against a file known with certainty to be Windows-1252:

```bash
java ConvertFileToUtf8 legacy.txt converted.txt windows-1252
```

If `legacy.txt` contains the exact sample bytes `63 61 66 E9 20 80`, key outputs must be:

| Field | Result |
| --- | --- |
| `SOURCE_CHARSET` | `windows-1252` |
| `OUTPUT_CHARSET` | `UTF-8` |
| `SOURCE_BYTES` | `63 61 66 E9 20 80` |
| `OUTPUT_BYTES` | `63 61 66 C3 A9 20 E2 82 AC` |
| `OUTPUT_UTF8_VALID` | `true` |
| `TEXT_ROUND_TRIP_MATCH` | `true` |
| `CODE_POINTS` | `U+0063 U+0061 U+0066 U+00E9 U+0020 U+20AC` |

The report uses purely ASCII characters so terminal rendering issues are not mistaken for file byte errors.

## 6. Independently Verifying Output UTF-8 Bytes

A sound check requires multiple pieces of evidence. Do not merely run a UTF-8 decoder and conclude the file is right, because a byte sequence can be valid UTF-8 while holding wrong content from an incorrect source charset.

### 6.1. Comparing Against Known Reference Byte Vectors

For the Windows-1252 fixture `café €`, we independently know the source bytes, expected text, and target UTF-8 bytes:

| Verification layer | Canonical value |
| --- | --- |
| Source bytes | `63 61 66 E9 20 80` |
| Source charset | `windows-1252` |
| Unicode content | `U+0063 U+0061 U+0066 U+00E9 U+0020 U+20AC` |
| Target UTF-8 bytes | `63 61 66 C3 A9 20 E2 82 AC` |

You can add an independent fixture check to the program:

```java
private static void verifyKnownFixture(
        byte[] sourceBytes, String decodedText, byte[] utf8Bytes) {
    byte[] expectedSource = {
            0x63, 0x61, 0x66, (byte) 0xE9, 0x20, (byte) 0x80
    };
    String expectedText = "caf\u00E9 \u20AC";
    byte[] expectedUtf8 = {
            0x63, 0x61, 0x66, (byte) 0xC3, (byte) 0xA9,
            0x20, (byte) 0xE2, (byte) 0x82, (byte) 0xAC
    };

    if (Arrays.equals(sourceBytes, expectedSource)) {
        if (!expectedText.equals(decodedText)
                || !Arrays.equals(expectedUtf8, utf8Bytes)) {
            throw new AssertionError(
                    "Windows-1252 fixture did not convert cleanly to UTF-8");
        }
    }
}
```

Call this helper after decoding and encoding in tests. It serves as a check independent of the program's self-generated round-trip; it catches cases where the wrong charset was chosen yet the decoder still succeeded.

### 6.2. Round-Trip Is Helpful Yet Insufficient

After writing the file, the program reads it back using strict UTF-8 and compares against the pre-write String. This confirms:

- Bytes on disk match the bytes produced by the encoder.
- Output bytes are valid UTF-8.
- Re-read Unicode content matches the String before writing.

However, if source bytes were initially decoded with the wrong charset yet happened to be valid, round-tripping can still succeed. For example, byte `80` decodes to U+20AC in Windows-1252, yet to U+0080 in ISO-8859-1. Both decodes can succeed; only the source contract or reference content tells which interpretation is right.

Thus, whenever golden files, checksums, record counts, or known samples exist, check them independently. Do not treat `TEXT_ROUND_TRIP_MATCH=true` as proof that the source charset was chosen properly.

### 6.3. Inspecting Code Points Instead of Relying on the Terminal

Printing hex bytes and code points separates in-JVM content from how the terminal draws glyphs. For `café €`, the true code points must be:

```text
U+0063 U+0061 U+0066 U+00E9 U+0020 U+20AC
```

If the terminal misrenders while code points and file bytes are right, inspect the terminal charset and font. If code points are wrong, re-examine the source charset before touching display settings.

## 7. BOM, Newlines, and Unicode Normalization During Conversion

### 7.1. Input BOM Policy

A UTF-8 BOM consists of bytes `EF BB BF`. Java's UTF-8 decoder decodes this sequence into U+FEFF; do not assume APIs strip BOMs automatically. If the source format uses a BOM as a marker and the contract calls for stripping it, strip only the leading BOM:

```java
static byte[] stripLeadingUtf8Bom(byte[] bytes) {
    if (bytes.length >= 3
            && (bytes[0] & 0xFF) == 0xEF
            && (bytes[1] & 0xFF) == 0xBB
            && (bytes[2] & 0xFF) == 0xBF) {
        return Arrays.copyOfRange(bytes, 3, bytes.length);
    }
    return bytes;
}
```

Call this helper only when the source charset is UTF-8 and the format defines a BOM as a marker. If U+FEFF is genuine content or the format requires byte preservation, do not strip it automatically. Never apply this helper to Windows-1252 or other charsets.

### 7.2. Output BOM Policy

The `StandardCharsets.UTF_8` encoder produces BOM-less UTF-8. That is the common choice for UTF-8 data, though a format may require a BOM for compatibility with a specific consumer. If the target contract requires a BOM, prepend the three bytes `EF BB BF` explicitly at the start of the output; if not required, do not add it.

A BOM is a format rule, not a validity requirement for UTF-8 bytes. When verifying output, check both content and the chosen BOM policy.

### 7.3. Preserving Newlines and Content

When the goal is purely charset conversion, do not use `BufferedReader.readLine()` and rejoin with `System.lineSeparator()`. That can turn CRLF into LF or vice versa. Decoding bytes to String and encoding String back preserves CR and LF characters as long as the program does not actively modify them.

Likewise, do not call `trim()`, expand tabs, strip spaces, or apply Unicode normalization during transcoding. Two strings can look alike yet differ in code points, such as precomposed U+00E9 vs. U+0065 U+0301. Unicode normalization such as NFC/NFD is a separate transformation; apply it only when mandated by the data contract.

## 8. Streaming Large Files and Keeping Target Files Safe

The `Files.readAllBytes` example suits small or medium files. For large files, reading all bytes and holding the full String on the heap can consume excessive memory. Use streaming Reader/Writer with decoder and encoder configured to `REPORT`.

One safe pattern writes to a temporary file in the same directory and replaces the target file only after reading, decoding, and encoding all succeed:

```java
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void convertLargeFile(Path input, Path output, Charset sourceCharset)
        throws Exception {
    Path source = input.toAbsolutePath().normalize();
    Path target = output.toAbsolutePath().normalize();

    if (source.equals(target)) {
        throw new IllegalArgumentException("Input and output must differ");
    }

    Path parent = target.getParent();
    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, "utf8-convert-", ".tmp");
    boolean completed = false;

    try {
        var decoder = sourceCharset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        var encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        try (Reader reader = new InputStreamReader(
                    Files.newInputStream(source), decoder);
             Writer writer = new OutputStreamWriter(
                    Files.newOutputStream(temporary), encoder)) {
            char[] buffer = new char[8192];
            int count;
            while ((count = reader.read(buffer)) != -1) {
                writer.write(buffer, 0, count);
            }
        }

        // Publish the new file only after streams close cleanly.
        Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING);
        completed = true;
    } finally {
        if (!completed) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

The decoder and encoder persist across the entire stream. `InputStreamReader` decodes incoming bytes using the configured decoder; `OutputStreamWriter` writes through the UTF-8 encoder. When source bytes are malformed, an error is thrown during reading and the temporary file is deleted; the existing target file remains intact.

The temporary file is created in the same directory as the target so the move stays on the same filesystem. `Files.move(..., REPLACE_EXISTING)` replaces the target file after conversion succeeds; if the application requires strict atomicity under its storage contract, request `ATOMIC_MOVE`, handle `AtomicMoveNotSupportedException`, and verify replacement semantics on the deployment filesystem. Even without atomic move, encoding errors or temp-write failures happen before the move, so the target file is never truncated.

The streaming snippet preserves newline characters and does not read line-by-line. If BOM handling is needed, apply the defined policy at the beginning of the stream; never strip the first character unconditionally.

## 9. Common Errors and How to Handle Them

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Strict decoder reports malformed input | Truncated source bytes, wrong charset, or corrupted data | Preserve original bytes, check source contract and error offset |
| Decoder succeeds yet text is wrong | Wrong charset chosen, yet bytes are still valid under that charset | Compare against metadata, golden text, or known byte vectors |
| Output UTF-8 is valid yet content is wrong | String was already wrong before encoding | Inspect code points right after decoding |
| Output bytes contain `?` | Replacement occurred while encoding to a limited charset | Inspect encoder, target charset, and replacement bytes |
| Output bytes start with `EF BB BF` | BOM at start of file | Confirm whether target format requires a BOM |
| Newlines differ from source file | Line-by-line reading/writing or newline normalization occurred | Compare U+000A/U+000D before and after conversion |
| Target file missing or partial | Failure occurred while writing directly to target file | Write to a temporary file and replace after conversion succeeds |

### 9.1. Do Not Try Charsets Until One Succeeds

An unsafe practice is trying UTF-8, Windows-1252, and ISO-8859-1 and picking the first charset that throws no exception. Multiple charsets can decode the exact same bytes into different text without error. "Decoding succeeded" means only that the bytes can be interpreted in that charset, not that it is the true source charset.

If metadata is missing, request confirmation from the producer or apply a business-approved recovery rule. Do not overwrite the source file with a guessed conversion.

### 9.2. Do Not Replace Errors and Continue as If Data Were Preserved

`new String(bytes, charset)` or a replacing encoder can yield valid-looking output while invalid portions were substituted. If business logic permits replacement, record the replacement count and report explicitly that the conversion was lossy. For lossless conversion, use `REPORT` and stop on error.

### 9.3. Distinguish Validity from Content Correctness

A strict UTF-8 decoder confirms that bytes conform to UTF-8 structure. It does not know whether the text matches what users expect. Content verification requires independent evidence: reference text, expected code points, checksums, record counts, or business rules.

## 10. Safe Conversion Procedure

1. **Identify source:** record source charset from contract or metadata; check BOM and newline rules if format-specific.
2. **Preserve original:** do not overwrite source; use a separate target path and retain source bytes if auditing is needed.
3. **Read bytes:** use `Files.readAllBytes` for small/medium files; use streaming for large files.
4. **Decode strictly:** use a source-charset decoder with `REPORT`; never use the default charset or silent replacement.
5. **Check content:** compare String/code points against golden data when available; confirm no mojibake or unexpected replacement characters.
6. **Encode strictly:** use a UTF-8 encoder with `REPORT`; pick the target BOM policy explicitly.
7. **Write safely:** write to a temporary file in the same directory and move upon completion; overwrite target only when permitted by contract.
8. **Re-read and verify:** read target bytes, compare with encoded bytes, decode strictly as UTF-8, and verify content.
9. **Record evidence:** log source charset, target charset, byte sizes, checksums, or appropriate hex vectors; avoid logging sensitive payload contents.

Decision flowchart:

```text
Is source charset known?
   |-- No --> Stop, verify contract/metadata.
   |
   +-- Yes
        |
        v
Does decode with REPORT succeed?
   |-- No --> Preserve source bytes, report source error.
   |
   +-- Yes
        |
        v
Do content/code points match fixture?
   |-- No --> Re-check source charset or source data.
   |
   +-- Yes
        |
        v
Does UTF-8 encode with REPORT succeed?
   |-- No --> Check String for invalid surrogates.
   |
   +-- Yes
        |
        v
Do write, re-read, and byte compare pass?
   |-- No --> Do not publish target file.
   |
   +-- Yes --> Confirm UTF-8 output.
```

## 11. Exercises and Completion Criteria

1. Create a Windows-1252 file containing bytes `63 61 66 E9 20 80`. Use `Charset.forName("windows-1252")` to decode and confirm the content is `café €`.
2. Encode the String to UTF-8 using a `REPORT` encoder. Confirm the output bytes are `63 61 66 C3 A9 20 E2 82 AC`.
3. Re-read the output with a strict UTF-8 decoder. Compare String and bytes against the canonical fixture.
4. Try reading the same source bytes as ISO-8859-1. Explain why the decoder can succeed while code point U+0080 differs from U+20AC.
5. Test a UTF-8 file containing a BOM. Run with a keep-BOM policy and a strip-leading-BOM policy; compare code points and output bytes.
6. Create a file with CRLF and a file with LF. Convert charsets without reading line-by-line; confirm newlines are preserved.
7. Test malformed source bytes with a source charset capable of detecting errors. Confirm `REPORT` halts conversion and any existing target file remains intact under the temp-file strategy.
8. Run conversion on a large file using the streaming approach; compare checksums or sample bytes of input/output after decoding with the true charset.

**Completion criteria:** you can choose the source charset from the data contract; convert bytes to Unicode and encode to UTF-8 using strict policies; verify output bytes independently of round-tripping; handle BOMs, newlines, and large files as required; and halt conversion upon encountering undecodable data. This skill remains relevant on modern JDKs even though UTF-8 has been the default charset for many APIs since Java 18.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of default charset change since Java 18.
- [Java SE Charset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): standard charsets, lookup, and default charset.
- [Java SE CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding, malformed input, and error actions.
- [Java SE CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding, unmappable characters, and replacement.
- [Java SE Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): reading, writing, and moving files.
- [Unicode Standard — UTF-8](https://www.unicode.org/versions/latest/core-spec/chapter-3/): byte structure and UTF-8 validity.
