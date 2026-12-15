# CharsetEncoder: Handling Unrepresentable Characters and Invalid Surrogates

## 1. CharsetEncoder Handles Encoding Characters into Bytes

In Java, `String`, `CharBuffer`, and `Reader` work with UTF-16 characters; files, sockets, and `OutputStream` usually receive bytes. When text must be written in a specific charset, the application must encode the character sequence into bytes.

`java.nio.charset.CharsetEncoder` is the encoder for a specific charset. It lets the application control how two error categories are handled:

- **Malformed input:** an invalid UTF-16 code unit sequence, most commonly an unpaired surrogate.
- **Unmappable character:** a valid UTF-16 character sequence that the target charset has no representation for.

````text
String / CharBuffer
       |
       | CharsetEncoder for UTF-8, US-ASCII, ...
       v
     ByteBuffer
       |
       v
 File / OutputStream / network
````

For example, UTF-8 can represent every valid Unicode scalar value, yet it still cannot encode an unpaired surrogate because that is not a valid UTF-16 sequence. Conversely, US-ASCII cannot represent the `€` character even though it is completely valid in Unicode.

`CharsetEncoder` has been a foundational API since Java 1.4 and remains supported on modern JDKs. In the context of Java 18, remember also that JEP 400 sets UTF-8 as the standard default charset; that does not automatically convert every encoder to UTF-8. An encoder is always bound to the charset used to create it.

## 2. Creating an Encoder from a Charset

Normally, create an encoder with `Charset.newEncoder()`:

````java
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharsetEncoder;

CharsetEncoder utf8Encoder = StandardCharsets.UTF_8.newEncoder();
CharsetEncoder asciiEncoder = StandardCharsets.US_ASCII.newEncoder();
````

Some common charsets:

| Charset | Can Represent | Unrepresentable Examples |
| --- | --- | --- |
| UTF-8 | Any valid Unicode scalar value | Unpaired UTF-16 surrogates are malformed input |
| US-ASCII | ASCII characters | `é`, `€`, Vietnamese |
| ISO-8859-1 | Latin-1 characters | `€`, emojis, most Vietnamese letters |
| UTF-16 | Valid Unicode scalar values | Unpaired surrogates are malformed input |

Specify the charset explicitly when the data format or protocol defines it. For example:

````java
CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder();
````

If you genuinely want the JVM's default charset, you can create an encoder from `Charset.defaultCharset()`:

````java
import java.nio.charset.Charset;

CharsetEncoder encoder = Charset.defaultCharset().newEncoder();
````

Since Java 18, the default charset is UTF-8 in standard configurations under JEP 400. However, the default charset can be configured to a compatibility mode supported by the JDK. Therefore, for exchanged data, configuration files, or protocols requiring a deterministic encoding, use `StandardCharsets.UTF_8` or the specified charset.

## 3. Two Encoding Error Types to Distinguish

`CharsetEncoder` distinguishes the validity of the UTF-16 sequence from the representation capability of the target charset.

### 3.1. Malformed Input: Surrogates Not Forming a Valid Pair

Java represents `String` using UTF-16 code units. Characters outside the Basic Multilingual Plane are represented by a pair:

- A high surrogate in the range `U+D800` to `U+DBFF`.
- A low surrogate in the range `U+DC00` to `U+DFFF`.

A high surrogate must immediately precede its corresponding low surrogate. A low surrogate without a preceding high surrogate is also invalid.

Example creating a string with an unpaired high surrogate:

````java
String malformed = new String(new char[] {
        'A',
        (char) 0xD800,
        'B'
});
````

This is a Java string that can exist in memory, but it is not a valid UTF-16 sequence to encode as Unicode scalar values. When the encoder uses `CodingErrorAction.REPORT`, encoding reports malformed input.

UTF-8 cannot fix this problem simply because UTF-8 represents every valid Unicode character. An unpaired surrogate is not a Unicode scalar value.

### 3.2. Unmappable Character: Valid Character Unsupported by the Charset

For example, `€` is a valid Unicode character, but US-ASCII has no byte representing it:

