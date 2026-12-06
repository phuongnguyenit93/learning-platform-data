# Handling Character Encodings, BOM, and Unicode at the Byte Boundary

JSON is often described as a text format, yet when traveling over HTTP, message brokers, files, or sockets, the data is actually transmitted as **bytes**. Jackson must handle the boundary between bytes and characters before it can parse JSON syntax or generate JSON output. If the wrong charset is selected, a BOM is mishandled, or Unicode strings are altered by another layer, the result can be a parse error, replacement characters `�`, or mojibake text even when the JSON structure itself is valid.

To handle this properly, three tasks must be distinguished: **decoding bytes into characters**, **parsing syntax and escaping according to JSON**, and **encoding characters into bytes**. `ObjectMapper` can manage part of this automatically when receiving an `InputStream` or writing to an `OutputStream`. When the application passes a `Reader`, `Writer`, or `String`, the responsibility for choosing the charset usually already belongs to the calling layer. Understanding this boundary helps avoid double decoding, relying on machine default charsets, and corrupting Unicode data.

## 1. Three distinct layers: bytes, characters, and JSON syntax

A JSON stream flowing from one system to another can be modeled as follows:

```text
When reading:

byte[] / InputStream
        |
        v
Decode by charset (UTF-8, UTF-16, ...)
        |
        v
Unicode character sequence
        |
        v
JSON parser: recognize object, array, string, number, boolean, null
        |
        v
Jackson databind: convert JSON structure to Java types


When writing:

Java object
        |
        v
Jackson databind: select serializer and properties
        |
        v
JSON generator: emit JSON syntax and escape required characters
        |
        v
JSON character sequence
        |
        v
Encode by charset
        |
        v
byte[] / OutputStream
```

These three layers address three different problem domains:

| Layer | Question to answer | Error example |
|---|---|---|
| Encoding/decoding | Which characters do these bytes represent? | UTF-8 misread as Windows-1252. |
| JSON syntax | Is the character sequence valid JSON? | Missing quote, misplaced comma, invalid escape. |
| Databinding | Which Java type are the JSON values mapped to? | JSON object does not match target type or field is unrecognized. |

An error at the byte layer is not necessarily a JSON syntax error. For instance, a Vietnamese string might be decoded incorrectly yet still form a valid JSON string. Conversely, bytes may be decoded properly into characters while the JSON itself is missing a brace. Therefore, when investigating an error, identify which layer produced the bad data before changing `ObjectMapper` settings.

## 2. Charsets and JSON encoding rules

A charset (character encoding) defines the mapping between a sequence of characters and a sequence of bytes. A single character may be represented by a different number of bytes depending on the charset.

For example, the letter `A` in UTF-8 requires only one byte `41` in hexadecimal. A Vietnamese character such as `ế` requires multiple bytes in UTF-8. If the sender encodes in UTF-8 but the receiver decodes with a different charset, the bytes still exist, but the resulting characters are no longer correct.

### 2.1. UTF-8 is the choice for JSON interchange

According to the JSON specification standardized in RFC 8259, JSON exchanged between systems outside a closed environment must be encoded in UTF-8. UTF-8 is ASCII-compatible in the basic character range, supports all of Unicode, and is widely used across HTTP APIs, message brokers, and JSON files.

Some parsers, including Jackson, can detect other Unicode forms such as UTF-16 or UTF-32 when reading from a byte source. Being able to read multiple encodings does not mean an application should arbitrarily emit JSON in any encoding. For inter-system communication, standardize on UTF-8 so platforms can exchange data predictably.

Practical rules:

- Encode outgoing JSON in UTF-8.
- Do not rely on the operating system or JVM default charset.
- If input data has a UTF-8 contract, define clearly how invalid-encoding bytes are handled.
- Convert encoding in only one layer with clear responsibility.
- Do not decode bytes into a `String` and then treat that `String` as raw bytes again.

### 2.2. UTF-8, UTF-16, and UTF-32

Jackson Core has an encoding-detection mechanism for JSON byte sources. Commonly referenced Unicode encodings include:

