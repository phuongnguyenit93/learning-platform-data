# Token-Writing Model with `JsonGenerator`

`JsonGenerator` is the streaming JSON writing API of Jackson Core. The application actively invokes methods such as `writeStartObject()`, `writeFieldName()`, `writeString()`, `writeNumber()`, and `writeEndObject()` in the desired structural order. Each call corresponds to a token-writing operation; the generator translates that sequence of operations into JSON and incrementally writes it to an `OutputStream` or `Writer`.

Unlike creating a `Map`, POJO, or `JsonNode` tree and serializing it as a whole, a generator lets you write incrementally as data is produced. This approach is useful for large files, query results with many records, HTTP responses, or data transformation pipelines. In return, the application must organize the token order correctly and properly close all objects and arrays.

The examples in this article use Jackson 2.x with the `com.fasterxml.jackson` package. `JsonGenerator` belongs to Jackson Core and does not require building a `JsonNode` or POJO before writing.

## 1. What is the token-writing model?

JSON has a few basic structures: object, array, and scalar values such as string, number, boolean, and null. When writing JSON in streaming mode, the application emits tokens in an order that represents that structure.

JSON example:

```json
{
  "id": "O-100",
  "total": 125.50,
  "paid": true,
  "items": [
    {
      "sku": "KB-01",
      "quantity": 2
    }
  ]
}
```

Corresponding logical token stream:

```text
START_OBJECT
  FIELD_NAME       "id"
  VALUE_STRING     "O-100"
  FIELD_NAME       "total"
  VALUE_NUMBER     125.50
  FIELD_NAME       "paid"
  VALUE_TRUE
  FIELD_NAME       "items"
  START_ARRAY
    START_OBJECT
      FIELD_NAME   "sku"
      VALUE_STRING "KB-01"
      FIELD_NAME   "quantity"
      VALUE_NUMBER_INT 2
    END_OBJECT
  END_ARRAY
END_OBJECT
```

Token names here describe the kind of JSON event. With `JsonGenerator`, the application does not need to manually build a list of `JsonToken`s; instead, it calls the corresponding method to emit each event:

| Token meaning | Commonly used write method |
|---|---|
| Start object | `writeStartObject()` |
| End object | `writeEndObject()` |
| Field name | `writeFieldName(name)` |
| Start array | `writeStartArray()` |
| End array | `writeEndArray()` |
| String | `writeString(value)` |
| Number | `writeNumber(value)` |
| Boolean | `writeBoolean(value)` |
| Null | `writeNull()` |

The generator writes in the order of calls. If the application writes in the wrong order, the structure will be invalid or the generator will report a state error.

## 2. Roles of `JsonFactory` and `JsonGenerator`

`JsonFactory` creates a generator appropriate for the output target type. `JsonGenerator` manages a specific write session and the current structural state.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonEncoding;

import java.io.OutputStream;

JsonFactory factory = new JsonFactory();

