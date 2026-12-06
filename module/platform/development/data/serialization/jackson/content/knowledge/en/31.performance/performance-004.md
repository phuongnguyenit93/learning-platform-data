# Avoiding Unnecessary Conversions Across Intermediate Representations

When using Jackson, a JSON request can pass through multiple data forms before reaching the Java object the application actually needs. For example, code might read JSON into a string, parse it into a `JsonNode`, convert it into a `Map`, and then convert the `Map` into a DTO. Each step can allocate extra objects, buffers, string copies, or perform another full pass over the data.

Intermediate steps are sometimes necessary, but if they only serve to bounce between types Jackson already supports directly, they increase CPU, memory, and garbage collection costs. With large payloads or high traffic, this overhead can become substantial.

The principle of this lesson is to **take data directly from the source to the target type when the structure is known; create an intermediate representation only when it solves a real requirement**. Jackson has APIs to read/write directly from streams, readers, writers, and parsers/generators. When a flexible JSON tree is needed, `JsonNode` remains a reasonable choice. What matters is picking the right representation for the job and avoiding creating and discarding unnecessary data forms.

## 1. How a Payload Can Be Converted Across Multiple Layers

Consider an API receiving JSON and creating an `Order`:

~~~json
{
  "id": 1001,
  "customerId": 42,
  "total": 250000,
  "currency": "VND"
}
~~~

Direct approach:

~~~java
Order order = objectMapper.readValue(
        requestBody,
        Order.class
);
~~~

Multi-step approach:

~~~java
JsonNode tree = objectMapper.readTree(requestBody);

Map<String, Object> values = objectMapper.convertValue(
        tree,
        new TypeReference<Map<String, Object>>() {}
);

Order order = objectMapper.convertValue(values, Order.class);
~~~

Both approaches can produce the same result, but the second performs extra work:
- Parses JSON into a tree of nodes.
- Traverses the tree to build a `Map` and nested values.
- Traverses the `Map` to construct `Order`.
- Allocates extra intermediate objects and references.
- Potentially performs type conversions across multiple steps.

If the application does not need dynamic structural reads, multi-branch inspection, or retaining arbitrary fields, these steps deliver no value commensurate with their cost.

### 1.1. Common Intermediate Forms

| Representation | When Useful | Potential Cost |
|---|---|---|
| JSON `String` | API or system genuinely requires text | Holds full content in memory, may require encode/decode |
| JSON `byte[]` | Need byte buffer for transfer/storage or retry | Allocates large array and copies |
| `JsonNode` tree | Dynamic schema, optional field access, tree editing | Creates nodes for the entire structure |
| `Map`/`List` | Flexible structure or Map-based API integration | Collection allocation, boxing, and partial loss of type info |
| `TokenBuffer` | Need to store tokens to re-read or forward | Retains tokens and content in memory |
| DTO/POJO | Data with known schema and types | Creates necessary business objects |

No representation is always best. Cost only becomes waste when the application builds it without using its benefits.

## 2. Reading JSON Directly into a POJO

When the target type is known, call `readValue` directly:

~~~java
ObjectMapper mapper = new ObjectMapper();

Order order = mapper.readValue(
        jsonInputStream,
        Order.class
);
~~~

Jackson reads tokens from the stream and constructs `Order` via data binding. The application does not need to build a full JSON string or `JsonNode` tree beforehand.

With an existing string:

~~~java
Order order = mapper.readValue(jsonText, Order.class);
~~~

With a `Reader`:

~~~java
try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
)) {
    Order order = mapper.readValue(reader, Order.class);
}
~~~

Choose the overload matching the available data source:
- `InputStream` if the data is in bytes.
- `Reader` if the application already has a character stream.
- `String` if the data is actually already a `String`.
- `File`/`URL` or another source if supported by your Jackson version and resource ownership is clear.

Do not turn an `InputStream` into a `String` just to call `readValue(String, Class)`. Doing so can allocate an extra large character buffer and a copy of the content.

### 2.1. Use `ObjectReader` When Target Type and Settings Are Fixed

`ObjectReader` is an immutable read configuration derived from `ObjectMapper`:

~~~java
ObjectReader orderReader = mapper.readerFor(Order.class);

Order first = orderReader.readValue(firstInputStream);
Order second = orderReader.readValue(secondInputStream);
~~~

