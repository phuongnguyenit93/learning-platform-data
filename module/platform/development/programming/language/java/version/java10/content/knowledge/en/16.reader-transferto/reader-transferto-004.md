# Distinguishing Character Streams from Byte Streams When Using `Reader.transferTo`

*Java 10 Topic — `Reader.transferTo`. This Knowledge article uses modern Java APIs that still apply on Java 17+ and newer JDK versions. Goal: know when to transfer **characters**, when to transfer **bytes**, why transfer counts differ, and how to use the right charset so data is not corrupted.*

## 1. Short Answer

Java provides two families of I/O APIs with distinct purposes:

- **Byte streams**: `InputStream` reads bytes, `OutputStream` writes bytes. Use when you need to preserve binary data verbatim or need exact byte-level control.
- **Character streams**: `Reader` reads Java character units (`char` values, corresponding to UTF-16 code units), `Writer` writes character units. Use when data is interpreted as **text** and decoding/encoding is meaningful.
- **Bridges between the two**: `InputStreamReader` decodes **bytes → characters** using a `Charset`; `OutputStreamWriter` encodes **characters → bytes** using a `Charset`.

Java 10 added the method:

~~~java
long numberOfChars = reader.transferTo(writer);
~~~

`Reader.transferTo(Writer)` **reads all remaining characters** from a `Reader` and writes them to a `Writer` **in the order read**. The returned `long` value is the **number of character units transferred**, **not the byte count**. Upon normal completion, the reader is at end of stream. The method **does not automatically close the reader or writer**.

Contrast with the byte API:

~~~java
long numberOfBytes = inputStream.transferTo(outputStream);
~~~

`InputStream.transferTo(OutputStream)` exists since Java 9, reads/writes **bytes**, and returns the **byte count** transferred. Both methods share a name yet differ in targets, data types, and count semantics.

**Selection rule:** If you must preserve exact ZIP files, images, PDFs, encrypted data, or any binary content, use **byte** streams. If you are processing **text** content and want to transfer between Reader/Writer or intentionally convert charsets, use **character** streams.

## 2. Direct Comparison Table

| Property | Byte stream | Character stream |
| --- | --- | --- |
| Input class | `InputStream` | `Reader` |
| Output class | `OutputStream` | `Writer` |
| Data unit | 8-bit byte | Java `char`, a 16-bit UTF-16 code unit |
| Transfer API | `InputStream.transferTo(OutputStream)` | `Reader.transferTo(Writer)` |
| Release adding `transferTo` | Java 9 | Java 10 |
| Return value | `long`, number of bytes transferred | `long`, number of character units transferred |
| Charset | Does not decode/encode content automatically | Must mind charset at the byte/character boundary |
| Preserves binary data | Suitable | Unsuitable because decoding/encoding can alter bytes |
| Typical scenario | Copying images, ZIPs, binary payloads | Transferring text, reading strings, writing text documents |
| Transfer completion | Reads until EOF, does not auto-close either stream | Reads until EOF, does not auto-close either stream |
| In-memory source example | `ByteArrayInputStream` | `StringReader` |
| In-memory destination example | `ByteArrayOutputStream` | `StringWriter` |

Do not confuse `java.io.Reader`/`Writer` with `java.util.stream.Stream`. The Java Stream API (`map`, `filter`, `collect`) is for processing sequences of elements; it is not a direct replacement class for I/O streams reading/writing files.

## 3. Why Does Character Count Not Equal Byte Count?

This is the most important point of this topic. A single Unicode character can require multiple bytes when encoded in UTF-8. In Java, the `char` type represents **one UTF-16 code unit**, so a code point outside the Basic Multilingual Plane (e.g., an emoji) uses **two** `char` values (a surrogate pair).

Consider a string comprising:

- `A`: one code point, one `char`, one UTF-8 byte.
- `é`: one code point, one `char`, two UTF-8 bytes.
- `你`: one code point, one `char`, three UTF-8 bytes.
- `😀`: one code point, **two `char`s**, four UTF-8 bytes.

Totals:

| Metric | Result |
| --- | ---: |
| Unicode code points | 4 |
| UTF-16 code units (`String.length()`) | 5 |
| Bytes when encoded as UTF-8 | 10 |
| `Reader.transferTo` result on that string | 5 |
| `InputStream.transferTo` result on UTF-8 bytes of that string | 10 |

Code snippet using Unicode escapes so Java source does not depend on whether an editor displays non-ASCII characters properly:

~~~java
String text = "A\u00E9\u4F60\uD83D\uDE00";

var utf8 = text.getBytes(StandardCharsets.UTF_8);
System.out.println(text.length());                         // 5
System.out.println(text.codePointCount(0, text.length())); // 4
System.out.println(utf8.length);                           // 10
~~~

This is an **excerpt inside a method**, requiring import of `StandardCharsets`. A complete runnable Java file is presented in Section 8.

**Do not equate these three counts:**

1. **Byte**: size of encoded data (here UTF-8).
2. **UTF-16 code unit / Java `char`**: the unit exchanged by `Reader` and `Writer`.
3. **Unicode code point**: an abstract Unicode character unit, which may correspond to one or two Java `char`s.

