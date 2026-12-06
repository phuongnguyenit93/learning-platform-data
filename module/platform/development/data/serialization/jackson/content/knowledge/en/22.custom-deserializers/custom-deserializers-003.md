# Reading a Data Region as a Tree for Local Processing

When writing a custom deserializer in Jackson, sometimes the application does not need to process the entire JSON token by token. Instead, one property has a flexible structure or varies by event type, while the rest of the DTO still has a fixed schema. You can read just that property's value as a `JsonNode` tree, inspect the required fields, and then convert part of the node into the appropriate Java type.

This combines the **Streaming API** with the **Tree Model**: the parser still reads the outer document as a stream and Databind handles the other properties as usual; the custom deserializer only materializes the JSON region it is responsible for into a local tree.

For example, an envelope has `eventId`, `receivedAt`, and `payload`. The `payload` structure changes depending on `kind`, so the custom deserializer can read just the payload into a `JsonNode`, inspect `kind`, and convert `data` into the corresponding DTO. Fields outside the payload are still bound directly into `EventEnvelope` by Jackson.

## 1. Why Read a JSON Region as a Tree?

There are two common approaches to processing JSON:

- **Streaming API:** `JsonParser` reads token by token. This saves memory and tightly controls processing order, but code must manually manage object, array, and field state.
- **Tree Model:** `JsonNode` represents JSON as a tree of objects, arrays, and values. This makes accessing by field name and inspecting structure easy, but requires holding the read JSON region in memory.

Custom deserializers often need a balance. For example:

- One property has a dynamic schema, while the remaining properties have clear types.
- A `payload` field has multiple variants and needs a discriminator check before choosing a DTO.
- You only need to read part of an object to validate or normalize data.
- You want to retain some unknown fields as a `JsonNode` for later processing.
- You want to use convenient APIs such as `path()`, `get()`, `isObject()`, `isArray()` on the region being deserialized.

In these cases, you do not have to read the entire root document with `ObjectMapper.readTree()`. A custom deserializer can read just the current value that Jackson delegates to it.

## 2. Where Is the Parser Positioned When a Custom Deserializer Is Called?

Suppose the outer DTO is:

```java
public class EventEnvelope {
    private String eventId;

    @JsonDeserialize(using = EventPayloadDeserializer.class)
    private EventPayload payload;

    private Instant receivedAt;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public EventPayload getPayload() {
        return payload;
    }

    public void setPayload(EventPayload payload) {
        this.payload = payload;
    }

    public Instant getReceivedAt() {
        return receivedAt;
    }

    public void setReceivedAt(Instant receivedAt) {
        this.receivedAt = receivedAt;
    }
}
```

When Databind reads JSON and reaches the `payload` property, Jackson calls `EventPayloadDeserializer.deserialize(...)`. The parser is positioned at the first token of the **payload value**. If `payload` is an object, the current token is typically `START_OBJECT`; if it is an array, the current token is `START_ARRAY`; if it is a scalar, the parser stands on the corresponding scalar token.

Input JSON:

```json
{
  "eventId": "EVT-1001",
  "payload": {
    "kind": "invoice.paid",
    "data": {
      "invoiceId": "INV-9001",
      "amount": 1250.50
    },
    "trace": {
      "source": "billing",
      "attempt": 1
    }
  },
  "receivedAt": "2026-11-12T08:30:00Z"
}
```

The deserializer for `payload` receives only the value corresponding to the `payload` object. It does not receive the outer `EventEnvelope` object as its current node. After the custom deserializer finishes reading the payload, Jackson continues reading the remaining properties of the envelope in the normal stream.

This is the key point of local processing: **the created tree starts at the value the deserializer is responsible for, and does not automatically include the entire root document**.

## 3. Reading the Current Value into JsonNode via ObjectCodec

Inside a custom deserializer, a common way is to obtain `ObjectCodec` from the parser and call `readTree()`:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;

public class EventPayloadDeserializer extends StdDeserializer<EventPayload> {
    public EventPayloadDeserializer() {
        super(EventPayload.class);
    }

    @Override
    public EventPayload deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        JsonNode payloadNode = parser.getCodec().readTree(parser);

