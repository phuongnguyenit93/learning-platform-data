# Stream Wrappers for Encoding and Decoding Base64 Data in Java

Within **Strings and Base64**, two important APIs are **`Base64.Encoder.wrap(OutputStream)`** and **`Base64.Decoder.wrap(InputStream)`**. They turn an ordinary stream into one that encodes or decodes Base64 **on the fly as data flows through**, making them ideal for transferring files, handling attachments, reading binary data from I/O sources, and storing content across text-only channels.

Unlike `encodeToString(byte[])` or `decode(String)`, these two `wrap` methods do not require buffering the entire payload into an in-memory array before processing. However, they carry rules that are easy to overlook: **encoder wraps an output stream, decoder wraps an input stream; the encoder must be closed to flush trailing bytes and padding; closing a wrapper closes the underlying stream; decoder streams report errors via `IOException`; and Basic, URL, and MIME cannot be swapped arbitrarily**.

This lesson covers Base64 fundamentals, wrapper directions, chunked copying, choosing alphabets, charsets, stream ownership, flush/close semantics, malformed-format scenarios, resource bounds, and a standalone **JDK 17+** Java program with verified stdout. The Base64 APIs are supported Java 8 APIs; JDK 9+ utilities are explicitly noted where used.

## 1. Base64 Is Byte-to-Character Encoding, Not Security Encryption

Base64 represents binary data using a 64-character alphabet. Every 3 bytes (24 bits) map to 4 Base64 characters. For incomplete trailing groups, the encoder appends `=` by default to pad to four characters.

~~~text
Raw bytes:   M      -> Base64: TQ==
Raw bytes:   Ma     -> Base64: TWE=
Raw bytes:   Man    -> Base64: TWFu
Raw bytes:   Many   -> Base64: TWFueQ==
~~~

Storage cost of padded Basic Base64 is typically `4 * ceil(n / 3)` ASCII character bytes for `n` raw bytes, excluding line breaks if using MIME. For large payloads, output grows by roughly one third. Base64 **is not compression, hashing, encryption, or signing**. Anyone who obtains a Base64 string can decode it without a key.

Base64 is useful when a format or protocol requires text data, yet you should not add Base64 to every binary HTTP body when the channel already supports raw bytes. Integrity, authentication, and transport confidentiality require appropriate mechanisms such as checksums/MACs/signatures, authentication, and TLS.

## 2. Two Wrapper Directions to Understand Precisely

### 2.1. Encoding Writes Raw Bytes Into a Wrapped OutputStream

~~~text
InputStream containing raw bytes
            |
            | copy bytes
            v
OutputStream wrapped via Base64.Encoder.wrap(...)
            |
            | writes Base64 character bytes
            v
Destination OutputStream: file, socket, buffer ...
~~~

Method:

~~~java
OutputStream encoded = Base64.getEncoder().wrap(target);
~~~

Here `target` is an existing `OutputStream`. The caller writes **raw bytes** into `encoded.write(...)`. The encoder does not require the caller to slice bytes in groups of three; it buffers leftover state across writes and emits Base64 to `target`.

~~~java
ByteArrayOutputStream result = new ByteArrayOutputStream();
try (OutputStream out = Base64.getEncoder().wrap(result)) {
    out.write("Man".getBytes(StandardCharsets.US_ASCII));
}
String ascii = result.toString(StandardCharsets.US_ASCII);
// ascii == "TWFu"
~~~

This is a method-body snippet importing `java.io.*`, `java.util.Base64`, and `java.nio.charset.StandardCharsets`. `ByteArrayOutputStream` demonstrates small data; large-file streaming should use `Files.newOutputStream`.

### 2.2. Decoding Reads Raw Bytes from a Wrapped InputStream

~~~text
Source InputStream containing Base64 characters
            |
            v
InputStream wrapped via Base64.Decoder.wrap(...)
            |
            | reads original binary bytes
            v
Destination OutputStream: file, buffer, socket ...
~~~

Method:

~~~java
InputStream decoded = Base64.getDecoder().wrap(source);
~~~

`source` is an `InputStream` supplying **Base64 character bytes**, not raw bytes.

~~~java
byte[] base64 = "TWFu".getBytes(StandardCharsets.US_ASCII);
try (InputStream in = Base64.getDecoder().wrap(
        new ByteArrayInputStream(base64))) {
    byte[] raw = in.readAllBytes();
    System.out.println(new String(raw, StandardCharsets.US_ASCII));
}
~~~

