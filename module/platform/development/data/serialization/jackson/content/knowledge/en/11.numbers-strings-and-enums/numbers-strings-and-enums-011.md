# Reading and Writing Binary Data and Base64 Conventions

Java applications often need to exchange non-text data, such as images, PDF files, digital signatures, or the binary contents of an attachment. In Java, this data is commonly represented as `byte[]`, `InputStream`, or a similar data type. JSON, however, is a text format and has no dedicated value type to hold an arbitrary sequence of bytes.

When mapping `byte[]` in JSON, Jackson normally represents the data as a **Base64 string**. When reading a Base64 string into `byte[]`, Jackson decodes that string back into the original bytes. Consequently, a binary payload can travel through JSON without corrupting non-textual bytes.

To use this mechanism properly, you need to understand Base64 as a way of encoding binary data into text, know how Jackson handles `byte[]`, choose the exact Base64 variant agreed upon by both systems, and consider payload size when data is large.

## 1. Why does JSON need Base64 for binary data?

JSON has data types such as object, array, string, number, boolean, and null. It does not define an arbitrary binary value equivalent to Java's `byte[]`.

A byte sequence can contain any value from `0x00` to `0xFF`, including control bytes or bytes that are not valid UTF-8. Placing these bytes directly into a JSON string as text could alter the data or fail to form valid JSON.

Base64 solves this problem by converting each group of bytes into characters from the Base64 alphabet. The result is a text string that can be safely placed inside JSON.

For example, the byte sequence:

```text
48 65 6C 6C 6F
```

corresponds to the ASCII characters `Hello`. Its Base64 form is:

```text
SGVsbG8=
```

JSON can hold that string:

```json
{
  "fileName": "hello.txt",
  "content": "SGVsbG8="
}
```

The `content` field in JSON is a string. Jackson knows how to convert this Base64 string into `byte[]` when the target Java type is declared as `byte[]`.

## 2. How does Base64 work?

Base64 encodes data in groups of 3 bytes, i.e., 24 bits, into 4 characters, with each character carrying 6 bits of information. The standard Base64 alphabet consists of:

```text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
abcdefghijklmnopqrstuvwxyz
0123456789+/
```

The `=` character is used as padding so that the output length is a multiple of 4 in padded Base64 variants.

Example with the word `Man`:

```text
M        a        n
01001101 01100001 01101110
```

Three bytes form 24 bits. Splitting 24 bits into four 6-bit groups and mapping each group to a character in the Base64 alphabet produces `TWFu`.

If the input byte count is not divisible by 3, Base64 may append padding:

| Original data | Standard padded Base64 |
| --- | --- |
| `M` | `TQ==` |
| `Ma` | `TWE=` |
| `Man` | `TWFu` |
| `Hello` | `SGVsbG8=` |

Base64 is not security encryption. Anyone with the Base64 string can decode it back to the original bytes without a key. It merely changes the data representation to suit text-based environments.

## 3. Jackson automatically converts byte[] to Base64 when writing JSON

In Jackson Databind, `byte[]` is a special type. When serializing a `byte[]` property inside an object or serializing a byte array directly, Jackson writes the data as a Base64 JSON string according to the configured variant.

Example DTO:

```java
public record Attachment(String fileName, byte[] content) {}
```

Serialize:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class BinaryWriteExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        byte[] content = "Hello".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Attachment attachment = new Attachment("hello.txt", content);

        String json = mapper.writeValueAsString(attachment);
        System.out.println(json);
    }
}
```

The generated JSON looks like:

```json
{
  "fileName": "hello.txt",
  "content": "SGVsbG8="
}
```

You do not need to call `Base64.getEncoder()` manually just so Jackson can write a `byte[]` property. Jackson's serializer already performs the Base64 encoding step.

If serializing `byte[]` directly:

```java
byte[] bytes = {72, 101, 108, 108, 111};
String json = mapper.writeValueAsString(bytes);
```

The result is a JSON string containing Base64, for example:

```json
"SGVsbG8="
```

This differs from a JSON array of numbers `[72,101,108,108,111]`. Jackson handles `byte[]` according to the binary/Base64 convention; if an API contract requires an integer array, design a separate data type or serializer rather than defaulting to `byte[]`.

## 4. Jackson automatically decodes Base64 into byte[] when reading JSON

When the target Java property has type `byte[]`, Jackson reads the JSON string and decodes Base64 into bytes.

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class BinaryReadExample {
    public static void main(String[] args) throws Exception {
        String json = """
                {
                  "fileName": "hello.txt",
                  "content": "SGVsbG8="
                }
                """;

        ObjectMapper mapper = new ObjectMapper();
        Attachment attachment = mapper.readValue(json, Attachment.class);

        String text = new String(
                attachment.content(),
                java.nio.charset.StandardCharsets.UTF_8
        );

        System.out.println(text); // Hello
    }
}
```