        // Process the local payloadNode tree here.
        return new EventPayload("unknown", payloadNode);
    }
}
```

`parser.getCodec()` is usually an `ObjectMapper` or a compatible `ObjectCodec` attached to the parser by Jackson when Databind invokes the custom deserializer. `readTree(parser)` reads one JSON value starting at the parser's current position and produces the corresponding node.

For an object payload, the result is usually an `ObjectNode`; for an array payload, an `ArrayNode`; for a scalar, a value node; for JSON null, the tree API represents it as `NullNode` if the tree read call is made for the null token.

In a custom deserializer invoked by `ObjectMapper`, the codec is usually already present. If the deserializer may also be invoked in an environment where a parser is manually created without a codec, check for null and report a clear configuration error rather than assuming a codec always exists:

```java
ObjectCodec codec = parser.getCodec();
if (codec == null) {
    throw JsonMappingException.from(
            parser,
            "Parser requires an ObjectCodec to read a subtree into JsonNode"
    );
}

JsonNode payloadNode = codec.readTree(parser);
```

## 4. readTree() Consumes One Value, Not a Single Token

A common mistake is thinking `readTree()` only reads the current token. In reality, it reads the entire JSON value at the parser's current position:

- If the value is a string, it reads that string.
- If the value is a number or boolean, it reads the corresponding scalar.
- If the value is an object, it reads the object up to its matching `END_OBJECT`, including all child objects.
- If the value is an array, it reads the array up to its matching `END_ARRAY`, including all nested elements.

For example, the parser stands at `START_OBJECT` of `payload`. After `codec.readTree(parser)`, the parser has consumed the entire payload object and is positioned at the closing token of that value. Jackson can then continue with the next property of the envelope object.

Do not call an extra `parser.nextToken()` inside the custom deserializer just to "close" the subtree after `readTree()` completes. Advancing the parser further can skip the next token that Databind needs to read.

Rule to remember: a custom deserializer must consume exactly the value it is responsible for and leave the parser at the position expected by Databind's contract when the method returns.

## 5. Checking the Tree Structure Before Reading Fields

Once you have a `JsonNode`, validate the root node and key fields before calling value-extraction methods:

```java
if (payloadNode == null || !payloadNode.isObject()) {
    throw JsonMappingException.from(
            parser,
            "payload must be a JSON object"
    );
}

JsonNode kindNode = payloadNode.get("kind");
if (kindNode == null || !kindNode.isTextual()) {
    throw JsonMappingException.from(
            parser,
            "payload.kind must be a string"
    );
}

String kind = kindNode.textValue();
```

Checking `isObject()` prevents code from assuming the payload is always an object. `get("kind")` returns Java `null` if the field does not exist; if the field exists with JSON null, the result is `NullNode`, so `isTextual()` still returns false.

You can use `path()` to avoid Java nulls when traversing multiple levels:

```java
JsonNode invoiceIdNode = payloadNode.path("data").path("invoiceId");
if (!invoiceIdNode.isTextual()) {
    throw JsonMappingException.from(parser, "data.invoiceId must be a string");
}
```

`path()` returns `MissingNode` when a field does not exist. Distinguish between `MissingNode` and `NullNode` if the contract needs to differentiate missing fields from fields explicitly sent as null.

## 6. Example: Reading a Discriminator and Converting Data to the Matching DTO

Suppose the payload has two event types:

```json
{
  "kind": "invoice.paid",
  "data": {
    "invoiceId": "INV-9001",
    "amount": 1250.50
  }
}
```

or:

```json
{
  "kind": "user.created",
  "data": {
    "userId": "USR-42",
    "email": "an@example.com"
  }
}
```

Data types declaration:

```java
import java.math.BigDecimal;

public record InvoicePaidData(String invoiceId, BigDecimal amount) {
}

public record UserCreatedData(String userId, String email) {
}

public record EventPayload(String kind, Object data) {
}
```

Custom deserializer:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectCodec;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;

public class EventPayloadDeserializer extends StdDeserializer<EventPayload> {
    public EventPayloadDeserializer() {
        super(EventPayload.class);
    }

    @Override
    public EventPayload deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        ObjectCodec codec = parser.getCodec();
        if (codec == null) {
            throw JsonMappingException.from(parser, "No ObjectCodec on parser");
        }

        JsonNode root = codec.readTree(parser);
        if (!root.isObject()) {
            throw JsonMappingException.from(parser, "payload must be an object");
        }

        JsonNode kindNode = root.get("kind");
        if (kindNode == null || !kindNode.isTextual()) {
            throw JsonMappingException.from(parser, "payload.kind must be a string");
        }

        JsonNode dataNode = root.get("data");
        if (dataNode == null || dataNode.isNull() || !dataNode.isObject()) {
            throw JsonMappingException.from(parser, "payload.data must be an object");
        }

        String kind = kindNode.textValue();
        Object data = switch (kind) {
            case "invoice.paid" -> codec.treeToValue(dataNode, InvoicePaidData.class);
            case "user.created" -> codec.treeToValue(dataNode, UserCreatedData.class);
            default -> throw JsonMappingException.from(
                    parser,
                    "Unsupported payload kind: " + kind
            );
        };

        return new EventPayload(kind, data);
    }
}
```