Stdout is `Man`. This snippet uses `readAllBytes` from JDK 9+, suitable only for small, bounded payloads. When handling large files, copy from the decoder stream to the target using a buffer.

### 2.3. API Distinction Table

| Goal | Source | Wrapper / API | Usage | Result |
|---|---|---|---|---|
| Stream encode | Raw bytes | `Encoder.wrap(OutputStream)` | `write(raw)` | Base64 bytes to destination output |
| Stream decode | Base64 ASCII bytes | `Decoder.wrap(InputStream)` | `read(decoded)` | Raw bytes from wrapper |
| Small-data encode | `byte[]` | `encodeToString(bytes)` | Returns a string | Base64 String |
| Small-data decode | `String` | `decode(text)` | Returns an array | Raw `byte[]` |

There is no `Base64.Encoder.wrap(InputStream)` or `Base64.Decoder.wrap(OutputStream)` method in `java.util.Base64`. Moreover, "Stream" here means `java.io.InputStream/OutputStream`, **distinct from** `java.util.stream.Stream<T>`.

## 3. Three Base64 Families by Protocol

Java provides Basic, URL-safe, and MIME. Encoder and decoder must match the actual data format rather than being chosen arbitrarily.

| Variant | Encoder | Decoder | Characteristics |
|---|---|---|---|
| Basic | `getEncoder()` | `getDecoder()` | Alphabet `A–Z a–z 0–9 + /`, no automatic line breaks |
| URL/filename-safe | `getUrlEncoder()` | `getUrlDecoder()` | Replaces `+`/`/` with `-`/`_`, no automatic line breaks |
| MIME | `getMimeEncoder()` | `getMimeDecoder()` | Wraps max 76 chars/line with CRLF; decoder tolerates non-alphabet chars |

### 3.1. Basic

~~~java
Base64.Encoder encoder = Base64.getEncoder();
Base64.Decoder decoder = Base64.getDecoder();
~~~

Basic encoder inserts no line breaks. **Basic decoder rejects non-alphabet characters**, including MIME newlines. It fits protocols requiring unbroken single-line Base64, not MIME line-wrapped inputs.

### 3.2. URL-Safe and No Padding

~~~java
Base64.Encoder encoder =
        Base64.getUrlEncoder().withoutPadding();
Base64.Decoder decoder = Base64.getUrlDecoder();
~~~

For example, bytes `0xFB 0xFF` URL-safe encode to `-_8` when unpadded; the Basic equivalent is `+/8=`. `withoutPadding()` only omits trailing `=` where needed without altering the alphabet. Java decoders accept valid unpadded final groups, yet the **receiving protocol contract** may require or forbid padding. Agree on that upfront, especially in tokens and URLs.

### 3.3. MIME and Line Breaks

~~~java
Base64.Encoder encoder = Base64.getMimeEncoder();
Base64.Decoder decoder = Base64.getMimeDecoder();
~~~

Default MIME encoder wraps lines after at most 76 characters using `\r\n` between lines, with no trailing line break at the end. MIME decoder **skips line separators and other non-Base64 characters**, so it accepts inputs that Basic decoder rejects.

**Security implication:** if a protocol demands strict Base64, never use the MIME decoder merely to avoid input errors. Skipping invalid characters can mask tampered or off-spec data. Use MIME only when the source format is **genuinely** MIME.

## 4. The Encoder Must Be Closed to Finalize Data

Base64 encoding must finalize trailing 1- or 2-byte groups when input size is not divisible by 3. Writing and discarding the wrapper without closing can leave an incomplete group buffered internally and unwritten.

~~~java
ByteArrayOutputStream output = new ByteArrayOutputStream();
try (OutputStream b64 = Base64.getEncoder().wrap(output)) {
    b64.write('M');
}
String encoded = output.toString(StandardCharsets.US_ASCII);
// "TQ=="
~~~

**Closing the encoder wrapper** flushes remaining bytes/padding and **closes the underlying `OutputStream`**. Oracle recommends closing the wrapper promptly after use.

### 4.1. flush Does Not Mean Finalize

`flush()` pushes currently available output downstream per stream contract, yet cannot signal "end of Base64 stream" to emit padding for an incomplete final group. Therefore, **never use `flush()` instead of `close()`** at the end of a Base64 message.