You can create a reader once for a type or specific contract and reuse it. `ObjectReader` retains the target type and read options, making code intent explicit.

If different flows need different configurations, derive a reader variant with `with`/`without` rather than mutating the shared `ObjectMapper`.

## 3. Writing Objects Directly to an OutputStream

The serialization side can also produce unnecessary copies.

Direct approach:

~~~java
mapper.writeValue(outputStream, order);
~~~

Creating a string then converting to bytes:

~~~java
String json = mapper.writeValueAsString(order);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
outputStream.write(bytes);
~~~

The second approach must:
1. Serialize the object to a `String`.
2. Hold the `String` in memory.
3. Encode the `String` into a `byte[]`.
4. Write the `byte[]` to the stream.

If the final destination is an `OutputStream`, let Jackson write directly:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, order);
}
~~~

For HTTP responses, frameworks can usually use a Jackson message converter to write DTOs straight to the response stream. Avoid manually serializing to `String` and returning `String` if the framework can already serialize the object.

### 3.1. When Is `String` Still Reasonable?

A JSON `String` is appropriate if the application genuinely needs to:
- Return a string to an API requiring `String`.
- Create content for signing or hashing under a specific canonicalization flow.
- Pass the payload to an API that only accepts `String`.
- Display or store text content per product requirements.
- Compare or process text according to a defined rule.

Do not eliminate `String` mechanically. Simply avoid creating a `String` only to immediately convert it into bytes or re-parse it into an object.

## 4. Do Not Serialize and Deserialize Back the Same Object

A common wasteful pattern uses JSON as a bridge between two Java types:

~~~java
String json = mapper.writeValueAsString(source);
Target target = mapper.readValue(json, Target.class);
~~~

This performs a round trip through textual JSON:
- Serialize `source` into tokens.
- Encode tokens into JSON characters.
- Hold the `String`.
- Parse the `String` back into tokens.
- Deserialize tokens into `Target`.

If the goal is merely to convert an in-memory Java object to another Java type, consider `convertValue`:

~~~java
Target target = mapper.convertValue(source, Target.class);
~~~

`convertValue` does not create an intermediate JSON `String`. In Jackson Databind, it uses an internal token buffer mechanism to serialize and deserialize across types. Thus it avoids text encoding/parsing, though **it still performs a conversion pass and has a cost**. It is neither a cast nor zero-copy.

### 4.1. When Does `convertValue` Fit?

You can use `convertValue` when:
- Converting between two compatible in-memory DTOs.
- Converting an object into a `Map` to call a `Map`-based API.
- The source data is already a Java object, not request text needing parsing.
- Wanting to leverage Jackson annotations and serializers/deserializers for that conversion.

Example:

~~~java
CreateOrderCommand command = mapper.convertValue(
        requestDto,
        CreateOrderCommand.class
);
~~~

However, if `source` and `target` could be created directly from the same input, consider deserializing directly into the type you need. If you only need to copy a few fields, a constructor or dedicated mapper can be simpler and faster than `convertValue`.

### 4.2. `convertValue` Is Not a Validation Tool

`convertValue` can perform coercion and mapping per Jackson configuration. It does not prove data satisfies business constraints.

After conversion, you still need:
- Bean Validation.
- Domain rule checks.
- Permission and system state checks.
- Contract-compliant mapping error handling.

Do not use `convertValue` to mask errors by converting arbitrary inputs into a generic type and blindly accepting the result.

## 5. `treeToValue` and `valueToTree`: Use When a JSON Tree Is Truly Needed

`JsonNode` is useful when input structure is dynamic or the target type is not known upfront.

Example needing to read a discriminator first:

~~~json
{
  "kind": "invoice",
  "payload": {
    "invoiceNumber": "INV-100",
    "amount": 250000
  }
}
~~~

The application can read the tree:

~~~java
JsonNode root = mapper.readTree(inputStream);
String kind = root.path("kind").asText();

JsonNode payload = root.path("payload");

if ("invoice".equals(kind)) {
    Invoice invoice = mapper.treeToValue(
            payload,
            Invoice.class
    );
    processInvoice(invoice);
}
~~~

Here a tree is helpful because code must inspect the structure and select the target type based on content. `treeToValue` converts an existing node into a POJO without serializing the node to a `String` and parsing it again.

