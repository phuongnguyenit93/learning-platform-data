# Writing JSON to String, byte array, file, and output stream

Once you have a Java object, Jackson can convert it into JSON and write the result to various targets: `String`, `byte[]`, `File`, `OutputStream`, or `Writer`. These APIs all rely on the serialization mechanism, but they differ in return/output type, encoding handling, memory usage, and resource ownership.

In this lesson, the examples use the Jackson 2.x API with the `com.fasterxml.jackson` package. If the project uses a different major version, verify the API and dependencies of that exact version before applying them.

## 1. Preparing `ObjectMapper`

`ObjectMapper` belongs to Jackson Databind. It is the high-level API commonly used to convert Java objects into JSON. The example below uses a `Map` to illustrate input data:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.Map;

ObjectMapper mapper = new ObjectMapper();

Map<String, Object> product = Map.of(
        "id", "P-100",
        "name", "Mechanical Keyboard",
        "price", new BigDecimal("89.90"),
        "available", true
);
```

`ObjectMapper` is responsible for locating the appropriate serializer for each data type, handling nested object structures, and instructing Jackson Core to write JSON tokens. In real applications, configure the mapper completely at startup and then reuse it. Do not modify the mapper's configuration after sharing it across multiple processing threads.

For an application that needs a specific serialization configuration per output group, you can create an `ObjectWriter` from the mapper. `ObjectWriter` is an immutable write configuration object suitable for reuse:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
```

The following examples use this same `product` data and mapper.

## 2. Writing JSON to `String`

When you need JSON as a string, use `writeValueAsString()`:

```java
String json = mapper.writeValueAsString(product);

System.out.println(json);
```

The result is an equivalent JSON string:

```json
{"id":"P-100","name":"Mechanical Keyboard","price":89.90,"available":true}
```

Whitespace and field order can vary depending on serializer configuration. JSON should still be interpreted by its structure and values rather than relying on formatting if the data contract does not mandate it.

### 2.1. Writing an indented string

By default, Jackson usually produces compact JSON to reduce size. If the string needs to be human-readable for logging or storing test data, use a pretty printer:

```java
String readableJson = mapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(product);
```

Example output:

```json
{
  "id" : "P-100",
  "name" : "Mechanical Keyboard",
  "price" : 89.90,
  "available" : true
}
```

Pretty printing only changes how JSON is formatted, not the meaning of the data. An indented string takes more characters, so it is usually better suited for configuration files or human-readable logs than payloads where size optimization matters.

### 2.2. Error handling

`writeValueAsString()` can throw `JsonProcessingException`, for example when Jackson cannot find a way to serialize a data type or a serializer reports an error:

```java
import com.fasterxml.jackson.core.JsonProcessingException;

try {
    String json = mapper.writeValueAsString(product);
} catch (JsonProcessingException ex) {
    // Log the serialization error or translate it into an appropriate business error.
    throw new IllegalStateException("Cannot serialize product", ex);
}
```

You should not catch the error and return an empty string or hand-crafted JSON. Doing so makes it hard for the receiver to distinguish valid data from a serialization failure.

## 3. Writing JSON to `byte[]`

When you need byte-form data to send over an API, write to a binary buffer, compute a hash, or forward to another layer, use `writeValueAsBytes()`:

```java
byte[] jsonBytes = mapper.writeValueAsBytes(product);
```

For JSON, Jackson uses UTF-8 for this byte result. When you need to view the content as a string, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;

String json = new String(jsonBytes, StandardCharsets.UTF_8);
```

When converting a JSON string back into bytes for sending:

```java
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
```

Do not use `new String(bytes)` or `json.getBytes()` if you want consistent results across machines, because overloads that do not specify a charset depend on the environment's default charset.

### 3.1. Distinguishing JSON bytes from Java serialization

`writeValueAsBytes()` produces **bytes of UTF-8 encoded JSON text**. This is not a byte stream from `ObjectOutputStream`, nor is it Java native serialization format.

For example:

```text
Object Java
    |
    | ObjectMapper.writeValueAsBytes(...)
    v
JSON text encoded as UTF-8
    |
    v
byte[]
```

Because it is JSON, the byte array can be read by another system not running Java, provided that system understands the schema and data types in the payload.

### 3.2. When not to use `byte[]`

`byte[]` holds the entire result in memory. For large JSON, the application must hold both the input object and the output byte array at the same time. If you go on to create a `String` from the byte array, memory must also accommodate the string.

If the final destination is a file, HTTP response, or another stream, consider writing directly to that destination instead of creating an intermediate `byte[]`.

## 4. Writing JSON to a file (`File`)

To write an object to a JSON file, you can use `writeValue(File, Object)`:

```java
import java.io.File;

