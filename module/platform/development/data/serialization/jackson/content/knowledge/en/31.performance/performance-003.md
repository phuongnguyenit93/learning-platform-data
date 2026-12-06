# Choosing Byte Array, String, Tree, or Stream Based on Need

Jackson offers multiple ways to read and write the same data: receiving the entire JSON as a byte array, holding JSON in a `String`, converting the content into a `JsonNode` for manipulation, or reading/writing through streams. These approaches differ in memory footprint, capability for large data, resource ownership, and flexibility.

There is no single best option for every scenario. If payloads are small and must be returned directly as bytes to an HTTP client, a byte array can be simple. If you need to display or process JSON text, `String` is convenient. If you need to inspect and modify fields dynamically, the Tree Model fits. If data is large or must be processed record by record, the Streaming API avoids holding the entire document in memory.

The key distinction is between **a stream as an I/O source/sink** and **token-by-token streaming**. Calling `readValue(InputStream, List.class)` can still build the entire `List` in RAM. To bound memory per record, use `JsonParser`/`JsonGenerator` or an appropriate sequence-reading API.

## 1. Four Ways to Represent and Process Data

| Approach | Primary Data Type | Typical APIs | Goal |
|---|---|---|---|
| Byte array | `byte[]` | `writeValueAsBytes()`, `readValue(byte[])` | Hold the entire payload in bytes |
| String | `String` | `writeValueAsString()`, `readValue(String)` | Hold the entire JSON text in memory |
| Tree | `JsonNode`, `ObjectNode`, `ArrayNode` | `readTree()`, `valueToTree()`, `treeToValue()` | Inspect and transform JSON structure |
| Stream | `InputStream`, `OutputStream`, `JsonParser`, `JsonGenerator` | `readValue(InputStream)`, `writeValue(OutputStream)`, Streaming API | Sequential read/write, capable of handling large data |

Two levels of streaming must be distinguished:

- **I/O streaming:** data is read from an `InputStream` or written to an `OutputStream` instead of requiring an existing `byte[]` or `String`.
- **Token streaming:** the application drives `JsonParser`/`JsonGenerator` and processes individual tokens or elements without constructing the entire tree or collection.

`ObjectMapper.readValue(InputStream, MyLargeDto.class)` uses a parser to read from a stream, yet still constructs the full `MyLargeDto`. If the DTO contains a huge `List`, the entire `List` still resides in memory. I/O streaming by itself does not guarantee low memory usage.

## 2. Quick Selection Guide

~~~text
What is needed after serializing/reading?
        |
        +-- Need the full bytes to send, sign, hash, or store?
        |       -> byte[]
        |
        +-- Need JSON text to display or process as text?
        |       -> String
        |
        +-- Need to dynamically find, edit, add, or remove fields?
        |       -> JsonNode tree
        |
        +-- Large payload or need element-by-element processing?
                -> InputStream/OutputStream
                   + JsonParser/JsonGenerator
~~~

A few examples:

- A controller returning a small pre-serialized JSON payload: `byte[]` or letting the framework serialize the object directly.
- Tests comparing JSON or building error messages: `String` or `JsonNode`.
- An adapter adding a metadata field to a payload without a fixed DTO: `ObjectNode`.
- Importing millions of records from a JSON array file: `JsonParser` processing record by record.
- Exporting large data to a file or HTTP response: `JsonGenerator` or a writer over an `OutputStream`.
- Signing the exact bytes transmitted: `byte[]` may be necessary, or use streaming digest/signature if the protocol supports it.

## 3. Using Byte Arrays When You Need Full Payload Bytes

`ObjectMapper` provides `writeValueAsBytes()` to serialize a Java value into a byte array:

~~~java
ObjectMapper mapper = new ObjectMapper();

byte[] payload = mapper.writeValueAsBytes(order);
~~~

Reading it back:

~~~java
Order restored = mapper.readValue(payload, Order.class);
~~~

With the default JSON mapper, bytes are produced in UTF-8 encoding. This is a natural choice when the next API expects `byte[]`, such as an HTTP body publisher, message broker, or hash function.

### 3.1. When `byte[]` Fits

Use a byte array when:

- The payload is small or medium and the full content is needed before sending.
- The target library requires `byte[]`.
- You need to compute a signature or hash over the entire serialized payload.
- You need to store the payload in a cache or message envelope as bytes.
- You need to read multiple times from an existing buffer.
- You need to measure the exact byte size of the payload before sending.

Example:

~~~java
byte[] payload = mapper.writeValueAsBytes(event);

String digest = sha256Hex(payload);

