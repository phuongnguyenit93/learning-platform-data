# Determining Resource Ownership and Stream Closing Policies

When using Jackson to read or write JSON, you must clearly determine who is responsible for closing resources such as `InputStream`, `OutputStream`, `Reader`, `Writer`, `JsonParser`, and `JsonGenerator`. Successful parsing does not guarantee that the resource has been released; conversely, a convenience method may close a stream that the caller still wants to use for a subsequent step.

In Jackson 2.x, overloads that accept `InputStream`/`OutputStream` directly usually create and close the parser/generator automatically. By default, parsers and generators can also close the underlying source or target when they themselves are closed. Therefore, the important rule is: **know which overload is being called, know who owns the parser/generator, and choose a source/target closing policy appropriate to the stream's lifecycle.**

## 1. Resources involved in the JSON process

Jackson works with multiple layers of resources:

| Resource | Role | Example |
|---|---|---|
| `InputStream` | Reads bytes from a source | File, HTTP body, socket, ZIP entry |
| `Reader` | Reads characters from a source | Text file, `StringReader` |
| `OutputStream` | Writes bytes to a target | File, HTTP response, socket |
| `Writer` | Writes characters to a target | Text file, `StringWriter` |
| `JsonParser` | Reads JSON tokens sequentially | Reading objects, arrays, fields, and values |
| `JsonGenerator` | Writes JSON tokens sequentially | Writing objects, arrays, fields, and values |
| `ObjectMapper` | Orchestrates serialization/deserialization | Converting JSON to DTOs and vice versa |
| `JsonFactory` | Creates parsers and generators | Factory shared by the mapper |

External resources must be distinguished from Jackson's processing objects:

~~~text
InputStream / Reader
        |
        v
    JsonParser
        |
        v
   ObjectMapper
        |
        v
      DTO


DTO
 |
 v
ObjectMapper
 |
 v
JsonGenerator
 |
 v
OutputStream / Writer
~~~

Closing a parser is not the same as closing `ObjectMapper`. A parser is an object handling one specific read stream; a generator is an object handling one specific write stream. `ObjectMapper` is typically configured once and reused across the application, not closed after each read/write.

## 2. Principles for determining ownership

Every resource needs an owner responsible for ending its lifecycle. The owner is typically the component that opens the resource or the component to which the API contract transfers responsibility for closing the resource.

For example:

- A service opening a file with `Files.newInputStream` owns the stream and must close it.
- A parser created to read a stream must be closed to release buffers and associated resources.
- If the parser is configured to auto-close its source, closing the parser also closes the underlying `InputStream`.
- If Jackson creates a parser internally from an `InputStream` in the `readValue(InputStream, ...)` overload, the mapper manages the parser's lifecycle and the parser closes the source by default.
- If the caller passes an already-created `JsonParser` into `readValue(JsonParser, ...)`, the caller still manages the parser and must close it.
- If a framework creates an HTTP body stream, the framework or message converter usually manages its lifecycle; controllers should not arbitrarily close that stream.

You should not assume that "I passed the stream into the method, so I always retain ownership of the stream." Some APIs close passed-in resources by default. Read the contract of the specific overload.

## 3. Jackson's auto-close source and target policies

Jackson 2.x has two important features:

| Feature | Target object | Meaning | Default |
|---|---|---|---|
| `AUTO_CLOSE_SOURCE` | `JsonParser` | Whether closing the parser closes the underlying `InputStream`/`Reader` | Enabled |
| `AUTO_CLOSE_TARGET` | `JsonGenerator` | Whether closing the generator closes the underlying `OutputStream`/`Writer` | Enabled |

Feature names can be accessed through `JsonParser.Feature` and `JsonGenerator.Feature`. In newer Jackson 2 versions, corresponding factory-level configuration enums `StreamReadFeature.AUTO_CLOSE_SOURCE` and `StreamWriteFeature.AUTO_CLOSE_TARGET` exist.

### 3.1. AUTO_CLOSE_SOURCE

When `AUTO_CLOSE_SOURCE` is enabled, closing `JsonParser` closes the `InputStream` or `Reader` the parser is reading from.

Example:

~~~java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    // Read tokens or deserialize data.
}
~~~

When the try block finishes, the parser is closed. Under the default configuration, the underlying `inputStream` is closed as well.

