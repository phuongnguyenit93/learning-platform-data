# Keeping Encoding Explicit at File and Network Boundaries in Java

## 1. Why Is Encoding a Data Contract?

In Java, a `String` represents **text**; files on disk, network packets, and HTTP payloads are stored/transmitted as **bytes**. Every transition between the two worlds requires a character encoding rule (`charset`):

~~~text
Java String  -- encode with charset -->  byte[] / file / network
Java String  <-- decode with charset --  byte[] / file / network
~~~

For example, Vietnamese characters, emoji, and Japanese text can take multiple bytes in **UTF-8**. If the writer encodes with UTF-8 while the reader decodes with ISO-8859-1 or another code page, strings can turn into garbled characters (*mojibake*) even though the bytes on disk and network are completely intact.

Rule: **choose the charset according to the data specification, specify it explicitly at the encode/decode boundary, and use it consistently in both directions**. For new protocols/files controlled by your team, UTF-8 is typically the right choice:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

`StandardCharsets.UTF_8` is a standard built-in constant, avoiding charset name lookups and `UnsupportedEncodingException` handling. If an external format **specifies a different charset**, you must use the exact charset required by that format; you cannot switch arbitrarily to UTF-8 and expect the receiving system to read it correctly.

### Why Does This Matter for Java 15 and Current Java Releases?

- In **Java 15–17**, many APIs fall back to the environment's default charset when no `Charset` is passed; results can vary by operating system and configuration.
- Starting in **Java 18**, JEP 400 standardized UTF-8 as the default charset for many Java SE APIs, though compatibility/configuration options still exist. **Do not rely on defaults** when exchanging data between systems or enforcing a protocol contract.
- Some APIs, such as `Files.readString(Path)` and `Files.writeString(Path, ...)`, **already used UTF-8 by specification since Java 11**. Using the overload taking `StandardCharsets.UTF_8` is not to fix a bug in those overloads, but to make the data contract explicit in code and consistent with other APIs.

This lesson uses APIs that still apply in modern Java, requiring no legacy workarounds or experimental flags.

## 2. Do Not Confuse Characters, UTF-16, and Bytes

`String.length()` counts **UTF-16 code units** (`char`), not UTF-8 bytes and not necessarily Unicode code points. Those are three distinct quantities:

~~~java
String text = "Chào 🌍";

int units = text.length();                         // 7 UTF-16 units
int points = text.codePointCount(0, text.length()); // 6 code points
int byteCount = text.getBytes(StandardCharsets.UTF_8).length; // 10 bytes
~~~

In this example, `à` occupies 2 UTF-8 bytes; the emoji `🌍` occupies 4 UTF-8 bytes and 2 UTF-16 units. This discrepancy occurs even when the Java string representation is completely valid.

**Practical consequences:**

- When a protocol specifies **length in bytes**, use `bytes.length` after encoding, not `text.length()`.
- For files, `Files.size(path)` returns the file size in bytes, which does not equal `String` character count.
- For HTTP, `Content-Length` describes the byte length of the message body (per HTTP rules), not the UTF-16 unit count. HTTP libraries usually compute this automatically; do not set the header manually using `text.length()`.
- When processing Unicode characters by code point, use APIs like `codePointCount`/`codePoints()` instead of assuming each `char` is a complete character.

## 3. Reading and Writing Text Files with an Explicit Charset

### 3.1. Small Files: `Files.writeString` and `Files.readString`

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("notes.txt");
String text = "Chào 🌍";

Files.writeString(path, text, StandardCharsets.UTF_8);
String loaded = Files.readString(path, StandardCharsets.UTF_8);
System.out.println(text.equals(loaded)); // true
~~~

These overloads were introduced in Java 11 and remain relevant. `writeString` encodes text into bytes using the specified charset; `readString` reads bytes and decodes with the same charset. Unless other open options are supplied, `writeString` creates the file if it does not exist and overwrites existing content.

**Caution:** `Files.writeString/readString` suit small-to-medium files and are not optimal when processing very large files under memory constraints. `readString` loads the entire file into a single `String` in memory.

### 3.2. Large Files: `BufferedReader`/`BufferedWriter` with `Charset`

~~~java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process line by line without loading the entire file into memory.
        System.out.println(line);
    }
}

try (var writer = Files.newBufferedWriter(
        Path.of("output.txt"), StandardCharsets.UTF_8)) {
    writer.write("Xin chào");
    writer.newLine();
}
~~~

This snippet is **context-dependent illustrative code**, assuming `path` was declared as in the previous example. `readLine()` **strips line terminators** from the returned line; `newLine()` writes the platform's line separator. Charset and line-ending conventions are **two separate concerns**: if a format requires exact LF endings, write `"\n"` explicitly instead of calling `newLine()`.

