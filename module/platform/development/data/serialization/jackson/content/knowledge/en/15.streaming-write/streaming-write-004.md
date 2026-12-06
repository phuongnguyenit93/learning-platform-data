# Writing Strings and Binary Data with Proper Escaping Rules

When writing JSON with the Jackson Streaming API, applications usually work directly with `JsonGenerator`. The generator emits field names, strings, numbers, booleans, nulls, objects, and arrays according to valid JSON structure. For strings, it automatically handles double quotes, backslashes, and control characters that require escaping. For binary data such as images, files, or digital signatures, JSON has no dedicated binary type; applications typically encode bytes as Base64 and write the result as a JSON string.

The key is choosing the right API for the data type. `writeString()` is for text content and automatically escapes according to JSON rules; `writeBinary()` is for bytes and Base64-encodes them; `writeRaw()` bypasses escaping and can corrupt JSON if misused. When writing to a stream, align on UTF-8, manage the stream lifecycle, and consider payload size.

## 1. JsonGenerator in the JSON Writing Flow

`JsonGenerator` belongs to the `jackson-core` module. It provides a streaming API to write JSON token by token without building an entire object tree or manually concatenating strings.

Example JSON to write:

```json
{
  "message": "Hello, An!",
  "active": true,
  "count": 3
}
```

The data can be emitted step by step:

```java
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();

    generator.writeStringField("message", "Hello, An!");
    generator.writeBooleanField("active", true);
    generator.writeNumberField("count", 3);

    generator.writeEndObject();
}
```

The commands correspond to the structure:

- `writeStartObject()`: starts a JSON object.
- `writeStringField(name, value)`: writes a field name and a string value.
- `writeBooleanField(name, value)`: writes a boolean.
- `writeNumberField(name, value)`: writes a number.
- `writeEndObject()`: ends the object.

The generator automatically manages brackets, commas, colons, and escaping of field names/values. Consequently, code does not have to concatenate JSON characters manually.

### 1.1. Creating a generator for a UTF-8 OutputStream

If the target is a file, socket, or byte-oriented HTTP response body, you can create a generator directly on an `OutputStream`:

```java
JsonFactory factory = new JsonFactory();

try (OutputStream output = Files.newOutputStream(Path.of("message.json"));
     JsonGenerator generator = factory.createGenerator(output, JsonEncoding.UTF8)) {

    generator.writeStartObject();
    generator.writeStringField("message", "Hello");
    generator.writeEndObject();
}
```

Passing `JsonEncoding.UTF8` makes the output encoding explicit. This is the appropriate choice for JSON exchanged between systems.

If you create a generator from a `Writer`, the data is already in character form; encoding into bytes is decided by the `Writer` and underlying stream. Avoid relying on the machine's default charset.

### 1.2. Generator from ObjectMapper

When the application already has an `ObjectMapper`, you can obtain its shared factory:

```java
JsonFactory factory = mapper.getFactory();

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeStringField("status", "ready");
    generator.writeEndObject();
}
```

This preserves the factory-related configuration used by the mapper. If custom escaping or output configuration is needed for a single stream, you can configure it on the created generator.

## 2. Writing Strings with writeString()

Use `writeString()` when the Java value is text:

```java
generator.writeString("Jackson streaming");
```

When writing a field inside an object:

```java
generator.writeStringField("description", "Jackson streaming");
```

The generator automatically adds JSON quotes and escapes special characters. Do not pass surrounding quotes inside the string; if you do, those quotes become part of the value's content and will be escaped.

Example:

```java
generator.writeString("An said: \"Hello\".");
```

Valid JSON output:

```json
"An said: \"Hello\"."
```

The Java string contains real double-quote characters; in JSON, the inner quotes are represented as `\"`.

### 2.1. Writing strings from char[]

When data is already in a character array, you can write a slice directly:

```java
char[] text = "Hello Jackson".toCharArray();

generator.writeString(text, 0, text.length);
```

The parameters are the character array, start offset, and length to write. The generator still applies JSON escaping rules just as when writing from a `String`.

This approach is useful when the application is processing a character buffer and wants to avoid allocating an intermediate string.

### 2.2. Writing field name and value separately

Beyond helpers like `writeStringField()`, you can control individual tokens:

