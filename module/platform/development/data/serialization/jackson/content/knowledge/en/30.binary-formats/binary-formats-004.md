# Working with Binary Data Without Defaulting to Strings

Binary data such as images, PDFs, compressed files, audio, or encrypted content is not text. When embedding it into JSON, Jackson typically represents a byte array (`byte[]`) as a Base64 string because JSON has no dedicated byte-string type. That does not mean the application should manually convert bytes into a `String` before passing them to Jackson.

With JSON, you can let Jackson encode/decode Base64 directly from `byte[]`, or use the streaming API to read from an `InputStream` and write to an `OutputStream` without allocating a large byte array in the application. If the protocol allows binary formats such as CBOR or Smile, Jackson can also write binary values as native binary tokens instead of Base64 text.

The right choice depends on the transport contract, data size, consumer compatibility, and memory limits.

## 1. Why Arbitrary Bytes Should Not Be Converted to a String

A PNG, PDF, or ZIP file is a byte sequence following its own format. Those bytes are not necessarily valid UTF-8 text.

Common mistake:

~~~java
String text = new String(fileBytes, StandardCharsets.UTF_8);
String json = mapper.writeValueAsString(text);
~~~

If bytes are not valid UTF-8, decoding may replace invalid bytes with replacement characters or produce altered content. When converting the `String` back to bytes, the original data may already be corrupted.

For example, an image file may contain bytes that do not form a valid UTF-8 sequence. A charset decoder's job is not to preserve arbitrary bytes; it interprets bytes according to a text encoding.

Only convert to `String` when the data is genuinely text and the encoding is known, such as a UTF-8 text file. For binary content, keep `byte[]`, a stream, or a binary container.

## 2. JSON Has No Dedicated Binary Type

Standard JSON has object, array, string, number, boolean, and null types. There is no `byte[]` or binary blob type.

Therefore, when binary data is embedded in JSON, applications commonly use Base64 to represent bytes as ASCII characters.

~~~json
{
  "fileName": "hello.txt",
  "contentType": "text/plain",
  "content": "SGVsbG8sIHdvcmxkIQ=="
}
~~~

The `content` value is Base64 of the content bytes. Syntactically it is a JSON string, while its meaning under the API contract is encoded binary data.

Base64 is encoding, not encryption. Any consumer with the data can decode it. Do not use Base64 to hide secrets.

## 3. Let Jackson Handle byte[] Directly

Jackson Databind has built-in serializers/deserializers for `byte[]`. When serializing a `byte[]` property in JSON, Jackson usually writes the value as a Base64 string. When deserializing, Jackson decodes Base64 into a byte array.

DTO:

~~~java
public class Attachment {
    private String fileName;
    private String contentType;
    private byte[] content;

    public String getFileName() {
        return fileName;
    }

    public void setFileName(String fileName) {
        this.fileName = fileName;
    }

    public String getContentType() {
        return contentType;
    }

    public void setContentType(String contentType) {
        this.contentType = contentType;
    }

    public byte[] getContent() {
        return content;
    }

    public void setContent(byte[] content) {
        this.content = content;
    }
}
~~~

Serialize:

~~~java
ObjectMapper mapper = new ObjectMapper();

Attachment attachment = new Attachment();
attachment.setFileName("hello.txt");
attachment.setContentType("text/plain");
attachment.setContent("Hello, world!".getBytes(StandardCharsets.UTF_8));

String json = mapper.writeValueAsString(attachment);
~~~

The JSON looks like:

~~~json
{
  "fileName": "hello.txt",
  "contentType": "text/plain",
  "content": "SGVsbG8sIHdvcmxkIQ=="
}
~~~

Deserialize:

~~~java
Attachment restored = mapper.readValue(json, Attachment.class);
byte[] originalBytes = restored.getContent();
~~~

There is no need to call `Base64.getEncoder().encodeToString(...)` before serializing or manually decode after deserializing. Jackson performs the conversion based on the `byte[]` type.

