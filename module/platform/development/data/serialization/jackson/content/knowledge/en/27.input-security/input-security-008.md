# Rejecting Abnormal Repeated Structures and Resource-Exhausting Documents

JSON is a flexible text format, yet a syntactically valid JSON request can still harm an application if it is too large, nested too deeply, or contains excessive repeated elements. A payload can force the server to allocate massive memory, build huge object graphs, burn CPU during parsing/validation, or exhaust threads and I/O resources.

In Jackson, you can mitigate these risks by combining layers of protection:

- Enable duplicate field detection if the contract forbids repeated property names.
- Configure parser limits for nesting depth, string length, and number length via `StreamReadConstraints`.
- Limit request size at the gateway/server and count actual bytes received, even with chunked transfer bodies.
- Limit array element counts, property counts, and total data volume at the application layer where parser constraints do not apply directly.
- Use the Streaming API to process large datasets element by element instead of materializing the whole document into a tree or collection.
- Apply timeouts, rate limits, and post-decompression limits to defend against slow requests or compressed payloads that expand dramatically.

No single feature makes every JSON input safe. Define limits according to your API contract, configure parsers before using mappers, and govern resources across both the HTTP layer and business processing layer.

## 1. Valid JSON Can Still Be Dangerous Input

Jackson checks JSON syntax and converts data. However, valid syntax does not mean a payload has a safe size or structure to process.

Example of a deeply nested object:

```json
{"a":{"a":{"a":{"a":{"a":{"a":{}}}}}}}
```

Such a structure can keep nesting thousands of levels deep. If the application uses recursive deserializers, recursive validation, or builds an equivalent object graph, stack and CPU consumption can spike substantially.

A huge array can also create memory pressure:

```json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
```

The snippet shows only three elements, yet a request can carry millions of similar elements. If the DTO declares `List<Item>` or the application reads everything into `JsonNode`, Jackson allocates and holds huge numbers of objects/nodes until processing finishes.

Payload shapes requiring limits include:

| Input Pattern | Risk |
|---|---|
| Very deeply nested objects/arrays | Stack overflow, high traversal and validation cost |
| Arrays with excessive elements | Large collection allocation, high heap usage and processing time |
| Objects with excessive properties | Increased token counts, map entries, and binding cost |
| Very long strings or field names | Large buffer allocations, increased CPU and memory |
| Extremely long number tokens | High parsing cost and expensive large-number creation |
| Duplicate fields | Consumers may interpret different values; exploitable to bypass checks |
| Oversized overall document | Consumes bandwidth, memory, parse time, and log capacity |
| Compressed body expanding dramatically | Exceeds memory limits despite small wire size |
| Very slow request delivery | Holds connections and server resources open for long durations |

Standard JSON represents tree-structured data without object references or cycles like Java object graphs. "Abnormal repeated structures" in JSON typically manifest as duplicate property names, deeply nested containers, or vast numbers of identical elements—not reference cycles encoded directly in JSON.

## 2. Reject Duplicate Property Names

A JSON object can list the same property name multiple times:

```json
{
  "role": "user",
  "role": "admin"
}
```

This input is dangerous because different parsers or intermediary systems may handle it differently. One consumer might keep the first value, another the last value, or another might reject it. If a gateway checks `role` using the first value while the backend service uses the last value, the two layers can reach different decisions.

When the API contract requires each object to have at most one property per name, enable strict duplicate detection in the parser:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();
```

Create the mapper with that factory:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper(factory);
```

When the parser encounters a field name already seen in the same object, it fails instead of silently continuing. Tracking is scoped per object; reusing the name `id` across two distinct objects is normal:

```json
{
  "customer": {"id": "C-1"},
  "order": {"id": "O-1"}
}
```

### 2.1. Strict Duplicate Detection and the Tree Model

If the application reads JSON into `JsonNode`, Jackson also provides:

```java
mapper.enable(DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);
```

This feature checks for duplicate keys while constructing the tree model. `StreamReadFeature.STRICT_DUPLICATE_DETECTION` operates at the parser level and applies more broadly across all JSON reading paths using that factory.

If the requirement is to reject duplicate fields on every endpoint, prefer configuring the shared parser/factory rather than relying solely on the tree-specific feature. Both can be enabled if multiple processing paths require explicit defense, provided you understand each feature's scope.