```java
generator.writeFieldName("displayName");
generator.writeString("Nguyen An");
```

This is necessary when the field name or value is determined dynamically. The generator checks structural state to ensure valid token order—for instance, a field name can only be written inside an object.

### 2.3. Handling Java null

Java `null` and the text string `"null"` are two different values:

```java
generator.writeString("null"); // JSON string: "null"
generator.writeNull();        // JSON null: null
```

When a Java variable may be null, branch explicitly:

```java
if (displayName == null) {
    generator.writeNullField("displayName");
} else {
    generator.writeStringField("displayName", displayName);
}
```

Do not use `String.valueOf(value)` if you want to preserve JSON null. `String.valueOf(null)` produces the character string `"null"`, changing the meaning of the output JSON.

## 3. Why Does JSON Need String Escaping?

A JSON string begins and ends with double quotes. Certain characters cannot appear literally inside a string under JSON syntax and must be represented as escape sequences.

Important cases:

| Character/content | Representation in a JSON string |
|---|---|
| Double quote `"` | `\"` |
| Backslash `\` | `\\` |
| Newline | `\n` |
| Carriage return | `\r` |
| Tab | `\t` |
| Backspace | `\b` |
| Form feed | `\f` |
| Control characters U+0000 to U+001F | Short escape if available or `\u00XX` |

Example of a Java string containing quotes, a backslash, and a newline:

```java
String message = "Line 1: \"Hello\"\\server\nLine 2";

generator.writeStringField("message", message);
```

The corresponding JSON can be represented as:

```json
{
  "message": "Line 1: \"Hello\"\\server\nLine 2"
}
```

In JSON, an actual newline character inside a string is represented by the two escape characters `\n`, not a raw line break inside the quotes.

### 3.1. Characters that do not require escaping

In JSON, valid Unicode characters outside the control-character range can be written directly. For example, Vietnamese text:

```java
generator.writeString("Xin chào Việt Nam");
```

can be written directly as Unicode in UTF-8 JSON. It is not mandatory to convert every non-ASCII character into `\uXXXX`.

Some systems choose to escape additional Unicode characters for compatibility with legacy consumers or to meet specific integration rules. That is a representation choice, not a general requirement of JSON.

### 3.2. Escaping in JSON differs from HTML, URL, and SQL escaping

Each context has its own rules:

- JSON escaping protects JSON syntax.
- HTML escaping protects HTML contexts.
- URL encoding encodes URL components.
- SQL parameterization/escaping handles data in SQL queries.

Do not use JSON escaping as a general protection mechanism when embedding data into HTML or SQL. Encode for the consuming context and prefer safe APIs such as prepared statements.

## 4. What Does Jackson Escape Automatically?

When using `writeString()`, Jackson handles the characters that must be escaped under JSON rules, including double quotes, backslashes, and control characters. The generator also handles output encoding according to its configuration.

For example, the following code is safe with respect to JSON syntax:

```java
String untrustedText = userInput;

generator.writeStartObject();
generator.writeStringField("comment", untrustedText);
generator.writeEndObject();
```

Even if `userInput` contains quotes, newlines, or JSON-like strings, the generator writes it as a string value and does not turn that content into new JSON structure.

Example input:

```text
"} , "admin": true, "
```

When written via `writeStringField()`, the entire content remains inside the string value. It cannot close the object or add JSON fields.

This is why you should use the generator's typed APIs instead of concatenating strings with the `+` operator.

## 5. Writing Unicode and UTF-8 Strings

JSON text can contain Unicode. When writing to an `OutputStream`, specify UTF-8 explicitly:

```java
try (JsonGenerator generator =
        new JsonFactory().createGenerator(outputStream, JsonEncoding.UTF8)) {

    generator.writeStartObject();
    generator.writeStringField("greeting", "Xin chào, thế giới!");
    generator.writeEndObject();
}
```

UTF-8 encodes Unicode characters into one or more bytes. A Vietnamese character may occupy more than one byte; never assume the byte count equals the Java character count.

### 5.1. Do not convert bytes to String using the default charset

If the original data is binary bytes, do not do the following:

```java
String text = new String(binaryBytes); // Incorrect if bytes are not text
generator.writeString(text);
```

This interprets bytes using the default charset and can corrupt the data. If the bytes are file or image contents, write them with `writeBinary()`. If the bytes are genuinely UTF-8 encoded text, decode them with the specified charset and then use `writeString()`.

### 5.2. Unicode escaping does not change character meaning

The following two JSON strings represent the same content:

```json
"Tiếng Việt"
```

```json
"Ti\u1ebfng Vi\u1ec7t"
```

One writes Unicode directly, while the other uses Unicode escapes. After parsing, the consumer receives the exact same character string.

There is no need to enable escaping of all non-ASCII characters unless required by a contract or legacy system. Writing UTF-8 directly is usually easier to read and more compact.

## 6. Writing Binary Data with writeBinary()

JSON has no native binary data type. When bytes must be included in JSON, the standard practice is to Base64-encode them and write the result as a string.

Byte array example:

```java
byte[] imageBytes = Files.readAllBytes(Path.of("avatar.png"));