messageBroker.send("order-events", payload);
~~~

If the signature/hash must match the exact bytes on the wire, sign the exact byte sequence that will be sent. Serializing the object a second time might produce different bytes if property order, timestamps, formatting, or generator settings change.

### 3.2. Memory Cost of `byte[]`

`writeValueAsBytes()` must build the entire result before returning. For large payloads, the application must hold that byte array in RAM until sending or processing finishes.

During generation, the library may use internal buffers before creating the final result. Do not assume only a single copy of the payload exists in memory. Calling additional APIs that create `String`s or copy buffers can increase memory regions further.

If the application already has a `byte[]` input, `readValue(byte[], Type.class)` avoids creating an intermediate `String`:

~~~java
Order order = mapper.readValue(payloadBytes, Order.class);
~~~

Do not convert bytes into a `String` before reading unless text is actually needed:

~~~java
String json = new String(payloadBytes, StandardCharsets.UTF_8);
Order order = mapper.readValue(json, Order.class);
~~~

Converting bytes to `String` allocates extra objects and requires choosing the right charset.

### 3.3. A `byte[]` Payload Differs from a `byte[]` Property Inside a DTO

These two scenarios are not the same:

~~~java
byte[] jsonDocument = mapper.writeValueAsBytes(order);
~~~

This is the entire JSON document serialized as UTF-8 bytes.

Whereas:

~~~java
public record Attachment(String name, byte[] content) {}
~~~

Here `byte[]` is a property inside the object. With Jackson's default JSON serializer, a `byte[]` property is typically represented as a Base64 string in JSON:

~~~json
{
  "name": "sample.bin",
  "content": "AQIDBAU="
}
~~~

Do not confuse the `byte[]` of the JSON document with a `byte[]` of binary data inside a DTO. Binary dataformats such as CBOR may represent byte strings in their own way.

## 4. Using String When JSON Text Is Needed

`writeValueAsString()` serializes an object into a Java `String`:

~~~java
String json = mapper.writeValueAsString(order);
~~~

Reading:

~~~java
Order restored = mapper.readValue(json, Order.class);
~~~

`String` is useful when you need to:

- Log JSON in a controlled way.
- Display payloads in admin tools.
- Send JSON through an API that only accepts text.
- Concatenate or store content in text-based systems.
- Create fixtures or assertions in tests.
- Use another library whose API accepts `String`.

### 4.1. `String` Is Not a Good Choice Just Because JSON Is Text

A `String` holds the entire JSON text in memory. If it later needs to be sent over the network as UTF-8 bytes, the application must also encode the `String` into bytes.

~~~java
String json = mapper.writeValueAsString(order);

byte[] body = json.getBytes(StandardCharsets.UTF_8);
~~~

This snippet makes sense if the application needs the `String` in between. If you only need HTTP body bytes, using `writeValueAsBytes()` or writing directly to an `OutputStream` avoids the intermediate `String` step.

Do not call `getBytes()` without specifying a charset. The environment's default charset may vary. For JSON over the network, UTF-8 is the standard and widely supported choice.

### 4.2. Do Not Use `String` for CBOR or Smile

CBOR and Smile are binary formats. Do not convert their payloads into a UTF-8 `String`:

~~~java
byte[] cbor = cborMapper.writeValueAsBytes(order);
~~~

Keep the bytes and transmit them with the appropriate media type. If you need to debug, parse the bytes back into an object or `JsonNode` and generate separate JSON text for inspection. The debug text is not the original bytes of the binary payload.

### 4.3. `String` and Sensitive Data

JSON `String`s are easily logged or included in exception messages. Before logging, redact tokens, passwords, personal data, and internal fields. Do not log the entire payload just because a `String` is already on hand.

If you only need diagnostics, log a correlation ID, size, message type, and a few non-sensitive fields. Creating a `String` does not make data safer.

## 5. Using a `JsonNode` Tree When Structural Manipulation Is Needed

The Tree Model represents JSON with nodes:

- `ObjectNode`: object with properties.
- `ArrayNode`: array with elements.
- `TextNode`: string.
- `NumericNode`: number.
- `BooleanNode`: boolean.
- `NullNode`: JSON null.

Reading JSON text into a tree:

~~~java
JsonNode root = mapper.readTree(json);
~~~

Converting a Java object into a tree:

~~~java
JsonNode root = mapper.valueToTree(order);
~~~

If the root is known to be an object:

~~~java
ObjectNode object = (ObjectNode) root;
object.put("source", "checkout");
object.put("schemaVersion", 2);
~~~

Writing JSON back:

