# Limiting Document Size and Nesting Depth

JSON is structured data, yet a syntactically valid JSON document can still consume excessive memory or CPU. A request can contain objects nested thousands of levels deep, very long strings, numbers with millions of digits, or arrays with a huge number of elements. If an application parses everything into a JsonNode or DTO without constraining input, a client can drive up memory usage, processing time, and the number of allocated objects.

Jackson Core provides **StreamReadConstraints** to limit certain input characteristics while the parser reads. Key limits include nesting depth, string length, number length, and—in supporting versions—total document length or property name length. This is a protection layer at the parser level. The application still needs body size limits at transport, element count limits at the business layer, and bounds on how much memory the data model can consume.

The goal is to set limits based on the API's actual contract: wide enough for the largest valid payload, yet low enough that an abnormal input cannot consume unbounded resources.

## 1. Why Limit Input JSON?

A JSON payload that is small in semantic meaning can still incur high processing costs. For example:

- A deeply nested object forces the parser to track many levels of structure.
- A very long string allocates large buffers and Java strings.
- A number with millions of digits makes number parsing and creating BigInteger/BigDecimal expensive in CPU and memory.
- An array containing millions of objects creates a huge number of nodes or DTOs.
- An object with hundreds of thousands of properties increases lookups, allocations, and validation overhead.
- A very small compressed body can expand into massive data if not bounded after decompression.

Some illustrative payloads:

**Abnormal nesting depth**

~~~json
{"a":{"a":{"a":{"a":{"a":{"a":1}}}}}}
~~~

**Very long string**

~~~json
{
  "comment": "a string that could be tens or hundreds of megabytes long..."
}
~~~

**Number token that is too long**

~~~json
{
  "value": 999999999999999999999999999999999999999999999999999999999999
}
~~~

**Oversized array**

