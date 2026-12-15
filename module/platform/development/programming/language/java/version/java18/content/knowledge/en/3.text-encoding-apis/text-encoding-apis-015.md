# `CharsetDecoder` and `CodingErrorAction.REPORT`: Detecting Invalid Bytes Instead of Silently Replacing Them

## 1. Why Is Strict Decoding Needed?

When reading text data, a program receives a sequence of bytes and uses a charset to convert them into Java characters. If bytes are invalid for the selected charset, the application must explicitly decide what to do: report an error, substitute a replacement character, or ignore the corrupted portion.

Convenience APIs may prioritize continuing execution. For example, the `String(byte[], Charset)` constructor replaces invalid byte sequences with the charset's replacement string. This lets the program keep running, but loses original information. For identifiers, configuration, transactions, digitally signed content, or records requiring integrity, silent replacement can have severe consequences.

`CharsetDecoder` allows controlling decoding behavior. With `CodingErrorAction.REPORT`, the decoder reports an error upon encountering malformed input or unmappable input. For UTF-8, structurally invalid bytes are generally classified as malformed input.

This lesson focuses on using a strict decoder, distinguishing data errors from charset errors, and deciding how to handle them properly in modern Java applications.

## 2. The Decoder and Types of Errors

### 2.1. What Does `CharsetDecoder` Do?

`CharsetDecoder` converts a `ByteBuffer` into a `CharBuffer` according to the rules of a `Charset`.

````java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder();

ByteBuffer input = ByteBuffer.wrap(
        new byte[] { 0x43, (byte) 0xC3, (byte) 0xA0 });

String text = decoder.decode(input).toString();
System.out.println(text); // Cà
````

In this example, the bytes `43 C3 A0` are the UTF-8 encoding of `"Cà"`. The decoder reads the bytes and produces UTF-16 characters inside `String`.

A newly created decoder from `Charset.newDecoder()` defaults to `REPORT` for both malformed input and unmappable characters. When data integrity is required, configuring these actions explicitly is still recommended to make the program's intent clear.

### 2.2. Malformed Input

Malformed input is input data that does not form a valid byte sequence under the charset. For UTF-8, examples include:

- A multi-byte leading byte missing continuation bytes.
- A continuation byte appearing without a valid leading byte.
- Overlong encodings, using more bytes than specified to represent the same code point.
- Byte sequences attempting to encode surrogate code points.
- Byte sequences representing code points beyond the Unicode limit.

For example, the bytes `C3 28` are not a valid UTF-8 sequence: `C3` requires a valid continuation byte, whereas `28` is the ASCII character `(`.

````text
Valid:   43 C3 A0 20 63 61
Invalid: 43 C3 28 20 63 61
````

With `REPORT`, the decoder does not insert `U+FFFD` to hide the error. It reports the error via `CoderResult` or throws `MalformedInputException` when using the convenience decoding API.

### 2.3. Unmappable Character

An unmappable character is character data that cannot be represented by the target charset. This concept is more commonly encountered in the encoding direction with `CharsetEncoder`.

For example, ASCII cannot represent Vietnamese characters:

````java
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    encoder.encode(CharBuffer.wrap("Tiếng Việt"));
} catch (UnmappableCharacterException ex) {
    System.out.println("Target charset cannot represent the characters.");
}
````

On the decoding side, `CharsetDecoder` also has configurations for both malformed input and unmappable input. For UTF-8, structurally invalid bytes are usually malformed input; do not mistakenly classify every decode error as unmappable.

## 3. The Three `CodingErrorAction` Policies

Java provides three error-handling actions in decoders and encoders:

| Action | Meaning | When to Use |
| --- | --- | --- |
| `REPORT` | Reports an error on malformed or unmappable data | Data integrity is required; exact errors must be identified |
| `REPLACE` | Replaces invalid data with the replacement value | Partial information loss is acceptable and a clear replacement policy exists |
| `IGNORE` | Drops invalid data | Use only when the format explicitly allows ignoring it |

Example setting both actions:

````java
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
````

`onMalformedInput` specifies behavior when input bytes are invalid. `onUnmappableCharacter` specifies behavior when data cannot be mapped in the charset. Both methods return the decoder itself so configurations can be chained.

### 3.1. Why Is `REPORT` Suited to Critical Data?

Suppose a file contains customer codes or transaction records. If bad bytes are replaced with `U+FFFD`, the program can still construct strings and proceed to store data. The outcome might produce an identifier different from the original data or alter signed content.

With `REPORT`, the application stops at the point of failure and can log the source file along with the byte offset, reject the record, request retransmission, quarantine the file, or preserve the original file for investigation.

Not every application needs to halt all processing. Errors can be isolated per record if the format allows safe framing and recovery.

### 3.2. When to Consider `REPLACE` or `IGNORE`?