try (JsonGenerator generator =
         factory.createGenerator(output, JsonEncoding.UTF8)) {
    // Write JSON tokens here.
}
```

In this example:

- `JsonFactory` is the object that creates generators.
- `createGenerator(...)` binds the generator to the output target.
- `JsonGenerator` holds the current context, such as whether it is inside an object or an array.
- `write...()` calls emit tokens and produce JSON.
- `close()` completes the generator and releases resources owned by the generator.

A configured factory can be reused to create multiple independent generators. Each generator should be bound to a specific write operation; do not share a single generator across multiple concurrent write streams.

## 3. Creating a generator from `OutputStream` or `Writer`

### 3.1. Writing to `OutputStream`

When the target is a byte stream, you can specify the encoding explicitly:

```java
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator =
         factory.createGenerator(outputStream, JsonEncoding.UTF8)) {
    generator.writeStartObject();
    generator.writeStringField("message", "Hello Jackson");
    generator.writeEndObject();
}
```

The JSON is encoded as UTF-8. This is the common choice when writing files, response bodies, or data sent over the network.

### 3.2. Writing to `Writer`

If the application already has a `Writer`, pass the writer directly to the factory:

```java
try (JsonGenerator generator = factory.createGenerator(writer)) {
    generator.writeStartObject();
    generator.writeStringField("message", "Hello Jackson");
    generator.writeEndObject();
}
```

`Writer` already operates at the character layer. The charset is determined when creating the writer, not by `JsonEncoding` in the generator. When writing to a file, create the writer with an explicit charset, such as `StandardCharsets.UTF_8`.

### 3.3. Choosing the right target

| Target | How to create generator | Notes |
|---|---|---|
| `OutputStream` | `createGenerator(output, JsonEncoding.UTF8)` | Writes bytes; can specify UTF-8 explicitly |
| `Writer` | `createGenerator(writer)` | Writes characters; charset is decided by the writer |
| File | Open a file `OutputStream` then create a generator | The application controls the path and write permissions |
| HTTP response stream | Create a generator from the response stream | Pay attention to who owns and closes the stream |

There is no need to convert JSON into an intermediate `String` or `byte[]` if the final target is already a stream. Writing directly avoids holding the entire JSON content in memory.

## 4. Writing a simple object

Example of writing an object with scalar fields:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonEncoding;

import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;

public class ProductJsonWriter {
    public void write(OutputStream output) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {
            generator.writeStartObject();
            generator.writeStringField("sku", "KB-01");
            generator.writeStringField("name", "Mechanical Keyboard");
            generator.writeNumberField("price", new BigDecimal("89.90"));
            generator.writeBooleanField("available", true);
            generator.writeEndObject();
        }
    }
}
```

The resulting JSON looks like:

```json
{
  "sku": "KB-01",
  "name": "Mechanical Keyboard",
  "price": 89.90,
  "available": true
}
```

`writeStartObject()` and `writeEndObject()` mark the object boundaries. Methods such as `writeStringField()` and `writeNumberField()` are shorthand for writing a field name followed by its corresponding value.

For currency or decimal numbers that require exact precision, use `BigDecimal` instead of converting through `double`. The generator writes numbers as JSON numbers without adding quotation marks like a string.

## 5. Writing field name and value separately

Convenience methods such as `writeStringField()` work well for simple fields. When the value type needs to be decided at runtime, you can write the name and value separately:

```java
generator.writeFieldName("status");
generator.writeString("processing");

generator.writeFieldName("retryCount");
generator.writeNumber(3);
```

Inside an object, the operation order must be:

1. Write the field name with `writeFieldName()`.
2. Write exactly one JSON value for that field.
3. Move to the next field or close the object.

Incorrect example:

```java
generator.writeStartObject();
generator.writeString("processing"); // Missing field name before value
generator.writeEndObject();
```

A JSON object requires a property name before each value. The generator tracks the context and typically throws an error when the application attempts to write a value where a field name is expected.

## 6. Writing scalar types

Scalar methods correspond to the basic JSON types:

```java
generator.writeString("hello");
generator.writeNumber(42);
generator.writeNumber(1234567890123L);
generator.writeNumber(new BigDecimal("125.50"));
generator.writeBoolean(true);
generator.writeNull();
```

When writing fields inside an object, convenience methods are available:

```java
generator.writeStringField("name", "An");
generator.writeNumberField("age", 28);
generator.writeBooleanField("active", true);
generator.writeNullField("middleName");
```

Do not manually add quotes, commas, or colons. The generator is responsible for producing valid JSON syntax and escaping string values. For example, if a string contains double quotes or newline characters, `writeString()` escapes them appropriately so the output remains valid JSON.

### 6.1. Null vs. omitted field

The following two ways of writing produce different results:

```java
generator.writeNullField("nickname");
```

```java
// Do not call any write method for the nickname field.
```

The first produces `"nickname": null`; the second omits the `nickname` field. This is a JSON contract difference, especially in data update APIs. Decide clearly whether to write null or omit the field.

Optional field example:

```java
if (email == null) {
    generator.writeNullField("email");
} else {
    generator.writeStringField("email", email);
}
```

If the contract requires omitting the field when null, only call `writeStringField()` in the `email != null` branch.

## 7. Writing nested objects

An object can contain another object. Use `writeObjectFieldStart(name)` to write the field name and open the child object:

```java
generator.writeStartObject();
generator.writeStringField("id", "U-100");

generator.writeObjectFieldStart("profile");
generator.writeStringField("city", "Ho Chi Minh City");
generator.writeStringField("language", "vi");
generator.writeEndObject(); // Close profile

generator.writeEndObject(); // Close root
```