~~~json
{
  "events": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
~~~

These examples can be completely syntactically valid. A parser cannot know on its own that an API allows at most 100 events or comments no longer than 10,000 characters unless the application enforces that policy.

## 2. Layers of Limits to Combine

No single limit protects every resource. Divide controls across layers:

~~~text
HTTP / message transport
  |
  +-- body byte limit
  +-- decompressed size limit
  +-- timeouts and rate limiting
  |
  v
Jackson JsonFactory
  |
  +-- maxNestingDepth
  +-- maxStringLength
  +-- maxNumberLength
  +-- maxNameLength / maxDocumentLength (version-dependent)
  |
  v
Databinding / custom deserializer
  |
  +-- array element count
  +-- property count if required by contract
  +-- collection / Map limits
  +-- type and value checks
  |
  v
Bean Validation / business layer
  |
  +-- business field lengths
  +-- maximum item count
  +-- metadata size
  +-- aggregate request limits
~~~

Each layer has a distinct responsibility:

- Transport limits the bytes received before parsing.
- The parser limits high-cost tokens and syntactic structures.
- Databinding or custom code limits element counts and specific structural rules.
- Validation enforces business rules on data after mapping.

If you only set maxStringLength, an array with millions of short string elements can still consume huge amounts of memory. If you only limit body bytes, a small but deeply nested payload can still cause issues for the parser or downstream processing code.

## 3. What Is StreamReadConstraints?

StreamReadConstraints is a Jackson Core configuration applied while reading tokens. It is attached to JsonFactory, the component that creates JsonParser instances.

Commonly used limits:

| Limit | Meaning |
|---|---|
| maxNestingDepth | Maximum nesting depth of objects and arrays |
| maxStringLength | Maximum length of a JSON string |
| maxNumberLength | Maximum length of a number token |
| maxNameLength | Maximum length of a property name, if supported by the version |
| maxDocumentLength | Maximum length of the entire document, if supported by the version |

StreamReadConstraints is not an HTTP byte limit in every situation. A JSON string's character count can differ from its UTF-8 byte count; an InputStream, Reader, and parsers from different sources may use different measurement units. To limit request bytes, enforce controls at transport or the byte-reading layer.

StreamReadConstraints was introduced in Jackson Core starting in the 2.15 line. Builder properties and overloads were added across releases. In particular, check the API of the exact jackson-core version in use before calling maxNameLength or maxDocumentLength; not every 2.x version exposes the exact same set of methods.

## 4. Configuring Nesting Depth with maxNestingDepth

maxNestingDepth limits how many levels of objects/arrays can be nested. This is an essential safeguard against overly deep payloads.

Configuration example:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
~~~

With this configuration, parsers created by the factory reject documents whose nesting depth exceeds the limit. An overly deeply nested JSON object or array throws StreamConstraintsException during reading.

Example:

~~~json
{
  "level1": {
    "level2": {
      "level3": {
        "level4": {
          "value": 1
        }
      }
    }
  }
}
~~~

If the limit is lower than the actual depth, the parser rejects the payload. This happens before the application has to construct the full tree or DTO.

Do not pick 100 just because the example uses that number. Measure the valid depth of real payloads, add a safety margin, and test both at the limit and above the limit.

## 5. Understanding Object and Array Depth

Both objects and arrays contribute to nesting depth.

Example:

~~~json
{
  "orders": [
    {
      "items": [
        {
          "metadata": {
            "source": "web"
          }
        }
      ]
    }
  ]
}
~~~

Alternating objects and arrays also increases nesting depth. Do not count only the number of objects in a DTO; examine the entire JSON structure the parser traverses.

Depth is not the same as property count. An object with 10,000 properties at the same level can have low depth yet still be huge. Conversely, a branch with hundreds of levels can have few properties yet high depth.

maxNestingDepth protects against the second kind of structure. To bound overly wide objects, you need body limits, token/property limits, or custom processing at the application layer.

## 6. Limiting String Length with maxStringLength

maxStringLength limits the character/unit count of a single JSON string token accepted by the parser.

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxStringLength(1_000_000)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();
~~~

If an API only needs comments up to 20,000 characters, you can set the parser limit slightly higher than the business limit to protect the parser, then use Bean Validation to check each field precisely.

DTO example:

~~~java
public record FeedbackRequest(
    @Size(max = 20_000)
    String comment
) {}
~~~

The two limits serve different purposes:

- maxStringLength protects the parser from any single oversized string token anywhere in the input.
- @Size(max = 20_000) expresses the business limit for the comment property.

Do not set maxStringLength to the exact limit of one field if other valid fields need longer strings. The parser does not know the semantic meaning of a string token; it applies the limit to every string token.

If a string needs to exceed the parser limit for business reasons, re-evaluate the payload design and use streaming or a separate upload channel/file flow instead of loosening global limits without control.

## 7. Limiting Number Length with maxNumberLength

A number token can have many digits or a long exponent. Parsing such a token into BigInteger, BigDecimal, or other numeric types can consume CPU and memory.

You can limit number length:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNumberLength(1_000)
    .build();
~~~

Example of a syntactically valid but overly long number:

~~~json
{
  "accountingValue": 12345678901234567890123456789012345678901234567890
}
~~~

maxNumberLength controls token length; it does not check the business value range. If amount is only permitted from 0 to 1,000,000, you still must validate the range after parsing.

Example:

~~~java
if (amount.signum() < 0
        || amount.compareTo(new BigDecimal("1000000")) > 0) {
    throw new IllegalArgumentException("amount is outside allowed range");
}
~~~

If a field must be an integer, check both token type and range. Limiting token length does not replace checking VALUE_NUMBER_INT/VALUE_NUMBER_FLOAT or checking whether a number fits into int/long.

## 8. Limiting Property Names and the Whole Document

A JSON object can contain very long property names. A document can also have a large total size even when every individual string and number falls under its own limit.

Newer Jackson Core versions add configuration for property name length and document length:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .maxStringLength(1_000_000)
    .maxNumberLength(1_000)
    .maxNameLength(256)
    .maxDocumentLength(10_000_000L)
    .build();
~~~

The example above requires a jackson-core version that provides maxNameLength() and maxDocumentLength(). If the project uses an older version, omit unsupported calls and upgrade through dependency management when needed.

maxNameLength limits a single property name. It does not limit the number of properties. maxDocumentLength limits the total length seen by the parser in the units defined by that version's API; it should not be treated as a full replacement for HTTP body byte limits.

Check the Javadoc/release notes of your exact Jackson version to confirm:
- Whether the builder methods exist.
- Whether document length units apply to byte or character sources.
- Which parser types enforce those limits.
- Which exceptions are thrown when limits are exceeded.

If maxDocumentLength is not available in the version in use, limit total body size at transport or via a bounded stream.

## 9. Complete Configuration for JsonFactory and ObjectMapper

You can group limits into a factory used by a group of endpoints:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(80)
    .maxStringLength(500_000)
    .maxNumberLength(500)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper apiMapper = JsonMapper.builder(factory)
    .build();
~~~

Every parser created from this factory applies the same read policy. ObjectMapper uses the factory, so APIs like readValue(), readTree(), and parsers created through the mapper receive the corresponding limits.

If different profiles are needed, create separate factories/mappers at application startup:

- A mapper for public requests with tight limits.
- A mapper for internal imports with larger payloads that are still bounded.
- A mapper for small messages with low limits.
- A mapper for fixtures/tests with explicit configuration.

Do not change constraints on a factory/mapper that is already serving multiple requests. Complete configuration before sharing a mapper across threads.

## 10. Do Not Arbitrarily Loosen Global Defaults

Jackson has default limits that can change across versions. Some versions allow overriding default StreamReadConstraints statically at a global scope.

Global configuration can affect multiple JsonFactory instances created in the same process, including those used by other libraries using Jackson. That means a small change in one service can alter parser behavior elsewhere.

Prefer configuring a dedicated JsonFactory:

~~~java
JsonFactory apiFactory = JsonFactory.builder()
    .streamReadConstraints(apiConstraints)
    .build();
~~~

Only use global overrides when the application genuinely needs a process-wide policy, understands initialization order, and has tested all mappers/libraries running in the process.

Do not disable or set very high limits just to let one unusual payload pass. If a valid request exceeds a limit, identify the endpoint and data type to support, then define a dedicated, appropriate policy.

## 11. Limit Request Bytes at the Transport Layer

StreamReadConstraints does not replace body byte limits. Your HTTP server, reverse proxy, or API gateway should enforce request body limits.

Points to remember:

- Content-Length may be absent when using chunked transfer.
- Do not trust client-supplied Content-Length as sole proof.
- The server/container must count actual received bytes.
- With gzip or other content encodings, limit both compressed size and decompressed size.
- Upload limits must be enforced before buffering the entire body in memory.

For moderate bodies, you can read up to MAX_BYTES + 1 bytes to detect limit violations:

~~~java
private static final int MAX_BYTES = 2 * 1024 * 1024;

byte[] body = inputStream.readNBytes(MAX_BYTES + 1);

if (body.length > MAX_BYTES) {
    throw new PayloadTooLargeException("Request body exceeds 2 MiB");
}

JsonNode root = mapper.readTree(body);
~~~

This approach works for small/moderate payloads where keeping the body in memory is intentional. Do not use it for large files or streaming requests because all bytes are still buffered in a single array.

For large or streaming requests, configure limits at the server/container/gateway and use a byte-counting or bounded InputStream. Ensure the parser reads to the end of the message or transport confirms the body is complete; if the parser stops after the first root value, it might not consume all body bytes.

## 12. Limit After Decompression to Avoid Decompression Bombs

A gzip payload can be small in transit yet huge after decompression. If you only limit compressed bytes, the application can still receive hundreds of megabytes of data after decompression.

Apply at least two limits:

1. Pre-decompression byte size to control network traffic and resources.
2. Post-decompression byte size to control the data actually fed into the parser.

In addition, apply appropriate timeouts and decompression rate limits. The request-handling layer should provide the decompressed stream through a bounded wrapper or a library supporting output byte limits.

Only then pass the stream into JsonFactory/JsonParser. StreamReadConstraints continues protecting nesting, strings, numbers, and other tokens.

Do not check only the .gz file size or request Content-Length and assume the decompressed content is also small.

## 13. Limit Array Elements and Property Counts

StreamReadConstraints provides essential token/length limits, but do not assume it automatically enforces business limits on every array or object.

Example:

~~~json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
~~~

If the API allows at most 500 items, check the element count at the application layer:

~~~java
JsonNode items = root.path("items");

if (!items.isArray()) {
    throw new IllegalArgumentException("items must be an array");
}

if (items.size() > 500) {
    throw new IllegalArgumentException("items cannot exceed 500 entries");
}
~~~

When databinding into a List, you can use Bean Validation:

~~~java
public record BatchRequest(
    @NotNull
    @Size(max = 500)
    List<@Valid ItemRequest> items
) {}
~~~

However, Bean Validation runs after the collection has been created. If you need to prevent allocation from an oversized array, use a custom deserializer or the Streaming API to count and reject as soon as the threshold is crossed.

Similarly, if an object must not have more than 100 properties, count fields in a custom deserializer or streaming loop. A body size limit is only a coarse cap and does not replace property count rules.

## 14. Use the Streaming API to Control Large Collections

If a payload contains millions of records and the application only needs to process them one by one, do not read the whole payload into a JsonNode or List before working.

Example using JsonParser to count and process each item:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected an array");
    }

    int count = 0;

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (count >= MAX_ITEMS) {
            throw new IOException("Too many items");
        }

        ItemRequest item = mapper.readValue(parser, ItemRequest.class);
        process(item);
        count++;
    }
}
~~~