~~~java
String updatedJson = mapper.writeValueAsString(object);
~~~

A tree fits when the structure needs to be inspected or transformed before binding or forwarding.

### 5.1. Cases Where a Tree Should Be Used

- Adding metadata to a dynamic payload.
- Checking whether a field exists.
- Handling JSON whose schema varies by message type.
- Selecting a subtype based on a discriminator before binding.
- Stripping fields that must not be forwarded.
- Transforming structure from one API format to another.
- Comparing expected/actual JSON in tests.
- Reading part of the data while still needing random access to many fields.

Example adding metadata:

~~~java
ObjectNode payload = mapper.valueToTree(order);

payload.put("source", "order-service");
payload.put("correlationId", correlationId);
payload.remove("internalNote");
~~~

### 5.2. A Tree Holds the Entire Structure in Memory

`readTree()` creates nodes for the document. With very large JSON, the whole tree and its child nodes reside in RAM simultaneously.

A tree can use more memory than the JSON text size because each node is a Java object with metadata and references. A JSON document of tens of MB can produce a substantially larger tree. The exact increase depends on property count, node count, string lengths, and the JVM.

If you only need to read one field and ignore the rest, a tree is usually overkill. Use a streaming parser and `skipChildren()` for branches that do not need processing.

### 5.3. Trees Do Not Preserve Source Text Formatting

Once JSON is parsed into a `JsonNode`, details such as whitespace, indentation, equivalent escaping, or original formatting order are not preserved by the Tree Model. When serialized again, Jackson generates fresh JSON according to the mapper configuration.

If you need to sign the exact original bytes, store the original bytes separately. Do not parse into a tree, serialize it back, and expect the signature to remain valid.

### 5.4. Tree and `convertValue()`

If you only need to convert one Java object to another DTO, use `convertValue()` or `treeToValue()` as appropriate. Do not build a tree only to immediately convert it into another type if no tree manipulation is needed:

~~~java
OrderView view = mapper.convertValue(order, OrderView.class);
~~~

Use `valueToTree()` when the destination truly is a `JsonNode`. Use `readTree()` when the source is JSON text/bytes/stream. Use `treeToValue()` when the source is already a `JsonNode` and you need a Java type.

## 6. Using InputStream and OutputStream for Sequential I/O

`ObjectMapper` can read directly from an `InputStream`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = mapper.readValue(input, Order.class);
}
~~~

And write directly to an `OutputStream`:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, order);
}
~~~

This avoids creating an intermediate `byte[]` or `String` managed by the application. It suits files, HTTP bodies, message brokers, and other I/O data sources.

### 6.1. An I/O Stream Can Still Build a Full Object Graph

This is a common point of confusion:

~~~java
List<Order> orders = mapper.readValue(
    input,
    new TypeReference<List<Order>>() {}
);
~~~

Input is read from a stream, yet the result is a `List` containing every `Order`. If the file has millions of orders, the entire list still sits in RAM.

Similarly:

~~~java
JsonNode tree = mapper.readTree(input);
~~~

The parser reads from a stream, yet the result is the entire tree.

Here, the stream only changes how bytes enter or exit. To process element by element, you need token streaming or an appropriate sequence API.

### 6.2. When InputStream/OutputStream Fits

- Reading large files.
- Writing responses directly to HTTP output.
- Reading messages from a broker.
- Writing payloads to files or object storage.
- Connecting to compression streams.
- No need to hold the complete JSON text/bytes in a single variable.
- Wanting to pipeline data through multiple components.

Example reading a compressed file:

~~~java
try (InputStream file = Files.newInputStream(path);
     InputStream input = new GZIPInputStream(file)) {

    ImportManifest manifest =
        mapper.readValue(input, ImportManifest.class);
}
~~~

Here Jackson reads from the decompressed stream. You must limit both the compressed file size and the decompressed size to prevent decompression bombs.

## 7. Token Streaming with JsonParser

If you need to process large data without building a full collection or tree, use `JsonParser` directly.

Example reading a JSON array containing many records:

~~~json
[
  {"id": 1, "status": "READY"},
  {"id": 2, "status": "READY"},
  {"id": 3, "status": "DONE"}
]
~~~

You can read each object one by one:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new JsonParseException(parser, "Expected a JSON array");
    }

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
        if (token == null) {
            throw new JsonParseException(parser, "Unexpected end of input");
        }

        OrderRecord record = mapper.readValue(parser, OrderRecord.class);
        process(record);
    }
}
~~~

The parser advances to the start of each element. `readValue(parser, OrderRecord.class)` binds the current object; after processing, the loop moves to the next element.

