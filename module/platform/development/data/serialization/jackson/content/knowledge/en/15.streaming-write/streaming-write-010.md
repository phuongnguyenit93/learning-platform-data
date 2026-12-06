# Assessing Risks of Writing Raw Content Without Structural Validation

Jackson Core provides raw-content writing methods such as `JsonGenerator.writeRaw(...)` and `writeRawValue(...)`. They allow injecting a character snippet into the output without going through the full typed token-generation pipeline such as `writeString`, `writeNumber`, `writeStartObject`, or `writeFieldName`.

Raw APIs can be useful when an application needs to write a JSON snippet already produced and controlled elsewhere. However, the generator does not parse the raw snippet to verify that it is a valid JSON value, does not escape data like `writeString(...)`, and cannot guarantee the final structure matches the contract. If the raw snippet contains untrusted data, bugs can lead to malformed JSON or injected fields/values outside expectations.

The key principle is: **data must be written using typed APIs; JSON syntax should be written using raw APIs only when the application fully controls and validates that content.**

## 1. How a Normal Generator Protects JSON Structure

`JsonGenerator` writes JSON in token order. When using typed APIs, the generator knows the current context and which token types are permitted next.

```java
try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.writeStartObject();
    gen.writeStringField("name", userName);
    gen.writeNumberField("age", age);
    gen.writeBooleanField("active", true);
    gen.writeEndObject();
}
```

Jackson takes responsibility for:

- Writing `{`, `}`, `[`, `]` matching container open/close calls.
- Inserting commas and colons in the right positions.
- Enforcing field name and value ordering inside objects.
- Escaping double quotes, backslashes, and control characters inside strings.
- Writing the proper token types for strings, numbers, booleans, and null.

For instance, if `userName` contains double quotes or newlines, `writeStringField(...)` still produces a valid JSON string. The application does not have to concatenate quotes or write escape sequences manually.

## 2. Distinguishing writeRaw and writeRawValue

These two APIs have similar names yet different semantics.

### 2.1. writeRaw: writing characters directly

`writeRaw(...)` writes the content verbatim as passed. It does not add quotes, does not escape strings, does not insert JSON delimiters, and does not treat the content as a normal value in the generator's state.

```java
gen.writeRaw("{\"name\":\"An\"}");
```

This call writes that exact character snippet into the output. The generator does not parse the written object to update field/array state inside that snippet. If you mix `writeRaw(...)` with structured write calls, the generator's internal state can drift out of sync with the actual characters written.

Risk example:

```java
gen.writeStartObject();
gen.writeRaw("\"name\":\"An\"");
gen.writeNumberField("age", 20);
gen.writeEndObject();
```

After `writeStartObject()`, the generator still thinks the object has received no fields because `writeRaw(...)` did not signal that a field/value was written. When `writeNumberField(...)` inserts separators based on that state, the output can become invalid JSON—for example, missing a comma between two fields.

Do not use `writeRaw(...)` to replace `writeFieldName`, `writeString`, `writeNumber`, or other typed methods inside an object/array managed by the generator.

### 2.2. writeRawValue: writing a raw value

`writeRawValue(...)` is designed to write a text snippet as a JSON value at the current value position. The generator still manages the outer context: inserting needed commas or separators and updating its state to reflect that a value was written.

```java
gen.writeStartObject();
gen.writeFieldName("payload");
gen.writeRawValue("{\"code\":200,\"ok\":true}");
gen.writeEndObject();
```

The result looks like:

```json
{"payload":{"code":200,"ok":true}}
```

Crucial point: the generator treats the entire raw string as a single value per the method's contract, yet it does not parse that string to verify it actually contains exactly one valid JSON value. Responsibility for guaranteeing valid content belongs to the caller.

### 2.3. Quick comparison

| API | Handles generator context/separators | Escapes strings automatically | Validates raw snippet syntax |
|---|---|---|---|
| `writeString(value)` | Yes | Yes | Not needed; value is written as a string token |
| `writeFieldName(name)` | Yes | Yes for field name | Not needed; generator writes field name |
| `writeRaw(text)` | Not treated as a JSON value | No | No |
| `writeRawValue(text)` | Yes, as a value | No | No |

For ordinary data, use typed APIs. `writeRawValue` is preferable to `writeRaw` when placing a controlled JSON value into a value position. Even so, `writeRawValue` still does not validate the structure of that snippet.

## 3. Risk of Writing Invalid JSON