### 5.1. Do Not Pass an Entire Tree Through `String`

Avoid:

~~~java
JsonNode node = mapper.readTree(inputStream);

String intermediateJson = mapper.writeValueAsString(node);

Invoice invoice = mapper.readValue(
        intermediateJson,
        Invoice.class
);
~~~

If you already have a `JsonNode`, use `treeToValue`:

~~~java
Invoice invoice = mapper.treeToValue(node, Invoice.class);
~~~

The direct approach avoids generating and re-parsing new JSON text. However, the initial `JsonNode` tree has still been materialized in memory.

### 5.2. `valueToTree` Is Not Free Either

When you need to represent an object as a `JsonNode`:

~~~java
JsonNode tree = mapper.valueToTree(order);
~~~

`valueToTree` avoids creating an intermediate JSON `String`, but Jackson still must serialize the object into tokens and construct the node tree. If the application only needs a few values, calling getters directly is usually simpler and cheaper.

For instance, instead of:

~~~java
JsonNode tree = mapper.valueToTree(order);
long id = tree.path("id").asLong();
~~~

use:

~~~java
long id = order.getId();
~~~

Use a tree when you need to operate on JSON structure, not merely to read back fields a Java object already exposes.

## 6. Do Not Parse the Same Request Multiple Times

Some applications read a request into a tree to validate it, then read the same content again into a DTO:

~~~java
JsonNode root = mapper.readTree(body);

validateShape(root);

Order order = mapper.readValue(body, Order.class);
~~~

This may make sense if validation must operate on the tree and cannot be expressed with a DTO. But if checks only cover:
- Required fields.
- Data types.
- Numeric bounds.
- Empty strings.
- Object constraints.

then you can deserialize once into a DTO and run Bean Validation.

~~~java
OrderRequest request = mapper.readValue(
        inputStream,
        OrderRequest.class
);

Set<ConstraintViolation<OrderRequest>> violations =
        validator.validate(request);

if (!violations.isEmpty()) {
    throw new InvalidRequestException(violations);
}
~~~

A single parse plus object validation is usually easier to reason about than parsing the entire body into a tree and then parsing it again.

### 6.1. When Both Tree and DTO Are Useful

There are cases needing both:
- Retaining unknown extension fields.
- Selecting subtypes based on a custom discriminator.
- Applying JSON Patch or transforming a tree.
- Storing part of the original payload for forwarding.
- Checking a dynamic schema that a DTO cannot describe.

In those cases, build the tree once, operate directly on the tree, and convert only the needed branches to DTOs. Avoid repeating `readTree`, `writeValueAsString`, and `readValue` for the same payload.

## 7. Using `JsonParser` for Streaming Token Processing

If you only need to read a few fields or process elements of a large array one by one, there is no need to build a `JsonNode` for the entire document.

Jackson Core provides `JsonParser` to read tokens sequentially:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.FIELD_NAME
                && "eventType".equals(parser.currentName())) {
            parser.nextToken();
            String eventType = parser.getText();

            handleEventType(eventType);
        }
    }
}
~~~

The parser advances through the document in order. The application keeps only the values needed at that moment rather than constructing the whole tree.

Streaming fits when:
- Files or payloads are large.
- Only a subset of fields is needed.
- Records can be processed and released individually.
- Memory must be bounded.
- Data arrives from a continuous stream.

Streaming requires careful management of parser state in code. You must track the current token, know when to call `nextToken`, and know when to skip a subtree using `skipChildren`.

### 7.1. Reading Objects One by One in a Root Array

Suppose a file is a JSON array containing millions of records:

~~~json
[
  {"id": 1, "type": "created"},
  {"id": 2, "type": "updated"},
  {"id": 3, "type": "deleted"}
]
~~~

Do not read the whole array into a `List` if the application only needs to process each record. Iterate with the parser:

~~~java
ObjectReader eventReader = mapper.readerFor(Event.class);

try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new JsonParseException(
                parser,
                "Expected a JSON array"
        );
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        Event event = eventReader.readValue(parser);
        process(event);
    }
}
~~~

On each read, `ObjectReader` constructs one `Event` from the current object. After processing, the application can drop the reference to that event and continue to the next element.

If the root array may contain nulls or other token types, define how to handle them and check tokens before calling the reader. With untrusted input, bound size, depth, and record count.