Memory can be bounded roughly to parser buffers and the single `OrderRecord` currently being processed, plus any data `process()` retains. If `process()` adds every record to a `List`, the streaming benefit is lost.

### 7.1. Skipping Unneeded Branches

`JsonParser` has `skipChildren()` to skip an entire current object/array:

~~~java
if (parser.currentToken() == JsonToken.START_OBJECT) {
    // Process object
} else if (parser.currentToken() == JsonToken.START_ARRAY) {
    parser.skipChildren();
}
~~~

This is useful when a payload has many fields but the application only needs certain branches.

### 7.2. Reading Tokens with Shape Checks

Do not call `getText()`, `getIntValue()`, or `readValue()` without verifying the token if the schema requires a specific type.

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    throw new JsonParseException(parser, "Expected integer token");
}

int quantity = parser.getIntValue();
~~~

If input can exceed `int`, use `getLongValue()` or `getBigIntegerValue()` and check ranges against the contract.

### 7.3. Streaming Does Not Automatically Solve Validation

When processing record by record, you still need to check required fields, data types, ranges and precision, cross-field relationships, duplicate identifiers, unknown fields per policy, and business rules.

Streaming changes how data is managed; it does not eliminate validation requirements.

## 8. Writing Tokens with JsonGenerator

`JsonGenerator` allows writing JSON sequentially to an `OutputStream`:

~~~java
try (JsonGenerator generator =
         mapper.getFactory().createGenerator(output)) {

    generator.writeStartArray();

    for (OrderRecord record : records) {
        generator.writeStartObject();
        generator.writeNumberField("id", record.id());
        generator.writeStringField("status", record.status());
        generator.writeEndObject();
    }

    generator.writeEndArray();
}
~~~

The generator writes tokens as soon as the application calls `writeStartObject()`, `writeStringField()`, or `writeEndObject()`. There is no need to build a full `JsonNode` tree or JSON `String`.

The example above writes fields manually to illustrate the token API. If objects have complex structures, you can use a databind writer or `SequenceWriter` to serialize each element into a generator/stream with the appropriate API.

### 8.1. `SequenceWriter` for Multiple Values

Jackson `ObjectWriter` can create a `SequenceWriter` to write a sequence of values:

~~~java
ObjectWriter writer = mapper.writerFor(OrderRecord.class);

try (SequenceWriter sequence =
         writer.writeValuesAsArray(output)) {

    for (OrderRecord record : records) {
        sequence.write(record);
    }
}
~~~

This is useful when you want Jackson to databind each object without building an in-memory `List`/JSON array. `SequenceWriter` writes elements inside a JSON array.

If the protocol requires newline-delimited JSON (NDJSON) or multiple root values rather than a JSON array, choose the corresponding sequence-writing method and agree on it with the consumer. Do not change framing without updating the contract.

### 8.2. Generators for Other Formats

The `JsonGenerator` API is a common model. If the mapper uses `CBORFactory` or `SmileFactory`, the generator emits bytes in the corresponding format. Token-level code can be reused, though the output bytes are no longer JSON text.

Always use the factory matching the payload format.

## 9. Comparing Memory and Allocation

The table below describes trends, not fixed numbers:

| Approach | Data That Must Be Held | Typical Memory Cost |
|---|---|---|
| `writeValueAsBytes()` | Entire output bytes | At least one complete buffer, possibly intermediate buffers/copies |
| `writeValueAsString()` | Entire JSON text | Full `String` and output-building buffers |
| `readTree()` | Entire `JsonNode` tree | Node objects and values for the whole document |
| `readValue(InputStream, DTO)` | Entire target DTO | Entire deserialized object graph |
| `JsonParser` per record | Parser buffer and current record | Can remain close to memory bounded per record |
| `JsonGenerator` per record | Generator buffer and current record | Can avoid buffering the entire output |

### 9.1. Payload Size Does Not Equal Heap Usage

A 10 MB JSON text does not mean the application only needs 10 MB of heap. During parsing, there may be parser buffers, `String`s and objects for each property, collection backing arrays, DTOs and nested objects, tree nodes, HTTP client or compression buffers, plus intermediate `byte[]` or `String` copies.

Likewise, `String` in Java should not be estimated using a fixed bytes-per-character formula across all JVMs; internal representation depends on implementation and content. What matters is avoiding unnecessary multiple copies.

### 9.2. Avoid Repeated Buffering

An inefficient pipeline:

~~~java
String json = mapper.writeValueAsString(order);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
String copy = new String(bytes, StandardCharsets.UTF_8);
send(copy.getBytes(StandardCharsets.UTF_8));
~~~