### 3.1. byte[] Differs from Byte[]

Java has both the primitive array `byte[]` and the wrapper array `Byte[]`. Jackson has specialized support for `byte[]` to represent binary data as Base64. `Byte[]` is an array of wrapper objects and may follow standard array handling rather than the specialized binary serializer.

If the goal is storing file bytes, prefer `byte[]`. Do not switch to `Byte[]` just to get a JSON array of numbers; if the API truly needs each byte as a number, define that representation explicitly and consider its size impact.

## 4. How Much Larger Does Base64 Make Data?

With Base64, every 3 input bytes are represented by 4 characters. The string size is approximately:

\[
4 \times \left\lceil \frac{n}{3} \right\rceil
\]

where `n` is the original byte count. Thus, Base64 typically increases content size by about one-third, excluding JSON overhead.

Approximate examples:

| Original bytes | Base64 size |
|---:|---:|
| 3 B | 4 characters |
| 1 KiB | about 1,368 characters |
| 1 MiB | about 1.33 MiB |
| 10 MiB | about 13.33 MiB |

If holding `byte[]`, the Base64 `String`, and the entire JSON `String` simultaneously, the application may keep multiple copies of the data on the heap. For large files, this easily causes memory pressure and garbage collection overhead.

`byte[]` is convenient for small or medium payloads. For large payloads, streaming or separating binary data out of JSON is usually more appropriate.

## 5. Writing Binary to JSON with JsonGenerator.writeBinary

Jackson Core provides the `JsonGenerator.writeBinary(...)` API. This API writes bytes as a Base64 string according to the JSON generator's rules. The application does not need to construct an intermediate Base64 `String`.

Example with `byte[]`:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.ByteArrayOutputStream;
import java.io.IOException;

JsonFactory factory = new JsonFactory();
byte[] fileBytes = loadFileBytes();

try (ByteArrayOutputStream output = new ByteArrayOutputStream();
     JsonGenerator generator = factory.createGenerator(output)) {

    generator.writeStartObject();
    generator.writeStringField("fileName", "report.pdf");
    generator.writeFieldName("content");
    generator.writeBinary(fileBytes);
    generator.writeEndObject();
    generator.flush();

    byte[] jsonBytes = output.toByteArray();
}
~~~

`writeBinary(fileBytes)` writes the field value as a JSON Base64 string. `jsonBytes` contains the bytes of the entire serialized JSON document; it is not the raw bytes of the file.

When writing to an HTTP response or a file, you can create the generator directly on the target `OutputStream` instead of using `ByteArrayOutputStream`, avoiding holding the entire JSON output in memory.

### 5.1. Selecting a Base64 Variant When Required by the Contract

Jackson provides `Base64Variants` to select a Base64 convention:

~~~java
import com.fasterxml.jackson.core.Base64Variants;

generator.writeBinary(
    Base64Variants.getDefaultVariant(),
    fileBytes,
    0,
    fileBytes.length
);
~~~

Producer and consumer must agree on the variant. For JSON strings, you should normally use a variant without line breaks for broad compatibility. Do not switch to URL-safe Base64 unless the API explicitly specifies it.

If using the default `byte[]` Databind serializer, Jackson applies the mapper/generator's default variant. Only customize the variant when there is a specific contract requirement.

## 6. Streaming a File into JSON Without Loading the Whole File into byte[]

For large files, use the overload that accepts an `InputStream`:

~~~java
import com.fasterxml.jackson.core.Base64Variants;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public void writeAttachment(Path file, OutputStream output)
        throws IOException {

    JsonFactory factory = new JsonFactory();

    try (JsonGenerator generator = factory.createGenerator(output);
         InputStream input = Files.newInputStream(file)) {

        generator.writeStartObject();
        generator.writeStringField("fileName", file.getFileName().toString());
        generator.writeFieldName("content");

        // -1 requests reading binary input until EOF.
        generator.writeBinary(
            Base64Variants.getDefaultVariant(),
            input,
            -1
        );

        generator.writeEndObject();
    }
}
~~~

