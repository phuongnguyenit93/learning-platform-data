# Writing Objects, Arrays, Field Names, and Values with Proper Structure

Jackson Core provides `JsonGenerator` for streaming JSON output. Instead of building an entire object tree and serializing it, the application emits tokens one by one—such as start object, field name, value, start array, and end structure. This approach fits large payloads, sequential data exports, or situations where the application already knows the output structure and does not need to keep the entire JSON document in memory.

To write JSON correctly, distinguish three operations: **opening/closing structures**, **writing field names**, and **writing values**. Field names only appear inside objects; values can be scalars, objects, or arrays. `JsonGenerator` tracks the current context and checks token order, helping avoid many syntax errors when constructing JSON manually.

## 1. What structures make up JSON?

JSON has two container types:

- **Object** uses field name and value pairs, enclosed in `{` and `}`.
- **Array** holds an ordered sequence of values, enclosed in `[` and `]`.

A JSON value can be a string, number, boolean, null, object, or array. An object consists of field/value pairs; an array consists of values. Field names in a JSON object are always strings.

Example:

```json
{
  "id": 101,
  "name": "An",
  "active": true,
  "address": {
    "city": "Ho Chi Minh City",
    "country": "Vietnam"
  },
  "roles": ["STUDENT", "AUTHOR"],
  "manager": null
}
```

To produce this document with the streaming API, the application must:

1. Open the root object.
2. Write the field name `id`, then write the number `101`.
3. Write the field name `name`, then write the string `An`.
4. Write the remaining scalar fields.
5. When reaching `address`, open a nested object, write the fields inside it, and then close the nested object.
6. When reaching `roles`, open an array, write each element, and then close the array.
7. Write `manager` with a null value.
8. Close the root object.

## 2. Creating a JsonGenerator

`JsonGenerator` belongs to Jackson Core (`com.fasterxml.jackson.core`). You can create a generator from `JsonFactory` or from `ObjectMapper`.

Example using `JsonFactory` and writing to a byte stream:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

JsonFactory factory = new JsonFactory();

try (OutputStream output = Files.newOutputStream(Path.of("result.json"));
     JsonGenerator generator = factory.createGenerator(output)) {
    // Write JSON tokens here.
}
```

Example using `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

try (OutputStream output = Files.newOutputStream(Path.of("result.json"));
     JsonGenerator generator = mapper.createGenerator(output)) {
    // The generator has the mapper's codec attached so it can write POJOs or JsonNodes.
}
```

`ObjectMapper.createGenerator(...)` is useful when combining streaming with Databind's POJO or tree serialization mechanisms. If you create a generator directly from `JsonFactory`, the generator does not necessarily know about `ObjectMapper`; to use `writeObject(...)` or `writeTree(...)`, attach an appropriate codec via `generator.setCodec(mapper)`.

In the examples below, assume:

```java
ObjectMapper mapper = new ObjectMapper();
```

and the generator is created via `mapper.createGenerator(output)`.

## 3. Writing a JSON object

An object starts with `writeStartObject()` and ends with `writeEndObject()`. Each property is written as a field name followed by exactly one value.

```java
try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.writeStartObject();

    gen.writeFieldName("id");
    gen.writeNumber(101);

    gen.writeFieldName("name");
    gen.writeString("An");

    gen.writeFieldName("active");
    gen.writeBoolean(true);

    gen.writeEndObject();
}
```

Equivalent JSON output:

```json
{"id":101,"name":"An","active":true}
```

`writeFieldName("id")` writes only the field name. It has not written the value `101` yet. The next call must write a valid value. If you call `writeFieldName("name")` next before writing a value for `id`, the token order is invalid and the generator will report an error under the corresponding validation modes.

### 3.1. Using convenience field methods

Jackson provides methods that combine the field name and scalar value, making code shorter:

```java
gen.writeStartObject();
gen.writeNumberField("id", 101);
gen.writeStringField("name", "An");
gen.writeBooleanField("active", true);
gen.writeEndObject();
```

Commonly used convenience methods:

| Method | JSON written |
|---|---|
| `writeStringField(name, value)` | Field with a string value |
| `writeNumberField(name, value)` | Field with a number value |
| `writeBooleanField(name, value)` | Field with a boolean value |
| `writeNullField(name)` | Field with a null value |
| `writeObjectFieldStart(name)` | Field with an object value and opens that object |
| `writeArrayFieldStart(name)` | Field with an array value and opens that array |

These convenience methods do not alter the JSON structure; they simply combine `writeFieldName(...)` with writing a value or opening a container.

## 4. Writing arrays and elements

An array starts with `writeStartArray()` and ends with `writeEndArray()`. Inside an array, the generator writes values in order. Do not write field names directly inside an array.

```java
gen.writeStartArray();