Jackson returns the original bytes in `attachment.content()`. If the original data was UTF-8 text, you can reconstruct a `String` using the matching charset. If the data is an image, PDF, or other binary file, do not convert the bytes into a `String`; write the bytes to a file or pass them to the corresponding binary-processing API.

### 4.1. Reading a top-level byte[] value directly

JSON can be a Base64 string at the root level rather than nested inside an object:

```java
String json = "\"SGVsbG8=\"";
byte[] bytes = mapper.readValue(json, byte[].class);
```

The target type `byte[].class` tells Jackson that the JSON string needs to be decoded into binary data.

## 5. Distinguishing byte[] from a Base64 String

The following two Java types have different meanings:

```java
byte[] content;
String encodedContent;
```

- `byte[] content` represents raw binary data. Jackson automatically Base64-encodes/decodes it when mapping via JSON.
- `String encodedContent` represents text characters. Jackson writes and reads strings as ordinary text; it does not automatically Base64-decode merely because the variable name contains `encoded`.

Example:

```java
byte[] content = "Hello".getBytes(StandardCharsets.UTF_8);
String encoded = Base64.getEncoder().encodeToString(content);

String jsonFromBytes = mapper.writeValueAsString(content);
String jsonFromString = mapper.writeValueAsString(encoded);
```

Both can produce JSON strings containing the same Base64 characters, yet their processing paths differ. With `byte[]`, Jackson performs encoding. With `String`, the string was already encoded beforehand and Jackson simply writes text.

If JSON is read into `String.class`, the result is the Base64 string; if read into `byte[].class`, Jackson decodes it into bytes. Avoid double-encoding: if data is already a Base64 string and you convert it into UTF-8 bytes and serialize as `byte[]`, Jackson will encode those string characters one extra time.

## 6. Base64 variants and compatibility conventions

Base64 has multiple variants. Communicating parties must agree on the character alphabet, padding, and whitespace rules.

### 6.1. Standard Base64

Standard Base64 follows the common alphabet using `+` and `/`, typically with `=` padding so the string length is a multiple of 4. Java provides matching encoders/decoders:

```java
import java.util.Base64;

String encoded = Base64.getEncoder().encodeToString(bytes);
byte[] decoded = Base64.getDecoder().decode(encoded);
```

By default, Jackson uses a Base64 variant without line breaks, with the standard alphabet and padding. Therefore, Base64 data produced by Java's `Base64.getEncoder()` is normally compatible with this default convention.

### 6.2. URL-safe Base64

In URLs or filenames, `+` and `/` can be inconvenient. URL-safe Base64 replaces them with `-` and `_`:

```java
String encodedUrl = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);

byte[] decodedUrl = Base64.getUrlDecoder().decode(encodedUrl);
```

The Java encoder above omits padding. If an API uses URL-safe Base64, both producer and consumer must agree on that variant. Do not send URL-safe Base64 and assume every decoder using the standard alphabet will handle it properly.

Jackson has the `Base64Variants.MODIFIED_FOR_URL` variant for URL-safe Base64. You can set the variant on the mapper:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.Base64Variants;

