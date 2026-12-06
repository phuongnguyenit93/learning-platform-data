# Copying Tokens or a Structure from Parser to Generator

Jackson Core allows transferring data directly from `JsonParser` to `JsonGenerator`. Instead of reading an entire JSON document into a Java object or `JsonNode`, the application can pull tokens from a source and write corresponding tokens to a destination.

The two most important methods are:

- `JsonGenerator.copyCurrentEvent(parser)`: copies only the exact token the parser is currently positioned at.
- `JsonGenerator.copyCurrentStructure(parser)`: copies the current token along with its entire child structure if that token opens an object or array.

This approach fits forwarding JSON between sources, extracting a data subtree, skipping unneeded fields, or transforming a few values in a large document. The crucial part is understanding which token the parser is on, how the copy method advances the parser, and what structural state the generator is in.

## 1. Parser and Generator Handle Opposite Directions

In Jackson Core:

- `JsonParser` reads JSON from a source such as a String, file, byte array, or InputStream.
- `JsonGenerator` writes JSON to a destination such as an OutputStream, Writer, or another character sink.
- `JsonFactory` creates parsers and generators.

Basic copy flow:

```text
JSON source
    |
    v
JsonParser
    |
    | current token / current structure
    v
JsonGenerator
    |
    v
JSON destination
```

The parser and generator operate independently. The parser knows which token it is reading; the generator knows whether it is writing at the root, inside an object, or inside an array. When copying, the application must keep reads and writes aligned so that a valid JSON document is produced.

Example creating a parser and generator:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream);
     JsonGenerator generator = factory.createGenerator(outputStream)) {
    // Read from parser and write to generator
}
```

Closing the parser and generator with try-with-resources releases resources. The generator normally flushes on close; if data must be pushed to the destination before closing, call `flush()` after finishing writes.

## 2. Copying a Single Token with copyCurrentEvent()

`copyCurrentEvent(parser)` writes the parser's current token to the generator. This method does not advance the parser to the next token. The application remains responsible for calling `nextToken()` to move forward.

Example copying every token of a document:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream);
     JsonGenerator generator = factory.createGenerator(outputStream)) {

    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        generator.copyCurrentEvent(parser);
    }
}
```

If the source is:

```json
{
  "id": 42,
  "name": "An",
  "active": true
}
```

then the generator writes a JSON document with the same structure and values:

```json
{"id":42,"name":"An","active":true}
```

The output may differ in whitespace or formatting because the generator handles formatting. The JSON content remains equivalent in structure and values.

### 2.1. copyCurrentEvent does not copy child tokens automatically

Suppose the parser is at `START_OBJECT`. Calling:

```java
generator.copyCurrentEvent(parser);
```

writes only the `START_OBJECT` token. It does not traverse fields and values inside the object. The application must continue reading and copying each token, including `END_OBJECT`.

Similarly:

- Copying `START_ARRAY` does not copy the elements.
- Copying `FIELD_NAME` writes only the field name, not its value.
- Copying `VALUE_STRING`, `VALUE_NUMBER_INT`, `VALUE_TRUE`, or `VALUE_NULL` writes the corresponding scalar value.

Therefore, `copyCurrentEvent()` fits cases where you want token-by-token control or need to transform part of the data. If you want to copy an entire nested branch verbatim, `copyCurrentStructure()` is usually cleaner.

## 3. Copying an Entire Structure with copyCurrentStructure()

`copyCurrentStructure(parser)` copies the current token and all nested contents if the current token starts an object or array. It recursively handles fields, values, and nested structures.

Example:

```java
JsonToken first = parser.nextToken();

if (first != null) {
    generator.copyCurrentStructure(parser);
}
```

If the parser is at `START_OBJECT`, the generator receives the entire object, including all nested objects/arrays and their matching closing tokens. If the parser is at a scalar token, only that scalar value is copied.

Example source:

```json
{
  "user": {
    "id": 42,
    "roles": ["ADMIN", "USER"]
  }
}
```

When the parser stands at the root's `START_OBJECT`, `copyCurrentStructure(parser)` writes the entire JSON tree to the generator.

### 3.1. Parser position after copying

This is an important detail when combining with a read loop:

- If the current token is a scalar, the parser remains on that scalar token.
- If the current token is `START_OBJECT` or `START_ARRAY`, the parser advances to the corresponding closing token (`END_OBJECT` or `END_ARRAY`) after the entire structure has been copied.
- If the current token is `FIELD_NAME`, the method handles both the field name and its value; the parser advances to the value, and if the value is a container, finishes on that container's closing token.

