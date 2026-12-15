# BOM, Replacement Characters, and Mojibake: Clues for Pinpointing Encoding Errors

> **Chapter:** UTF-8 by Default  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Identify byte-order marks (BOM), the U+FFFD replacement character, and mojibake; distinguish bugs occurring during byte reading, decoding, string processing, or data writing. Know how to inspect bytes/code points, perform strict decoding, and handle BOMs per format on modern JDKs.

## 1. Why Distinguish BOM, U+FFFD, and Mojibake?

When text displays incorrectly, the root cause usually lies in one step of the conversion chain:

1. Data is encoded into bytes using a charset.
2. Bytes are transmitted or stored.
3. A program decodes bytes into a Unicode string.
4. The string is processed inside the application.
5. The application encodes the string into bytes to write a file, send HTTP, or store in another system.
6. A terminal, browser, or tool renders those bytes/strings.

Three common symptoms mean different things:

- **BOM** is a leading byte signature in some formats. It can indicate byte order or signal an encoding, though not every encoding uses a BOM.
- **U+FFFD REPLACEMENT CHARACTER** is a Unicode character used to represent data that could not be decoded properly under certain error-handling policies. It can also be an actual character present in text.
- **Mojibake** is garbled text resulting from decoding bytes with an unsuitable charset or misconverting data multiple times. For example, `café` can become `cafÃ©`.

You cannot fix every bug by stripping BOMs, replacing `�`, or switching the charset to UTF-8. You must identify the original bytes and the format's encoding rules first.

## 2. What Is a BOM?

BOM stands for *Byte Order Mark*. In Unicode, U+FEFF can be encoded into a characteristic byte sequence at the start of data.

A BOM has two historical/functional roles to distinguish:

- For UTF-16/UTF-32, a BOM can indicate byte order (big-endian or little-endian).
- For UTF-8, a BOM is unnecessary for byte order because UTF-8 has only one byte order. Some files still place a UTF-8 signature at the start to signal the encoding.

### 2.1. Common BOM Signatures

| Encoding | Leading bytes | Meaning |
|---|---|---|
| UTF-8 | `EF BB BF` | Optional UTF-8 signature |
| UTF-16 big-endian | `FE FF` | Indicates big-endian byte order |
| UTF-16 little-endian | `FF FE` | Indicates little-endian byte order |
| UTF-32 big-endian | `00 00 FE FF` | Indicates big-endian byte order |
| UTF-32 little-endian | `FF FE 00 00` | Indicates little-endian byte order |

UTF-8 does not require a BOM. A valid UTF-8 file normally starts directly with the bytes of its first character. Whether `EF BB BF` is present or absent does not change the encoding of the remaining content.

Java guarantees the standard charsets in `StandardCharsets`, including UTF-8 and UTF-16/UTF-16BE/UTF-16LE. UTF-32 is not among those six mandatory standard charsets; if you encounter a UTF-32 signature, verify provider/runtime support and the format contract before decoding.

### 2.2. A BOM Is Not a General-Purpose Encoding Detector

A BOM is helpful only when the format or producer actually uses it. If a file has no BOM, you cannot conclude it is UTF-8, UTF-16, or another encoding solely from its first few bytes.

Many encodings share identical bytes for ASCII text. For example, the string `Hello` has the same bytes in UTF-8, US-ASCII, and many ASCII-compatible encodings. Therefore:

- Matching BOM present: provides extra evidence of encoding or byte order.
- No BOM present: rely on metadata, file/protocol specification, or trusted configuration.
- Bytes invalid as UTF-8: the file might use another encoding or data may be corrupted; not enough alone to conclude the cause.

Do not use heuristic charset guessing as a data contract. If the format specifies UTF-8, decode as UTF-8 and fail on invalid bytes.

### 2.3. A BOM at Stream Start Differs from U+FEFF Inside Content

A BOM acts as a signature only when positioned at the very start of the stream. U+FEFF appearing elsewhere may be a content code point, not a signature to be stripped automatically.