This is appropriate if the parser was created to read a standalone source and the parser is responsible for finishing reading that source.

However, if the `InputStream` belongs to another component or needs continued use, do not let the parser auto-close the source. You can disable the feature on the parser:

~~~java
JsonParser parser = mapper.getFactory().createParser(inputStream);
parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);

try (parser) {
    return mapper.readValue(parser, OrderRequest.class);
}
~~~

In this example, the parser is closed and releases its internal resources, while `inputStream` remains open. The external owner must close `inputStream` when finished.

### 3.2. AUTO_CLOSE_TARGET

When `AUTO_CLOSE_TARGET` is enabled, closing `JsonGenerator` closes the underlying `OutputStream` or `Writer`.

Example:

~~~java
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeStringField("status", "created");
    generator.writeEndObject();
}
~~~

When the generator closes, `outputStream` is also closed by default.

If `outputStream` belongs to the caller and needs continued use, disable `AUTO_CLOSE_TARGET` on the generator:

~~~java
JsonGenerator generator =
    mapper.getFactory().createGenerator(outputStream);

generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

try (generator) {
    mapper.writeValue(generator, response);
}
~~~

The generator is still closed to complete the write operation and release its buffers; `outputStream` is not closed. The caller remains responsible for closing `outputStream`.

### 3.3. Do not confuse closing the target with closing JSON structures

`JsonGenerator` also has the `AUTO_CLOSE_JSON_CONTENT` feature. This feature relates to open JSON structures, such as an object or array whose closing token has not yet been written. When the generator closes, Jackson can automatically write the corresponding closing tokens to finish the structure.

This is different behavior from `AUTO_CLOSE_TARGET`:

- `AUTO_CLOSE_TARGET` decides whether to close the underlying `OutputStream`/`Writer`.
- `AUTO_CLOSE_JSON_CONTENT` decides how to handle incomplete JSON structures when the generator closes.

Automatically writing closing tokens helps the generator finish the structure, yet does not prove business data was written completely. If writing fails partway through, the file may contain syntactically valid JSON with only part of the intended data. For critical files, write to a temporary file and replace the target file only after the entire operation succeeds.

## 4. Behavior of ObjectMapper overloads

This is the easiest point to confuse when managing resources. Two overloads doing the same job can have different closing responsibilities.