ObjectMapper mapper = new ObjectMapper();
mapper.setBase64Variant(Base64Variants.MODIFIED_FOR_URL);
```

When the mapper uses the URL-safe variant, writing and reading `byte[]` will follow that variant's URL-safe alphabet. Jackson's modified-for-URL variant does not use padding; verify the exact convention required by external systems before selecting it.

### 6.3. MIME Base64 and line breaks

MIME Base64 is designed for certain text transport contexts and may insert line breaks per MIME rules. Java has a MIME encoder:

```java
String mimeEncoded = Base64.getMimeEncoder().encodeToString(bytes);
```

Jackson has MIME and non-linebreaking MIME variants in `Base64Variants`. Jackson's default is the variant without line breaks, suitable for standard JSON strings. Do not arbitrarily introduce line breaks into Base64 payloads if the contract forbids them or consumers do not accept them.

### 6.4. Variant comparison table

| Variant | Characters 62/63 | Padding | Characteristics |
| --- | --- | --- | --- |
| Standard Base64 | `+` and `/` | Usually has `=` | Common for binary data in JSON |
| URL-safe Base64 | `-` and `_` | Padding may be omitted per convention | Suitable for URLs or tokens |
| MIME Base64 | `+` and `/` | Has `=` | May insert line breaks per MIME rules |
| Jackson `MIME_NO_LINEFEEDS` | `+` and `/` | Has `=` | Common Jackson default variant, no line breaks inserted |

## 7. Using Base64 directly with JsonGenerator and JsonParser

`ObjectMapper` is convenient when data can be mapped into complete objects. For low-level JSON streaming, Jackson Core provides dedicated binary APIs.

### 7.1. Writing binary with JsonGenerator

`JsonGenerator.writeBinary(...)` writes byte data as a Base64 string in JSON:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.StringWriter;

StringWriter output = new StringWriter();
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("fileName", "hello.txt");
    generator.writeFieldName("content");
    generator.writeBinary("Hello".getBytes(java.nio.charset.StandardCharsets.UTF_8));
    generator.writeEndObject();
}

String json = output.toString();
```

The generator handles Base64 encoding and writes a valid JSON string. You do not have to manually emit quotes or escape Base64.

### 7.2. Reading binary with JsonParser

`JsonParser.getBinaryValue(...)` decodes a Base64 string into `byte[]`:

```java
import com.fasterxml.jackson.core.Base64Variants;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.ByteArrayOutputStream;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(json)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "content".equals(parser.currentName())) {
            parser.nextToken();
            byte[] content = parser.getBinaryValue(Base64Variants.getDefaultVariant());
            System.out.println(content.length);
        }
    }
}
```

When you know the exact position of a field in the JSON structure, drive the parser according to that structure rather than searching field names arbitrarily. The example above illustrates decoding the `content` field in an object.

### 7.3. Decoding to an OutputStream

If binary data is large, `JsonParser.readBinaryValue(...)` can write decoded bytes directly to an `OutputStream`. This avoids allocating an extra large `byte[]` solely to hold all decoded contents:

```java
import com.fasterxml.jackson.core.Base64Variants;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

try (JsonParser parser = new JsonFactory().createParser(jsonInput)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "content".equals(parser.currentName())) {
            parser.nextToken();
            try (OutputStream file = Files.newOutputStream(Path.of("attachment.bin"))) {
                parser.readBinaryValue(Base64Variants.getDefaultVariant(), file);
            }
            break;
        }
    }
}
```

In real applications, use controlled destination paths, limit data size, and handle file write errors. The example uses the default variant; if the parser must read URL-safe Base64, pass the matching `Base64Variant`.

`JsonGenerator` also has an API to write binary from an `InputStream` with a supplied length. This API is useful when the data source is a stream and you do not want to allocate an intermediate `byte[]`. When using it, provide an accurate length per your Jackson version's API contract and ensure streams are properly managed/closed.

## 8. Base64 payload size

Base64 makes data longer than the original binary data. For padded variants, the Base64 string length is approximately:

\[
L = 4 \times \left\lceil \frac{N}{3} \right\rceil
\]

Where `N` is the original byte count and `L` is the number of Base64 characters. Therefore, size increases by roughly one-third, excluding JSON quotes, field names, and other metadata.

Approximate examples:

| Binary data | Padded Base64 |
| ---: | ---: |
| 3 bytes | 4 characters |
| 1 KB | about 1.34 KB |
| 1 MB | about 1.33 MB |
| 10 MB | about 13.33 MB |

If an API sends images or large files in JSON, payload size can grow significantly. Beyond network bandwidth cost, the application may have to hold the JSON string, Base64 data, and decoded byte array in memory simultaneously.

For large files, consider `multipart/form-data`, direct upload to object storage, or a dedicated binary endpoint. JSON Base64 is better suited for small data, binary-adjacent metadata, or integration contracts that explicitly mandate Base64.

## 9. Base64 does not replace security encryption

Base64 neither encrypts secrets nor verifies integrity. It only turns bytes into text characters. For sensitive data, protect it with TLS in transit, access control mechanisms, appropriate encryption at rest, and key management processes.

When receiving Base64 from clients, applications also need to:

- Limit string length and decoded byte size.
- Catch errors when the Base64 string is malformed or does not match the agreed variant.
- Verify the actual file format by byte contents; do not blindly trust filenames or client-supplied MIME types.
- Do not log sensitive binary content.
- Scan or inspect files per system security requirements before using them.
- Avoid decoding oversized payloads that could exhaust memory or processing resources.

A valid Base64 string does not mean a safe file. It only indicates the string can be decoded according to Base64 rules.

## 10. Special cases

### 10.1. Empty byte arrays and null

`byte[0]` and `null` are two distinct states:

- An empty byte array represents zero-length binary data; when written to JSON, it is represented as the empty Base64 string `""`.
- A `null` `byte[]` value represents no value; when written to JSON, it is represented as `null` under normal null handling.
- A missing property in JSON may retain the object's initialized value if object construction and mapping do not assign that property.

APIs should clearly define how an empty file differs from an unprovided file or a null field.

### 10.2. Text data and charsets

Base64 only encodes bytes; it does not know whether the original data is UTF-8, UTF-16, a PNG image, or a PDF. If bytes represent text, both sides must agree on the charset. When converting `String` to bytes, explicitly specify the charset:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);
```

Do not use the machine's default charset because results can vary across runtime environments.

### 10.3. byte[] and Byte[]

`byte[]` is the binary type that Jackson handles specially via Base64 in JSON. `Byte[]` is an array of `Byte` wrapper objects; mapping behavior may differ and is often treated as an array of values rather than a binary scalar. When transmitting binary content, `byte[]` is the common and clearer choice.

## 11. JSON and Jackson binary formats

Base64 is especially necessary with JSON because JSON lacks a native binary type. Within the Jackson ecosystem, there are also dataformat modules such as Smile or CBOR, which can represent binary data according to each format's capabilities without necessarily turning every byte into a textual Base64 string.

However, using a binary format requires both producer and consumer to support the same format, agree on content types, and have operational tooling capable of inspecting payloads. JSON/Base64 is usually easier to integrate with common web systems; binary dataformats may fit systems where both ends are controlled and have specific data-representation requirements.

## 12. Takeaways

- JSON has no arbitrary binary type; Jackson represents `byte[]` as a Base64 string when serializing JSON.
- When deserializing a JSON string into `byte[]`, Jackson decodes Base64 back into the original bytes.
- `byte[]` and a `String` containing Base64 differ: the former is automatically encoded/decoded by Jackson; the latter is just text.
- Standard Base64 uses `+` and `/`; URL-safe uses `-` and `_`; padding and line breaks must follow the bilateral contract.
- `ObjectMapper.setBase64Variant(...)` allows selecting the appropriate Base64 variant.
- `JsonGenerator.writeBinary(...)` and `JsonParser.getBinaryValue(...)`/`readBinaryValue(...)` support streaming binary processing.
- Base64 inflates payload size by roughly one-third; large files are usually better served by multipart or binary endpoints.
- Base64 is not security encryption. Bound sizes, inspect files, and protect data according to system requirements.

When designing an API with binary data, agree on field types, Base64 variant, padding, size limits, and null/empty handling. Then choose object binding or streaming suited to the payload size so data exchange remains safe and efficient.
