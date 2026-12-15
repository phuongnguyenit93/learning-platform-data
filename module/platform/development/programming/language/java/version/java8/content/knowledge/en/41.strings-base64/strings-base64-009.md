# Charset, Invalid Input, and Memory Limits When Working with Strings and Base64 in Java

> **Module:** Java 8 — **Strings and Base64**. This lesson explains how to convert **Unicode String ↔ bytes ↔ Base64 text** with proper charsets, distinguish **syntactically invalid Base64** from **charset-invalid bytes**, choose among **REPORT/REPLACE/IGNORE** policies, and protect applications against oversized payloads via **size checks + bounded streaming**. Core APIs belong to Java 8 and remain used in current JDKs.

## 1. Distinguish Three Data Layers Before Writing Code

One of the most common mistakes is assuming Base64 itself carries Unicode information. In reality, the conversion flow is:

~~~text
Java Unicode String
    String
       |
       | getBytes(StandardCharsets.UTF_8)
       v
UTF-8 byte sequence
    byte[]
       |
       | Base64.getEncoder().encodeToString(bytes)
       v
Base64 text (ASCII characters)
    String
       |
       | Base64.getDecoder().decode(base64)
       v
Original byte sequence
    byte[]
       |
       | UTF-8 decode: new String(bytes, UTF_8)
       | or CharsetDecoder if strict error checking is required
       v
Reconstructed Unicode String
    String
~~~

At each arrow, the API solves **a separate problem**:

1. **Charset:** how Unicode characters map to bytes and back; e.g., `UTF-8`, `US-ASCII`, `ISO-8859-1`.
2. **Base64:** how **arbitrary bytes** map to safe characters for transport in text protocols, and then recover the exact bytes.
3. **Resource control:** limits on size, time, filesystem/network I/O, buffering, and error policies when data is untrusted.

**Base64 is not a charset.** It does not replace UTF-8; Base64 can represent images, ZIPs, encrypted bytes, or text bytes. You cannot infer that decoded data is a valid String merely because the Base64 syntax is valid.

### 1.1. A Correct Round-Trip Path

~~~java
String original = "Xin chào";

byte[] utf8 = original.getBytes(StandardCharsets.UTF_8);

String encoded = Base64.getEncoder().encodeToString(utf8);

byte[] decoded = Base64.getDecoder().decode(encoded);

String restored = new String(decoded, StandardCharsets.UTF_8);

// original.equals(restored) == true.
~~~

This is an **illustrative Java 8 snippet**, requiring `import java.nio.charset.StandardCharsets;` and `import java.util.Base64;`. If text contains emojis or non-ASCII characters, the round-trip remains exact when bytes and charsets match consistently.

### 1.2. Buggy Pattern from Implicit Default Charset Conversion

~~~java
// Do not use at data boundaries without an agreed charset:
byte[] bytes = original.getBytes();
String restored = new String(bytes);
~~~

Both calls use **the environment's default charset**, whose implicit assumptions can vary across JDK versions, runtime configs, operating systems, or other services. In Java 8, the default charset is influenced by the system. Modern Java introduced changes favoring UTF-8 in many cases, yet you should still **specify charsets explicitly when exchanging data**.

**Rule:** if the protocol specifies UTF-8, Java code must use `StandardCharsets.UTF_8` in both directions and at every boundary, not just one.

## 2. What Is a Charset? What Does a Java String Actually Hold?

### 2.1. String Is Not Equivalent to `byte[]`

In Java, `String` represents a sequence of Unicode characters at the public abstraction level. `length()` and `charAt()` operate on **UTF-16 code units**. A non-BMP code point (such as an emoji) typically takes **two `char`s** (a surrogate pair).

~~~java
String symbol = "\uD83D\uDE00";

// symbol.length() == 2 (two UTF-16 code units).
// symbol.codePointCount(0, symbol.length()) == 1.
// symbol.getBytes(StandardCharsets.UTF_8).length == 4.
~~~

Java 8 illustrative snippet. Consequently:

- `String.length()` is **not** the UTF-8 byte count.
- `String.length()` is **not always** the Unicode code point count.
- Transmitted text size depends on the charset.
- String memory footprint also depends on runtime/JDK internal representation and object overhead; do not take `2*length` as an exact memory estimate on modern JVMs.

### 2.2. UTF-8 and Standard Charsets

`StandardCharsets` contains common constants available since Java 7 and fully valid in Java 8:

| Charset | Meaning | Practical Notes |
| --- | --- | --- |
| `UTF_8` | Variable-length byte-oriented Unicode encoding | Standard for JSON, APIs, text files |
| `US_ASCII` | 7-bit ASCII character set | Cannot encode full Vietnamese/emojis |
| `ISO_8859_1` | Single-byte character table | Does not support full Unicode |
| `UTF_16` | UTF-16 charset | Byte order/BOM matters; not UTF-8 by default |
| `UTF_16BE` | UTF-16 big-endian | Requires explicit format agreement |
| `UTF_16LE` | UTF-16 little-endian | Requires explicit format agreement |

Most modern protocols use UTF-8 for text. However, charset choice must come from the **protocol specification or trusted metadata**, never from guessing filenames or applying "the newest standard" blindly to legacy data.

### 2.3. Unicode, UTF-8, and Base64 Do Not Alter Text Meaning

Base64 merely preserves bytes. If the **wrong charset was used during encoding**, Base64 still faithfully recovers **the exact wrong bytes**. No Base64 step "auto-repairs" Vietnamese characters or emojis.

~~~text
"Xin chào"
      |
      | Wrong charset -> bytes replaced with '?' or misinterpreted
      v
Wrong bytes that are still valid bytes
      |
      | Base64 encode succeeds completely
      v
Syntactically valid Base64 string that cannot restore original text
~~~

Thus garbled display like `"chÃ o"` or replacement characters is a **charset/decoding issue**, not solved by switching `Base64.getEncoder()` to another encoder.

## 3. Choosing an Explicit Charset in Java 8

### 3.1. With String.getBytes

~~~java
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
~~~

The overload accepting `Charset` produces a `byte[]` in the chosen charset. If unencodable characters occur, this overload uses the charset's default **replacement bytes**; it does not throw a checked `CharacterCodingException` for the caller to catch.

To **reject** rather than replace unencodable text, use `CharsetEncoder` with `CodingErrorAction.REPORT`, covered in Section 5.

### 3.2. With `new String(byte[], Charset)`

~~~java
String message = new String(bytes, StandardCharsets.UTF_8);
~~~

The `Charset` overload has a contract to **replace malformed/unmappable byte sequences with the default replacement string**. It suits cases where corrupted data may be displayed with replacement glyphs; it is **unsuitable** when data must be strictly valid with zero loss.

### 3.3. With Text Files

In Java 8:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process line-by-line; avoid holding huge files in memory.
    }
}
~~~

This is an **illustrative snippet** requiring `java.io.BufferedReader`, `java.nio.file.Files`, `java.nio.file.Path`, and `StandardCharsets`. `Files.newBufferedReader` takes an explicit charset and can report malformed/unmappable input via an I/O exception. Note that reading a single huge line can still consume heavy memory; enforce per-line character limits when input is untrusted.

### 3.4. Do Not Rely on `String(byte[])` for API Payloads