| Method call | Who creates parser/generator? | Who closes parser/generator? | Default source/target behavior |
|---|---|---|---|
| `readValue(InputStream, Type)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | Parser closes `InputStream` |
| `readValue(Reader, Type)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | Parser closes `Reader` |
| `readValue(JsonParser, Type)` | Caller | Caller | Parser closes source if `AUTO_CLOSE_SOURCE` is enabled |
| `readValue(File, Type)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | File stream is closed |
| `writeValue(OutputStream, value)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | Generator closes `OutputStream` |
| `writeValue(Writer, value)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | Generator closes `Writer` |
| `writeValue(JsonGenerator, value)` | Caller | Caller | Generator closes target if `AUTO_CLOSE_TARGET` is enabled |
| `writeValue(File, value)` | `ObjectMapper`/`JsonFactory` | `ObjectMapper` | File stream is closed |
| `readValue(String, Type)` | `ObjectMapper` creates internal parser | `ObjectMapper` | No external stream for caller to close |
| `writeValueAsString(value)` | `ObjectMapper` creates internal generator | `ObjectMapper` | No external stream for caller to close |

Two rules to remember:

1. `readValue(InputStream, ...)` and `writeValue(OutputStream, ...)` are convenience overloads. Jackson creates and closes the parser/generator for that operation; the parser/generator's default policy closes the underlying source/target.
2. `readValue(JsonParser, ...)` and `writeValue(JsonGenerator, ...)` accept an object supplied by the caller. The caller is responsible for closing the parser/generator after use.

If the caller supplies the parser/generator, the mapper should not be treated as the owner of that object. The caller can continue reading/writing after one mapper call if the protocol permits.

## 5. Cases where Jackson owns the resource

If a read/write operation spans the entire lifecycle of a file, the overload taking `File` is usually concise and clear.

### 5.1. Reading a JSON file

~~~java
Path path = Path.of("data/order.json");

Order order = mapper.readValue(path.toFile(), Order.class);
~~~

The mapper creates a parser to read the file and closes the parser after deserialization. The file stream opened by Jackson is closed along with the parser's lifecycle.

### 5.2. Writing a JSON file

~~~java
Path path = Path.of("data/order.json");

mapper.writeValue(path.toFile(), order);
~~~

The mapper creates a generator to write the file and closes the generator after writing. The output stream opened by Jackson is closed along with the generator's lifecycle.

There is no need to manually create a `FileInputStream`/`FileOutputStream` unless there is a reason to control encoding, buffering, or lifecycle separately.

### 5.3. Reading/writing with a transferred InputStream or OutputStream

If the caller agrees to transfer closing responsibility to the Jackson operation, you can call directly:

~~~java
Order order = mapper.readValue(inputStream, Order.class);

mapper.writeValue(outputStream, order);
~~~

By default Jackson will close the underlying stream upon completion. Document this clearly in the method contract so the caller does not continue using the stream after the call.

If the caller needs to keep the stream open, switch to the caller-managed parser/generator pattern in the next section.

## 6. Cases where the caller owns the stream

A stream may be used across multiple steps. For instance, a ZIP archive has multiple entries; an `OutputStream` can contain multiple data parts; an HTTP response stream is managed by a framework. In such cases, do not let the JSON operation accidentally close the stream.

### 6.1. Reading JSON while keeping InputStream open

~~~java
public static <T> T readWithoutClosingSource(
    ObjectMapper mapper,
    InputStream input,
    Class<T> type
) throws IOException {

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
        return mapper.readValue(parser, type);
    }
}
~~~

The caller retains ownership of `InputStream`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = readWithoutClosingSource(
        mapper,
        input,
        Order.class
    );

    // Can continue using input if the source format allows.
}
~~~

The parser is closed inside the helper, while the source remains open. Finally, the outer `try` block closes `InputStream`.

Note: after the parser has read part or all of a stream, continuing to use the stream depends on the current read position and source structure. Disabling `AUTO_CLOSE_SOURCE` only keeps the resource open; it does not reset the read cursor back to the initial position.

### 6.2. Writing JSON while keeping OutputStream open

~~~java
public static void writeWithoutClosingTarget(
    ObjectMapper mapper,
    Object value,
    OutputStream output
) throws IOException {

    try (JsonGenerator generator =
             mapper.getFactory().createGenerator(output)) {

        generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
        mapper.writeValue(generator, value);
    }
}
~~~

The caller can continue writing to `output` after the helper finishes:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    writeWithoutClosingTarget(mapper, order, output);

    // Subsequent write steps if the file format allows.
}
~~~

The generator is closed to finish the JSON segment and release buffers. `OutputStream` stays open because `AUTO_CLOSE_TARGET` was disabled. The outer `try` block is where the stream is closed.

Do not call `output.close()` inside the helper if the contract states the caller owns the stream.

### 6.3. Why must the parser/generator still be closed?

Disabling `AUTO_CLOSE_SOURCE` or `AUTO_CLOSE_TARGET` does not mean skipping closing the parser/generator.

Parsers and generators manage buffers, symbol tables, or dedicated processing state. Failing to close them may prevent internal resources from being released promptly and written data from being completely flushed.

The rule is:

- Caller owns the stream: caller closes the stream.
- Parser/generator created for an operation: the component that creates it must close the parser/generator.
- If the parser/generator is configured not to close the source/target, closing the Jackson object itself must still be performed.
- Do not skip closing the parser/generator simply because the underlying stream will be closed by a framework later.

## 7. Closing policy when working with Reader and Writer

The same principles apply to `Reader` and `Writer`.

Example reading from `Reader` while keeping `Reader` open:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(reader)) {
    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
    return mapper.readValue(parser, Configuration.class);
}
~~~

Example writing to `Writer` while keeping `Writer` open:

~~~java
try (JsonGenerator generator = mapper.getFactory().createGenerator(writer)) {
    generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
    mapper.writeValue(generator, configuration);
}
~~~

If using `mapper.readValue(reader, Type.class)` or `mapper.writeValue(writer, value)`, the mapper creates the parser/generator and closes it. With default features, the underlying `Reader`/`Writer` is closed as well.

Do not rely on whether a particular `Reader`/`Writer` implementation allows calling `close` multiple times. Design one clear owner and avoid duplicate closes across layers.

## 8. How do flush and close differ?

`flush()` and `close()` do not substitute for one another.

| Action | Effect | Ends lifecycle? |
|---|---|---|
| `flush` | Pushes buffered data down to the underlying stream | No |
| `close` | Finalizes parser/generator, releases buffers, and applies source/target closing policy | Yes |
| `AUTO_CLOSE_SOURCE` | Determines whether parser close closes the source | Does not close parser by itself |
| `AUTO_CLOSE_TARGET` | Determines whether generator close closes the target | Does not close generator by itself |

For example, after calling `generator.flush()`, the caller can see data pushed down to the stream, yet the generator remains active and must be closed when finished.

In Jackson, a generator typically flushes the target under default policy when flushed. The `FLUSH_PASSED_TO_STREAM` feature controls whether generator flush propagates to the underlying stream. Disabling this feature is not synonymous with keeping the target open; those are two distinct policies.

Do not call flush after every field or token unless there is a streaming/latency requirement. Flushing too often can hurt performance by increasing writes to the device or network.

## 9. Reading/writing streams in Spring applications

When using Spring MVC or Spring WebFlux, most applications do not need to manually create parsers/generators for HTTP bodies.

### 9.1. Spring MVC

Spring MVC uses `HttpMessageConverter` to read request bodies and write response bodies. For JSON, the Jackson-integrated converter manages conversion and parser/generator lifecycles.

A typical controller should accept/return DTOs:

~~~java
@PostMapping("/orders")
public OrderResponse create(@RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

Do not manually close `HttpServletRequest.getInputStream()` or `HttpServletResponse.getOutputStream()` in a controller. These resources belong to the HTTP request/response lifecycle managed by the Servlet container and Spring.

If a filter or adapter must read/write the body directly, follow the Servlet API contract and the wrapper in use. When passing a container-managed stream to an `ObjectMapper` overload, be aware that convenience overloads may close the stream by default. For manual operations, create a parser/generator and disable `AUTO_CLOSE_SOURCE`/`AUTO_CLOSE_TARGET` so Jackson does not terminate container-owned resources.

### 9.2. Spring WebFlux

WebFlux processes bodies reactively via `DataBuffer` and codecs. The Jackson encoder/decoder is used by the framework in the pipeline. Applications should let the codec manage conversion and buffer release following reactive mechanics.

Do not arbitrarily convert `DataBuffer` into an `InputStream` and close the buffer or stream while the pipeline still uses it. If you must write a custom codec, follow the ownership and release contract of `DataBuffer`, including on errors or cancellation.

### 9.3. WebClient

When using `WebClient`, let the codec read the response body into a DTO:

~~~java
Mono<PartnerResponse> response =
    webClient.get()
        .uri("/partner/orders/{id}", orderId)
        .retrieve()
        .bodyToMono(PartnerResponse.class);
~~~

There is no need to manually open/close an `InputStream` for a JSON response in normal usage. If using `exchangeToMono` or accessing the raw body, consume or release the body according to `WebClient`'s contract to avoid leaking connections or buffers.

## 10. Shared streams, multiple JSON values, and limits of a single parse

Some streams do not contain just one JSON document. For example, an application reads multiple consecutive JSON objects from a stream or writes multiple events to one output using a custom protocol.

In that case, do not call `readValue(InputStream, ...)` repeatedly on the same stream if each call creates a new parser and closes the source. Create one caller-managed parser, then read values according to the protocol.

Skeleton example for consecutive root values:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);

    while (parser.nextToken() != null) {
        Event event = mapper.readValue(parser, Event.class);
        eventHandler.handle(event);
    }
}
~~~

This snippet is only an illustrative skeleton; the input format must actually allow consecutive root values, and the loop must be verified against how the parser finishes each value. If the protocol uses a JSON array, read the array tokens and each element according to that structure. If using JSON Lines, each line is a separate JSON document and requires a line-oriented reader or appropriate parser.

When writing multiple JSON values, choose a protocol with clear framing: a JSON array, JSON Lines, or a streaming format with an agreed delimiter. Adjacent JSON objects with no separator can be difficult for consumers and do not constitute a single JSON document.

## 11. Safe file writing when errors occur mid-operation

Writing JSON directly to the destination file can leave incomplete data if serialization fails, the disk fills up, or the application is terminated mid-write.

For configuration files, snapshots, or critical data, write to a temporary file first:

~~~java
Path target = Path.of("data/order.json");
Path temporary = target.resolveSibling("order.json.tmp");

mapper.writeValue(temporary.toFile(), order);

try {
    Files.move(
        temporary,
        target,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.ATOMIC_MOVE
    );
} catch (AtomicMoveNotSupportedException ex) {
    Files.move(
        temporary,
        target,
        StandardCopyOption.REPLACE_EXISTING
    );
}
~~~

This example requires importing `java.nio.file.*` and handling `IOException` at the calling layer. Atomic move is only guaranteed when supported by the filesystem; the fallback branch replaces the file without the same atomicity guarantee.

The benefit of writing to a temp file is that the old target file remains intact if serialization fails before the replacement step. A policy is needed to clean up leftover temp files after crashes or errors.

For HTTP responses, file-move cannot be applied. Once a response body has been written and committed, the application cannot rewind and replace the entire body with another error JSON. Therefore, validate and prepare data before starting to write the response; let the framework manage the body stream.

## 12. Exception handling and closing resources

Try-with-resources is the default choice for parsers, generators, and streams owned by the current code.

~~~java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
    return mapper.readValue(parser, Order.class);

} catch (IOException ex) {
    throw new OrderReadException("Cannot read order JSON", ex);
}
~~~

Java closes resources in reverse declaration order: the parser is closed first, then the input stream is closed. Because the parser disabled `AUTO_CLOSE_SOURCE`, the two responsibilities are cleanly separated.

If `AUTO_CLOSE_SOURCE` is not disabled, the parser closes the stream when the parser closes; the outer `try` block then calls `close` on the stream again. Many streams implement `close` idempotently, yet you should not rely on that when designing ownership. Some wrappers or specialized streams may behave differently when closed multiple times.

Try-with-resources also preserves the original exception. If the read operation fails and closing the resource also fails, the close exception is recorded as a suppressed exception. Do not silently swallow exceptions thrown while closing resources.

### 12.1. Do not close ObjectMapper after each operation

`ObjectMapper` is a shared configuration and serializer-cache object. There is no need to call close after each serialization or deserialization. Repeatedly creating new mappers loses caching benefits and fragments configuration.

Typically, the mapper is created at application startup and reused. The parsers/generators created for individual operations are the objects that must be closed with proper lifecycles.

### 12.2. Do not keep parsers/generators in shared fields

Parsers and generators are bound to a specific stream and read/write state. Do not place them in static fields or singletons shared across multiple requests.

Each operation should have its own parser/generator. Configured mappers and factories can be shared; parsers/generators should not be used concurrently by multiple requests.

## 13. Ownership checklist

Before writing JSON read/write code, confirm:

- [ ] Who opens the `InputStream`/`Reader` or `OutputStream`/`Writer`?
- [ ] Is the stream handed over to Jackson, or does the caller retain ownership?
- [ ] Are you using a stream overload or a parser/generator overload?
- [ ] Where is the parser/generator created, and who closes it?
- [ ] Do `AUTO_CLOSE_SOURCE`/`AUTO_CLOSE_TARGET` align with ownership?
- [ ] Does the stream need to remain open to process more data or multiple JSON values?
- [ ] Is this a stream managed by Servlet/WebFlux/WebClient?
- [ ] If serialization fails partway through, could partial data be left at the destination?
- [ ] Are exceptions during close preserved and reported?
- [ ] Is there a test verifying the stream stays open or is closed according to contract?

## 14. Conclusion

Resource management in Jackson is not just remembering to call `close()`. You need to understand who creates the parser/generator, whether the mapper auto-closes the parser/generator, and what `AUTO_CLOSE_SOURCE`/`AUTO_CLOSE_TARGET` decide regarding the underlying stream.

Use `File` overloads or convenience overloads when you want Jackson to own the entire operation lifecycle. When the caller or framework owns the stream, explicitly create a parser/generator, disable auto-close source/target if needed, and still always close the parser/generator after use. With Spring MVC/WebFlux, prefer letting message converters and codecs manage HTTP bodies. For critical files, write to a temporary file and replace after serialization succeeds.

A clear ownership rule prevents accidentally closing streams, leaking buffers, prematurely terminating responses, and leaving half-written files.