### 4.2. One Wrapper for the Entire Message

Wrong:

~~~java
for (byte[] chunk : chunks) {
    try (OutputStream b64 = Base64.getEncoder().wrap(target)) {
        b64.write(chunk);
    }
}
~~~

This is a **counter-example snippet** with application-defined `chunks`/`target`. Each chunk gets finalized/padded as its own message; furthermore, the first `close` may close `target`. Concatenating mid-stream padded fragments is not equivalent to encoding the whole file as one stream.

Right:

~~~java
try (OutputStream b64 = Base64.getEncoder().wrap(target)) {
    for (byte[] chunk : chunks) {
        b64.write(chunk);
    }
}
~~~

Create the wrapper once, write each chunk, and close **after the final chunk**. The encoder tracks leftover byte groups across `write` calls. For files, `InputStream.transferTo(b64)` can replace the manual loop.

### 4.3. Final Groups and Padding

| Raw byte count | Example | Basic Base64 |
|---|---|---|
| 0 | Empty | Empty |
| 1 | `M` | `TQ==` |
| 2 | `Ma` | `TWE=` |
| 3 | `Man` | `TWFu` |
| 4 | `Many` | `TWFueQ==` |

When `withoutPadding` is used, trailing `=` signs are omitted per convention without changing full-group encodings.

## 5. Stream Ownership: Closing the Wrapper Closes the Underlying Stream

This is a critical operational consideration.

- `Encoder.wrap(OutputStream)` returns a stream whose `close()` **closes the underlying output**.
- `Decoder.wrap(InputStream)` returns a stream whose `close()` **closes the underlying input**.
- The decoder is a real `InputStream`, so `read` failures can throw `IOException` and it must be closed to release resources.

~~~text
encoded.close()
  -> emits trailing bytes/padding
  -> closes wrapped raw output

decoded.close()
  -> closes wrapped raw input
~~~

If your method created the file input/output for a single operation, having the wrapper close it when finished makes sense. If a framework or caller still needs the socket or HTTP response stream afterward, **do not close it casually**. Specify stream ownership, message completion boundaries, and lifecycle preservation; avoid ad-hoc "non-closing" adapters that forget to finalize the encoder.

### 5.1. With Method-Created Output Files

~~~java
try (InputStream raw = Files.newInputStream(sourcePath);
     OutputStream encoded = Base64.getEncoder().wrap(
             Files.newOutputStream(destPath))) {
    raw.transferTo(encoded);
}
~~~

This Java 17+ snippet sits inside a method declaring `throws IOException`, requiring `Path` and `Files`. The encoded wrapper owns the output file; closing it after `transferTo` finishes finalizes and closes the file. Raw input closes separately.

### 5.2. With Method-Created Input Files

~~~java
try (InputStream decoded = Base64.getDecoder().wrap(
             Files.newInputStream(encodedPath));
     OutputStream target = Files.newOutputStream(decodedPath)) {
    decoded.transferTo(target);
}
~~~

This Java 17+ snippet closes `target` and the `decoded` wrapper upon exit. `Decoder.close` closes the underlying input file. Content written to `target` is **original binary bytes**, not Base64 characters.

### 5.3. Avoid Managing Raw and Wrapper as Two Unnecessarily Independent Resources

~~~java
try (OutputStream raw = Files.newOutputStream(path);
     OutputStream encoded = Base64.getEncoder().wrap(raw)) {
    encoded.write(data);
}
~~~

For standard file streams, closing multiple times usually causes no harm, yet this code lets the wrapper close `raw` and then `try-with-resources` closes `raw` **a second time**. With custom streams, double-closing can trigger side effects. Constructing the raw stream directly inside `wrap` clarifies ownership and reduces risk.

## 6. Streaming Encoding and Decoding of Large Files

Suppose we have `Path inputFile` (binary file), `Path encodedFile` (Base64 ASCII), and `Path decodedFile` (restored file).

### 6.1. Streaming Encode

~~~java
void encodeFile(Path inputFile, Path encodedFile)
        throws IOException {
    try (InputStream raw = Files.newInputStream(inputFile);
         OutputStream encoded = Base64.getEncoder().wrap(
                 Files.newOutputStream(encodedFile))) {
        raw.transferTo(encoded);
    }
}
~~~