The generator encodes data from the stream and writes it to the output in chunks. The application does not need to call `Files.readAllBytes()` to allocate a `byte[]` as large as the file.

This overload takes `int dataLength`; pass the known length if it fits within `int` limits, or `-1` to read until EOF per the API. For streams larger than the size limits supported by your API/transport, use a dedicated streaming upload/download protocol or split into independent objects per contract rather than creating a single JSON document containing a giant blob.

Close streams with proper ownership. In this example, the method owns the `InputStream` and closes it. `JsonGenerator` normally closes its output target when the generator closes; if the caller needs to keep the output stream open, configure auto-close target behavior per your Jackson version's API or use an appropriate wrapper to separate ownership.

## 7. Reading Base64 from JSON into an OutputStream

If using a DTO with a `byte[]` field, Jackson materializes the entire binary payload into an array. For large files, you can use a streaming parser to decode directly into an `OutputStream`.

JSON:

~~~json
{
  "fileName": "report.pdf",
  "content": "JVBERi0xLjQK..."
}
~~~

Example:

~~~java
import com.fasterxml.jackson.core.Base64Variants;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public void readAttachment(InputStream input, OutputStream fileOutput)
        throws IOException {

    JsonFactory factory = new JsonFactory();

    try (JsonParser parser = factory.createParser(input)) {
        if (parser.nextToken() != JsonToken.START_OBJECT) {
            throw new IOException("Expected an attachment object");
        }

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if ("content".equals(fieldName)) {
                if (valueToken != JsonToken.VALUE_STRING) {
                    throw new IOException("content must be a Base64 string");
                }

                parser.readBinaryValue(
                    Base64Variants.getDefaultVariant(),
                    fileOutput
                );
            } else {
                parser.skipChildren();
            }
        }
    }
}
~~~

`readBinaryValue(...)` reads the current Base64 value and writes the decoded bytes into `OutputStream`. This avoids allocating an application-level `byte[]` the size of the entire file.

The parser still has to read and decode the JSON text content. It may use internal buffers; streaming avoids materializing the entire binary payload into another large array in the application, rather than meaning every layer is completely unbuffered.

If the `content` field is missing, `null`, or the wrong type, the application should reject it per the contract. The example above illustrates the read flow; production code should verify required fields, limit total bytes written, handle duplicate properties, and only commit the file after the entire JSON document is valid.

## 8. Do Not Use writeRaw to Insert Arbitrary Bytes into JSON

Do not attempt to write raw binary into JSON using:

~~~java
generator.writeRaw(binaryData);
~~~

JSON text requires data to conform to UTF-8 JSON syntax. An arbitrary byte sequence can contain control characters, invalid bytes, or characters that break JSON structure.

`writeRaw(...)` is intended for JSON text content already guaranteed to be valid at that exact position, not for uploading binary data. Use `writeBinary(...)` so Jackson encodes bytes as a Base64 JSON string.

Similarly, do not concatenate strings manually:

~~~java
String json = "{\"content\":\"" + base64 + "\"}";
~~~

String concatenation easily introduces escaping, quoting, and encoding bugs and can accidentally write data in the wrong place. Use `JsonGenerator` or Databind to manage JSON structure.

## 9. byte[] and Streaming Parsers Can Be Combined with DTOs

For small/medium files, a DTO with `byte[]` is usually the simplest option:

~~~java
Attachment attachment = mapper.readValue(
    requestBody,
    Attachment.class
);
~~~

For large files, avoid deserializing the full DTO if the binary field significantly increases heap usage. You can:

1. Use `JsonParser` to read metadata field by field.
2. When reaching the binary field, call `readBinaryValue(...)` to write to a temporary file or object storage stream.
3. Parse through the end of the document and check there is no trailing content.
4. Validate metadata such as filename, content type, and actual size.
5. Commit the temporary file after the document is valid; delete the temporary file if parsing fails.

