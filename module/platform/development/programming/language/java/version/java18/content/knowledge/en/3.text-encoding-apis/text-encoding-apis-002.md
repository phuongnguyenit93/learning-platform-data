# String.getBytes(Charset) and new String(byte[], Charset): Explicitly Defining Both Conversion Directions

## 1. The Problem: Text Crossing the Byte Boundary

In Java, `String` stores text as a sequence of Unicode characters, while `byte[]` stores bytes that carry no inherent information about how to interpret them as text. When sending data over HTTP, a message queue, a socket, or saving to a file, the program must agree on the **charset** in both directions:

````text
String in Java
    │
    ├── text.getBytes(charset) ── encode ──► byte[] on the wire / disk
    │
    └── new String(bytes, charset) ◄── decode ── byte[] from the wire / disk
````

This topic belongs to the **Text APIs** group of the Java 18 module. Since Java 18, JEP 400 makes UTF-8 the default charset in standard JVM configurations, yet data contracts between systems still need to be stated explicitly. The two overloads taking `Charset` are the direct way to express that contract in source code, and remain useful on modern JDK versions.

After this lesson, you should be able to:

- Understand accurately what `String.getBytes(Charset)` and `new String(byte[], Charset)` process and return.
- Choose a charset according to the protocol or format specification; encode and decode consistently at both ends.
- Inspect resulting bytes, identify errors caused by decoding with the wrong charset, and detect invalid data.
- Recognize the limitations of the convenience overloads and switch to `CharsetEncoder`/`CharsetDecoder` when strict error detection is required.

## 2. Contracts of the Two APIs

### 2.1. Encoding Direction: `String.getBytes(Charset)`

````java
import java.nio.charset.StandardCharsets;

String text = "Tiếng Việt";
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
````

- **Input:** `Charset` specifying how to convert the `String` content into bytes.
- **Output:** a new `byte[]` containing the encoded bytes.
- **Determinism:** given the same `String` content and the same charset, the result produces the same byte sequence, independent of `Charset.defaultCharset()`.
- **Important limitation:** this overload **replaces** malformed UTF-16 input or characters unrepresentable in the target charset with the charset's default replacement byte sequence; it does not automatically throw an error in those situations.

### 2.2. Decoding Direction: `new String(byte[], Charset)`

````java
import java.nio.charset.StandardCharsets;

byte[] payload = {(byte) 0x63, (byte) 0x61, (byte) 0x66,
                  (byte) 0xC3, (byte) 0xA9};
String decoded = new String(payload, StandardCharsets.UTF_8); // café
````

- **Input:** the bytes and a `Charset` to interpret them into characters.
- **Output:** a new `String` object; the method does not attach the charset to the `String` for later reuse.
- **Determinism:** the decoding result does not depend on the JVM's default charset.
- **Important limitation:** bytes that are invalid or unmappable in the chosen charset are **replaced** with the charset's default replacement string; this overload should not be used to strictly validate bytes.

| Direction | Explicit-Charset API | Default-Charset Overload | Question to Answer |
| --- | --- | --- | --- |
| `String → byte[]` | `text.getBytes(charset)` | `text.getBytes()` | Which charset does the receiver expect the bytes in? |
| `byte[] → String` | `new String(bytes, charset)` | `new String(bytes)` | Which charset did the sender encode the bytes with? |
| A slice of bytes | `new String(bytes, off, len, charset)` | `new String(bytes, off, len)` | Does this byte slice align with character boundaries in that charset? |

**Core point:** `Charset` describes conversion rules, not an auto-detecting encoding filter. Both sides must know the charset from a contract, metadata, or data format.

## 3. Choosing a `Charset` Instead of Letting the Program Guess

Java provides standard charset constants in `java.nio.charset.StandardCharsets`:

| Constant | Meaning | When to Use? |
| --- | --- | --- |
| `UTF_8` | UTF-8, variable-length Unicode encoding | Protocol/file specifies UTF-8; common choice for new text data. |
| `US_ASCII` | 7-bit ASCII | Format is strictly restricted to ASCII. |
| `ISO_8859_1` | Each character in ISO-8859-1 maps to a single byte | Compatibility with data *explicitly specified* as ISO-8859-1. |
| `UTF_16LE` / `UTF_16BE` | UTF-16 with little-endian / big-endian byte order | Format explicitly specifies this byte order. |
| `UTF_16` | UTF-16 charset following BOM/byte-order rules of the charset | When an external format requires exact UTF-16 rules, rather than substituting UTF-16LE/BE. |