````java
String text = "Price: 10 €";
CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder();
````

If the encoder reports an error, this is an unmappable character, not malformed input.

Another example is accented Vietnamese when encoded as US-ASCII or ISO-8859-1. The data is still valid Unicode; the target charset is simply too limited to represent it.

| Input | Target Charset | Situation Type |
| --- | --- | --- |
| Unpaired high surrogate | UTF-8 | Malformed input |
| Unpaired low surrogate | UTF-8 | Malformed input |
| Valid surrogate pair representing `🌍` | UTF-8 | Valid |
| `€` | US-ASCII | Unmappable character |
| `Tiếng Việt` | US-ASCII | Unmappable character on non-ASCII characters |

## 4. CodingErrorAction Error Policies

`CharsetEncoder` has two independent policies:

- `onMalformedInput(...)`: applies when the input UTF-16 sequence is invalid.
- `onUnmappableCharacter(...)`: applies when a valid character cannot be represented in the target charset.

Both accept one of three `CodingErrorAction` values:

| Action | Meaning | When Appropriate |
| --- | --- | --- |
| `REPORT` | Reports an error to the caller | Data requires accuracy; character loss is unacceptable |
| `REPLACE` | Writes replacement bytes for the invalid portion | Approximate output is acceptable and a replacement convention exists |
| `IGNORE` | Skips the invalid input portion | Only when business logic permits data loss |

**Default:** Both malformed input and unmappable characters use `REPORT` when creating a new encoder.

Explicit configuration helps readers understand the application's policy:

````java
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
````

Do not confuse encoder actions with decoder actions. An encoder replaces with a **byte sequence**; a decoder replaces with a **character sequence**. Both sides share the `CodingErrorAction` enum names, but the replacement data types differ.

## 5. REPORT: Rejecting Data That Cannot Be Encoded Accurately

When using `REPORT`, the encoder does not replace or drop offending characters. With the convenience overload `encode(CharBuffer)`, errors are thrown as `CharacterCodingException` or a specific subclass.

````java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer bytes = encoder.encode(CharBuffer.wrap("Price: 10 €"));
    System.out.println("Encoded bytes: " + bytes.remaining());
} catch (CharacterCodingException e) {
    System.err.println("Cannot encode content: " + e);
}
````

In this example, `€` cannot be represented in US-ASCII, so `encode` throws `UnmappableCharacterException`, a subclass of `CharacterCodingException`.

For a string containing an unpaired surrogate, the error is `MalformedInputException`. Distinguishing these two exception types lets the application report the true cause to the data source or user.

### When Should REPORT Be Used?

- Writing data requiring exact preservation, such as financial records or identifiers.
- Generating files under a strict encoding specification.
- Validating input data before sending over a protocol.
- Detecting broken UTF-16 strings caused by integration bugs or improper string manipulation.
- Avoiding silently replacing characters with `?` or dropping characters.

## 6. REPLACE: Explicitly Choosing Replacement Bytes

When `REPLACE` is selected, the encoder writes a replacement byte sequence for malformed or unmappable parts. The default replacement value is often the byte for `?`, though you should not assume every charset shares the same default.

You can configure the replacement bytes with `replaceWith(byte[])`:

````java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPLACE)
        .onUnmappableCharacter(CodingErrorAction.REPLACE)
        .replaceWith(new byte[] { (byte) '?' });

ByteBuffer encoded = encoder.encode(CharBuffer.wrap("Giá: 10 €"));
byte[] bytes = new byte[encoded.remaining()];
encoded.get(bytes);

System.out.println(new String(bytes, StandardCharsets.US_ASCII));
// Unrepresentable values are replaced with ?.
````

`replaceWith` requires the replacement to:

- Not be `null`.
- Have at least one byte.
- Not be longer than `maxBytesPerChar()`.
- Be a valid byte sequence for the encoder's own charset.

For example, the byte `?` is valid in US-ASCII. An arbitrary byte sequence that is invalid for the charset cannot be used as a replacement.

`replaceWith` only changes the replacement byte value; it does not automatically switch the policy from `REPORT` to `REPLACE`. To enable replacement, call `onMalformedInput(REPLACE)` and/or `onUnmappableCharacter(REPLACE)`.