`REPLACE` can suit corrupted-log viewers, where displaying the readable portion is desired. However, it should be clearly documented that corrupted content has been replaced.

`IGNORE` strips invalid data from the output. This can cause two distinct strings to become identical, break CSV/JSON structure, or lose content. Use it only when the format or processing policy explicitly permits dropping that exact kind of data. Never use `IGNORE` just to avoid exceptions.

## 4. Difference Between Convenience `String` and Strict `CharsetDecoder`

Not every byte-decoding API reports errors by default. The `String(byte[], Charset)` constructor is designed for convenience and replaces invalid byte sequences with the charset's replacement string.

````java
import java.nio.charset.StandardCharsets;

byte[] malformed = {
        (byte) 0xC3, // UTF-8 leading byte, but next byte is invalid
        (byte) 0x28  // '(' is not a valid continuation byte
};

String tolerant = new String(malformed, StandardCharsets.UTF_8);
System.out.println(tolerant);
System.out.println(tolerant.codePoints()
        .mapToObj(Integer::toHexString)
        .toList());
````

The resulting string contains the replacement character `U+FFFD` for the invalid byte portion, followed by `(`. After replacement, the program can no longer tell where the original bytes failed unless the raw byte array was retained.

To reject invalid bytes, use a decoder:

````java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

byte[] malformed = { (byte) 0xC3, (byte) 0x28 };

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    String text = decoder.decode(ByteBuffer.wrap(malformed)).toString();
    System.out.println(text);
} catch (CharacterCodingException ex) {
    System.err.println("Invalid UTF-8 data: " + ex);
}
````

`CharsetDecoder.decode(ByteBuffer)` processes the entire input as complete final data and throws `CharacterCodingException` when a decoder configured with `REPORT` encounters an error. For malformed UTF-8, the specific exception is typically `MalformedInputException`.

**Do not discard the original byte array when data is critical.** A string already containing replacement characters cannot recover the original corrupted bytes.

## 5. UTF-8 Byte Cases to Include in Tests

| Bytes | Status | Reason |
| --- | --- | --- |
| `43 C3 A0` | Valid | `Cà` |
| `C3 28` | Invalid | Invalid continuation byte |
| `E2 82` at end of input | Invalid at end of input | 3-byte sequence missing final byte |
| Standalone `80` | Invalid | Continuation byte without leading byte |
| `C0 AF` | Invalid | Overlong encoding |
| `ED A0 80` | Invalid | Attempt to encode surrogate |
| `F4 90 80 80` | Invalid | Code point exceeds Unicode limit |

A standard UTF-8 decoder rejects these invalid encoding forms. Do not write your own UTF-8 validator by inspecting leading bits; use Java's charset decoder to adhere to Unicode rules.

### 5.1. Missing Bytes Can Only Be Concluded When Input Ends

When reading from a stream, a leading byte may appear at the end of the current buffer while continuation bytes arrive in the next buffer. Therefore, a streaming decoder must not immediately treat every incomplete sequence at the end of a buffer as an error.

With the incremental API `decode(input, output, endOfInput)`:

- `endOfInput=false`: the decoder can leave incomplete bytes unconsumed to wait for the next buffer.
- `endOfInput=true`: the decoder knows no more bytes will arrive; a truncated byte sequence becomes malformed input.

Only signal end-of-input when EOF or the end of the payload has truly been reached.

## 6. Using `CharsetDecoder` with `REPORT` for a Byte Array

The following complete example performs strict UTF-8 decoding:

````java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class StrictUtf8Decode {
    static String decode(byte[] bytes)
            throws CharacterCodingException {

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    }

    public static void main(String[] args) throws Exception {
        byte[] valid = { 0x43, (byte) 0xC3, (byte) 0xA0 };
        System.out.println(decode(valid)); // Cà

        byte[] invalid = { (byte) 0xC3, 0x28 };

        try {
            System.out.println(decode(invalid));
        } catch (CharacterCodingException ex) {
            System.err.println("Rejected invalid bytes: "
                    + ex.getClass().getSimpleName());
        }
    }
}
````

Create a fresh decoder for each independent decoding task. `CharsetDecoder` is stateful and is not designed for concurrent use across threads. The convenience API `decode(ByteBuffer)` resets the decoder before executing, though creating a new decoder per independent task is usually clearer.

## 7. Locating Invalid Bytes Using `CoderResult`

If you only need to know whether input is valid, `decode(ByteBuffer)` and exceptions suffice. When you need to log the byte offset of invalid bytes, use the incremental API `decode(ByteBuffer, CharBuffer, boolean)` to inspect `CoderResult`.

When the decoder returns an error result, the input buffer's position points to the first unconsumed byte of the offending sequence. For UTF-8, that is the start offset of the malformed byte sequence.

````java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

