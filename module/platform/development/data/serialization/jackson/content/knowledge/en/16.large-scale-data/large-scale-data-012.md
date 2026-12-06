# Choosing TokenBuffer When Forwarding or Re-Reading Structures

In Jackson, `JsonParser` reads JSON token by token and `JsonGenerator` writes JSON token by token. This streaming approach saves memory when the application only needs to pass through the data once. However, there are situations where the application needs to temporarily buffer part of a structure to inspect it ahead of time, re-read it, pass it to another processing step, or write it out after deciding how to handle it. `TokenBuffer` is designed for that purpose.

`TokenBuffer` is an in-memory token buffer in Jackson Databind (`com.fasterxml.jackson.databind.util.TokenBuffer`). It acts as a `JsonGenerator` to accept tokens and can create new `JsonParser` instances to re-read the recorded tokens. As a result, the application can forward JSON structures between the streaming API and Databind without immediately converting all data into a JSON string or `JsonNode`.

`TokenBuffer` is useful when you need to **buffer temporarily and re-read**, **copy a structure from a parser**, or **transfer tokens from one processing step to another**. It still holds data in the heap; if the buffer stores an entire very large document, memory still grows with the amount of buffered tokens. Thus, `TokenBuffer` is a flexible intermediate tool, not a constant-memory streaming solution.

## 1. Where Does TokenBuffer Fit in Jackson's Architecture?

Jackson can operate at multiple levels:

- **Streaming:** `JsonParser` reads tokens, `JsonGenerator` writes tokens.
- **Tree model:** `JsonNode` holds object/array structures as a tree for random access and modification.
- **Databind:** `ObjectMapper`, `ObjectReader`, and `ObjectWriter` map between JSON tokens and Java objects.
- **TokenBuffer:** stores a sequence of tokens in the heap, allowing that sequence to be replayed via a parser or serialized to another generator.

Data flow diagram:

```text
JSON source
    |
    v
JsonParser -----> TokenBuffer -----> New JsonParser
                     |                    |
                     |                    +--> ObjectMapper.readValue(...)
                     |                    +--> ObjectMapper.readTree(...)
                     |
                     +------------------------> Another JsonGenerator
                                                (serialize buffer)

Java object / JsonNode ----> ObjectMapper / JsonGenerator
                                   |
                                   v
                              TokenBuffer
```

`TokenBuffer` stores tokens and their corresponding values, not a verbatim copy of the input JSON bytes. It is not meant to preserve original whitespace, line breaks, escape styles, or exact lexical formatting of the document.

## 2. Creating a TokenBuffer and Writing Tokens to It

`TokenBuffer` resides in the `com.fasterxml.jackson.databind.util` package, so the project requires Jackson Databind. A commonly used constructor accepts an `ObjectCodec` and a native type IDs flag:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.util.TokenBuffer;