| Encoding | Characteristics | BOM representation example |
|---|---|---|
| UTF-8 | Characters encoded in 1 to 4 bytes; ASCII-compatible. | `EF BB BF` |
| UTF-16BE | 16-bit code units, big-endian (high byte first). | `FE FF` |
| UTF-16LE | 16-bit code units, little-endian (low byte first). | `FF FE` |
| UTF-32BE | 32-bit code units, big-endian (high byte first). | `00 00 FE FF` |
| UTF-32LE | 32-bit code units, little-endian (low byte first). | `FF FE 00 00` |

A BOM is one way to identify encoding/byte order at the start of a stream; some encodings can also be detected from the initial byte pattern even without a BOM. Not every legacy charset is auto-detected by Jackson. For example, Windows-1252, ISO-8859-1, or a proprietary system charset must be explicitly converted before entering the JSON pipeline.

### 2.3. Charsets must not be guessed from Vietnamese text content

You should not guess a charset just because data looks like Vietnamese, Japanese, or another specific language. The same string can be represented by multiple encodings; a byte sequence under the wrong charset sometimes still produces valid characters, but with the wrong meaning.

Reliable sources for determining encoding are the communication contract, the sending system's configuration, file metadata, or the protocol in use. If the source provides no reliable information, renegotiate the contract or build a controlled detection/conversion step; do not randomly try multiple charsets until the string "looks right".

## 3. How receiving bytes differs from receiving characters in Jackson

Which API is called determines who is responsible for decoding bytes. This is the most important distinction when handling encodings.

| Input API | Data Jackson receives | Who decides the charset? |
|---|---|---|
| `readValue(InputStream, Class)` | Bytes from stream | Jackson detects JSON encoding at the byte boundary. |
| `readValue(byte[], Class)` | Byte array | Jackson detects JSON encoding at the byte boundary. |
| `readValue(File, Class)` | Bytes from file | Jackson opens and processes the byte source. |
| `readValue(Reader, Class)` | Java characters | The layer that created the `Reader` already decided the charset. |
| `readValue(String, Class)` | Java characters in `String` | The layer that created the `String` decoded the bytes earlier, if applicable. |

### 3.1. Passing InputStream so Jackson handles the byte boundary

When receiving an `InputStream`, Jackson Core uses a bootstrap mechanism to detect JSON encoding from a BOM or the initial byte pattern. For example:

```java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(Path.of("request.json"))) {
    UserRequest request = mapper.readValue(input, UserRequest.class);
    handle(request);
}
```

With `byte[]`, the call is similar:

```java
UserRequest request = mapper.readValue(payloadBytes, UserRequest.class);
```

This is the natural choice when an application receives bytes from a file, HTTP body, or message broker and wants Jackson to perform JSON encoding detection. For inter-system JSON, the source should still adhere to UTF-8.

### 3.2. Passing Reader means the charset is already chosen

When receiving a `Reader`, Jackson can no longer see the original bytes. For example:

```java
try (Reader reader = Files.newBufferedReader(
        Path.of("request.json"), StandardCharsets.UTF_8)) {
    UserRequest request = mapper.readValue(reader, UserRequest.class);
}
```

Here `Files.newBufferedReader` has already decoded the bytes using UTF-8. Jackson only receives characters from the `Reader` to parse JSON.

If the wrong charset is used when creating the reader, Jackson cannot recover the original bytes to re-detect the encoding. The JSON structure may still parse cleanly while string contents have been corrupted.

### 3.3. Passing String means data is already in character form

```java
String json = "{\"name\":\"Tiếng Việt\"}";
UserRequest request = mapper.readValue(json, UserRequest.class);
```

`String` is a Java character sequence. Jackson does not know whether that string originally came from UTF-8, UTF-16, or another source. If the string was constructed from bytes using the wrong charset, the error occurred before `readValue` was called.

You should not write:

```java
// The platform's default charset may vary.
String json = new String(payloadBytes);
```

If you truly need to create a `String` from bytes, specify the charset explicitly:

```java
String json = new String(payloadBytes, StandardCharsets.UTF_8);
```

However, if the goal is solely to deserialize JSON, passing `payloadBytes` or `InputStream` directly typically avoids creating an intermediate string.

## 4. What is a BOM and why does it appear in JSON files?

A BOM (Byte Order Mark) is a marker at the beginning of a byte stream that can be used to identify encoding and byte order. In UTF-16 and UTF-32, the BOM serves to determine byte order. In UTF-8, byte order has no meaning, yet some tools still prepend three BOM bytes as a file-identification signature.

Common BOM byte sequences:

| Encoding | Hex bytes | Meaning |
|---|---|---|
| UTF-8 | `EF BB BF` | Optional UTF-8 signature. |
| UTF-16BE | `FE FF` | UTF-16 big-endian. |
| UTF-16LE | `FF FE` | UTF-16 little-endian. |
| UTF-32BE | `00 00 FE FF` | UTF-32 big-endian. |
| UTF-32LE | `FF FE 00 00` | UTF-32 little-endian. |

Some Windows editors may save UTF-8 files with a BOM. An exporting system may produce UTF-16 with a BOM. If BOM bytes enter a parser that does not handle them at the byte layer, the BOM character may be treated as an unexpected character before `{` or `[`, leading to a parse error.

### 4.1. A BOM is only meaningful at the start of a stream

A BOM is a signature at the very beginning of data. You must not strip every `U+FEFF` character appearing in JSON content. A `U+FEFF` character inside a string value is data for that field and should be preserved if allowed by the contract.

For a file or JSON document, only check for a BOM at the first bytes. For a stream containing multiple records, do not insert a BOM before each record unless a custom protocol explicitly specifies it. A BOM in the middle of a JSON document is not a way to redeclare the charset.

### 4.2. Jackson handles BOMs when reading from byte sources

When Jackson receives an `InputStream` or `byte[]`, its bootstrap mechanism can detect common BOMs and select the corresponding encoding. For a UTF-8 BOM, Jackson's byte-source parser handles the signature at the start of the stream so JSON content begins at the actual token.

```java
try (InputStream input = Files.newInputStream(path)) {
    // Let Jackson handle BOM/encoding at the byte boundary.
    Config config = mapper.readValue(input, Config.class);
}
```

Exact behavior should be verified against the Jackson version in use and the specific source type. If bytes are converted to a `Reader` first, byte-level detection no longer applies because the `Reader` only supplies characters.

### 4.3. BOM when you already have a Reader or String

If a UTF-8 BOM was decoded into the `U+FEFF` character before calling Jackson, the parser receives that character rather than the three original bytes. Do not assume every `Reader` or `String` reading path strips this character automatically the way a byte-source parser does.

If the contract allows a leading BOM, you can strip exactly one leading character at the `Reader`/`String` creation boundary:

```java
String json = decodedText;
if (!json.isEmpty() && json.charAt(0) == '\uFEFF') {
    json = json.substring(1);
}

Config config = mapper.readValue(json, Config.class);
```

For a `Reader`, you can use `PushbackReader` to inspect only the first character:

```java
static Reader skipLeadingBom(Reader source) throws IOException {
    PushbackReader reader = new PushbackReader(source, 1);
    int first = reader.read();
    if (first != -1 && first != '\uFEFF') {
        reader.unread(first);
    }
    return reader;
}
```

Strip a BOM only when that is the rule for the input source. If the contract forbids a BOM, reject it instead of silently fixing it. Do not use `trim()` or replace all `U+FEFF` occurrences, as those operations can alter valid string contents.

## 5. Controlled UTF-8 reading

If the system specifies that input JSON is always UTF-8, there are two common implementation approaches.

### 5.1. Letting Jackson read InputStream directly

```java
try (InputStream input = Files.newInputStream(path)) {
    UserRequest request = mapper.readValue(input, UserRequest.class);
}
```