For standard charsets, prefer `StandardCharsets.UTF_8` (a `Charset` object) over a string name like `"UTF-8"`. Overloads accepting charset names also exist, but using strongly typed constants avoids typos and eliminates the need to handle checked exceptions for unsupported charset names.

If an external system sends a charset name via metadata, you can convert the name to a `Charset` using `Charset.forName(name)`, but you must validate allowed values and handle `IllegalCharsetNameException`/`UnsupportedCharsetException` per system requirements.

**Do not default to UTF-8 when the contract says otherwise.** For example, if a payload has byte `E9` representing `é` in ISO-8859-1, you must use `StandardCharsets.ISO_8859_1` to decode it correctly.

## 4. Complete Example: One Charset for Both Directions

Run the following program on Java 18 or a newer JDK:

````java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;

public class ExplicitCharsetDemo {
    public static void main(String[] args) {
        Charset wireCharset = StandardCharsets.UTF_8;
        String original = "café";

        byte[] payload = original.getBytes(wireCharset);
        String restored = new String(payload, wireCharset);

        System.out.println("Bytes (hex): " + HexFormat.of().formatHex(payload));
        System.out.println("Restored: " + restored);

        byte[] expected = {
                (byte) 0x63, (byte) 0x61, (byte) 0x66,
                (byte) 0xC3, (byte) 0xA9
        };
        if (!Arrays.equals(payload, expected) || !original.equals(restored)) {
            throw new AssertionError("Does not match UTF-8 contract");
        }

        // Same UTF-8 bytes, but using the wrong charset on the receiving side:
        System.out.println("Wrong decode: "
                + new String(payload, StandardCharsets.ISO_8859_1));
    }
}
````

Main output:

````text
Bytes (hex): 636166c3a9
Restored: café
Wrong decode: cafÃ©
````

Explanation:

1. `c`, `a`, `f` have bytes `63`, `61`, `66` respectively in UTF-8.
2. `é` has Unicode code point `U+00E9`, which is encoded in UTF-8 as `C3 A9`.
3. When decoding as UTF-8, `C3 A9` is combined into `é`.
4. When decoding as ISO-8859-1, `C3` and `A9` are treated as two separate characters, producing `Ã©`.

With broader Unicode content, such as `"Tiếng Việt 😀"`, UTF-8 uses multiple bytes for some characters; therefore, **do not take `text.length()` as the byte count**. `String.length()` counts UTF-16 code units, while `payload.length` counts the actual encoded bytes.

## 5. Both Ends of a System Must Share the Same Data Contract

Suppose producer and consumer agree that text payloads use UTF-8:

````java
import java.nio.charset.StandardCharsets;

// Producer
String message = "Đơn hàng: Ứng dụng Java";
byte[] outgoingPayload = message.getBytes(StandardCharsets.UTF_8);

// Consumer (outgoingPayload arrives from network, queue, or storage)
String incomingMessage =
        new String(outgoingPayload, StandardCharsets.UTF_8);
````

Calling `getBytes(StandardCharsets.UTF_8)` and `new String(bytes, StandardCharsets.UTF_8)` explicitly documents **the byte format on the wire**. In a multi-layered application, define the charset from the contract at the serialization/deserialization boundary rather than letting each layer choose on its own.

Note that restoring the right `String` **does not mean** the protocol has been followed. If both ends accidentally use ISO-8859-1, some content will still round-trip between those two ends, yet the emitted byte sequence may violate a UTF-8 protocol requirement. Integration tests need to verify both **properly formatted sample bytes** and **the decoded text**.

### Example of Legacy Data Using a Non-UTF-8 Charset

````java
import java.nio.charset.StandardCharsets;

byte[] latin1Payload = {
        (byte) 0x63, (byte) 0x61, (byte) 0x66, (byte) 0xE9
};

String latin1Text =
        new String(latin1Payload, StandardCharsets.ISO_8859_1);