Additionally, a "user-perceived character" (*grapheme cluster*) can contain multiple code points, such as a base letter combined with a diacritic. Hence visible character count does not always equal code point count either. `Reader.transferTo` **does not** count grapheme clusters.

## 4. How Does `Reader.transferTo(Writer)` Work?

Primary signature:

~~~java
public long transferTo(Writer out) throws IOException
~~~

Usage:

~~~java
try (var reader = new StringReader("Hello Java");
     var writer = new StringWriter()) {
    long chars = reader.transferTo(writer);
    System.out.println(chars);             // 10
    System.out.println(writer.toString()); // Hello Java
}
~~~

This snippet requires importing `StringReader`, `StringWriter` and placing it in a method that handles `IOException`. `StringReader` is character input from a `String`; `StringWriter` collects characters into an in-memory buffer.

Key behaviors of `transferTo`:

1. Starts at the reader's **current read position**; does not auto-reset to the start.
2. Reads remaining characters until the reader's EOF.
3. Writes them to the writer in the exact order read.
4. Returns `long` as the number of character units transferred.
5. On success, the reader is at end of stream.
6. Does not auto-close the reader or writer.
7. May block waiting for input or output; on an unbounded source without EOF, the call may wait indefinitely.
8. May throw `IOException` if an I/O error occurs. On mid-transfer failure, part of the content may already be written; rollback is not guaranteed.

If the `out` argument is `null`, the method throws `NullPointerException`. Pass an actual writer; do not call `reader.transferTo(null)` expecting to discard data.

### 4.1. Reads from current position, not always the entire source

~~~java
var reader = new StringReader("ABCDE");
reader.read();                   // Already read A.
var writer = new StringWriter();

long count = reader.transferTo(writer);
// count == 4; writer.toString().equals("BCDE")
~~~

`transferTo` does not reopen the source and does not re-read characters already consumed. This is especially important when a reader is shared with another parser: if the parser read a prefix beforehand, the transfer only moves the **remaining** portion.

### 4.2. Does not auto-close or flush the writer

~~~java
var reader = new StringReader("Hi");
var writer = new StringWriter();
reader.transferTo(writer);
writer.write("!");
// writer.toString() is "Hi!"
~~~

In this example, the writer remains usable because `transferTo` did not close it. However, transferring data into a `BufferedWriter` or `OutputStreamWriter` that has **output buffering** does not mean bytes were immediately pushed out to the device/file/channel. If you keep the writer open and need the destination to receive data right away, call `writer.flush()` per the writer's contract.

If your code owns the writer resource, use **try-with-resources** to close it properly; upon closing, a specific writer may flush remaining buffered data before releasing resources.

### 4.3. Mid-transfer failure is not a transaction

Suppose the reader reads 100 characters and then the write destination hits a network error. `transferTo` can throw `IOException` **after partially writing**. There is no rollback guarantee on the destination content. You must define a failure-handling strategy such as deleting the incomplete target file, writing to a temporary file and renaming after a successful copy, or marking the job failed for controlled retry.

With asynchronous closing of source/destination or thread interruption during transfer, behavior can depend on the reader/writer implementation. Do not use `interrupt` as an always-reliable cancellation mechanism for every kind of I/O; design timeout/cancellation according to the actual connection type.

## 5. How Is `InputStream.transferTo(OutputStream)` Different?

An analogous API for raw data:

~~~java
byte[] original = {0, 1, (byte) 0xFF};

try (var input = new ByteArrayInputStream(original);
     var output = new ByteArrayOutputStream()) {
    long count = input.transferTo(output);
    System.out.println(count); // 3
    System.out.println(Arrays.equals(original, output.toByteArray())); // true
}
~~~

The code above requires importing `ByteArrayInputStream`, `ByteArrayOutputStream`, and `Arrays`. There is no decoding step into Unicode: the byte `0xFF` is copied verbatim even though it is **not a valid standalone UTF-8 byte**.

Therefore, for binary-formatted files or when **byte-for-byte** preservation is needed, choose `InputStream`/`OutputStream` or another byte-copy API such as `Files.copy`. `Reader`/`Writer` are unsuitable for copying ZIP files, JPEG/PNG images, binary records, compressed archives, or encrypted payloads.

### 5.1. Why not use `Reader` for ZIPs or images?

When bytes are fed into `InputStreamReader`, it applies a character decoder per the charset. An arbitrary byte sequence may be invalid under that charset. The decoder may replace malformed bytes with a replacement character or throw an error, depending on configuration. When the resulting characters go into `OutputStreamWriter`, the encoder generates new bytes. The data may **no longer match** the original bytes.

Example:

~~~java
byte[] binary = {0, (byte) 0xFF, 1};
byte[] roundTrip = new String(binary, StandardCharsets.UTF_8)
        .getBytes(StandardCharsets.UTF_8);

System.out.println(Arrays.equals(binary, roundTrip)); // false
~~~

`0xFF` is an invalid standalone byte in UTF-8. `new String(byte[], charset)` replaces invalid content per its contract, so re-encoding does not reproduce the original bytes. Binary data is altered even when **reading and writing with the exact same UTF-8 charset name**.