This is a Java 17+ method requiring `java.io.*`, `java.nio.file.*`, and `java.util.Base64`. `transferTo` (since Java 9) copies from `raw` to EOF and returns raw bytes copied. When the scope exits, `encoder.close` finalizes trailing bytes and padding.

### 6.2. Streaming Decode

~~~java
void decodeFile(Path encodedFile, Path decodedFile)
        throws IOException {
    try (InputStream decoded = Base64.getDecoder().wrap(
                 Files.newInputStream(encodedFile));
         OutputStream raw = Files.newOutputStream(decodedFile)) {
        decoded.transferTo(raw);
    }
}
~~~

Output contains original bytes—such as PDF, ZIP, image, or file data—not a Java `String`. Never convert binary data to text via `new String(...)` mid-pipeline; charset translation can corrupt bytes.

### 6.3. If Still Running Java 8

`Base64.Encoder.wrap` and `Base64.Decoder.wrap` exist in Java 8, whereas `InputStream.transferTo` arrived in Java 9. On Java 8, replace `transferTo` with:

~~~java
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    output.write(buffer, 0, count);
}
~~~

This is a **code snippet** using initialized `InputStream input` and `OutputStream output`. Copying with a byte buffer does not require manual 3-byte grouping: the Base64 wrapper keeps state across `write`/`read` calls. Standard blocking streams like file streams follow blocking read contracts; for custom streams that can return 0, handle according to their contract to avoid busy loops.

### 6.4. Do Not Overwrite the File Currently Being Read

Opening `decodedFile` at the same path as `encodedFile` can truncate the output before input finishes reading. Check paths, overwrite policies, file permissions, and rename safety; use a temporary file for sensitive outputs.

## 7. Decode Errors: Exception Types and Partial Output

Decoders report errors differently depending on the call pattern:

| Decode API | Input | Invalid Base64 Error |
|---|---|---|
| `decode(String)` | Whole string | `IllegalArgumentException` |
| `decode(byte[])` | Whole array | `IllegalArgumentException` |
| `decode(ByteBuffer)` | Buffer | `IllegalArgumentException` |
| `Decoder.wrap(InputStream)` | Stream, error during read | `IOException` |

Example:

~~~java
try (InputStream decoded =
        Base64.getDecoder().wrap(encodedInput)) {
    decoded.transferTo(rawOutput);
} catch (IOException ex) {
    // Read/decode/write failure: do not publish partial output.
    reportError(ex);
}
~~~

This is an **illustrative snippet** with application-defined `encodedInput`, `rawOutput`, and `reportError`. Failures can stem from Base64 syntax, network/file input, or the output sink. Do not catch only `IllegalArgumentException` when reading through a decoder wrapper.

### 7.1. Partial Output May Already Be Written Before Failure

If the decoder emits 10 MB before hitting a bad character, the open output file may already contain 10 MB of incomplete data. Best practice for production data:

1. Decode into a **temporary file** with a size limit.
2. Rename/commit the file only after decoding reaches the protocol end cleanly.
3. Verify checksum/signature if integrity/authenticity is required.
4. Delete the temp file on failure; never let partial files be treated as valid data.
5. If using `ATOMIC_MOVE`, check filesystem support rather than assuming it always succeeds.

### 7.2. Padding and Malformed Input

Java decoders accept valid 2- or 3-character unpadded final Base64 groups in certain cases. When `=` appears, however, padding counts must be exact. Basic `getDecoder()` rejects non-alphabet characters. `getMimeDecoder()` tolerates non-alphabet characters per MIME, so choose it only when the protocol permits it.

### 7.3. Decoder Streams May Stop After Padding

**A notable tested detail:** given bytes `TQ==TRAIL`, `Base64.getDecoder().wrap(...)` on tested JDKs can read `M` and terminate at padding, whereas `Base64.getDecoder().decode(byte[])` rejects the trailing suffix.

Do not assume from one implementation that a wrapper stream **always validates all bytes after padding**. When strict validation of the entire input is required, define **framing** and consume/validate remaining bytes, or for bounded small payloads decode the full array/string with strict APIs.

## 8. Charset: Base64 Handles Bytes, Java String Handles Characters

A `String` with Vietnamese diacritics must be converted to bytes using an explicit charset:

~~~java
String message = "Xin chào";
byte[] plain = message.getBytes(StandardCharsets.UTF_8);
String encoded = Base64.getEncoder().encodeToString(plain);