This is concise and leverages Jackson's encoding detection mechanism. However, if the application wants to **enforce** UTF-8 rather than accepting other Unicode encodings recognized by the parser, decode bytes using an explicit UTF-8 decoder.

### 5.2. Using CharsetDecoder in strict mode

A decoder can be configured to report errors when encountering invalid bytes instead of replacing them with the `U+FFFD` character:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new InputStreamReader(inputStream, decoder)) {
    UserRequest request = mapper.readValue(reader, UserRequest.class);
}
```

`CodingErrorAction.REPORT` helps the application detect bytes that do not form a valid UTF-8 sequence. If a default decoder with replacement behavior is used, invalid bytes can turn into `�`; if that character is inside a JSON string, the parser can still read the JSON, yet the business data has been altered.

When using this approach, the application is responsible for handling any BOM at the input bytes before creating the `Reader`. If the source may carry a UTF-8 BOM and the contract allows it, strip the exact three bytes `EF BB BF` at the start of the stream before the decoder reads it. If the source forbids a BOM, detect it and report an error. Do not convert to a `Reader` first and expect Jackson to re-detect byte order.

### 5.3. Example of stripping a UTF-8 BOM at the byte boundary

The helper below reads up to the first three bytes. If they are a UTF-8 BOM, the helper discards them; otherwise, it pushes the read bytes back into the stream using `PushbackInputStream`:

```java
static InputStream skipUtf8Bom(InputStream source) throws IOException {
    PushbackInputStream input = new PushbackInputStream(source, 3);
    byte[] prefix = new byte[3];
    int count = 0;

    while (count < prefix.length) {
        int read = input.read(prefix, count, prefix.length - count);
        if (read < 0) {
            break;
        }
        count += read;
    }

    boolean hasBom = count == 3
        && (prefix[0] & 0xFF) == 0xEF
        && (prefix[1] & 0xFF) == 0xBB
        && (prefix[2] & 0xFF) == 0xBF;

    if (!hasBom) {
        input.unread(prefix, 0, count);
    }

    return input;
}
```

Using it with the strict decoder:

```java
InputStream raw = Files.newInputStream(path);
InputStream bomAware = skipUtf8Bom(raw);

CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new InputStreamReader(bomAware, decoder)) {
    UserRequest request = mapper.readValue(reader, UserRequest.class);
    handle(request);
}
```

The `Reader` closes the wrapped underlying stream when finished. If implementing such a helper in a shared library, document ownership policies and behavior when BOM is disallowed. The example above only handles a UTF-8 BOM; it is not a detector or converter for UTF-16/UTF-32.

## 6. Writing JSON and choosing output encoding

The write side also has a byte/character boundary. Choose the overload matching the final destination.

### 6.1. Writing directly to OutputStream

```java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, response);
}
```

When writing JSON to an `OutputStream`, Jackson uses UTF-8 by default for JSON byte output. You can obtain the bytes directly:

```java
byte[] jsonBytes = mapper.writeValueAsBytes(response);
```

This is a suitable choice for an HTTP body, message broker, or JSON file when the contract requires UTF-8. Jackson does not automatically prepend a UTF-8 BOM to JSON output by default; you should not manually prepend three BOM bytes to the payload to "mark UTF-8".

### 6.2. Writing to Writer

When calling `writeValue(Writer, value)`, Jackson writes characters to the `Writer`. The charset is determined by how the `Writer` was created:

```java
try (Writer writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    mapper.writeValue(writer, response);
}
```

If the `Writer` was created with a different charset, the final bytes on disk will follow that charset. Jackson cannot alter the charset of a provided `Writer`.

### 6.3. Writing to String then converting to bytes

```java
String json = mapper.writeValueAsString(response);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
```

`writeValueAsString` produces a Java string, not bytes yet. Only when calling `getBytes` or writing through a `Writer` connected to a stream is encoding applied. Always specify `StandardCharsets.UTF_8` if the string will be converted to bytes for interchange.

### 6.4. Do not arbitrarily add a BOM to JSON output

UTF-8 does not need a BOM to determine byte order. Inter-system JSON per RFC 8259 uses UTF-8, and generators should not emit a BOM. Some legacy file-reading software may expect a BOM, but that is a compatibility requirement of a specific system; handle it in an adapter dedicated to that system instead of changing the general API output.

## 7. Unicode in JSON: direct characters and `\\u` escapes

JSON strings can contain Unicode characters directly or represent certain characters with Unicode escapes. Both ways can represent the exact same character value.

```json
{
  "plain": "Tiếng Việt",
  "escaped": "Ti\u1ebfng Vi\u1ec7t"
}
```

The two values in the example represent the same text content. The `\\uXXXX` escape is JSON syntax, not a charset name and not another byte-encoding pass. When the parser reads JSON, escapes are converted into characters inside the Java string.

Jackson's generator by default can write many Unicode characters directly in UTF-8 when writing to bytes. Some configurations may require escaping non-ASCII characters, for example to produce ASCII-only JSON or for compatibility with legacy systems. Regardless of the representation chosen, the character content remains Unicode; when writing to an `OutputStream`, bytes are still encoded according to the generator's encoding.

Do not manually replace Vietnamese characters with `\\u...` sequences using string replacements. Jackson already handles quoting, escaping quotes, backslashes, and control characters according to JSON rules. Manual escaping easily leads to double escaping, such as turning a value that was originally `\u` into an unintended literal string.

## 8. Unicode and Java's string model

Java's `String` represents text using the UTF-16 model. One `char` is a 16-bit code unit, not always a complete Unicode code point.

### 8.1. Code units, code points, and byte length

A character in the BMP typically uses one UTF-16 code unit. Characters outside the BMP, such as emojis, are represented using a surrogate pair consisting of a high surrogate and a low surrogate.

```java
String emoji = "😀";