This pipeline creates multiple successive representations. If the destination needs bytes:

~~~java
byte[] bytes = mapper.writeValueAsBytes(order);
send(bytes);
~~~

If the destination is a stream:

~~~java
mapper.writeValue(outputStream, order);
~~~

If you need to transform fields, use a tree intentionally and then write it to the appropriate target.

## 10. Charset and Encoding: How `byte[]` Differs from `String`

JSON over the network is usually exchanged in UTF-8. When using the byte API:

~~~java
byte[] bytes = mapper.writeValueAsBytes(value);
~~~

Jackson writes JSON bytes in UTF-8.

When using the `String` API:

~~~java
String json = mapper.writeValueAsString(value);
~~~

The result is a Java `String`, not yet a transport byte sequence. When sending over the network, specify the charset explicitly:

~~~java
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
~~~

Inputs work similarly:

- `readValue(String, Type)` accepts already-decoded characters.
- `readValue(byte[], Type)` accepts bytes, and the parser handles encoding according to format capabilities.
- `readValue(InputStream, Type)` reads bytes from a stream.
- `readValue(Reader, Type)` accepts characters from a `Reader`.

Do not rely on the machine's default charset. For JSON interchange, UTF-8 should be used consistently unless the protocol specifies otherwise.

For CBOR and Smile, bytes are binary encoding rather than UTF-8 text. Do not call `new String(binaryBytes, UTF_8)` to convert them.

## 11. Buffering, Compression, and Backpressure

Streaming does not mean every layer is unbuffered. Jackson has internal buffers; `BufferedInputStream`/`BufferedOutputStream`, HTTP clients, TLS, compression, and brokers may also buffer.

### 11.1. Buffering

Streams can be wrapped:

~~~java
try (InputStream input = new BufferedInputStream(
        Files.newInputStream(path))) {

    mapper.readValue(input, ImportConfig.class);
}
~~~

~~~java
try (OutputStream output = new BufferedOutputStream(
        Files.newOutputStream(path))) {

    mapper.writeValue(output, export);
}
~~~

Buffering can reduce small I/O calls. However, adding multiple buffering layers is not automatically faster; measure against real sources/sinks and avoid holding overly large buffers across many concurrent requests.

### 11.2. Compression

Compression streams can wrap Jackson externally:

~~~java
try (OutputStream file = Files.newOutputStream(path);
     OutputStream compressed = new GZIPOutputStream(file)) {

    mapper.writeValue(compressed, largeReport);
}
~~~

The processing order is object → Jackson JSON bytes → gzip bytes → file. When reading, the order reverses: file → `GZIPInputStream` → Jackson parser.

Compression can reduce network/storage usage but consumes CPU and may increase latency. For already-compressed or binary payloads, savings may be small. Limit decompressed size and handle decompression bombs.

### 11.3. Backpressure

When writing directly to a network stream, write speed depends on the receiver's read speed. The stream may block or error if the client disconnects.

Do not materialize a huge payload just to wait for the network to be ready if you can serialize directly over a stream. However, frameworks may have their own buffering behavior; check the behavior of the HTTP server/client in use.

## 12. Stream Ownership and Closing

When working with `InputStream`/`OutputStream`, clarify who is responsible for closing the resource.

If the application opens a file, try-with-resources is normally appropriate:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Config config = mapper.readValue(input, Config.class);
}
~~~

For streams managed by a framework or caller, do not close them arbitrarily. Jackson parsers/generators have features controlling whether the underlying source/target is automatically closed when the parser/generator closes. Common features are `AUTO_CLOSE_SOURCE` and `AUTO_CLOSE_TARGET`; exact configuration APIs can vary across Jackson versions.

Example configuring a factory not to auto-close a caller-owned target:

~~~java
JsonFactory factory = JsonFactory.builder()
    .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Similarly, source auto-close can be configured via `StreamReadFeature` if the version in use supports that API.

Confirm the actual lifecycle in your Jackson version and framework. Do not assume `readValue()` or `writeValue()` always leaves a stream open or always closes it under every configuration. With server-managed HTTP streams, ownership normally belongs to the framework.

### 12.1. Flush and Close

Flush pushes buffered data to the underlying layer; close normally finishes the generator/parser and releases resources.

When writing a complete JSON document, ensure the generator is finished before reporting a successful response. Closing a stream prematurely can truncate the payload.

Do not call `flush()` for every field unnecessarily; flushing too frequently can hurt throughput. For streaming responses with latency requirements, choose flush points based on the protocol and measure in practice.