byte[] restored = Base64.getDecoder().decode(encoded);
String same = new String(restored, StandardCharsets.UTF_8);
~~~

Text follows this pipeline:

~~~text
Java String (Unicode)
  -> UTF-8 encode -> raw bytes
    -> Base64 encode -> ASCII Base64
      -> Base64 decode -> raw bytes
        -> UTF-8 decode -> original Java String
~~~

`US_ASCII` is a clear choice for viewing Basic/URL/MIME Base64 bytes as a `String`. Yet when decoded bytes represent a binary file, **never** convert through `String`/UTF-8. Operate directly on `InputStream`/`OutputStream` and compare bytes for round-trips.

Using `getBytes()` or `new String(byte[])` without specifying a charset can depend on the environment. JDK 17 behaves consistently in the demo because the charset is specified explicitly.

## 9. Large Payloads and Safety Quotas

Wrappers avoid holding all data in RAM, yet **do not enforce size limits on their own**. Calling `decoded.readAllBytes()` on a multi-GB input or copying into an unbounded `ByteArrayOutputStream` still exhausts RAM.

For untrusted inputs:

- Cap **encoded bytes** accepted and **decoded bytes** written.
- Pick Basic/URL/MIME strictly per spec.
- Check path traversal, write permissions, and file overwrites.
- Never publish partial output on decode failure.
- Never log full Base64 payloads, as secrets can be recovered from them.
- Never treat Base64 as a signature or authentication.
- If decompression follows, enforce limits on **decompressed size** too.
- Over networks, enforce TLS and transport timeout/backpressure policies.

### 9.1. Base64 Inflates Payload Size

Basic/Base64URL typically expands payload size by ~33% (before padding and HTTP framing), and MIME adds CRLF. If the protocol accepts raw binary, sending binary directly avoids encode/decode overhead. Use Base64 only when format contracts demand it.

### 9.2. Throughput Must Report Proper Units

Report raw MiB/s, encoded MiB/s, CPU, allocations, memory, and I/O throughput. Do not measure an in-memory `ByteArrayInputStream` benchmark and claim production file/network throughput will match. Test with realistic byte counts, block sizes, and destination types.

## 10. Complete Java Program with Verified Expected Stdout

Save as **`Base64StreamWrapDemo.java`** and run with JDK 17+. No external libraries required. The demo tests:

- Basic encoding of `hello Java` and roundtrip;
- UTF-8 roundtrip with accents and emoji;
- Unpadded URL-safe with bytes `0xFB 0xFF`;
- MIME with input long enough to emit CRLF;
- Basic decoder rejecting MIME newlines, and decoder stream throwing `IOException` on bad characters;
- Closing encoder completing `TQ==` and closing underlying output;
- Closing decoder closing underlying input;
- Final groups of 1, 2, and 3 bytes;
- Binary payload of 65,537 bytes (not divisible by 3) preserving every byte.

~~~java
import java.io.*;
import java.nio.charset.*;
import java.util.*;

public class Base64StreamWrapDemo {
    static byte[] encode(byte[] plain, Base64.Encoder encoder)
            throws IOException {
        ByteArrayOutputStream target = new ByteArrayOutputStream();
        try (InputStream input = new ByteArrayInputStream(plain);
             OutputStream wrapped = encoder.wrap(target)) {
            input.transferTo(wrapped);
        }
        return target.toByteArray();
    }

    static byte[] decode(byte[] encoded, Base64.Decoder decoder)
            throws IOException {
        ByteArrayOutputStream target = new ByteArrayOutputStream();
        try (InputStream wrapped = decoder.wrap(
                new ByteArrayInputStream(encoded))) {
            wrapped.transferTo(target);
        }
        return target.toByteArray();
    }

    static class TrackedOutput extends ByteArrayOutputStream {
        boolean closed;
        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    static class TrackedInput extends ByteArrayInputStream {
        boolean closed;
        TrackedInput(byte[] data) {
            super(data);
        }
        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] ascii = "hello Java".getBytes(StandardCharsets.UTF_8);
        byte[] basic = encode(ascii, Base64.getEncoder());
        System.out.println("Basic ASCII: "
                + new String(basic, StandardCharsets.US_ASCII));
        System.out.println("Basic roundtrip: "
                + Arrays.equals(ascii, decode(basic, Base64.getDecoder())));