generator.writeStartObject();
generator.writeBinaryField("avatar", imageBytes);
generator.writeEndObject();
```

If the helper `writeBinaryField()` is unavailable in the version being used or a specific Base64 variant must be specified, you can write them separately:

```java
generator.writeFieldName("avatar");
generator.writeBinary(Base64Variants.getDefaultVariant(),
        imageBytes, 0, imageBytes.length);
```

JSON output looks like:

```json
{
  "avatar": "iVBORw0KGgoAAAANSUhEUg..."
}
```

The `avatar` value is a Base64 string. It is neither raw bytes nor a JSON array of integers.

### 6.1. How does Base64 work?

Base64 turns every group of 3 bytes (24 bits) into 4 characters from the Base64 alphabet. If the byte count is not divisible by 3, the output may include `=` padding characters.

The Base64 text size is approximately:

```text
4 * ceil(binaryLength / 3)
```

Thus, Base64 typically expands data by about one-third, not counting JSON string overhead. This is the trade-off for transmitting bytes over the text-based JSON format.

### 6.2. Choosing a Base64 variant

Jackson provides `Base64Variant` instances via `Base64Variants`. A variant specifies the character alphabet and padding/linefeed rules. When both producer and consumer use compatible defaults, simple APIs like `writeBinary(byte[])` and `getBinaryValue()` are usually sufficient.

If the contract mandates a specific variant, specify the same variant on both sides:

```java
Base64Variant variant = Base64Variants.getDefaultVariant();