~~~java
// Counter-example when protocol specifies UTF-8:
String decoded = new String(payloadBytes);
~~~

This depends on the default charset; if producer and consumer services differ, data diverges. Use `new String(payloadBytes, StandardCharsets.UTF_8)` or a strict decoder per contract.

### 3.5. Charsets Must Agree Across Every Component

A system often spans multiple hops:

~~~text
HTTP client -> API Gateway -> Service -> Queue -> Consumer -> Database
~~~

If one hop uses UTF-8 while another uses ISO-8859-1 or handles bytes as ASCII text, a Base64 payload in between may hold intact bytes yet the **final String gets misinterpreted**. Define encoding in the protocol and propagate required metadata reliably.

## 4. Input Error Type One: Syntactically Invalid Base64

`java.util.Base64` exists since Java 8. Basic, URL, and MIME decoders have **different character acceptance rules**.

### 4.1. Basic Base64

~~~java
byte[] data = Base64.getDecoder().decode("SGVsbG8=");

String text = new String(data, StandardCharsets.US_ASCII);
// text.equals("Hello") == true.
~~~

Basic decoder uses the standard Base64 alphabet (letters, digits, `+`, `/`, `=` per padding rules); it **rejects non-alphabet characters**, such as spaces inside a token.

~~~java
try {
    Base64.getDecoder().decode("SGV sbG8=");
} catch (IllegalArgumentException ex) {
    // Invalid Base64 syntax under Basic decoder.
}
~~~

`IllegalArgumentException` represents a format error, **not** a charset error on decoded bytes. For untrusted APIs, classify this as a clear input error rather than returning a generic HTTP 500.

### 4.2. URL-Safe Base64

URL-safe replaces two alphabet characters:

| Basic Base64 | URL-safe Base64 |
| --- | --- |
| `+` | `-` |
| `/` | `_` |

~~~java
byte[] data = {
        (byte) 0xFB, (byte) 0xFF, (byte) 0xEF
};

String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(data);

// token.equals("-__v") == true.
// Arrays.equals(data, Base64.getUrlDecoder().decode(token)) == true.
~~~

This is an **illustrative snippet** requiring `import java.util.Arrays;`. Basic decoder **does not** accept `-`/`_` in this token. Match encoder/decoder pairs to the protocol contract (e.g., a URL-safe token), rather than guessing because something "looks like Base64."

### 4.3. MIME Base64

`Base64.getMimeDecoder()` intentionally **ignores line separators and characters outside the Base64 alphabet** when decoding MIME data. That is the right choice for formatted MIME payloads, yet can be **too permissive** when security APIs expect Basic/URL tokens with strict syntax.

~~~java
byte[] bytes = Base64.getMimeDecoder().decode("SGV sbG8=");

// new String(bytes, StandardCharsets.US_ASCII).equals("Hello") == true.
~~~

If an application automatically uses the MIME decoder to "heal" malformed tokens, inputs with unexpected characters can be accepted unintentionally. **Use MIME only when the format is genuinely MIME**, not as a default forgiving input validator.

### 4.4. `=` Padding and Missing Padding

Per Java 8 Javadoc, decoders accept a final Base64 unit of 2 or 3 characters **without padding**, treating it as if appropriate `=` padding were appended. When padding appears, the sign count must be valid.

~~~java
String a = new String(
        Base64.getDecoder().decode("SGVsbG8"),
        StandardCharsets.US_ASCII);

// a.equals("Hello") == true (missing '=' still accepted).
~~~

**Common pitfall:** Do not assume `Base64.getDecoder()` "always rejects strings without `=`." If a protocol mandates **canonical** padded form, the caller may need a **separate format check** (e.g., decode, re-encode under the standard profile, and compare verbatim).

### 4.5. Extra Equals Signs Are Not Always Valid

`SGVsbG8=` is the valid encoding for "Hello". Arbitrarily appending `=` or placing it mid-token causes the decoder to reject it. Never write logic that "keeps adding padding until decoding succeeds," as that destroys input format control.

### 4.6. `decode(String)` and Charset Issues

`Base64.Decoder.decode(String)` is defined equivalently to decoding bytes from the String via `ISO_8859_1`. Valid Basic/URL Base64 characters are strictly ASCII anyway. Do not imagine `decode(String)` uses UTF-8 to decode arbitrary Unicode directly.

If an API accepts a Base64 string, validate **alphabet profile and length** before decoding per endpoint contract. With streams, the decoder reads bytes directly without creating intermediate Strings.

### 4.7. Base64 Does Not Validate Payload Content

A completely valid Base64 string can contain:

- Bytes that are not valid UTF-8.
- A file of a different type than claimed.
- Compressed data that expands massively upon decompression.
- Tampered content.
- Malicious content targeting downstream parsers.

**Base64 decode success only proves valid Base64 syntax under the chosen decoder**, not that the content is safe, validly signed, or trustworthy.

## 5. Input Error Type Two: Charset-Invalid Bytes

### 5.1. Malformed UTF-8 Example

Two bytes:

~~~text
C3 28
~~~

`0xC3` starts a multi-byte UTF-8 sequence, yet `0x28` is not a valid continuation byte. Thus the sequence is not valid UTF-8.

~~~java
byte[] malformed = {
        (byte) 0xC3, (byte) 0x28
};

String lenient = new String(malformed, StandardCharsets.UTF_8);

// lenient contains the U+FFFD replacement character.
~~~

This Java 8 snippet illustrates **replacement mode**, not strict error detection. Depending on charset and bytes, one or more input units may become replacement characters.

### 5.2. CharsetDecoder REPORT: When Invalid Input Must Be Rejected

~~~java
static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

This is an **illustrative method** requiring `ByteBuffer`, `CharacterCodingException`, and `CodingErrorAction`. These exist in Java 8.

On malformed UTF-8, `decode` throws `MalformedInputException` (a subclass of `CharacterCodingException`). On valid charset bytes that cannot map to a character, it can throw `UnmappableCharacterException`.

### 5.3. Default CharsetDecoder Differs from String Constructor

| Call | On malformed/unmappable bytes | When to Use |
| --- | --- | --- |
| `new String(bytes, UTF_8)` | **REPLACE** per contract | UI display where substitution is acceptable |
| `StandardCharsets.UTF_8.decode(ByteBuffer)` | Convenience method **REPLACE** | Converting `ByteBuffer` when replacement is fine |
| `UTF_8.newDecoder().decode(ByteBuffer)` | Decoder defaults to **REPORT** | Need to know whether input is valid |
| `newDecoder().onMalformedInput(REPORT)...` | Explicit **REPORT** | Strict API validation |
| `newDecoder().onMalformedInput(IGNORE)...` | Drops invalid input | Only when business logic intentionally allows data loss |

**Caution:** Not every charset conversion defaults to `REPORT`. A newly created `CharsetDecoder` defaults to `REPORT`, whereas `new String(bytes, Charset)` and `Charset.decode` convenience methods use `REPLACE`.

### 5.4. CodingErrorAction: REPORT, REPLACE, and IGNORE