Because raw content is not parsed, a tiny flaw in the string can render the entire document unreadable.

Example:

```java
String raw = "{\"code\":200,\"message\":\"OK\""; // Missing }

gen.writeStartObject();
gen.writeFieldName("result");
gen.writeRawValue(raw);
gen.writeEndObject();
```

The generator does not supply the missing `}`. The final output may look close to JSON, yet parsers will throw an error when reading it.

Common raw pitfalls include:

- Missing or extra `{`, `}`, `[`, `]`.
- Missing double quotes around field names or string values.
- Trailing commas at the end of an object/array.
- Unescaped double quotes or backslashes inside strings.
- Writing an object fragment where a scalar is expected, or vice versa.
- Introducing multiple root values where the contract expects exactly one value.
- Concatenating fragments in an order that places fields/values in invalid positions.

A document might fail only on a rare data branch, making bugs hard to reproduce. Therefore, never treat a generator finishing without throwing an exception as proof that raw JSON is valid.

## 4. Structural Injection and JSON Injection Risks

More dangerous than syntax errors, a raw snippet can produce valid JSON that alters the structure the application intended to write.

Suppose the application wants to write a `metadata` field sourced externally:

```java
String externalFragment = "null,\"isAdmin\":true";

gen.writeStartObject();
gen.writeStringField("message", "profile updated");
gen.writeFieldName("metadata");
gen.writeRawValue(externalFragment);
gen.writeEndObject();
```

The output can become:

```json
{
  "message": "profile updated",
  "metadata": null,
  "isAdmin": true
}
```

The application intended to write one value for `metadata`, yet the raw string injected an `isAdmin` field into the parent object. Because the raw snippet is controlled by an external source, this is a form of structural injection.

If a consumer uses the injected field to decide permissions, status, or business logic, the impact can be far worse than a parse error. Never allow users, request parameters, uploaded files, or partner data to arbitrarily control snippets passed to `writeRaw(...)` or `writeRawValue(...)`.

### 4.1. Writing strings from external sources with typed APIs

If the content is just text, write it as a string:

```java
String externalText = request.getParameter("comment");

gen.writeStartObject();
gen.writeStringField("comment", externalText);
gen.writeEndObject();
```

Even if `externalText` contains characters like `"`, `{`, `}`, `,`, or newlines, Jackson escapes them inside the string. They cannot become new JSON fields or tokens.

### 4.2. Writing objects from deserialized data

If an external source sends JSON and the application wants to include that object in the output, parse it into a `JsonNode` or DTO and write it through Databind:

```java
JsonNode metadata = mapper.readTree(externalJson);

gen.writeStartObject();
gen.writeFieldName("metadata");
gen.writeTree(metadata);
gen.writeEndObject();
```

`writeTree(...)` writes the node structure through the codec, so the generator manages the value structure as part of the output. If the contract requires a specific type, deserializing into a DTO and using `writeObject(...)` also constrains the allowed type and properties.

## 5. Risk of Bypassing Escaping

Typed methods escape strings automatically. Raw methods do not.

For example, input string:

```text
He said: "Hello"
Next line
```

Written with a typed API:

```java
gen.writeStringField("message", message);
```

Jackson produces a valid JSON string, escaping double quotes and newline characters. If manually constructing JSON with raw:

```java
gen.writeRawValue("\"" + message + "\"");
```

strings containing double quotes or newlines can break the JSON or escape out of the string context. Hand-rolled escaping via replace also easily misses backslashes, control characters, or Unicode edge cases.

When a JSON string token is actually needed, use `writeString(...)`. Never manually wrap Java values in quotes.

## 6. Writing Field Names via Raw Also Carries Risk

JSON field names are also strings and require escaping. Use:

```java
gen.writeFieldName(fieldName);
gen.writeString(value);
```

Do not concatenate field names into a raw fragment:

```java
// Unsafe: fieldName may contain double quotes or structural characters.
gen.writeRaw("\"" + fieldName + "\":\"" + value + "\"");
```

If `fieldName` or `value` comes from external data, the concatenated string can corrupt the structure. `writeFieldName` and `writeString` handle escaping in the right positions.

## 7. Distinguishing Syntax, Schema, and Business Rule Validation

Even when a raw fragment parses as valid JSON, that does not guarantee it conforms to the application contract.

There are three distinct validation layers:

