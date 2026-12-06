# Reading JSON from String, byte array, file, and input stream

Jackson provides multiple ways to read JSON through `ObjectMapper.readValue(...)`. The data may already reside in a Java string, a byte array, a file, or an `InputStream` receiving data from the network or another source. These overloads can all produce the same target object type, but they differ in how data is fed into the parser, how encoding is handled, memory cost, and resource ownership.

Choosing the right input source helps avoid unnecessary data copies, handle large files better, and manage stream closing clearly.

## 1. Preparing ObjectMapper

The examples in this lesson use the `User` class as the target type:

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

A corresponding JSON payload:

```json
{
  "id": 42,
  "name": "An"
}
```

Creating a mapper:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
```

In real applications, you should configure the mapper and register the required modules at startup, then reuse the mapper. There is no need to create a new `ObjectMapper` for every request. Once the mapper is used across multiple threads, avoid modifying its global configuration arbitrarily; if different threads need different reading configurations, you can create an `ObjectReader` with its own configuration.

## 2. Reading JSON from String

When JSON is already a Java string, use the overload that takes a `String`:

```java
String json = """
    {
      "id": 42,
      "name": "An"
    }
    """;

User user = mapper.readValue(json, User.class);

System.out.println(user.getId());
System.out.println(user.getName());
```

`readValue(String, Class<T>)` accepts JSON content as characters and maps it to the target type. This approach is convenient when:

- The JSON is constructed programmatically.
- A test needs to pass a short payload directly.
- The application already received JSON as a string from an API or an upstream processing layer.
- The content needs to be logged or inspected as text before mapping.

### 2.1. String is already text, not bytes

A Java `String` holds a sequence of characters. If the original data came from bytes of an HTTP request, file, or message broker, an earlier layer must have already decoded those bytes into characters.

When converting bytes to a `String` yourself, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] bytes = Files.readAllBytes(Path.of("user.json"));
String json = new String(bytes, StandardCharsets.UTF_8);

User user = mapper.readValue(json, User.class);
```

You should not write `new String(bytes)` without specifying a charset, because the program will use the environment's default charset. The same sequence of bytes can be interpreted as different text on machines with different configurations.

If you already have a byte array, it is usually better to pass the byte array directly to Jackson instead of creating an intermediate `String`.

## 3. Reading JSON from byte array

Use the overload taking `byte[]` when data has already been read into memory as bytes:

```java
import java.nio.charset.StandardCharsets;

byte[] jsonBytes = """
    {
      "id": 42,
      "name": "An"
    }
    """.getBytes(StandardCharsets.UTF_8);

User user = mapper.readValue(jsonBytes, User.class);
```

A byte array is suitable when:

- An HTTP client or message consumer already provides the payload as bytes.
- The application needs to keep the raw data to compute a checksum, store it, or process it further.
- The payload is moderate in size and already resides in memory.

### 3.1. How does Jackson handle byte encoding?

When given a byte array or a byte source such as an `InputStream`, Jackson can detect the JSON's Unicode encoding from a BOM or the initial byte pattern. Encodings supported by the parser include UTF-8, UTF-16, and UTF-32 with their respective byte orders.

However, for JSON exchanged between systems, **UTF-8 is the recommended choice**. This is the encoding required by JSON interoperability for data exchanged between systems. Therefore, when creating a byte array:

```java
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
```

When writing files or sending requests, you should also standardize on UTF-8 rather than relying on the machine's default charset.

### 3.2. No need to convert a byte array to a String before reading

The following two approaches can produce the same result:

```java
User first = mapper.readValue(jsonBytes, User.class);

String json = new String(jsonBytes, StandardCharsets.UTF_8);
User second = mapper.readValue(json, User.class);
```

The first approach avoids the intermediate step of decoding bytes into a `String`. For large payloads, that conversion step can increase memory usage and create an extra copy of the data.

## 4. Reading JSON directly from File

If the data resides in a file, you can pass a `File` object directly:

```java
import java.io.File;
import java.io.IOException;

File file = new File("data/user.json");

User user = mapper.readValue(file, User.class);
```

Or use `Path` to represent the path and open an `InputStream`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data/user.json");

try (InputStream input = Files.newInputStream(path)) {
    User user = mapper.readValue(input, User.class);
    System.out.println(user.getName());
}
```

The overload taking `File` keeps the source code concise. Using `Path` and `InputStream` is more flexible when the application needs to open the file with a custom flow, check access permissions, or integrate with NIO APIs.

When reading a file as bytes, Jackson performs encoding detection on the byte source. There is no need to read the entire file into a `String` before calling `readValue`.

## 5. Reading JSON from InputStream

`InputStream` represents a byte source. It can come from a file, HTTP response, socket, classpath resource, memory, or a storage service.

Example of reading from a stream:

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

String json = """
    {
      "id": 42,
      "name": "An"
    }
    """;

byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

try (ByteArrayInputStream input = new ByteArrayInputStream(bytes)) {
    User user = mapper.readValue(input, User.class);
    System.out.println(user.getName());
}
```