JSON:

```json
{
  "id": "U-100",
  "profile": {
    "city": "Ho Chi Minh City",
    "language": "vi"
  }
}
```

Every `writeStartObject()` must have a matching `writeEndObject()`. Nested objects must be closed in the reverse order of opening, following stack order.

You can also write this explicitly using `writeFieldName("profile")` followed by `writeStartObject()`. `writeObjectFieldStart()` is simply a convenience method combining those two operations.

## 8. Writing arrays and array elements

Use `writeStartArray()` and `writeEndArray()` to open/close an array:

```java
generator.writeStartArray();
generator.writeString("java");
generator.writeString("jackson");
generator.writeString("streaming");
generator.writeEndArray();
```

Result:

```json
["java", "jackson", "streaming"]
```

Inside an array, each value-writing call produces the next element. You do not need to write field names or commas manually.

When an array is a property of an object, use `writeArrayFieldStart(name)`:

```java
generator.writeStartObject();
generator.writeArrayFieldStart("tags");
generator.writeString("java");
generator.writeString("jackson");
generator.writeEndArray();
generator.writeEndObject();
```

JSON:

```json
{
  "tags": ["java", "jackson"]
}
```

An array can contain scalars, objects, nested arrays, or null. The type of each element is determined by the write method used.

## 9. Writing a list of objects in streaming style

A practical use case is writing many records from an iterator or query result. There is no need to collect all records into a `List` before serializing:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonEncoding;

import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.util.Iterator;

public class OrderExport {
    public void writeOrders(Iterator<Order> orders, OutputStream output)
            throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {
            generator.writeStartArray();

            while (orders.hasNext()) {
                Order order = orders.next();

                generator.writeStartObject();
                generator.writeStringField("id", order.getId());
                generator.writeNumberField("total", order.getTotal());
                generator.writeBooleanField("paid", order.isPaid());
                generator.writeEndObject();
            }

            generator.writeEndArray();
        }
    }
}
```

The example assumes `Order` provides appropriately typed accessors, where `getTotal()` returns `BigDecimal`. The generator writes each order as the iterator supplies data. Memory is needed only for the generator and the current record, rather than holding the entire JSON output as a single large string.

If the source is a JDBC cursor or data stream, manage the source's lifecycle separately. The generator does not automatically close the iterator or repository cursor; it only manages the JSON target it was created with.

## 10. Write context and token order

The generator tracks the current position to know whether it is at the root, inside an object, or inside an array. This allows it to insert necessary commas and separators automatically, while also detecting many invalid operations.

### 10.1. Inside an object

Each property requires a field name followed by a value:

```text
START_OBJECT
FIELD_NAME -> VALUE
FIELD_NAME -> VALUE
END_OBJECT
```

Do not write two consecutive field names without a value in between. Do not write an arbitrary value inside an object without a field name first.

### 10.2. Inside an array

An array only requires values in sequence:

```text
START_ARRAY
VALUE
VALUE
START_OBJECT ... END_OBJECT
VALUE
END_ARRAY
```

Do not write a field name inside an array. If an element is an object, open the object, write its properties, close the object, and then continue with the next element.

### 10.3. At the root

A normal JSON document has one root value: an object, an array, or a scalar. You can write an object at the root, or an array at the root. If the application writes multiple consecutive root values, the output is no longer a standard single JSON document; only do this when the target protocol explicitly specifies a sequence of JSON values or JSON Lines.

The generator manages separators between values according to context. The application should not manually write commas between fields or array elements.

## 11. Automatic string escaping and syntax management by the generator

When writing strings, pass the original unescaped content to `writeString()`:

```java
String text = "The device says: \"ready\"\\offline";
generator.writeStringField("message", text);
```

The generator automatically escapes double quotes, backslashes, and control characters according to JSON rules. You do not need to replace `"` with `\\\"` before calling `writeString()`; double-escaping can alter the actual data.

Similarly, avoid manually concatenating commas, brackets, or colons into strings. Writing syntax manually defeats the generator's structural validation and easily leads to malformed JSON.

## 12. Writing dynamic data and choosing methods by type

When the data type is only known at runtime, you can branch on the Java type:

```java
public static void writeScalar(JsonGenerator generator,
                               String fieldName,
                               Object value) throws IOException {
    generator.writeFieldName(fieldName);

    if (value == null) {
        generator.writeNull();
    } else if (value instanceof String text) {
        generator.writeString(text);
    } else if (value instanceof Integer number) {
        generator.writeNumber(number);
    } else if (value instanceof Long number) {
        generator.writeNumber(number);
    } else if (value instanceof BigDecimal number) {
        generator.writeNumber(number);
    } else if (value instanceof Boolean flag) {
        generator.writeBoolean(flag);
    } else {
        throw new IllegalArgumentException(
                "Unsupported scalar type: " + value.getClass().getName());
    }
}
```

This method handles only the listed scalar types. Do not call `value.toString()` for every type and write it with `writeString()`, because doing so turns numbers and booleans into JSON strings instead of JSON numbers/booleans. For objects or collections, corresponding structural writing rules are needed.

If you need to write a POJO using a Databind serializer instead of emitting tokens manually, you can use a configured `ObjectMapper`/`ObjectCodec`. That is a higher-level convenience layer; a pure Core generator focuses on token-level commands.

## 13. Using `ObjectMapper` or `ObjectCodec` with a generator

When a generator has a suitable `ObjectCodec`, `writeObject(value)` can delegate serializing a Java object to the codec:

```java
ObjectMapper mapper = new ObjectMapper();
JsonFactory factory = mapper.getFactory();

try (JsonGenerator generator = factory.createGenerator(output, JsonEncoding.UTF8)) {
    generator.writeStartObject();
    generator.writeStringField("source", "export");
    generator.writeFieldName("customer");
    generator.writeObject(customer);
    generator.writeEndObject();
}
```

Because the factory comes from `ObjectMapper`, the mapper's codec can be used to write `customer` according to registered serializers. If you create a generator from a plain `JsonFactory` without a codec, do not assume `writeObject()` knows how to serialize arbitrary POJOs.

When the goal is full control over every token, write nested objects using `writeStartObject()`/`write...()`/`writeEndObject()` calls. When you want to combine manual token writing with POJO serialization, use a generator with an explicitly configured codec.

## 14. Pretty printing

By default, generators usually write compact JSON. You can enable a pretty printer to add whitespace and line breaks:

```java
try (JsonGenerator generator = factory.createGenerator(output, JsonEncoding.UTF8)) {
    generator.useDefaultPrettyPrinter();

    generator.writeStartObject();
    generator.writeStringField("name", "An");
    generator.writeArrayFieldStart("roles");
    generator.writeString("admin");
    generator.writeString("editor");
    generator.writeEndArray();
    generator.writeEndObject();
}
```

Pretty printing changes presentation, not data types or JSON semantics. It is useful for human-readable files or debugging; compact output is usually better suited for payloads where size matters.

## 15. `flush()`, `close()`, and stream ownership

Generators typically write through a buffer. Two important operations are:

- `flush()` pushes buffered data down to the output target without terminating the generator.
- `close()` completes the generator, flushes remaining data, and releases resources owned by the generator.

Example:

```java
generator.writeEndObject();
generator.flush();
```

After `flush()`, the generator can still continue writing if the structural state allows it. After `close()`, do not continue writing with that generator.

### 15.1. `AUTO_CLOSE_TARGET`

In Jackson 2.x, `JsonGenerator.Feature.AUTO_CLOSE_TARGET` is enabled by default. When the generator closes, the target `OutputStream` or `Writer` is usually closed as well.

If the stream belongs to a framework or caller and needs to remain usable after the generator finishes, disable this feature before writing:

```java
public void writeResponse(OutputStream responseBody) throws IOException {
    JsonFactory factory = new JsonFactory();

    try (JsonGenerator generator =
             factory.createGenerator(responseBody, JsonEncoding.UTF8)) {
        generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

        generator.writeStartObject();
        generator.writeStringField("status", "ok");
        generator.writeEndObject();
    }

    // responseBody remains under the framework/caller's management.
}
```

The generator is still closed to complete the JSON, but it does not close the target stream. The component owning `responseBody` is responsible for closing the stream at the appropriate time.

### 15.2. `AUTO_CLOSE_JSON_CONTENT`

`JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT` is also enabled by default in Jackson 2.x. When closing the generator, this feature allows the generator to automatically close any still-open objects/arrays to complete the JSON content.

This is a safeguard for certain situations and should not replace intentional closing of structures. Always call `writeEndObject()` and `writeEndArray()` in the right places. If the generator has to auto-close structures because a flow errored out or code forgot to close them, the output may be syntactically valid yet incomplete with respect to business intent.

### 15.3. Using `try-with-resources`

`JsonGenerator` implements `Closeable`, so `try-with-resources` is a clean way to ensure the generator is closed both when writing succeeds and when an exception occurs:

```java
try (JsonGenerator generator = factory.createGenerator(output, JsonEncoding.UTF8)) {
    generator.writeStartArray();
    // Write elements.
    generator.writeEndArray();
}
```

If the application also owns the `OutputStream`, both resources can be placed in the same `try` statement in the appropriate order. When `AUTO_CLOSE_TARGET` is enabled, closing the generator may close the stream first; closing again in `try-with-resources` is typically safe with standard streams, though custom streams require care.

## 16. Writing large files and controlling memory

Suppose an application exports millions of records. If you build a `List` containing all objects, call `writeValueAsString()`, and write the string to a file, memory must hold both the list and the JSON output. With a generator, you can open an array at the start of the file, read each record from the source, and write each object as it becomes available:

```java
try (OutputStream output = Files.newOutputStream(path);
     JsonGenerator generator = factory.createGenerator(output, JsonEncoding.UTF8)) {
    generator.writeStartArray();

    while (cursor.hasNext()) {
        Record record = cursor.next();
        generator.writeStartObject();
        generator.writeNumberField("id", record.id());
        generator.writeStringField("name", record.name());
        generator.writeEndObject();
    }

    generator.writeEndArray();
}
```

The snippet assumes `cursor` provides data sequentially. Memory is used for the generator and the current record, aside from the data source's own buffers. If the data source itself loads the entire result into RAM, the streaming benefit on the output side may still be limited by the source.

For critical files, consider writing to a temporary file and replacing the target file after writing succeeds. If writing fails midway, writing directly to the target file can leave incomplete JSON behind.

## 17. Writing binary data and special values

JSON does not have a dedicated byte array type. `writeBinary()` writes binary data as a Base64 string in JSON:

```java
byte[] imageBytes = loadImageBytes();
generator.writeFieldName("content");
generator.writeBinary(imageBytes);
```

The result is a JSON string containing Base64 text. The reading side needs to decode Base64 to recover the original bytes. Do not write binary data by converting each byte into a character.

For special numbers like `NaN` or infinity, keep in mind that standard JSON does not define them as ordinary numbers. Avoid writing these values into JSON contracts or explicitly define the handling policy. For business decimal numbers, prefer an appropriately precise type such as `BigDecimal`.

## 18. Why avoid `writeRaw()` in normal flows?

`writeRaw()` writes raw content without applying the full set of JSON token generation rules. If used to concatenate user-provided strings, the application can produce syntactically invalid JSON or alter the document structure.

Example of what not to do:

```java
generator.writeRaw(", \"admin\": true");
```

Instead, write the structure using typed APIs:

```java
generator.writeBooleanField("admin", true);
```

`writeRawValue()` can be useful when the application already has a validated JSON value and wants to write it verbatim, though the caller remains responsible for the validity of the content. For untrusted data, parse it into a node or deserialize it, then write it with typed methods.

## 19. Common errors when writing tokens

| Symptom | Possible cause | Fix |
|---|---|---|
| Generator throws error when writing a value | Inside object context without having written a field name | Call `writeFieldName()` before the value |
| JSON has unclosed object/array | Missing `writeEndObject()` or `writeEndArray()` | Close each container in reverse order |
| Output closes prematurely | `AUTO_CLOSE_TARGET` closes a framework-owned stream | Disable the feature and let the caller manage the stream |
| JSON has duplicate commas or invalid brackets | Manually writing punctuation or misusing `writeRaw()` | Use the generator's token methods |
| Numbers written as strings | Using `writeString(number.toString())` | Use `writeNumber()` |
| Strings are double-escaped | Manually escaping before calling `writeString()` | Pass the original unescaped string |
| Large file consumes too much RAM | Building the entire String/byte[] before writing | Stream incrementally with the generator |
| POJO is not serialized by `writeObject()` | Generator lacks a suitable codec | Use a factory from a mapper or write tokens manually |
| Valid JSON but missing data | Relying on auto-close on error or early stream termination | Verify business completion and publish output only on success |