1. **JSON syntax:** does the fragment conform to JSON grammar and contain exactly one root value?
2. **Schema/shape:** is the root the right object/array type, are required fields present, are field types accurate, and are there unexpected or duplicate fields?
3. **Business and security rules:** are values within allowed ranges, is the sender authorized to supply that field, and is the content safe to expose to consumers?

For example, `{"isAdmin":true}` is syntactically valid JSON. However, if a user payload is not allowed to grant administrative privileges, the application must strip or reject that field at the DTO/schema/authorization layer. A parser checks only JSON structure, not business permissions.

## 8. Validating a Raw Fragment Before Writing

If the application must accept a JSON fragment produced elsewhere, at minimum parse it before use. The following example checks for exactly one root value and enables duplicate field-name detection:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadFeature;

static void validateSingleJsonValue(String raw) throws IOException {
    JsonFactory validationFactory = JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

    try (JsonParser parser = validationFactory.createParser(raw)) {
        JsonToken first = parser.nextToken();
        if (first == null) {
            throw new IOException("JSON fragment is empty");
        }

        // Consume the entire structure of the first root value.
        parser.skipChildren();

        // If any token remains, the fragment has extra root values or trailing content.
        if (parser.nextToken() != null) {
            throw new IOException("Expected exactly one JSON root value");
        }
    }
}
```

The parser throws an error if the JSON is truncated, syntactically invalid, or contains duplicate fields in an object when strict duplicate detection is enabled. After consuming the first root value, the subsequent `nextToken()` call detects trailing content or a second root value.

This checks only syntax and duplicate fields. It does not confirm that the fragment matches a schema or is permitted by business rules. If an object root is required, verify the first token is `START_OBJECT`; if an array is required, require `START_ARRAY`. For complex contracts, use a JSON Schema validator or deserialize into a strongly typed DTO.

After validating, if you still write raw to preserve the lexical representation, ensure the exact validated string is the exact string written, with no concatenation or modification in between:

```java
validateSingleJsonValue(rawFragment);