int utf16Units = emoji.length();
int codePoints = emoji.codePointCount(0, emoji.length());
int utf8Bytes = emoji.getBytes(StandardCharsets.UTF_8).length;

System.out.println(utf16Units); // 2
System.out.println(codePoints); // 1
System.out.println(utf8Bytes);  // 4
```

The three numbers measure three different things:

- `String.length()` counts UTF-16 code units.
- `codePointCount` counts Unicode code points.
- The length of the byte array after `getBytes(UTF_8)` counts UTF-8 bytes.

Do not use `String.length()` to compute `Content-Length`, message size limits, or JSON file size. Limits at the transport layer must be calculated on bytes after encoding.

### 8.2. Surrogate pairs in JSON escapes

A JSON `\\uXXXX` escape represents one 16-bit code unit. For characters outside the BMP, a pair of escapes corresponding to the high surrogate and low surrogate is required:

```json
{
  "symbol": "\uD83D\uDE00"
}
```

The JSON parser converts this escape pair into the same emoji character in a Java string. If only an unpaired surrogate is present, cross-system behavior can be inconsistent. Input data and string-producing code should avoid generating invalid Unicode strings.

### 8.3. Iterating strings by code point

If business logic needs to process individual visible characters at the code-point level, do not iterate over `char` assuming each `char` is a complete character:

```java
String value = "A😀B";

for (int offset = 0; offset < value.length();) {
    int codePoint = value.codePointAt(offset);
    System.out.printf("U+%04X%n", codePoint);
    offset += Character.charCount(codePoint);
}
```

This snippet iterates over code points, though a code point is still not synonymous with a grapheme cluster (a user-perceived character unit). An accented letter may consist of multiple combining code points. If business logic needs to count displayed characters or truncate text by grapheme, use an appropriate text segmentation mechanism rather than `length()` or `codePointCount()`.

## 9. Unicode normalization and Vietnamese text

Unicode allows some visually identical characters to be represented by multiple sequences of code points. For example, the letter `é` can be stored as the precomposed character U+00E9 or as `e` plus combining acute accent U+0301. Similarly, `ế` can be in precomposed form U+1EBF or the sequence `e` + combining circumflex + combining acute.

Two strings can look identical yet return `false` when compared with `String.equals` because their code unit sequences differ.

```java
String composed = "ế";
String decomposed = "e\u0302\u0301";