Because the parser has already moved past the child structure, do not call `nextToken()` for individual tokens inside the copied structure. Only call `nextToken()` to move to whatever follows that structure.

Example copying each root value when the source contains multiple root values:

```java
JsonToken token;

while ((token = parser.nextToken()) != null) {
    generator.copyCurrentStructure(parser);
}
```

This pattern can be useful for streams containing consecutive JSON values, if the source format and parser configuration permit multiple root values. For a standard single JSON document, there is only one root value.

## 4. Copying a Nested Object or Array

You can use `copyCurrentStructure()` to copy a specific branch inside an outer object.

For example, keeping only the `payload` field:

```json
{
  "requestId": "req-123",
  "debug": {
    "trace": "abc"
  },
  "payload": {
    "user": {
      "id": 42,
      "name": "An"
    },
    "roles": ["ADMIN", "USER"]
  }
}
```

Read the outer object, write the field name to keep, and then copy that field's entire value:

```java
try (JsonParser parser = factory.createParser(inputStream);
     JsonGenerator generator = factory.createGenerator(outputStream)) {

    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected a JSON object");
    }

    generator.writeStartObject();

    while (parser.nextToken() == JsonToken.FIELD_NAME) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("payload".equals(fieldName)) {
            generator.writeFieldName(fieldName);
            generator.copyCurrentStructure(parser);
        } else {
            parser.skipChildren();
        }
    }

    if (parser.currentToken() != JsonToken.END_OBJECT) {
        throw new IllegalArgumentException("Incomplete JSON object");
    }

    generator.writeEndObject();
}
```

The output retains only:

```json
{
  "payload": {
    "user": {
      "id": 42,
      "name": "An"
    },
    "roles": ["ADMIN", "USER"]
  }
}
```

In this example:

1. The parser reads up to the field name.
2. If it is `payload`, the generator writes the field name and copies the entire value structure.
3. If it is not `payload`, the parser skips the value; `skipChildren()` handles nested objects/arrays.
4. Once fields are exhausted, the generator closes the outer object.

For scalar values, `skipChildren()` is a no-op; the parser stands on the scalar and the loop calls `nextToken()` to advance.

## 5. Distinguishing copyCurrentEvent, copyCurrentStructure, and skipChildren

These three methods have distinct roles:

| Method | Effect on generator | Effect on parser |
|---|---|---|
| `copyCurrentEvent(parser)` | Writes the single current token | Does not move the parser |
| `copyCurrentStructure(parser)` | Writes the current token and its entire child value/container | Advances through the copied structure; for containers, stops on the matching closing token |
| `skipChildren()` | Writes nothing | Skips the child contents of the current object/array |

For example:

- Want to copy token by token with full control: use `copyCurrentEvent()`.
- Want to copy an entire nested object/array: use `copyCurrentStructure()`.
- Want to drop a branch from the output: use `skipChildren()` when the parser is at the start of the container to discard.

Do not confuse `skipChildren()` with copying. This method only advances the parser; it emits no data into the generator.

## 6. Copying and Renaming a Field

You can rename a field while keeping its value structure intact. Read the field name from the parser, write the new name to the generator, and copy the value:

```java
if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw new IllegalArgumentException("Expected object");
}

generator.writeStartObject();

while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String sourceName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    String targetName = "full_name".equals(sourceName)
        ? "display_name"
        : sourceName;

    generator.writeFieldName(targetName);
    generator.copyCurrentStructure(parser);
}

generator.writeEndObject();
```

Source:

```json
{
  "id": 42,
  "full_name": "An"
}
```

Output:

```json
{
  "id": 42,
  "display_name": "An"
}
```

The structure of the value is preserved whether the value is a scalar, object, or array. When renaming fields, ensure the target name does not unintentionally create duplicate keys. Some JSON parsers allow reading duplicate keys, yet many systems handle them inconsistently; it is best to define a policy for duplicate fields.

## 7. Copying Tokens and Transforming a Value

If only one value needs to change, you can use `copyCurrentEvent()` for the remaining tokens and write the transformed value via the generator.

Example uppercasing the value of the `name` field:

```java
while ((token = parser.nextToken()) != null) {
    if (token == JsonToken.VALUE_STRING
            && "name".equals(parser.currentName())) {
        generator.writeString(
            parser.getText().toUpperCase(Locale.ROOT)
        );
    } else {
        generator.copyCurrentEvent(parser);
    }
}
```

Source:

```json
{
  "name": "An",
  "city": "Hanoi"
}
```

Output:

```json
{
  "name": "AN",
  "city": "Hanoi"
}
```

This example illustrates combining both mechanisms: the token to change is read and written manually; other tokens are copied directly.

If the JSON has multiple nested objects containing a field named `name`, the condition above will transform all fields with that name. If only a specific path should change, check the parsing context/path before writing.

### 7.1. Changing a value type requires writing the proper token

Example converting an integer field into a string:

```java
if (token == JsonToken.VALUE_NUMBER_INT
        && "code".equals(parser.currentName())) {
    generator.writeString(parser.getText());
} else {
    generator.copyCurrentEvent(parser);
}
```

Input:

```json
{"code": 123}
```

Output:

```json
{"code": "123"}
```

This changes the JSON type of the field. Perform this only when the target contract requires a string. When preserving numeric types and precision, use appropriate numeric APIs rather than reading every number through `double`.

## 8. Writing Structure Manually with Generator for Deep Filtering

When filtering fields across multiple nesting levels, you can traverse tokens manually and write the corresponding structural tokens. For example, keeping only `id` and `name` inside each object of the `users` array:

```java
if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw new IllegalArgumentException("Expected root object");
}

generator.writeStartObject();

while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("users".equals(fieldName)
            && valueToken == JsonToken.START_ARRAY) {
        generator.writeArrayFieldStart("users");

        while (parser.nextToken() == JsonToken.START_OBJECT) {
            generator.writeStartObject();

            while (parser.nextToken() == JsonToken.FIELD_NAME) {
                String userField = parser.currentName();
                JsonToken userValue = parser.nextToken();

                if ("id".equals(userField) || "name".equals(userField)) {
                    generator.writeFieldName(userField);
                    generator.copyCurrentStructure(parser);
                } else {
                    parser.skipChildren();
                }
            }

            generator.writeEndObject();
        }

        if (parser.currentToken() != JsonToken.END_ARRAY) {
            throw new IllegalArgumentException("Invalid users array");
        }

        generator.writeEndArray();
    } else {
        parser.skipChildren();
    }
}

generator.writeEndObject();
```

The pattern above illustrates manually managing object/array pairs at the levels being filtered. For more complex structures, split the logic into helper methods per object or array so parser state and generator context stay easy to track.

When parser and generator walk a structure together, every `writeStartObject()` must have a `writeEndObject()`, and every `writeStartArray()` must have a `writeEndArray()`. Every field inside an object needs a valid value. Omitting a closing token or writing a value in the wrong context will cause the generator to error or emit invalid JSON.

## 9. Generator Context and Output Structure

The generator maintains its current write state. You can inspect it with:

```java
JsonStreamContext context = generator.getOutputContext();

System.out.println("in object: " + context.inObject());
System.out.println("in array: " + context.inArray());
System.out.println("current name: " + context.getCurrentName());
```

Key rules to remember:

- Inside an object, after `writeStartObject()`, a field name must be written before a value.
- Inside an array, values can be written directly without field names.
- After `writeFieldName()`, write exactly one value.
- After `writeStartArray()`, write elements and close with `writeEndArray()`.
- After `writeStartObject()`, write fields and close with `writeEndObject()`.

`copyCurrentEvent()` and `copyCurrentStructure()` write tokens against the generator's context. If the generator is in the wrong context, copying can fail because the token is invalid at that position.

For instance, you cannot write `FIELD_NAME` directly at the root without opening an object first. Likewise, you cannot write `END_ARRAY` without an open array.

## 10. Copying Multiple Root Values and NDJSON

A standard JSON document has a single root value: object, array, or scalar. However, transport formats such as NDJSON (Newline Delimited JSON) contain multiple distinct JSON documents, one per line.

Example:

```text
{"id":1,"name":"An"}
{"id":2,"name":"Bình"}
{"id":3,"name":"Chi"}
```

You can read each root value and copy its corresponding structure:

```java
JsonToken token;

while ((token = parser.nextToken()) != null) {
    generator.copyCurrentStructure(parser);
    generator.writeRaw('\n');
}
```