gen.writeStartObject();
gen.writeFieldName("payload");
gen.writeRawValue(rawFragment);
gen.writeEndObject();
```

If preserving exact number formatting, escapes, or whitespace of the fragment is unnecessary, a more controllable choice is parsing into a `JsonNode` and using `writeTree(...)`. Then the generator regenerates the structure from the node rather than trusting the source string verbatim.

## 9. Strict Duplicate Detection Does Not Replace Raw Validation

Jackson provides mechanisms to detect duplicate field names when parsing, and generators also support checking duplicate fields written through their field-name APIs under supported configurations.

However, content passed to `writeRaw(...)` or `writeRawValue(...)` is not parsed by the generator into field tokens. Therefore, you cannot rely on the generator's duplicate detection to catch two identically named fields inside a raw object.

Example fragment:

```json
{"role":"user","role":"admin"}
```

This content has duplicate member names. Parsers and consumers can handle this differently—for example, keeping the first value, keeping the last, or throwing an error. If the fragment comes from an external source, enable `StreamReadFeature.STRICT_DUPLICATE_DETECTION` on the validating parser to catch this case.

In API contracts, reject duplicate fields rather than relying on inconsistent behavior across consumers.

## 10. Raw Output Can Break Pretty Printing and Framing

A pretty printer can format only structures the generator knows about. Raw content is inserted verbatim, so whitespace, line breaks, and indentation inside the fragment are not necessarily normalized.

Similarly, a generator manages a standard JSON document by its root value. If a raw fragment contains multiple root values or injects tokens outside the expected structure, the output may cease to be a single JSON document.

For instance, a raw fragment might contain a valid object or two consecutive root values:

```text
{"id":1}{"id":2}
```

Each object individually parses, yet the concatenated text is not a single JSON document under standard contracts. If a system requires multiple records, place them in an array or use explicit framing such as JSON Lines/JSON Text Sequence.

## 11. Safer Alternatives to Raw Output

| Need | Preferred API | Reason |
|---|---|---|
| Write user-supplied text | `writeString` / `writeStringField` | Automatically quotes and escapes strings |
| Write numbers, booleans, null | `writeNumber`, `writeBoolean`, `writeNull` | Preserves JSON type and generator state |
| Write dynamic property names | `writeFieldName` | Escapes field name and updates context |
| Write a Java object | `writeObject` with suitable codec | Databind applies serializers and annotations |
| Write a JSON tree | `writeTree` with suitable codec | Generator receives node structure rather than raw text |
| Receive external JSON and re-emit | Parse, validate schema, then `writeTree`/`writeObject` | Controls shape and allowed data |
| Preserve trusted byte/lexical JSON | Validate thoroughly before considering `writeRawValue` | Preserves exact content while keeping a validation boundary |

For APIs with stable DTOs, deserializing into a DTO and re-serializing is usually clearer than preserving raw fragments. DTOs constrain accepted and emitted fields to the contract.

## 12. When Might Raw APIs Be Appropriate?

Raw APIs are not always wrong. Situations where they may be considered include:

- The application stitches together static JSON literals written in source code and covered by tests.
- A component already produced a complete JSON value from a trusted origin and validated it beforehand.
- Textual representation of a JSON value must be preserved for compatibility or signature/hash reasons, after defining clear canonicalization and validation rules.
- A specialized integration requires injecting a raw snippet into output while fully controlling framing, encoding, structure, and trust boundaries.

Even in those cases, limit the scope of raw fragments, document their contract, and avoid mixing `writeRaw(...)` with structured token calls in ways that desynchronize generator state.

Do not use raw APIs merely to save a few lines of code or assume they are always faster. Parsing/validating has a cost, yet structural bugs, injection, and maintenance difficulty can be far costlier. If performance is the reason, measure with representative benchmarks before choosing an implementation.

## 13. Combined Example: Writing External Data Safely

Suppose a request has a text `comment` field and a `metadataJson` field containing JSON sent by a partner system. `comment` must always be written as a string; metadata must be parsed and checked before inclusion in the output.

```java
public void writePartnerEvent(
        String comment,
        String metadataJson,
        ObjectMapper mapper,
        OutputStream output
) throws IOException {
    // Parse into a tree to verify syntax before writing.
    JsonNode metadata = mapper.reader()
            .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .readTree(metadataJson);

    if (metadata == null || !metadata.isObject()) {
        throw new IOException("metadata must be a JSON object");
    }

    // Additional schema/allowlist validation for metadata fields can be applied here.
    try (JsonGenerator gen = mapper.createGenerator(output)) {
        gen.writeStartObject();
        gen.writeStringField("comment", comment);

        gen.writeFieldName("metadata");
        gen.writeTree(metadata);

        gen.writeEndObject();
    }
}
```

This example uses `FAIL_ON_TRAILING_TOKENS` to reject trailing tokens after the root value and verifies that metadata is an object. To detect duplicate fields in metadata, use a `JsonFactory` with `StreamReadFeature.STRICT_DUPLICATE_DETECTION` for the parser reading the fragment. To restrict fields, types, or permissions to supply data, add application-level schema/allowlist checks.

The key point is that `comment` is always written with `writeStringField`, while `metadataJson` is parsed into a tree and written back with `writeTree`. External data cannot dictate field positions or alter the parent object's structure.

## 14. Pre-Use Checklist for Raw APIs

Before calling `writeRaw` or `writeRawValue`, determine:

1. Does the content come from a code-controlled literal or from a request/file/external system?
2. Is the content a complete JSON value, a partial structure, or just text?
3. Does the method update the generator state as expected?
4. Are strings and field names properly escaped?
5. Does the fragment have exactly one root value of the expected root type?
6. Are there duplicate field names or out-of-schema fields?
7. Can the fragment be parsed and schema-validated before writing?
8. Can typed APIs, `writeObject`, or `writeTree` be used instead?
9. If preserving raw text, is the exact validated string guaranteed to be the exact string written?
10. Is the output re-checked and published only after writing succeeds?

If questions about origin, structure, and validation cannot be answered, do not pass that data into raw output.

## 15. Key Takeaways

`writeRaw(...)` writes characters directly without managing them as a JSON token/value in the generator's state. `writeRawValue(...)` places content into a value position and updates outer context, yet does not parse or verify that the content is exactly one valid JSON value. Both bypass escaping and structural checks on the raw snippet.

Risks include malformed JSON, desynchronized generator state, duplicate fields, schema bypass, and JSON structural injection when untrusted data is allowed to introduce tokens or fields. Prefer `writeString`, `writeFieldName`, `writeNumber`, `writeObject`, and `writeTree`. When raw output is unavoidable, parse the full fragment, verify a single root value, detect duplicate fields, enforce schema/allowlists, and write only the exact validated string. The generator not throwing an exception does not prove raw output is safe or contract-compliant.