## 13. Handling Errors While Streaming

With `byte[]` or `String`, the application typically has the entire payload once serialization succeeds. With an `OutputStream`, bytes may have already been partially written before the serializer fails or the client disconnects.

This affects atomicity:

- Writing directly to a file: the target file may contain an incomplete payload.
- Writing an HTTP response: once headers/body have been sent, it is hard to switch the status code to another error.
- Writing to a message broker: ensure producers do not publish incomplete or uncommitted messages.
- Writing to object storage: use appropriate upload/session semantics.

### 13.1. Atomic File Writes

If a file must only appear once serialization finishes:

1. Write to a temporary file on the same filesystem.
2. Close the generator and stream cleanly.
3. Move the temporary file to the target name using an atomic operation if the filesystem supports it.
4. Delete the temporary file on error.

Do not overwrite a valid file with a partial payload when integrity is required.

### 13.2. HTTP Responses and Mid-Stream Errors

Once a server has sent part of the body, it cannot always return a replacement JSON error body. Validate data before starting the response if possible, or use a streaming protocol mechanism with clear completion/error rules.

If the payload is generated from a database cursor, decide how to handle a mid-query failure. Clients need to know whether a response is complete or truncated.

## 14. ObjectMapper, ObjectReader, and ObjectWriter

`ObjectMapper` should be fully configured before use and reused. Do not create a new mapper for every record or request without reason.

`ObjectReader` and `ObjectWriter` are per-operation configuration objects suitable for reuse:

~~~java
ObjectReader orderReader = mapper.readerFor(Order.class);
ObjectWriter orderWriter = mapper.writerFor(Order.class);

Order order = orderReader.readValue(input);
orderWriter.writeValue(output, order);
~~~

They fix target type, view, root type, or specific options without mutating the shared mapper.

If two different policies are required—such as strict coercion for public APIs and compatible coercion for legacy data—create separate mapper/reader configurations before processing. Do not mutate a shared mapper's configuration per request because `ObjectMapper` is designed to be reused after configuration is finalized.

## 15. Using byte[], String, Tree, or Stream with HTTP

The choice depends on the framework and payload size.

| Scenario | Typically Appropriate Choice |
|---|---|
| Small response, framework auto-serializes DTO | Return the DTO for the message converter to handle |
| Need `byte[]` for signing/hashing APIs or clients | `writeValueAsBytes()` |
| Need to return pre-built JSON text | `String`, with explicit `Content-Type`/charset |
| Large response | Write through `OutputStream`/streaming response |
| Need to edit payload before returning | `JsonNode` then serialize |
| Large JSON request processed per record | `InputStream` + `JsonParser` |
| Small request needing full DTO | `readValue(InputStream, DTO.class)` |

Do not manually serialize to a `String` and return `String` from a controller if the framework can serialize the DTO directly. Doing so may cause the JSON text to be quoted a second time as a JSON string or break content negotiation, depending on the return type and chosen converter.

If a controller returns `byte[]`, set the right `Content-Type`. If returning `String`, verify whether the framework sends raw text or serializes the `String` into a JSON string; behavior depends on the selected converter.

## 16. Using These Options with Files and Message Brokers

### 16.1. Small Configuration Files

Can be read directly into a DTO:

~~~java
try (InputStream input = Files.newInputStream(configPath)) {
    AppConfig config = mapper.readValue(input, AppConfig.class);
}
~~~

If you need to preserve comments and original file formatting, Jackson Tree Model does not preserve those details. Choose a parser/editor supporting round-trip syntax if editing user files.

### 16.2. Large JSON Files with Many Records

Use a streaming parser and process element by element. Avoid deserializing into a full `List` when the record count is large.

If each record must be written to a database, process in small batches to balance transactions, throughput, and memory.

### 16.3. Message Brokers

Brokers typically accept `byte[]`. For small messages, `writeValueAsBytes()` is simple. For large payloads, consider message size limits, client streaming APIs, or storing payloads in object storage and sending a reference.

Not every broker API supports streaming message bodies. If the API mandates `byte[]`, Jackson streaming can reduce internal buffers, though ultimately a `byte[]` will still be required by the broker.

### 16.4. HTTP Clients

If the client API supports `InputStream`/`Publisher`, you can connect a generator to a stream to avoid materializing the whole body. If the client requires `byte[]`, build the complete payload or use a publisher mechanism that emits bytes in chunks.

Check retry semantics: a single-use stream cannot be re-read. If requests require retries, you may need buffering, temporary files, or regenerating the payload from a replayable source.

## 17. Choosing How to Read by Goal