The code uses Java 14+ switch expressions (or Java 17+ with modern syntax). If the project uses Java 8/11, replace it with a switch statement and assign `data` in each branch.

Processing flow:

1. Read just the `payload` value into `JsonNode root`.
2. Verify that `payload` is an object.
3. Read `kind` and verify that it is a string.
4. Retrieve the child node `data` and validate its structure.
5. Select the Java class based on the discriminator.
6. Call `codec.treeToValue(dataNode, SomeDto.class)` to convert just the `data` node into a DTO.
7. Return `EventPayload` for Databind to assign to the envelope property.

As a result, `payload` can vary by `kind`, while `eventId` and `receivedAt` are still deserialized by Jackson according to their declared types in `EventEnvelope`.

## 7. treeToValue() Converts a Child Node to a Java Type

Once you have a `JsonNode`, you do not need to serialize the node to a JSON string and call `readValue()` again. `ObjectCodec.treeToValue()` can convert a node directly into a Java type:

```java
InvoicePaidData data = codec.treeToValue(dataNode, InvoicePaidData.class);
```

This avoids creating an intermediate JSON string. Jackson still uses Databind to map the node's properties to the DTO, including registered modules, annotations, and codec settings.

Another approach is opening a parser on the node:

```java
try (JsonParser subtreeParser = dataNode.traverse(codec)) {
    InvoicePaidData data = context.readValue(subtreeParser, InvoicePaidData.class);
}
```

With this approach, `traverse(codec)` creates a parser reading from the node tree and `DeserializationContext.readValue()` binds the node to the target type. When using a separate parser, manage its lifecycle with try-with-resources.

Usually `treeToValue()` is more concise and readable when you only need to convert a node. Use `traverse()` when you need to work with the parser API or want token-level processing on that subtree itself.

## 8. Keeping a Dynamic Data Region as JsonNode

You do not always need to convert a child node into a DTO. If the application needs to store or forward extensible data, it can keep the node as a `JsonNode`:

```java
public record EventPayload(String kind, JsonNode data) {
}
```

In the custom deserializer, after validating `kind` and `data`, return the node directly:

```java
return new EventPayload(kind, dataNode.deepCopy());
```

`deepCopy()` is useful when the application wants an independent mutable copy without depending on the original node that might still be used elsewhere. If you only read and retain the node unchanged, copying may be unnecessary.

Keeping `JsonNode` is suitable when:

- The payload has many unknown fields.
- A gateway needs to forward data without understanding the full schema.
- The application reads only a few fields while still preserving the rest.
- Newer event versions add fields that older consumers do not yet use.

In return, business code must check node types itself when accessing values. If the schema is stable, strongly typed DTOs are usually safer and easier to maintain.

## 9. Using a Node to Extract a Subset and Ignore the Rest

A subtree may contain many fields while the custom deserializer only needs a few. For example:

```json
{
  "kind": "invoice.paid",
  "data": {
    "invoiceId": "INV-9001",
    "amount": 1250.50,
    "currency": "VND",
    "debug": {
      "source": "billing",
      "traceId": "abc-123"
    }
  }
}
```

If only `invoiceId` and `amount` are needed, they can be read directly:

```java
JsonNode data = root.path("data");

String invoiceId = data.path("invoiceId").asText();
BigDecimal amount = data.path("amount").decimalValue();
```

`currency` and `debug` remain in the tree without needing processing. If strict validation is required, do not call `asText()` or `decimalValue()` before confirming the node has the expected type:

```java
JsonNode amountNode = data.get("amount");
if (amountNode == null || !amountNode.isNumber()) {
    throw JsonMappingException.from(parser, "data.amount must be a JSON number");
}
BigDecimal amount = amountNode.decimalValue();
```

If unknown fields need to be preserved, you can retain the whole `data` node. If out-of-schema fields must be rejected, list the allowed names and inspect `fieldNames()`/`fields()` before returning the result.

## 10. Distinguishing Missing Fields, Null, and Empty Values

The Tree Model helps clearly distinguish input states:

```json
{}
```

The `data` field is missing.

```json
{"data": null}
```

The field is present and is JSON null.

```json
{"data": {}}
```

The field is present and is an empty object.

```json
{"data": ""}
```

The field is present and is an empty string.

In code:

```java
JsonNode data = root.get("data");

if (data == null) {
    // Field is missing.
} else if (data.isNull()) {
    // Field has JSON null.
} else if (data.isObject() && data.isEmpty()) {
    // Empty object.
} else if (data.isTextual() && data.textValue().isEmpty()) {
    // Empty string.
}
```