Therefore, do not call `String.replace("\uFEFF", "")` across the entire text. That can delete valid characters in the middle of content. If the format allows a BOM, check the exact byte prefix at offset 0 and strip only that prefix per format rules.

## 3. How Does Java Handle a UTF-8 BOM?

`StandardCharsets.UTF_8` decodes UTF-8 bytes. The UTF-8 BOM `EF BB BF` decodes to code point U+FEFF; the UTF-8 decoder does not automatically treat it as metadata to discard.

Example:

~~~java
import java.nio.charset.StandardCharsets;

public class Utf8BomExample {
    public static void main(String[] args) {
        byte[] bytes = {
                (byte) 0xEF, (byte) 0xBB, (byte) 0xBF,
                0x48, 0x69
        };

        String value = new String(bytes, StandardCharsets.UTF_8);

        System.out.println(value.startsWith("\uFEFF"));
        System.out.printf("firstCodePoint=U+%04X%n",
                value.codePointAt(0));
        System.out.println(value.substring(1));
    }
}
~~~

Output:

~~~text
true
firstCodePoint=U+FEFF
Hi
~~~

The string `value` begins with U+FEFF. Some tools render this zero-width character invisibly so a user sees only `Hi`, while string comparisons or parsers can still be affected.

### 3.1. When Should a UTF-8 BOM Be Stripped?

Strip a BOM only when the input format permits or specifies a UTF-8 signature. For instance, an application reading configuration files might deliberately accept a UTF-8 BOM for compatibility with editor-created files.

If a protocol or format requires the first byte to be UTF-8 content, do not arbitrarily strip the first three bytes just because they match a BOM signature. Base the decision on the file/protocol contract.

### 3.2. Stripping the BOM at the Byte Layer When Permitted by the Format

Example helper for small UTF-8 files:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class Utf8BomReader {
    private static boolean hasUtf8Bom(byte[] bytes) {
        return bytes.length >= 3
                && (bytes[0] & 0xFF) == 0xEF
                && (bytes[1] & 0xFF) == 0xBB
                && (bytes[2] & 0xFF) == 0xBF;
    }

    public static String decode(byte[] bytes)
            throws CharacterCodingException {
        int offset = hasUtf8Bom(bytes) ? 3 : 0;

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer input = ByteBuffer.wrap(
                bytes, offset, bytes.length - offset).slice();

        return decoder.decode(input).toString();
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes = {
                (byte) 0xEF, (byte) 0xBB, (byte) 0xBF,
                0x48, 0x69
        };

        System.out.println(decode(bytes));
    }
}
~~~

Output:

~~~text
Hi
~~~

This helper embodies a specific policy: input is treated as UTF-8 and a leading UTF-8 BOM is accepted and skipped. Remaining bytes are decoded strictly; syntactically invalid UTF-8 raises `CharacterCodingException` instead of silently substituting characters.

For large files, you do not need `Files.readAllBytes()`. You can read a small prefix to check for the BOM, then continue decoding via stream/decoder under the same policy.

## 4. Detecting BOMs by Bytes, Not Visible Characters

For diagnostics, read raw bytes and display them in hexadecimal. For example, a UTF-8 BOM file containing `Hi`:

~~~text
EF BB BF 48 69
~~~

The first three bytes are the BOM; `48 69` is `Hi`.

### 4.1. Check Order When Multiple Prefix Signatures Exist

UTF-32 little-endian starts with `FF FE 00 00`, whose first two bytes match the UTF-16 little-endian prefix `FF FE`. Therefore, when writing a signature detector, check longer patterns first.

Example:

~~~java
public final class BomDetector {
    public static String detect(byte[] bytes) {
        if (startsWith(bytes, 0x00, 0x00, 0xFE, 0xFF)) {
            return "UTF-32BE";
        }
        if (startsWith(bytes, 0xFF, 0xFE, 0x00, 0x00)) {
            return "UTF-32LE";
        }
        if (startsWith(bytes, 0xEF, 0xBB, 0xBF)) {
            return "UTF-8";
        }
        if (startsWith(bytes, 0xFE, 0xFF)) {
            return "UTF-16BE";
        }
        if (startsWith(bytes, 0xFF, 0xFE)) {
            return "UTF-16LE";
        }
        return "NO_BOM";
    }