| Goal | Read Approach | Notes |
|---|---|---|
| Read small JSON text | `readValue(String, Type)` | Text already available |
| Read payload bytes | `readValue(byte[], Type)` | No `String` decoding needed |
| Read file/request stream into DTO | `readValue(InputStream, Type)` | Full DTO is still created |
| Inspect dynamic fields | `readTree(...)` | Builds entire tree |
| Read huge array element by element | `JsonParser` | Processes record by record |
| Skip large unneeded branch | `JsonParser.skipChildren()` | Does not build subtree |
| Read multiple root values | Appropriate parser/`MappingIterator` | Must agree on framing |
| Read binary format | Mapper with corresponding factory | Do not use default JSON mapper |

If input is JSON text in a `String`, use `readValue(String, Type)` or `readTree(String)`. If input is bytes from HTTP, use `byte[]` or `InputStream` directly. If input is CBOR/Smile, use a mapper for that format.

## 18. Choosing How to Write by Goal

| Goal | Write Approach | Notes |
|---|---|---|
| Need complete JSON bytes | `writeValueAsBytes()` | Buffers entire payload |
| Need JSON text | `writeValueAsString()` | Buffers entire text |
| Write file/HTTP stream | `writeValue(OutputStream, value)` | Avoids intermediate `String`/`byte[]` |
| Edit dynamic fields then write | `ObjectNode` + `writeValue(...)` | Entire tree resides in RAM |
| Write large array per record | `JsonGenerator` or `SequenceWriter` | Avoids building intermediate JSON `List` |
| Write CBOR/Smile | Mapper using format-specific factory | Output is binary bytes |

Do not pick streams simply because they sound faster. If payloads are small, `byte[]` or `String` can be simple and efficient enough. If payloads are large, measure heap, allocation, latency, and throughput.

## 19. Benchmarking the Options

To compare accurately, use the same data and the same mapper configuration.

Metrics to measure:

- Output size in bytes.
- Serialization/deserialization time.
- Allocation and peak heap.
- GC frequency/pause.
- Throughput.
- p50/p95/p99 latency.
- Number of large copies or buffers.
- Behavior when clients read slowly.
- Retry and replay capability.

Example measuring size:

~~~java
byte[] bytes = mapper.writeValueAsBytes(value);
String text = mapper.writeValueAsString(value);

System.out.println("bytes length = " + bytes.length);
System.out.println("text length = " + text.length());
~~~

These two numbers do not have the same unit: `bytes.length` is the UTF-8 byte count; `text.length` is the number of UTF-16 code units in the Java `String`. Do not compare them directly as the same unit.

For performance benchmarking, use JMH or a proper harness with warmup, multiple iterations, and representative data. Do not use a single `System.nanoTime()` measurement for production conclusions.

### 19.1. Compare Both Warm and Cold Cases

A newly created mapper incurs configuration and cache initialization costs. Benchmarks must reflect how the application actually uses the mapper: typically configured once and reused.

If a new mapper is created per request, fix that usage before concluding whether `byte[]` or streaming is slow. Mapper lifecycle can impact results more than API differences.

## 20. Testing Data Representation Choices

Verify that different representations for the same data model produce expected results.

### 20.1. `String` and `byte[]` Represent the Same JSON

~~~java
@Test
void stringAndBytesRepresentSameJson() throws Exception {
    Order order = sampleOrder();

    String text = mapper.writeValueAsString(order);
    byte[] bytes = mapper.writeValueAsBytes(order);

    JsonNode fromText = mapper.readTree(text);
    JsonNode fromBytes = mapper.readTree(bytes);

    assertEquals(fromText, fromBytes);
}
~~~

### 20.2. Converted Tree Preserves Logical Structure

~~~java
@Test
void treeRepresentationMatchesSerializedObject() throws Exception {
    Order order = sampleOrder();

    JsonNode fromValue = mapper.valueToTree(order);
    JsonNode fromText = mapper.readTree(
        mapper.writeValueAsString(order)
    );

    assertEquals(fromText, fromValue);
}
~~~

### 20.3. Stream Reads the Same DTO

~~~java
@Test
void readsFromInputStream() throws Exception {
    byte[] bytes = mapper.writeValueAsBytes(sampleOrder());

    try (InputStream input = new ByteArrayInputStream(bytes)) {
        Order restored = mapper.readValue(input, Order.class);
        assertEquals(sampleOrder(), restored);
    }
}
~~~

### 20.4. Parser Processing an Array Record by Record

Test a JSON array with multiple elements and confirm each record is processed properly, order is preserved, and the parser detects truncated arrays.