### 2.2. Cost of Duplicate Detection

To detect repeated names, the parser must track names seen inside the current object. This incurs extra memory and CPU, especially for objects with many properties. For APIs receiving untrusted input, this cost is usually well worth paying to avoid ambiguous interpretation. Still, also bound total property count and document size.

Duplicate detection only catches identical JSON names within the same object. It does not automatically catch two distinct alias names mapping to the same Java property. For example, `email` and `email_address` are distinct JSON names that might both be mapped via `@JsonAlias`; if both appear, the application needs separate rules or checks at the mapping/validation layer.

## 3. Use StreamReadConstraints to Bound Structures and Tokens

Jackson Core provides `StreamReadConstraints` to set parser bounds. Key limits in modern Jackson 2.x releases include:

- `maxNestingDepth`: maximum depth of nested objects/arrays.
- `maxStringLength`: maximum length of string values.
- `maxNumberLength`: maximum length of numeric tokens.

Configuration example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints constraints = StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(1_000_000)
        .maxNumberLength(256)
        .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

The numbers are illustrative examples only. An API accepting small metadata may need tighter limits; an API uploading large text content may need a different policy. Choose limits based on request sizes, data types, and endpoint purpose.

When the parser exceeds a limit, Jackson throws a read/constraint error instead of processing without bounds. Exact exception types and messages can differ by version; the application should classify these as out-of-limits input errors rather than business errors.

### 3.1. Nesting Depth

`maxNestingDepth` caps nested object/array levels. This limit helps defend against recursive payloads or machine-generated JSON.

Example of increasing nesting depth:

```json
{"node":{"node":{"node":{"node":{"value":"x"}}}}}
```

If the contract permits only a few levels, there is no reason to accept hundreds or thousands of levels. Lower limits reduce risk to parsers, custom deserializers, and downstream processing.

Parser depth does not bound the depth of every Java object graph after deserialization. Custom deserializers may allocate extra objects or recurse on their own; keep application-level bounds if code traverses recursively.

### 3.2. String and Field Name Lengths

String values can carry large data like descriptions, text bodies, or Base64. Field names can also arrive with unusual lengths. `maxStringLength` bounds string values; separate field name length limits depend on your Jackson Core version.

If your project's version provides a property-name length API, configure it per that version's docs. If not, still bound total document/request size and avoid accepting objects with thousands of long field names.

Do not pick `maxStringLength` solely from visible character counts while overlooking encoding. When parsers read UTF-8, a single character can take multiple bytes; parser limits and HTTP byte limits are two separate layers.

### 3.3. Number Length

Number tokens can carry massive digit strings or long exponents:

```json
{"amount": 999999999999999999999999999999999999999999999999999999999999999999}
```

A huge number increases parse time and the cost of instantiating `BigInteger`/`BigDecimal`. `maxNumberLength` bounds character count in a numeric token before Jackson processes it further.

Beyond parser limits, domain logic still needs actual value bounds. For example, a monetary amount might have a short token yet exceed business limits; that is a validation/domain concern rather than purely a parser constraint.

## 4. Configuring Limits Application-Wide

`JsonFactory` holds parser settings and is used by `ObjectMapper` when constructing parsers. Create a factory with the desired constraints, then construct the mapper from that factory:

```java
JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(80)
                        .maxStringLength(512_000)
                        .maxNumberLength(128)
                        .build()
        )
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Endpoints using this mapper receive parsers from the configured factory. In Spring Boot, ensure you configure the actual `ObjectMapper` used by HTTP message converters; constructing a separate mapper inside a controller will not protect the converter's mapper.

### 4.1. Jackson Versions

`StreamReadConstraints` was introduced in newer Jackson 2.x versions (starting in the 2.15 line). Available methods and defaults can expand across releases. Always:

- Verify the actual `jackson-core` version in the dependency tree.
- Use the Jackson BOM or dependency management to keep Jackson modules aligned.
- Call only methods present in your version.
- Read docs for the exact minor version rather than copying configuration from newer releases.
- Test that the production mapper actually uses the constrained factory.

Do not upgrade `jackson-core` alone while leaving `jackson-databind` and other Jackson modules out of sync. Upgrade as a compatible release set.

## 5. Parser Constraints Do Not Replace Request Size Limits

`StreamReadConstraints` bounds specific syntax/token properties. It is not an HTTP total-byte cap for all scenarios and does not replace request body limits on servers or API gateways.

For instance, a JSON array can hold millions of tiny objects. Every string and number fits within limits and nesting depth is low, yet the overall document is massive. Parser constraints do not automatically enforce array element counts or total property counts across all binding modes.

Therefore, bound bodies at the ingestion layer:

- Set maximum request size on the reverse proxy/API gateway.
- Set limits on the HTTP server or framework.
- Check `Content-Length` if present, without relying solely on that header.
- Count actual bytes as the body is read, especially with chunked transfers or requests lacking trustworthy content lengths.
- Abort reading and return an appropriate error when limits are exceeded.

A client-sent `Content-Length` header is never conclusive proof of actual size. The server must enforce bounds on actual received bytes to prevent bypass via transfer encoding or alternative request framing.

## 6. Bounding Arrays and Property Counts at the Application Layer

A payload can have shallow nesting yet carry huge element counts:

```json
{
  "ids": [1, 2, 3, 4, 5]
}
```

If the contract permits at most 500 IDs, reject arrays on the 501st element. `StreamReadConstraints` does not replace this business rule; check element counts in DTO validation or during streaming.

### 6.1. Bounding Collections After Deserialization

For small collections and concrete DTOs, use Bean Validation:

```java
public class BatchRequest {
    @NotEmpty
    @Size(max = 500)
    private List<@NotNull @Valid ItemRequest> items;
}
```

`@Size(max = 500)` checks the collection after Jackson constructs the list. It ensures business data does not exceed element counts, though it does not prevent Jackson from deserializing the whole list before validation runs.

If the goal is protecting resources during parsing, use streaming or a custom deserializer that counts elements before allocating large collections.

### 6.2. Counting Elements When Reading Arrays with the Streaming API

Example reading a root array and binding one item at a time:

```java
private static final int MAX_ITEMS = 500;

try (JsonParser parser = factory.createParser(input)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw JsonMappingException.from(parser, "Root must be an array");
    }

    int count = 0;
    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() == null) {
            throw JsonMappingException.from(parser, "Unexpected end of array");
        }

        if (++count > MAX_ITEMS) {
            throw JsonMappingException.from(
                    parser,
                    "Array exceeds " + MAX_ITEMS + " elements"
            );
        }

        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(parser, "Every item must be an object");
        }

        ItemRequest item = mapper.readValue(parser, ItemRequest.class);
        process(item);
    }
}
```

`mapper.readValue(parser, ItemRequest.class)` consumes the current object. The loop advances to the next element. The application avoids keeping the entire array in a `List`; each item can be processed and released.

If the array resides inside a nested property, apply the same principle inside a property custom deserializer or dedicated parser. Define clearly which code calls `nextToken()` and which consumes the closing array token.

### 6.3. Limiting Field Counts in Objects

For objects with dynamic schemas, you may need to limit property counts. When reading objects manually via the Streaming API, count each `FIELD_NAME`:

```java
private static final int MAX_FIELDS = 200;

if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(parser, "Expected object");
}

int fieldCount = 0;
while (parser.nextToken() != JsonToken.END_OBJECT) {
    if (parser.currentToken() != JsonToken.FIELD_NAME) {
        throw JsonMappingException.from(parser, "Expected field name");
    }

    if (++fieldCount > MAX_FIELDS) {
        throw JsonMappingException.from(parser, "Object has too many properties");
    }

    String name = parser.currentName();
    JsonToken valueToken = parser.nextToken();
    if (valueToken == null) {
        throw JsonMappingException.from(parser, "Missing value for " + name);
    }

    // Process value or skip subtree if not needed.
    parser.skipChildren();
}
```

This snippet demonstrates counting properties inside the current object. For nested objects, if total fields across the entire document must be bounded, maintain a shared counter across nesting levels or use a parser delegate/validation layer tracking document-wide state.

Do not rely on `@Size` on a map as your only defense if the goal is stopping before a huge map is built; post-binding validation can arrive too late to protect the heap.

## 7. Limiting Total Tokens and Total Work

Even when every string is short and every array is modest on its own, a document can combine many nested branches to generate a huge total token count. In that case, bound total work.

Options include:

- Limit request bytes at the HTTP layer.
- Count total tokens in a custom streaming pipeline.
- Limit element counts and field counts per container.
- Limit total objects constructed in a batch.
- Enforce deadlines or timeouts for the entire request.
- Abort processing if the request exceeds its resource budget.

A general token limit can be built with a `JsonParserDelegate` wrapper or custom parser layer counting each time `nextToken()` returns a data token. Upon crossing the threshold, the wrapper throws an appropriate `JsonParseException`/mapping exception. This is an advanced mechanism; ensure the wrapper delegates all other parser APIs properly and does not count `NOT_AVAILABLE` as a data token in non-blocking flows.

Do not rely on byte limits alone: a small yet deeply nested document can incur heavy traversal cost, whereas a large document of long strings can consume memory even at low token counts.

## 8. Use the Streaming API Instead of Building Whole Trees for Large Documents

`ObjectMapper.readTree()` creates a node tree for the entire document. `readValue()` into a DTO with large collections also materializes the full object graph. For large batches, streaming processes one element at a time:

```text
Large JSON array
      │
      ▼