This example assumes the root is an array and the parser starts at START_ARRAY. readValue(parser, ItemRequest.class) reads the current JSON element. After deserialization, the parser is positioned at the end of that element; the loop calls nextToken() to advance to the next element or END_ARRAY.

Streaming reduces the need to hold the entire array in memory, but it does not by itself limit processing time or side effects. If the 501st element fails the request, the previous 500 elements may already have been processed. If all-or-nothing semantics are required, use transactions, staging, or validate everything before committing.

## 15. Nesting Depth and Risks in Application Code

Parser limits reject overly deep structures before creating the entire object graph. However, application code can still recurse over a DTO or JsonNode on its own.

Example of a tree traversal function:

~~~java
void visit(JsonNode node) {
    if (node.isContainerNode()) {
        node.elements().forEachRemaining(this::visit);
    }
}
~~~

Without a depth bound, a very deep tree can cause stack overflow in a recursive function even after the parser finishes.

You can use an iterative algorithm with an explicit stack or enforce depth limits in traversal code:

~~~java
void visit(JsonNode root, int maxDepth) {
    Deque<NodeAtDepth> stack = new ArrayDeque<>();
    stack.push(new NodeAtDepth(root, 1));

    while (!stack.isEmpty()) {
        NodeAtDepth current = stack.pop();

        if (current.depth() > maxDepth) {
            throw new IllegalArgumentException("Tree is too deep");
        }

        JsonNode node = current.node();

        if (node.isContainerNode()) {
            node.elements().forEachRemaining(child ->
                stack.push(new NodeAtDepth(child, current.depth() + 1))
            );
        }
    }
}