ObjectMapper mapper = new ObjectMapper();
TokenBuffer buffer = new TokenBuffer(mapper, false);
```

Passing the mapper gives the buffer a codec when object-related operations are needed. The `false` argument indicates the buffer is not configured to store native type IDs from streaming backends that support them. For typical applications handling plain JSON, this is the standard initialization.

`TokenBuffer` has a write API similar to `JsonGenerator`, so structures can be constructed directly:

```java
buffer.writeStartObject();
buffer.writeNumberField("id", 101);
buffer.writeStringField("name", "An");
buffer.writeBooleanField("active", true);
buffer.writeEndObject();
```

Tokens are stored in the buffer rather than written immediately to a file or network. When needed, the application can create a parser to re-read them or flush the buffer to a target generator.

Because `TokenBuffer` extends `JsonGenerator`, operations such as `writeStartObject`, `writeFieldName`, `writeString`, `writeNumber`, `writeStartArray`, `writeEndArray`, `writeObject`, and `writeTree` can be used in their appropriate contexts. JSON grammar rules still apply: every field name must have a value, and containers must close in the proper order.

## 3. Re-Reading the Buffer with asParser

Once tokens are written, call `asParser(...)` to create a `JsonParser` that reads back the buffer contents:

```java
try {
    buffer.writeStartObject();
    buffer.writeNumberField("id", 101);
    buffer.writeStringField("name", "An");
    buffer.writeEndObject();

    try (JsonParser parser = buffer.asParser(mapper)) {
        JsonNode node = mapper.readTree(parser);
        System.out.println(node.get("name").asText());
    }
} finally {
    buffer.close();
}
```

`asParser(mapper)` creates a new parser configured with the provided codec. You can use this parser with `ObjectMapper.readTree(...)`, `readValue(...)`, or the streaming API to process token by token.

Importantly, `asParser(...)` does not return the original source parser. It creates a read cursor over the data stored in the buffer. Therefore, you can create another parser for another read pass while the buffer still exists.

## 4. Reading the Same Structure Multiple Times

A classic use case is needing to inspect a structure first and then deserialize it into a specific Java type. Instead of parsing the original source multiple times, you can buffer tokens once and create multiple independent parsers.

```java
TokenBuffer buffer = new TokenBuffer(mapper, false);

try {
    buffer.writeStartObject();
    buffer.writeNumberField("id", 101);
    buffer.writeStringField("name", "An");
    buffer.writeEndObject();

    // Pass 1: inspect structure as JsonNode.
    try (JsonParser treeParser = buffer.asParser(mapper)) {
        JsonNode tree = mapper.readTree(treeParser);
        System.out.println(tree.fieldNames());
    }

    // Pass 2: deserialize the same tokens into a DTO.
    try (JsonParser userParser = buffer.asParser(mapper)) {
        User user = mapper.readValue(userParser, User.class);
        process(user);
    }
} finally {
    buffer.close();
}
```

Each parser maintains its own reading position. Exhausting the first parser does not advance the second parser to the end. The buffer must remain alive for as long as the parsers need to read it.

Re-reading is useful when the target type can only be determined after inspecting part of the structure, or when a pipeline needs to inspect metadata before passing the payload to a subsequent deserialization step. If the target type is known upfront and only one read pass is needed, reading directly from the source parser is usually simpler.

## 5. Copying a Structure from JsonParser into TokenBuffer

`TokenBuffer` is frequently used to capture a root value or a JSON branch where a parser is currently positioned. You can use `copyCurrentStructure(...)` to copy the current token along with its entire child structure.

```java
JsonFactory factory = mapper.getFactory();

try (JsonParser source = factory.createParser(inputStream)) {
    // Advance the parser to the first token of the value to capture.
    JsonToken token = source.nextToken();
    if (token == null) {
        throw new IOException("JSON input is empty");
    }

    TokenBuffer buffer = new TokenBuffer(mapper, false);
    try {
        buffer.copyCurrentStructure(source);

        try (JsonParser replay = buffer.asParser(mapper)) {
            JsonNode copied = mapper.readTree(replay);
            process(copied);
        }
    } finally {
        buffer.close();
    }
}
```

`copyCurrentStructure(source)` starts from the current token. If the current token is `START_OBJECT` or `START_ARRAY`, it copies the entire nested structure up to the matching closing token. If the current token is a scalar, it copies that scalar.

After copying, the source parser has advanced past the copied structure. The application can continue reading the remainder of the source document if the contract allows. To copy individual elements of an array, advance the parser token by token and invoke copy at the start token of each element.

Never call `copyCurrentStructure` before the parser is positioned on the token of the desired value. If `getCurrentToken()` is `null`, call `nextToken()` and check the result first.

## 6. Forwarding a Structure from TokenBuffer to JsonGenerator

Once the buffer holds tokens, you can emit its contents to another generator using `serialize(...)`:

```java
TokenBuffer buffer = new TokenBuffer(mapper, false);