        byte[] utf8 = "Xin chào Java 🌿".getBytes(StandardCharsets.UTF_8);
        System.out.println("UTF-8 roundtrip: "
                + Arrays.equals(utf8, decode(
                        encode(utf8, Base64.getEncoder()),
                        Base64.getDecoder())));

        byte[] urlSource = {(byte) 0xFB, (byte) 0xFF};
        byte[] url = encode(urlSource, Base64.getUrlEncoder().withoutPadding());
        System.out.println("URL without padding: "
                + new String(url, StandardCharsets.US_ASCII));
        System.out.println("URL roundtrip: "
                + Arrays.equals(urlSource,
                        decode(url, Base64.getUrlDecoder())));

        byte[] multiline = "a".repeat(96).getBytes(StandardCharsets.US_ASCII);
        byte[] mime = encode(multiline, Base64.getMimeEncoder());
        String mimeText = new String(mime, StandardCharsets.US_ASCII);
        System.out.println("MIME contains CRLF: "
                + mimeText.contains("\r\n"));
        System.out.println("MIME roundtrip: "
                + Arrays.equals(multiline,
                        decode(mime, Base64.getMimeDecoder())));

        boolean basicRejectsNewline = false;
        try {
            decode(mime, Base64.getDecoder());
        } catch (IOException expected) {
            basicRejectsNewline = true;
        }
        System.out.println("Basic rejects MIME CRLF: "
                + basicRejectsNewline);

        boolean invalidReported = false;
        try {
            decode("@@@".getBytes(StandardCharsets.US_ASCII),
                    Base64.getDecoder());
        } catch (IOException expected) {
            invalidReported = true;
        }
        System.out.println("Malformed stream throws IOException: "
                + invalidReported);

        TrackedOutput target = new TrackedOutput();
        try (OutputStream wrapped = Base64.getEncoder().wrap(target)) {
            wrapped.write('M');
        }
        System.out.println("Encoder close added padding: "
                + target.toString(StandardCharsets.US_ASCII));
        System.out.println("Encoder closes source target: " + target.closed);

        TrackedInput source = new TrackedInput(basic);
        try (InputStream wrapped = Base64.getDecoder().wrap(source)) {
            wrapped.readAllBytes();
        }
        System.out.println("Decoder closes source input: " + source.closed);

        String groups = String.join(" | ",
                new String(encode(new byte[]{'M'}, Base64.getEncoder()),
                        StandardCharsets.US_ASCII),
                new String(encode(new byte[]{'M', 'a'}, Base64.getEncoder()),
                        StandardCharsets.US_ASCII),
                new String(encode(new byte[]{'M', 'a', 'n'}, Base64.getEncoder()),
                        StandardCharsets.US_ASCII));
        System.out.println("Partial groups: " + groups);