JsonParser
      │ reads START_ARRAY
      ▼
read one item
      │
      ▼
bind one DTO
      │
      ▼
validate + process + persist
      │
      ▼
release item then read next item
```

Example:

```java
try (JsonParser parser = factory.createParser(input)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw JsonMappingException.from(parser, "Expected array");
    }

    int count = 0;
    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (++count > MAX_ITEMS) {
            throw JsonMappingException.from(parser, "Too many items");
        }

        ItemRequest item = mapper.readValue(parser, ItemRequest.class);
        Set<ConstraintViolation<ItemRequest>> violations = validator.validate(item);
        if (!violations.isEmpty()) {
            throw new InvalidBatchItemException(count - 1, violations);
        }

        process(item);
    }
}
```

This is a sequential processing example. If whole-batch transactions are required, consider transaction boundaries, rollbacks, and how specific item errors are reported. Streaming reduces heap retention for the full list, though it does not automatically cap processing time or database write counts.

## 9. Limiting Compressed Data and Expansion Bombs

Requests can be sent using gzip or other compressed encodings. Wire transfer size may be small while decompressed data is orders of magnitude larger. If you only cap compressed bytes, the server can still be forced to decompress a massive payload.

Enforce two limits:

- **Compressed size:** bytes received from the network before decompression.
- **Decompressed size:** actual bytes fed into the JSON parser after decompression.

Decompressed limits must be enforced at the decompression layer or via a byte-counting stream wrapper. The parser sees only decompressed data, so HTTP server body-size limits must account for where compression middleware runs.

In addition, apply decompression timeouts and expansion ratio caps if supported by infrastructure. Never accept a compressed request simply because its `Content-Encoding` header looks valid.

## 10. Timeouts and Data Ingestion Rates

Even a tiny JSON document can tie up a connection for a long time if the client drips one byte at a time with long pauses. This is a slow-request/slowloris issue at transport, not a parser token issue.

Controls at the HTTP/network layer:

- Read timeouts or request deadlines.
- Maximum duration allowed to receive the entire body.
- Limits on concurrent connections and concurrent parsing requests.
- Upload rate caps or per-client rate limiting.
- Canceling parsers and releasing resources on client disconnect or deadline expiry.

Non-blocking parsers do not solve slowloris on their own. They avoid blocking a thread waiting for bytes when the parser needs more input, yet connections and parser state still consume resources. Event loops still require timeouts, backpressure, and connection caps.

## 11. Backpressure When Processing Large Arrays

If the parser reads faster than the business layer can persist data, the application can accumulate an unbounded queue. Even if the parser does not hold the full JSON, the queue can still blow up the heap.

Keep the pipeline bounded:

1. Parse one element.
2. Validate and forward the element to the worker/database.
3. Read further only when downstream has capacity or the queue has room.
4. Pause reading when downstream is congested.
5. Abort the request on deadline or resource budget exhaustion.

In reactive pipelines, use the library's demand/backpressure mechanism. In blocking loops, process sequentially or use bounded queues rather than unbounded queues.

## 12. Limits for Custom Deserializers and the Tree Model

Custom deserializers can create self-inflicted risk if they read an entire subtree into `JsonNode`, convert it into multiple DTOs, or copy it repeatedly.

Example:

```java
JsonNode root = parser.getCodec().readTree(parser);
JsonNode copy = root.deepCopy();
List<Item> items = mapper.convertValue(copy.get("items"), new TypeReference<>() {});
```

This snippet can hold in memory simultaneously:

- The original `root` tree.
- The `copy` clone.
- The `items` collection and its object graph.

For large subtrees, heap usage can multiply many times over the input JSON size. Avoid `deepCopy()` unless an independent copy is truly needed; avoid serializing nodes back to strings and re-parsing; use `treeToValue()` when converting a node; and use direct streaming when payloads are large.

If a custom deserializer handles dynamic data, cap field counts, depth, and payload size before building large auxiliary structures. Parser constraints protect only the dimensions they support; custom code must enforce its own resource budgets.

## 13. Parser Limits Do Not Replace Business Validation

Resource limits and validation serve different purposes:

| Control Layer | Examples | Objective |
|---|---|---|
| HTTP/gateway | Max 2 MB body, 10-second timeout | Protect network, connections, and request buffers |
| Jackson parser | Max nesting 80, max string 512 KB | Protect parser from extreme structures/tokens |
| Streaming/application | Max 500 array items, max 200 object fields | Bound collections and processing work |
| Bean Validation | `@Size(max = 80)`, `@Positive` | Check Java data against contract |
| Domain/service | Batch belongs to single tenant, permitted state | Enforce business rules and permissions |

For example, `@Size(max = 500)` on `List<Item>` validates element counts after the list is built. It does not prevent the parser from instantiating 100,000 items before validation throws. To protect resources, limits must trigger earlier at the parser/streaming or HTTP layer.

## 14. Configuring with Spring Boot

In Spring Boot, HTTP request bodies are typically read by `HttpMessageConverter` using an `ObjectMapper` configured by the application/framework. Ensure the mapper used by the converter is built with a constrained `JsonFactory`.

One approach is supplying the mapper/factory through the builder/customizer mechanism of your Spring Boot version. Conceptual example:

```java
@Configuration
public class JacksonConfiguration {
    @Bean
    public ObjectMapper objectMapper() {
        StreamReadConstraints constraints = StreamReadConstraints.builder()
                .maxNestingDepth(80)
                .maxStringLength(512_000)
                .maxNumberLength(128)
                .build();

        JsonFactory factory = JsonFactory.builder()
                .streamReadConstraints(constraints)
                .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                .build();

        return new ObjectMapper(factory);
    }
}
```

This is a standalone mapper configuration example. In real Spring Boot applications, avoid defining a brand-new `ObjectMapper` bean that discards Java Time modules, parameter names, Kotlin support, naming strategies, or customizers registered by the framework. Prefer customizing existing builders/mappers via your Spring Boot version's mechanism, or registering a centrally managed factory/mapper.

Beyond the parser, configure request body limits at the server/proxy. A large upload endpoint may need different bounds from an account-creation endpoint; when different budgets are needed, consider dedicated pre-configured converters/mappers per endpoint rather than mutating a shared mapper while requests are in flight.

## 15. Enable Trailing-Token Detection When Accepting Only One Document

A body can hold one valid JSON value followed by another JSON value:

```text
{"id":"A"} {"id":"B"}
```

If an API expects strictly one document, enable:

```java
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

