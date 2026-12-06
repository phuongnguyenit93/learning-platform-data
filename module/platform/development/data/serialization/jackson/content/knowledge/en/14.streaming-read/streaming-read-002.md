# Initializing a Parser from Byte and Character Sources

Jackson Core provides `JsonParser` to read JSON token by token. Before the parser can read the first token, the application must supply the input data. That data may come from a file, a network stream, a byte array, a `Reader`, or a Java string.

The distinction to keep in mind is **byte sources** versus **character sources**:

- Byte sources (`InputStream`, `byte[]`, `File`, `URL`) contain encoded bytes. Jackson needs to determine or detect the encoding to decode the JSON.
- Character sources (`Reader`, `char[]`, `String`) are already decoded into Java characters. Charset selection happened before the parser received the data.

Choosing the right `JsonFactory.createParser()` overload helps the application stream large data, preserve the correct encoding, and manage resource lifecycles clearly.

## 1. JsonFactory and JsonParser

`JsonFactory` is the factory in Jackson Core responsible for creating parsers to read JSON and generators to write JSON. `JsonParser` reads the data source sequentially and provides tokens such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, `VALUE_NUMBER_INT`, and `END_OBJECT`.

Example of initializing a parser from a JSON string:

```java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser("{\"id\":25,\"name\":\"An\"}")) {
    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        System.out.println(token);
    }
}
```

For applications already using `ObjectMapper`, you can obtain the factory from the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
JsonFactory factory = mapper.getFactory();
```

This is usually the right choice when you want to use the same `JsonFactory` and parser settings that the mapper is using. Configure the factory before sharing it across components.

### 1.1. General Processing Flow

```text
Data source
   |
   +-- byte source: InputStream / byte[] / File
   |       |
   |       +-- Jackson detects or handles encoding
   |
   +-- character source: Reader / char[] / String
           |
           +-- characters already decoded beforehand
   |
   v
JsonFactory.createParser(...)
   |
   v
JsonParser
   |
   +-- nextToken()
   +-- read field names and values
   +-- skipChildren() when skipping nested structures
   |
   v
Close parser and release resources
```

The parser does not need to know whether the data came from a file or the network. Once created, token-reading code is essentially the same; the differences lie in the parser-creation overload, encoding, and data source ownership.

## 2. Creating a Parser from Byte Sources

Byte sources are suitable when reading files, HTTP bodies, message queues, or binary data received from another system. Common APIs include:

| Source | Overload |
|---|---|
| Byte stream | `createParser(InputStream)` |
| File | `createParser(File)` |
| URL | `createParser(URL)` |
| Byte array | `createParser(byte[])` |
| Region in byte array | `createParser(byte[], offset, length)` |

For byte sources, Jackson can detect the JSON encoding from the leading input bytes. Jackson Core supports detecting common Unicode encodings such as UTF-8, UTF-16, and UTF-32. For JSON exchange between systems, UTF-8 is the standard and recommended choice in practice.

### 2.1. Creating a Parser from InputStream

Example reading JSON from a file through an `InputStream`:

```java
Path path = Path.of("data/users.json");
JsonFactory factory = new JsonFactory();

try (InputStream input = Files.newInputStream(path);
     JsonParser parser = factory.createParser(input)) {

    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        if (token == JsonToken.FIELD_NAME) {
            System.out.println("Field: " + parser.currentName());
        } else if (token.isScalarValue()) {
            System.out.println("Value: " + parser.getText());
        }
    }
}
```

`createParser(input)` accepts the byte stream directly. Jackson reads data from the stream and converts it into tokens as the program calls `nextToken()`. There is no need to read the entire file into a `String` first.

In the example, both `InputStream` and `JsonParser` are inside `try-with-resources`. By default, the parser may close the source automatically when the parser is closed; closing the stream again in the outer scope is safe for standard Java streams. Source ownership and auto-close configuration are explained in the resource management section.

### 2.2. Creating a Parser Directly from File

If the data resides in a file, you can pass a `File`:

```java
File file = Path.of("data/orders.json").toFile();