byte[] bytes = {
        0x41, 0x42, (byte) 0xC3, 0x28, 0x43
};

ByteBuffer input = ByteBuffer.wrap(bytes);
// UTF-8 produces at most one UTF-16 code unit per byte.
CharBuffer output = CharBuffer.allocate(bytes.length);

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

CoderResult result = decoder.decode(input, output, true);

if (result.isError()) {
    int byteOffset = input.position();
    System.out.println("Malformed input at byte offset " + byteOffset);
    try {
        result.throwException();
    } catch (CharacterCodingException ex) {
        throw new IllegalArgumentException("Invalid UTF-8", ex);
    }
}

if (result.isOverflow()) {
    throw new IllegalStateException("Output buffer is not large enough");
}

CoderResult flushResult = decoder.flush(output);
if (flushResult.isError()) {
    try {
        flushResult.throwException();
    } catch (CharacterCodingException ex) {
        throw new IllegalArgumentException("UTF-8 decoder flush failed", ex);
    }
}

output.flip();
String text = output.toString();
````

In this example, bytes `41 42` (`AB`) are valid; the invalid bytes begin at offset `2` with `C3 28`. `input.position()` indicates the first byte of the unconsumed invalid sequence.

`CoderResult` has three common states:

- `UNDERFLOW`: the input buffer has been processed as far as possible; if `endOfInput=false`, incomplete bytes may remain unconsumed.
- `OVERFLOW`: the output buffer lacks space; drain the output and continue decoding.
- `isError()`: the decoder encountered malformed or unmappable input per its configuration.

The snippet above allocates an output buffer equal in size to the input byte count, which is sufficient for UTF-8 because the number of generated UTF-16 code units never exceeds the number of input bytes. For other charsets, size the buffer using `maxCharsPerByte()` or use an overflow-handling loop.

## 8. Reading Large Files with `InputStreamReader` and a Strict Decoder

You do not need to load the entire file into a `byte[]` to use `REPORT`. The `InputStreamReader(InputStream, CharsetDecoder)` constructor accepts a configured decoder, allowing buffered sequential reading.

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("import.txt");

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new BufferedReader(
        new InputStreamReader(Files.newInputStream(file), decoder))) {

    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
} catch (java.nio.charset.MalformedInputException ex) {
    System.err.println("File contains invalid UTF-8 bytes: " + ex);
}
````

The example assumes the application has a `process(String)` method. When the decoder hits invalid bytes, reading throws an exception instead of inserting replacement characters. `BufferedReader` may already have returned earlier valid lines before encountering the error; therefore, do not commit final results to the destination system before the entire file is validated if business rules require atomicity.

### 8.1. Writing Results to a Temporary File Before Committing

A safe import workflow typically:

1. Reads and decodes using a `REPORT` decoder.
2. Writes results to a temporary file or uncommitted transaction.
3. If the entire input is valid, flushes and closes resources.
4. Verifies the output.
5. Performs the move/commit to the primary destination.
6. If a decode error occurs, discards the temporary file or rolls back the transaction, keeping the source file for investigation.

`REPORT` protects the decoding boundary; it does not automatically roll back side effects the application already performed before the error occurred.

## 9. `REPORT` Does Not Prove the Source Charset Is Correct

This is an important limitation. If all bytes are valid UTF-8, a `REPORT` decoder will accept them. However, that does not prove the file creator actually intended UTF-8.

For example, a file containing only ASCII is valid in UTF-8 and many other charsets. The decoder cannot infer the creator's intent from bytes alone.

Some legacy byte sequences can also coincidentally be valid UTF-8 while yielding different text than decoding with the source charset. Therefore:

- `REPORT` checks whether bytes are valid under the chosen charset.
- The file contract or metadata specifies which source charset to use.
- Business validation confirms whether the decoded content makes sense.

Do not use `REPORT` as a charset auto-detection tool. It is an error-detection policy applied after selecting a charset.

## 10. `CharsetEncoder` Also Needs a Strict Policy

When encoding a `String` to bytes, errors can occur if the string contains invalid surrogates or if the target charset cannot represent a character.

For example, ASCII cannot represent Vietnamese characters. Use an encoder with `REPORT`:

````java
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var encoded = encoder.encode(CharBuffer.wrap("Tiếng Việt"));

byte[] bytes = new byte[encoded.remaining()];
encoded.get(bytes);
````

This snippet throws `UnmappableCharacterException` when the encoder encounters characters unrepresentable in ASCII. With UTF-8, every valid Unicode scalar value is representable; however, a Java `String` can still contain unpaired surrogates, and a strict UTF-8 encoder will report malformed input.

## 11. When to Use `REPORT`, `REPLACE`, or `IGNORE`?