try {
    buffer.writeStartObject();
    buffer.writeStringField("code", "A1");
    buffer.writeNumberField("quantity", 5);
    buffer.writeEndObject();

    try (JsonGenerator output = mapper.createGenerator(outputStream)) {
        output.writeStartObject();
        output.writeStringField("source", "inventory-service");
        output.writeFieldName("payload");

        buffer.serialize(output);

        output.writeEndObject();
    }
} finally {
    buffer.close();
}
```

The output has the structure:

```json
{
  "source": "inventory-service",
  "payload": {
    "code": "A1",
    "quantity": 5
  }
}
```

The target generator is responsible for the outer object. `buffer.serialize(output)` emits the stored tokens at the value position of the `payload` field. Therefore, the buffer must contain one complete value appropriate for that position.

`serialize(...)` is useful when a step generating or transforming tokens is decoupled from the final output step. If tokens can be written directly to the target generator, an intermediate buffer is unnecessary.

## 7. Combining TokenBuffer with ObjectMapper and Databind

`TokenBuffer` can bridge streaming and Databind. For example, an application receives a JSON structure from a parser, buffers it, and then deserializes it into a DTO once the target type is decided:

```java
TokenBuffer buffer = new TokenBuffer(mapper, false);

try {
    buffer.copyCurrentStructure(sourceParser);

    try (JsonParser replay = buffer.asParser(mapper)) {
        Order order = mapper.readValue(replay, Order.class);
        process(order);
    }
} finally {
    buffer.close();
}
```

You can read into a `JsonNode` first to check control fields, then create a second parser to deserialize into the matching subtype or DTO. For example, a payload has a `kind` field deciding the message type:

```java
String kind;

try (JsonParser parser = buffer.asParser(mapper)) {
    JsonNode header = mapper.readTree(parser);
    kind = header.path("kind").asText();
}

Class<?> targetType = switch (kind) {
    case "created" -> CreatedEvent.class;
    case "cancelled" -> CancelledEvent.class;
    default -> throw new IOException("Unsupported event kind: " + kind);
};