### 5.2. Do not use a binary round-trip as a text check

If the input is valid UTF-8 text and both ends use UTF-8 properly, a decode → encode pipeline can return the exact original bytes for basic examples. However, **the goal of Writer is to produce a byte representation per a charset**, not to promise every input byte sequence will be preserved.

Cases requiring separate consideration include malformed bytes, BOM, differing charsets, decoder/encoder policy choices, characters unsupported by the destination, and other text-processing steps (normalization, line-ending replacement, diacritic stripping, etc.). When you want a byte-preservation contract, do not go through the character layer.

## 6. Two Bridges Between Bytes and Characters

Java has two key classes to convert between the two domains:

~~~text
             READING TEXT FROM BYTES
  byte[] / InputStream
            |
            | InputStreamReader(..., charset)
            v
     Reader / Java characters
            |
            | Reader.transferTo(...)
            v
     Writer / Java characters
            |
            | OutputStreamWriter(..., charset)
            v
     OutputStream / byte[]
             WRITING TEXT TO BYTES
~~~

### 6.1. `InputStreamReader`: bytes → characters

~~~java
var reader = new InputStreamReader(
        new ByteArrayInputStream(utf8Bytes),
        StandardCharsets.UTF_8);
~~~

`InputStreamReader` decodes bytes per `UTF_8` into `char`s provided by the Reader. A Reader **cannot reliably deduce the correct charset from any arbitrary byte stream**. Obtain the charset from the file format, meaningful HTTP headers, protocol, or data contract, rather than guessing blindly.

Many readers may read ahead extra bytes from input for efficient decoding. When using `InputStreamReader`, avoid arbitrarily interleaving direct reads from the underlying `InputStream` and then returning to read the reader; decoder position and buffering can make results unpredictable.

### 6.2. `OutputStreamWriter`: characters → bytes

~~~java
var writer = new OutputStreamWriter(
        destinationOutputStream,
        StandardCharsets.UTF_8);
~~~

`OutputStreamWriter` accepts Java `char`s, converts them to UTF-8 bytes, and writes them to `OutputStream`. If you want to produce UTF-16LE text at the destination, substitute `StandardCharsets.UTF_16LE`; **the number of character units returned by `Reader.transferTo` may remain the same**, yet the byte count and byte format of the target file will differ.

### 6.3. About `BufferedReader` and `BufferedWriter`

You can wrap the bridges to read/write text conveniently and reduce I/O operations:

~~~java
var reader = new BufferedReader(
        new InputStreamReader(sourceBytes, StandardCharsets.UTF_8));
var writer = new BufferedWriter(
        new OutputStreamWriter(targetBytes, StandardCharsets.UTF_8));

long chars = reader.transferTo(writer);
writer.flush();
~~~

This snippet assumes `sourceBytes` is an `InputStream` and `targetBytes` is an `OutputStream` already supplied, and resources are closed in the scope owning them. Use try-with-resources when creating readers/writers in actual methods.

`BufferedReader` and `BufferedWriter` still belong to **character streams**. Wrapping with a buffer does not turn them into byte streams and does not change the meaning of `chars` — it remains the count of character units.

## 7. Charset Should Always Be Specified Explicitly at I/O Boundaries

### 7.1. Why can the default charset be dangerous?

Overloads that omit a charset can depend on JVM/environment configuration. Java 18 onward standardized the default charset to UTF-8 in most normal situations under JEP 400; systems running Java 17 or earlier may have environment-dependent default charsets. In both cases, **protocols/files with a defined format should still specify the charset explicitly**.

Correct when the data contract is UTF-8:

~~~java
new InputStreamReader(input, StandardCharsets.UTF_8)
new OutputStreamWriter(output, StandardCharsets.UTF_8)
~~~

Be cautious with:

~~~java
new InputStreamReader(input)  // Does not specify charset explicitly.
new OutputStreamWriter(output) // Does not specify charset explicitly.
~~~

Do not assume a file with a `.txt` extension is definitely UTF-8. Check format documentation or reliable metadata. For non-UTF-8 bytes, use the exact specified charset; if the encoding is unknown, a controlled charset detection/negotiation workflow may be required rather than simply "trying UTF-8."

### 7.2. When transcoding

An intentional case:

~~~java
try (var reader = new InputStreamReader(input, StandardCharsets.ISO_8859_1);
     var writer = new OutputStreamWriter(output, StandardCharsets.UTF_8)) {
    long chars = reader.transferTo(writer);
}
~~~

This is an **excerpt inside a method** where `input` and `output` are initialized byte streams. It decodes Latin-1 text into Java characters, then encodes to UTF-8. The return value `chars` is the **number of UTF-16 units transferred**, neither the input Latin-1 byte size nor the output UTF-8 byte size.

In this example, try-with-resources closes the wrappers and thereby closes the underlying streams. If the underlying streams are owned by other code (e.g., socket/protocol streams that must remain usable), clearly design closing responsibility and data bounds before wrapping; do not accidentally close a resource managed elsewhere.

### 7.3. When you want to report errors instead of replacing corrupted characters

Some convenience decoding APIs may use a policy of **replacing** invalid byte sequences with a replacement character. For critical data, reporting errors may be required:

~~~java
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

decoder.decode(ByteBuffer.wrap(binaryBytes)); // May throw CharacterCodingException.
~~~

This snippet assumes `binaryBytes` is a `byte[]` and requires importing `StandardCharsets`, `CodingErrorAction`, and `ByteBuffer`; calling code must handle `CharacterCodingException`. For streaming I/O reads, you can pass the configured `CharsetDecoder` to the `InputStreamReader` constructor and handle decoding errors that arise. Choose explicitly between **reporting errors**, **replacing characters**, or another suitable strategy. Never silently replace malformed bytes if the contract requires text integrity.

## 8. Complete, Tested Java 17+ Program

The program below demonstrates a string containing ASCII, an accented character, a CJK character, and an emoji. It compares **code unit count**, **code points**, **UTF-8 bytes**, both `transferTo` overloads, a Reader/Writer pipeline across a charset bridge, invalid binary data, and writer ownership.

~~~java
// File: ReaderVsByteTransferDemo.java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class ReaderVsByteTransferDemo {
    public static void main(String[] args) throws Exception {
        String text = "A\u00E9\u4F60\uD83D\uDE00";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

        System.out.println("UTF-16 code units = " + text.length());
        System.out.println("Unicode code points = " + text.codePointCount(0, text.length()));
        System.out.println("UTF-8 bytes = " + utf8.length);

        try (var source = new StringReader(text);
             var destination = new StringWriter()) {
            long chars = source.transferTo(destination);
            System.out.println("Reader transferred = " + chars);
            System.out.println("Reader content matches = " + text.equals(destination.toString()));
            System.out.println("Reader EOF = " + (source.read() == -1));
        }

        try (var source = new ByteArrayInputStream(utf8);
             var destination = new ByteArrayOutputStream()) {
            long bytes = source.transferTo(destination);
            System.out.println("InputStream transferred = " + bytes);
            System.out.println("Byte content matches = "
                    + Arrays.equals(utf8, destination.toByteArray()));
        }

        var encoded = new ByteArrayOutputStream();
        long bridgedChars;
        try (var reader = new BufferedReader(new InputStreamReader(
                    new ByteArrayInputStream(utf8), StandardCharsets.UTF_8));
             var writer = new BufferedWriter(
                    new OutputStreamWriter(encoded, StandardCharsets.UTF_8))) {
            bridgedChars = reader.transferTo(writer);
        }
        System.out.println("Bridge transferred chars = " + bridgedChars);
        System.out.println("Bridge bytes match = " + Arrays.equals(utf8, encoded.toByteArray()));

        byte[] binary = {0, (byte) 0xff, 1};
        byte[] textRoundTrip = new String(binary, StandardCharsets.UTF_8)
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Binary text round-trip identical = "
                + Arrays.equals(binary, textRoundTrip));

        try {
            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
            decoder.decode(ByteBuffer.wrap(binary));
            System.out.println("Strict UTF-8 rejected = false");
        } catch (CharacterCodingException expected) {
            System.out.println("Strict UTF-8 rejected = true");
        }

        var reader = new StringReader("Hi");
        var writer = new StringWriter();
        reader.transferTo(writer);
        writer.write("!");
        System.out.println("Writer still usable = " + writer.toString().equals("Hi!"));
        reader.close();
        writer.close();
    }
}
~~~

Save the file under the exact name `ReaderVsByteTransferDemo.java`, then run from the directory containing the file:

~~~bash
javac --release 17 ReaderVsByteTransferDemo.java
java ReaderVsByteTransferDemo
~~~

Exact output verified with JDK 24 targeting Java 17:

~~~text
UTF-16 code units = 5
Unicode code points = 4
UTF-8 bytes = 10
Reader transferred = 5
Reader content matches = true
Reader EOF = true
InputStream transferred = 10
Byte content matches = true
Bridge transferred chars = 5
Bridge bytes match = true
Binary text round-trip identical = false
Strict UTF-8 rejected = true
Writer still usable = true
~~~

**Part-by-part output analysis:**

1. `text.length()` returns `5` because the emoji is represented by two UTF-16 code units. `codePointCount(...)` returns `4` because the string has four Unicode code points.
2. `utf8.length` is `10` because the byte counts of the characters in UTF-8 are `1 + 2 + 3 + 4`, respectively.
3. `StringReader.transferTo(StringWriter)` returns `5`, writing the exact character units; after succeeding, a further read returns `-1` (EOF). The Writer result has the same character content as the source.
4. `ByteArrayInputStream.transferTo(ByteArrayOutputStream)` returns `10` and the destination byte array matches the source bytes exactly.
5. Passing through `InputStreamReader`/`OutputStreamWriter` both using UTF-8, `Reader.transferTo` in the middle still counts **5 character units**. The destination file/bytes can comprise **10 bytes**; this valid UTF-8 text example round-trips accurately.
6. `0xFF` in the binary array is not valid UTF-8; decoding then re-encoding does not preserve the bytes. Configuring the decoder in `REPORT` mode detects the error instead of silently altering content.
7. `Reader.transferTo` does not close `StringWriter`; the example appends `!` after the transfer succeeds.