This snippet must be used with an NDJSON output format and an appropriate generator configuration. `writeRaw('\n')` writes a raw newline between JSON documents; it is not a JSON token. Do not use this pattern if the output must be a standard JSON array.

To collect multiple root values into a single JSON array, open the array before the loop, copy each structure, and then close the array:

```java
generator.writeStartArray();

while (parser.nextToken() != null) {
    generator.copyCurrentStructure(parser);
}

generator.writeEndArray();
```

When the source is a single JSON document with a root object, the pattern above produces a one-element array containing that object. Only use it when that schema transformation is intended.

## 11. Copying Is Not Byte-for-Byte Identical Copying

Parser and generator operate at the JSON token structure level. Therefore, copying does not guarantee output bytes identical to input bytes.

Differences that may appear:

- Whitespace and line breaks may change.
- A pretty printer may reformat objects/arrays.
- String escaping may be written differently while still representing the same value.
- Number representation may be normalized according to the parser/generator and numeric type read.
- Output encoding may differ from source encoding if the generator uses a differently configured Writer/OutputStream.

For example, the following JSON documents are equivalent in value:

```json
{"amount":1.0}
```

```json
{
  "amount": 1.0
}
```

The generator may change whitespace without altering the data. When digital signatures, hashes, or exact payload bytes must be preserved, do not parse and re-generate; preserve the original bytes or use a canonicalization mechanism explicitly defined for signing.

### 11.1. Duplicate fields and field ordering

Copying tokens in the order emitted by the parser preserves field order and may preserve repeated field names. However, JSON objects are typically treated as key/value maps and many libraries select one value when duplicate keys occur. Do not rely on duplicate keys as a data mechanism.

If duplicate fields need to be detected, track field names inside each object using a `Set` during manual traversal, then reject or handle them according to an explicit policy.

## 12. Error Handling and Resource Lifecycle

A copy operation can fail because:

- Source JSON has syntax errors.
- The parser is not positioned on a valid token.
- The generator is in a context that disallows the token.
- InputStream/OutputStream encounters an I/O error.
- The application omits a closing token or field value.
- Data exceeds parser/generator resource limits.

Example method copying a JSON stream:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

private static void copy(
        JsonFactory factory,
        InputStream inputStream,
        OutputStream outputStream) throws IOException {

    try (JsonParser parser = factory.createParser(inputStream);
         JsonGenerator generator = factory.createGenerator(outputStream)) {

        while (parser.nextToken() != null) {
            generator.copyCurrentEvent(parser);
        }

        generator.flush();
    }
}
```

`JsonProcessingException` is the specialized exception type for JSON processing. If callers need to distinguish it from pure I/O errors, they can catch `JsonProcessingException` before `IOException`; if no distinction is needed, declaring `throws IOException` as shown above suffices for Jackson 2.x.

When parser and generator are created in try-with-resources, both are closed even if copying throws an exception. Do not close source or destination streams prematurely while the generator is still writing data.

## 13. When to Use Each Approach?

| Need | Approach |
|---|---|
| Forward entire JSON unchanged | `copyCurrentEvent()` in a token loop or `copyCurrentStructure()` at the root |
| Copy a nested object/array | `copyCurrentStructure()` |
| Keep only selected fields | Traverse `FIELD_NAME`, copy chosen values, `skipChildren()` on dropped branches |
| Rename a field | Write new field name then `copyCurrentStructure()` for the value |
| Transform a few scalar values | Write transformed token, copy remaining tokens |
| Deep inspection or major schema transformation | Traverse manually and write structure via generator |
| Preserve exact bytes | Keep source bytes; do not parse/re-generate |

If the goal is simply forwarding a JSON document, `copyCurrentStructure()` is usually concise. When filtering or transforming individual tokens, `copyCurrentEvent()` and manual write methods offer finer control.

## 14. Key Takeaways

- `JsonParser` reads tokens; `JsonGenerator` writes tokens.
- `copyCurrentEvent(parser)` copies only the current token and does not advance the parser.
- `copyCurrentStructure(parser)` copies an entire object/array from the current position; for containers, the parser finishes on the matching closing token.
- `skipChildren()` only skips the branch in the parser; it writes nothing to the generator.
- When filtering or renaming fields, write the field name first and then copy the value with `copyCurrentStructure()`.
- Every written token must match the generator context; close all objects and arrays properly.
- Token-level copying does not preserve original bytes, whitespace, or exact escaping.
- Use parser/generator inside try-with-resources and do not close resources before copying completes.