System.out.println(composed.equals(decomposed)); // May be false

String normalizedA = Normalizer.normalize(
    composed, Normalizer.Form.NFC);
String normalizedB = Normalizer.normalize(
    decomposed, Normalizer.Form.NFC);

System.out.println(normalizedA.equals(normalizedB)); // true
```

Jackson reads and writes Unicode strings according to the supplied content; Jackson does not automatically normalize all strings to NFC or NFD. If the application needs to compare, search, deduplicate, or generate keys from Unicode text, the normalization policy must be defined at the business layer.

Do not automatically normalize all data simply because JSON contains Unicode. Changing code-point sequences can affect digital signatures, HMACs, hashes, audit data, or systems treating the original string as exact data. If normalization is needed, specify the canonical form at an appropriate boundary, apply it consistently before comparison or storage, and test with real data.

## 10. Identifying and handling mojibake

Mojibake is garbled text caused by decoding bytes with the wrong charset. For example, UTF-8 bytes for `Tiếng Việt` decoded with a Windows-1252-like charset can produce a string resembling `Tiáº¿ng Viá»‡t`.

```java
String original = "Tiếng Việt";
byte[] utf8 = original.getBytes(StandardCharsets.UTF_8);

// Illustrating the bug: UTF-8 bytes decoded with a different charset.
String corrupted = new String(
    utf8, Charset.forName("windows-1252"));

System.out.println(corrupted);
```

If the `corrupted` string is passed to `ObjectMapper.writeValueAsString`, Jackson can produce completely valid JSON containing the corrupted content. Jackson cannot know the original string was once UTF-8 encoded to recover it automatically.

### 10.1. How to isolate the cause

When encountering mojibake, inspect in order:

1. Check the raw bytes at the source, preferring a hex representation of a short snippet containing no sensitive data.
2. Identify the charset the sender committed to using.
3. Identify the first layer that converts bytes into a `String` or `Reader`.
4. Verify that the charset is passed explicitly at that layer.
5. Compare the string immediately after decoding with the string before JSON serialization.
6. Check the output bytes and how the client decodes the response.

If the string is already wrong before Jackson is called, fix the configuration in the layer that creates the string. Do not try to fix mojibake by string replacements such as replacing `Ã`, `áº`, or `â€™` across all payloads; those characters can be valid data in other languages, and replacements can corrupt data further.

### 10.2. Distinguishing wrong bytes from invalid JSON escapes

Two situations are frequently confused:

- Valid UTF-8 bytes decoded with the wrong charset: Java characters are already wrong before the parser runs.
- Correctly decoded bytes and characters, but invalid JSON escapes: the parser reports a syntax error or produces a value different from expected.

If JSON contains `\\u00E9`, that is a valid escape for one code unit. If it contains `\\uZZZZ`, the escape is invalid. If JSON contains the `é` character directly in UTF-8, the parser can also read it normally. Do not change encoding to fix a JSON escape error.

## 11. Chunked bytes and size limits

In HTTP or sockets, data may be split across multiple chunks. A UTF-8 code point can span the boundary between two chunks. For example, the first byte of a character may sit at the end of the previous chunk and the subsequent bytes at the start of the next chunk.

Do not decode each chunk independently by calling `new String(chunk, UTF_8)` for each part and concatenating them. If a multi-byte character is split across two chunks, each decoding call may produce replacement characters or drop bytes. Let a continuous `InputStream` be read by the parser, or use a `CharsetDecoder` whose state is preserved across `decode` calls.

```text
One UTF-8 code point:  [byte 1] [byte 2] [byte 3]

Chunk A:               [byte 1]
Chunk B:                         [byte 2] [byte 3]