- `REPORT`: aborts with error details; fits validation where input must be clean.
- `REPLACE`: substitutes faulty units with replacement strings/bytes; fits tolerant display when data loss is acceptable.
- `IGNORE`: drops faulty units; risks losing data or silently stripping characters unexpectedly—especially dangerous in security identifier checks.

**No single policy is "always right."** A log viewer might use `REPLACE` to keep rendering; an API handling usernames, financial payloads, or signed content typically requires strict validation.

### 5.5. Unsupported Character Encoding

Errors happen not only in **bytes → String**, but also in **String → bytes** when characters do not exist in the target charset.

~~~java
String name = "Tiếng Việt";

byte[] replacement = name.getBytes(StandardCharsets.US_ASCII);
// Characters unrepresentable in US-ASCII get replaced.
~~~

If data loss is forbidden, use `CharsetEncoder` with `REPORT`:

~~~java
CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer data = encoder.encode(CharBuffer.wrap(name));
} catch (CharacterCodingException ex) {
    // Reject content unencodable in US-ASCII.
}
~~~

This is an **illustrative snippet** requiring `CharsetEncoder` and `CharBuffer`. Do not silently turn Vietnamese strings into ASCII with `?` substitutions when lossless round-tripping is needed.

### 5.6. Do Not Reuse CharsetDecoder Across Threads

`CharsetDecoder` and `CharsetEncoder` are stateful engines and are **not thread-safe** per contract. Across concurrent requests, create a decoder/encoder per operation or manage pooling with proper synchronization and `reset`. Conversely, `StandardCharsets.UTF_8` is a stateless `Charset` configuration object; no need to re-lookup it per request.

### 5.7. Java Strings Can Hold Unpaired Surrogates

`String` is backed by UTF-16 code units; technically, code can build a `String` with an unpaired surrogate. When encoding to UTF-8, that is malformed character input. `getBytes(UTF_8)` replaces it; `CharsetEncoder(REPORT)` catches it.

Do not equate "a Java `String` object exists" with "every character is a valid Unicode scalar ready for lossless UTF-8 export."

## 6. Input Error Type Three: Valid Base64, Wrong Content Type

Suppose a client submits a field claimed to be a PNG file. Base64 of a PDF or random bytes can still decode cleanly. Therefore, the application needs a staged pipeline:

~~~text
Base64 string / encoded byte stream
        |
        | Check input length / alphabet
        v
Base64 decoding (bounded output bytes)
        |
        | Validate decoded size
        v
Select decoder/parser per content contract
        |
        | MIME / magic bytes / schema / strict charset
        v
Business validation
        |
        | Only then store or trigger side effects
        v
Result
~~~

**Never** treat Base64 as proof that a file is malware-free, parser-safe, or authenticated. Base64 is also **not encryption**: anyone with the token can decode its bytes without separate security controls.

### 6.1. Text Fields Must Validate Text

If an endpoint specifies "payload is UTF-8 text":

1. Decode Base64 per profile.
2. Enforce a **decoded byte limit**.
3. Decode UTF-8 using `CharsetDecoder(REPORT)` if strictness is required.
4. Check **String** length and structure against the business schema.
5. Only then forward to application logic.

### 6.2. File Uploads Should Not Decode to String by Default

Images, ZIPs, PDFs, and encrypted payloads should be handled as **bytes**; avoid:

~~~java
// COUNTER-EXAMPLE for binary files:
String fileText = new String(
        Base64.getDecoder().decode(base64),
        StandardCharsets.UTF_8);
~~~

This replaces malformed byte sequences with Unicode replacement characters, so re-encoding **corrupts the binary content**. For uploads, stream bytes to a size-bounded temporary area, then inspect file types and run security checks with proper tools.

### 6.3. Content-Type Is Not Security Proof

A client-declared `Content-Type: image/png` or filename `photo.png` can be spoofed. After Base64 decoding, validate file signatures/parsers per security policy rather than trusting extensions or `Content-Type`.

### 6.4. Canonicalization Does Not Replace Authentication

A system requiring canonical Base64 tokens can compare `reEncode(decode(input))` with `input` per padding/alphabet policy. Yet **a canonical token does not prove it was issued by a trusted system**. Digital signatures, MACs, or proper authentication are required.

## 7. Memory Limits: Why Can One Large Base64 String Cause OOM?

### 7.1. Base64 Expands Representation Size

For `n` bytes, un-wrapped padded Basic Base64 typically produces:

~~~text
encodedLength = 4 * ceil(n / 3)
~~~

Example:

~~~text
Raw binary size: 10 MiB = 10,485,760 bytes
Base64 Basic characters (with padding): 13,981,016
Roughly 33% expansion in transmitted character volume
~~~

This excludes **JSON quotes, metadata, String/object overhead, arrays, wire framing, or storage**. MIME Base64 also adds line separators.

### 7.2. Array Allocations Appear at Every Stage

An easy-to-write implementation:

~~~java
String encoded = obtainHugeString();
byte[] raw = Base64.getDecoder().decode(encoded);
String text = new String(raw, StandardCharsets.UTF_8);
~~~

This is a **memory-safety counter-example**, where `obtainHugeString()` is a placeholder name. It can simultaneously retain:

- The huge Base64 `String`.
- Temporary representation/`byte[]` used during decoding.
- The large decoded `byte[]`.
- The newly allocated `String` from those bytes.
- Additional copies inside JSON parsers, HTTP stacks, or app code.

**Do not treat `4*ceil(n/3)` as an exact heap memory estimate.** It counts Base64 characters only, not total live heap. For huge payloads, stacked copies can consume multiples of the raw payload size.

### 7.3. Memory Does Not Grow Only Because of Base64

If you decompress an archive or decode an image after Base64, the next stage can expand vastly further. Capping decoded Base64 bytes **is insufficient** to stop a small archive from expanding into gigabytes or an image with extreme dimensions.

Enforce separate budgets for:

- Encoded input size.
- Decoded byte size.
- Decompressed/parsed logical size.
- Per-record/line size.
- CPU time, recursion/depth, item count.
- Concurrent requests and total service memory budget.

## 8. Enforcing Limits Before and During Decoding

### 8.1. Check Encoded Input Length Before Large Allocations

If an endpoint receives a Base64 `String`, check `input.length()` **as soon as you have the String** to reject over-limit payloads cleanly. Still, note: once a `String` has already been materialized from an unbounded HTTP/JSON body, the app **already paid the memory cost before reaching your check**.

Configure request/body size limits at the HTTP server, gateway, or streaming parser **before** loading the whole body into a `String`.

### 8.2. Cap Decoded Bytes Before Business Processing

An example capping at 16 bytes after decoding:

~~~java
if (raw.length > 16) {
    throw new IllegalArgumentException("decoded data exceeds limit");
}
~~~

Weakness: if `raw` is already a 2 GB `byte[]`, checking `raw.length` happens too late to prevent allocation. Prefer streaming decoding and **abort as soon as the limit is exceeded**, as in the runnable Java 8 program in Section 12.

### 8.3. Estimate Size to Reject Early

For Basic Base64 with standard padding, decoded bytes are roughly `3/4` of encoded length. A conservative upper bound is:

~~~text
max decoded bytes <= 3 * ceil(encodedChars / 4)
~~~

When computing with untrusted sizes:

- Use `long` instead of `int` multiplication that can overflow.
- Avoid `encodedChars + 3` if near numeric limits.
- If MIME skips many characters, encoded input can be huge while decoded output stays tiny.
- If input uses padding or valid missing padding, exact size depends on valid trailing chars.
- Even after estimating, **still enforce limits inside the decode stream loop**, rather than relying solely on formulas.

### 8.4. Both Encoded Input Limits and Decoded Output Limits Are Needed

If you cap only output bytes while letting senders transmit giant Base64 payloads full of MIME-ignored characters, CPU/network bandwidth still gets exhausted. If you cap only encoded input yet decompress afterward, memory can explode during decompression.

A complete policy balances **encoded**, **decoded**, **decompressed** sizes, and concurrent request count. For file uploads, prefer enforcing max request body size at the ingress layer.

### 8.5. Do Not Use Base64.encodeToString on Huge Files

`Base64.getEncoder().encodeToString(bigArray)` requires both a source `byte[]` and an output `String` in RAM. For multi-GB files, reading the entire file into RAM to encode is impractical. Use stream wrappers writing to files/sockets/pipelines with bounds and backpressure.

### 8.6. Timeouts and Task Cancellation

Even when output stays under byte limits, an infinitely slow stream can tie up request threads indefinitely. Enforce timeouts, request cancellation, bounded worker pools, and I/O limits at transport/storage layers. `Base64.Decoder.wrap(InputStream)` does not impose network deadlines for you.

## 9. Base64 Streaming in Java 8

### 9.1. Encoder.wrap(OutputStream)

~~~java
try (InputStream source = Files.newInputStream(inputPath);
     OutputStream fileOutput = Files.newOutputStream(encodedPath);
     OutputStream base64Output =
             Base64.getEncoder().wrap(fileOutput)) {

    byte[] buffer = new byte[8192];
    int count;
    while ((count = source.read(buffer)) != -1) {
        base64Output.write(buffer, 0, count);
    }
}
~~~

This is an **illustrative snippet** with existing paths. `Base64.Encoder.wrap(OutputStream)` returns an output stream accepting raw bytes and writing Base64 bytes to the destination. **Closing the wrapper** is required to flush remaining bytes of the final group and emit profile padding. Closing the wrapper also closes the underlying output stream.

**Never** call `flush()` alone thinking the last block is definitely written: an encoder holding 1–2 buffered bytes requires `close` at the end.

### 9.2. Decoder.wrap(InputStream)