## 7. IGNORE: Skipping Invalid Input

`IGNORE` instructs the encoder to emit no bytes for malformed or unmappable portions:

````java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.IGNORE)
        .onUnmappableCharacter(CodingErrorAction.IGNORE);

ByteBuffer encoded = encoder.encode(
        CharBuffer.wrap("Cafe\u0301 - Giá 10 €"));
````

Unencodable parts are dropped from the output. This is intentional data loss. If the data is used for signing, reconciliation, archival, or transmission to another system, `IGNORE` can alter meaning and cause both sides to hold different content.

Only use `IGNORE` when the business specification explicitly permits stripping those characters. In many systems, `REPORT` with application-layer error handling is easier to control.

## 8. encode(CharBuffer): Encoding an Entire Data Region

`CharsetEncoder.encode(CharBuffer)` is a convenience overload for a complete single-shot encoding operation:

1. Resets the encoder.
2. Encodes the remaining content of the `CharBuffer`.
3. Signals end of input.
4. Flushes the encoder.
5. Returns a new `ByteBuffer` containing the encoded bytes.

````java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

String text = "Xin chào, Tiếng Việt 🌍";

try {
    ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
            .encode(CharBuffer.wrap(text));

    byte[] bytes = new byte[encoded.remaining()];
    encoded.get(bytes);
} catch (CharacterCodingException e) {
    throw new IllegalArgumentException("Invalid string", e);
}
````

With UTF-8 and valid Unicode strings, this example encodes successfully. This convenience overload uses the encoder's current error policy; a new encoder defaults to `REPORT`.

The resulting `ByteBuffer` has position 0 and limit at the end of the data. Thus, `remaining()` indicates the number of readable bytes. After reading bytes with `get`, the buffer's position advances.

### Limitations of the Convenience Overload

- Encodes the entire remaining content of an input buffer.
- Allocates a new `ByteBuffer`, requiring memory for the full result.
- Resets the encoder before starting; do not call while another encoding operation is in progress.
- If using `REPORT`, errors are thrown as `CharacterCodingException`.
- Suited to moderate content; for large data, consider streaming APIs.

## 9. canEncode: Checking Before Encoding

You can use `canEncode` to ask whether the encoder can represent a character or sequence:

````java
import java.nio.charset.StandardCharsets;

var ascii = StandardCharsets.US_ASCII.newEncoder();
var utf8 = StandardCharsets.UTF_8.newEncoder();

System.out.println(ascii.canEncode("Hello")); // true
System.out.println(ascii.canEncode("€"));     // false
System.out.println(utf8.canEncode("€"));      // true
System.out.println(utf8.canEncode("🌍"));     // true
````

`canEncode(CharSequence)` is more useful than `canEncode(char)` when checking Unicode because non-BMP characters require a full surrogate pair. `canEncode(char)` returns `false` if the argument is a surrogate; a single `char` lacks context to validate a pair.

Example:

````java
String validPair = "🌍";
String unpaired = new String(new char[] { (char) 0xD800 });

var encoder = StandardCharsets.UTF_8.newEncoder();

System.out.println(encoder.canEncode(validPair)); // true
System.out.println(encoder.canEncode(unpaired));  // false
````

`canEncode` only answers yes/no; if it returns `false`, perform an encoding with `REPORT` to obtain the exact error type. This method can mutate encoder state, so do not call it while the encoder is mid-operation. Also do not share an active encoder across multiple threads.

## 10. How Can Malformed Surrogates Appear in a String?

A Java `String` does not automatically guarantee that all UTF-16 code units form valid Unicode scalar values. Corrupted strings can come from:

- Constructing a `String` from a `char[]` with an unpaired surrogate.
- Slicing a string in the middle of a surrogate pair using UTF-16 indices.
- Concatenating data from multiple sources across a surrogate boundary.
- Reading or transforming data via libraries that do not preserve surrogate pairs.
- Manually manipulating `char` values without accounting for surrogate pair rules.