try (JsonParser parser = factory.createParser(file)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
```

The `File` overload keeps the code concise because Jackson opens the byte source itself. When the parser closes, the resource opened by the factory is closed according to the default auto-close policy.

Do not confuse this overload with `createParser(String)`. `File` represents a file to read; `String` represents JSON content in memory.

### 2.3. Creating a Parser from a Byte Array

If the data is already in a `byte[]`, you can create a parser directly:

```java
byte[] jsonBytes = Files.readAllBytes(Path.of("data/user.json"));

try (JsonParser parser = factory.createParser(jsonBytes)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
```

Jackson detects the encoding from the byte array based on its content. The overload taking `offset` and `length` lets you parse only a slice of the array:

```java
try (JsonParser parser = factory.createParser(
        jsonBytes,
        startOffset,
        jsonLength)) {
    // Read JSON within the selected region
}
```

The `startOffset` and `jsonLength` values must stay within the array bounds and delimit a valid JSON document. This is useful when a protocol frames data inside a larger buffer.

Note: `byte[]` already holds all data on the heap. The parser still reads tokens sequentially, but loading an entire file into an array is not streaming from an external source. For large files or long HTTP bodies, prefer `InputStream`.

### 2.4. Creating a Parser from a URL

Jackson provides an overload taking a `URL`:

```java
URL url = URI.create("https://example.com/data.json").toURL();

try (JsonParser parser = factory.createParser(url)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
```

This overload lets the factory open the source from the URL. In production applications, if you need to configure timeouts, authentication, headers, proxies, or retries, you should typically create a `URLConnection`/HTTP client yourself, obtain the `InputStream` from the response, and pass the stream to the parser. That approach gives the application explicit control over connections and the HTTP lifecycle.

Do not use the `URL` parser as a full substitute for an HTTP client. Creating a parser does not provide appropriate timeout, authentication, or retry policies for an application.

## 3. Encoding of Byte Sources

A byte stream contains bytes, not Java characters. Before interpreting text, it is necessary to know which charset encoded the bytes.

For byte sources, Jackson has a mechanism to detect the Unicode encoding of JSON from the leading input bytes. This lets the parser read documents encoded in UTF-8, UTF-16, or UTF-32 in supported forms.

For example, if a file is written in UTF-8:

```java
try (InputStream input = Files.newInputStream(Path.of("data.json"));
     JsonParser parser = factory.createParser(input)) {
    // Jackson handles byte input and encoding
}
```

You do not need to convert bytes to a `String` manually just to specify UTF-8. Passing the byte stream directly to the parser lets Jackson handle decoding and streaming reads.

### 3.1. BOM and Encoding Detection

Some text documents start with a BOM (Byte Order Mark), which can help identify the encoding or byte order. Jackson can handle supported BOMs when reading byte sources. However, do not rely on a BOM as the sole way to determine charset across all protocols or data sources.

For JSON APIs, standardize on UTF-8 at both ends of communication. If a source system uses a different charset, know the encoding explicitly via the source's contract or metadata.

### 3.2. Avoid Converting Bytes to String Without an Explicit Charset

Avoid writing:

```java
String json = new String(bytes);
JsonParser parser = factory.createParser(json);
```

The `new String(bytes)` constructor uses the JVM's default charset, which can vary across runtime environments. If you must convert bytes to a string first, specify the charset explicitly:

```java
String json = new String(bytes, StandardCharsets.UTF_8);
try (JsonParser parser = factory.createParser(json)) {
    // Read content
}
```

However, if the goal is to read JSON from a byte source, passing `byte[]` or `InputStream` directly is usually better. It avoids creating a large string copy and preserves the parser's encoding handling.

## 4. Creating a Parser from Character Sources

Character sources have already been decoded into Java characters before Jackson receives the data. Common overloads:

| Source | Overload |
|---|---|
| Reader | `createParser(Reader)` |
| String | `createParser(String)` |
| Character array | `createParser(char[])` |
| Region in character array | `createParser(char[], offset, length)` |

With these sources, Jackson can no longer choose the charset for the original bytes. If the data originally came from a file or the network, the application is responsible for decoding bytes to characters before creating the `Reader`.

### 4.1. Creating a Parser from Reader

Example reading a UTF-8 text file via a `Reader`:

```java
Path path = Path.of("data/users.json");

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
     JsonParser parser = factory.createParser(reader)) {

    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        if (token == JsonToken.FIELD_NAME) {
            System.out.println(parser.currentName());
        }
    }
}
```

`Files.newBufferedReader(path, StandardCharsets.UTF_8)` has already decoded the file's bytes into characters. `JsonParser` only receives characters from the `Reader`, so the encoding must be chosen accurately when opening the reader.

`Reader` is useful when the application already has a character source, such as a `StringReader`, a reader from another library, or an already-decoded text stream.

### 4.2. Creating a Parser from String

If the JSON is already a Java string:

```java
String json = """
    {
      "id": 25,
      "name": "An"
    }
    """;

try (JsonParser parser = factory.createParser(json)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
```

`createParser(String)` parses the string's content. It does not open a file named by that string, nor does it interpret the string as a URL.

This is a very easy mistake to make:

```java
factory.createParser("data/users.json");
```

The snippet above tells Jackson to parse the literal characters `data/users.json` as JSON content; it does not read a file. To read a file, pass a `File`, a `Path` via `InputStream`, or a `Reader`.

### 4.3. Creating a Parser from a Char Array

If the data is already in a `char[]`, you can pass it directly:

```java
char[] jsonChars = json.toCharArray();

try (JsonParser parser = factory.createParser(jsonChars)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
```

You can also parse only a slice:

```java
try (JsonParser parser = factory.createParser(
        jsonChars,
        start,
        length)) {
    // Read the selected character region
}
```

The offset and length must be valid, and the selected region must contain a complete JSON document. `char[]` can be useful when an upstream component has already processed text and holds the data as a character array.

## 5. Choosing InputStream or Reader?

Both approaches create a parser and read tokens, but they differ in where encoding is handled.

| Criterion | InputStream | Reader |
|---|---|---|
| Input data | Bytes | Java characters |
| Encoding | Jackson handles encoding of the byte source | The component creating the Reader already chose the charset and decoded it |
| Best suited for | Byte-based files/network/bodies/messages | Already-decoded text sources or when an application-level charset is required |
| Streaming | Yes, reads incrementally from the stream | Yes, reads incrementally from the reader |
| Main risk | Incorrect encoding or byte source | Reader created with the wrong charset or data already decoded incorrectly |

If you have a byte source and want Jackson to handle supported encodings automatically, use `InputStream`. If the application already has a `Reader` with a charset determined by a protocol or configuration, use `Reader`.

### 5.1. When an Application-Specified Charset Is Required

Sometimes a protocol or legacy file specifies an explicit charset. In that case, create a `Reader` with the designated charset:

```java
Charset charset = StandardCharsets.UTF_8;

try (InputStream input = Files.newInputStream(path);
     Reader reader = new InputStreamReader(input, charset);
     JsonParser parser = factory.createParser(reader)) {
    // Read tokens
}
```

Here, `InputStreamReader` is responsible for converting bytes to characters using UTF-8. The parser cannot re-detect the original charset because it only receives characters.

If the data is not allowed to replace malformed bytes with replacement characters, you can configure a `CharsetDecoder` to report errors:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try (InputStream input = Files.newInputStream(path);
     Reader reader = new InputStreamReader(input, decoder);
     JsonParser parser = factory.createParser(reader)) {
    // Invalidly encoded data will be reported as an error during decoding
}
```

This approach fits when data must be strictly validated against an agreed-upon charset.

## 6. Managing the Lifecycle of Parser and Data Source

`JsonParser` implements `Closeable`. After reading completes or when an error occurs, close the parser to release internal buffers and resources.

```java
try (JsonParser parser = factory.createParser(input)) {
    // Read JSON
}
```

Jackson provides `StreamReadFeature.AUTO_CLOSE_SOURCE`. This feature is enabled by default in standard configurations; when the parser closes, the source may be closed along with it. The source can be an `InputStream` or `Reader` passed into the parser.

### 6.1. When the Parser Owns the Source

If the application creates a stream solely for the parser to use, leaving auto-close at its default is reasonable:

```java
try (JsonParser parser = factory.createParser(
        Files.newInputStream(Path.of("data.json")))) {
    // Read JSON
}
```

When the parser closes, the stream managed by the factory/parser will be closed according to the auto-close policy. In production code, if you need to guarantee the stream closes even if creating the parser throws an error, manage the stream in an outer `try-with-resources`.

### 6.2. When the Source Is Managed by Another Component

If an `InputStream` is passed from a servlet container, framework, message consumer, or another component and the caller must retain responsibility for closing the source, you can disable auto-close on the factory:

```java
JsonFactory factory = JsonFactory.builder()
    .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
    .build();
```

In that case, closing the parser still releases the parser's internal resources without closing the source automatically. The component owning the stream must close it at the proper point in its lifecycle.

The feature is configured on the factory and affects parsers created from that factory. If an application has both parser-owned sources and framework-owned sources, organize factories or resource management consistently to avoid closing the wrong stream.

### 6.3. Closing the Parser vs. Closing the Source

Distinguish between:

- Closing the parser: releases internal resources, buffers, and parser state.
- Closing the source: closes the underlying `InputStream` or `Reader`.

`AUTO_CLOSE_SOURCE` decides whether the parser also closes the source. Even if the source is not owned by the parser, the application should still close the parser when done.

## 7. Token Reading Is Identical Across All Source Types

Once a parser is created, token-reading code does not depend on whether the parser was created from a byte stream or a character reader.

Example of reading an object and extracting `id` and `name`:

```java
static void readUser(JsonParser parser) throws IOException {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new JsonParseException(parser, "Expected a JSON object");
    }

    Long id = null;
    String name = null;

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new JsonParseException(parser, "Unexpected end of JSON object");
        }
        if (token != JsonToken.FIELD_NAME) {
            throw new JsonParseException(parser, "Expected a field name");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();
        if (valueToken == null) {
            throw new JsonParseException(parser, "Missing field value");
        }

        if ("id".equals(fieldName) && valueToken.isNumeric()) {
            id = parser.getLongValue();
        } else if ("name".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            name = parser.getText();
        } else {
            parser.skipChildren();
        }
    }

    System.out.println("id=" + id + ", name=" + name);
}
```

You can call this same method with a parser from an `InputStream`:

```java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = factory.createParser(input)) {
    readUser(parser);
}
```

Or from a `Reader`:

```java
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
     JsonParser parser = factory.createParser(reader)) {
    readUser(parser);
}
```

This shows that source creation and token processing are two separate responsibilities. You can swap data sources without rewriting the token-processing logic.

## 8. Combining a Parser with ObjectMapper

`ObjectMapper` can read directly from many source types, but sometimes an application wants to create the parser itself to control the token flow and then map individual parts into POJOs.

For example, a file containing an array of multiple users:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

You can read each object from a byte stream:

```java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new JsonParseException(parser, "Expected a JSON array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        User user = mapper.readValue(parser, User.class);
        process(user);
    }
}
```

The parser navigates to each element; `ObjectMapper.readValue(parser, User.class)` reads the current object into a `User`. This combines streaming with data binding, suited for files with many elements where business logic still wants to work with typed DTOs.

If the parser was created from a `Reader`, the object-mapping logic remains the same. Only the parser creation changes:

```java
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
     JsonParser parser = mapper.getFactory().createParser(reader)) {
    // Same logic to read the array and map each object
}
```

## 9. Choosing the Right Source for Each Scenario

| Scenario | Recommended Source | Reason |
|---|---|---|
| Reading a large JSON file | `InputStream` or `File` | Reads incrementally without loading the entire content into a String |
| Reading an HTTP response body | `InputStream` | Keeps data as bytes and processes the stream directly |
| Source is already a Reader | `Reader` | Avoids re-decoding data that is already characters |
| Charset explicitly mandated by the application | `InputStreamReader` with specific charset/decoder | Actively controls byte-to-character conversion |
| Small JSON already in a String | `String` | Concise API without creating an intermediate stream |
| Buffer already available in byte[] | `byte[]` | Avoids copying to String; Jackson can handle encoding |
| A slice within a large buffer | `byte[]`/`char[]` with offset and length | Parses only the framed data segment |
| Small file already read as characters | `Reader` or `String` | Reuses the existing character source |

If data is large, avoid `Files.readAllBytes()` or `readString()` solely to create a parser. Those APIs load the entire content into memory before Jackson begins parsing. Use `InputStream` or `Reader` to take advantage of incremental processing.

## 10. Common Mistakes

### Passing a File Path to the String Overload

`createParser("users.json")` parses the string `users.json` as JSON content. To open a file, pass a `File`, `InputStream`, or `Reader`.

### Relying on the JVM Default Charset

`new String(bytes)` or `new InputStreamReader(input)` without specifying a charset can be environment-dependent. Use a byte parser directly or specify the charset explicitly.

### Converting an Entire InputStream to a String

This increases memory usage and creates an extra data copy. For large JSON, pass the stream directly.

### Closing the Source Too Early

Do not close the `InputStream` or `Reader` before the parser finishes reading. If the parser does not own the source, the caller must keep the source open for the entire time the parser uses it.

### Failing to Close the Parser

Leaving a parser unclosed can hold onto buffers or underlying resources. Use `try-with-resources` for the parser.

### Disabling Auto-Close and Forgetting to Close the Stream

If `AUTO_CLOSE_SOURCE` is disabled, the parser no longer closes the source on the application's behalf. The caller must manage the lifecycle of the `InputStream` or `Reader`.

### Using Reader While Expecting Jackson to Detect the Original Charset

A Reader only supplies characters. If bytes were decoded incorrectly beforehand, the parser cannot recover the original encoding. Specify the charset where the Reader is created.

## 11. Checklist When Initializing a Parser

1. Determine whether the data is available as bytes or characters.
2. If bytes, choose `InputStream`, `File`, `URL`, or `byte[]` as appropriate; prefer streams for large data.
3. If characters, choose `Reader`, `String`, or `char[]`.
4. Determine the source's encoding. For byte sources, rely on Jackson's encoding detection or provide a Reader with an explicit charset.
5. Do not confuse `createParser(String)` with opening a file or URL.
6. Use `try-with-resources` to close the parser.
7. Clarify who owns the `InputStream`/`Reader` and set the `AUTO_CLOSE_SOURCE` policy accordingly.
8. Read tokens sequentially; use `skipChildren()` when skipping nested objects or arrays.
9. For large data, avoid loading all bytes or characters into arrays/strings before parsing.
10. When combining with `ObjectMapper`, obtain the factory from the configured mapper if consistent settings are required.

## Conclusion

`JsonFactory.createParser()` accepts multiple source types so Jackson can read JSON token by token. Byte sources such as `InputStream`, `File`, and `byte[]` keep data as bytes for Jackson to handle encoding; character sources such as `Reader`, `String`, and `char[]` are already decoded before the parser receives them. Choose the source matching your available data, specify an explicit charset when creating a Reader, use streams for large data, and manage `JsonParser` and its source according to ownership. Once the parser is created, the token-reading logic can be shared across all source types.
