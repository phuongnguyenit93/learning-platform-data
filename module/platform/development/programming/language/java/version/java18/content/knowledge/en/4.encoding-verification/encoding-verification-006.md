# Testing Valid UTF-8, Truncated Bytes, BOMs, and Undecodable Input Sequences

## 1. Objective: Distinguishing Corrupted Data from Incomplete Data

In the **JAVA_VERSION_JAVA18** module, Java 18 makes UTF-8 the default charset for many Java APIs under [JEP 400](https://openjdk.org/jeps/400). This change remains useful on modern JDKs, yet it does not make every byte sequence valid UTF-8. Data from files, HTTP, classpath, or child processes must still be validated against the source's contract.

This lesson belongs to the **Encoding Verification** chapter. We will build a test suite to distinguish four cases:

1. **Valid UTF-8:** bytes form well-formed UTF-8 code sequences and decode cleanly.
2. **Truncated bytes:** only part of a multibyte character has arrived, typically due to end-of-file or an interrupted stream.
3. **UTF-8 BOM:** three marker bytes at the beginning of data; this is a valid format marker that must be handled according to file/protocol rules.
4. **Undecodable data:** bytes violate UTF-8 structure, such as a standalone continuation byte, overlong sequence, directly encoded surrogate, or code point beyond the Unicode limit.

Key point: **a chunk ending with incomplete bytes is not necessarily an error if more data will follow in the stream**. It becomes an error only when the receiver confirms end-of-input while the character remains incomplete.

After this lesson, you will be able to use **CharsetDecoder** in **CodingErrorAction.REPORT** mode, inspect BOMs at the proper position, identify malformed input, and distinguish genuine errors from streaming situations waiting for more bytes.

## 2. How Is Valid UTF-8 Structured?

UTF-8 encodes a Unicode code point in one to four bytes:

| Code point range | Byte count | Byte pattern |
| --- | ---: | --- |
| U+0000 to U+007F | 1 | 0xxxxxxx |
| U+0080 to U+07FF | 2 | 110xxxxx 10xxxxxx |
| U+0800 to U+FFFF (excluding surrogates) | 3 | 1110xxxx 10xxxxxx 10xxxxxx |
| U+10000 to U+10FFFF | 4 | 11110xxx 10xxxxxx 10xxxxxx 10xxxxxx |

Bytes starting with 10 are continuation bytes; they must appear in the exact count and position after a leading byte. Modern UTF-8 also requires shortest-form encoding (no overlong sequences), forbids encoding surrogates U+D800–U+DFFF, and forbids values above U+10FFFF.

Example byte vectors:

| Character | Code point | UTF-8 bytes |
| --- | --- | --- |
| A | U+0041 | 41 |
| é | U+00E9 | C3 A9 |
| € | U+20AC | E2 82 AC |
| 🚀 | U+1F680 | F0 9F 9A 80 |

Invalid examples:

| Hex bytes | Why invalid |
| --- | --- |
| 80 | Standalone continuation byte without a leading byte. |
| C0 AF | Overlong encoding; character must not be encoded using more bytes than prescribed. |
| E2 28 A1 | Second byte 28 is not a continuation byte. |
| ED A0 80 | Encodes a value in the surrogate range U+D800–U+DFFF. |
| F4 90 80 80 | Value exceeds U+10FFFF. |
| FF | Not a valid leading byte in UTF-8. |

**Truncated bytes differ from mid-stream malformed sequences:** E2 82 can be the start of € if the next chunk carries AC. However, if that is the entire input and EOF has been confirmed, the UTF-8 sequence is incomplete and must be rejected in strict mode.

## 3. UTF-8 BOM: Valid Bytes Requiring an Explicit Policy

A UTF-8 BOM (Byte Order Mark) is the byte sequence:

```text
EF BB BF
```

When decoded as UTF-8, these three bytes represent code point U+FEFF (ZERO WIDTH NO-BREAK SPACE; at the start of a stream it is commonly used as a BOM marker). UTF-8 does not need a BOM to indicate byte order, because UTF-8 has no endianness issue unlike UTF-16/UTF-32. Consequently, a BOM is an optional marker in certain formats and tools, not a universal requirement of UTF-8 or JEP 400.

**Java's UTF-8 decoder does not automatically strip a BOM.** Decoding EF BB BF 41 produces a result starting with U+FEFF followed by A. Text-reading APIs using UTF-8 should not be assumed to remove this marker automatically. If the format permits a BOM and the application wants to strip it, remove **only the three bytes at the start of the data** or a single leading U+FEFF after decoding. Do not strip every U+FEFF inside the content.

Pick one of the following policies per your contract:

| Policy | Handling | When to use |
| --- | --- | --- |
| BOM forbidden | Detect EF BB BF prefix and reject input | Format mandates no BOM. |
| BOM accepted and stripped | Strip exact prefix at offset 0 before decoding | Text files allow a BOM, yet the application wants clean content. |
| BOM preserved as character | Decode normally, keeping leading U+FEFF | Application must preserve received content verbatim. |

Do not confuse a BOM with a malformed UTF-8 sequence. EF BB BF is a valid UTF-8 byte sequence. Deciding whether to accept or reject it is a **format rule**, not a decoder error.

## 4. Using a Strict Decoder to Validate Complete Input

The convenience constructor new String(bytes, StandardCharsets.UTF_8) replaces invalid data with U+FFFD (REPLACEMENT CHARACTER). When you need to verify that input is valid UTF-8, use **CharsetDecoder** with **CodingErrorAction.REPORT**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

CharsetDecoder.decode(ByteBuffer) decodes the entire input, treating the supplied buffer as the final data (end of input). Thus, truncated bytes at the end are reported as malformed input rather than waiting for more bytes.

Example:

```java
byte[] validEuro = {(byte) 0xE2, (byte) 0x82, (byte) 0xAC};
byte[] truncatedEuro = {(byte) 0xE2, (byte) 0x82};

String euro = decodeUtf8Strict(validEuro); // "€"

// Throws MalformedInputException: 3-byte character truncated at end.
decodeUtf8Strict(truncatedEuro);
```

MalformedInputException is a subclass of CharacterCodingException. When reading files or handling protocols, catch the error at the input boundary and report context (filename, endpoint, offset if available). Do not continue processing a string patched with U+FFFD as if the original data were intact.

### 4.1. Testing Valid and Invalid Vectors

The following example tests multiple cases using a helper:

```java
import java.nio.charset.CharacterCodingException;

static void expectValid(byte[] bytes, String expected) throws Exception {
    String actual = decodeUtf8Strict(bytes);
    if (!expected.equals(actual)) {
        throw new AssertionError("UTF-8 content mismatch");
    }
}

static void expectInvalid(byte[] bytes) throws Exception {
    try {
        decodeUtf8Strict(bytes);
        throw new AssertionError("Accepted invalid UTF-8 bytes");
    } catch (CharacterCodingException expected) {
        // Pass: REPORT decoder rejected the data.
    }
}

static void runVectors() throws Exception {
    expectValid(new byte[] {0x41}, "A");
    expectValid(new byte[] {(byte) 0xC3, (byte) 0xA9}, "é");
    expectValid(new byte[] {
            (byte) 0xE2, (byte) 0x82, (byte) 0xAC
    }, "€");
    expectValid(new byte[] {
            (byte) 0xF0, (byte) 0x9F, (byte) 0x9A, (byte) 0x80
    }, "🚀");

    expectInvalid(new byte[] {(byte) 0x80}); // standalone continuation
    expectInvalid(new byte[] {(byte) 0xC0, (byte) 0xAF}); // overlong
    expectInvalid(new byte[] {
            (byte) 0xE2, 0x28, (byte) 0xA1
    }); // invalid continuation
    expectInvalid(new byte[] {
            (byte) 0xED, (byte) 0xA0, (byte) 0x80
    }); // surrogate
    expectInvalid(new byte[] {
            (byte) 0xF4, (byte) 0x90, (byte) 0x80, (byte) 0x80
    }); // beyond U+10FFFF
    expectInvalid(new byte[] {(byte) 0xFF}); // forbidden leading byte

    expectInvalid(new byte[] {(byte) 0xC3}); // EOF after 1st byte of 2-byte char
    expectInvalid(new byte[] {(byte) 0xE2, (byte) 0x82}); // 3-byte EOF
    expectInvalid(new byte[] {
            (byte) 0xF0, (byte) 0x9F, (byte) 0x9A
    }); // 4-byte EOF
}
```

The last tests represent **end-of-input** cases. If those same bytes appear at the end of a chunk while the stream remains open, a streaming decoder must retain the incomplete bytes to combine with the next chunk; UNDERFLOW before EOF must not be treated as an error.

## 5. Truncated Bytes in Streaming: Distinguishing UNDERFLOW from Malformed

When reading data in multiple chunks, a UTF-8 character can be split across chunk boundaries. For instance, € has bytes E2 82 AC. If the first chunk contains only E2 82, the decoder cannot emit the character yet, nor can it conclude the input is invalid, because AC may arrive next.

With the streaming API CharsetDecoder.decode(input, output, endOfInput):

- **endOfInput=false:** if an incomplete byte sequence sits at the end of the buffer, the decoder returns CoderResult.UNDERFLOW and leaves the unconsumed bytes in the input buffer. The caller must retain them and append the next chunk's bytes.
- **endOfInput=true:** the caller confirms no more bytes remain. A trailing incomplete sequence is treated as malformed input when the action is REPORT.
- **CoderResult.OVERFLOW:** the output buffer lacks space; the caller must drain the produced characters and call again without dropping data.
- After decode with endOfInput=true succeeds, call flush to finalize the decoder per the API contract.

Minimal example: the first chunk carries the first two bytes of €, and the second chunk carries the last byte. The input buffer uses compact() to preserve unconsumed bytes:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer input = ByteBuffer.allocate(4);
CharBuffer output = CharBuffer.allocate(4);

// Chunk 1: first two bytes of U+20AC.
input.put((byte) 0xE2).put((byte) 0x82);
input.flip();

CoderResult first = decoder.decode(input, output, false);
if (first.isError()) first.throwException();
if (!first.isUnderflow()) throw new AssertionError("Expected UNDERFLOW");

// Keep unconsumed bytes at the front of the buffer, then append next chunk.
input.compact();
input.put((byte) 0xAC);
input.flip();

// Chunk 2 completes the character; this is also EOF.
CoderResult last = decoder.decode(input, output, true);
if (last.isError()) last.throwException();
if (last.isOverflow()) throw new AssertionError("Output buffer too small");

CoderResult flushed = decoder.flush(output);
if (flushed.isError()) flushed.throwException();
if (flushed.isOverflow()) throw new AssertionError("Output buffer too small");

output.flip();
if (!"€".contentEquals(output)) {
    throw new AssertionError("Failed to assemble character across two chunks");
}
```

This snippet illustrates a single character and a sufficiently large buffer. In a production reader, loop to handle OVERFLOW, read more bytes into the buffer after compact, and set endOfInput=true only when the source actually reports EOF. Do not instantiate a new decoder per chunk; the decoder must preserve state across calls.

**Crucial rule:** UNDERFLOW only means the decoder needs more input or has consumed all currently available input. It does not prove by itself that the data is complete and valid. Only once EOF is signaled and decode is called with endOfInput=true does the decoder have enough information to declare a trailing truncated sequence an error.

## 6. Checking for BOM and Deciding Acceptance

Use a byte prefix check to detect a UTF-8 BOM:

```java
static boolean hasUtf8Bom(byte[] bytes) {
    return bytes.length >= 3
            && (bytes[0] & 0xFF) == 0xEF
            && (bytes[1] & 0xFF) == 0xBB
            && (bytes[2] & 0xFF) == 0xBF;
}
```

If the format allows a BOM and you want to strip it once:

```java
import java.util.Arrays;

static byte[] stripLeadingUtf8Bom(byte[] bytes) {
    if (!hasUtf8Bom(bytes)) return bytes;
    return Arrays.copyOfRange(bytes, 3, bytes.length);
}
```

Then decode the remainder with a strict decoder. If BOM is forbidden, reject instead of silently stripping it. If you must preserve the original file bytes verbatim, retain the original byte[] and record the BOM decision separately.

Do not call String.replace(U+FEFF, "") across the entire text: U+FEFF can legitimately appear as data elsewhere, and global replacement loses information. If already decoded and the format allows stripping a leading marker, strip only a single U+FEFF character at index 0.

Example confirming the decoder preserves the BOM:

```java
byte[] bomAndA = {
        (byte) 0xEF, (byte) 0xBB, (byte) 0xBF, 0x41
};

String decoded = decodeUtf8Strict(bomAndA);
if (!decoded.equals("\uFEFFA")) {
    throw new AssertionError("BOM was not preserved as expected");
}
```

This is a useful test to prove that a BOM does not disappear automatically when decoded as UTF-8. Actual rules must still follow the format: some tools export files with a BOM, whereas many protocols require or assume BOM-less UTF-8.

## 7. Building a Complete File Test Suite

When testing text files, verify three separate layers:

1. Do the file bytes comply with the contract (BOM, newlines, UTF-8 bytes)?
2. Do all bytes decode strictly?
3. Does the decoded string match expected content?

Example with a BOM-less UTF-8 file:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

Path file = Path.of("sample-utf8.txt");
String expected = "Tiếng Việt 🚀\n";
byte[] expectedBytes = expected.getBytes(StandardCharsets.UTF_8);

Files.write(file, expectedBytes);

byte[] actualBytes = Files.readAllBytes(file);
if (!Arrays.equals(expectedBytes, actualBytes)) {
    throw new AssertionError("File bytes differ from expected data");
}
if (hasUtf8Bom(actualBytes)) {
    throw new AssertionError("File must not contain a BOM");
}

String actualText = decodeUtf8Strict(actualBytes);
if (!expected.equals(actualText)) {
    throw new AssertionError("Re-read string does not match");
}
```

In real applications, not every file needs to forbid BOMs or enforce LF. Those conditions must come from the file format supported by the application. The example above chooses a simple contract for illustration: UTF-8, no BOM, trailing LF.

For HTTP, verify whether the body has been decompressed and which charset/media type the endpoint promises. For classpath resources, read bytes from getResourceAsStream and apply the resource's charset. For child processes, do not treat EOF on one chunk read as EOF for the entire process if the pipe remains open.

## 8. Diagnostic and Remediation Table

| Observation | Interpretation | Action |
| --- | --- | --- |
| Strict decoder succeeds, no BOM | Bytes are valid UTF-8 | Proceed to verify content and data contract. |
| Prefix is EF BB BF, decoder returns leading U+FEFF | Valid BOM, no handling policy applied yet | Apply format rule: keep, strip prefix, or reject. |
| C3 at end of file, EOF confirmed | Two-byte character truncated | Report incomplete input; re-fetch source or reject file. |
| E2 82 at end of chunk, stream still open | Three-byte character may complete in next chunk | Keep remaining bytes and wait for next chunk. |
| Standalone 80 or C0 AF | Invalid byte sequence | Reject input and record error offset. |
| new String(bytes, UTF_8) produces U+FFFD | Convenience API replaced invalid bytes during decode | Preserve original bytes and use REPORT decoder to verify. |
| Strict decoder succeeds yet content is wrong | Bytes are valid, yet wrong charset/contract may have been chosen | Check metadata, sender charset, and reference vectors. |

Do not rely on "no exception thrown" as sole evidence. Bytes can be valid UTF-8 while holding unexpected content; a BOM can be valid yet forbidden by the format; and an incomplete chunk becomes an error only when EOF is confirmed.

## 9. Implementation Pitfalls to Avoid

### 9.1. Using the String Constructor to Validate Bytes

new String(bytes, UTF_8) is designed as a convenient String factory. For malformed bytes, it replaces the invalid portion with U+FFFD instead of providing evidence that the input failed validation. When validation is required, use a decoder with REPORT and keep the source bytes for logging/inspection.

### 9.2. Treating UNDERFLOW as Complete Valid Data

In streaming, UNDERFLOW can mean the buffer ran out of data or incomplete bytes remain awaiting the next chunk. Retain unconsumed bytes, read more, and signal EOF only when the source ends. Once true EOF arrives, call decode with endOfInput=true to catch trailing truncation.

### 9.3. Creating a New Decoder per Chunk

A decoder maintains conversion state and must carry over leftover bytes from the end of a chunk. If you create a new decoder on every read, a split multibyte sequence gets treated as independent inputs and rejected or mis-replaced. Keep one decoder per logical stream; at stream end, finalize decode and flush in proper order.

### 9.4. Blindly Stripping BOMs or Replacement Characters

Do not strip BOMs globally and do not delete U+FFFD to "sanitize" content. U+FFFD could be a real character entered by a user; only decoding failure bytes prove malformed input. Save original bytes, establish format rules, and apply the proper policy at stream start.

### 9.5. Guessing a Charset When Bytes Fail to Decode

A byte sequence invalid under UTF-8 does not prove by itself that it is Windows-1252, ISO-8859-1, or another charset. You need format metadata, headers, an appropriate BOM, or a sender contract. Without those, report unknown rather than guessing and altering data.

## 10. Exercises and Completion Criteria

1. **Valid input:** test ASCII, Vietnamese, €, 🚀 with the strict decoder and verify code points.
2. **Truncated bytes:** test C3, E2 82, F0 9F 9A when the entire input has ended. All must be rejected.
3. **Split chunks:** pass E2 82 in the first chunk and AC in the second. The streaming decoder must retain the first two bytes and emit € upon receiving the final byte.
4. **BOM:** test EF BB BF 41. Verify the decoded result starts with U+FEFF; test keep, strip prefix, and reject policies separately.
5. **Malformed byte structure:** test 80, C0 AF, E2 28 A1, ED A0 80, F4 90 80 80, FF. The strict decoder must fail.
6. **Compare decoding modes:** test new String(bytes, UTF_8) vs. decodeUtf8Strict on invalid bytes. Observe the difference between U+FFFD replacement and input rejection.

**Completion criteria:** you can distinguish valid UTF-8, malformed sequences, and chunk-incomplete bytes; understand that EOF determines whether truncated bytes are an error; handle BOMs according to format policy; and use a REPORT decoder to avoid silently accepting corrupted data. This remains the right way to validate UTF-8 input on modern JDKs since Java 18's default charset change.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since Java 18.
- [Java SE CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decode, end-of-input, flush, and error actions.
- [Java SE CoderResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CoderResult.html): distinguishing UNDERFLOW, OVERFLOW, and coding errors.
- [Unicode Standard, UTF-8](https://www.unicode.org/versions/latest/core-spec/chapter-3/): UTF-8 structure and validity.