~~~java
try (InputStream encoded = Files.newInputStream(encodedPath);
     InputStream decoded =
             Base64.getDecoder().wrap(encoded);
     OutputStream output = Files.newOutputStream(decodedPath)) {

    byte[] buffer = new byte[8192];
    int count;
    while ((count = decoded.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

This is an **illustrative snippet** without a size limit; for untrusted data, track a `long total` counter and check before each `output.write`. `Decoder.wrap` can report malformed Base64 bytes via `IOException` on read.

### 9.3. Closing Wrappers Affects Underlying Streams

Encoder wrappers close the underlying output stream; decoder wrappers close the underlying input stream. If the caller needs to keep using the underlying stream afterward, design explicit ownership or an appropriate non-closing wrapper rather than double-closing shared streams arbitrarily.

### 9.4. Do Not Slice Base64 Chunks and Decode Separately at Arbitrary Offsets

Base64 encodes every 3 bytes into 4 characters; splitting input mid-group yields incomplete sequences and corrupts results if decoded independently.

**Right:** use one encoder/decoder stream across the entire payload to preserve group state across buffer reads. If a protocol intentionally splits into independent Base64 messages, each chunk needs its own encoder boundary and contract.

### 9.5. Do Not Treat a Base64 Decoder Stream as a Text Parser

`Base64.getDecoder().wrap(encodedInput)` yields **decoded bytes**, not Unicode chars. If the payload is UTF-8 text, layer an `InputStreamReader` with `CharsetDecoder(REPORT)` on top to decode characters, paired with byte/char limits.

Example:

~~~java
CharsetDecoder strictUtf8 =
        StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

try (InputStream encoded = Files.newInputStream(path);
     InputStream decoded = Base64.getDecoder().wrap(encoded);
     Reader text = new InputStreamReader(decoded, strictUtf8);
     BufferedReader reader = new BufferedReader(text)) {
    // Read text content, enforcing size/line limits per contract.
}
~~~

This is an **illustrative snippet** requiring `Reader`, `InputStreamReader`, `BufferedReader`, `CharsetDecoder`, and `CodingErrorAction`. A `Reader` may buffer ahead while decoding characters; therefore still enforce **byte limits upstream** when payloads are untrusted.

## 10. Bounded Streaming Decoder: Safer Pattern for Input

A simple helper can return `byte[]` **only if decoded output stays within the allowed budget**:

~~~java
static byte[] decodeWithLimit(InputStream encoded, long maxBytes)
        throws IOException {
    if (maxBytes < 0L) {
        throw new IllegalArgumentException("negative byte limit");
    }
    try (InputStream decoded = Base64.getDecoder().wrap(encoded);
         ByteArrayOutputStream output = new ByteArrayOutputStream()) {
        byte[] buffer = new byte[1024];
        long total = 0L;
        int count;
        while ((count = decoded.read(buffer)) != -1) {
            total += count;
            if (total > maxBytes) {
                throw new IOException("decoded payload exceeds limit");
            }
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    }
}
~~~

This is an **illustrative method** included in the complete program in Section 12. It checks the limit as decoded bytes are read, before writing each new chunk to `output`.

### 10.1. What Does This Pattern Protect?

- Each loop iteration reads at most 1,024 decoded bytes.
- Running `total` uses `long` and is checked against `maxBytes`.
- Exceeding the limit throws `IOException` and closes the stream.
- `try-with-resources` releases the wrapper.
- On success, returns a `byte[]` guaranteed within policy size.

### 10.2. What Does This Pattern NOT Solve Yet?

- It uses `ByteArrayOutputStream`, so it **still holds decoded bytes in memory**, bounded by `maxBytes`; suitable for **small/medium payloads**, not a substitute for file streaming.
- It **does not cap total encoded bytes** consumed from `encoded`. The HTTP/server layer must enforce a limit or wrap the source in a bounded stream.
- It **does not decompress** contents. For ZIP/GZIP, enforce decompressed limits too.
- It does not distinguish text from binary: output is `byte[]`.
- It does not perform data validation, virus scanning, signature verification, schema checks, or content-type checks.
- Setting `maxBytes` too huge relative to heap remains dangerous. Compute limits from real memory budgets and concurrency.
- `ByteArrayOutputStream.toByteArray()` normally allocates a copy of the data to return; include that copy in your memory plan.

### 10.3. For Large Payloads, Do Not Materialize a Result `byte[]`

If raw payloads can reach gigabytes, stream into a quota-enforced temporary file:

~~~java
long total = 0L;
try (InputStream source = obtainBoundedEncodedStream();
     InputStream decoded = Base64.getDecoder().wrap(source);
     OutputStream target = Files.newOutputStream(tempPath)) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = decoded.read(buffer)) != -1) {
        total += n;
        if (total > maxDecodedBytes) {
            throw new IOException("decoded payload too large");
        }
        target.write(buffer, 0, n);
    }
}
~~~

This is an **illustrative snippet** where `obtainBoundedEncodedStream()`, `tempPath`, and `maxDecodedBytes` are application-supplied. Production code must also clean up the temporary file **if an exception occurs mid-write**, limit concurrent temp files, publish/rename atomically where supported, and validate content before publishing.

### 10.4. Define the Contract When Limits Are Exceeded

For APIs, an appropriate response when a body is too large is an HTTP payload-size error or a coded business error, **stopping decoding immediately**. Never turn a size-limit `IOException` into an "empty String" and feed it downstream as valid data.

### 10.5. Cap Concurrent Requests

A 10 MiB per-request cap **does not automatically** keep a service safe if 1,000 concurrent requests hold 10 MiB payloads and multiple copies. Budget total concurrent memory, using queues/backpressure and streaming where appropriate.

## 11. Verifying Integrity and Content After Decoding

### 11.1. Base64 Has No Integrity Check

If one character in a Base64 string changes to another valid alphabet character, the decoder returns **different bytes** without throwing an exception. Thus Base64 is neither a checksum, a MAC, nor a digital signature.

When data needs integrity:

- Use a checksum/hash if only detecting non-adversarial transmission corruption.
- Use a properly designed MAC/signature to defend against tampering.
- Use TLS to protect transport; long-term stored data may also need at-rest protection.
- Never invent cryptographic schemes out of Base64.

### 11.2. Overly Permissive MIME Decoder Can Mask Bugs

For example, Basic decoder rejects whitespace, while MIME decoder skips it. If a token endpoint specifies a strict alphabet, an attacker can inject skipped characters and still have the token accepted if MIME is used. This causes **parser inconsistency** when systems evaluate tokens under differing rules.

### 11.3. Strict Charset Decoding Does Not Prove Semantic Validity

Valid well-formed UTF-8 can still contain:

- Control characters disallowed by the endpoint.
- Strings violating regex/schema rules.
- Special HTML/SQL characters requiring context-appropriate escaping/sanitization.
- Unicode confusables or differing normalization forms.

**Valid UTF-8 is only an encoding condition**; content validation needs its own policy. Never rely on `String.trim()` or lowercasing as a general security control.

### 11.4. Unicode Normalization Is a Separate Step

Two strings can look almost identical while using different code points. If business rules require canonicalization, consider `java.text.Normalizer` (e.g., `Normalizer.Form.NFC`). **Base64 and charset decoders do not apply Unicode normalization automatically.** For secure identifiers, anti-spoofing policies require more than just NFC.

### 11.5. BOM and Data Prefixes

A file with a UTF-8 BOM begins with the three bytes `EF BB BF`. Do not assume every Java parser strips BOM identically. Define whether the protocol allows a BOM and handle it explicitly at the boundary before schema parsing if needed.

For data URIs, a String like `data:image/png;base64,...` **is not a raw Base64 token**; parse and validate the scheme/media type/prefix before feeding the payload slice to the decoder. Never use careless `replaceAll("data:.*base64,","")` on untrusted input.

## 12. Complete Java 8 Program: Charset, Invalid Input, and Byte Limits

The following program self-tests:

1. Round-trip of a Vietnamese + emoji string via UTF-8 + Base64.
2. Byte length differing from UTF-16 code-unit count.
3. Wrong charset corrupting original text.
4. `new String(bytes, UTF_8)` using replacement on malformed UTF-8.
5. Strict `CharsetDecoder` rejecting malformed bytes.
6. Strict ASCII `CharsetEncoder` rejecting unrepresentable Unicode text.
7. Basic Base64 rejecting whitespace; MIME decoder accepting per profile.
8. Java decoder accepting valid unpadded Base64.
9. URL alphabet differing from Basic and needing the matching decoder.
10. Encoder stream finalizing the last block only when closed.
11. Bounded decode stream succeeding at 5 bytes and blocking above 16 bytes.
12. Size formula for 10 MiB raw Base64.

Save the whole file as **CharsetBase64LimitsDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;

public final class CharsetBase64LimitsDemo {
    private static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static byte[] decodeWithLimit(InputStream encoded, long maxBytes)
            throws IOException {
        if (maxBytes < 0L) {
            throw new IllegalArgumentException("negative byte limit");
        }
        try (InputStream decoded = Base64.getDecoder().wrap(encoded);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[1024];
            long total = 0L;
            int count;
            while ((count = decoded.read(buffer)) != -1) {
                total += count;
                if (total > maxBytes) {
                    throw new IOException("decoded payload exceeds limit");
                }
                output.write(buffer, 0, count);
            }
            return output.toByteArray();
        }
    }

    public static void main(String[] args) throws Exception {
        String original = "Xin ch\u00E0o \uD83D\uDE00";
        byte[] utf8 = original.getBytes(StandardCharsets.UTF_8);
        String base64 = Base64.getEncoder().encodeToString(utf8);
        byte[] decoded = Base64.getDecoder().decode(base64);
        System.out.println("utf8 round trip = "
                + original.equals(decodeUtf8Strict(decoded)));
        System.out.println("utf8 bytes exceed UTF16 units = "
                + (utf8.length > original.length()));
        System.out.println("wrong charset changes text = "
                + !original.equals(new String(utf8,
                        StandardCharsets.ISO_8859_1)));

        byte[] malformed = { (byte) 0xC3, (byte) 0x28 };
        String lenient = new String(malformed, StandardCharsets.UTF_8);
        System.out.println("lenient replacement = "
                + (lenient.indexOf('\uFFFD') >= 0));
        try {
            decodeUtf8Strict(malformed);
            System.out.println("strict UTF8 rejects malformed = false");
        } catch (CharacterCodingException expected) {
            System.out.println("strict UTF8 rejects malformed = true");
        }

        try {
            StandardCharsets.US_ASCII.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(original));
            System.out.println("strict ASCII rejects Unicode = false");
        } catch (CharacterCodingException expected) {
            System.out.println("strict ASCII rejects Unicode = true");
        }

        String withWhitespace = "SGV sbG8=";
        try {
            Base64.getDecoder().decode(withWhitespace);
            System.out.println("basic Base64 rejects whitespace = false");
        } catch (IllegalArgumentException expected) {
            System.out.println("basic Base64 rejects whitespace = true");
        }
        System.out.println("MIME ignores whitespace = "
                + "Hello".equals(new String(
                        Base64.getMimeDecoder().decode(withWhitespace),
                        StandardCharsets.US_ASCII)));
        System.out.println("missing Base64 padding accepted = "
                + "Hello".equals(new String(
                        Base64.getDecoder().decode("SGVsbG8"),
                        StandardCharsets.US_ASCII)));

        byte[] rawBinary = {(byte) 0xFB, (byte) 0xFF, (byte) 0xEF};
        String urlToken = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(rawBinary);
        System.out.println("URL alphabet token = " + urlToken);
        System.out.println("URL round trip = "
                + Arrays.equals(rawBinary,
                        Base64.getUrlDecoder().decode(urlToken)));
        try {
            Base64.getDecoder().decode(urlToken);
            System.out.println("basic decoder rejects URL token = false");
        } catch (IllegalArgumentException expected) {
            System.out.println("basic decoder rejects URL token = true");
        }

        ByteArrayOutputStream encodedOutput = new ByteArrayOutputStream();
        try (OutputStream wrapping =
                     Base64.getEncoder().wrap(encodedOutput)) {
            wrapping.write("Hello".getBytes(StandardCharsets.US_ASCII));
        }
        System.out.println("stream encoder closed = "
                + "SGVsbG8=".equals(encodedOutput.toString("US-ASCII")));
        byte[] small = decodeWithLimit(new ByteArrayInputStream(
                encodedOutput.toByteArray()), 5L);
        System.out.println("bounded decode = "
                + "Hello".equals(new String(small,
                        StandardCharsets.US_ASCII)));
        byte[] tooLarge = new byte[17];
        byte[] encodedLarge = Base64.getEncoder().encode(tooLarge);
        try {
            decodeWithLimit(new ByteArrayInputStream(encodedLarge), 16L);
            System.out.println("decoded size limit enforced = false");
        } catch (IOException expected) {
            System.out.println("decoded size limit enforced = true");
        }

        long rawLength = 10L * 1024L * 1024L;
        long encodedLength = 4L * ((rawLength + 2L) / 3L);
        System.out.println("10MiB encoded chars = " + encodedLength);
    }
}
~~~