Write methods usually throw `IOException`; structural errors detected by the generator may be represented by specific Jackson exceptions. Preserve the root cause when propagating errors to the application layer.

## 20. Complete example: writing an order with nested objects and arrays

The following example produces a JSON document containing order information, customer details, and a list of items:

```java
import com.fasterxml.jackson.core.JsonEncoding;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;

public class OrderJsonGeneratorExample {
    public void write(OutputStream output) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {
            generator.useDefaultPrettyPrinter();

            generator.writeStartObject();
            generator.writeStringField("orderId", "ORD-2026-001");
            generator.writeStringField("status", "processing");

            generator.writeObjectFieldStart("customer");
            generator.writeStringField("customerId", "C-100");
            generator.writeStringField("name", "An Nguyen");
            generator.writeEndObject();

            generator.writeArrayFieldStart("items");

            generator.writeStartObject();
            generator.writeStringField("sku", "KB-01");
            generator.writeNumberField("quantity", 2);
            generator.writeNumberField("unitPrice", new BigDecimal("89.90"));
            generator.writeEndObject();

            generator.writeStartObject();
            generator.writeStringField("sku", "MS-02");
            generator.writeNumberField("quantity", 1);
            generator.writeNumberField("unitPrice", new BigDecimal("25.00"));
            generator.writeEndObject();

            generator.writeEndArray();

            generator.writeNumberField("total", new BigDecimal("204.80"));
            generator.writeNullField("shippedAt");
            generator.writeEndObject();
        }
    }
}
```

The resulting JSON has the structure:

```json
{
  "orderId": "ORD-2026-001",
  "status": "processing",
  "customer": {
    "customerId": "C-100",
    "name": "An Nguyen"
  },
  "items": [
    {
      "sku": "KB-01",
      "quantity": 2,
      "unitPrice": 89.90
    },
    {
      "sku": "MS-02",
      "quantity": 1,
      "unitPrice": 25.00
    }
  ],
  "total": 204.80,
  "shippedAt": null
}
```

The example demonstrates the key principles: open the root object, write fields as name/value pairs, open child objects and child arrays, write each item, close containers in the proper order, and use typed scalar methods. `shippedAt` is written as JSON null; if you want to omit the field when not yet shipped, simply do not call `writeNullField()`.

## 21. Choosing `JsonGenerator` or `ObjectMapper`?

| Requirement | Appropriate choice |
|---|---|
| Already have a POJO and want to write it to JSON quickly | `ObjectMapper.writeValue(...)` |
| Want to build JSON incrementally in runtime order | `JsonGenerator` |
| Writing very large data from a cursor/iterator | `JsonGenerator` streaming |
| Want to structurally modify existing JSON | Tree Model (`JsonNode`/`ObjectNode`) then serialize |
| Want full control over which fields appear and each value's type | `JsonGenerator` |
| Want to use Databind serializers for part of the output | Generator with a suitable `ObjectCodec` and `writeObject()` |

`JsonGenerator` does not automatically make data valid from a business standpoint. It guarantees JSON syntax generation according to write calls and structural state. The application still must decide what data is written, which types are used, which fields are omitted, and how source errors are handled.

## 22. Key takeaways

`JsonGenerator` is a push-based API: the application calls `write...()` methods to emit tokens in the proper JSON order. The generator manages object/array context, delimiters, string escaping, and incremental output to an `OutputStream` or `Writer`. Objects require a field name before a value; arrays accept values in sequence; containers must be closed at the right level.

Use typed methods for string, number, boolean, and null; avoid manually assembling syntax or writing raw content from untrusted data. Manage `flush()`, `close()`, and `AUTO_CLOSE_TARGET` according to stream ownership. For large datasets, writing record by record with a generator avoids holding the entire JSON in memory. With a solid grasp of the token model and write context, applications can produce JSON flexibly, efficiently, and faithfully to the contract.