gen.writeNumber(10);
gen.writeNumber(20);
gen.writeNumber(30);

gen.writeEndArray();
```

Result:

```json
[10,20,30]
```

Syntactically in JSON, an array can hold values of different types:

```java
gen.writeStartArray();
gen.writeString("An");
gen.writeNumber(25);
gen.writeBoolean(true);
gen.writeNull();
gen.writeEndArray();
```

Result:

```json
["An",25,true,null]
```

In an API contract, it is normally best to choose a consistent element type when the array represents a typed collection, such as `List<User>` or `List<Integer>`. The mixed-type example above only illustrates the values JSON allows.

## 5. Writing nested objects and arrays

A field's value can be an object or an array. The generator supports opening a container immediately after a field name.

### 5.1. Writing a child object

```java
gen.writeStartObject();

gen.writeNumberField("id", 101);

gen.writeObjectFieldStart("address");
gen.writeStringField("city", "Ho Chi Minh City");
gen.writeStringField("country", "Vietnam");
gen.writeEndObject(); // End address

gen.writeEndObject(); // End root object
```

Result:

```json
{
  "id": 101,
  "address": {
    "city": "Ho Chi Minh City",
    "country": "Vietnam"
  }
}
```

Every `writeStartObject()` must have a matching `writeEndObject()`. Close the child object before continuing to write subsequent fields of the parent object.

### 5.2. Writing a child array

```java
gen.writeStartObject();

gen.writeArrayFieldStart("roles");
gen.writeString("STUDENT");
gen.writeString("AUTHOR");
gen.writeEndArray();

gen.writeEndObject();
```

Result:

```json
{"roles":["STUDENT","AUTHOR"]}
```

### 5.3. Writing an array of objects

```java
gen.writeStartObject();
gen.writeArrayFieldStart("users");

gen.writeStartObject();
gen.writeNumberField("id", 101);
gen.writeStringField("name", "An");
gen.writeEndObject();

gen.writeStartObject();
gen.writeNumberField("id", 102);
gen.writeStringField("name", "Binh");
gen.writeEndObject();