Example slicing a string containing an emoji mid-pair:

````java
String original = "A🌍B";

// A char element may be a high surrogate missing its low surrogate.
String broken = original.substring(0, 2);
````

`String.substring` indexes by UTF-16 `char` units, not by code points. If sliced right after a high surrogate, `broken` contains an incomplete UTF-16 sequence. A UTF-8 encoder in `REPORT` mode will report malformed input.

When operating by code points, use APIs such as `codePointAt`, `offsetByCodePoints`, and `codePoints()` instead of assuming one code point always equals one `char`.

## 11. Multi-Step Encoding Workflow Using CoderResult

When processing data in chunks or needing buffer control, use the overload:

````java
CoderResult encode(CharBuffer input, ByteBuffer output, boolean endOfInput)
````

The method encodes as many characters as possible and returns a `CoderResult`:

| Result | Meaning | Caller Action |
| --- | --- | --- |
| `UNDERFLOW` | Processed all currently available input, or needs more input when `endOfInput=false` | Supply more input or proceed to flush if finished |
| `OVERFLOW` | Output buffer has no room left | Drain generated bytes, clear or allocate a larger buffer, then call again |
| `isMalformed()` | Invalid UTF-16 sequence encountered when action is REPORT | Reject or handle the invalid part |
| `isUnmappable()` | Valid character unrepresentable when action is REPORT | Reject or handle the invalid part |

For an error result, `length()` reports the number of `char` units in the offending input portion. You can call `throwException()` to turn the error result into `MalformedInputException` or `UnmappableCharacterException` (both `CharacterCodingException`).

An encoding operation follows this order:

````text
reset()
   |
   v
encode(input, output, false)  -- repeatable
   |
   v
encode(input, output, true)   -- final call, signals end of input
   |
   v
flush(output)                 -- finalize encoder
````

Do not call `flush()` before the final `encode(..., true)` call. An encoder may be for a stateful charset and need to emit trailing bytes during flush.

### 11.1. Example Handling Overflow with a Complete CharBuffer

The example below encodes UTF-8 using a small output buffer, looping on `OVERFLOW` and collecting generated bytes:

````java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CoderResult;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeUtf8(CharSequence text)
        throws CharacterCodingException {
    var encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    CharBuffer input = CharBuffer.wrap(text);
    ByteBuffer output = ByteBuffer.allocate(8);
    ByteArrayOutputStream resultBytes = new ByteArrayOutputStream();

    CoderResult result = encoder.encode(input, output, true);

    while (true) {
        output.flip();
        while (output.hasRemaining()) {
            resultBytes.write(output.get());
        }
        output.clear();

        if (result.isError()) {
            result.throwException();
        }
        if (result.isUnderflow()) {
            break;
        }
        // OVERFLOW: output has been drained; continue with remaining input.
        result = encoder.encode(input, output, true);
    }

    while (true) {
        result = encoder.flush(output);

        output.flip();
        while (output.hasRemaining()) {
            resultBytes.write(output.get());
        }
        output.clear();

        if (result.isUnderflow()) {
            break;
        }
        if (result.isError()) {
            result.throwException();
        }
        // OVERFLOW: free space and keep flushing.
    }

    return resultBytes.toByteArray();
}
````

An 8-byte buffer holds a portion of the UTF-8 output in this example; the loop handles content longer than the buffer. For other charsets, pick a buffer compatible with `maxBytesPerChar()` and application needs.

`CoderResult.throwException()` converts the reported error into `CharacterCodingException`. If the action is set to `REPLACE` or `IGNORE`, the encoder executes that action itself and normally returns `UNDERFLOW`/`OVERFLOW` rather than returning an error result for the handled portion.

## 12. endOfInput and Surrogate Pairs Across Buffer Boundaries

When data arrives in chunks, a high surrogate may sit at the end of the current buffer while its low surrogate arrives in the next buffer.

If the caller invokes `encode(input, output, false)`, the encoder knows more input may follow. A high surrogate at the end of the buffer can be left unconsumed to await the low surrogate in the next chunk.

