# Preserving Unicode and Characters Requiring Escaping in Strings

JSON is a text format using Unicode. When Jackson reads or writes strings, data may contain accented Vietnamese text, scripts from many languages, emojis, double quotes, backslashes, newlines, and control characters. To prevent data corruption, you must distinguish the actual string content, how the string is represented in JSON syntax, and how text is encoded into bytes during transmission or storage.

Jackson handles most JSON escaping automatically. When writing a `String` value, the serializer encloses the string in double quotes and escapes characters required by JSON syntax. When reading, the parser interprets escape sequences and returns the string content in Java. Applications should let Jackson handle this instead of manually assembling JSON via string concatenation.

## 1. Unicode in JSON and Java

Unicode assigns code points to characters across many writing systems. For example, Vietnamese characters such as ă, â, ê, ô, ơ, ư and accented letters are ordinary Unicode characters. JSON can represent them directly in UTF-8 text or use Unicode escapes of the form `\uXXXX`.

The following two JSON snippets represent the same content:

~~~json
{
  "message": "Xin chào Việt Nam"
}
~~~

~~~json
{
  "message": "Xin ch\u00e0o Vi\u1ec7t Nam"
}
~~~

The JSON parser decodes escape sequences to produce the same string value. A different display form does not mean the string content is different.