gen.writeEndArray();
gen.writeEndObject();
```

Result:

```json
{
  "users": [
    {"id": 101, "name": "An"},
    {"id": 102, "name": "Binh"}
  ]
}
```

This is a common pattern for batch data exports: open the array once, read each record from the data source, write an object, and move to the next record. The application does not need to construct a `List` containing the entire result set before writing.

## 6. Writing proper value types

Jackson provides separate methods for each JSON scalar type. Choose the corresponding method so the output preserves the intended data type.

### 6.1. String

```java
gen.writeStringField("name", "An");
```

`writeString(...)` automatically escapes double quotes, backslashes, and control characters according to JSON rules. For example:

```java
gen.writeStringField("message", "He said: \"Hello\"\\done");
```

Jackson generates a valid JSON string. You do not need to add outer quotes manually or escape characters before passing the string to the generator.

### 6.2. Number

Common numeric types can be written directly:

```java
gen.writeNumberField("count", 12);
gen.writeNumberField("total", 9_000_000_000L);
gen.writeNumberField("ratio", 0.85d);
gen.writeNumberField("amount", new BigDecimal("1250.75"));
```

`BigDecimal` is suitable when exact decimal values are required, such as monetary amounts. With `double` and `float`, keep in mind that binary representation can introduce rounding errors.

JSON has no standard numeric values for `NaN`, `Infinity`, or `-Infinity`. Check floating-point values before writing and decide how to represent them according to the contract—for example, rejecting them, writing null if permitted, or using a conventional string. Do not assume every JSON consumer accepts non-finite values.

### 6.3. Boolean and null

```java
gen.writeBooleanField("enabled", true);
gen.writeNullField("deletedAt");
```

`false` and `null` are different. `false` is a boolean value; `null` indicates the absence of a value in the JSON contract. If a field is not allowed to be null, the application must check before writing or omit the field per the agreed policy.

### 6.4. Fields with a null value

Null can be written in two ways:

```java
gen.writeFieldName("middleName");
gen.writeNull();
```

or:

```java
gen.writeNullField("middleName");
```

Do not confuse writing a field with a null value and omitting the field entirely. The following two payloads can carry different meanings for a consumer:

```json
{"middleName":null}
```

```json
{}
```

Decide clearly whether the API should represent "no value" with null or by omitting the field.

## 7. Writing field names and values in the right context

The generator tracks the current state: at the root, inside an object, or inside an array; whether an object is expecting a field name or expecting a value. Key rules:

| Context | Next valid token |
|---|---|
| After `writeStartObject()` | Field name or `writeEndObject()` |
| After `writeFieldName(name)` | A value: scalar, object, or array |
| After `writeStartArray()` | A value or `writeEndArray()` |
| After a value in an array | Next value or `writeEndArray()` |
| After closing a child container | Continue in the parent container |

Incorrect ordering example:

```java
gen.writeStartObject();
gen.writeFieldName("id");
gen.writeFieldName("name"); // Wrong: field id has no value yet
gen.writeString("An");
gen.writeEndObject();
```

Correct example:

```java
gen.writeStartObject();
gen.writeFieldName("id");
gen.writeNumber(101);
gen.writeFieldName("name");
gen.writeString("An");
gen.writeEndObject();
```

If generator structural validation is enabled, token-ordering errors are typically caught immediately at the offending call. Even so, write code that conforms to JSON grammar rather than relying on whether a runtime setting catches the mistake.

## 8. Writing a POJO or JsonNode inside a stream

Not every part of a document needs to be written manually. You can combine token streaming with Databind to write a Java object or a `JsonNode` tree.

### 8.1. Using writeObject for POJOs

When the generator has an `ObjectMapper` as its codec, `writeObject(...)` delegates object serialization to Databind:

```java
ObjectMapper mapper = new ObjectMapper();

try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.writeStartObject();
    gen.writeStringField("source", "batch-job");

    gen.writeFieldName("payload");
    gen.writeObject(user);

    gen.writeEndObject();
}
```

`user` is serialized according to the serializers, annotations, and modules configured on the mapper. The generator continues managing the outer JSON structure.

If the generator was created directly from `JsonFactory` without a codec attached, `writeObject(...)` may not work as expected. When Databind is needed, create the generator via `mapper.createGenerator(...)` or call `gen.setCodec(mapper)` before use.

### 8.2. Using writeTree for JsonNode

If part of the payload is already available as a tree:

```java
JsonNode metadata = mapper.readTree(metadataJson);