Compile with a JDK supporting Java 8 target:

~~~bash
javac --release 8 CharsetBase64LimitsDemo.java
java CharsetBase64LimitsDemo
~~~

On JDK 8, run `javac CharsetBase64LimitsDemo.java`. The source uses only APIs available in Java 8. On newer JDKs, the compiler may warn that target 8 is older; the demonstrated APIs themselves remain supported.

**Verified stdout:**

~~~text
utf8 round trip = true
utf8 bytes exceed UTF16 units = true
wrong charset changes text = true
lenient replacement = true
strict UTF8 rejects malformed = true
strict ASCII rejects Unicode = true
basic Base64 rejects whitespace = true
MIME ignores whitespace = true
missing Base64 padding accepted = true
URL alphabet token = -__v
URL round trip = true
basic decoder rejects URL token = true
stream encoder closed = true
bounded decode = true
decoded size limit enforced = true
10MiB encoded chars = 13981016
~~~

### 12.1. Explaining the UTF-8 Results

`original` contains Vietnamese text and an emoji via Unicode escapes so the source file can be saved as pure ASCII and still compile/run cleanly. `String.length()` counts UTF-16 units, while UTF-8 encoding yields a different byte count. Using UTF-8 in both directions with Base64 purely transporting bytes yields `true` for round-trip.

Using `ISO_8859_1` to decode `original`'s UTF-8 bytes maps each byte differently, yielding a String unequal to the original; the program prints `wrong charset changes text = true`.

### 12.2. Explaining Malformed Bytes

Sequence `C3 28` is invalid UTF-8. Constructor `new String(malformed, UTF_8)` uses replacement, so the result contains U+FFFD. The strict decoder with `REPORT` throws `CharacterCodingException`, printing `true` when caught. Which behavior is appropriate depends on the input data specification.

### 12.3. Explaining the ASCII Encoder

Text with Vietnamese/emojis cannot be encoded completely in ASCII. An encoder configured with `REPORT` rejects it instead of substituting unrepresentable characters, printing `strict ASCII rejects Unicode = true`.

### 12.4. Explaining Base64 Variants

`"SGV sbG8="` contains a space, so Basic decoder rejects it while MIME decoder ignores the space and recovers "Hello". `"SGVsbG8"` omits padding yet is valid under Java 8's decoder and also yields "Hello".

The three bytes `FB FF EF` produce URL-safe token `-__v`. `Base64.getUrlDecoder` restores exact bytes; Basic decoder rejects the token due to `-`/`_`.

### 12.5. Why Close the Encoder Stream?

`Base64.getEncoder().wrap` buffers incomplete 3-byte groups. When the wrapper is closed, it emits remaining output and padding; "Hello" encodes properly to `SGVsbG8=`. Calling only `flush` instead of `close` at the end of a payload can leave the final block incomplete.

### 12.6. Capping Decoded Bytes

`decodeWithLimit(...,5L)` accepts "Hello" at exactly 5 bytes. When the decoder processes 17 bytes under a 16-byte policy, the helper throws `IOException`. It stops once the limit is exceeded rather than returning a 17-byte `byte[]` **from the helper**, even though the test itself allocated 17 bytes in memory as a test fixture.

### 12.7. Base64 Size Expansion

10 MiB = 10,485,760 raw bytes. `4 * ((n+2)/3)` using `long` arithmetic yields `13,981,016` padded Basic Base64 characters. In an HTTP JSON request, total memory/network footprint also includes metadata, quotes, parser copies, and concurrency overhead.

## 13. Common Mistakes and Fixes

### Mistake 1 — Thinking Base64 Encodes Characters

Base64 maps **bytes ↔ Base64 characters**, knowing nothing of text charsets. **Fix:** choose UTF-8 before encoding Strings and after decoding bytes.

### Mistake 2 — Using Default Charset Across System Boundaries

`getBytes()` and `new String(bytes)` without an explicit charset. **Fix:** pass `StandardCharsets.UTF_8` or the agreed protocol charset.

### Mistake 3 — Using `new String(decodedBase64,UTF_8)` for Images/ZIPs

Binary payloads can contain invalid UTF-8 sequences that get replaced. **Fix:** keep binary bytes for parsers/file writers.

### Mistake 4 — Assuming Valid Base64 Means Valid UTF-8

False. **Fix:** run strict UTF-8 validation separately if the content contract specifies UTF-8 text.

### Mistake 5 — Thinking `new String(bytes,Charset)` Throws on Malformed Input

It uses replacement per contract. **Fix:** use `CharsetDecoder(REPORT)` when rejection is required.

### Mistake 6 — Using REPLACE in Security Validation

Malformed input can turn into replacement characters and bypass unexpected checks. **Fix:** reject malformed/unmappable bytes before domain validation.

### Mistake 7 — Using IGNORE to "Fix" Bad Input

Dropping bytes can silently mutate text and collide identities. **Fix:** use `IGNORE` only when business rules explicitly allow data loss.

### Mistake 8 — Encoding Unicode to ASCII Expecting Lossless Round-Trips

ASCII cannot represent Vietnamese or emojis. **Fix:** use UTF-8, or a strict `CharsetEncoder` if the charset is fixed.

### Mistake 9 — Sharing a `CharsetDecoder` Instance Across Threads

Decoders are stateful and not thread-safe. **Fix:** allocate per operation or synchronize/pool properly.

### Mistake 10 — Using Base64 MIME Decoder for Strict Token Syntax

MIME ignores non-alphabet characters, potentially accepting bad tokens. **Fix:** use matching Basic/URL decoders and add canonical checks when required.

### Mistake 11 — Assuming Basic Decoder Always Requires Padding

Java's decoder allows valid unpadded trailing units. **Fix:** if the contract demands canonical padding, validate separately.

### Mistake 12 — Passing URL Tokens to the Basic Decoder

`-` and `_` differ from `+`/`/`. **Fix:** pair matching encoder and decoder variants.

### Mistake 13 — Confusing Base64 Errors with Charset Errors