Java `String` stores text in UTF-16. Many common characters fit in a single UTF-16 code unit; characters outside the Basic Multilingual Plane, such as many emojis, are represented by a surrogate pair. When Jackson reads JSON, the parser converts the JSON string into a Java `String`; when writing, the generator converts the Java `String` into JSON syntax.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "greeting": "Xin chào",
      "symbol": "😀"
    }
    """;

JsonNode root = mapper.readTree(json);
String greeting = root.get("greeting").asText();
String symbol = root.get("symbol").asText();
~~~

The application receives Java string values with the corresponding content. There is no need to manually decode Unicode codes in the JSON string after Jackson has read it successfully.

## 2. Direct Unicode and Unicode escapes

A Unicode character can be represented directly or via an escape:

| Representation | Example | Meaning |
|---|---|---|
| Direct character | ế | The character appears directly in the JSON text |
| Unicode escape | \u1ebf | The character's UTF-16 code unit written as four hex digits |
| Direct emoji | 😀 | A character outside the BMP appearing directly in the text |
| Surrogate escape pair | \uD83D\uDE00 | Two UTF-16 code units combining into the corresponding emoji |

JSON Unicode escaping uses the syntax `\u` followed by exactly four hexadecimal digits. This escape represents one UTF-16 code unit. For characters outside the BMP, two consecutive surrogate escapes are required.

For example, a smiling face can be represented as:

~~~json
{
  "face": "😀"
}
~~~

Or:

~~~json
{
  "face": "\uD83D\uDE00"
}
~~~

When the parser properly decodes the surrogate pair, the Java `String` contains the exact same character. You should not split a non-BMP character into two separate characters or drop half of a surrogate pair.

## 3. How does Jackson write Unicode by default?

By default, Jackson typically writes Unicode characters that can be represented directly in the output rather than escaping everything to ASCII. For example:

~~~java
ObjectMapper mapper = new ObjectMapper();

Map<String, String> data = Map.of(
    "greeting", "Xin chào Việt Nam",
    "city", "Thành phố Hồ Chí Minh",
    "emoji", "😀"
);

String json = mapper.writeValueAsString(data);
System.out.println(json);
~~~

The result can contain Vietnamese text and emojis directly. This is valid JSON as long as the text is transmitted or stored with an appropriate encoding, typically UTF-8.

Unicode escaping is not a requirement for valid JSON. The following two forms are equivalent in value:

~~~json
{"city":"Th\u00e0nh ph\u1ed1 H\u1ed3 Ch\u00ed Minh"}
~~~

~~~json
{"city":"Thành phố Hồ Chí Minh"}
~~~

When exchanging data between systems, prefer UTF-8 and let Jackson write Unicode directly unless the target system requires ASCII-only output or has a specific escaping convention.

## 4. Enabling escaping for non-ASCII characters

Some legacy systems only handle ASCII data safely, or require JSON output not to contain non-ASCII characters. Jackson can escape non-ASCII characters using `JsonWriteFeature.ESCAPE_NON_ASCII`.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.json.JsonWriteFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .enable(JsonWriteFeature.ESCAPE_NON_ASCII)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);

String json = mapper.writeValueAsString(
    Map.of("message", "Xin chào Việt Nam")
);
~~~

When this feature is enabled, non-ASCII characters are represented using Unicode escapes. For instance, accented characters may appear as `\uXXXX`, and characters outside the BMP may be represented by surrogate escape pairs.

In some older Jackson versions, you may encounter the equivalent API `JsonGenerator.Feature.ESCAPE_NON_ASCII`. The older API is marked deprecated in newer versions; when the project already uses `JsonWriteFeature`, configure it via the `JsonFactory` builder as shown in the example.

`ESCAPE_NON_ASCII` only changes how characters are represented in JSON. It does not alter the string value after reading it back, and it is not a UTF-8 encoding step. Use this feature when compatibility with ASCII-only systems is needed; do not enable it merely because JSON contains Vietnamese text.

## 5. Characters that must be escaped in JSON strings

In a JSON string, double quotes open and close the string. Therefore, if the actual content contains a double quote, the parser must distinguish it from the closing delimiter. The backslash is also the introducer for escape sequences.

The following characters have well-known escape representations:

| Character content | JSON escape | Meaning |
|---|---|---|
| Double quote | \" | Double quote inside a string |
| Backslash | \\ | Backslash character inside a string |
| Backspace | \b | Backspace control character |
| Form feed | \f | Form feed control character |
| Line feed | \n | Newline |
| Carriage return | \r | Carriage return |
| Tab | \t | Horizontal tab |
| Other control characters | \u00XX | Unicode escape for the corresponding control code unit |

Control characters `U+0000` through `U+001F` must not appear unescaped directly inside a JSON string. They must be escaped. Jackson handles these cases automatically when writing strings.

Example Java content:

~~~java
String text = "Anh ấy nói: \"Xin chào\".\nDòng thứ hai.\tKết thúc.";
String json = mapper.writeValueAsString(text);
~~~

The generated JSON may look like:

~~~json
"Anh ấy nói: \"Xin chào\".\nDòng thứ hai.\tKết thúc."
~~~

When read back:

~~~java
String restored = mapper.readValue(json, String.class);
~~~

The `restored` value retains the double quotes, newline, and tab as in the original content. Escape sequences are purely a representation in JSON; the parser decodes them when reading.

## 6. Why shouldn't you escape strings yourself before calling Jackson?

Jackson escapes string content automatically according to JSON syntax. If an application replaces double quotes with backslash-quote itself and passes the pre-escaped string into `writeValueAsString`, Jackson will also escape the backslash the application just added. As a result, the data can become double-escaped.

Example of what not to do:

~~~java
String original = "He said \"Hello\"";
String preEscaped = original.replace("\"", "\\\"");

String json = mapper.writeValueAsString(preEscaped);
~~~

Here `preEscaped` no longer holds the original content, but contains extra backslash characters manually inserted by the application. Jackson proceeds to escape those backslashes as literal data.

Correct approach:

~~~java
String original = "He said \"Hello\"";
String json = mapper.writeValueAsString(original);
~~~

There is no need to call `replace` to escape double quotes, backslashes, newlines, or tabs before serialization. Pass the raw Java value to Jackson.

Similarly, when reading JSON with `readValue`, do not invoke a manual unescape function before the parser processes it. The parser is already responsible for decoding escape sequences.

## 7. Escaping is not the same as character encoding

These are two separate processing layers:

- **JSON escaping** converts a character in the content into escape syntax, such as newline into the two characters backslash and `n`.
- **Character encoding** converts text into bytes, such as UTF-8 encoding Unicode characters into one or more bytes.

Example of a Java string with Vietnamese content:

~~~java
String text = "Xin chào Việt Nam";
String json = mapper.writeValueAsString(text);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
~~~

Here Jackson generates JSON text in a `String`. Calling `getBytes(UTF_8)` then encodes that JSON text into UTF-8 bytes. When sending data over HTTP, the `Content-Type` header should declare `application/json` and charset UTF-8 according to the system contract.

Do not rely on the machine's default charset:

~~~java
// Do not depend on the platform default:
byte[] bytes = json.getBytes();
~~~

The sender and receiver may have different default charsets, causing Vietnamese characters to be corrupted even though the original JSON string was valid.

## 8. Writing JSON to OutputStream, Writer, and files

Jackson supports writing directly to a stream or writer. When writing to an `OutputStream`, `JsonFactory` typically uses UTF-8 for JSON byte output. When writing to a `Writer`, the encoding is already determined by the `Writer` supplied by the application.

### Writing to OutputStream

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, data);
}
~~~

This is an appropriate choice when you want Jackson to manage generating JSON byte output. For JSON byte output, using UTF-8 is the standard choice for modern data exchange.

### Writing via Writer with UTF-8

~~~java
try (Writer writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8)) {
    mapper.writeValue(writer, data);
}
~~~

The `Writer` was created with UTF-8, so Unicode characters are encoded using that encoding when writing the file.

### Reading a UTF-8 file

~~~java
try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8)) {
    Data data = mapper.readValue(reader, Data.class);
}
~~~

When using a `Reader`, the application is responsible for choosing the encoding when creating the `Reader`. If a file is read into a `String` first, the `String` is already Unicode data in Java; encoding is only handled at the step of reading bytes into a `String`.

Do not construct a `String` from bytes using a constructor that omits the charset:

~~~java
String json = new String(bytes, StandardCharsets.UTF_8);
Data data = mapper.readValue(json, Data.class);
~~~

Specifying UTF-8 keeps byte decoding consistent across environments.

## 9. Escaping slashes and HTML characters

JSON requires escaping double quotes, backslashes, and control characters. A forward slash `/` is not required to be escaped by JSON. Therefore, Jackson can normally write `/` directly.

Some applications want to escape additional characters such as:

- `<` and `>` to avoid producing strings that look like HTML tags when JSON is embedded in an HTML document.
- `&` to prevent certain interpretations in HTML contexts.
- single quotes to match certain data-embedding conventions.

These are additional application escaping policies, not general requirements of JSON syntax.

Important: JSON escaping is not equivalent to HTML escaping or JavaScript escaping. If placing JSON data into HTML, HTML attributes, script content, or URLs, you must follow the protection rules for that specific context. Enabling Unicode escaping alone does not automatically make every way of embedding JSON safe against XSS.

## 10. Customizing characters to escape with CharacterEscapes

When additional ASCII characters need to be escaped, Jackson provides `CharacterEscapes`. A custom class extends `CharacterEscapes`, declares an escape table for ASCII, and returns escape sequences for selected characters.

Example of escaping characters often sensitive when JSON is embedded in certain HTML contexts:

~~~java
import com.fasterxml.jackson.core.SerializableString;
import com.fasterxml.jackson.core.io.CharacterEscapes;
import com.fasterxml.jackson.core.io.SerializedString;

public final class HtmlSafeEscapes extends CharacterEscapes {

    private final int[] asciiEscapes;

    public HtmlSafeEscapes() {
        asciiEscapes = CharacterEscapes.standardAsciiEscapesForJSON();
        asciiEscapes['<'] = CharacterEscapes.ESCAPE_CUSTOM;
        asciiEscapes['>'] = CharacterEscapes.ESCAPE_CUSTOM;
        asciiEscapes['&'] = CharacterEscapes.ESCAPE_CUSTOM;
        asciiEscapes['\''] = CharacterEscapes.ESCAPE_CUSTOM;
    }

    @Override
    public int[] getEscapeCodesForAscii() {
        return asciiEscapes;
    }

    @Override
    public SerializableString getEscapeSequence(int ch) {
        return switch (ch) {
            case '<' -> new SerializedString("\\u003C");
            case '>' -> new SerializedString("\\u003E");
            case '&' -> new SerializedString("\\u0026");
            case '\'' -> new SerializedString("\\u0027");
            default -> null;
        };
    }
}
~~~

Register with `JsonFactory`:

~~~java
JsonFactory factory = new JsonFactory();
factory.setCharacterEscapes(new HtmlSafeEscapes());

ObjectMapper mapper = new ObjectMapper(factory);
~~~

When writing, the selected characters are represented by Unicode escapes. For example, a less-than sign may appear as `\u003C` instead of the less-than character.

`CharacterEscapes` affects JSON writing through that factory/generator. It must be configured before the mapper is shared and used. Check the API of the Jackson version in use because some factory/builder APIs may differ between versions.

Custom escaping only addresses output representation. It does not replace context-appropriate HTML encoding, input validation, or building an application security policy.

## 11. Using JsonGenerator to write strings manually and safely

When you need to control the write stream or write JSON incrementally, you can use `JsonGenerator`. The generator's string-writing methods handle double quotes and escaping automatically:

~~~java
StringWriter output = new StringWriter();

try (JsonGenerator generator = mapper.getFactory()
        .createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("message", "Xin chào \"mọi người\"");
    generator.writeStringField("path", "C:\\temp\\report.txt");
    generator.writeEndObject();
}

String json = output.toString();
~~~

In the example, `writeStringField` receives raw Java content. The generator escapes the double quotes inside `message` and the backslashes in the Windows path.

Commonly used methods:

| Method | Effect |
|---|---|
| writeString(value) | Writes a JSON string |
| writeStringField(name, value) | Writes a field name and string value in an object |
| writeStartObject() / writeEndObject() | Starts/ends a JSON object |
| writeStartArray() / writeEndArray() | Starts/ends a JSON array |
| writeRaw(value) | Writes raw JSON text without adding string structure |
| writeRawValue(value) | Writes a raw JSON value |

For regular string data, use `writeString` or `writeStringField`. Do not use `writeRaw` to write user-supplied content.

## 12. Risks of using writeRaw, writeRawValue, and @JsonRawValue

`writeRaw` and `writeRawValue` bypass part of the generator's safe JSON structure construction. They are suitable when the application already has a valid, trusted JSON fragment and needs to insert it verbatim into the output.

Example:

~~~java
generator.writeRawValue("{\\"approved\\":true}");
~~~

The JSON fragment is written directly. If the input contains unescaped quotes, commas, or invalid content, the output can be corrupted or have its JSON structure altered.

The `@JsonRawValue` annotation also tells Jackson to write the property's content as raw JSON rather than as a regular JSON string:

~~~java
public class RawPayload {
    @JsonRawValue
    private String json;

    public RawPayload(String json) {
        this.json = json;
    }
}
~~~

If `json` is `{"ok":true}`, Jackson inserts that object into the output. If `json` is text that is not valid JSON, the output may no longer be valid JSON.

Comparison:

| API | How it handles input |
|---|---|
| writeString / writeStringField | Escapes string content according to JSON |
| writeRaw / writeRawValue | Writes raw text as requested by the caller |
| @JsonRawValue | Serializes the property as raw JSON |

Only use raw output for JSON data created or validated by a trusted source. If you want to write a string whose content looks like JSON but is actually text, use `writeString`.

## 13. Preserving newlines, tabs, and control characters

A Java `String` can contain newline or tab characters. When Jackson writes JSON, these characters are escaped so they do not break string syntax.

~~~java
String message = "Dòng một\\nDòng hai\\tCó tab";
String json = mapper.writeValueAsString(message);

String restored = mapper.readValue(json, String.class);
~~~

The `restored` value contains actual newlines and tabs. When printed to a terminal, they can break lines or create tab spacing. Do not confuse how a terminal displays text with the stored JSON content.

Other control characters without short escape equivalents can be written using Unicode escapes. For example, a control character with code `U+0001` can be represented in JSON as `\u0001`.

Do not strip all control characters mechanically. Some valid text data may require tabs or newlines. If the application wants to disallow them due to business rules, validate separately rather than relying on escaping operations.

## 14. Surrogate pairs and characters outside the Basic Multilingual Plane

Java `String` uses UTF-16. A code point outside the BMP is represented by two code units: a high surrogate and a low surrogate. Emojis are a common example.

~~~java
String emoji = "😀";
System.out.println(emoji.length()); // typically 2 UTF-16 code units
System.out.println(emoji.codePointCount(0, emoji.length())); // 1 code point
~~~

The difference between `length()` and `codePointCount()` matters when processing Unicode characters. `length()` counts UTF-16 code units, not Unicode characters by code point.

Jackson can write this character directly in Unicode output or escape it as a surrogate pair depending on configuration. When reading JSON with a valid escape pair, the parser recreates the surrogate pair in the Java `String`.

Do not slice Unicode strings at arbitrary `char` indices if there is a chance of cutting between a surrogate pair. If you need to iterate or slice by code point, use methods such as `codePointAt`, `offsetByCodePoints`, and `codePointCount`.

### Avoiding unpaired surrogates

A Java `String` can be constructed with an unpaired high surrogate or low surrogate. This is an invalid UTF-16 string in the sense of a Unicode scalar sequence and can cause discrepancies across parsers, encoders, or receiving systems.

If data comes from external sources, you can check surrogate pair validity before storing or sending. For typical business data, preserve valid characters intact and avoid slicing strings in the middle of a surrogate pair.

## 15. Unicode normalization: visually identical characters may not be equal

Some accented characters can be represented by multiple visually equivalent Unicode code point sequences. For example, an accented character can be:

- A precomposed code point.
- A base letter followed by a combining mark.

Two strings may display identically yet `String.equals()` still returns `false` if their code point sequences differ.

Jackson preserves string content as received; it does not automatically normalize Unicode to NFC or NFD. If a system needs normalization for comparison, search, or consistent key generation, perform it explicitly in the business layer:

~~~java
String normalized = Normalizer.normalize(
    input,
    Normalizer.Form.NFC
);
~~~

Only normalize when the data contract requires it. Arbitrarily changing the Unicode form may alter the original representation that another system needs to preserve, such as digitally signed data, identifier data, or content requiring exact byte comparison.

## 16. Line separators, paragraph separators, and special characters

Unicode includes line-separating characters such as `U+2028` (LINE SEPARATOR) and `U+2029` (PARAGRAPH SEPARATOR). They differ from standard ASCII newlines. JSON can represent them directly or via Unicode escapes depending on the generator and configuration.

When JSON is embedded directly into certain JavaScript or HTML contexts, these separator characters may require additional handling according to the embedding context's rules. Do not assume every older JavaScript parser or every method of inserting JSON into a script handles them identically.

If JSON is simply sent as an `application/json` body and parsed by a standard JSON library, use normal JSON serialization. If embedding into HTML is needed, use a serialization mechanism safe for HTML/JavaScript contexts provided by the framework or a clearly defined escaping policy.

## 17. Do not confuse JSON escaping with URL encoding, HTML escaping, or Base64

These mechanisms solve different problems:

| Mechanism | Purpose | Example |
|---|---|---|
| JSON escaping | Ensures strings comply with JSON syntax | Double quote becomes backslash-quote |
| UTF-8 encoding | Converts Unicode text into bytes | Vietnamese string into UTF-8 bytes |
| HTML escaping | Protects/represents text in HTML contexts | Less-than sign becomes an HTML entity |
| URL encoding | Represents data inside URL components | Space becomes `%20` |
| Base64 | Represents bytes as ASCII characters | Bytes into a Base64 string |

Do not Base64-encode a string merely to avoid JSON escaping. Do not URL-encode content before writing JSON unless the field value is genuinely URL-encoded data under the contract. Also do not HTML-escape an entire JSON payload and send it under `Content-Type: application/json`; clients will receive HTML entities as literal text data instead of the original characters.

## 18. Testing Unicode round-trips

A simple way to verify content preservation is to write an object to JSON and read it back:

~~~java
ObjectMapper mapper = new ObjectMapper();

String original = "Tiếng Việt: ă â ê ô ơ ư; emoji: 😀; quote: \"xin chào\"";

String json = mapper.writeValueAsString(original);
String restored = mapper.readValue(json, String.class);

if (!original.equals(restored)) {
    throw new IllegalStateException("Unicode round-trip failed");
}
~~~

This check verifies that the Java value is preserved through the serializer and parser. It does not verify file or HTTP byte encoding; if there is a byte conversion step, test at that layer as well.

Example testing UTF-8 bytes:

~~~java
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);

String restoredFromBytes = mapper.readValue(decoded, String.class);
assertEquals(original, restoredFromBytes);
~~~

If file testing is needed, write with UTF-8 and read back with UTF-8:

~~~java
Path path = Path.of("unicode-data.json");

try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    mapper.writeValue(writer, original);
}

String fileJson = Files.readString(path, StandardCharsets.UTF_8);
String fileValue = mapper.readValue(fileJson, String.class);
assertEquals(original, fileValue);
~~~

## 19. Example of testing characters requiring escaping

JUnit can verify the content after reading back and check required escapes in JSON output:

~~~java
class JsonStringTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void preservesUnicodeAndSpecialCharacters() throws Exception {
        String original =
            "Xin chào \"Mai\"\\\\server\\nDòng hai\\t😀";

        String json = mapper.writeValueAsString(original);
        String restored = mapper.readValue(json, String.class);

        assertEquals(original, restored);
        assertTrue(json.contains("\\\""));
        assertTrue(json.contains("\\\\"));
        assertTrue(json.contains("\\n"));
        assertTrue(json.contains("\\t"));
    }
}
~~~

Escape assertions assume the generator uses standard JSON escaping. If the application enables custom `CharacterEscapes` or `ESCAPE_NON_ASCII`, the exact JSON representation may differ, but the value after reading back must still equal the original string.

Prefer testing round-trip value equality and JSON validity. Only assert exact escape sequences when the escape format is part of an external contract.

## 20. HTTP integration notes

When sending JSON over HTTP, maintain two layers properly:

1. Jackson produces valid JSON text.
2. The HTTP client or server converts that text into bytes using a consistent encoding.

If using Spring MVC or Spring Boot, HTTP message converters typically manage JSON body serialization/deserialization and encoding. You do not need to manually convert `String` to bytes and assemble headers in controllers when the framework already handles it.

If building HTTP requests manually, send the body as UTF-8 bytes or use a JSON-aware client API, while declaring `Content-Type` as `application/json`. Avoid converting JSON into a string with the system charset and then sending bytes with a different charset.

For JSON responses, the client must parse the body using the proper encoding. If bytes were decoded incorrectly before Jackson receives the `String`, Jackson cannot recover the corrupted characters.

## 21. Practical guidelines

- Store and transmit JSON in UTF-8 in new systems.
- Pass raw Java strings to `ObjectMapper`; do not pre-escape before serialization.
- Use `readValue` so the parser decodes escape sequences; do not manually unescape after reading.
- Enable `ESCAPE_NON_ASCII` only when the target system requires ASCII-only output or a specific convention.
- Use `CharacterEscapes` when additional escaping is genuinely needed, such as sensitive characters in HTML embedding.
- Distinguish JSON escaping from HTML escaping, URL encoding, and Base64.
- Avoid `writeRaw`, `writeRawValue`, and `@JsonRawValue` with untrusted data.
- Do not arbitrarily slice UTF-16 strings in the middle of a surrogate pair.
- Only normalize Unicode when the business contract requires it.
- Test round-trips at both the `String` level and the byte/file/HTTP level when data passes through encoding layers.

Jackson preserves Unicode content by combining its parser, serializer, and generator in accordance with JSON syntax. The application simply needs to explicitly specify encoding at byte boundaries, choose an escaping policy when compatibility requires it, and avoid manual string manipulation before or after databinding.