Do not merge these states if they carry different business meanings. For example, missing `data` may be a contract error, `null` may mean no payload, an empty object may be a valid payload with no attributes, while an empty string may be a type error.

## 11. Property-Level Null and getNullValue()

An important detail: Jackson normally handles JSON null for a property before calling `deserialize()` on a custom deserializer. Thus, if the input is:

```json
{
  "payload": null
}
```

`EventPayloadDeserializer.deserialize()` may not be called; Jackson uses the null handling of the deserializer/property. If you need to define a specific Java value for JSON null, you can override `getNullValue()`:

```java
@Override
public EventPayload getNullValue(DeserializationContext context) {
    return null;
}
```

The example above still returns null, matching typical behavior, while illustrating the extension point. You can return a sentinel or default object if the contract permits, though you should consider the difference between JSON null and a missing property.

If JSON null must be rejected, configure null handling on the property with `@JsonSetter(nulls = Nulls.FAIL)` or use a mechanism suited to the model. Do not just check `root.isNull()` inside `deserialize()` and assume every null case goes through that method.

## 12. Reading Only the Subtree, Not Re-reading the Whole Document

Inside a custom deserializer, do not do the following:

```java
JsonNode wholeDocument = mapper.readTree(parser);
```

expecting to obtain the entire root document when the parser is actually positioned at a property. `readTree(parser)` only reads the value starting at the parser's current position. If the parser is at `payload`, the result is the payload tree; fields such as `eventId` or `receivedAt` on the parent object are not in that tree.

This is intentional and keeps the processing scope bounded. If a custom deserializer needs data from sibling properties or from the parent object, consider redesigning the DTO, using a contextual deserializer, or moving the responsibility up to the parent DTO level. Do not attempt to read backward over tokens already consumed by Databind.

## 13. Benefits and Memory Cost of Subtrees

Reading a region into a tree makes code easier to understand and access, but it is not zero-copy or lazy parsing. Jackson must allocate nodes for the entire value read.

Suppose a document is 20 MB in size, while the `payload` property is only 200 KB. A custom deserializer reading just `payload` into a tree limits the materialized region to roughly that payload, while the envelope is streamed by Databind. However, if the payload itself contains a large 200 MB array, the local tree can still consume significant memory.

Costs to consider:

- Every object/array/value in the subtree creates a corresponding node.
- The tree holds strings, numbers, and nested structures in memory.
- `deepCopy()` can double the amount of node data.
- `treeToValue()` creates an additional DTO object graph from the node, so both tree and DTO may temporarily coexist.
- Converting a node to a JSON string and re-parsing incurs unnecessary allocation and processing overhead.

If the subtree is large or only a few fields are needed, direct streaming on the parser may be better. If you need repeated access to multiple branches of a small/medium region, the Tree Model is usually simpler.

## 14. Comparing Subtree Tree Reading with Direct Token Processing

| Criterion | Reading Subtree as JsonNode | Reading Tokens Directly |
| --- | --- | --- |
| Access style | By field name and index | By current token order |
| Code for flexible schemas | Usually shorter and easier to read | Requires managing parser state |
| Memory | Holds the entire subtree | Can process token by token and discard read data |
| Repeated access | Easy because nodes stay in the tree | Harder; usually requires buffering or re-reading the source |
| Large payloads | Can consume considerable memory | Better suited for sequential processing |
| Converting child nodes to DTO | Uses `treeToValue()` | Binds directly from parser or child parser |
| Best suited for | Small/medium properties needing multi-field inspection | Large payloads, single-pass reading, or memory optimization |

Neither option is universally better. Choose based on subtree size, schema flexibility, and how many times the application needs to access the data.

## 15. Keeping a Custom Deserializer Safe and Testable

A custom deserializer sits at the boundary of external data, so it should validate structure and report errors clearly:

- Verify the root node is of the expected type.
- Verify the discriminator exists, is a string, and is in the supported list.
- Verify required fields and their data types.
- Limit request/subtree size at the parser or HTTP server layer.
- Do not automatically accept every structure just because `JsonNode` can represent it.
- Preserve `JsonMappingException` or create mapping errors with clear messages identifying the failing property.
- Do not invoke the same deserializer recursively for the same type on the same data, as this can create infinite recursion.

You should write tests for: valid payloads of each kind, missing `kind`, wrong type for `kind`, unsupported kind, missing `data`, null `data`, wrong type for `data`, and extra fields. These are the boundaries where a custom deserializer must define clear behavior.

## 16. Avoiding Re-entering the Same Custom Deserializer