Do not decode A and B independently.
Keep the decoder/parser across the stream to assemble the byte sequence properly.
```

### 11.1. Counting size in bytes

If you need to enforce body limits or compute message size after serialization, calculate on bytes:

```java
byte[] payload = mapper.writeValueAsBytes(response);
int contentLengthInBytes = payload.length;
```

Do not use `response.toString().length()` or `jsonString.length()` as a substitute for byte size. With Unicode, one code point can occupy multiple UTF-8 bytes and some code points also use multiple UTF-16 code units.

### 11.2. Do not truncate payloads at arbitrary byte positions

If you slice a UTF-8 byte array in the middle of a multi-byte sequence, the remaining part may no longer be valid UTF-8. If data limits are needed, enforce them by contract at the application layer or truncate on character boundaries before encoding. For large JSON, prefer streaming and input size limits instead of truncating already-serialized payloads.

## 12. HTTP and message brokers at the byte boundary

Jackson typically sits behind an HTTP framework or message converter. Identify clearly which layer decodes the body.

### 12.1. HTTP requests/responses

For JSON APIs, exchanged content should be UTF-8. The standard media type is `application/json`. If the framework receives the body as an `InputStream`, Jackson can handle bytes; if the framework has already converted the body to a `String`, the charset was already applied beforehand.

Avoid unnecessary conversion chains:

```text
HTTP body bytes
    -> String with default charset
    -> byte[] with another charset
    -> Jackson
```

Instead, let the message converter or Jackson read the body under one consistent UTF-8 rule. When returning a response, use UTF-8 byte output or a UTF-8 configured `Writer`. Do not prepend a BOM to HTTP JSON responses.

### 12.2. Message brokers

A message broker typically transports payloads as bytes. Producers and consumers must agree on encoding in the message schema or metadata. If the producer writes UTF-8, the consumer should read with the same rule. If the payload is wrapped in Avro, Protobuf, or another binary format, do not treat the entire payload as JSON merely because it contains text fields inside.

For JSON messages, bytes can be passed directly to Jackson:

```java
Event event = mapper.readValue(message.getBody(), Event.class);
```

If the framework already supplies a `String` from the message, check which charset the framework's serializer/deserializer chose. Do not decode a second time with a different charset.

## 13. Testing encoding boundaries and Unicode

Regular mapping tests using only ASCII JSON will miss many encoding bugs. Dedicated test cases should be created for byte and character boundaries.

### 13.1. Testing UTF-8 with and without BOM

```java
byte[] json = "{\"name\":\"Tiếng Việt\"}"
    .getBytes(StandardCharsets.UTF_8);

User user = mapper.readValue(json, User.class);
assertEquals("Tiếng Việt", user.getName());
```

If the source contract allows a UTF-8 BOM, construct a payload with three leading BOM bytes and verify the behavior of the exact Jackson version in use:

```java
byte[] bom = {(byte) 0xEF, (byte) 0xBB, (byte) 0xBF};
byte[] body = "{\"name\":\"Tiếng Việt\"}"
    .getBytes(StandardCharsets.UTF_8);

byte[] withBom = new byte[bom.length + body.length];
System.arraycopy(bom, 0, withBom, 0, bom.length);
System.arraycopy(body, 0, withBom, bom.length, body.length);

User user = mapper.readValue(withBom, User.class);
assertEquals("Tiếng Việt", user.getName());
```

If the system does not accept a BOM, the test should verify that the application rejects such a payload per the contract rather than silently stripping it.

### 13.2. Testing non-BMP characters and combining marks

```java
String input = """
    {"text":"Tiếng Việt 😀 e\\u0302\\u0301"}
    """;

Message message = mapper.readValue(input, Message.class);
String output = mapper.writeValueAsString(message);
Message roundTrip = mapper.readValue(output, Message.class);

assertEquals(message.getText(), roundTrip.getText());
```

This test verifies that string content is preserved across a read/write round trip, including emojis and strings with combining marks. If the application has normalization rules, test both NFC and NFD forms separately.

### 13.3. Testing byte output

```java
byte[] output = mapper.writeValueAsBytes(message);

// JSON UTF-8 output starts with the first JSON character,
// without a UTF-8 BOM by default.
assertFalse(output.length >= 3
    && (output[0] & 0xFF) == 0xEF
    && (output[1] & 0xFF) == 0xBB
    && (output[2] & 0xFF) == 0xBF);