System.out.println(latin1Text); // café

// Convert data after decoding correctly to the new UTF-8 contract:
byte[] utf8Payload = latin1Text.getBytes(StandardCharsets.UTF_8);
````

This is **transcoding** via `String`: decode the bytes using the source charset, then encode the text into bytes using the target charset. You cannot transcode safely simply by renaming a `Charset` or taking legacy bytes and declaring them to already be UTF-8.

## 6. Handling Malformed Bytes and Unrepresentable Characters

The two overloads taking `Charset` are convenient for trusted data streams, but per the API contract, they use **replacement** when encountering invalid data. This avoids immediate errors in some display scenarios, but it can lose information when persisting or syncing data.

### 6.1. Decoding Invalid UTF-8 Bytes

````java
import java.nio.charset.StandardCharsets;

byte[] brokenUtf8 = {(byte) 0xE9}; // Standalone E9 does not form valid UTF-8.
String text = new String(brokenUtf8, StandardCharsets.UTF_8);
System.out.println(text.equals("\uFFFD")); // true: replacement character U+FFFD
````

`new String(byte[], Charset)` does not throw an error to notify the caller that the input bytes are corrupted. Re-encoding the replacement character as UTF-8 produces different data, and it is **impossible to recover** the original bytes solely from the replaced `String`.

### 6.2. Encoding Characters Beyond a Charset's Capability

````java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

byte[] ascii = "café".getBytes(StandardCharsets.US_ASCII);
System.out.println(HexFormat.of().formatHex(ascii)); // 6361663f
````

Byte `3F` is the question mark `?` replacing `é`, which US-ASCII cannot represent. Even when a charset is specified explicitly, choosing the **wrong charset for the data's needs** can still cause content loss.

### 6.3. When You Need to Reject Invalid Data: Strict Decoder/Encoder

If the contract requires strictly valid UTF-8, use `CharsetDecoder` to turn errors into exceptions:

````java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String strictDecodeUtf8(byte[] payload)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(payload))
            .toString();
}
````

`strictDecodeUtf8(new byte[] {(byte) 0xE9})` throws `MalformedInputException` (a `CharacterCodingException`). The application can reject the message, notify the partner, or inspect the data source again.

Similarly, `CharsetEncoder` can catch errors for unrepresentable characters:

````java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static void validateAsciiEncoding(String text)
        throws CharacterCodingException {
    StandardCharsets.US_ASCII.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text));
}
````

Calling `validateAsciiEncoding("café")` will throw `UnmappableCharacterException`, instead of silently replacing `é` with `?`. `getBytes(Charset)` can also replace **unpaired UTF-16 surrogates** in a `String`; when input data must be validated strictly, `CharsetEncoder` with `REPORT` is the corresponding solution on the encoding side.

**Selection criteria:** for logs or display text, replacement characters may be acceptable; for data that must be preserved verbatim—such as reconciled imports, identifiers, or signatures—report errors explicitly so data is not lost.

## 7. Applying at Real I/O Boundaries

If bytes come from a file, stream, or socket, specify the charset right at the I/O layer:

````java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

// Assume input and output are streams already created by the connection layer.
InputStreamReader reader =
        new InputStreamReader(input, StandardCharsets.UTF_8);
OutputStreamWriter writer =
        new OutputStreamWriter(output, StandardCharsets.UTF_8);
````

Or when you have a `Path`:

````java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

Path path = Path.of("message.txt");
Files.writeString(path, "Xin chào", StandardCharsets.UTF_8);
String restored = Files.readString(path, StandardCharsets.UTF_8);
````

The `Files.readString(Path)` and `Files.writeString(Path, CharSequence)` overloads already **define UTF-8 in their API contract**, so not all no-charset overloads should be equated with `Charset.defaultCharset()`. Specify the charset explicitly when it clarifies the format contract or when handling a different format.

### Do Not Arbitrarily Split Multi-Byte Characters

UTF-8 can use 2–4 bytes for a Unicode code point. If data arrives from a socket in arbitrary byte chunks, a character may start in one chunk and end in the next. **Do not** decode each chunk with `new String(chunk, UTF_8)` and concatenate the `String`s: the sequence cut off mid-character may be replaced.