**Note on reproducible output:** The program prints only numbers, booleans, and ASCII text, so it does not depend on console emoji/Vietnamese rendering capabilities. Unicode content is still verified using `equals` and `Arrays.equals`.

## 9. Copying Text Files Using `Reader.transferTo`

If input is UTF-8 text and needs to be written as UTF-8 text to another file:

~~~java
// Code placed inside a method with throws IOException.
Path source = Path.of("input.txt");
Path destination = Path.of("output.txt");

try (var reader = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     var writer = Files.newBufferedWriter(destination, StandardCharsets.UTF_8)) {
    long chars = reader.transferTo(writer);
    System.out.println("Transferred UTF-16 code units: " + chars);
}
~~~

Requires importing `java.nio.file.Path`, `java.nio.file.Files`, and `java.nio.charset.StandardCharsets`. `Files.newBufferedReader` returns a `BufferedReader`, and `Files.newBufferedWriter` returns a `BufferedWriter`, both handling characters. This is a concise approach using APIs current in Java 17+.

Items to check before moving to production:

- **Source and destination charsets**: use the exact charsets required by the file format.
- **Destination file**: `newBufferedWriter` with default options can create or overwrite/truncate destination file contents; use only when you genuinely want that behavior.
- **Line breaks**: `Reader.transferTo` transfers characters in order; it does not automatically split lines or strip `\r` or `\n`. If you want to normalize line endings, dedicated text logic is needed.
- **Mid-transfer failure**: the writer may have partially written. For critical data, consider writing to a temporary file on the same filesystem, closing/flushing successfully, and then moving/renaming under an appropriate protocol to avoid publishing half-written files.
- **Large files**: there is no need to call `Files.readString` to load the whole file into a `String` before transferring. Reader/Writer APIs can process in a streaming manner, though actual memory and performance depend on the wrappers/implementations.
- **No content transformation**: if the goal is a byte-for-byte copy of a text file, `Files.copy` or byte streams are clearer choices. Use Reader/Writer when decoding/encoding **is intentional**.

### 9.1. If byte preservation is required

~~~java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(destination)) {
    long bytes = input.transferTo(output);
    System.out.println("Transferred bytes: " + bytes);
}
~~~

This snippet still requires importing `Files`, `Path`, and a method handling `IOException`. It operates on bytes, applies no charset, and is therefore suited to binary files and cases requiring exact byte preservation. Consider the same destination-overwrite policy as above.

In many pure file-copy use cases, `Files.copy(source, destination, ...)` expresses intent even more clearly and avoids manual stream lifecycle code. This API also handles **byte** data, without requiring conversion into a `Reader`.

## 10. Do Not Confuse `transferTo` with `readLine` or Text Transformation

`Reader.transferTo` **transfers the exact remaining sequence of character units**, without parsing content at the line level. `BufferedReader.readLine` is a different operation: it reads one line and **does not return** the line-ending characters in the resulting string.

Example:

~~~java
var text = "A\r\nB\n";
var reader = new StringReader(text);
var writer = new StringWriter();
reader.transferTo(writer);
// writer.toString().equals(text) == true
~~~

`transferTo` preserves `\r\n` and `\n` as characters in the transferred string. Conversely, if code iterates with `readLine()` and writes each line back using `newLine()`, output can change line endings depending on the platform or application logic. Therefore:

- Need to transfer **text keeping existing characters intact** → `Reader.transferTo`.
- Need to parse and normalize line by line → `BufferedReader.readLine` + explicit processing logic.
- Need to preserve **exact bytes** including encoding and BOM → `InputStream`/`OutputStream` or `Files.copy`.

Additionally, `transferTo` does not automatically normalize Unicode NFC/NFD; two different Unicode representations can look identical on screen yet be different code unit sequences. Unicode normalization is a separate business step, such as using `java.text.Normalizer` when truly needed.

## 11. Charset, BOM, and Limits of "Copying Text"

### 11.1. Byte Order Mark

Some UTF formats may include a BOM (*byte-order mark*). A BOM is **byte/encoding-level** information, not equivalent to "a user-visible content character" in every charset. How encoders/decoders handle BOM varies by specific charset: `UTF-16`, `UTF-16BE`, `UTF-16LE` behave differently; UTF-8 may contain a BOM in input.

If the goal is **keeping original bytes unchanged**, Reader/Writer are insufficient to promise preserving the BOM identically. If the goal is rule-based encoding conversion, BOM handling must be explicitly specified rather than merely calling `transferTo`.

### 11.2. Charset does not support a character

Suppose input contains an emoji, yet the destination writer uses a restricted charset like `US_ASCII`. That charset cannot represent emojis directly. The encoder may report an error or insert a replacement character depending on policy. Hence `Reader.transferTo` transferring "the exact `char` count" **does not mean the output bytes represent every original character fully**.

For data requiring integrity, use an encoder with `CodingErrorAction.REPORT` where appropriate:

~~~java
var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var writer = new OutputStreamWriter(outputStream, encoder);
~~~