~~~text
JSON request stream
        |
        v
    JsonParser
        |
        +---- metadata ----> Small DTO / Java variables
        |
        +---- content -----> readBinaryValue(OutputStream)
                                  |
                                  v
                              temp file
                                  |
                                  v
                       parse + validate succeeded?
                           |              |
                          Yes             No
                           |              |
                           v              v
                         commit         delete
~~~

This avoids holding the request body, Base64 `String`, and binary `byte[]` in memory at the same time.

## 10. Using a Native Binary Format: CBOR

If both producer and consumer can use a binary protocol, CBOR is a standardized option. CBOR has a byte string major type, so binary data is represented directly as binary without converting into Base64 text.

Jackson supports CBOR via the artifact:

~~~text
com.fasterxml.jackson.dataformat:jackson-dataformat-cbor
~~~

Example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;

public record BinaryMessage(String name, byte[] content) {}

CBORFactory factory = new CBORFactory();
ObjectMapper cborMapper = new ObjectMapper(factory);

BinaryMessage message = new BinaryMessage(
    "image.bin",
    fileBytes
);

byte[] cborDocument = cborMapper.writeValueAsBytes(message);

BinaryMessage restored = cborMapper.readValue(
    cborDocument,
    BinaryMessage.class
);
~~~

The `content` property is written as a CBOR byte string according to the CBOR format, rather than a JSON Base64 string.

`cborDocument` is still a byte array containing the entire encoded CBOR document. It includes the document structure, field names, and binary payload; it is not solely the raw original payload.

CBOR fits when the consumer ecosystem supports CBOR and the API can publish the corresponding media type/schema. Do not send CBOR bytes to a client expecting JSON and expect it to read them.

## 11. Using Smile to Transmit Binary Data in the Jackson Ecosystem

Smile is a JSON-like binary format from Jackson. It supports structural types similar to JSON and has a way to represent binary values without converting content into Base64 text.

Artifact:

~~~text
com.fasterxml.jackson.dataformat:jackson-dataformat-smile
~~~

Example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.smile.SmileFactory;

SmileFactory factory = new SmileFactory();
ObjectMapper smileMapper = new ObjectMapper(factory);

byte[] smileDocument = smileMapper.writeValueAsBytes(message);

BinaryMessage restored = smileMapper.readValue(
    smileDocument,
    BinaryMessage.class
);
~~~

Smile is useful in Java/Jackson systems or environments that have agreed on this format. It is not JSON text and cannot be read by an ordinary JSON parser. Producer and consumer must agree on codec, version compatibility, framing, and content type.

## 12. How Do JSON Base64, CBOR, and Smile Differ?

| Criterion | JSON + Base64 | CBOR | Smile |
|---|---|---|---|
| Document form | Text JSON | Binary | Binary |
| Binary field | Base64 string | Native byte string | Native binary value |
| Base64 overhead | Yes, ~33% | No Base64 needed | No Base64 needed |
| Visual debuggability in text editor | Higher | Low | Low |
| Compatibility with common JSON clients | High | Requires CBOR support | Requires Smile support |
| Jackson support | Databind/Core | jackson-dataformat-cbor | jackson-dataformat-smile |
| Best fit | Common web APIs, small/medium files | Binary protocols needing an open standard | Ecosystems already using Smile |

No single option is always best. JSON Base64 is easy to interoperate with, but increases size and encode/decode cost. CBOR has a standard binary type, while Smile fits when parties actively choose Jackson's format.

## 13. Binary Inside JSON Differs from a JSON Document Written as byte[]

Two operations are easily confused:

~~~java
byte[] fileBytes = Files.readAllBytes(path);
byte[] jsonBytes = mapper.writeValueAsBytes(attachment);
~~~

- `fileBytes`: raw bytes of the original file.
- `jsonBytes`: UTF-8 bytes of the serialized JSON document; the binary field inside JSON has already been converted to a Base64 string.