Use `InputStreamReader` with an explicit charset, or `CharsetDecoder` in incremental processing mode to preserve state across chunks. If using `new String(bytes, offset, length, charset)`, ensure the byte slice is cut along valid boundaries of the format.

### Charset Does Not Auto-Detect BOM or Normalize Unicode

- `new String(bytes, UTF_8)` **is not a charset detector**. If a payload contains a UTF-8 BOM (`EF BB BF`), those bytes are decoded as `U+FEFF`; whether to accept or strip the BOM depends on the file/protocol contract.
- Encoding/decoding does not normalize canonically equivalent Unicode sequences into the same form. If normalization is needed for matching, searching, or identifier validation, consider `java.text.Normalizer` per business requirements.

## 8. Environment-Independent Two-Way Contract Testing

A good test suite verifies all three at once: expected bytes, restored text, and reaction to corrupted data. For example:

````java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class CharsetContractCheck {
    public static void main(String[] args) {
        String input = "café";
        byte[] expected = {
                (byte) 0x63, (byte) 0x61, (byte) 0x66,
                (byte) 0xC3, (byte) 0xA9
        };

        byte[] actual = input.getBytes(StandardCharsets.UTF_8);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Protocol UTF-8 byte mismatch");
        }

        String decoded = new String(expected, StandardCharsets.UTF_8);
        if (!input.equals(decoded)) {
            throw new AssertionError("Failed to read back UTF-8 content");
        }
    }
}
````

Add cases for `"Tiếng Việt"`, emojis, combining diacritics, truncated UTF-8 bytes, ISO-8859-1 data from partners, and strings containing characters unrepresentable in the target charset. Hex byte testing catches errors even when both producer and consumer inadvertently use the same wrong charset.

When auditing source code running on Java 18+:

1. Identify where `String` is converted to bytes and where bytes are converted to `String`.
2. Check the file/protocol/external API specification to learn the true charset; prefer `StandardCharsets` constants when appropriate.
3. Explicitly specify `Charset` at both ends you control, and verify actual bytes on the wire.
4. Choose a policy for corrupted data: accept replacement or require `REPORT`.
5. Specifically test non-ASCII data and chunk/stream boundaries; do not rely on the program merely succeeding on a developer machine.

## 9. Common Misconceptions to Avoid

| Statement | Why Is It Wrong or Incomplete? |
| --- | --- |
| "JDK 18 defaults to UTF-8, so specifying a charset is redundant." | External specifications still govern the payload's charset; the default may be affected by compatibility configuration. |
| "`String` is UTF-8." | `String` is Unicode text at the API level; UTF-8 is a rule for encoding data into bytes. |
| "Using the same charset for encode/decode is guaranteed to be right." | A format may require a different charset; and replacement can break round-tripping. |
| "`getBytes(US_ASCII)` throws an error if there is Vietnamese text." | This overload replaces unencodable characters; use `CharsetEncoder` to require error reporting. |
| "`new String(bytes, UTF_8)` validates that the bytes are valid." | This overload replaces invalid bytes; use `CharsetDecoder` with `REPORT` for strict validation. |
| "Splitting bytes into arbitrary chunks and decoding each chunk is still fine." | Multi-byte characters can be split across chunks; use an incremental decoder or stateful reader. |

## 10. Self-Check Questions

1. An API requires a UTF-8 payload. Why is checking `new String(text.getBytes(ISO_8859_1), ISO_8859_1).equals(text)` not enough to confirm the API is correct?
2. You receive a `byte[]` with hex `63 61 66 E9`; if the partner confirms ISO-8859-1, write the calls to recover `"café"` and re-encode it to UTF-8.
3. In a critical data import pipeline, you want to reject invalid UTF-8 bytes rather than displaying `�`. Which API and error-handling configuration should you use?
4. A UTF-8 character consists of three bytes split across two socket reads. Why can calling `new String()` on each byte chunk lose content?

## 11. References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope and rationale for changing the default charset starting in Java 18.
- [`String` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): official description of `getBytes(Charset)` and `String(byte[], Charset)` overloads.
- [`StandardCharsets` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets.
- [`CharsetDecoder` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [`CharsetEncoder` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): handling malformed input and unmappable characters.