    private static boolean startsWith(byte[] bytes, int... prefix) {
        if (bytes.length < prefix.length) {
            return false;
        }
        for (int i = 0; i < prefix.length; i++) {
            if ((bytes[i] & 0xFF) != prefix[i]) {
                return false;
            }
        }
        return true;
    }
}
~~~

This only detects the five listed signatures; it is not a general algorithm for detecting every encoding. Returning `UTF-32BE`/`UTF-32LE` only identifies the signature; check charset/provider support and format rules before decoding.

### 4.2. Do Not Blindly Strip BOMs

Never discard the first two bytes just because a file is thought to be UTF-16, or the first three bytes just because a file is thought to be UTF-8. Instead:

1. Determine whether the format permits a BOM.
2. Inspect the exact byte sequence at the start of the stream.
3. Choose the charset and byte order per metadata/specification.
4. Strip the BOM at the byte layer if it is a format-defined signature.
5. Preserve original bytes when forensic investigation or archiving is required.

A misplaced BOM or one conflicting with the declared encoding can indicate file concatenation, transcoding errors, or inaccurate metadata.

## 5. What Is the U+FFFD Replacement Character?

U+FFFD has the Unicode name REPLACEMENT CHARACTER. Its common visual glyph is `�`. It typically appears when a byte sequence cannot be decoded into a valid character and the API uses a replacement policy.

For example, the bytes `C3 28` are not valid UTF-8: `C3` starts a multi-byte sequence, but `28` (`(`) is not a valid continuation byte.

~~~java
import java.nio.charset.StandardCharsets;

public class ReplacementCharacterExample {
    public static void main(String[] args) {
        byte[] malformed = {
                (byte) 0xC3, 0x28
        };

        String value = new String(malformed, StandardCharsets.UTF_8);

        System.out.println(value);
        value.codePoints().forEach(codePoint ->
                System.out.printf("U+%04X%n", codePoint));
    }
}
~~~

Output:

~~~text
�(
U+FFFD
U+0028
~~~

The `String(byte[], Charset)` constructor replaces malformed or unmappable input with the charset's replacement string. Thus, code can complete without throwing an exception even when source data is invalid.

### 5.1. U+FFFD Is Not Proof by Itself of a Decode Error

A string containing `�` can arise from two cases:

1. The decoder replaced an invalid byte sequence with U+FFFD.
2. The source data legitimately contained the U+FFFD character validly encoded.

Both cases look identical when inspecting only the final string. To distinguish them, keep the original bytes and decode strictly using the expected charset.

For example, a literal U+FFFD in UTF-8 is encoded as the bytes `EF BF BD`. A strict decoder accepts these bytes because they are a valid encoding of code point U+FFFD. If the source bytes are `C3 28`, a strict decoder reports malformed input.

### 5.2. `?` and U+FFFD Are Not the Same

The ASCII question mark `?` is code point U+003F, UTF-8 byte `3F`. U+FFFD is a different code point with UTF-8 bytes `EF BF BD`.

A `?` can appear when an encoder must substitute an unrepresentable character in the target charset. For example, encoding `é` as US-ASCII may replace it with `?` per API policy.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class QuestionMarkReplacement {
    public static void main(String[] args) {
        byte[] bytes = "café".getBytes(StandardCharsets.US_ASCII);
        System.out.println(HexFormat.ofDelimiter(" ").formatHex(bytes));
    }
}
~~~

Output:

~~~text
63 61 66 3f
~~~

The byte `3F` does not retain enough information to recover `é`. If data was replaced with `?` and overwrote the original, content cannot be recovered simply by changing the charset on read.

### 5.3. Do Not Delete or Replace Every U+FFFD Before Finding the Cause

Deleting `�` can discard legitimate characters if U+FFFD was real content. Replacing every U+FFFD with a question mark also hides evidence of corrupted data.

Preserve the original bytes, determine the expected encoding, and check with a strict decoder before deciding how to fix the data.

## 6. Strict Decoding with CharsetDecoder

`CharsetDecoder` lets you choose how to handle malformed input and unmappable characters. `CodingErrorAction` has three modes:

| Mode | Behavior | When to use |
|---|---|---|
| `REPORT` | Reports an error via exception | Data requiring integrity, files/protocols with defined encodings |
| `REPLACE` | Substitutes the replacement string | Only when the product accepts information loss with a clear policy |
| `IGNORE` | Drops invalid data | Rarely appropriate; can cause silent data loss |

A newly created `CharsetDecoder` defaults to `REPORT` for malformed/unmappable input. However, convenience APIs like the `String(byte[], Charset)` constructor may choose replacement behavior. Do not infer an API's error policy from `CharsetDecoder`'s default.

### 6.1. Strict Decode Example

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class StrictUtf8Decode {
    public static void main(String[] args) {
        byte[] bytes = {(byte) 0xC3, 0x28};

        try {
            String value = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();

            System.out.println(value);
        } catch (CharacterCodingException exception) {
            System.out.println(exception.getClass().getSimpleName());
        }
    }
}
~~~

Output:

~~~text
MalformedInputException
~~~

Strict decoding surfaces errors right at the byte-to-text boundary, where the application can still log original bytes, filenames, offsets, or metadata for investigation.

### 6.2. Intentional REPLACE Example

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class ReplaceMalformedUtf8 {
    public static void main(String[] args) throws Exception {
        byte[] bytes = {(byte) 0xC3, 0x28};

        String value = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPLACE)
                .onUnmappableCharacter(CodingErrorAction.REPLACE)
                .replaceWith("\uFFFD")
                .decode(ByteBuffer.wrap(bytes))
                .toString();

        System.out.println(value);
    }
}
~~~

Output:

~~~text
�(
~~~

Use `REPLACE` when product requirements allow showing readable portions of text and tolerate replacing corrupted parts. For archived data, identifiers, digital signatures, or business exchanges, prefer `REPORT` to prevent silent data loss.

### 6.3. Text-Reading APIs Do Not Share the Same Error Policy

| API | How malformed/unmappable input is handled |
|---|---|
| `new String(bytes, charset)` | Replaces with the charset's replacement string |
| `String.getBytes(charset)` | Replaces unrepresentable characters with replacement bytes |
| New `CharsetDecoder` | Defaults to `REPORT`; can be changed to `REPLACE`/`IGNORE` |
| `Files.readString(path, charset)` | Throws `MalformedInputException` or `UnmappableCharacterException` on undecodable bytes |
| `Files.readString(path)` | Uses UTF-8 per API contract; still fails on malformed UTF-8 bytes |

Read the Javadoc of the specific API before designing tests. Do not assume every read/write API automatically replaces errors or throws the same exception.

## 7. What Is Mojibake?

Mojibake is garbled text caused by decoding bytes with a charset different from the one used to encode them, or by repeatedly encoding/decoding data incorrectly.

For example, the string `café` has UTF-8 bytes:

~~~text
63 61 66 C3 A9
~~~

If those bytes are read as ISO-8859-1, the result is:

~~~text
cafÃ©
~~~

Byte `C3` is interpreted as `Ã`, and `A9` as `©`. Both characters are valid in ISO-8859-1, so the decoder has no reason to throw an error. This is why mojibake can look like valid text while holding wrong content.

### 7.1. Reproducing Mojibake in Java

~~~java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class MojibakeExample {
    public static void main(String[] args) {
        String original = "café";
        byte[] utf8 = original.getBytes(StandardCharsets.UTF_8);

        String correct = new String(utf8, StandardCharsets.UTF_8);
        String wrong = new String(utf8, StandardCharsets.ISO_8859_1);

        System.out.println(HexFormat.ofDelimiter(" ").formatHex(utf8));
        System.out.println("correct=" + correct);
        System.out.println("wrong=" + wrong);
    }
}
~~~

Output:

~~~text
63 61 66 c3 a9
correct=café
wrong=cafÃ©
~~~

This example simulates a single wrong decode. In real systems, the bug may lie in an HTTP client/server, CSV import/export, database connection, message broker, shell pipeline, or editor.

### 7.2. Common Mojibake Symptoms

| Visual clue | Common cause | What to check |
|---|---|---|
| `Ã©`, `Ã¡`, `Ã´` | UTF-8 decoded as ISO-8859-1/Windows-1252 | Original UTF-8 bytes and charset at the read step |
| `â€™`, `â€œ`, `â€“` | UTF-8 punctuation read with an unsuitable single-byte charset | Charset metadata of the file/HTTP response |
| `Â` appearing before spaces/special characters | Multi-byte UTF-8 sequence misinterpreted | Byte sequence and intermediate conversion steps |
| `ï»¿` at the start of text | UTF-8 BOM read as characters in a single-byte charset | First three bytes `EF BB BF` |
| `�` | Decoder replaced an invalid byte sequence or real content contains U+FFFD | Strict decode on original bytes |
| `?` in place of accented letters | Encoder could not represent the character and substituted `?` | Charset at the write/encode step; check original copy |

These are diagnostic clues, not absolute deterministic rules. For example, `Ã` can be a real character in a language or dataset; only the original bytes and encoding specification confirm mojibake.

### 7.3. Mojibake Can Be Re-Encoded Multiple Times

A string already misread can still be re-encoded into valid bytes. If the system keeps reading and writing that string, the bug becomes harder to recover from.

For example, the garbled string `cafÃ©` can be encoded into completely valid UTF-8. A downstream UTF-8 decoder cannot tell that the string was already wrong earlier; it only sees valid bytes for the characters `c`, `a`, `f`, `Ã`, `©`.

Consequently, changing the charset at the final step usually will not fix the data. You must find the very first place where bytes were decoded with the wrong charset.

## 8. Distinguishing Decode Errors from Encode Errors

| Stage | Symptom | How to investigate |
|---|---|---|
| Bytes → String (decode) | `�`, `cafÃ©`, strange control characters | Preserve original bytes, check charset and decoder action |
| String → bytes (encode) | `?` or replacement byte instead of character | Check target charset and representability |
| Truncated/concatenated bytes | `MalformedInputException`, corrupted trailing character | Check lengths, framing, chunk boundaries, and truncation |
| Mismanaged BOM | Leading U+FEFF, `ï»¿`, parser misses first token | Check byte prefix and BOM policy |
| Repeated encode/decode | Garbled string yet current bytes are valid | Trace every boundary and log the charset at each step |
| Display/terminal | Bytes and code points are right yet visual output is wrong | Check fonts, terminal encoding, and renderer |

An application may decode properly while the terminal displays wrongly. Conversely, a terminal may display ASCII text fine while Unicode data was already lost earlier. Therefore, inspect bytes, code points, and rendered output together.

## 9. Diagnosing with Hex Bytes and Unicode Code Points

When an error occurs, record bytes before decoding. For small files:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public class InspectBytes {
    public static void main(String[] args) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        int length = Math.min(bytes.length, 32);

        System.out.println("length=" + bytes.length);
        System.out.println("prefix="
                + HexFormat.ofDelimiter(" ").formatHex(bytes, 0, length));
    }
}
~~~

Run command:

~~~shell
javac --release 18 -d out InspectBytes.java
java -cp out InspectBytes sample.txt
~~~

Printing only a 32-byte prefix reveals any BOM and inspects the beginning of the file. For sensitive data, do not log all bytes; log only what is necessary or appropriate hashes/offsets.

### 9.1. Printing String Code Points

~~~java
public class InspectCodePoints {
    public static void main(String[] args) {
        String value = args[0];

        value.codePoints().forEach(codePoint ->
                System.out.printf("U+%04X%n", codePoint));
    }
}
~~~

For example, the string `café` has code points:

~~~text
U+0063
U+0061
U+0066
U+00E9
~~~

The mojibake `cafÃ©` has different code points:

~~~text
U+0063
U+0061
U+0066
U+00C3
U+00A9
~~~

If the terminal cannot render the letters, the code point list still reveals the exact string content the JVM holds. Code points do not replace original bytes; they show the post-decode result.

### 9.2. Quick Comparison Table

| Desired content | UTF-8 bytes | Result when decoded properly | Result when decoded wrongly |
|---|---|---|---|
| `café` | `63 61 66 C3 A9` | `café` | `cafÃ©` when read as ISO-8859-1 |
| `Hi` with UTF-8 BOM | `EF BB BF 48 69` | `U+FEFF` then `Hi` if BOM is kept | `ï»¿Hi` if BOM is read as ISO-8859-1 |
| Malformed bytes | `C3 28` | Strict decoder throws error | `�(` when using replacement API |
| Real U+FFFD character | `EF BF BD` | `�` | Still `�` when decoded properly as UTF-8 |

This table shows why looking solely at a displayed string is insufficient to deduce the source bytes.

## 10. Workflow for Handling a UTF-8 File with a BOM or Malformed Bytes

For a file specified as UTF-8 that may contain an optional BOM, the workflow should be:

1. Read a byte prefix or keep the original bytes intact.
2. Check for `EF BB BF` at offset 0.
3. If the format permits a UTF-8 BOM, skip exactly those three signature bytes.
4. Decode the remainder as UTF-8 with `CodingErrorAction.REPORT`.
5. If `MalformedInputException` occurs, log the relevant position/bytes and reject or route to an error workflow.
6. If decoding succeeds yet U+FFFD appears, determine whether it is real content or bytes replaced in an earlier step.
7. Verify code points/contents against a fixture or schema.
8. When writing back, use explicit `StandardCharsets.UTF_8` per format.
9. Do not overwrite the original file before confirming accurate recovery.

Example of strictly reading a UTF-8 file while permitting a BOM:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadUtf8FileStrict {
    public static void main(String[] args) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        int offset = bytes.length >= 3
                && (bytes[0] & 0xFF) == 0xEF
                && (bytes[1] & 0xFF) == 0xBB
                && (bytes[2] & 0xFF) == 0xBF
                ? 3 : 0;

        String text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(
                        bytes, offset, bytes.length - offset).slice())
                .toString();

        System.out.println(text);
    }
}
~~~

This example suits small files. For large files, use streams/channels and incremental decoding; there is no need to load the entire dataset onto the heap.

## 11. Preventing Mojibake in Applications

### 11.1. Decode Only at Boundaries

When bytes enter the application, identify the charset per protocol/format and decode exactly once. Afterward, process data internally as `String`/Unicode. When sending or saving externally, encode in the charset required by the target.

Do not convert back and forth between bytes and Strings arbitrarily using the default charset.

### 11.2. Specify Explicit Charsets for Data Formats

Example reading/writing UTF-8:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("message.txt");
Files.writeString(file, "Xin chào", StandardCharsets.UTF_8);
String text = Files.readString(file, StandardCharsets.UTF_8);
~~~

JEP 400 makes UTF-8 the default charset on JDK 18+ in default configuration. Even so, specifying the charset explicitly remains important because:

- File/protocol contracts are visible right in the code.
- Code does not depend on the default charset or compatibility options.
- Readers know the exact encoding required.
- Tests can verify stable byte output.

### 11.3. Validate Metadata at Every Boundary

Depending on the data type, the charset may be specified by:

- HTTP `Content-Type` `charset` parameter.
- File specification or import file metadata.
- Database connection/driver configuration.
- Protocol/message schema.
- Integration system API contract.

Do not trust a charset from untrusted metadata without validation. If metadata conflicts with a BOM or format specification, raise an error or apply a designed precedence rule; do not guess randomly.

### 11.4. Do Not Fix Mojibake with Global String Replacements

Avoid fixes such as:

- Replacing all `Ã` with `á`.
- Deleting every `Â`.
- Replacing `�` with an empty string.
- Re-encoding the garbled string as UTF-8 hoping characters recover themselves.

These operations can destroy valid text. If the original bytes remain and you know the exact wrong charset used, you can reconstruct the text by reversing the exact decode/encode chain. If data was already replaced with `?` or bytes were lost, recovery may be impossible.

## 12. Practice Exercises

### Exercise 1 — Detecting a UTF-8 BOM

Create a file containing `EF BB BF 48 69`. Read it with `new String(bytes, UTF_8)` and print the first code point.

**Passing criteria:** Identify U+FEFF and explain why it remains in the String.

### Exercise 2 — Stripping a BOM per File Policy

Use `Utf8BomReader` on files with and without a BOM.

**Passing criteria:** Strip the prefix only at stream start when permitted by the format; decoded text matches afterward.

### Exercise 3 — Distinguishing Malformed Input from Real U+FFFD

Decode bytes `C3 28` using the `String` constructor and using a `REPORT` decoder. Then decode bytes `EF BF BD` using a `REPORT` decoder.

**Passing criteria:** Explain why the first case is a byte error while the second is a valid encoding of U+FFFD.

### Exercise 4 — Reproducing Mojibake

Encode `café` in UTF-8, then decode those same bytes as ISO-8859-1.

**Passing criteria:** Recognize `cafÃ©`, inspect hex bytes and code points to pinpoint the error at the decode step.

### Exercise 5 — Distinguishing `?` and `�`

Encode `café` in US-ASCII and print hex bytes. Compare against a string containing U+FFFD encoded in UTF-8.

**Passing criteria:** Distinguish U+003F from U+FFFD and explain that data may be lost beyond recovery by merely changing charsets.

### Exercise 6 — Writing a Diagnostic Report

Pick a text file that renders wrongly. Record the byte prefix, BOM, specification charset, strict decode result, notable code points, and suspected conversion step.

**Passing criteria:** Present conclusions backed by byte/code-point evidence, not merely screenshots of text.

## 13. Encoding Bug Investigation Checklist

- [ ] Preserve the original bytes before decoding or editing the file.
- [ ] Identify the encoding per file/protocol contract.
- [ ] Check for a BOM at stream start using hex bytes.
- [ ] Do not assume UTF-8 merely because a file lacks a BOM.
- [ ] Distinguish real U+FFFD from replacement characters inserted by a decoder.
- [ ] Distinguish ASCII `?` (U+003F) from U+FFFD.
- [ ] Use a `REPORT` decoder when malformed/unmappable input must be detected.
- [ ] Verify charsets for both encode and decode steps.
- [ ] Check HTTP/file/database metadata at boundaries.
- [ ] Print code points when terminals/fonts may render wrongly.
- [ ] Do not strip all U+FEFF or globally replace `Ã`/`�`.
- [ ] Modify data only after identifying the exact faulty conversion chain.

## 14. Official Documentation

1. [The Unicode Standard — Byte Order Mark](https://www.unicode.org/faq/utf_bom.html): BOM meaning and usage in Unicode.
2. [Charset — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): charsets, encoders, decoders, and standard charsets.
3. [StandardCharsets — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): charsets Java is required to support.
4. [CharsetDecoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed input, unmappable input, and CodingErrorAction.
5. [CodingErrorAction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CodingErrorAction.html): REPORT, REPLACE, and IGNORE.
6. [String — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): byte/charset conversion behavior of constructors and `getBytes`.
7. [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): reading/writing strings with explicit charsets and malformed input errors.
8. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): UTF-8 default charset since JDK 18 and compatibility notes.

**Expected outcome:** Be able to inspect hex bytes, BOMs, U+FFFD, and mojibake clues to isolate bugs; distinguish decode errors from encode errors; use strict decoders when integrity is needed; and strip BOMs or recover text only according to the format's contract. UTF-8 by default since JDK 18 reduces environment discrepancies, yet does not replace specifying charsets at each data boundary.