File outputFile = new File("build/output/product.json");
outputFile.getParentFile().mkdirs();

mapper.writeValue(outputFile, product);
```

Or use NIO `Path` to manage paths:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path outputPath = Path.of("build", "output", "product.json");
Files.createDirectories(outputPath.getParent());

mapper.writeValue(outputPath.toFile(), product);
```

Jackson writes JSON to a file using UTF-8. The `writeValue(File, ...)` API creates and manages the generator/stream internally, so the application does not need to open a `FileOutputStream` for ordinary cases.

### 4.1. What if the file already exists?

When writing to an existing file, the old content is replaced; this API should not be treated as a JSON append operation. If the application needs to store a history of multiple records, design a dedicated format and append mechanism, such as JSON Lines, rather than arbitrarily concatenating multiple JSON documents into the same file.

The parent directory must exist or be created beforehand. You also need to ensure the process has write permission to the target directory. If the write operation fails partway through, the target file may have been created or partially modified.

### 4.2. Safer file writing when replacing important configuration

For files that another system is reading, you can write to a temporary file first and then replace the target file. The pattern below creates a temporary file in the same directory to allow using an atomic move on supported filesystems:

```java
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path target = Path.of("config", "settings.json");
Path parent = target.toAbsolutePath().getParent();
Files.createDirectories(parent);

Path temporary = Files.createTempFile(parent, "settings-", ".tmp");
boolean moved = false;

try {
    mapper.writeValue(temporary.toFile(), product);

    try {
        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException ex) {
        Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING);
    }
    moved = true;
} finally {
    if (!moved) {
        Files.deleteIfExists(temporary);
    }
}
```

Atomic move depends on the filesystem and deployment environment. The fallback branch still replaces the file, but does not guarantee atomicity. For critical data, clearly define behavior on abrupt process termination, access permissions, and backup policies.

## 5. Writing JSON to `OutputStream`

`OutputStream` allows writing JSON to many kinds of destinations: a file stream, byte buffer, network stream, or an output stream provided by a framework.

```java
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path outputPath = Path.of("build", "output", "product.json");
Files.createDirectories(outputPath.getParent());

try (OutputStream output = Files.newOutputStream(outputPath)) {
    mapper.writeValue(output, product);
}
```

`ObjectMapper.writeValue(OutputStream, Object)` writes JSON as UTF-8. This method creates a generator and completes writing. With the default Jackson 2.x configuration, the generator closes the target when closed; therefore, the passed-in output stream is usually closed after the operation as well. An outer `try-with-resources` still clarifies ownership and ensures resource cleanup if an error occurs before or during writing.

### 5.1. Writing to `ByteArrayOutputStream`

`ByteArrayOutputStream` is an `OutputStream` that accumulates data in memory. You can use it when an API requires a stream, yet the final result still needs to be a byte array:

```java
import java.io.ByteArrayOutputStream;

byte[] jsonBytes;
try (ByteArrayOutputStream output = new ByteArrayOutputStream()) {
    mapper.writeValue(output, product);
    jsonBytes = output.toByteArray();
}
```

`ByteArrayOutputStream.close()` does not discard written data; `toByteArray()` can still retrieve the content after closing. However, when the goal is simply to get a byte array from an object, `writeValueAsBytes()` is more concise and is usually the direct choice.

### 5.2. Not closing streams managed by a framework

Some output streams are managed by the caller, such as an HTTP response stream or a stream in a larger pipeline. If you pass that stream directly into `mapper.writeValue(output, value)`, the default auto-close behavior may close the stream before the framework finishes the response or writes subsequent data.

In this case, create a `JsonGenerator`, disable `AUTO_CLOSE_TARGET` before writing, and then let the mapper write through the generator:

```java
import com.fasterxml.jackson.core.JsonEncoding;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.OutputStream;

public void writeWithoutClosing(OutputStream output,
                                Object value,
                                ObjectMapper mapper) throws IOException {
    try (JsonGenerator generator = mapper.getFactory()
            .createGenerator(output, JsonEncoding.UTF8)) {

        generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
        mapper.writeValue(generator, value);
    }
}
```

Here, `try-with-resources` closes the generator to finalize and flush the content. Because `AUTO_CLOSE_TARGET` is disabled, that operation does not close the external `OutputStream`. The application or framework that owns the stream remains responsible for closing it at the proper time.

Configure the feature before the generator writes data. If this behavior is needed in multiple places, you can create a separate preconfigured factory rather than unexpectedly mutating a shared factory.

### 5.3. Distinguishing `flush()` and `close()`