Do not confuse file encoding with **source file encoding**. When `.java` files contain Vietnamese characters, compile with `javac -encoding UTF-8 ...` to specify how the compiler reads source files. That is a **different** encoding boundary from `Files.writeString` at runtime.

### 3.3. When Files Have Legacy or Explicitly Different Encodings

If you must read a file documented as ISO-8859-1 (or another charset), pass the matching charset:

~~~java
String text = Files.readString(path, StandardCharsets.ISO_8859_1);
~~~

Do not try to repair encoding errors by decoding wrongly and calling `replace(...)` across garbled characters. The proper workflow is to **identify the source data's charset, decode it accurately, and re-encode to UTF-8 only when converting formats**. Guessing encodings from raw bytes is not always reliable; rely on specifications, metadata, or producer agreements.

## 4. Streams and Sockets: Specify Charset Where Bytes Meet Text

Network I/O and many I/O libraries expose `InputStream`/`OutputStream` (byte streams). When sending text, wrap them in an encode/decode layer with an explicit charset:

~~~java
try (var writer = new java.io.OutputStreamWriter(
        outputStream, StandardCharsets.UTF_8)) {
    writer.write("Xin chào");
    writer.flush();
}

try (var reader = new java.io.InputStreamReader(
        inputStream, StandardCharsets.UTF_8)) {
    char[] buffer = new char[1024];
    int n = reader.read(buffer);
    // n is the number of char units read, NOT the number of bytes.
}
~~~

This is **illustrative code**, where `inputStream` and `outputStream` must be provided by the application. Closing `InputStreamReader` or `OutputStreamWriter` can also close the underlying byte stream; manage socket lifecycles and half-closes according to the protocol rather than closing wrappers prematurely before sending the full message.

**A charset does not replace message framing.** TCP transmits a *byte stream* and does not split whole text messages per `read` call. Both endpoints must agree on how message boundaries are delimited: byte length, delimiter, protocol structure, or connection half-close. If using newlines as delimiters, specify LF vs. CRLF, escaping, and how embedded newlines in data are handled.

When working directly with `byte[]`, specify the charset right at the conversion call:

~~~java
byte[] body = text.getBytes(StandardCharsets.UTF_8);
String restored = new String(body, StandardCharsets.UTF_8);
~~~

The same rule applies to message queues, objects stored in blob storage, byte caches, custom sockets, and binary protocols containing text fields.

## 5. HTTP: Aligning Actual Bytes, `Content-Type`, and Response Readers

### 5.1. Sending a Text Body with `java.net.http.HttpClient`

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.invalid/echo"))
    .header("Content-Type", "text/plain; charset=UTF-8")
    .POST(HttpRequest.BodyPublishers.ofString(
            text, StandardCharsets.UTF_8))
    .build();
~~~

This is an **illustrative request-building snippet** that makes no network call and is not a standalone program; it requires `import java.net.URI;`, `import java.net.http.HttpRequest;`, and a `text` variable. `example.invalid` is a placeholder address, not a live endpoint.

- `BodyPublishers.ofString(text, StandardCharsets.UTF_8)` encodes the string as UTF-8 bytes for transmission.
- The `Content-Type: text/plain; charset=UTF-8` header **declares** the body's media type and charset to the receiving system.
- **Both must agree**. Setting a UTF-8 header while encoding with another charset, or vice versa, is a communication bug.
- `BodyPublishers.ofString(text)` without a `Charset` also uses UTF-8 by specification; the charset overload makes the intent explicit.
- Do not set `Content-Length` manually from `String.length()`. `HttpClient` manages body transmission and byte length; `BodyPublisher.contentLength()` supplies the expected byte count when known.

### 5.2. Receiving Responses with the Right Charset

When an **API contract requires UTF-8**, instruct the body handler to decode with UTF-8:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
String responseText = response.body();
~~~

This is **illustrative code**, where `client` is an existing `HttpClient`; the example makes no real connection. Do not force UTF-8 if an external API declares another charset and the format allows it.

The parameterless `HttpResponse.BodyHandlers.ofString()` uses the charset from the response `Content-Type` header if present and supported; if absent or unsupported, it defaults to UTF-8. Using `ofString(StandardCharsets.UTF_8)` explicitly enforces UTF-8 decoding per your system contract. If strict validation of raw bytes or custom header inspection is needed, receive `BodyHandlers.ofByteArray()` and validate/decode with `CharsetDecoder`.

**Distinctions:**