### 7.2. Streaming Does Not Mean Zero-Copy

Even when reading directly from an `InputStream`, Jackson still needs to:
- Read bytes into a buffer.
- Decode characters.
- Create tokens.
- Instantiate Java objects if using data binding.
- Create `String` or number objects for retained fields.

Streaming avoids holding the entire document or JSON tree in memory. It does not eliminate all allocations.

## 8. Using `JsonGenerator` to Write Tokens Directly

When output has a simple structure or is too large to materialize as an object graph, write directly using `JsonGenerator`:

~~~java
try (JsonGenerator generator =
        mapper.getFactory().createGenerator(outputStream)) {

    generator.writeStartObject();
    generator.writeStringField("status", "accepted");
    generator.writeNumberField("processedCount", 120);
    generator.writeEndObject();
}
~~~

The generator handles escaping, quoting, and JSON structure. There is no need to build a `Map` and serialize it when output only has a few fields.

For complex structures, `ObjectWriter` is usually more readable and less error-prone. Switch to a manual generator only when:
- Output must be streamed incrementally.
- Data is too large to hold as an object graph.
- Exact token order or structure must be controlled.
- Combining data from multiple sources without creating a large intermediate object.

Do not use a manual generator for every small response. Low-level streaming code can be harder to maintain than the performance gain justifies.

## 9. Avoid Converting `InputStream` to `byte[]` or `String` Unnecessarily

A common pattern:

~~~java
byte[] body = inputStream.readAllBytes();
String json = new String(body, StandardCharsets.UTF_8);
Order order = mapper.readValue(json, Order.class);
~~~

Here the application holds `byte[]` and `String`, and then Jackson parses the `String`. For large payloads, memory may contain multiple copies simultaneously.

Read directly:

~~~java
Order order = mapper.readValue(inputStream, Order.class);
~~~

If the source is a file:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = mapper.readValue(input, Order.class);
}
~~~

If you need to verify a signature over the original bytes or support retries, buffering can be a valid requirement. In that case, enforce size limits, define buffer ownership, and avoid creating extra unnecessary `String`s.

### 9.1. `InputStream` and `Reader` Have Different Meanings

`InputStream` provides bytes; `Reader` provides already-decoded characters. If the data is UTF-8 JSON from the network or a file, passing the `InputStream` directly to Jackson usually lets the parser handle decoding according to the byte stream and encoding configuration.

If the application already has a `Reader` from a text source, use the `Reader` directly. Do not turn a `Reader` into a `String` only to parse and create another `Reader`.

## 10. Reusing `ObjectMapper`, `ObjectReader`, and `ObjectWriter`

Repeatedly creating `ObjectMapper` can be costly because the mapper must initialize the factory, modules, serializer/deserializer caches, and introspection metadata.

Avoid:

~~~java
public Order parse(String json) throws IOException {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.readValue(json, Order.class);
}
~~~

Configure the mapper once:

~~~java
public final class JsonSupport {
    public static final ObjectMapper MAPPER =
            JsonMapper.builder()
                    .findAndAddModules()
                    .build();

    public static final ObjectReader ORDER_READER =
            MAPPER.readerFor(Order.class);

    private JsonSupport() {
    }
}
~~~

Once configured, `ObjectMapper` can be reused across threads. Do not continue mutating mapper configuration while the application is using it.

`ObjectReader` and `ObjectWriter` are immutable configuration objects suitable for pre-creating per type or contract:

~~~java
ObjectReader orderReader = mapper.readerFor(Order.class);
ObjectWriter orderWriter = mapper.writerFor(Order.class);
~~~

You can create a variant for a specific operation:

~~~java
ObjectWriter prettyWriter = orderWriter.with(
        SerializationFeature.INDENT_OUTPUT
);
~~~

Using readers/writers avoids repeating type and feature configuration on every request.

### 10.1. Be Careful with Per-Request Configuration

If each request needs a different option, create a reader/writer variant from the configured mapper instead of mutating the shared mapper.

Example:

~~~java
ObjectReader strictOrderReader = mapper
        .readerFor(Order.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Do not toggle features on a global `ObjectMapper` between two requests, as this can cause unpredictable behavior under concurrent execution.

## 11. Do Not Convert a POJO to a `Map` Just to Access Properties

`Map` is useful for flexible structures, yet converting a DTO into a `Map` just to read a few values creates extra collections and boxing.

Avoid:

~~~java
Map<String, Object> values = mapper.convertValue(
        order,
        new TypeReference<Map<String, Object>>() {}
);

String currency = (String) values.get("currency");
~~~

Use getters:

~~~java
String currency = order.getCurrency();
~~~

`Map` fits when:
- The schema is not fixed.
- Consumers accept dynamic fields.
- Extension data must be represented.
- Integrating with an API that genuinely requires `Map`.
- Handling generic key/value data.

When the schema is known, DTOs usually provide better type safety and avoid `String`-keyed lookups.

## 12. Only Materialize `JsonNode` When Tree Operations Are Needed

`JsonNode` is very useful for:
- JSON Patch.
- Comparing two JSON structures.
- Accessing optional fields by path.
- Preserving unknown properties.
- Selecting target types via custom discriminators.
- Modifying payloads before serializing again.

But if you only need to inspect a fixed field, you can use a DTO or a streaming parser.

Example needing to modify a field in a dynamic payload:

~~~java
ObjectNode root = (ObjectNode) mapper.readTree(inputStream);
root.put("processed", true);

mapper.writeValue(outputStream, root);
~~~

A tree is a sensible choice because the application actually needs to alter the JSON structure.

Conversely, if you only need to add a field to a known object, add the property to the DTO and serialize that DTO. No need to convert the DTO to a tree and edit the tree.

## 13. Avoid Repeated Parsing, Converting, and Serializing in Loops

Another anti-pattern is creating a mapper or converting multiple times per element:

~~~java
for (String json : messages) {
    ObjectMapper mapper = new ObjectMapper();
    JsonNode node = mapper.readTree(json);
    Event event = mapper.treeToValue(node, Event.class);
    process(event);
}
~~~

If the target type is fixed, read directly with a configured reader:

~~~java
ObjectReader eventReader = mapper.readerFor(Event.class);

for (String json : messages) {
    Event event = eventReader.readValue(json);
    process(event);
}
~~~

If `messages` comes from a stream or file with many records, it is better to use a sequential parser/reader to avoid holding every `String` in a `List`.

What to avoid:
- Creating `ObjectMapper` inside a loop.
- Parsing into a tree and immediately converting to a POJO.
- Serializing an object to `String` and parsing it back.
- Creating a `Map` just to read fields that already have getters.
- Holding multiple copies of payloads in a batch.

## 14. Custom Serializers/Deserializers Can Eliminate Post-Processing Steps

Sometimes applications serialize a DTO to a `JsonNode` or `Map`, then fix field names, date formats, or nested structures in a post-processing loop.

If that format is a stable contract, you can use annotations or a custom serializer/deserializer to define the representation directly.

Example custom serializer writing a date type in a specific format:

~~~java
public class LocalDateSerializer
        extends JsonSerializer<LocalDate> {

    private static final DateTimeFormatter FORMATTER =
            DateTimeFormatter.ISO_LOCAL_DATE;

    @Override
    public void serialize(
            LocalDate value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {

        generator.writeString(FORMATTER.format(value));
    }
}
~~~

Register the serializer through an appropriate module or annotation. That way, the object is serialized to the wire format from the start without building a tree and editing fields afterward.

However, custom serializers add complexity and can affect multiple APIs sharing that type. Use them only when the representation is part of the contract and cannot be expressed clearly with annotations or a dedicated DTO.

## 15. When Tokens Must Be Re-Read, `TokenBuffer` Can Make Sense

`JsonParser` is forward-only: once a token has been read past, a standard parser cannot rewind to older tokens.

If one component needs to read a discriminator first and another component needs to deserialize the whole object from the beginning, token buffering may be needed.

Jackson provides `TokenBuffer` to retain tokens in memory and create a new parser to replay them. This is an intermediate representation, yet it serves a specific purpose: allowing token replay without serializing to JSON text.

Use `TokenBuffer` when:
- Part of a pipeline must look ahead at tokens.
- The same token stream must later be replayed.
- The original source cannot be re-read.
- You want to avoid generating an intermediate JSON `String`.

Do not use `TokenBuffer` if you can:
- Read the discriminator and select subtypes using standard `@JsonTypeInfo`.
- Use a custom deserializer to coordinate reading.
- Read the source directly into the target type.
- Store a couple of small values instead of the entire token stream.

`TokenBuffer` still consumes memory proportional to token count and size. It is not a zero-copy mechanism.

## 16. Choosing Between POJO, `JsonNode`, `Map`, and Streaming Parser

| Need | Typically Appropriate Choice | Reason |
|---|---|---|
| Fixed schema, clear target type | POJO + `ObjectReader` | Direct data binding and type safety |
| Dynamic JSON, need structural edits | `JsonNode` | Convenient tree access and transformation |
| Dynamic key/value fields | `Map` | No fixed model required |
| Very large file, per-record processing | `JsonParser` + `ObjectReader` | Avoids holding entire document |
| Large output or incremental token creation | `JsonGenerator` | Writes sequentially to stream |
| Converting Java object to compatible DTO | `convertValue` or dedicated mapper | No textual JSON round trip |
| Converting `JsonNode` to POJO | `treeToValue` | No intermediate `String` created |
| Need to replay already-read tokens | `TokenBuffer` | Holds token stream in memory |

Do not choose streaming merely because it sounds fast. If payloads are small and POJOs are simple, `readValue` is both concise and efficient. Streaming is worthwhile when you need memory control, sequential processing, or large-format handling.

## 17. Measure Performance Instead of Guessing

An approach with fewer conversion steps usually reduces allocation, yet actual improvement depends on:
- Payload size.
- Object graph depth.
- Field count.
- Custom serializers/deserializers.
- Mapper configuration.
- Source and sink speed.
- Request rate.
- Post-deserialization business processing cost.

Do not conclude from line count or a single local run.

### 17.1. Comparing Equivalent Pipelines

A benchmark can compare:

1. Direct `readValue` from `byte[]` or `InputStream`.
2. `readTree` followed by `treeToValue`.
3. `readTree`, `convertValue` to `Map`, then `convertValue` to DTO.
4. Parsing a `String` re-serialized from JSON.
5. Streaming parser for a multi-record file.

Ensure each option produces the same result and executes the same validation/business work. If one option skips work that another performs, the comparison is unfair.

### 17.2. Using JMH for Microbenchmarks

JMH is suitable for measuring throughput, latency, and allocation in a JVM with controlled warmup/forks.

Principles:
- Use payloads representative of production.
- Warm up before measuring.
- Run multiple forks to reduce JVM state interference.
- Use `Blackhole` or return results to avoid dead-code elimination.
- Measure allocation rate and GC, not only time.
- Keep mapper configuration identical.
- Separate parse, conversion, and business processing costs if needed.

Do not use a simple `System.nanoTime` loop as a final conclusion. JIT compilation, GC, CPU scaling, and caches can distort results.

### 17.3. End-to-End Measurement

Microbenchmarks reveal the cost of a code snippet. Production also involves network, database, validation, logging, response serialization, and concurrency.

After local optimization, observe:
- Throughput.
- p50/p95/p99 latency.
- Heap allocation.
- GC frequency and pauses.
- Payload size.
- CPU utilization.
- Concurrent request count.

A faster parsing pipeline may not noticeably improve request latency if the database is the bottleneck.

## 18. Cases Where Intermediate Representations Are the Right Choice

Do not strip out every intermediate step. Some requirements make `JsonNode`, `Map`, `byte[]`, or `TokenBuffer` the right choice.

**`JsonNode`** fits when schemas are dynamic, trees need editing, custom structural checks are required, or unknown fields must be preserved.

**`Map`** fits when working with extension data or APIs accepting dynamic key/value pairs.

**`byte[]`** fits when signing raw bytes, retrying the same payload, calling binary APIs, or holding a bounded buffer.

**`String`** fits when contracts require text, display is needed, or passing to string-only APIs.

**`TokenBuffer`** fits when replaying a token stream without being able to re-read the source.

Ask: what capability does this representation provide that the direct path does not? If there is no concrete answer, you may be creating an unnecessary intermediate step.

## 19. Considerations When Using Streams

Reading directly from an `InputStream` avoids application-created intermediate buffers, but requires proper resource and error management.

- Clearly define who owns and closes `InputStream`/`OutputStream`.
- Do not re-read an already-consumed stream unless the source supports reset/seek or data was intentionally buffered.
- Enforce limits on request size, record count, and JSON depth.
- Handle EOF and truncated JSON.
- Do not assume a stream always has the entire payload available immediately.
- If retries are needed, design a replayable source or keep a bounded buffer.
- Do not hold parsers/generators longer than the request lifecycle unnecessarily.

In web frameworks, letting the framework manage body streams is usually safer than reading the body multiple times in filters and controllers.

## 20. Process for Simplifying a Jackson Pipeline

When encountering code with many conversion steps, trace the payload path:

1. Identify the initial data source: bytes, stream, `Reader`, or `String`.
2. Identify the final target type and whether the schema is fixed.
3. Note every step creating a `String`, `byte[]`, `JsonNode`, `Map`, or `TokenBuffer`.
4. For fixed schemas, try `readValue` directly into the DTO.
5. For in-memory Java objects, consider `convertValue` or explicit mapping instead of a textual JSON round trip.
6. With an existing `JsonNode`, use `treeToValue` when converting the node to a POJO.
7. With output streams, use `writeValue` instead of `writeValueAsString` followed by byte encoding.
8. For large files, process tokens or records via streaming.
9. Retain intermediate representations only when inspecting, transforming, replaying, or forwarding data.
10. Reuse configured `ObjectMapper` and readers/writers.
11. Measure allocation, GC, and latency on realistic payloads.
12. Re-verify error handling, validation, resource ownership, and data compatibility after changes.

## 21. Common Anti-Patterns

| Anti-pattern | Cost or Risk | Simpler Alternative |
|---|---|---|
| `readTree` then `treeToValue` immediately | Builds entire tree then builds POJO | Direct `readValue` |
| `writeValueAsString` then `readValue` | Serialize, encode, parse back | `convertValue` or explicit mapping |
| `writeValueAsString` then `getBytes` | Creates `String` and `byte[]` | `writeValue(OutputStream, value)` |
| `readAllBytes` then build `String` then parse | Keeps multiple payload copies | `readValue(InputStream, Type)` |
| POJO to `Map` just to call getters | Creates `Map` and boxing | Use getters |
| New `ObjectMapper` per request | Repeats configuration and loses caches | Reuse mapper |
| Parsing the same request twice | Reads and materializes payload repeatedly | Deserialize once then validate DTO |
| `JsonNode` just to read fixed fields | Builds unnecessary tree | DTO or `JsonParser` |
| `readAll` on huge files | Keeps all records in heap | Iterate sequentially |
| Custom tree rewrite for fixed format | Builds tree and post-processing loop | DTO or custom serializer |

## 22. Key Takeaways

- A direct path from `InputStream`/`Reader` to POJO is usually appropriate when the schema is known.
- Writing directly with `ObjectWriter` or `ObjectMapper` to an `OutputStream` avoids intermediate `String` and `byte[]` objects.
- Never serialize and deserialize the same object back just to change types; consider `convertValue` or explicit mapping.
- `convertValue` avoids textual JSON round-tripping yet still converts via an internal token buffer; it is not zero-copy.
- `treeToValue` converts an existing `JsonNode` to a POJO without serializing the node to a `String`.
- `valueToTree` still traverses the object and builds a tree; use it when JSON structural manipulation is needed.
- `JsonNode` fits dynamic schemas, tree transformations, and extension fields.
- `JsonParser`/`JsonGenerator` fit streaming and processing large data.
- `MappingIterator` or a parser loop avoids holding an entire file in a `List`.
- `TokenBuffer` should only be used when replaying a token stream is necessary.
- Reuse `ObjectMapper` after configuration; use `ObjectReader`/`ObjectWriter` for specific types and contracts.
- Streaming reduces the need to hold the entire document, but does not eliminate all allocations.
- Do not optimize on gut feeling alone; measure throughput, latency, allocation, and GC with representative data.
- Remove an intermediate representation only when it provides no needed processing value.

Optimizing a Jackson pipeline begins by seeing clearly which representations data passes through. If the schema is known, read straight into a DTO and write straight to a stream. If dynamic structure is needed, build a `JsonNode` once and manipulate that tree. If large data must be processed, use streaming parsers/generators. When every representation is created for a specific reason, the application reduces allocation and duplicate parse/serialize work while keeping code readable, safe, and true to contract.