This feature instructs Databind to inspect for remaining tokens after the root value. It rejects trailing data when the contract allows only one JSON document.

If the protocol truly permits sequential records, use explicit framing such as NDJSON or length-prefixing and process each record separately. Never toggle this feature without verifying the document contract.

## 16. Never Use Broad Default Typing for Untrusted Input

Polymorphic deserialization allows Jackson to construct subtypes from type metadata in JSON. If an application enables broad default typing or accepts class-name-based type IDs without a tight allowlist, inputs can request unexpected Java types.

For APIs receiving untrusted data:

- Prefer `JsonTypeInfo.Id.NAME` with an explicitly registered subtype list.
- Permit only subtypes needed by the contract.
- Avoid enabling global default typing indiscriminately.
- Never allow clients to supply arbitrary Java class/package names as type IDs.
- Validate data after subtype creation and enforce business authorization separately.

This provides an additional layer of defense alongside resource limits. Even a tiny payload can be dangerous if deserialization allows unsafe types.

## 17. Logging and Responding When Rejecting Payloads

When rejecting inputs for duplicate fields or exceeded limits, logs should capture enough context for diagnostics:

- Request/correlation id.
- Endpoint and content type.
- Violated constraint type, such as nesting depth or string length.
- Parser location if available.
- Actual received body size if measured by the system.
- Client or origin per system logging policy.