- `Content-Type` and its `charset` parameter: specify what content type the body is and how characters are encoded, if the media type uses that parameter.
- `Content-Encoding` (such as gzip): describes compression/representation encoding, **distinct from charset**. Data must be decoded in the proper protocol order.
- Some media types such as JSON have their own charset rules; do not attach `charset` indiscriminately or ignore format standards. For JSON exchanged between modern systems, UTF-8 is the standard per RFC 8259.

## 6. Detecting Invalid UTF-8 Instead of Silently Replacing Characters

Not every byte sequence is valid UTF-8. Some byte-to-`String` conversions replace malformed bytes with the replacement character `U+FFFD` (the `` character), letting the application keep running at the risk of **silently losing data**:

~~~java
byte[] malformed = {(byte) 0xC3, (byte) 0x28};
String replaced = new String(malformed, StandardCharsets.UTF_8);
boolean wasReplaced = replaced.contains("\uFFFD"); // true
~~~

When text requires integrity (identifiers, signatures, configuration files, transactions, data needing exact persistence), configure a decoder in **REPORT** mode:

~~~java
String decoded = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(malformed))
        .toString();
~~~

This snippet must appear inside a `try/catch (CharacterCodingException)` block or a method declaring `throws`. On the intentionally malformed bytes above, `decode` **throws `CharacterCodingException`** (or a subclass), letting the application reject the payload or return a clear error. `CharsetDecoder`, `CodingErrorAction`, and `ByteBuffer` reside in `java.nio.charset` / `java.nio`.

Convenience APIs do not all share the same error policy: `Files.readString(path, charset)` throws `IOException` when bytes cannot be decoded under the charset, whereas `new String(bytes, charset)` typically substitutes `U+FFFD`. Choose error behavior **deliberately**, and never treat an API returning a `String` as proof that the input was valid.

If text carries a **BOM** or encoding metadata, follow the format's specification. Do not assume every UTF-8 file has a BOM or that every decoder strips a BOM automatically. BOM, charset, and Unicode normalization are distinct concepts.

## 7. Complete Java 15+/17+ Program and Exact Output

Save as UTF-8 file **`ExplicitEncodingDemo.java`**. The program:

1. Creates text containing Vietnamese and an emoji; compares `String.length()` with byte length.
2. Encodes/decodes with UTF-8 and tests incorrect decoding with ISO-8859-1.
3. Writes/reads a temporary file, deleting it in `finally`.
4. Simulates two endpoints sending/receiving bytes via **in-memory** streams (no sockets opened, no Internet calls).
5. Builds an HTTP request object to verify its header and body byte count (**without sending the request**).
6. Tests malformed UTF-8 using a strict decoder.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.StringWriter;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ExplicitEncodingDemo {
    public static void main(String[] args) throws Exception {
        String text = "Chào 🌍";
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        boolean bytesOK = text.equals(new String(bytes, StandardCharsets.UTF_8));

        System.out.println("utf16Units=" + text.length());
        System.out.println("codePoints=" + text.codePointCount(0, text.length()));
        System.out.println("utf8Bytes=" + bytes.length);
        System.out.println("bytesRoundTrip=" + bytesOK);
        System.out.println("wrongCharsetMatches=" +
                text.equals(new String(bytes, StandardCharsets.ISO_8859_1)));

        Path file = Files.createTempFile("utf8-example-", ".txt");
        boolean fileOK;
        try {
            Files.writeString(file, text, StandardCharsets.UTF_8);
            fileOK = text.equals(Files.readString(file, StandardCharsets.UTF_8));
            System.out.println("fileSizeBytes=" + Files.size(file));
            System.out.println("fileRoundTrip=" + fileOK);
        } finally {
            Files.deleteIfExists(file);
        }

        ByteArrayOutputStream networkBuffer = new ByteArrayOutputStream();
        try (OutputStreamWriter writer = new OutputStreamWriter(
                networkBuffer, StandardCharsets.UTF_8)) {
            writer.write(text);
        }
        byte[] wireBytes = networkBuffer.toByteArray();
        StringWriter received = new StringWriter();
        try (InputStreamReader reader = new InputStreamReader(
                new ByteArrayInputStream(wireBytes), StandardCharsets.UTF_8)) {
            reader.transferTo(received);
        }
        boolean networkOK = text.equals(received.toString());
        System.out.println("wireBytes=" + wireBytes.length);
        System.out.println("networkRoundTrip=" + networkOK);

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://example.invalid/echo"))
                .header("Content-Type", "text/plain; charset=UTF-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        text, StandardCharsets.UTF_8))
                .build();
        String mediaType = request.headers()
                .firstValue("Content-Type").orElse("");
        long httpLength = request.bodyPublisher()
                .orElseThrow().contentLength();
        System.out.println("httpContentType=" + mediaType);
        System.out.println("httpBodyBytes=" + httpLength);

        byte[] malformed = {(byte) 0xC3, (byte) 0x28};
        boolean rejected = false;
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformed));
            System.out.println("invalidUtf8=unexpected");
        } catch (CharacterCodingException expected) {
            rejected = true;
            System.out.println("invalidUtf8=rejected");
        }
        boolean replacementUsed = new String(malformed, StandardCharsets.UTF_8)
                .contains("\uFFFD");
        System.out.println("replacementUsed=" + replacementUsed);

        System.out.println("checks=" + (
                text.length() == 7
                && text.codePointCount(0, text.length()) == 6
                && bytes.length == 10
                && bytesOK && fileOK && networkOK
                && wireBytes.length == bytes.length
                && mediaType.equals("text/plain; charset=UTF-8")
                && httpLength == bytes.length
                && rejected && replacementUsed));
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 ExplicitEncodingDemo.java
java ExplicitEncodingDemo
~~~