- `flush()` pushes buffered data down to the output target, without terminating the generator.
- `close()` finalizes the generator and releases resources owned by the generator; depending on the `AUTO_CLOSE_TARGET` feature, it may also close the target stream.
- Closing a generator that has not properly closed JSON objects/arrays can result in incomplete output or errors depending on state and implementation.

You should not call `close()` on a response stream merely to ensure JSON has been written. Manage generator and stream lifecycles according to their proper owner.

## 6. Writing JSON to `Writer`

`Writer` is a suitable choice when the application already has a character stream and wants to decide the charset when creating the writer:

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path outputPath = Path.of("build", "output", "product.json");
Files.createDirectories(outputPath.getParent());

try (BufferedWriter writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    mapper.writeValue(writer, product);
}
```

Unlike `OutputStream`, `Writer` already operates at the character layer. The charset is decided when creating the writer; Jackson writes JSON characters to that writer. If the writer uses UTF-8, the resulting file is UTF-8 text.

For a `Writer` managed by another component, also pay attention to the generator's auto-close target behavior. You can apply the same approach of using `JsonGenerator` and disabling `AUTO_CLOSE_TARGET` before passing the generator to `mapper.writeValue(generator, value)`.

## 7. Using `JsonGenerator` when you want direct control over JSON structure

`ObjectMapper.writeValue...()` methods are suitable when the data already resides in a Java object. If the application reads data incrementally or wants to write a JSON document step-by-step without creating intermediate objects, use Jackson Core's `JsonGenerator`.

```java
import com.fasterxml.jackson.core.JsonEncoding;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.IOException;
import java.io.OutputStream;

public void writeManually(OutputStream output) throws IOException {
    JsonFactory factory = new JsonFactory();

    try (JsonGenerator generator =
                 factory.createGenerator(output, JsonEncoding.UTF8)) {
        generator.writeStartObject();
        generator.writeStringField("id", "P-100");
        generator.writeStringField("name", "Mechanical Keyboard");
        generator.writeNumberField("quantity", 12);
        generator.writeBooleanField("available", true);

        generator.writeArrayFieldStart("tags");
        generator.writeString("office");
        generator.writeString("hardware");
        generator.writeEndArray();

        generator.writeEndObject();
    }
}
```

The generator handles braces, commas, quotes, and string escaping automatically. You should not concatenate JSON manually using the `+` operator because data may contain characters needing escaping, null values, or nested structures.

For large data, the generator enables incremental writing. The application does not need to keep the entire JSON text or the entire data tree in memory. In return, the application must ensure the opening and closing order of objects and arrays is accurate.

## 8. Comparing ways to write JSON

| API | Result/target type | Encoding | Key characteristics |
|---|---|---|---|
| `writeValueAsString(value)` | `String` | Java character string | Convenient for APIs needing JSON text; holds entire result in memory |
| `writeValueAsBytes(value)` | `byte[]` | UTF-8 | Convenient for binary transport, hashing, or APIs needing a byte array; holds entire result in memory |
| `writeValue(file, value)` | `File` | UTF-8 | Writes directly to file, manages generator/stream automatically |
| `writeValue(outputStream, value)` | `OutputStream` | UTF-8 | Writes directly to stream; closes target on completion by default |
| `writeValue(writer, value)` | `Writer` | Determined by writer | Writes characters to an existing writer |
| `JsonGenerator` | `OutputStream` or `Writer` | According to generator target | Direct control over tokens and write order |

Choosing based on the final target typically avoids an unnecessary conversion step:

- The application needs to return JSON text to an internal API: use `writeValueAsString()`.
- An API needs a UTF-8 byte payload: use `writeValueAsBytes()`.
- You want to save an object as a file: use `writeValue(File, ...)`.
- You already have a stream and want to write sequentially: use `writeValue(OutputStream, ...)`, while clearly determining who owns the stream.
- You need per-token control or to process very large data: use `JsonGenerator`.

## 9. Pretty printing and serialization configuration

You can reuse an `ObjectWriter` to write indented JSON to multiple target types:

```java
import com.fasterxml.jackson.databind.ObjectWriter;

ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