record NodeAtDepth(JsonNode node, int depth) {}
~~~

This serves as an extra defense layer for existing trees or when the application constructs nodes programmatically instead of parsing directly. Even when the parser configures maxNestingDepth, avoid unnecessary recursion in other processing steps.

## 16. Tree Models Can Amplify Memory Cost

A 2 MB body limit does not mean a JsonNode tree occupies only 2 MB. Every object, array, field name, node wrapper, collection entry, and Java String carries overhead.

Consequently, a JSON payload with many small fields can allocate heap objects significantly larger than the input byte count. If many requests are parsed concurrently, total memory pressure grows with active requests.

Mitigations:

- Limit body bytes.
- Limit depth and token length.
- Limit element and property counts.
- Use streaming when holding the entire tree is unnecessary.
- Limit concurrent parsing requests.
- Use timeouts and backpressure.
- Avoid creating multiple deepCopy() clones of large payloads.
- Release references to JsonNode once processing completes.

If only part of the data is needed, parsing the tree and extracting subtrees can still keep the entire root in memory. Direct streaming is usually preferable when payloads are very large and random access is unnecessary.

## 17. Limits Inside a Custom Deserializer

A custom deserializer can enforce specific quotas that annotations or parser constraints cannot adequately express.

For example, an array may contain at most 100 tags:

~~~java
List<String> readTags(JsonParser parser) throws IOException {
    if (parser.currentToken() != JsonToken.START_ARRAY) {
        throw JsonMappingException.from(parser, "tags must be an array");
    }

    List<String> tags = new ArrayList<>();

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
        if (token == null) {
            throw JsonMappingException.from(parser, "Unexpected end of tags");
        }

        if (tags.size() >= 100) {
            throw JsonMappingException.from(
                parser,
                "tags cannot contain more than 100 entries"
            );
        }

        if (token != JsonToken.VALUE_STRING) {
            throw JsonMappingException.from(parser, "Every tag must be a string");
        }

        tags.add(parser.getText());
    }

    return tags;
}
~~~