### 20.5. Testing Stream Lifecycle

If a stream is owned by the caller and must remain usable after mapping, test that auto-close configuration is appropriate. Do not rely solely on assumptions about Jackson version defaults.

### 20.6. Testing Large Payloads and Mid-Stream Errors

- Payloads exceeding request limits.
- Excessively deep JSON nesting.
- Overly long string/number tokens.
- Output stream throwing `IOException` mid-write.
- Client closing the connection while writing.
- Parser hitting EOF in the middle of an object.
- Record processor throwing an error on an element midway through an array.

Testing these cases determines whether temporary files, transactions, retries, or dead-letter behavior work properly.

## 21. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `String` then converting to bytes when text is not needed | Creating an intermediate representation | Use `writeValueAsBytes()` or `OutputStream` |
| Using `byte[]` for huge payloads | Buffering the entire document | Write directly via stream |
| Thinking `readValue(InputStream, List.class)` streams record by record | Result is still a full `List` | Use `JsonParser` or sequence API |
| Using `readTree()` on huge payloads just to read one field | Building entire `JsonNode` tree | Use parser and `skipChildren()` |
| Using a tree just to switch DTOs | Extra conversion step | Use `convertValue()` |
| Using `String` for CBOR/Smile | Binary bytes decoded incorrectly | Keep `byte[]`/stream and format-matching mapper |
| Using default charset | Can produce wrong bytes | Specify `StandardCharsets.UTF_8` |
| Calling `getBytes()` multiple times | Creating multiple copies | Choose the final representation from the start |
| Closing framework-owned streams | Violating caller lifecycle | Check `AUTO_CLOSE_SOURCE`/`TARGET` |
| Partial output file when serialization fails | Writing directly to target file | Write to temp file then atomic move |
| Logging entire JSON | Can expose sensitive data | Redact and log only needed fields |
| Single-shot benchmark | JVM warmup and I/O skew results | Use JMH and representative data |
| Creating `ObjectMapper` per request | Increases cost and loses cache | Configure once and reuse |
| Comparing `String.length` with `byte[].length` | Two different units | Compare byte lengths or encode text to UTF-8 |

## 22. Feature Selection Workflow

1. Determine whether the data needs structural editing.
2. Determine maximum size and record count.
3. Determine whether the target API expects `String`, `byte[]`, DTO, or stream.
4. If full bytes are needed, use `byte[]` and account for memory.
5. If text is needed, use `String` and explicitly select UTF-8 when converting to bytes.
6. If dynamic field manipulation is needed, use a `JsonNode` tree.
7. If payloads are large, use `InputStream`/`OutputStream`.
8. If per-record bounded memory is needed, use `JsonParser`/`JsonGenerator` or sequence APIs.
9. Distinguish I/O streaming from materializing a full DTO/`List`/tree.
10. Define ownership, auto-close, flush, and error handling.
11. Consider compression, backpressure, retry, and replay.
12. Reuse configured `ObjectMapper`/`ObjectReader`/`ObjectWriter`.
13. Test the same data model across expected paths.
14. Benchmark with representative payloads before optimizing.

## 23. Principles to Keep

- Use `byte[]` when full payload bytes are needed and size fits within memory bounds.
- Use `String` when JSON text is genuinely required.
- Use explicit UTF-8 when converting `String` to bytes.
- Never convert CBOR/Smile bytes into a UTF-8 `String`.
- Use `JsonNode` when random access or structural transformation is required.
- Remember that the Tree Model holds the entire document in memory.
- `readValue(InputStream, DTO.class)` still materializes the entire DTO.
- Use `JsonParser`/`JsonGenerator` when sequential token or record processing is needed.
- Distinguish I/O streaming from token streaming.
- Clarify who owns and closes `InputStream`/`OutputStream`.
- Handle partial output with temp files or appropriate transactions.
- Avoid chaining `String`, `byte[]`, and trees unnecessarily.
- Reuse a finalized `ObjectMapper`.
- Benchmark using realistic payloads, concurrency, and transport.
- Keep sensitive data out of logs and uncontrolled fixtures.

Choosing byte array, `String`, tree, or stream is a decision about processing goals and data lifecycle. `byte[]` fits when full bytes are needed; `String` fits when text is needed; `JsonNode` fits when inspecting and transforming structure; `InputStream`/`OutputStream` fits sequential I/O; `JsonParser`/`JsonGenerator` fits processing individual tokens or records with bounded memory. Understanding materialization levels, charsets, stream ownership, and buffer costs helps you pick the simplest API that satisfies system size, performance, and reliability requirements.