A dangerous mistake inside `EventPayloadDeserializer` is calling `context.readValue(parser, EventPayload.class)` to ask Jackson to read the same `EventPayload` type. Because this type is bound to the custom deserializer itself, Jackson may invoke it again, creating a recursive loop.

If you need to convert part of the subtree into another type, call:

```java
InvoicePaidData data = codec.treeToValue(dataNode, InvoicePaidData.class);
```

The target type `InvoicePaidData` has its own deserializer or default binding mechanism, so it will not call `EventPayloadDeserializer` again unless its configuration has a special relationship.

If you need to deserialize part of the data into the same type with different settings, design a separate wire model type, use an appropriately configured `ObjectReader`, or create a separate processing path. Avoid re-entering the same custom deserializer without an explicit termination condition.

## 17. A Complete Custom Deserializer Attached to a Property

Envelope DTO declaration:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import java.time.Instant;

public class EventEnvelope {
    private String eventId;

    @JsonDeserialize(using = EventPayloadDeserializer.class)
    private EventPayload payload;

    private Instant receivedAt;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public EventPayload getPayload() {
        return payload;
    }

    public void setPayload(EventPayload payload) {
        this.payload = payload;
    }

    public Instant getReceivedAt() {
        return receivedAt;
    }

    public void setReceivedAt(Instant receivedAt) {
        this.receivedAt = receivedAt;
    }
}
```

Register the Java Time module if the application uses `Instant`:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());
```

Then read the full envelope:

```java
EventEnvelope envelope = mapper.readValue(json, EventEnvelope.class);

System.out.println(envelope.getEventId());
System.out.println(envelope.getPayload().kind());
System.out.println(envelope.getPayload().data().getClass());
```

Jackson handles `eventId` and `receivedAt` through standard binding. When it reaches `payload`, the custom deserializer reads just that subtree, checks `kind`, converts `data` into the matching DTO, and returns the `EventPayload` object.

## 18. Common Mistakes

| Symptom | Common Cause | Solution |
| --- | --- | --- |
| Tree contains less data than expected | Parser is positioned at a property value, not the root document | Identify the exact scope of the custom deserializer |
| Next property of the parent DTO is skipped | Custom deserializer called an extra `nextToken()` after `readTree()` | Let Databind continue once the subtree is consumed |
| `NullPointerException` when calling `readTree()` | Parser has no codec in manual parser creation | Check `getCodec()` or use a configured codec |
| Cannot distinguish missing fields from null | Using only `asText()`/`asInt()` without inspecting the node | Use `get()`, `isNull()`, and `isMissingNode()` appropriately |
| Memory spikes sharply | Subtree is too large or both tree and DTO/copies are kept | Use direct streaming or enforce size limits |
| Custom deserializer recurses infinitely | Re-invoking the same type handled by the custom deserializer | Convert child nodes to a different type or use a separate wire model |
| JSON null skips `deserialize()` | Jackson handles null via a null provider | Override `getNullValue()` or configure null handling |

## 19. When Should You Read a Subtree as a Tree?

Use this approach when the region to process is moderate in size, its structure is not completely fixed, and the application needs to access multiple fields by name. It also fits when selecting a DTO type via a discriminator or retaining extensible data as `JsonNode`.

Prefer direct streaming if the subtree is very large, only needs a single pass, or requires tight memory control. If the entire payload has a stable schema, using Databind into regular DTOs is simpler than writing a custom deserializer.

## 20. Takeaways

- Inside a custom deserializer, the parser is positioned at the value the deserializer owns—usually the current property—not the entire parent document.
- `parser.getCodec().readTree(parser)` reads the current value into a `JsonNode` subtree.
- `readTree()` consumes the entire nested object/array value; do not call an extra `nextToken()` afterward.
- Use `isObject()`, `isArray()`, `isTextual()`, and `isNumber()` to check node types before reading data.
- Use `get()` or `path()` to access fields; distinguish missing fields (`MissingNode`/Java null) from JSON null (`NullNode`).
- `codec.treeToValue(node, Type.class)` converts a child node into a DTO without creating an intermediate JSON string.
- You can retain `JsonNode` if a dynamic payload needs to be forwarded or processed later.
- Reading a subtree into a tree still materializes that entire region in memory; for large payloads, direct streaming is usually better.
- Custom deserializers must define clear behavior for null, missing fields, unsupported discriminators, and wrong data types.

When handling a flexible JSON property, let Jackson read the parent document with Databind, and use a custom deserializer to read just that property's value into a `JsonNode`. This combination keeps the stable parts of the DTO strongly typed while allowing local inspection, type selection, and conversion for dynamically structured data.