generator.writeBinary(variant, bytes, 0, bytes.length);
```

Do not manually insert line breaks or alter Base64 characters after the generator has encoded them. Let Jackson handle encoding according to the chosen variant.

## 7. Writing Large Binary Data from InputStream

For large files, `Files.readAllBytes()` allocates a byte array holding the entire content on the heap. You can use the overload accepting an `InputStream` so the generator reads and Base64-encodes in streaming fashion:

```java
try (InputStream input = Files.newInputStream(Path.of("archive.zip"));
     OutputStream output = Files.newOutputStream(Path.of("payload.json"));
     JsonGenerator generator =
             new JsonFactory().createGenerator(output, JsonEncoding.UTF8)) {

    generator.writeStartObject();
    generator.writeFieldName("archive");
    generator.writeBinary(input, (int) Files.size(Path.of("archive.zip")));
    generator.writeEndObject();
}
```

The stream-based overload requires the data length. The example above assumes the file size fits within `int`; for larger files, choose a handling/chunking strategy suitable for API limits and the transport contract. You can retrieve the size before opening the stream or obtain size metadata from the source.

If the data is generated on the fly and its length is unknown in advance, check the overloads and limits of the Jackson version in use; do not assume every generator/backend handles unknown-length streams identically.

### 7.1. When should Base64 in JSON be avoided?

Base64 works well for small images, tokens, signatures, or moderately sized binary payloads. For large files, sending all Base64 inside a single JSON document can:

- Increase request/response size.
- Increase CPU cost for encoding/decoding.
- Increase memory pressure on producer and consumer.
- Make retries, caching, and streaming harder.

For large files, it is usually better to pass metadata in JSON and transfer the file contents via a binary endpoint, multipart upload, or object storage. JSON can carry the URL, checksum, content type, and size instead of embedding all the bytes.

## 8. Reading Base64 Back as Bytes

When a parser reads a JSON string produced by `writeBinary()`, it can decode it into a byte array:

```java
try (JsonParser parser = new JsonFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "avatar".equals(parser.currentName())) {
            parser.nextToken();
            byte[] imageBytes = parser.getBinaryValue();
            Files.write(Path.of("avatar-copy.png"), imageBytes);
        }
    }
}
```

In production code, verify that the current token is `VALUE_STRING` before calling `getBinaryValue()`. The parser decodes the Base64 string into bytes.

An explicit variant can be used:

```java
byte[] decoded = parser.getBinaryValue(Base64Variants.getDefaultVariant());
```

Producer and consumer must agree on the Base64 variant. If the string is not valid Base64, the parser may raise a content-processing error.

### 8.1. Reading large binary data to OutputStream

To avoid holding the entire decoded payload in a single byte array, the parser provides an API to write decoded bytes directly to an `OutputStream`:

```java
try (JsonParser parser = new JsonFactory().createParser(input);
     OutputStream file = Files.newOutputStream(Path.of("download.bin"))) {

    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "content".equals(parser.currentName())) {
            parser.nextToken();

            if (parser.currentToken() != JsonToken.VALUE_STRING) {
                throw new IOException("content must be a Base64 string");
            }

            parser.readBinaryValue(file);
        }
    }
}
```

This reduces the need to allocate large byte arrays in the application. Even so, the entire JSON must still be structurally parsed; enforce payload size limits and handle I/O errors.

## 9. Distinguishing writeString, writeRaw, and writeRawValue

These three APIs serve very different purposes. Confusing them is a common cause of malformed JSON or injection vulnerabilities.

| API | Behavior | When to use |
|---|---|---|
| `writeString(text)` | Writes text as a JSON string and escapes automatically | Text content, including untrusted data |
| `writeRaw(text)` | Writes raw characters without quotes or escaping | Only when intentionally controlling raw output |
| `writeRawValue(jsonValue)` | Writes a raw text snippet as a JSON value | Only with JSON fragments already produced/verified as valid |

### 9.1. writeString: the default choice for text

```java
generator.writeString(userInput);
```

If `userInput` contains quotes or control characters, Jackson escapes them. The content remains a string value.

### 9.2. writeRaw: bypasses string syntax

```java
generator.writeRaw(userInput);
```

This command does not add JSON quotes and does not escape content. If `userInput` contains characters invalid for the current position, the JSON can be corrupted.

For example, writing raw text right after a field name does not guarantee valid JSON. Do not use `writeRaw()` to write user content or to "avoid escaping".

### 9.3. writeRawValue: writing a JSON fragment

If you already have a JSON value produced and validated elsewhere:

```java
generator.writeFieldName("metadata");
generator.writeRawValue("{\"source\":\"import\",\"version\":2}");
```

The result is that the `metadata` field contains a JSON object, not a string containing JSON characters.

If `writeString()` were used instead, the output would be:

```json
{
  "metadata": "{\"source\":\"import\",\"version\":2}"
}
```

That is a string value, completely different from a JSON object.

`writeRawValue()` must not be treated as a JSON validator. Only pass trusted fragments that have already been serialized by Jackson or validated against the contract. If data comes from an external source, parse it into a node and write the node using the appropriate API.

## 10. Customizing Escaping with CharacterEscapes

Jackson's default behavior satisfies the escaping required for valid JSON. Some systems need to escape additional ASCII characters, such as `<`, `>`, and `&` when JSON is embedded in a specific HTML context.

This can be customized with `CharacterEscapes`:

```java
public class HtmlSafeEscapes extends CharacterEscapes {
    private final int[] asciiEscapes;

    private final SerializableString lessThan =
            new SerializedString("\\u003C");
    private final SerializableString greaterThan =
            new SerializedString("\\u003E");
    private final SerializableString ampersand =
            new SerializedString("\\u0026");

    public HtmlSafeEscapes() {
        asciiEscapes = CharacterEscapes.standardAsciiEscapesForJSON();
        asciiEscapes['<'] = CharacterEscapes.ESCAPE_CUSTOM;
        asciiEscapes['>'] = CharacterEscapes.ESCAPE_CUSTOM;
        asciiEscapes['&'] = CharacterEscapes.ESCAPE_CUSTOM;
    }

    @Override
    public int[] getEscapeCodesForAscii() {
        return asciiEscapes;
    }

