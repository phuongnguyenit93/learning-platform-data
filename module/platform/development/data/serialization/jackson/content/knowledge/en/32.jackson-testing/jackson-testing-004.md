# Testing Unicode, Escape Characters, and Multiline Content

When testing Jackson, a string that looks right on screen is not guaranteed to be serialized, transmitted, and deserialized correctly. You need to distinguish at least three layers: the `String` value in Java, how that value is escaped in JSON text, and the byte encoding used to transfer JSON over files or networks.

For example, a line break in Java may be an actual newline character. In a JSON string, that newline must be represented by the escape `\n`; the parser reading the JSON converts the escape back into a newline in the Java `String`. Similarly, an emoji can occupy two UTF-16 code units while representing a single Unicode code point. Two visually identical strings can also use different Unicode normalization forms and compare unequal.

This lesson explains how to write tests that verify exact data values without depending on a specific escape spelling unless required by the contract, while testing UTF-8, control characters, and multiline content through Jackson.

## 1. Three Layers to Distinguish When Testing

A string passing through Jackson typically exists in three forms:

1. **Java value:** a `String` object composed of UTF-16 code units.
2. **JSON representation:** a JSON string with quotes and escapes following JSON syntax.
3. **Byte representation:** bytes of the JSON document, typically UTF-8 when writing files or sending HTTP payloads.

Example Java value:

~~~java
String message = "Dòng thứ nhất\nDòng thứ hai";
~~~

This value contains a line feed character in the middle. When serialized to JSON, Jackson must escape that character:

~~~json
{"message":"Dòng thứ nhất\nDòng thứ hai"}
~~~

In the JSON source, `\n` consists of two characters: backslash and the letter `n`. After parsing, the Java `String` once again contains an actual newline.

If tests only eyeball JSON strings, it is easy to confuse these two forms. Assert the post-deserialization value with `assertEquals`, and inspect raw JSON text directly only when text formatting is part of the contract.

## 2. Unicode: Bytes, Code Units, Code Points, and Displayed Characters

Unicode involves several distinct concepts:

- **Byte:** storage unit in UTF-8 or another encoding.
- **UTF-16 code unit:** the 16-bit unit used internally by Java `String`.
- **Unicode code point:** the Unicode identifier of an abstract character.
- **Grapheme cluster:** the unit users usually perceive as one visible character; it may consist of multiple code points.

An ASCII character normally occupies one UTF-8 byte, one UTF-16 code unit, and one code point. Many other characters do not have such a one-to-one mapping.

| Content | Code points | UTF-16 code units | UTF-8 bytes |
|---|---:|---:|---:|
| `A` | 1 | 1 | 1 |
| `é` in NFC form | 1 | 1 | 2 |
| `é` in NFD form: e + combining acute accent | 2 | 2 | 3 |
| `😀` | 1 | 2 | 4 |

Do not use `String.length()` to count user-visible characters. That method returns the number of UTF-16 code units.

Counting code points:

~~~java
String text = "A😀";

int utf16Units = text.length(); // 3
int codePoints = text.codePointCount(0, text.length()); // 2
~~~

If business rules limit the character count of a display name, decide whether the limit applies to code points, grapheme clusters, or UTF-8 bytes. Those limits are different.

## 3. Characters Outside the BMP and Surrogate Pairs

Unicode code points above `U+FFFF` are represented in Java UTF-16 as a surrogate pair: a high surrogate and a low surrogate.

For example, the grinning face emoji has code point `U+1F600`. You can create the `String` with:

~~~java
String emoji = new String(Character.toChars(0x1F600));

System.out.println(emoji.length()); // 2 UTF-16 code units
System.out.println(
    emoji.codePointCount(0, emoji.length())
); // 1 code point
~~~

Jackson can serialize this `String` as JSON Unicode. Depending on generator configuration, the output may contain the literal emoji or two corresponding Unicode escapes.

The following two JSON forms produce the same value after parsing:

~~~json
{"emoji":"😀"}
~~~

~~~json
{"emoji":"\uD83D\uDE00"}
~~~

Do not require the serializer to choose one form over the other unless the system has a specific textual contract. The critical check is that the parsed value equals the original `String`.

Test:

~~~java
@Test
void roundTripsSupplementaryUnicodeCharacter() throws Exception {
    String emoji = new String(Character.toChars(0x1F600));

    String json = mapper.writeValueAsString(emoji);
    String restored = mapper.readValue(json, String.class);

    assertEquals(emoji, restored);
    assertEquals(1, restored.codePointCount(0, restored.length()));
    assertEquals(2, restored.length());
}
~~~

Avoid slicing strings by UTF-16 index without accounting for surrogate pairs. Cutting between a high and low surrogate can produce a `String` that is invalid in terms of Unicode scalar values.

## 4. Unicode Normalization: NFC and NFD

A visually identical character can be represented by multiple code point sequences.

For example, the letter `é`:

- NFC: a single code point `U+00E9`.
- NFD: the letter `e` (`U+0065`) followed by a combining acute accent (`U+0301`).

In Java:

~~~java
import java.text.Normalizer;

String nfc = Normalizer.normalize("é", Normalizer.Form.NFC);
String nfd = Normalizer.normalize("é", Normalizer.Form.NFD);

System.out.println(nfc.equals(nfd)); // false
~~~

Jackson does not automatically normalize Unicode. It serializes and deserializes the code points in a `String` as received.

Therefore, round-trip tests must distinguish two goals:

- **Verbatim preservation:** the output preserves the exact input string, including NFC/NFD form.
- **Business normalization:** the application actively normalizes before storing or comparing.

If the contract requires NFC, normalize at the application boundary:

~~~java
String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

Do not silently normalize inside a custom serializer if the serializer's purpose is verbatim data preservation. Normalization changes the code point sequence even though the visual text stays the same.

Verbatim preservation test:

~~~java
@Test
void preservesUnicodeNormalizationForm() throws Exception {
    String nfc = Normalizer.normalize("é", Normalizer.Form.NFC);
    String nfd = Normalizer.normalize("é", Normalizer.Form.NFD);

    assertNotEquals(nfc, nfd);

    assertEquals(nfc, mapper.readValue(
        mapper.writeValueAsString(nfc),
        String.class
    ));

    assertEquals(nfd, mapper.readValue(
        mapper.writeValueAsString(nfd),
        String.class
    ));
}
~~~

If the API chooses NFC, write a dedicated test confirming that the application's normalization step returns NFC; do not assign that responsibility to Jackson.

## 5. Characters Requiring Escaping in JSON Strings

JSON strings begin and end with double quotes. Certain characters must be escaped so they do not break syntax:

| Character in value | Common JSON escape form |
|---|---|
| Double quote `"` | `\"` |
| Backslash `\` | `\\` |
| Backspace | `\b` |
| Form feed | `\f` |
| Newline / LF | `\n` |
| Carriage return / CR | `\r` |
| Tab | `\t` |
| Control character `U+0000` to `U+001F` | `\uXXXX` |

JSON does not allow unescaped control characters `U+0000` through `U+001F` to appear raw inside strings. They must be escaped.

Example Java value:

~~~java
String value = "quote: \" ; path: C:\\temp\\file.txt ; tab:\tend";
~~~

Jackson automatically escapes quotes, backslashes, and tabs during serialization:

~~~java
String json = mapper.writeValueAsString(value);
~~~

Do not manually replace quotes or backslashes before passing a `String` to Jackson. Doing so can cause double escaping.

## 6. Testing Escapes via Round-Trip

A good test can combine multiple special characters:

~~~java
@Test
void roundTripsQuotesBackslashesAndControlCharacters()
        throws Exception {

    String original =
        "quote=\"; slash=\\; tab=\t; backspace=\b; formfeed=\f";

    String json = mapper.writeValueAsString(original);
    String restored = mapper.readValue(json, String.class);

    assertEquals(original, restored);
}
~~~

This test verifies that the deserialized value equals the input, including control characters.

You can check certain required escapes in the output if you need to confirm valid JSON text:

~~~java
assertTrue(json.contains("\\\""));
assertTrue(json.contains("\\\\"));
assertTrue(json.contains("\\t"));
~~~

Note: how the serializer escapes certain characters can vary by configuration or version. Assert specific escape spelling only when it is a contract requirement. For most applications, round-trip accuracy and parseability matter more than a character-for-character textual representation.

## 7. Escaped Unicode and Literal Unicode Represent the Same Value

A character can appear directly in UTF-8 JSON or be written using Unicode escapes.

These two JSON strings:

~~~json
{"city":"Hồ Chí Minh"}
~~~

~~~json
{"city":"H\u1ED3 Ch\u00ED Minh"}
~~~

must produce the exact same Java `String` after parsing.

Example test:

~~~java
@Test
void parsesLiteralAndEscapedUnicodeToSameValue() throws Exception {
    String literal = "{\"city\":\"Hồ Chí Minh\"}";
    String escaped = "{\"city\":\"H\\u1ED3 Ch\\u00ED Minh\"}";

    JsonNode literalNode = mapper.readTree(literal);
    JsonNode escapedNode = mapper.readTree(escaped);

    assertEquals(
        literalNode.get("city").textValue(),
        escapedNode.get("city").textValue()
    );
}
~~~

In Java source code, the backslash of a JSON escape must be written as `\\` so that it remains in the `String` passed to Jackson. If you write an unescaped Unicode escape in Java source code, the compiler may process it during source preprocessing.

JSON parsers convert both literal Unicode and escaped Unicode into the same `String` value. Therefore, do not compare raw JSON text when what you want to check is the data value.

## 8. JSON Strings Must Not Contain Raw Newlines

This is a common mistake when crafting JSON manually. JSON allows whitespace between tokens, but forbids raw line breaks inside string literals.

Valid JSON:

~~~json
{"message":"Dòng 1\nDòng 2"}
~~~

Invalid JSON:

~~~text
{"message":"Dòng 1
Dòng 2"}
~~~

The second form has a literal newline between the two quotes. The parser must reject it as a syntax error.

Test:

~~~java
@Test
void rejectsRawNewlineInsideJsonString() {
    String invalidJson = "{\"message\":\"Dòng 1\nDòng 2\"}";

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readTree(invalidJson)
    );
}
~~~

Do not confuse a newline inside JSON source with a newline inside the parsed value. The JSON escape `\n` is valid and decodes into a newline in the Java `String`.

## 9. Multiline Content in Java Text Blocks

Java text blocks make multiline JSON easy to read, but you must distinguish newlines belonging to JSON formatting from newlines belonging to string values.

Example of a multiline JSON document where the `message` value has an escaped newline:

~~~java
String json = """
    {
      "message": "Dòng thứ nhất\\nDòng thứ hai"
    }
    """;

Message message = mapper.readValue(json, Message.class);

assertEquals("Dòng thứ nhất\nDòng thứ hai", message.message());
~~~

Inside a Java text block, `\\n` produces the two characters backslash and `n` in the JSON text. Jackson parses that escape into a newline inside the value.

If you write a single `\n` inside the JSON string portion of a Java text block, Java emits a raw newline inside the JSON string and makes the JSON invalid.

Text blocks also strip incidental indentation according to Java rules. If a test must verify exact leading or trailing whitespace, construct the expected value explicitly and check with `assertEquals` rather than relying on source indentation.

## 10. Distinguishing LF, CRLF, and CR

Operating systems can use different line-ending conventions:

- LF: `U+000A`, commonly used on Linux/macOS.
- CRLF: `U+000D` followed by `U+000A`, commonly used on Windows.
- CR: `U+000D`, appearing in some legacy data.

In a JSON document, line endings between properties are whitespace outside strings and generally do not change parsed values.

However, if line endings appear inside string values, CR and LF are distinct code points. Do not replace CRLF with LF if the contract requires verbatim preservation.

Test reading a JSON document with CRLF outside strings:

~~~java
@Test
void parsesDocumentWithCrLfWhitespace() throws Exception {
    String json = "{\r\n  \"name\": \"An\",\r\n  \"active\": true\r\n}";

    JsonNode node = mapper.readTree(json);

    assertEquals("An", node.get("name").textValue());
    assertTrue(node.get("active").booleanValue());
}
~~~

Test a value with CRLF inside the string:

~~~java
@Test
void preservesCrLfInsideStringValue() throws Exception {
    String original = "first\r\nsecond";

    String json = mapper.writeValueAsString(original);
    String restored = mapper.readValue(json, String.class);

    assertEquals(original, restored);
    assertTrue(restored.contains("\r\n"));
}
~~~

Do not call `trim()` or globally replace newlines in the serialization pipeline if whitespace is user-entered content.

## 11. Writing JSON to UTF-8 Bytes and Reading Back

`writeValueAsString()` returns a Java `String`. It does not verify how the string is encoded when written to a file or HTTP stream.

To test UTF-8 byte representation:

~~~java
import java.nio.charset.StandardCharsets;

@Test
void writesAndReadsJsonAsUtf8Bytes() throws Exception {
    Message original = new Message("Tiếng Việt và emoji 😀");

    byte[] jsonBytes = mapper.writeValueAsBytes(original);

    String jsonText = new String(jsonBytes, StandardCharsets.UTF_8);
    assertTrue(jsonText.contains("Tiếng Việt"));

    Message restored = mapper.readValue(jsonBytes, Message.class);
    assertEquals(original, restored);
}
~~~

Jackson uses UTF-8 for `writeValueAsBytes()` on JSON mappers. When converting `String` to bytes manually, always specify the charset explicitly:

~~~java
byte[] utf8 = jsonText.getBytes(StandardCharsets.UTF_8);
String decoded = new String(utf8, StandardCharsets.UTF_8);
~~~

Avoid overloads like `getBytes()` or `new String(bytes)` without a charset, because they depend on the runtime's default charset.

When using an `OutputStream`, you can create a generator with an explicit encoding:

~~~java
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator =
         factory.createGenerator(output, JsonEncoding.UTF8)) {
    generator.writeStartObject();
    generator.writeStringField("message", "Xin chào 😀");
    generator.writeEndObject();
}
~~~

On the read side, the parser can consume UTF-8 bytes directly from an `InputStream`. You do not need to decode the entire stream into a `String` before parsing.

## 12. Literal Unicode or Escaping All Non-ASCII Characters?

By default, JSON generators can typically write many Unicode characters directly in UTF-8 output. Example:

~~~json
{"message":"Xin chào"}
~~~

Some systems want every non-ASCII character written using Unicode escapes:

~~~json
{"message":"Xin ch\u00E0o"}
~~~

Both forms parse to the same value. Escaping all non-ASCII characters can be useful for legacy consumers or environments accepting only ASCII text, though it makes output harder to read and larger.

Jackson provides a feature to escape non-ASCII characters; the exact API name depends on the release line. Older Jackson Core versions commonly use `JsonGenerator.Feature.ESCAPE_NON_ASCII`; newer versions provide the corresponding feature API in `JsonWriteFeature`.

Do not write tests requiring all non-ASCII characters to always be escaped if the contract only requires valid UTF-8 JSON. Instead, parse the output and compare values. If the contract genuinely requires ASCII-only output, test that generator policy separately.

## 13. U+2028, U+2029, and Special Unicode Characters

Unicode includes line/paragraph separator characters such as `U+2028` LINE SEPARATOR and `U+2029` PARAGRAPH SEPARATOR. These differ from LF and CR.

In JSON, they may appear as literal Unicode or escapes depending on the serializer and configuration. Java consumers can usually preserve them as characters in a `String`.

Tests should check the parsed value:

~~~java
@Test
void roundTripsUnicodeLineAndParagraphSeparators() throws Exception {
    String original = "before\u2028middle\u2029after";

    String json = mapper.writeValueAsString(original);
    String restored = mapper.readValue(json, String.class);

    assertEquals(original, restored);
}
~~~

If JSON is embedded inside JavaScript or another context with its own escaping rules, apply that context's policy at the corresponding output layer. Do not confuse JSON escaping with HTML/JavaScript escaping.

## 14. Malformed Escapes and Invalid Unicode Surrogates

Some JSON strings are syntactically invalid:

~~~text
{"value":"bad\q"}
{"value":"bad\u12G4"}
{"value":"trailing\"}
~~~

These contain invalid escape sequences or an unclosed string. Jackson must reject them rather than silently fixing the content.

Tests can verify that the parser throws an error:

~~~java
@Test
void rejectsMalformedJsonEscapes() {
    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readTree("{\"value\":\"bad\\q\"}")
    );

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readTree("{\"value\":\"bad\\u12G4\"}")
    );
}
~~~

Unicode supplementary characters are represented in UTF-16 by surrogate pairs. A high surrogate without a matching low surrogate or a lone low surrogate is not a valid Unicode scalar value.

How the parser or generator reacts to unpaired surrogates can depend on version, input source, and configuration. Do not assume they are always replaced or always rejected. At the application boundary, if data must be valid Unicode, validate surrogate pairs and define a clear policy for invalid data.

## 15. Testing Property Names with Unicode

JSON property names are also strings, so they can contain Unicode and escapes:

~~~json
{
  "thành_phố": "Đà Nẵng"
}
~~~

or:

~~~json
{
  "th\u00E0nh_ph\u1ED1": "Đà Nẵng"
}
~~~

The parser decodes field names before Jackson looks up properties. If a DTO uses `@JsonProperty`, the name must match the decoded JSON name.

~~~java
public record Location(
    @JsonProperty("thành_phố") String city
) {}
~~~

Test:

~~~java
@Test
void bindsUnicodePropertyName() throws Exception {
    String json = "{\"th\\u00E0nh_ph\\u1ED1\":\"Đà Nẵng\"}";

    Location location = mapper.readValue(json, Location.class);

    assertEquals("Đà Nẵng", location.city());
}
~~~

If property names may arrive in multiple Unicode normalization forms, decide explicitly whether to normalize field names. Jackson does not normalize property names automatically; NFC and NFD can be treated as two distinct names.

## 16. Comparing Values Without Depending on Escape Spelling

The following JSON strings can represent the same value:

~~~json
{"value":"A"}
~~~

~~~json
{"value":"\u0041"}
~~~

The second form is a valid escape spelling for the letter `A`. Both parse into the exact same Java `String`.

Contract tests should prefer:

~~~java
JsonNode node = mapper.readTree(json);
assertEquals("A", node.get("value").textValue());
~~~

Compare raw JSON text only when the byte/text format is part of the protocol, such as digital signatures over canonical JSON, intentional text snapshots, or a downstream system requiring a fixed escape spelling.

If canonical JSON is needed for signing or hashing, use a well-defined canonicalization scheme. Default `writeValueAsString()` does not guarantee that all equivalent serializations produce the exact same byte sequence.

## 17. Complete JUnit Example for Multiline and Unicode Content

A DTO test can cover Vietnamese characters, emoji, quotes, backslashes, tabs, and newlines:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class UnicodeJsonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    record Message(String text) {}

    @Test
    void roundTripsUnicodeAndMultilineText() throws Exception {
        String original =
            "Xin chào 😀\nDòng thứ hai\t\"quoted\" và path C:\\temp";

        String json = mapper.writeValueAsString(new Message(original));

        assertTrue(json.contains("\\n"));
        assertTrue(json.contains("\\t"));

        Message restored = mapper.readValue(json, Message.class);

        assertEquals(original, restored.text());
    }

    @Test
    void parsesEscapedUnicode() throws Exception {
        String json = "{\"text\":\"H\\u1ED3 Ch\\u00ED Minh\"}";

        Message restored = mapper.readValue(json, Message.class);

        assertEquals("Hồ Chí Minh", restored.text());
    }

    @Test
    void preservesUtf8WhenWritingBytes() throws Exception {
        Message original = new Message("Tiếng Việt 😀");

        byte[] bytes = mapper.writeValueAsBytes(original);
        Message restored = mapper.readValue(bytes, Message.class);

        assertEquals(original, restored);
    }
}
~~~

This test verifies round-trip values and some required escapes. It does not force the serializer to write Vietnamese characters or emoji using a specific escape spelling.

## 18. Testing Multiline Content in JSON Files and JSON Lines

A JSON document can be formatted across multiple lines using whitespace outside strings:

~~~json
{
  "name": "An",
  "message": "Dòng 1\nDòng 2"
}
~~~

Jackson parses that document as a single root value.

JSON Lines/NDJSON is a different format: each line contains an independent JSON document. Example:

~~~text
{"id":1,"message":"Dòng 1\nDòng 2"}
{"id":2,"message":"Xin chào"}
~~~

Physical newlines separate records; newlines inside strings must be escaped as `\n`. Never split a raw multiline JSON string across physical lines inside a single NDJSON record.

When testing NDJSON, read line by line and parse independently:

~~~java
@Test
void parsesEachJsonLineAsSeparateRecord() throws Exception {
    String ndjson = """
        {"id":1,"message":"Dòng 1\\nDòng 2"}
        {"id":2,"message":"Xin chào"}
        """;

    List<MessageRecord> records = new ArrayList<>();

    for (String line : ndjson.lines().toList()) {
        records.add(mapper.readValue(line, MessageRecord.class));
    }

    assertEquals(2, records.size());
    assertEquals("Dòng 1\nDòng 2", records.get(0).message());
}
~~~

This example uses Java 16+ `Stream.toList()`. On older Java versions, use an appropriate collector. If files may contain blank lines or malformed records, skipping/rejection behavior must follow the application contract.

## 19. Property-Based Testing and Boundary Data Testing

In addition to fixed examples, you can generate strings containing diverse code points to test round-tripping:

- ASCII.
- Diacritic Vietnamese characters.
- CJK.
- Emoji outside the BMP.
- Combining marks.
- Quotes and backslashes.
- Tabs, CR, LF.
- Valid escapable control characters.
- `U+2028` and `U+2029`.

Example helper testing a string:

~~~java
static void assertStringRoundTrip(ObjectMapper mapper, String value)
        throws Exception {
    String json = mapper.writeValueAsString(value);
    String restored = mapper.readValue(json, String.class);

    assertEquals(value, restored);
}
~~~

When using a property-based testing library, generate controlled strings to avoid accidentally producing unpaired surrogates when your goal is testing valid Unicode scalar values. You can generate valid code points and assemble them with `appendCodePoint`.

For invalid data, keep a separate test group for malformed escapes and invalid surrogates rather than mixing them into valid round-trip suites.

## 20. Things You Should Not Assert in Tests

Avoid assertions overly coupled to serializer presentation:

- Do not require Vietnamese characters to always be literal or always `\uXXXX` if the contract does not demand it.
- Do not require emoji to appear literally instead of surrogate escapes.
- Do not compare full JSON text when property order or escape spelling is not part of the contract.
- Do not use `String.length()` as a visible-character count.
- Do not normalize strings in expected test data if the application must preserve them verbatim.
- Do not strip CR/LF or trim whitespace when they are part of the content.
- Do not rely on the test runner machine's default charset.

Instead, parse JSON and compare Java values, or compare UTF-8 bytes when byte representation is genuinely what needs verification.

## 21. Common Mistakes

**Pre-escaping Strings before serialization.** Jackson already escapes quotes, backslashes, and control characters. Pre-escaping can cause double escaping.

**Confusing `\n` in JSON with a newline inside a value.** JSON source contains backslash + `n`; the parsed Java `String` contains a line feed.

**Putting raw newlines into JSON strings.** That is invalid JSON; the serializer automatically escapes newlines inside values.

**Using `String.length()` to count Unicode characters.** An emoji can take two UTF-16 code units while being one code point.

**Assuming Jackson automatically normalizes Unicode.** NFC and NFD remain distinct unless the application explicitly normalizes.

**Comparing raw JSON when only value comparison is needed.** Literal Unicode and `\uXXXX` parse into the same `String`.

**Using the default charset.** Reading/writing files or network streams should specify UTF-8 explicitly.

**Globally trimming or converting CRLF to LF.** This can alter multiline content submitted by users.

**Ignoring malformed escapes.** Invalid escape syntax must be rejected; never silently repair untrusted data.

**Expecting identical escape output across every version.** Generator configuration can change text representation; test the contract that actually matters.

## 22. Key Takeaways

- Test Java `String` values, JSON escape representations, and UTF-8 byte representations separately.
- JSON strings must escape quotes, backslashes, and control characters; raw newlines must not appear inside string literals.
- Jackson escapes on serialization and decodes escapes on deserialization; do not manually escape before calling the mapper.
- Emoji outside the BMP occupy two UTF-16 code units in Java but one Unicode code point.
- NFC and NFD forms may look alike yet are two different strings; Jackson does not normalize automatically.
- Multiline content in JSON is represented with escapes such as `\n`; Java text blocks must preserve backslashes for JSON inputs.
- LF, CRLF, and CR can differ inside string values; do not trim or convert them if the contract requires preservation.
- Use UTF-8 explicitly when reading/writing bytes; do not depend on the default charset.
- Compare parsed values instead of raw JSON text, unless a textual/canonical form is part of the contract.
- Test Unicode literals, `\uXXXX`, supplementary characters, control characters, malformed escapes, and multiline content.