try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.writeStartObject();
    gen.writeStringField("event", "USER_UPDATED");

    gen.writeFieldName("metadata");
    gen.writeTree(metadata);

    gen.writeEndObject();
}
```

`writeTree(...)` writes the node's contents at the current value position. It requires an appropriate codec to convert the tree into tokens. If the payload can be processed directly via streaming, there is no need to build a `JsonNode` only to write it right back out.

## 9. Writing a large array element by element

A major advantage of streaming is exporting large datasets without building a huge result collection.

```java
public void writeUsers(
        Iterable<User> users,
        ObjectMapper mapper,
        OutputStream output
) throws IOException {
    try (JsonGenerator gen = mapper.createGenerator(output)) {
        gen.writeStartArray();

        for (User user : users) {
            gen.writeStartObject();
            gen.writeNumberField("id", user.id());
            gen.writeStringField("name", user.name());
            gen.writeBooleanField("active", user.active());
            gen.writeEndObject();
        }

        gen.writeEndArray();
    }
}
```

If `users` pulls data from a database via a cursor or iterator, the application can write each record as it is read. Memory used for the JSON output is then mainly the generator's buffer and the current record's data, instead of retaining the entire list.

In the example above, the generator is closed when finished. Clarify who owns the `OutputStream`: depending on default configuration, closing the generator may close the target stream. If the stream is managed by the caller and must remain usable after writing, configure the auto-close target behavior appropriately before creating the generator or use resource-management APIs following application conventions. Avoid closing the same resource from multiple layers without a clear convention.

## 10. Readable formatting with PrettyPrinter

By default, generators usually write compact JSON. If output with line breaks and indentation is needed, call `useDefaultPrettyPrinter()` before writing tokens:

```java
try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.useDefaultPrettyPrinter();

    gen.writeStartObject();
    gen.writeNumberField("id", 101);
    gen.writeStringField("name", "An");
    gen.writeEndObject();
}
```

The output may look like:

```json
{
  "id" : 101,
  "name" : "An"
}
```

A pretty printer only changes formatting whitespace around JSON structures. It does not change data types, field names, or values. If custom formatting is required, you can supply a custom `PrettyPrinter` to the generator.

For API responses or large payloads transmitted between services, compact output usually saves bytes. Pretty output is helpful for exported files, fixtures, or data that needs visual inspection.

## 11. Escaping strings and avoiding arbitrary raw JSON

Always prefer typed APIs such as `writeString`, `writeFieldName`, `writeNumber`, `writeBoolean`, and `writeNull`. Jackson handles string escaping and produces valid delimiters.

Do not assemble JSON via string concatenation:

```java
// Unsafe if name contains double quotes or control characters.
String json = "{\"name\":\"" + name + "\"}";
```

Use a generator instead:

```java
gen.writeStartObject();
gen.writeStringField("name", name);
gen.writeEndObject();
```

`writeRaw(...)` writes raw content without applying the full structural/escaping rules of typed APIs. `writeRawValue(...)` also requires that the supplied fragment already be valid JSON. Use raw methods only when the application strictly controls and validates the JSON string; never pass user input directly into raw output.

## 12. Field ordering, duplicate fields, and JSON contracts

The generator writes fields in the exact order of calls. This is helpful for producing readable output or stable test fixtures. However, JSON object member order should generally not carry business meaning; consumers should access fields by name.

Avoid writing the same field name multiple times:

```java
gen.writeStartObject();
gen.writeNumberField("status", 1);
gen.writeStringField("status", "ACTIVE");
gen.writeEndObject();
```

JSON objects with duplicate member names can be handled differently across parsers. Some consumers keep the first value, others keep the last, and others report an error. If multiple values are needed, use an array or distinct field names according to the schema instead of repeating names.

Ensure every object conforms to the contract's field/value structure, stable value types, and consistent null representation. When an API has an explicit schema or DTO, the generator must adhere to that schema.

## 13. Multiple root values vs. a single JSON document

A generator can write consecutive root values in certain streaming formats, but a standard JSON document has only a single root value. For example, two consecutive objects:

```text
{"id":1}{"id":2}
```

is not a single JSON document under typical API contracts. To export multiple records in one document, place them inside an array:

```json
[
  {"id": 1},
  {"id": 2}
]
```

If the system genuinely uses JSON Lines (each line is an independent JSON value) or JSON text sequences, treat that as a distinct transport format and document the framing/newline separator explicitly in the contract. Do not accidentally write multiple root values and treat the result as a single JSON object or array.

## 14. Closing structures and managing resources

When writing JSON, every opened container must be closed in the proper order:

```java
gen.writeStartObject();
gen.writeArrayFieldStart("items");
gen.writeStartObject();
gen.writeStringField("code", "A1");
gen.writeEndObject();
gen.writeEndArray();
gen.writeEndObject();
```

The closing sequence is the reverse of the opening sequence: the child object closes first, the parent array closes next, and finally the root object closes. Do not close the root object before the child array or child object is finished.

Use try-with-resources so the generator is closed even if a write operation throws an exception:

```java
try (JsonGenerator gen = mapper.createGenerator(output)) {
    gen.writeStartArray();
    // Write elements.
    gen.writeEndArray();
}
```

If writing fails midway, the output stream may contain incomplete JSON. Never publish that file or payload as a finished document. For files requiring atomicity, write to a temporary file and rename it only after writing succeeds and the generator is closed.

## 15. Combined example: writing an event with a fixed structure

The following example combines objects, arrays, field names, scalar values, and a POJO serialized via Databind:

```java
public void writeEvent(
        Event event,
        List<String> tags,
        ObjectMapper mapper,
        OutputStream output
) throws IOException {
    try (JsonGenerator gen = mapper.createGenerator(output)) {
        gen.useDefaultPrettyPrinter();

        gen.writeStartObject();
        gen.writeStringField("eventType", "ORDER_CREATED");
        gen.writeNumberField("eventId", event.id());
        gen.writeStringField("occurredAt", event.occurredAt().toString());

        gen.writeArrayFieldStart("tags");
        for (String tag : tags) {
            gen.writeString(tag);
        }
        gen.writeEndArray();

        gen.writeFieldName("payload");
        gen.writeObject(event.order());

        if (event.note() == null) {
            gen.writeNullField("note");
        } else {
            gen.writeStringField("note", event.note());
        }

        gen.writeEndObject();
    }
}
```

The example illustrates how to combine streaming with Databind. In a real application, `occurredAt` should be declared with an appropriate date-time type in a DTO and serialized using the Java Time module if the contract requires a standard format; calling `toString()` here simply makes clear that the value is being written as a string.

## 16. Common mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Writing a field name inside an array | Arrays accept only values | Write values directly or open an object inside the array |
| Writing two consecutive field names | The first field has no value yet | Write exactly one value after each field name |
| Forgetting to close an object/array | Incomplete JSON structure | Close containers in reverse order of opening |
| Writing a string by manually concatenating quotes | Characters are not properly escaped | Use `writeString` or `writeStringField` |
| Using `writeObject` without a codec | Generator is unaware of a Databind mapper | Create the generator via the mapper or call `setCodec` |
| Writing multiple root objects in one JSON document | No common root container | Wrap the objects inside an array |
| Writing the same field name multiple times | Duplicate object member | Use distinct names or an array per schema |
| Unintentionally closing the stream | Generator closes the target per configuration | Clarify ownership and configure auto-close appropriately |
| Truncated output on exception | Publishing a partially written file | Publish only after writing/closing succeeds; consider a temp file |

## 17. Workflow for writing JSON with JsonGenerator

When implementing a writer, you can follow this sequence:

1. Determine whether the JSON root is an object or an array.
2. List the fields and value types according to the contract.
3. Open a generator from `JsonFactory` or `ObjectMapper` with the right encoding and target.
4. Open the root container.
5. For an object, write each field name followed by one value; for an array, write values in order.
6. For nested data, open and close child containers in the right places.
7. Use typed write methods so Jackson handles escaping and produces valid tokens.
8. Use `writeObject`/`writeTree` for POJO/tree portions if the generator has a suitable codec.
9. Close containers and the generator; treat the output as complete only after writing succeeds.
10. Verify the payload with a parser or contract tests when this is a critical write path.

## 18. Key takeaways

`JsonGenerator` writes JSON in token order. `writeStartObject`/`writeEndObject` create objects; `writeStartArray`/`writeEndArray` create arrays; `writeFieldName` writes property names in objects; `writeString`, `writeNumber`, `writeBoolean`, and `writeNull` write values. Every field name must be followed by exactly one value, and every opened container must be closed in the proper order.

Use typed APIs so Jackson handles delimiters and string escaping automatically. Use `writeObject` or `writeTree` when combining with Databind and ensure the generator has a codec. For large data, writing an array element by element avoids keeping the entire result on the heap. Finally, manage the generator/output stream lifecycle explicitly and publish the document only after the entire structure has been written completely.