This snippet assumes `outputStream` already exists and will be closed per its owning scope; import `StandardCharsets`, `CodingErrorAction`, `OutputStreamWriter`. Reporting errors when encoding unrepresentable characters makes data quality explicit and avoids silent substitution.

### 11.3. When should you care about surrogate pairs?

Java `Reader` and `Writer` operate on `char`; one code point may take two `char`s. `transferTo` counts both **two** units for a surrogate pair. Do not slice `char[]` character by character and assume each `char` is a complete Unicode code point.

If you want to operate by code point (e.g., counting abstract Unicode characters), decode content into strings/code points and use appropriate APIs like `String.codePoints()` or `codePointCount()`. That is a different processing layer from the I/O transfer API.

For user interfaces, a grapheme cluster can span even multiple code points, so do not use `Reader.transferTo` to count "how many characters the user sees."

## 12. Exception Handling, Closing Responsibility, and Resource Ownership

### 12.1. Use try-with-resources to avoid resource leaks

~~~java
try (Reader reader = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     Writer writer = Files.newBufferedWriter(destination, StandardCharsets.UTF_8)) {
    long chars = reader.transferTo(writer);
    // You may use the chars value for metrics or logic checks.
}
~~~

The code requires importing `Reader`, `Writer`, `Files`, `StandardCharsets`, and `Path`; placed inside a method handling `IOException`.

Closing order in try-with-resources is the reverse of declaration order (writer closes before reader). When an exception occurs, this mechanism still attempts to close resources, helping prevent leaks. It is not `transferTo` closing the resources: **the try-with-resources scope** bears that responsibility.

### 12.2. Do not accidentally close streams owned elsewhere

A common pitfall is receiving an `OutputStream` from an HTTP response or a framework-managed object. If you wrap it in `OutputStreamWriter` and place it in try-with-resources, closing the wrapper can close the underlying stream too, sometimes earlier than the framework expects. Follow the resource ownership contract: is the code creating the stream responsible for closing it? Does the framework manage its lifecycle?

There is no single "always close" rule for every passed-in stream. `Reader.transferTo` intentionally **does not close** source/destination so the caller controls the lifecycle.

### 12.3. Handling `IOException` that may occur after a partial transfer

~~~java
try (var reader = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     var writer = Files.newBufferedWriter(destination, StandardCharsets.UTF_8)) {
    reader.transferTo(writer);
} catch (IOException failure) {
    // Record the error and handle the potentially incomplete destination file per application policy.
    throw failure;
}
~~~

This is an illustrative snippet inside a method declaring `throws IOException`, not a standalone Java file. Do not assert that the destination is always empty or rolled back after an exception. With network sources, the issue can be more complex because data has already been written externally.

### 12.4. Do not use `transferTo` on unbounded sources without limits

`transferTo` reads **until EOF**. With a socket, a continuously feeding reader, or a protocol lacking end boundaries, the call can block long or never terminate. If you need to "read only 1,000 characters," "copy just one message," or enforce a deadline, use a framed/bounded protocol and an appropriate read loop; `transferTo` itself has no `maxChars` or timeout parameter.

## 13. Performance and Memory Allocation

`Reader.transferTo` reduces boilerplate read-buffer-write-buffer code, rather than promising "always fastest" or "zero-copy copying."

Conceptually equivalent manual loop:

~~~java
char[] buffer = new char[8192];
int n;
while ((n = reader.read(buffer)) != -1) {
    writer.write(buffer, 0, n);
}
~~~

This is an **illustrative snippet inside a method with Reader/Writer and IOException handling**. Under standard implementations, `Reader.transferTo` similarly moves data through read/write passes without requiring the user to hold a `String` containing the entire content.

However, do not deduce that every option has the same cost:

- `StringReader`/`StringWriter` are in-memory objects suitable for examples, yet `StringWriter` accumulates the entire output into a string/buffer.
- For large files, a `BufferedReader` → `BufferedWriter` pipeline can avoid loading all content into RAM, though it still depends on buffers and concrete implementations.
- When merely copying bytes, `InputStream.transferTo` or `Files.copy` typically avoid the decoding/encoding steps needed for Reader/Writer.
- When actually **converting charsets**, the decode/encode cost is intentional; do not regard it as "waste" if the target format requires it.
- For byte streams, some systems can optimize using specialized OS/API mechanisms; do not assume `Reader.transferTo` has a comparable zero-copy mechanism.
- To determine which approach is faster, benchmark with the actual data sizes, devices, charsets, buffers, and workload patterns of your system.

The returned `long` is not memory consumed. It is simply the number of bytes or code units transferred depending on the API.

## 14. Common Mistakes