In real applications, the source is typically a file or a response body:

```java
try (InputStream input = httpResponse.body()) {
    User user = mapper.readValue(input, User.class);
}
```

The example above illustrates reading the body from an API; the concrete type of `httpResponse` depends on the HTTP client used by the application.

### 5.1. Why use InputStream?

Compared to reading an entire file into a byte array or `String` first, `InputStream` allows Jackson to consume data directly from the byte source. The application does not need to create an additional full copy of the content just to begin parsing.

However, two concepts must be distinguished:

- **Streaming source reading:** the parser pulls bytes from the `InputStream` as needed.
- **Data binding into objects:** Jackson still must instantiate the target Java object and child objects according to the mapped data.

Therefore, passing a large file via `InputStream` does not mean the entire data binding process always uses constant memory. If the JSON contains an array of millions of elements and the application maps the entire array into a `List<User>`, the list and its objects still occupy corresponding memory.

When you need to process very large data without holding the entire result in memory, consider the Jackson Core streaming API to read token by token and process each record individually.

### 5.2. Managing InputStream lifecycle

When reading with `ObjectMapper.readValue`, Jackson creates a parser to read the source. The parser is closed after the read operation; whether the parser closes the underlying source depends on the `AUTO_CLOSE_SOURCE` configuration of `JsonFactory`. This feature is enabled by default in standard configurations, so the passed-in `InputStream` is usually closed along with the parser.

The clearest way to express resource ownership is using try-with-resources:

```java
try (InputStream input = Files.newInputStream(path)) {
    User user = mapper.readValue(input, User.class);
}
```

This construct indicates that the code owns the stream and guarantees the stream is closed upon exiting the block, even if parsing throws an exception. Closing it again after the parser has already closed it is usually safe for standard streams.

If an application API passes in a stream that the caller needs to continue using after reading, ownership must be clearly agreed upon. You can configure `StreamReadFeature.AUTO_CLOSE_SOURCE` on `JsonFactory` so the parser does not automatically close the source, or use a wrapper that prevents the close operation from propagating to the underlying source. Only disable auto-close when the contract between caller and reader specifies who is responsible for closing the stream; otherwise, resource leaks can easily occur.

## 6. Reading JSON from Reader

`Reader` provides already-decoded characters, unlike `InputStream` which provides bytes. Use the overload taking `Reader` when the application already has a character source or wants to control the charset at the file-opening step:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data/user.json");

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    User user = mapper.readValue(reader, User.class);
}
```

Key differences:

| Source | Data Jackson receives | Who handles encoding? |
|---|---|---|
| `String` | Java characters | Already decoded before calling Jackson |
| `Reader` | Java characters | The `Reader` determines the charset when reading bytes |
| `byte[]` | Bytes | Jackson detects encoding from the data |
| `InputStream` | Bytes | Jackson detects encoding from the data |
| `File` | Bytes from file | Jackson's parser handles encoding |

If using a `Reader`, Jackson cannot infer the file's original encoding because the `Reader` has already converted bytes into characters. Therefore, choose the charset explicitly when creating the `Reader`, such as `StandardCharsets.UTF_8`.

## 7. Reading generic types and collections from any source

A common issue when reading JSON is a target type with generics:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Bình"}
]
```

If you call:

```java
List<User> users = mapper.readValue(json, List.class);
```

Java type erasure causes Jackson to know only that the target type is `List`, without knowing the elements should be `User`. Elements are typically created as generic maps instead of `User`.

Use `TypeReference` to preserve generic type information:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import java.util.List;

List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
```

This approach also works with a byte array or `InputStream`:

```java
List<User> usersFromBytes = mapper.readValue(
    jsonBytes,
    new TypeReference<List<User>>() {}
);

try (InputStream input = Files.newInputStream(path)) {
    List<User> usersFromFile = mapper.readValue(
        input,
        new TypeReference<List<User>>() {}
    );
}
```

If the target type is determined dynamically at runtime, you can construct a `JavaType`:

```java
import com.fasterxml.jackson.databind.JavaType;

JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, userListType);
```

For a map with specific key and value types:

```java
JavaType userMapType = mapper.getTypeFactory()
    .constructMapType(Map.class, String.class, User.class);

Map<String, User> usersByCode = mapper.readValue(json, userMapType);
```

Nested types can be combined using `TypeReference` or `JavaType`, for example `Map<String, List<User>>`. The key point is providing the complete target type so Jackson creates the right object structure.

## 8. Reading into JsonNode when you do not want to define a Java class yet

The application does not always know the JSON structure in advance. When you need to inspect a few fields, process heterogeneous data, or choose a target type after reading metadata, you can use the `JsonNode` tree model:

```java
import com.fasterxml.jackson.databind.JsonNode;

JsonNode root = mapper.readTree(json);