The caller must preserve remaining characters in the input buffer and combine them with subsequent data. Do not discard `remaining()` simply because the current encode call returned `UNDERFLOW`.

On the final call, `encode(..., true)` must be invoked. If a high surrogate still has no low surrogate, the encoder classifies it as malformed input when the action is `REPORT`.

This rule matters when writing custom streaming encoders: `CharBuffer` boundaries do not necessarily align with code point boundaries. For ordinary applications, `OutputStreamWriter` already manages receiving characters across `write` calls; manage `CharsetEncoder` directly only when a specialized byte/char pipeline is needed.

## 13. flush, reset, and Encoder State

`CharsetEncoder` is stateful. An invalid sequence of method calls can throw `IllegalStateException`.

- `reset()` returns the encoder to its initial state to start a new encoding operation.
- `encode(..., false)` allows supplying further input.
- `encode(..., true)` signals that no more input will arrive.
- `flush()` completes the operation and gives the encoder a chance to write final bytes.
- After flushing finishes, call `reset()` before starting a new operation with the streaming overloads.

The convenience overload `encode(CharBuffer)` automatically performs reset, encode with end-of-input, and flush. Do not call that convenience overload in the middle of a manually managed operation.

An encoder also preserves `onMalformedInput`, `onUnmappableCharacter`, and replacement settings across operations; `reset()` primarily resets processing state and charset-internal state, not a way to change charsets.

## 14. averageBytesPerChar and maxBytesPerChar

Two methods help estimate output size:

- `averageBytesPerChar()` returns the estimated average number of bytes per input character unit.
- `maxBytesPerChar()` returns the maximum number of bytes that can be produced per input character unit per encoder contract, including content-independent prefix/suffix bytes if required by the charset.

These values can be used to size buffers:

````java
var encoder = StandardCharsets.UTF_8.newEncoder();

float average = encoder.averageBytesPerChar();
float maximum = encoder.maxBytesPerChar();

System.out.println("Average: " + average);
System.out.println("Maximum: " + maximum);
````

These values are specific to a given encoder and should not be assumed as a fixed number across all charsets. For large data, streaming and handling `OVERFLOW` is usually better than allocating a huge worst-case buffer.

## 15. Combining CharsetEncoder with OutputStreamWriter

When writing characters to an `OutputStream` with an explicit encoding policy, pass `CharsetEncoder` into `OutputStreamWriter`:

````java
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

OutputStream output = obtainOutputStream();

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Writer writer = new OutputStreamWriter(output, encoder)) {
    writer.write("Price: 10 €");
}
````

`OutputStreamWriter` uses the configured encoder. If content is invalid or unrepresentable, writing throws `IOException` with the transcoding error as its underlying cause. This is the choice when you want the Writer API while still rejecting data loss.

When using `new OutputStreamWriter(output, StandardCharsets.UTF_8)`, the charset is explicit, but the application does not directly configure the encoder's `CodingErrorAction`. When strict encoding is needed, pass a configured encoder.

## 16. Comparison with String.getBytes and PrintStream/PrintWriter

| API | Charset | Malformed/Unmappable Control |
| --- | --- | --- |
| `String.getBytes(Charset)` | Passed-in charset | Uses the API's replacement mechanism; cannot select REPORT |
| `CharsetEncoder.encode(CharBuffer)` | Encoder's charset | Choose REPORT, REPLACE, or IGNORE independently per error type |
| `OutputStreamWriter(OutputStream, Charset)` | Passed-in charset | Uses the Writer's internal encoder |
| `OutputStreamWriter(OutputStream, CharsetEncoder)` | Passed-in encoder | Encoder policy can be configured beforehand |
| `PrintStream`/`PrintWriter` | Charset per constructor or underlying Writer | Convenience print methods replace unencodable characters; cannot request REPORT |

When data may contain unrepresentable characters and replacement is unacceptable, `CharsetEncoder` gives finer control than `String.getBytes(Charset)` or the convenience print classes.

Do not confuse `CharsetEncoder` with `CharsetDecoder`: an encoder goes from characters to bytes; a decoder goes from bytes to characters. If an application requires strict round-tripping, define policies for both directions.