The limit is checked before adding the next element to the List. The parser has read the first token of the out-of-bounds element, without allocating a Java object for it.

The same pattern applies to:
- Map entry counts.
- Field counts within an object.
- Element counts in nested arrays.
- Total record counts in a batch.
- Total character counts across a group of fields with a shared quota.

If the total token count across the entire document must be bounded, use a parser wrapper or streaming layer to count tokens. Avoid limiting only root-level field counts if a payload can hide millions of fields inside nested objects.

## 18. Size Limits When Reading Files

For JSON files, you can check size before parsing:

~~~java
Path path = Path.of("input.json");
long maxBytes = 10L * 1024 * 1024;

long fileSize = Files.size(path);

if (fileSize > maxBytes) {
    throw new IOException("JSON file exceeds 10 MiB");
}

try (InputStream input = Files.newInputStream(path)) {
    JsonNode root = mapper.readTree(input);
}
~~~

Checking Files.size() is useful, though the file can change between the check and reading if another process is writing to it. If file ownership is not controlled, use staging/atomic publishing or a bounded stream when reading to cap actual bytes read.

For uploaded files, limits must be enforced while receiving the upload—do not wait until the entire file has been saved to disk before checking.

For batch imports, you can include a manifest specifying size, checksum, and expected record count. This metadata verifies file completeness and catches discrepancies beyond JSON syntax.

## 19. Per-Endpoint Limits Instead of One App-Wide Number

Different endpoints have different payload profiles:

| Endpoint Type | Limits Typically Needed |
|---|---|
| Login or small commands | Small body, low depth, short strings |
| Standard CRUD APIs | Moderate body, moderate depth, bounded collections |
| Batch import | Larger body, but record count and processing time must be controlled |
| Webhooks | Body per partner contract, bounded depth/strings |
| Dynamic metadata | Limits on body, depth, strings, and property count |
| File upload | Limits at the upload layer; not necessarily parsed into a tree |
| Internal analytics | May need a dedicated profile, still with quotas and backpressure |

If an import endpoint needs 20 MB payloads, do not raise every public endpoint to 20 MB. Create a dedicated mapper/factory or request pipeline for that endpoint.

In Spring Boot or similar frameworks, identify the actual mapper used by HTTP message converters. Creating a restricted JsonFactory without wiring it into the converter does not protect requests.

## 20. Handling Errors When Limits Are Exceeded

When StreamReadConstraints are exceeded, Jackson normally throws StreamConstraintsException. This is a read error indicating the parser rejected a structure or token violating policy.

You can catch it at the adapter:

~~~java
try {
    RequestDto request = mapper.readValue(inputStream, RequestDto.class);
    handle(request);
} catch (StreamConstraintsException exception) {
    throw new PayloadTooLargeOrComplexException(
        "JSON request exceeds allowed limits",
        exception
    );
}
~~~

The application exception name is only an example. You can classify by specific constraint if different messages are needed, but do not expose sensitive internal thresholds or stack traces to clients.

In HTTP APIs, oversized bodies are typically mapped to 413 Payload Too Large if the error is body size. Excessively deep structures or overly long tokens may return 400 or 413 depending on contract and framework. Standardize error codes across gateway, server, and application.

If the error is an IOException from a bounded stream, distinguish it from StreamConstraintsException. One error comes from transport byte limits; the other comes from parser constraints.

Do not endlessly retry a payload that exceeded limits with the exact same content. Producers must split the request, trim data, or use an appropriate import/streaming endpoint.

## 21. Boundary Testing Limits

Tests should verify both valid inputs at the threshold and inputs exceeding the threshold. Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.exc.StreamConstraintsException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class JsonReadLimitsTest {

    @Test
    void rejectsExcessiveNestingDepth() {
        StreamReadConstraints constraints =
            StreamReadConstraints.builder()
                .maxNestingDepth(3)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);

        String json = "[[[[0]]]]";

        assertThrows(
            StreamConstraintsException.class,
            () -> mapper.readTree(json)
        );
    }

    @Test
    void rejectsStringLongerThanConfiguredLimit() {
        StreamReadConstraints constraints =
            StreamReadConstraints.builder()
                .maxStringLength(5)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);

        assertThrows(
            StreamConstraintsException.class,
            () -> mapper.readTree("{\"value\":\"123456\"}")
        );
    }

    @Test
    void acceptsStringAtConfiguredLimit() {
        StreamReadConstraints constraints =
            StreamReadConstraints.builder()
                .maxStringLength(5)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);

        assertDoesNotThrow(
            () -> mapper.readTree("{\"value\":\"12345\"}")
        );
    }
}
~~~