| Scenario | Suitable Policy | Reason |
| --- | --- | --- |
| Importing customer, transaction, or identifier data | `REPORT` | Silent byte loss or alteration is unacceptable |
| Reading configuration or signed data | `REPORT` | Must verify whether input complies with the contract |
| Viewing corrupted logs for investigation | Possibly `REPLACE` | Need to display readable parts while noting corrupted data |
| Text filter with an explicit character-stripping policy | Possibly `IGNORE` | Only when the format allows skipping |
| Converting legacy files to UTF-8 | Usually `REPORT` | Avoid generating new files from data with replaced or dropped content |

No single policy fits every application. Choose based on the business impact of data loss. For critical data, start with `REPORT` and only switch to `REPLACE` or `IGNORE` when product requirements explicitly specify how to handle it.

## 12. Testing a Strict Decoder

A test suite should include valid data, malformed errors, and end-of-input mid-sequence cases.

````java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class StrictUtf8DecoderTest {
    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    static void expectInvalid(byte[] bytes) {
        try {
            decodeUtf8Strict(bytes);
            throw new AssertionError("Expected malformed UTF-8");
        } catch (java.nio.charset.MalformedInputException expected) {
            // This is the expected outcome.
        } catch (CharacterCodingException other) {
            throw new AssertionError("Unexpected coding error", other);
        }
    }

    public static void main(String[] args) throws Exception {
        String valid = decodeUtf8Strict(new byte[] {
                0x43, (byte) 0xC3, (byte) 0xA0
        });
        if (!"Cà".equals(valid)) {
            throw new AssertionError(valid);
        }

        expectInvalid(new byte[] { (byte) 0xC3, 0x28 });
        expectInvalid(new byte[] { (byte) 0xE2, (byte) 0x82 });
        expectInvalid(new byte[] { (byte) 0x80 });
        expectInvalid(new byte[] {
                (byte) 0xC0, (byte) 0xAF
        });
        System.out.println("Strict UTF-8 tests passed");
    }
}
````

Cases to include in the test suite:

- Valid UTF-8 ASCII.
- Accented Vietnamese.
- Emojis and non-BMP characters.
- Invalid continuation bytes.
- Leading byte truncated at end of input.
- Standalone continuation bytes.
- Overlong encodings and surrogate encodings.
- UTF-8 BOM if permitted by the format.

A UTF-8 BOM `EF BB BF` is a valid byte sequence that decodes to `U+FEFF` at the start of text. `REPORT` does not strip a BOM automatically; if the format requires removing the BOM, handle it separately after decoding.

## 13. Self-Check Exercises

**Exercise 1.** When a UTF-8 decoder encounters bytes `C3 28`, what happens if `onMalformedInput(REPORT)` is set?

*Answer:* The decoder reports malformed input. It does not substitute `U+FFFD` for the bad bytes and does not continue as if the data were valid.

**Exercise 2.** Why can `new String(bytes, StandardCharsets.UTF_8)` hide byte errors?

*Answer:* The convenience constructor replaces invalid byte sequences with the charset's replacement string. To reject corrupted data, use `CharsetDecoder` with `REPORT`.

**Exercise 3.** Does `REPORT` prove the file was actually created in UTF-8?

*Answer:* No. It only proves the bytes are valid according to UTF-8. The source charset must be determined from the data contract or metadata.

**Exercise 4.** When decoding with buffers, why is a leading byte at the end of a buffer not necessarily an error?

*Answer:* Continuation bytes may reside in the next buffer. A sequence is only concluded to be truncated when the decoder is called with `endOfInput=true` and no more bytes remain.

**Exercise 5.** When a streaming decoder detects an error after processing several valid lines, what should the application do if the import must be atomic?

*Answer:* Write results to a temporary file or uncommitted transaction. Only commit once the entire input decodes and validates successfully; on error, roll back and keep the source file.

## 14. Takeaways

`CharsetDecoder` lets you control how Java handles invalid bytes. With `CodingErrorAction.REPORT`, the decoder reports malformed input or unmappable input instead of silently replacing or ignoring them. `REPLACE` and `IGNORE` should only be used when the data policy permits information loss.

Use a `REPORT` decoder at critical data-ingestion boundaries, retain source bytes when investigation is needed, handle `MalformedInputException`, and manage side effects when streaming. However, `REPORT` only verifies that bytes are valid under the selected charset; it does not auto-detect the source charset. The data contract remains the basis for choosing UTF-8 or the exact legacy charset.

### Official References

- [Oracle Java SE 27 — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle Java SE 27 — CodingErrorAction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CodingErrorAction.html).
- [Oracle Java SE 27 — CoderResult](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CoderResult.html).
- [Oracle Java SE 27 — CharsetEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetEncoder.html).
- [Oracle Java SE 27 — String constructors and getBytes](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html).
- [Unicode — The Unicode Standard, UTF-8](https://www.unicode.org/versions/latest/core-spec/chapter-3/).