String jsonText = prettyWriter.writeValueAsString(product);
byte[] jsonData = prettyWriter.writeValueAsBytes(product);
```

`ObjectWriter` has overloads for writing to files, streams, and writers similar to the mapper. Creating a dedicated writer keeps the formatting configuration for a specific purpose without changing the mapper's global configuration.

In addition to pretty printing, the JSON result is also influenced by serializers and settings such as:

- Property names and annotations such as `@JsonProperty`.
- Rules for including null values in output.
- How dates/times and numeric types are written.
- Property order if the application enables sorting or declares an explicit order.
- Modules supporting additional data types, such as Java Time.

If the API contract requires a stable format, configure and test those rules explicitly. Do not depend on unspecified defaults or incidental field ordering of a serializer.

For example, when properties with null values need to be omitted, you can configure the mapper with `JsonInclude`:

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper apiMapper = new ObjectMapper();
apiMapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

This is a mapper configuration and should be completed before using the mapper for multiple requests. If only one output type needs different rules, consider creating a dedicated writer/configuration or using annotations appropriate to the model.

## 10. Special data cases

### 10.1. `null` values

When writing a null reference at the root level:

```java
String json = mapper.writeValueAsString(null);
// Result: "null"
```

This is valid JSON null, not an empty string and not the absence of output. Distinguish these three cases when designing an API:

```text
null   -> there is a JSON value, whose value is null
""     -> empty JSON string if quoted as ""
no body -> no JSON document was sent
```

### 10.2. Collections and arrays

Jackson can write a collection or array as a JSON array:

```java
List<String> names = List.of("An", "Binh", "Chi");
String json = mapper.writeValueAsString(names);
// ["An","Binh","Chi"]
```

There is no need to write a manual loop to join commas. Databind handles the collection and its elements via their corresponding serializers.

### 10.3. Dates and times

`java.time` types typically require Jackson 2.x's Java Time module. If the project uses `LocalDate`, `LocalDateTime`, or `Instant`, add the corresponding module and register it before serialization:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
```

The JSON representation of dates and times also depends on timestamp/format settings. If the contract requires an ISO string or a specific pattern, configure it explicitly with features or annotations rather than relying on defaults.

## 11. Common errors when writing JSON

| Symptom | Cause to check | Resolution |
|---|---|---|
| No serializer found for data type | Data type lacks a matching serializer or module is missing | Check property type, modules, and annotations |
| File is not created | Parent directory does not exist or process lacks write permission | Create directories and check access permissions |
| File contains only partial content after an error | Serialization or I/O failed mid-write | Inspect exception; for critical files, write to a temp file then replace |
| HTTP response closed prematurely | `writeValue(OutputStream, ...)` closes target by default | Use a generator with `AUTO_CLOSE_TARGET` disabled and let the framework own the stream |
| Vietnamese text corrupted when reading bytes | Default charset used or mismatched charset | Use UTF-8 explicitly on both write and read sides |
| Overly large JSON causes memory pressure | Holding entire `String`/`byte[]` in memory | Write directly to stream using mapper or generator |
| Output has unexpected formatting | Pretty printer, annotations, or serialization features | Check mapper/writer configuration and JSON contract |
| Dates/times formatted incorrectly | Missing module or unsuitable Java Time config | Register module and specify format explicitly |

When handling errors, preserve the root cause in logs or the exception chain. Avoid logging the entire payload if the JSON may contain tokens, personal information, or sensitive data.

## 12. A comprehensive example with multiple write targets

The following code shows how the same object can be written to different targets without modifying the input data:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class JsonOutputExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Map<String, Object> order = Map.of(
                "orderId", "ORD-2026-001",
                "customer", "An",
                "total", 125.50,
                "paid", true
        );

        // 1. String
        String jsonText = mapper.writeValueAsString(order);

        // 2. UTF-8 byte array
        byte[] jsonBytes = mapper.writeValueAsBytes(order);
        String decoded = new String(jsonBytes, StandardCharsets.UTF_8);

        // 3. File
        Path file = Path.of("build", "output", "order.json");
        Files.createDirectories(file.getParent());
        mapper.writeValue(file.toFile(), order);

        // 4. OutputStream
        Path streamFile = Path.of("build", "output", "order-stream.json");
        try (OutputStream output = Files.newOutputStream(streamFile)) {
            mapper.writeValue(output, order);
        }

        System.out.println(jsonText);
        System.out.println(decoded);
    }
}
```

The example uses `throws Exception` to keep the illustration brief. In application code, declare and handle specific error types appropriate to the layer performing I/O. If the `OutputStream` is managed by a framework or another component, apply the approach of creating a generator and disabling auto-close as shown in section 5.2.

## 13. Takeaways when choosing a JSON writing API

`ObjectMapper` provides convenient APIs to write an object to `String`, `byte[]`, file, stream, or writer. `String` and `byte[]` hold the entire result in memory; files and streams allow writing directly to the destination. Jackson's `byte[]` is UTF-8 JSON, while `Writer` uses the charset decided when creating the writer.

The most important thing to watch when writing to a stream is resource ownership: `writeValue(OutputStream, ...)` closes the target on completion by default. If the stream belongs to a framework or needs further use, manage the generator explicitly and disable `AUTO_CLOSE_TARGET`. When data is large or per-token control is required, `JsonGenerator` enables sequential writing without holding the entire JSON text in memory.