String decoded = new String(output, StandardCharsets.UTF_8);
assertEquals(message.getText(),
    mapper.readValue(decoded, Message.class).getText());
```

In real tests, verify byte encoding against the expected bytes for an accented string and verify round-trip behavior. Checking only the string after `writeValueAsString` does not prove the byte output layer used UTF-8.

### 13.4. Testing malformed UTF-8 bytes

If the contract requires strict UTF-8, create a test with an invalid byte sequence and confirm the strict decoder reports an error. For example, a standalone continuation byte does not form valid UTF-8:

```java
byte[] malformedUtf8 = {
    '{', '"', 'x', '"', ':', '"', (byte) 0x80, '"', '}'
};
```

The expected outcome depends on the reading path: Jackson's byte-source parser may report an encoding error; if the application uses `CharsetDecoder` with `REPORT`, the decoder must report malformed input. Do not write tests that merely accept the `�` character, as that can mask corrupted data.

## 14. Common troubleshooting table

| Symptom | Possible cause | How to check and fix |
|---|---|---|
| `Unexpected character` right before `{` or `[` | BOM was converted into a character in `Reader`/`String` or leading bytes have wrong encoding. | Inspect input hex; prefer byte-source APIs or handle BOM properly at the `Reader` creation boundary. |
| Vietnamese text becomes `Tiáº¿ng...` | UTF-8 was decoded with another charset. | Check the layer creating `String`/`Reader`; use UTF-8 explicitly. |
| `�` character appears yet JSON still parses | Decoder replaced invalid bytes with the replacement character. | Use a strict decoder with `CodingErrorAction.REPORT`; inspect raw bytes. |
| JSON parses yet string comparisons fail | NFC/NFD or different code-point sequences. | Compare code points; apply normalization per business contract if needed. |
| Content is right in logs yet wrong when sent over HTTP | `Writer` or HTTP layer used a different charset. | Check response bytes, message converters, and `Writer` encoding. |
| `Content-Length` mismatch | Counted characters instead of encoded bytes. | Compute length on serialized `byte[]` or let the framework manage it. |
| Corrupted characters when reading in chunks | Each UTF-8 chunk was decoded independently. | Use a continuous stream or a decoder preserving state across chunks. |
| Emoji split or miscounted | Iterated `char`/used `String.length()` as visible character count. | Use code points or grapheme segmentation depending on business logic. |

## 15. Principles to maintain at the byte boundary

1. Standardize on UTF-8 for JSON exchanged between systems.
2. Pass `InputStream` or `byte[]` to Jackson when you want Jackson to handle JSON encoding at the byte boundary.
3. When using `Reader` or `String`, take responsibility for decoding bytes with an explicit charset.
4. Do not use the JVM default charset to convert between bytes and strings.
5. Only handle BOMs at the start of a stream; do not strip all `U+FEFF` occurrences inside content.
6. For strict UTF-8, use a decoder in `REPORT` mode if the application's decoding layer must detect malformed bytes.
7. When writing JSON to bytes, use UTF-8 and do not prepend a BOM manually.
8. Distinguish JSON `\\uXXXX` escapes from byte encoding; the two concepts address two different layers.
9. Do not assume one `char` is one Unicode code point or `String.length()` is byte count.
10. Jackson does not automatically normalize Unicode; NFC/NFD policy belongs to the application's data contract.
11. Do not decode chunks independently if a UTF-8 character can be split across chunk boundaries.
12. Test valid Unicode payloads, BOMs, malformed bytes, UTF-8 output, and round trips.

When you understand where bytes are converted to characters and where characters are encoded back, Jackson can handle Unicode JSON reliably. Let each layer do one job properly: the protocol determines encoding, the decoder converts bytes to characters, Jackson handles JSON syntax and mapping, and the generator/output layer emits bytes according to the agreed encoding. This separation helps detect encoding bugs at the exact boundary and avoids arbitrary string fixes that lose data.