This test assumes a Jackson version that provides StreamReadConstraints and StreamConstraintsException. If using an older version, upgrade or test limits using an appropriate wrapper/application logic.

Add tests for:
- Numbers longer than maxNumberLength.
- Property names longer than maxNameLength if supported by the version.
- Documents longer than maxDocumentLength if supported by the version.
- Body bytes exceeding transport limits.
- Arrays exceeding business element counts.
- Compressed payloads expanding past decompressed limits.
- Inputs right at the permitted boundary.

Do not test only a single huge JSON payload; verify that each constraint type is enforced by the exact JsonFactory used in production.

## 22. Choosing Limits Based on Real Data

There is no single optimal set of numbers for every system. Base your choices on:

- The largest currently valid payload.
- Expected schema growth.
- Concurrent request volume.
- Service heap and CPU budget.
- Parse/validation latency for large payloads.
- Decompressed sizes.
- Actual element counts and depths.
- Whether batching or streaming is feasible.

An illustrative profile for a CRUD API might be:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(64)
    .maxStringLength(256_000)
    .maxNumberLength(256)
    .build();
~~~

This is only an illustrative starting point, not a universal recommendation. If an application requires large documents, benchmark performance and select a dedicated profile.

You can collect histograms of body size, element count, depth, or string length in test/staging environments. When collecting metrics in production, avoid storing sensitive content; record only necessary aggregate metrics.

Set alerts when payloads approach thresholds so contracts can be adjusted before clients suffer sudden rejections.

## 23. Limits Not to Confuse

| Mechanism | What It Limits | What It Does Not Replace |
|---|---|---|
| Content-Length/body-size limit | Request body bytes | Nesting, field length, business counts |
| StreamReadConstraints.maxNestingDepth | Object/array depth | Property or array element counts |
| maxStringLength | A single string token | Business-specific length of individual fields |
| maxNumberLength | A single number token | Business value range/precision |
| maxNameLength | A single field name | Total number of fields |
| maxDocumentLength | Document length per API/version | All post-decompression byte limits |
| @Size on collections | Element count after binding | Preventing allocation before binding |
| Custom streaming count | Record/element count during reading | Body limits and timeouts |
| Timeout/rate limit | Processing time and request rate | Overly deep or oversized JSON structures |

Strong protection requires multiple layers. A single request might not violate any individual limit yet still cause strain when hundreds of such requests arrive simultaneously. Therefore, combine per-request quotas with concurrency caps, rate limits, and backpressure.

## 24. Safe Rollout Process

When adding limits to an API or import pipeline:

1. Determine the maximum body size at the gateway/server layer.
2. If compression is enabled, limit both compressed and decompressed bytes.
3. Create a JsonFactory with StreamReadConstraints suitable for your version.
4. Set maxNestingDepth, maxStringLength, and maxNumberLength based on the schema.
5. Use maxNameLength/maxDocumentLength if the version supports them and needs are clear.
6. Limit element counts, property counts, and record counts at the streaming/deserializer layer.
7. Use the tree model only when the entire payload must remain in memory.
8. Apply timeouts, concurrency limits, and backpressure.
9. Map constraint errors to appropriate response/message errors.
10. Test at the threshold and above the threshold with the production mapper.
11. Monitor rejections and adjust based on real valid payloads.

## Conclusion

Limiting JSON size and depth is part of input security. StreamReadConstraints allows Jackson to reject overly deep structures, overly long strings or numbers, and certain name/document limits in supported versions. However, parser constraints do not replace transport byte limits, application element counts, or timeouts and concurrency control.

Configure a separate JsonFactory per profile, set limits based on the largest valid payload, check element counts while streaming when needed, and avoid parsing large documents into trees unnecessarily. Combine body limits, parser constraints, validation, backpressure, and boundary tests to reduce the risk of syntactically valid JSON requests consuming excessive resources.