try (JsonParser parser = buffer.asParser(mapper)) {
    Object event = mapper.readValue(parser, targetType);
    process(event);
}
```

This example illustrates deciding the type from metadata. In real applications, use an explicit type registry/allowlist and never accept arbitrary class names from a payload to load classes or deserialize arbitrary types.

## 8. How Does TokenBuffer Differ from JsonNode and Byte/String Buffers?

These tools can all hold temporary data, but they store different representations.

| Mechanism | Storage | Strengths | Limitations |
|---|---|---|---|
| `TokenBuffer` | Sequence of tokens and values in heap | Replays tokens, bridges streaming and Databind, can create parsers multiple times | Not a copy of JSON bytes; memory grows with token volume |
| `JsonNode` | Tree of object/array and scalar nodes | Random access, field lookup, tree modification | Allocates nodes and containers; must retain entire tree for access |
| `String` / `StringWriter` | JSON text | Easy to store, log, or pass as text | May require re-encoding/re-parsing; does not hold typed token state |
| `byte[]` / `ByteArrayOutputStream` | Encoded JSON bytes | Preserves output bytes and can forward directly | May require re-parsing; allocating/copying large byte arrays consumes heap |
| File or spool stream | Bytes on storage/stream | Can handle large data without holding everything in heap | Requires managing I/O, errors, lifecycle, and cleanup |

Choose based on what the application needs to do:

- Need repeated field lookups or tree edits: `JsonNode` is usually more intuitive.
- Need to replay tokens or defer deserialization: `TokenBuffer` fits well.
- Need to preserve exact bytes for digital signatures, hashing, or verbatim forwarding: keep the source bytes; `TokenBuffer` does not preserve lexical representation.
- Need single-pass low-memory processing: direct streaming is usually better.

## 9. TokenBuffer Is Not a Constant-Memory Solution

The word "buffer" sometimes leads people to think data is spooled to a temporary file or bounded memory. `TokenBuffer` keeps tokens in JVM memory. As token count increases, the buffer must store additional segments and associated values.

For instance, if a JSON array has one million elements and the entire array is copied into a `TokenBuffer`, the buffer still has to store tokens for all one million elements. Avoiding `JsonNode` allocation may save some tree-model node/container overhead, yet it does not turn the operation into bounded-memory streaming.

Actual memory consumption depends on token count, field names, scalar values, nesting structure, data types, and Jackson version. There is no fixed multiplier guaranteeing `TokenBuffer` is always smaller than `JsonNode` or always faster than re-parsing the source.

If the document is too large, consider:

- Buffering only the needed branch instead of the entire root document.
- Processing record by record and releasing the corresponding buffer.
- Using direct streaming if re-reading is unnecessary.
- Spooling to a file or byte stream if processing must be deferred while data exceeds the heap budget.

## 10. TokenBuffer Does Not Preserve Verbatim JSON

`TokenBuffer` stores token representations and values, not the exact original input characters byte for byte. When replayed through a generator, the JSON may have different whitespace, different escaping, or different numeric formatting while carrying the same JSON value.

For example, two inputs:

```json
{"amount":1.0}
```

```json
{ "amount" : 1.00 }
```

may represent equivalent values in many contexts, yet differ in lexical representation. After parsing and buffering tokens, do not expect output to retain the exact original decimal digits, whitespace, or escaping.

Consequently, never use `TokenBuffer` to preserve bytes for digital signatures, hashes of raw payloads, forensic capture, or byte-identical proxy forwarding requirements. In those cases, retain the original bytes or use a dedicated raw-payload storage mechanism while controlling encoding and framing.

## 11. Lifecycle Management and Independent Parsers

`TokenBuffer` holds objects and values in the heap until no references remain and they can be reclaimed by GC. Close the buffer after finishing writing/re-reading, and close each parser created via `asParser(...)` per resource conventions.

An easy-to-manage pattern is:

```java
TokenBuffer buffer = new TokenBuffer(mapper, false);
try {
    // Write or copy tokens into buffer.

    try (JsonParser replay = buffer.asParser(mapper)) {
        // Re-read tokens.
    }
} finally {
    buffer.close();
}
```

Closing the replay parser does not replace releasing references to the buffer. If the application holds the buffer in a cache, queue, or long-lived field, the data remains retained in the heap. Avoid creating buffers and retaining them unboundedly per request.

Once writing to the buffer is complete, treat it as read-only during the replay phase. Avoid writing additional tokens while creating parsers or reading the buffer from multiple places without explicit synchronization. The predictable pattern is finishing the buffer first, then creating the required parsers.

## 12. Error Handling When Buffering Structures

`TokenBuffer` can receive tokens from a source parser or from generator calls. If the source parser hits malformed JSON during copying, the copy operation may throw `JsonParseException` or `IOException` before the buffer contains a complete structure. If code writes tokens manually and forgets to close containers, buffer data may not form a complete root value.

Some principles:

1. Copy only when the parser is positioned on the first token of the value to capture.
2. Let `copyCurrentStructure(...)` consume the entire child structure; do not manually skip closing tokens mid-way.
3. If writing tokens manually, close every opened object/array.
4. During replay, validate the root type and deserialize into the chosen target type.
5. If the buffer contains data from external sources, apply input limits and schema validation at an appropriate stage.
6. Close the buffer in `finally` or try-with-resources after all replay parsers have finished.

`TokenBuffer` is solely a mechanism for storing and replaying tokens. It does not automatically validate that a payload satisfies business rules or access permissions.

## 13. Comprehensive Example: Buffering a Payload to Classify and Deserialize

Suppose a stream contains multiple JSON events in an array. Each event has a `type` field, and the application must read metadata before knowing the target class. You can copy each event object into a `TokenBuffer`, inspect `type`, and then re-read it into the matching DTO.

```java
public void processEvents(
        InputStream input,
        ObjectMapper mapper
) throws IOException {
    try (JsonParser source = mapper.getFactory().createParser(input)) {
        if (source.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected an array of events");
        }

        while (source.nextToken() == JsonToken.START_OBJECT) {
            TokenBuffer buffer = new TokenBuffer(mapper, false);
            try {
                // Copy the entire current event object.
                buffer.copyCurrentStructure(source);

                String type;
                try (JsonParser headerParser = buffer.asParser(mapper)) {
                    JsonNode header = mapper.readTree(headerParser);
                    type = header.path("type").asText();
                }

                switch (type) {
                    case "created" -> {
                        try (JsonParser eventParser = buffer.asParser(mapper)) {
                            CreatedEvent event = mapper.readValue(
                                    eventParser,
                                    CreatedEvent.class
                            );
                            processCreated(event);
                        }
                    }
                    case "cancelled" -> {
                        try (JsonParser eventParser = buffer.asParser(mapper)) {
                            CancelledEvent event = mapper.readValue(
                                    eventParser,
                                    CancelledEvent.class
                            );
                            processCancelled(event);
                        }
                    }
                    default -> throw new IOException(
                            "Unsupported event type: " + type
                    );
                }
            } finally {
                buffer.close();
            }
        }

        if (source.currentToken() != JsonToken.END_ARRAY) {
            throw new IOException("Malformed event array");
        }
    }
}
```

This example illustrates the pattern of copying each event and re-reading it. In production code, add checks for array termination, unexpected tokens, null elements, or scalar types; also check for trailing tokens after the root per the contract. Because each buffer only holds one event, temporary data is bounded by the largest event size rather than the entire array.

If an event can itself be very large, even per-event buffering needs size limits or a switch to direct streaming processing. Do not use `TokenBuffer` as a way to bypass payload size limits.

## 14. When Should You Choose TokenBuffer?

| Scenario | Suitable choice | Reason |
|---|---|---|
| Read a structure from a parser and deserialize later | `TokenBuffer` | Stores tokens and creates replay parsers |
| Inspect metadata first, then choose a DTO | `TokenBuffer` | Can read headers then replay the payload |
| Buffer tokens temporarily and emit to another generator | `TokenBuffer` | Acts as a generator and supports `serialize(...)` |
| Access arbitrary fields or edit a tree | `JsonNode` | Tree model is convenient for random operations |
| Single-pass processing with no need to retain | Direct `JsonParser` | Avoids buffering the entire structure |
| Preserve original JSON bytes verbatim | `byte[]`, file, or raw stream | `TokenBuffer` does not preserve lexical bytes |
| Process large payloads exceeding the heap budget | Streaming or spool storage | `TokenBuffer` still resides in the heap |

`TokenBuffer` fits best when an intermediate point with replay capability is needed between processing steps. If there is no need to re-read or forward tokens, adding a buffer only increases complexity and memory usage.

## 15. Key Takeaways

`TokenBuffer` is a `JsonGenerator` that stores tokens in the heap and can create new `JsonParser` instances via `asParser(...)` to re-read them. It lets you copy structures from a parser with `copyCurrentStructure(...)`, read the same tokens multiple times, defer choosing the target type, and forward tokens to another generator with `serialize(...)`.

`TokenBuffer` stores token representations rather than verbatim JSON bytes; it does not preserve whitespace/lexical representation and is unsuitable for signatures or byte-identical forwarding. It is also not a constant-memory solution: a large buffer still holds a large number of tokens in the heap. Use it for moderately sized structures requiring replay, scope buffers to individual elements when handling large data, close parsers/buffers cleanly in their lifecycle, and choose `JsonNode`, direct streaming, or byte/file buffers according to the requirement.