    @Override
    public SerializableString getEscapeSequence(int ch) {
        return switch (ch) {
            case '<' -> lessThan;
            case '>' -> greaterThan;
            case '&' -> ampersand;
            default -> null;
        };
    }
}
```

Attach it to the generator:

```java
try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.setCharacterEscapes(new HtmlSafeEscapes());

    generator.writeStartObject();
    generator.writeStringField("text", "<script>alert('x')</script>");
    generator.writeEndObject();
}
```

The configured characters are written as Unicode escapes, such as `\u003C`. After parsing the JSON, the string value still yields the original content.

### 10.1. CharacterEscapes does not replace context-aware output encoding

Escaping `<`, `>`, and `&` can help when JSON is placed inside certain HTML contexts, but it is not a universal security solution everywhere. If embedding JSON into HTML, follow the rules of the HTML/script context and how the framework renders it. When serving JSON over HTTP with a JSON content type, it is usually best to return JSON separately and let the browser parse it via the appropriate API.

Do not rewrite Jackson's entire JSON escaping logic unless there is a clear requirement. Use `CharacterEscapes` for intentional extensions and preserve standard escapes via `standardAsciiEscapesForJSON()`.

## 11. Writing Strings and Binary Data in the Same Object

A payload may contain string metadata alongside a Base64-encoded binary content field:

```java
public void writeAttachment(
        OutputStream output,
        String fileName,
        String contentType,
        byte[] content
) throws IOException {

    JsonFactory factory = new JsonFactory();

    try (JsonGenerator generator =
            factory.createGenerator(output, JsonEncoding.UTF8)) {

        generator.writeStartObject();
        generator.writeStringField("fileName", fileName);
        generator.writeStringField("contentType", contentType);
        generator.writeNumberField("size", content.length);

        generator.writeFieldName("content");
        generator.writeBinary(content);

        generator.writeEndObject();
    }
}
```

Sample output:

```json
{
  "fileName": "avatar.png",
  "contentType": "image/png",
  "size": 1024,
  "content": "iVBORw0KGgoAAAANSUhEUg..."
}
```

Here:

- `fileName` and `contentType` are strings, so `writeStringField()` is used.
- `size` is a number, so `writeNumberField()` is used.
- `content` is bytes, so `writeBinary()` is used.
- Do not manually convert bytes to a string using a charset.
- Do not Base64-encode manually first and then call `writeBinary()`, because Jackson would then encode the Base64 string as bytes a second time.

If the input is already a Base64 string and the contract expects that string as-is, use `writeString()`. If the input is raw bytes, use `writeBinary()`.

## 12. Writing JSON to String or OutputStream?

Jackson provides different target APIs:

| API | Result | When appropriate |
|---|---|---|
| `writeValueAsString(value)` | Java String | Need JSON text in memory |
| `writeValueAsBytes(value)` | byte array | Need JSON bytes to transmit or store |
| `writeValue(outputStream, value)` | Writes directly to a stream | Want to avoid keeping the entire JSON in a String |
| `JsonGenerator` on OutputStream | Writes tokens step by step | Want structural control and streaming processing |
| `JsonGenerator` on Writer | Writes characters step by step | Already have a writer with externally managed encoding |

For large payloads, writing directly to a stream usually avoids allocating a large JSON string copy on the heap. When building JSON dynamically across branches, a generator also avoids constructing an entire tree model.

When using try-with-resources, understand who owns the stream. Closing the generator may close the target stream under default settings. If the stream is managed by a framework and must not be closed here, configure `JsonGenerator.Feature.AUTO_CLOSE_TARGET` appropriately or follow the lifecycle dictated by the framework. Do not let the generator accidentally close an HTTP response stream before the framework finishes the response.

## 13. Common Pitfalls

**Manually assembling JSON with strings.** Quotes, backslashes, newlines, or Unicode can break syntax. Use `writeString()` and typed APIs.

**Using writeRaw for user content.** Raw APIs do not escape. Data can corrupt JSON structure or inject extra tokens. Use `writeString()`.

**Confusing writeRawValue with writeString.** One writes a JSON fragment; the other writes a string containing text. Determine whether the consumer expects an object/array/value or a text string.

**Converting binary bytes to String.** Image or file bytes are not text. Use `writeBinary()` to Base64-encode them.

**Double Base64-encoding.** If you have raw bytes, call `writeBinary()`; if you already have Base64 text to preserve as-is, call `writeString()`. Do not turn a Base64 string into bytes and write it with `writeBinary()` unless you intend to encode it twice.

**Using the wrong Base64 variant.** Producer and consumer must agree on the alphabet and padding/linefeed rules. Choose an explicit variant if required by the contract.

**Not checking for null.** Java `null`, the string `"null"`, and JSON null are three different things. Use `writeNull()` or `writeNullField()` for JSON null.

**Assuming all Unicode must be escaped.** UTF-8 can carry Unicode directly. Only add extra escaping for specific compatibility or output-context requirements.

**Writing large files with readAllBytes.** This can allocate a large byte array on the heap. Use the `writeBinary(InputStream, dataLength)` overload when appropriate or transfer the file via a dedicated binary protocol.

**Accidentally closing the stream.** The generator may close the target stream when closed itself. Clarify ownership and lifecycle.

## 14. Testing String Escaping and Binary Round-Trips

A test should re-parse the JSON after writing to verify that content was not altered:

```java
@Test
void shouldEscapeStringAndPreserveItsValue() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    String original = "Quote: \" ; slash: \\ ; line1\nline2 ; tiếng Việt";

    String json = mapper.writeValueAsString(original);
    String restored = mapper.readValue(json, String.class);

    assertEquals(original, restored);
}
```

For binary data:

```java
@Test
void shouldRoundTripBinaryThroughBase64Json() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    byte[] original = new byte[] {0, 1, 2, 10, 13, 127, (byte) 0xFF};

    String json = mapper.writeValueAsString(original);
    byte[] restored = mapper.readValue(json, byte[].class);

    assertArrayEquals(original, restored);
}
```

Jackson Databind serializes `byte[]` as a Base64 string in JSON by default. When using `JsonGenerator` directly, an analogous test can write with `writeBinary()` and parse with `getBinaryValue()`.

Consider adding tests for:

- Empty string.
- Double quotes and backslashes.
- Tabs, carriage returns, newlines, and control characters.
- Vietnamese Unicode and characters outside the BMP.
- Java null and JSON null.
- Empty binary payload.
- Binary data containing bytes that are negative when represented as Java `byte`.
- Large binary payloads and streams with fewer bytes than the declared length.
- Valid raw fragments and invalid fragments (if the application uses raw APIs).

## 15. Choosing an API by Data Type

| Input data | Recommended API | JSON form |
|---|---|---|
| Java `String` text | `writeString()` / `writeStringField()` | Escaped JSON string |
| `char[]` slice | `writeString(char[], offset, len)` | Escaped JSON string |
| Java null | `writeNull()` / `writeNullField()` | JSON null |
| Byte array | `writeBinary()` | Base64 JSON string |
| Binary InputStream | `writeBinary(input, length)` | Base64 JSON string |
| Trusted, valid JSON fragment | `writeRawValue()` | Raw JSON value |
| Generator-level raw content | `writeRaw()` | Does not guarantee valid JSON |

The simple rule is to match the data type to the corresponding API. Let the generator manage JSON syntax and escaping; use raw APIs only when genuinely writing a controlled fragment.

## 16. Conclusion

With the Jackson Streaming API, `JsonGenerator.writeString()` writes text as a JSON string and automatically escapes required characters. Binary data must be encoded—typically with Base64—and written via `writeBinary()`; when reading back, `getBinaryValue()` or `readBinaryValue()` can be used. JSON has no native binary type, so Base64 increases payload size and may be unsuitable for large files.

`writeRaw()` and `writeRawValue()` bypass part of the safety guarantees of typed APIs and should only be used with controlled content. When writing to streams, specify UTF-8 explicitly, follow proper stream lifecycle management, and write round-trip tests for strings and binary data. Using the right API for each data type keeps JSON valid, preserves content faithfully, and reduces the risk of injection or data corruption.

## References

- [Jackson Core — JsonGenerator API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonGenerator.html)
- [Jackson Core — JsonParser API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonParser.html)
- [Jackson Core — CharacterEscapes API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/io/CharacterEscapes.html)
- [Jackson Core — Base64Variants API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/Base64Variants.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