## 17. Safe Encoder Usage Workflow

A practical workflow:

1. Determine the charset per format or protocol, e.g., UTF-8.
2. Create a new encoder from that charset.
3. Choose policies for malformed input and unmappable characters.
4. If pre-checking is needed, call `canEncode(CharSequence)` when no operation is active on the encoder.
5. For moderate data, use `encode(CharBuffer)` and handle `CharacterCodingException`.
6. For large data, use `encode(..., false/true)` and handle `CoderResult`, `OVERFLOW`, and `UNDERFLOW`.
7. Finish the operation with `flush()`.
8. Do not use the same encoder concurrently from multiple threads.

An encoder is not thread-safe for concurrent manipulation. Create a separate encoder per operation or per thread rather than sharing an actively encoding instance.

## 18. Testing Important Cases

A test suite should separate the two error types and three policies:

| Data | Charset | Action | Expected Result |
| --- | --- | --- | --- |
| `"Hello"` | US-ASCII | REPORT | Success |
| `"€"` | US-ASCII | REPORT | `UnmappableCharacterException` |
| Unpaired surrogate | UTF-8 | REPORT | `MalformedInputException` |
| `"🌍"` | UTF-8 | REPORT | Success |
| `"€"` | US-ASCII | REPLACE | Replacement byte emitted |
| `"€"` | US-ASCII | IGNORE | Character emits no bytes |

Example testing strict encoding:

````java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    encoder.encode(CharBuffer.wrap("€"));
    throw new AssertionError("US-ASCII must reject the euro character");
} catch (java.nio.charset.UnmappableCharacterException expected) {
    // Correct: valid character, but absent from US-ASCII.
}
````

Add cases for:

- Unpaired high surrogate at the end of a string.
- Unpaired low surrogate at the start of a string.
- Valid surrogate pair split across two input buffers.
- Output buffer too small, triggering `OVERFLOW`.
- `replaceWith` using valid and invalid bytes for the charset.
- Calling `flush` in proper order and `reset` before a new operation.
- Inspecting actual output bytes rather than only comparing displayed strings.

## 19. Common Misconceptions

- **"UTF-8 represents all Unicode, so malformed errors are impossible."** False. UTF-8 represents all valid Unicode scalar values, but a Java string can still contain unpaired UTF-16 surrogates.
- **"A character absent from a charset is malformed input."** False. If the UTF-16 sequence is valid but the charset cannot map it, that is an unmappable character.
- **"A new encoder automatically replaces offending characters with `?`."** False. Both error types default to `REPORT`; replacement only applies when `REPLACE` is selected.
- **"replaceWith automatically turns on REPLACE mode."** False. You must configure `onMalformedInput` or `onUnmappableCharacter` accordingly.
- **"REPLACE always uses the `?` byte."** Not guaranteed. Defaults depend on the encoder; it can be customized to a valid byte sequence via `replaceWith`.
- **"`canEncode(char)` can check an emoji."** False. A single `char` cannot represent a full surrogate pair; use `canEncode(CharSequence)`.
- **"UNDERFLOW always means all data has finished encoding."** Only when no further input remains and `endOfInput=true`; with `false`, the caller may need to supply more data.
- **"You can flush before the final encode."** False. Perform the final encode with `endOfInput=true`, then flush.
- **"A CharsetEncoder can be used concurrently from multiple threads."** False. Instances are not thread-safe.
- **"JEP 400 makes every encoder default to UTF-8."** False. An encoder is always tied to the `Charset` used to create it; JEP 400 only changes the JVM's standard default charset.

## 20. Official References

- [CharsetEncoder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encode lifecycle, `CoderResult`, error actions, replacement, `canEncode`, `averageBytesPerChar`, and `maxBytesPerChar`.
- [CodingErrorAction — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, `IGNORE`.
- [CoderResult — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CoderResult.html): `UNDERFLOW`, `OVERFLOW`, malformed/unmappable, and `throwException()`.
- [Charset — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html): creating encoders via `newEncoder()` and standard charsets.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): standard default charset change from Java 18 and compatibility notes.