If `jsonBytes` is sent, the HTTP body is still JSON text. The fact that the method returns `byte[]` does not make the media type a binary format.

Conversely, with CBOR:

~~~java
byte[] cborBytes = cborMapper.writeValueAsBytes(attachment);
~~~

`cborBytes` is a binary CBOR document. Distinguish formats by `JsonFactory`/codec and content type, not merely by the Java `byte[]` type.

## 14. When Should Binary Be Stored Separately with Only a Reference in JSON?

For very large files or files downloaded many times, it is usually better to store the blob in file/object storage and let JSON carry metadata/references:

~~~json
{
  "fileId": "file_8f31",
  "fileName": "archive.zip",
  "contentType": "application/zip",
  "size": 524288000,
  "sha256": "…"
}
~~~

Flow:

1. Client uploads binary via a dedicated endpoint or object storage upload.
2. Server checks size, checksum, and permissions.
3. Binary is stored in blob storage.
4. JSON resource stores only file ID, metadata, and status.
5. Consumer downloads binary via a separate endpoint or time-limited URL.

Benefits:

- No need to Base64 encode/decode on every JSON read.
- Metadata can be cached separately from file content.
- Binary data can be streamed directly.
- Easy to apply quotas, retention, checksums, and access control.
- Avoids deserializing a DTO containing a large file just to read metadata.

If using signed time-limited URLs, do not log the full URL because query parameters may contain temporary credentials. File references must also undergo access checks; knowing a file ID does not imply permission to download it.

## 15. Size and Integrity Checks

Whether using Base64, CBOR, or streams, binary input still requires validation.

Common checks:

- Limit size before and during reading.
- Do not trust client-supplied `Content-Length`, filename, or MIME type.
- Check file signature/magic bytes when required by the file type.
- Compute a checksum such as SHA-256 if integrity verification is needed.
- Do not use the filename directly as a filesystem path.
- Scan for malware or apply environment-specific file handling policies.
- Write to a temporary file and commit only after the entire request is valid.
- Delete temporary files when parsing, validation, or downstream steps fail.

Example limiting bytes while streaming:

~~~java
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;

public final class LimitedOutputStream extends FilterOutputStream {
    private final long maxBytes;
    private long count;

    public LimitedOutputStream(OutputStream delegate, long maxBytes) {
        super(delegate);
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(int value) throws IOException {
        ensureCapacity(1);
        out.write(value);
        count++;
    }

    @Override
    public void write(byte[] data, int offset, int length)
            throws IOException {
        ensureCapacity(length);
        out.write(data, offset, length);
        count += length;
    }

    private void ensureCapacity(int additional) throws IOException {
        if (additional > maxBytes - count) {
            throw new IOException("Binary payload exceeds configured limit");
        }
    }

    public long getCount() {
        return count;
    }
}
~~~

Wrapping the file output:

~~~java
try (OutputStream file = Files.newOutputStream(tempFile);
     OutputStream limited = new LimitedOutputStream(file, maxBytes)) {

    parser.readBinaryValue(
        Base64Variants.getDefaultVariant(),
        limited
    );
}
~~~

Limiting decoded output bytes protects file size and storage. You still need to limit HTTP body/JSON text size at the transport layer because Base64 input is larger than the decoded data.

## 16. Checking Malformed Base64 and Invalid Payloads

If JSON contains a Base64 string with invalid padding or characters outside the accepted alphabet, Jackson may throw a parse/mapping error when decoding.

Do not catch the error and use partially read bytes as a complete file. If streaming directly to a temporary file, delete the temporary file or mark it incomplete when decoding fails.

Also do not rely solely on successful Base64 decoding to conclude a file is safe. Any byte sequence can be encoded into Base64; file format validation and business policies must still be enforced separately.

If an API accepts Base64 strings from multiple sources, clearly publish the variant and whitespace/padding policy. Avoid accepting more variants than necessary as that can cause discrepancies between consumers and the server.

## 17. Testing Binary Serialization

Test with byte values outside ASCII to ensure code does not accidentally decode them as text:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class BinaryJsonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void roundTripsArbitraryBytesThroughBase64() throws Exception {
        byte[] original = new byte[] {
            0x00, 0x01, 0x7F, (byte) 0x80, (byte) 0xFF
        };

        String json = mapper.writeValueAsString(original);
        byte[] decoded = mapper.readValue(json, byte[].class);

        assertArrayEquals(original, decoded);
    }