Invalid Base64 throws `IllegalArgumentException`; Base64-valid bytes may still fail strict UTF-8 decoding. **Fix:** separate error layers and log at the proper boundary.

### Mistake 14 — Using Base64 as Encryption

Anyone with the token can decode it. **Fix:** use TLS, encryption, and authentication/MAC/signatures for security.

### Mistake 15 — Trusting a Valid Token Proves Declared `Content-Type`

Clients can lie about media types. **Fix:** validate file signatures/schemas/parsers after decoding.

### Mistake 16 — Leaving HTTP Request Body Unbounded Before Materializing String

By the time `String.length()` is checked, memory is already consumed. **Fix:** configure max body limits at transport/gateway layers.

### Mistake 17 — Checking `raw.length` After Decoding a Giant Payload

Allocation already happened. **Fix:** stream decode, check bounds inside the loop, reject early.

### Mistake 18 — Capping Only Decoded Bytes Without Capping Encoded Bytes

MIME can skip vast amounts of junk; CPU and network still get burned. **Fix:** enforce both limits at the right layers.

### Mistake 19 — Capping Base64 Bytes Without Capping Decompression

A tiny archive can decompress massively. **Fix:** enforce limits on decompressed size, entry count, and depth.

### Mistake 20 — Measuring Heap Usage as `encodedLength * 1`

Strings, arrays, copies, parsers, and object overhead multiply memory use. **Fix:** benchmark memory under realistic runtimes and concurrency budgets.

### Mistake 21 — Failing to Close the Base64 Encoder Stream

The last 1–2 bytes may never be emitted or padded. **Fix:** close the wrapper at the end of the payload.

### Mistake 22 — Failing to Close the Decoder InputStream

Leaks resources from the underlying stream. **Fix:** use `try-with-resources` and clear ownership.

### Mistake 23 — Encoding/Decoding Arbitrary Chunks Independently

Base64 groups 3 bytes ↔ 4 chars; slicing mid-group breaks output. **Fix:** keep one encoder/decoder stream end-to-end.

### Mistake 24 — Using `ByteArrayOutputStream` and Calling It Zero-RAM

`ByteArrayOutputStream` keeps bytes on the heap. **Fix:** use bounded in-memory buffers for small payloads and stream-to-file for large ones.

### Mistake 25 — Wrapping `InputStreamReader` Without a Decoded Byte Limit

Readers buffer internally and can consume excessive resources. **Fix:** enforce byte bounds on the decoded stream before charset decoding.

### Mistake 26 — Relying on UTF-8 Decoding to Normalize Unicode

Decoders map bytes to code points without applying NFC automatically. **Fix:** define normalization/identifier policies separately if needed.

### Mistake 27 — Thinking Base64 Provides Integrity Checks

A modified token can still decode cleanly. **Fix:** use checksums/MACs/signatures per security goals.

### Mistake 28 — Swallowing `CharacterCodingException` and Returning Empty String

Turns invalid input into valid empty data. **Fix:** classify input errors and halt domain processing.

### Mistake 29 — Using `int` for All Size Estimations

Multiplications can overflow. **Fix:** use `long` and overflow-safe threshold arithmetic.

### Mistake 30 — Leaving Concurrency Unbounded

10 MiB per request multiplied by 1,000 concurrent requests can exhaust RAM. **Fix:** enforce backpressure, bounded concurrency, and resource budgets.

### Mistake 31 — Using the Wrong Charset to Convert Base64 Strings to Bytes

Valid Base64 alphabets are ASCII. **Fix:** for text tokens, use profile-appropriate String decoders or `US_ASCII` after validation, never platform defaults.

### Mistake 32 — Using `Base64.getMimeDecoder()` for "Slightly Dirty Inputs"

Ignoring random characters can mask tampered data. **Fix:** use MIME only when the protocol is MIME.

### Mistake 33 — Neglecting Temporary File Cleanup on Decode Failure

Oversized or invalid uploads leave orphaned files. **Fix:** delete/quarantine in catch/finally and publish atomically only after full validation.

### Mistake 34 — Confusing Base64 Encoded Size with Decoded Size

Base64 is ~33% larger than raw bytes; picking the wrong limit direction wrongly accepts or rejects payloads. **Fix:** specify limits with explicit units and pipeline stages.

### Mistake 35 — Using `String.length` as Unicode Code Point Count

Emojis can use surrogate pairs. **Fix:** use `codePointCount` for code points, or encode with the target charset and measure bytes when byte limits apply.

## 14. Checklist for Designing a Base64-Accepting Endpoint

| Question | Right Guidance |
| --- | --- |
| Is the payload binary or UTF-8 text? | Decide before decoding to String |
| Does the protocol require Basic, URL, or MIME? | Pick the matching decoder |
| Is padding or canonical form required? | Validate explicitly rather than relying on lenient defaults |
| What is the maximum request body size? | Cap before parsing JSON/Strings |
| What is the maximum encoded Base64 size? | Cap characters/bytes at transport |
| What is the maximum decoded payload size? | Bounded streaming |
| Is decompression performed after decoding? | Cap decompressed bytes and entry counts |
| Is well-formed UTF-8 required? | `CharsetDecoder(REPORT)` |
| Are replacement characters allowed? | Explicit `REPLACE` policy |
| Is dropping invalid bytes allowed? | Use `IGNORE` only if domain allows it |
| Is Unicode normalization needed? | Define separately |
| Is binary file-type validation needed? | Inspect parser/magic bytes |
| Are checksums, signatures, or authentication needed? | Enforce at proper security layer |
| Is there a data URI prefix? | Parse prefix safely before decoding |
| Are temp files created? | Clean up and publish atomically |
| Is there risk of retaining multiple byte copies? | Measure heap/allocations on real workloads |
| Are many requests concurrent? | Concurrency and backpressure budgets |
| Are timeouts/network cancellations handled? | Enforce at transport/worker layers |
| Are sensitive inputs logged? | Never log raw tokens or payloads |
| Are errors categorized clearly? | Syntax vs. charset vs. size vs. domain |

### 14.1. Minimum Test Matrix

1. ASCII string UTF-8/Base64 round-trip.
2. Vietnamese and emoji string round-trip.
3. Empty input and empty output per contract.
4. Invalid Base64 alphabet characters under Basic.
5. URL-safe alphabet with matching URL decoder.
6. MIME line breaks in valid MIME cases.
7. Missing padding and malformed padding.
8. Valid Base64 containing malformed UTF-8 bytes.
9. Valid UTF-8 text violating business schema.
10. Unencodable Unicode rejected by strict ASCII encoder.
11. Malformed surrogates in Java Strings.
12. Encoded input at exact threshold and threshold + 1 char.
13. Decoded bytes at exact threshold and threshold + 1 byte.
14. Input stream ending on 3-byte boundary and with 1–2 trailing bytes.
15. Encoder wrapper close finalizing padded output.
16. Decoder wrapper throwing `IOException` on read errors.
17. Slow data sources or request cancellations.
18. High concurrency and memory budget tests.
19. Decompression bombs / huge image dimensions downstream.
20. Cleanup after size-limit exceeded or validation failure.
21. Verifying raw tokens and secrets are not logged.
22. Verifying canonical representation if mandated by protocol.