| Misconception | Correct fact |
| --- | --- |
| "`Reader.transferTo` copies bytes." | It transfers **characters** between Reader and Writer. |
| "Return value of `Reader.transferTo` is the file byte count." | No; it is the number of UTF-16 character units transferred. |
| "One Unicode code point always equals one Java `char`." | False; non-BMP code points need a surrogate pair of two `char`s. |
| "One Java `char` always equals one UTF-8 byte." | No; variable-length encodings exist, such as UTF-8. |
| "`Reader` automatically guesses the exact encoding of any file." | No; you must select the charset per the data contract. |
| "`Reader.transferTo` produces output bytes itself." | Only when the destination Writer bridges to bytes; encoding belongs to `OutputStreamWriter`. |
| "`InputStream.transferTo` and `Reader.transferTo` always return the same number." | No; they count different units. |
| "Reader/Writer can safely copy images/ZIPs." | Should not; binary bytes may be decoded incorrectly and re-encoded differently. |
| "As long as both ends use UTF-8, any binary file is preserved." | False; input bytes may not be valid UTF-8. |
| "`transferTo` automatically closes both streams." | False; the caller manages closing via try-with-resources or an explicit contract. |
| "`transferTo` always flushes the writer before returning." | Do not rely on that; flush/close per writer requirements. |
| "`transferTo` always resets the reader to the start." | No; it starts at the current read position. |
| "`Reader.transferTo` changes line endings automatically." | No; it transfers characters in order. |
| "`readLine` and `transferTo` always yield identical output." | No; `readLine` strips line separators from returned strings. |
| "Reading and re-encoding text always preserves original bytes, including BOM/charset errors." | No; to copy exact bytes, use byte streams. |
| "If `transferTo` fails, the writer contains zero bytes/characters." | False; errors can occur after partial writes. |
| "`Reader.transferTo` knows visible character count." | No; it counts UTF-16 code units, not grapheme clusters. |
| "Using `BufferedReader` turns the return value into byte count." | No; buffering does not change the data domain. |

## 15. Practical Application Scenarios

### 15.1. Copying a JSON file with a known encoding

JSON over the network is usually transmitted as UTF-8 per its specification. When reading/writing **text data** and having a reason to process at the character level, use Reader/Writer with an explicit charset. However, if the task is merely to save the exact received **byte payload** for digital signature/hash verification, keep the original using a byte stream. Decoding and re-encoding may fail to preserve the exact bytes used to verify the signature.

### 15.2. Converting a file from one charset to another

Suppose a system needs to convert file content from ISO-8859-1 to UTF-8. `Reader.transferTo` fits well as the step transferring decoded characters:

~~~java
try (var reader = new InputStreamReader(input, StandardCharsets.ISO_8859_1);
     var writer = new OutputStreamWriter(output, StandardCharsets.UTF_8)) {
    reader.transferTo(writer);
}
~~~

You must confirm the input is truly Latin-1; if source data does not use that charset, the result will be corrupted. If characters cannot be represented in the destination charset, choose an error-reporting or replacement policy as in Sections 7.3 and 11.2.

### 15.3. Copying a PNG file

Use:

~~~java
try (var in = Files.newInputStream(pngPath);
     var out = Files.newOutputStream(copyPath)) {
    in.transferTo(out);
}
~~~

This is an excerpt inside a method with `Path` variables `pngPath` and `copyPath`. Do not use `InputStreamReader` and `OutputStreamWriter` for PNGs: that is binary data.

### 15.4. Reading a text template and writing to a Writer

If you already have a `Reader` obtained from a text template and a `Writer` for a text response, `reader.transferTo(writer)` expresses the exact intent of transferring all remaining characters. However, if the template needs variable substitution, HTML escaping, data filtering, or content transformation, `transferTo` alone **does not perform those operations**; you must insert separate processing and security checks at the business layer.

### 15.5. Copying responses over a socket

Message boundaries and EOF must be considered. `transferTo` keeps reading until the Reader runs out of data; on a persistent connection carrying multiple messages, a stream may not reach EOF immediately after the current message. If the protocol uses a length prefix or delimiter, use a framed reading mechanism; do not call `transferTo` on the whole socket thinking "it will stop automatically after one JSON."

## 16. Practical Exercises with Answers

### Question 1 — Return unit

~~~java
var source = new StringReader("ABC");
var destination = new StringWriter();
long transferred = source.transferTo(destination);
~~~

**Answer:** `transferred == 3`. It is the number of character units, not the byte length in some charset.

### Question 2 — UTF-8 and accented characters

~~~java
var text = "é";
var bytes = text.getBytes(StandardCharsets.UTF_8);
~~~

**Answer:** `text.length() == 1`, yet `bytes.length == 2`. If `text` is transferred via `StringReader.transferTo(StringWriter)`, the count is `1`.

### Question 3 — Emoji

~~~java
var text = "\uD83D\uDE00";
~~~

**Answer:** `text.length() == 2`, `text.codePointCount(0,text.length()) == 1`, and UTF-8 encoded bytes have length `4`. `Reader.transferTo` transfers two `char` units.

### Question 4 — Byte stream

~~~java
byte[] input = {0, (byte) 0xFF, 1};
~~~

**Question:** Need to copy the exact bytes to destination; which API should be chosen?

**Answer:** `InputStream.transferTo(OutputStream)` or an equivalent byte-copy API. Do not use `Reader`/`Writer` because `0xFF` is not valid standalone UTF-8.

### Question 5 — Read after transfer

~~~java
var reader = new StringReader("HELLO");
reader.read(); // H
var out = new StringWriter();
long n = reader.transferTo(out);
~~~

**Answer:** `n == 4`, `out.toString().equals("ELLO")`, and reading further from the reader returns EOF `-1` when the transfer completes normally.