The program also compiles cleanly with `--release 15`, as these APIs were already available in Java 15 and earlier. Actual output verified with JDK 24:

~~~text
utf16Units=7
codePoints=6
utf8Bytes=10
bytesRoundTrip=true
wrongCharsetMatches=false
fileSizeBytes=10
fileRoundTrip=true
wireBytes=10
networkRoundTrip=true
httpContentType=text/plain; charset=UTF-8
httpBodyBytes=10
invalidUtf8=rejected
replacementUsed=true
checks=true
~~~

Key takeaways from the output: `utf16Units=7` differs from `utf8Bytes=10`; the file and HTTP body are **10 bytes** long. Consistent encoding yields a clean round-trip; decoding with the wrong charset fails to match the original text; and the strict decoder catches invalid UTF-8.

## 8. Checklist for Real-World Projects

| Boundary | Rule to apply | Mistake to avoid |
| --- | --- | --- |
| Writing text files | `Files.writeString(path, text, UTF_8)` or writer with charset | Relying on an API's default charset that can differ across runtimes |
| Reading text files | `Files.readString(path, UTF_8)` / `newBufferedReader(path, UTF_8)` | Using the wrong charset; ignoring malformed bytes |
| Text to bytes | `text.getBytes(UTF_8)` | Calling `getBytes()` without specifying charset at a boundary |
| Bytes to text | `new String(bytes, UTF_8)` or `REPORT` decoder | Blindly assuming incoming bytes are always valid |
| Text streams/sockets | `InputStreamReader` / `OutputStreamWriter` with `UTF_8` | Specifying charset on one side only; omitting framing |
| HTTP request text | `BodyPublishers.ofString(text, UTF_8)` and matching `Content-Type` | Header declares UTF-8 while sent bytes use another encoding |
| HTTP response text | Determine charset from contract/header, select matching `BodyHandlers` | Hard-coding a decode charset against contract; ignoring invalid data |
| Body size | Measure `bytes.length`, not `String.length()` | Miscomputed lengths for accented letters and emoji |
| Compiling `.java` | Pass `javac -encoding UTF-8` for explicit source encoding | Confusing source file charset with runtime data charset |

Special cases: do not force UTF-8 into a protocol that requires UTF-16 or ISO-8859-1; do not encode binary files as if they were text; and do not expect UTF-8 consistency alone to resolve Unicode normalization differences (`NFC/NFD`). **A charset defines how characters map to bytes; it does not normalize Unicode characters.**

### Three Top Mistakes to Remember

1. **Omitting the charset parameter and running across different machines:** newer Java releases have more UTF-8 defaults, yet data-exchange contracts should remain runtime-independent.
2. **Counting characters instead of bytes:** file sizes, frame lengths, and network payloads are measured in bytes; Unicode code points and UTF-16 units do not correspond 1:1.
3. **Specifying UTF-8 only on the sending side:** the receiver must apply the same standard, and the system should detect invalid data when business rules require accuracy.

## Official References

- Java SE 25 API: `StandardCharsets` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html
- Java SE 25 API: `Files`, `readString`/`writeString` overloads — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html
- Java SE 25 API: `HttpRequest.BodyPublishers` / `HttpResponse.BodyHandlers` — https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- OpenJDK, JEP 400 *UTF-8 by Default* (Java 18): https://openjdk.org/jeps/400
- IETF RFC 9110, HTTP `Content-Type` and `charset`: https://www.rfc-editor.org/rfc/rfc9110#section-8.3
- IETF RFC 8259, JSON and character encoding: https://www.rfc-editor.org/rfc/rfc8259#section-8.1