    @Test
    void serializesByteArrayPropertyAsBase64String() throws Exception {
        Attachment attachment = new Attachment();
        attachment.setFileName("data.bin");
        attachment.setContent(originalBytes());

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(attachment)
        );

        assertTrue(json.get("content").isTextual());
        assertArrayEquals(
            originalBytes(),
            mapper.treeToValue(json.get("content"), byte[].class)
        );
    }

    private byte[] originalBytes() {
        return new byte[] { 0x00, 0x10, (byte) 0xFE, (byte) 0xFF };
    }
}
~~~

For the streaming API, tests should verify:

- JSON output contains a valid Base64 string.
- Reading the stream back produces the exact byte sequence.
- Files exceeding the limit are rejected.
- Malformed Base64 does not leave a completed file.
- Parser errors after the binary field do not cause the temporary file to be committed.
- Streams are closed according to defined ownership.

For CBOR/Smile, tests should use a mapper with the matching factory and read back with the same format. Do not use a JSON mapper to read binary documents.

## 18. Common Mistakes

**Using `new String(bytes, UTF_8)` for arbitrary files.** Charset decoding can alter bytes; only do this for content that is genuinely UTF-8 text.

**Manually Base64-encoding to a `String` before handing it to Jackson.** For `byte[]`, Jackson already has a binary serializer. Manual conversion can allocate extra large copies on the heap.

**Using a `byte[]` DTO for overly large files.** Deserialization will materialize the entire content into an array. Use streaming parsers or upload/download streams.

**Assuming `writeValueAsBytes()` always returns a binary payload.** With a JSON mapper, it returns bytes of the JSON document; binary fields remain Base64 text.

**Using `writeRaw()` to insert bytes into JSON.** JSON text does not support arbitrary bytes; use `writeBinary()`.

**Confusing JSON Base64 with CBOR/Smile.** Base64 is a String inside JSON; CBOR/Smile have native binary representations and require corresponding codecs.

**Not aligning Base64 variants.** URL-safe and MIME variants differ in alphabet/padding; producer and consumer need the same convention.

**Not limiting decoded size.** A Base64 payload can consume large amounts of memory or disk space; enforce limits at both transport and output stream levels.

**Committing a file before the JSON document is completely valid.** An error in a later field could cause the application to store a file from an invalid request. Use a temporary file and commit after validation.

## 19. Takeaways

- Do not convert arbitrary bytes into `String`; charset decoding is only appropriate when data is genuinely text with a known encoding.
- In JSON, Jackson serializes `byte[]` as a Base64 string and deserializes directly back to a byte array.
- `JsonGenerator.writeBinary(...)` encodes binary data without manually building a Base64 `String`.
- `JsonParser.readBinaryValue(...)` decodes directly into an `OutputStream`, useful for large files.
- Base64 increases payload size by about one-third and remains text within JSON.
- `writeValueAsBytes()` on a JSON mapper returns bytes of the entire JSON document, not raw bytes of the binary field.
- CBOR and Smile support native binary values; use `CBORFactory` or `SmileFactory` and align codecs/media types with consumers.
- For large data, prefer streaming or storing blobs separately and passing references/metadata in JSON.
- Limit decoded bytes, verify checksums/file signatures, and only commit files after the request is valid.
- Test with non-ASCII bytes, malformed Base64, large streams, and error/cleanup paths.