### Question 6 — Changing charset

Input is encoded in ISO-8859-1 and output requires UTF-8. Question: where should `Reader.transferTo` be placed?

**Answer:** Between `InputStreamReader(input, ISO_8859_1)` and `OutputStreamWriter(output, UTF_8)`. The Reader counts decoded characters; the two byte ends may have different lengths.

### Question 7 — Has the Writer closed yet?

~~~java
var source = new StringReader("Hi");
var destination = new StringWriter();
source.transferTo(destination);
destination.write("!");
~~~

**Answer:** Succeeds; `transferTo` does not close the Writer. If the destination is buffered and data must be delivered immediately, call `flush()` per contract. The scope owning the resources must take responsibility for closing.

### Question 8 — Binary data with charset error

`new String(binary, UTF_8).getBytes(UTF_8)` no longer matches the source bytes. Why?

**Answer:** Source bytes may fail to decode into valid UTF-8 text, leading to replacement or error handling; character round-trips do not preserve arbitrary binary byte sequences.

### Question 9 — Copying and line breaks

A Reader has two lines of text, one ending in CRLF and the other ending in LF. Does `transferTo` automatically convert both to the OS newline?

**Answer:** No. It transfers `char`s as read, keeping CR and LF. Only using `readLine` followed by `newLine` can rewrite line endings according to the program's choice.

### Question 10 — Canceling network data transfer

`reader.transferTo(writer)` on a socket without EOF keeps blocking. What is the cause?

**Answer:** The method reads until EOF and has no byte/char limit or built-in timeout. Design message framing, timeouts, and cancellation per the protocol/transport contract, or a bounded read loop.

### Question 11 — Result on IOException

A Writer received some characters and then threw `IOException`. Can you proceed and assert the destination file is still empty?

**Answer:** No. Output may have been partially written; cleanup or a mechanism to publish the file only on completion is required.

### Question 12 — Does `String.length` measure visible letters?

**Answer:** No. `String.length` counts UTF-16 code units, which can differ from code points and grapheme cluster count. `Reader.transferTo` uses the same Java character counting unit in the illustrated cases.

## 17. Code Review Checklist for `Reader.transferTo`

- [ ] Is the source **text** or **binary**? If binary, is Reader/Writer being misused?
- [ ] Have the actual input charset and output format charset been identified?
- [ ] Are Reader/Writer initialized and resource-managed properly?
- [ ] Is it understood that the `long` returned by Reader is the **UTF-16 code unit count**, not byte/code point count?
- [ ] Are null, I/O errors, partially written output, and unencodable-character scenarios handled?
- [ ] Is an explicit charset used instead of accidentally relying on a default?
- [ ] Does the data contain emojis/non-BMP Unicode characters? Are surrogate pairs tested?
- [ ] For binary data, are checks done with `Arrays.equals` or byte hashes rather than decode/encode string comparisons?
- [ ] If using `BufferedWriter` and keeping it open, is it flushed when needed?
- [ ] If using try-with-resources, is it clear who owns the underlying streams?
- [ ] Does the source have a deterministic EOF? Are timeouts/size limits needed to prevent infinite transfers?
- [ ] Do BOM, line endings, or byte representation need to be preserved intact for digital signature verification?
- [ ] If transcoding is needed, has a `REPORT`/`REPLACE` policy been chosen for malformed data and unsupported target characters?
- [ ] If content normalization is required, is a dedicated text-transformation step implemented instead of expecting `transferTo` to handle it?
- [ ] For large files, have you avoided loading everything into a `String` unnecessarily and benchmarked under the actual workload?

## 18. Authoritative Official References

- [Java SE API — `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): transfers all remaining characters, returns character count, does not close input/output; since Java 10.
- [Java SE API — `InputStream.transferTo(OutputStream)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html#transferTo(java.io.OutputStream)): transfers bytes, returns byte count; since Java 9.
- [Java SE API — `InputStreamReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): byte → character bridge, decoding per charset.
- [Java SE API — `OutputStreamWriter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html): character → byte bridge, encoding per charset.
- [Java SE API — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charset constants such as UTF-8, ISO-8859-1, UTF-16LE.
- [Java SE API — `CharsetDecoder` and `CodingErrorAction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): reporting/replacing malformed bytes.
- [Java SE API — `Files.newBufferedReader` and `newBufferedWriter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): reading/writing text files with a specified charset.
- [Java SE API — `Files.copy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): copying file bytes without passing through the character layer.
- [Java Language Specification — Unicode, Characters, and `char`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.1): Java uses UTF-16 code units for `char` and source text processing.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): context on default charset in JDK 18+, and why data formats should still specify charset explicitly.

**In summary:** `Reader.transferTo(Writer)` belongs to the **character** domain and returns the number of **UTF-16 code units** transferred, whereas `InputStream.transferTo(OutputStream)` belongs to the **byte** domain and returns the number of **bytes**. Use `InputStreamReader`/`OutputStreamWriter` bridges when intentional decoding/encoding is needed, always specify charsets explicitly, and manage close/flush and I/O errors. If preserving binary data or byte-for-byte fidelity is required, **do not pass the data through Reader/Writer**.