## 15. Self-Test Exercises and Answers

**Q1.** Is Base64 the same as UTF-8?

**Answer:** No. Base64 converts bytes to ASCII characters and back; UTF-8 converts Unicode Strings to bytes and back.

**Q2.** Why must `StandardCharsets.UTF_8` be specified when encoding/decoding text?

**Answer:** To avoid relying on default charsets and preserve consistency between producer and consumer, especially for Vietnamese characters and emojis.

**Q3.** Does `String.length()` equal the number of UTF-8 bytes?

**Answer:** No. `String.length` counts UTF-16 code units; UTF-8 byte lengths vary per code point.

**Q4.** What does `Base64.getDecoder().decode("SGV sbG8=")` do?

**Answer:** Throws `IllegalArgumentException`, because the Basic decoder rejects spaces outside its alphabet.

**Q5.** What does `Base64.getMimeDecoder()` do on the same String?

**Answer:** Ignores the space per MIME decoder behavior and decodes to "Hello".

**Q6.** Does `Base64.getDecoder()` always reject input missing padding?

**Answer:** No. Javadoc allows final units of 2 or 3 valid data characters without padding.

**Q7.** Where do Basic and URL Base64 alphabets differ?

**Answer:** Basic uses `+` and `/`, whereas URL-safe uses `-` and `_`.

**Q8.** Does valid Base64 guarantee valid UTF-8 bytes?

**Answer:** No. Arbitrary binary payloads can encode/decode cleanly as Base64 yet fail strict UTF-8 decoding.

**Q9.** Does `new String(malformedBytes,UTF_8)` always throw?

**Answer:** No. The `Charset` overload uses replacement on malformed/unmappable bytes.

**Q10.** When malformed UTF-8 must be rejected, what should you use?

**Answer:** `StandardCharsets.UTF_8.newDecoder().onMalformedInput(REPORT).onUnmappableCharacter(REPORT)` to decode a `ByteBuffer`.

**Q11.** Does `CharsetDecoder` created via `newDecoder()` default to `REPORT` or `REPLACE`?

**Answer:** `REPORT`, unlike convenience methods that replace invalid input.

**Q12.** What happens when encoding Vietnamese text to `US_ASCII`?

**Answer:** It cannot be represented completely; `getBytes(US_ASCII)` replaces unsupported characters, while `CharsetEncoder(REPORT)` rejects it.

**Q13.** Are charset encoders/decoders thread-safe to share?

**Answer:** `CharsetDecoder`/`CharsetEncoder` are stateful engines and not thread-safe; never share one mutable instance without synchronization.

**Q14.** Why does 10 MiB raw data become ~13.98 million characters in Base64?

**Answer:** Padded Basic Base64 emits 4 characters per 3-byte group via `4*ceil(n/3)`; 10 MiB yields 13,981,016 characters.

**Q15.** Why is checking `raw.length` after decoding insufficient to stop OOM?

**Answer:** Because the oversized `byte[]` was already allocated before the check. Stream-decode and abort as soon as the limit is crossed.

**Q16.** Does `ByteArrayOutputStream` in bounded decoding keep data on the heap?

**Answer:** Yes, though bounded by a small, sensible `maxBytes`; for large payloads, stream to a file.

**Q17.** Why must `Base64.Encoder.wrap(OutputStream)` be closed?

**Answer:** To flush trailing bytes, emit complete padding, and release the underlying stream.

**Q18.** Can arbitrary Base64 chunks be decoded individually with `Decoder.decode` and concatenated?

**Answer:** Unsafe if cut mid-4-char-group; use a single stateful stream decoder.

**Q19.** Is capping Base64 decoded bytes enough to prevent ZIP bombs?

**Answer:** No. You must also cap **decompressed** size, entry counts, depth, and parser resources.

**Q20.** Does Base64 prove a payload is authenticated?

**Answer:** No. Use MACs, signatures, or proper authentication mechanisms.

**Q21.** Does a valid UTF-8 String automatically satisfy Unicode NFC normalization?

**Answer:** No. Normalization is a separate step per application policy.

**Q22.** When using the MIME decoder, do you still need to cap encoded input?

**Answer:** Yes. MIME skips non-alphabet characters; small decoded output does not prevent huge inputs from wasting CPU and network bandwidth.

## 16. Summary

- **Charsets, Base64, and resource limits are three distinct concerns.** UTF-8 encodes Unicode Strings into bytes; Base64 encodes bytes into ASCII text; memory/I/O limits apply in both directions.
- **`StandardCharsets.UTF_8` must be explicit** whenever protocols specify UTF-8. Default charsets and charset mismatches are common bug sources, not Base64 bugs.
- **Basic, URL-safe, and MIME Base64 have different parser rules.** Basic/URL reject non-alphabet characters; MIME ignores many of them. Java decoders accept valid missing trailing padding.
- **Base64 decode success does not prove valid UTF-8.** Use strict `CharsetDecoder(REPORT)` when input must be well-formed instead of relying on `new String`'s replacement behavior.
- **Encoding can fail too:** when text cannot be represented in ASCII or restricted charsets, strict `CharsetEncoder(REPORT)` rejects it instead of silently losing data.
- **Base64 expands transmitted size by roughly one third**, and actual memory footprint can be higher due to Strings, byte arrays, and copies. Avoid reading large files into RAM when streaming works.
- **Cap both encoded bodies and decoded bytes**, plus decompressed/parsed outputs; apply streaming, backpressure, and concurrency limits.
- **Close Base64 streaming encoders** to flush final output; decoder streams need `try-with-resources` to close underlying resources cleanly.
- **Base64 is not encryption, integrity, or authentication.** File types, Unicode normalization, schemas, TOCTOU, security, and trust boundaries must be handled separately.
- **The runnable Java 8 demo verified** round-trips, malformed UTF-8, strict encoders, Base64 variants, bounded streaming, and size calculations. These APIs continue to apply in modern JDKs.

### Official References

- [Oracle Java SE 8 — Base64](https://docs.oracle.com/javase/8/docs/api/java/util/Base64.html)
- [Oracle Java SE 8 — Base64.Decoder](https://docs.oracle.com/javase/8/docs/api/java/util/Base64.Decoder.html)
- [Oracle Java SE 8 — Base64.Encoder](https://docs.oracle.com/javase/8/docs/api/java/util/Base64.Encoder.html)
- [Oracle Java SE 8 — CharsetDecoder](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/CharsetDecoder.html)
- [Oracle Java SE 8 — CharsetEncoder](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/CharsetEncoder.html)
- [Oracle Java SE 8 — CodingErrorAction](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/CodingErrorAction.html)
- [Oracle Java SE 8 — StandardCharsets](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/StandardCharsets.html)
- [Oracle Java SE 8 — String](https://docs.oracle.com/javase/8/docs/api/java/lang/String.html)
- [Oracle Java SE 8 — InputStreamReader](https://docs.oracle.com/javase/8/docs/api/java/io/InputStreamReader.html)
- [Oracle Java SE 8 — ByteArrayOutputStream](https://docs.oracle.com/javase/8/docs/api/java/io/ByteArrayOutputStream.html)
- [Oracle Java SE 26 — Base64](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html)
- [Oracle Java SE 26 — CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html)