long id = root.path("id").asLong();
String name = root.path("name").asText();

System.out.println(id + " - " + name);
```

`path("field")` returns an empty node when the field does not exist, helping avoid null errors during chained access. However, `asLong()` or `asText()` can return default values if the node does not have the expected type; when data requires strict validation, check `isNumber()`, `isTextual()`, `isMissingNode()`, or `isNull()` before converting.

You can read a tree from a byte array or stream following the same idea:

```java
JsonNode fromBytes = mapper.readTree(jsonBytes);

try (InputStream input = Files.newInputStream(path)) {
    JsonNode fromFile = mapper.readTree(input);
}
```

The tree model is flexible, but it keeps the entire JSON tree in memory. For very large documents, consider a streaming parser instead of building a `JsonNode` for the entire content.

## 9. Choosing an overload by data source

| Available source | Method call | When to use |
|---|---|---|
| JSON string | `readValue(json, User.class)` | Payload is already a `String`, commonly used in tests or for small data |
| Byte array | `readValue(bytes, User.class)` | HTTP/message payload is already available as bytes |
| File | `readValue(file, User.class)` | Direct file reading with a convenient API |
| InputStream | `readValue(input, User.class)` | Reading from network, file, socket, or another byte source |
| Reader | `readValue(reader, User.class)` | Already have a character source with controlled charset |
| JsonParser | `readValue(parser, User.class)` | Manually controlling the parser/tokens or reading part of a stream |
| Any suitable source | `readTree(source)` | Want to read JSON into a tree rather than binding to a concrete class |

A practical rule of thumb:

- Small payload already available as text: use `String`.
- Payload already available as bytes: pass the byte array directly.
- Standard file reading: use `File` or `InputStream`.
- Reading from network or a continuous source: use `InputStream`.
- Need to control charset before parsing: use `Reader`.
- Dynamic JSON structure: use `JsonNode`.
- Large data requiring incremental processing: use the streaming API.

## 10. Common errors when reading JSON

### 10.1. Malformed JSON syntax

For example, JSON with a trailing comma:

```json
{
  "id": 42,
  "name": "An",
}
```

Standard JSON does not allow a comma after the last element. Jackson may throw a `JsonParseException`, usually with position information such as line and column to help locate the error.

### 10.2. Valid JSON that cannot be mapped to the target type

For example, the `id` field contains a string that cannot be converted to a number under the current configuration:

```json
{
  "id": "not-a-number",
  "name": "An"
}
```

This is a data binding issue and can lead to a `JsonMappingException` or a corresponding subtype. The JSON may be syntactically valid but incompatible with the expected Java type.

### 10.3. Wrong generic type

Reading a JSON array with `List.class` loses the element type. Use `TypeReference<List<User>>` or `JavaType` to supply the full type.

### 10.4. Using the default charset

Converting bytes to a `String` using `new String(bytes)` can cause character corruption in other environments. Use `StandardCharsets.UTF_8` or let Jackson read the bytes directly.

### 10.5. Loading an overly large source into memory

`Files.readAllBytes` and `Files.readString` load the entire content into memory before parsing. If the file is large, prefer `File`/`InputStream`. If the resulting structure itself is also very large, process by tokens instead of binding everything into a single collection.

### 10.6. Forgetting resource management

Failing to close streams can leak file descriptors or connections. Use try-with-resources when the code opens and owns the stream; if the stream is managed by another layer, clearly agree on who is responsible for closing it and configure auto-close accordingly.

### 10.7. Swallowing exceptions and returning null

You should not catch all exceptions and silently return `null`. Doing so turns syntax errors, I/O errors, and structural errors into a hard-to-diagnose missing-data state. Handle exceptions at the appropriate layer, enrich with data source context, and preserve the root cause.

## 11. Notes when reading untrusted JSON

JSON is a common interchange format, yet it is still external input. The application should:

- Limit request/file size and processing time according to system requirements.
- Validate data after binding, especially required fields, numeric bounds, and business data.
- Do not enable polymorphic default typing broadly for untrusted data.
- If supporting polymorphic types, restrict allowed subtypes using an allowlist.
- Keep Jackson updated to versions with security patches appropriate for the framework's major line.

Successful parsing only proves the data can be read under the current configuration; it does not prove the data is valid for business rules or safe to use.

## 12. Takeaways

- `readValue(String, ...)` is used when JSON is already in character form; `readValue(byte[], ...)` is used when data is already in byte form.
- `readValue(File, ...)` and `readValue(InputStream, ...)` allow reading a byte source without first creating a full string or byte array in application code.
- `Reader` provides decoded characters; specify the charset explicitly when opening the source, typically UTF-8.
- Use `TypeReference` or `JavaType` to read generic collections/maps.
- Use `readTree` when flexible JSON inspection is needed; use Core streaming when very large data must be processed incrementally.
- Manage stream lifecycles explicitly, distinguish syntax errors from mapping errors, and always validate data after reading.