Never log entire raw JSON bodies when payloads may contain personal data, tokens, payment details, or secrets. Huge documents can also overload logging pipelines if logged verbatim.

Client responses should return stable error codes, such as `REQUEST_TOO_LARGE`, `JSON_LIMIT_EXCEEDED`, or `DUPLICATE_PROPERTY`, per the API contract. Never return stack traces or internal Jackson configuration details.

## 18. Testing Protective Limits

Do not test only valid JSON. Write tests confirming limits are actively enforced by the production mapper/factory:

| Case | Expected Outcome |
|---|---|
| Object nested below limit | Parses successfully |
| Object nested past `maxNestingDepth` | Rejected by parser constraint |
| String within limit | Parses successfully |
| String exceeding limit | Rejected |
| Overly long number token | Rejected |
| Same field appears twice in one object | Rejected if strict duplicate detection is enabled |
| Same field in two distinct objects | Accepted |
| Array exceeding endpoint element limit | Rejected at application/streaming layer |
| Body exceeding max request size | Rejected at gateway/server before or during read |
| Small compressed body expanding past limit | Stopped at decompressed size limit |
| Slow request exceeding deadline | Connection/request aborted per server policy |
| Trailing root token present | Rejected if `FAIL_ON_TRAILING_TOKENS` is enabled |

Test both unit-level mappers and the actual mapper wired by the framework. If they differ, isolated tests can give false confidence while HTTP converters still run with different settings.

## 19. Resource Budget Design Checklist

Before opening a JSON-receiving endpoint, define concrete budgets:

1. **Maximum body bytes:** total bytes allowed after accounting for compression middleware.
2. **Maximum nesting depth:** reasonable object/array levels for the schema.
3. **Maximum string length:** bounds for text fields and string payloads.
4. **Maximum number length:** bounds for numeric tokens.
5. **Maximum array elements:** max items per collection or batch.
6. **Maximum object fields:** max properties for open/dynamic objects.
7. **Maximum processing time:** deadline across parsing, validation, and business execution.
8. **Maximum concurrency:** concurrent heavy requests permitted.
9. **Maximum decompressed bytes:** cap on data after decompression.
10. **Duplicate policy:** reject or accept repeated field names; if accepted, which consumer decides the value.

No single default set fits every API. A metadata endpoint might need only a few kilobytes and a small array; a bulk import endpoint may need larger bodies yet stream records and cap record counts explicitly.

## 20. Key Takeaways

- Valid JSON can still exhaust CPU, heap, stack, bandwidth, or connection time.
- `StreamReadFeature.STRICT_DUPLICATE_DETECTION` rejects repeated field names within the same object; `FAIL_ON_READING_DUP_TREE_KEY` targets the Tree Model.
- Duplicate detection does not catch two differently named aliases mapping to the same Java property.
- `StreamReadConstraints` can bound `maxNestingDepth`, `maxStringLength`, and `maxNumberLength`; exact methods and limits depend on Jackson version.
- Parser constraints do not automatically bound total request bytes, array element counts, or total property counts across all cases.
- Enforce body-size limits at gateways/servers and count actual received bytes; never rely solely on `Content-Length`.
- For large collections, use the Streaming API to count and process elements individually; post-binding `@Size` can run too late to protect the heap.
- Limit both compressed and decompressed sizes.
- Use timeouts, rate limits, concurrency caps, and backpressure to protect network and downstream layers.
- Avoid cloning `JsonNode` trees or serializing large trees back to strings for re-parsing.
- Use subtype allowlists for polymorphic deserialization; avoid broad default typing on untrusted input.
- Test out-of-bounds payloads against the exact `ObjectMapper`/`JsonFactory` used in production.

To reject abnormal JSON effectively, combine parser limits, body limits, application-layer structural limits, and timeout/backpressure mechanisms. Jackson protects syntax and tokens within its configured scope; the server and application must protect total resources consumed by a request.