        byte[] binary = new byte[65_537];
        for (int i = 0; i < binary.length; i++) {
            binary[i] = (byte) (i * 31 + 7);
        }
        System.out.println("Binary 65537 bytes roundtrip: "
                + Arrays.equals(binary,
                        decode(encode(binary, Base64.getEncoder()),
                                Base64.getDecoder())));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 Base64StreamWrapDemo.java
java Base64StreamWrapDemo
~~~

Verified stdout:

~~~text
Basic ASCII: aGVsbG8gSmF2YQ==
Basic roundtrip: true
UTF-8 roundtrip: true
URL without padding: -_8
URL roundtrip: true
MIME contains CRLF: true
MIME roundtrip: true
Basic rejects MIME CRLF: true
Malformed stream throws IOException: true
Encoder close added padding: TQ==
Encoder closes source target: true
Decoder closes source input: true
Partial groups: TQ== | TWE= | TWFu
Binary 65537 bytes roundtrip: true
~~~

### 10.1. Interpreting the Results

`Basic ASCII: aGVsbG8gSmF2YQ==` is the ASCII Base64 of `hello Java`. `URL without padding: -_8` demonstrates the URL-safe alphabet. Both `roundtrip: true` lines confirm byte-exact recovery, including UTF-8 bytes.

`MIME contains CRLF: true` and `Basic rejects MIME CRLF: true` confirm the distinction between MIME format and strict Basic. `Malformed stream throws IOException: true` illustrates `InputStream` decode failure.

Both `Encoder closes ...` and `Decoder closes ...` lines were verified directly via close-tracking streams, not inferred. `Partial groups` shows final groups and padding. The long binary test guards against off-by-one boundary bugs when size is not divisible by three.

## 11. Chaining Base64 with Other I/O Wrappers

Base64 wrappers can compose with buffering and compression as long as the **transformation order** is explicit.

### 11.1. Buffering

`BufferedInputStream`/`BufferedOutputStream` reduce small underlying I/O calls depending on source/sink types. Still, not every pipeline gets faster: `transferTo`, filesystems, and networks may already buffer. Benchmark before layering redundant buffers blindly.

### 11.2. Compress Then Base64

If the protocol is `base64(gzip(raw))`, the byte order is:

~~~text
Raw bytes -> GZIP compressor -> Base64 encoder -> output bytes
Encoded input -> Base64 decoder -> GZIP decompressor -> Raw bytes
~~~

A Java 17+ encoding structure:

~~~java
try (OutputStream base64 = Base64.getEncoder().wrap(
             Files.newOutputStream(destPath));
     GZIPOutputStream gzip = new GZIPOutputStream(base64)) {
    source.transferTo(gzip);
}
~~~

This snippet requires `GZIPOutputStream`, `Files`, and an open `source`. **GZIP must finalize its trailer before Base64 finalizes padding.** `try-with-resources` closes `gzip` before `base64` in reverse declaration order. `gzip.close` may also close the underlying `base64` stream; to avoid double-close issues on custom streams, manage outermost wrapper lifecycles carefully.

Do not reverse the order and expect the decoder to guess: compression and Base64 are separate transformation layers. Always cap decompressed size on untrusted input.

## 12. Recommended Test Matrix

| Test | Expectation |
|---|---|
| Empty input | Encodes and decodes to empty |
| 1 raw byte | Basic produces two `=` signs |
| 2 raw bytes | Basic produces one `=` sign |
| 3 raw bytes | No padding |
| `3n+1` or `3n+2` bytes | Trailing bytes preserved intact |
| Writing in chunks of 1/7/8192 bytes | Single wrapper still produces exact output |
| UTF-8 with accents and emojis | Byte-for-byte roundtrip |
| Binary containing `0x00` and `0xFF` | Never interpreted as text |
| Unpadded URL-safe | URL decoder recovers accurately |
| Multi-line MIME | Contains CRLF and MIME decoder reads it |
| Basic encountering bad character | `IOException` on stream read |
| Basic encountering MIME CRLF | Rejected |
| Invalid padding | Handled as invalid data |
| Trailing bytes after padding | Do not assume stream validates everything |
| Encoder not closed | Test catches missing finalization on leftover bytes |
| Closing wrapper | Underlying stream also closes |
| Output I/O failure mid-stream | Partial file not published |
| Very large input/output | No `readAllBytes` or unbounded byte arrays |
| Same input/output path | Prevented |
| Encoded input exceeding quota | Stops, closes resources, reports error |

Key property:

~~~text
decode(encode(raw)) == raw
~~~

Verify using `Arrays.equals` on original vs. restored bytes, not merely display strings or lengths. The demo covers representative cases; production tests should also add fault injection on sources/sinks, multiple buffer sizes, MIME/URL variants, and quota enforcement.

## 13. Common Mistakes

**1. Mixing up wrapper directions.** Encoder wraps `OutputStream`; decoder wraps `InputStream`.

**2. Writing already-Base64 bytes into an encoder.** Accidentally double-encodes.

**3. Forgetting to close the encoder.** Drops the final byte group or padding.

**4. Treating `flush` as finalization.** Violates Base64 encoder's `close` contract.

**5. Creating a new wrapper per chunk.** Injects mid-message padding and closes `target` too early.

**6. Ignoring that `wrapper.close` closes the underlying stream.** Easily closes caller responses/sockets.

**7. Using Basic decoder on MIME CRLF.** Basic rejects newline characters.

**8. Using MIME decoder to bypass bad input.** MIME tolerates non-alphabet characters.

**9. Using Basic on URL-safe with `-` and `_`.** Choose the matching URL decoder.

**10. Ignoring protocol padding rules.** Not every system permits unpadded strings.

**11. Catching `IllegalArgumentException` instead of `IOException` with `Decoder.wrap`.** Errors occur when reading the stream.

**12. Assuming decoder streams validate every byte after padding.** Trailing data can be ignored.

**13. Passing binary through `String`/UTF-8.** Corrupts binary payloads.

**14. Relying on default charset.** Unicode round-trips become inconsistent.

**15. Using `readAllBytes` on unbounded large files.** Loses the memory benefit of streaming.

**16. Leaving input/output sizes unbounded.** Risks disk/RAM exhaustion.

**17. Treating failed partial decode files as valid.** Use temp/commit per protocol.

**18. Opening output on the same path as source.** Truncates the source.

**19. Believing Base64 encrypts secrets.** It is purely a reversible representation.

**20. Not testing 1/2-byte sizes and chunk boundaries.** Misses finalization bugs.

**21. Layering GZIP and Base64 in the wrong order.** Produces undecodable streams.

**22. Not measuring real resources.** In-memory benchmarks do not reflect network/storage behavior.

## 14. Practice Exercises

1. Does the encode wrapper accept an `InputStream` or `OutputStream`?
2. Does the decode wrapper accept an `InputStream` or `OutputStream`?
3. Writing `'M'` to an encoder and closing outputs which string?
4. If you only `flush` and discard the encoder, why may output be incomplete?
5. How many wrappers should be used across multiple chunks of one message?
6. Does closing the encoder wrapper close the underlying output?
7. Does closing the decoder wrapper close the underlying input?
8. On which characters do Basic and URL-safe differ?
9. How does MIME decoder differ from Basic regarding CRLF and non-alphabet characters?
10. Does `withoutPadding` alter the alphabet?
11. Which API handles a 4 GB file without a 4 GB byte array?
12. Which Java version introduced `InputStream.transferTo`?
13. In Java 8, what structure replaces `transferTo`?
14. Which exception type does `Decoder.wrap` typically throw when reading invalid input?
15. Which exception type does `decode(String)` typically throw on invalid input?
16. Why should you not rely on a decoder stream alone to verify all trailing bytes after padding?
17. For a ZIP file, should decoded bytes be converted through `String`?
18. Which charset should convert a Unicode `String` to bytes?
19. If decoding fails after writing several MB, what must happen to the output?
20. Does Base64 ensure confidentiality and integrity?
21. Should GZIP go before or after Base64 when encoding?
22. Which verification method is more reliable for round-trips than checking lengths?
23. Why cap decoded output when reading from a network source?
24. Why should a `ByteArrayOutputStream` benchmark not be trusted to predict file/network throughput?

**Suggested answers:** (1) `OutputStream`. (2) `InputStream`. (3) `TQ==`. (4) Trailing group/padding may still be buffered awaiting `close`. (5) One. (6) Yes. (7) Yes. (8) URL replaces `+` and `/` with `-` and `_`. (9) MIME ignores many non-alphabet characters; Basic rejects them. (10) No. (11) `Encoder.wrap`/`Decoder.wrap` combined with buffered copying. (12) Java 9. (13) `byte[8192]` read/write loop. (14) `IOException`. (15) `IllegalArgumentException`. (16) Stream decoder may stop at padding without consuming trailing suffix. (17) No. (18) UTF-8. (19) Mark failed/delete temp file; never publish partial output. (20) No. (21) GZIP then Base64; reverse when decoding. (22) `Arrays.equals(raw, restored)`. (23) Prevent DoS/resource exhaustion. (24) Network/disk buffering and latency differ from RAM.

## Summary

`Base64.Encoder.wrap(OutputStream)` converts **raw bytes written** into Base64 at the target output; `Base64.Decoder.wrap(InputStream)` yields **raw bytes read** from a Base64 source. Each message should use **one wrapper end-to-end**; the encoder must be closed to flush trailing bytes/padding, and both wrappers **close their underlying stream** upon close. Choose Basic/URL/MIME properly, specify UTF-8 for text, avoid `String` for binary, handle `IOException`/partial output, cap resources, and validate trailing bytes if the protocol mandates it. Base64 is not security. Verify round-trips with byte-for-byte equality, including lengths not divisible by three.

### Current Official Documentation

- [Oracle Java SE 26 — Base64](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html)
- [Oracle Java SE 26 — Base64.Encoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Encoder.html)
- [Oracle Java SE 26 — Base64.Decoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Decoder.html)
- [Oracle Java SE 26 — InputStream and transferTo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html)
- [Oracle Java SE 26 — OutputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/OutputStream.html)
- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Oracle Java SE 26 — StandardCharsets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html)
