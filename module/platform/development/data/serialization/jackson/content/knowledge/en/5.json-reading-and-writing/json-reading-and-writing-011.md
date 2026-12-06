# Checking Trailing Data After the Expected JSON Value

A JSON message is typically designed as a document having exactly one root value: an object, array, string, number, boolean, or null. Valid whitespace may follow that value, yet no additional standalone JSON value should appear if the protocol allows only one document.

Jackson can read JSON into a Java object using `ObjectMapper` or `ObjectReader`. However, successfully reading the first object does not necessarily prove the entire input content was consumed. A string can contain one valid object and then continue with another object:

~~~json
{"orderId":"ORD-100"} {"orderId":"ORD-101"}
~~~

Both objects are valid individually, yet the string as a whole is not a single JSON document. If an endpoint accepts only one order, data following the first object must be rejected.

Jackson provides `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` to check for this. When the feature is enabled, Jackson reads further tokens after binding the root value; if any token remains, deserialization fails.

## 1. A JSON document has only one root value

JSON allows nested structures. An object can contain other objects, an array can contain multiple objects, and values can be nested across many levels:

~~~json
{
  "orderId": "ORD-100",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "BOOK-02", "quantity": 1 }
  ]
}
~~~

This is still a single root value: the outermost object. The two objects inside `items` are child values belonging to that structure, not trailing data after the root.

Conversely, the following example contains two consecutive root values:

~~~json
{"orderId":"ORD-100"}
{"orderId":"ORD-101"}
~~~

If the protocol requires one JSON document per request, the string above must be rejected. To pass multiple orders in the same document, use an array:

~~~json
[
  { "orderId": "ORD-100" },
  { "orderId": "ORD-101" }
]
~~~

An array is a single root value, while the two objects inside are elements of the array.

Whitespace after the root value is not trailing data:

~~~json
{ "orderId": "ORD-100" }

~~~

Valid line breaks, tabs, and spaces after a JSON value are ignored by the parser. What needs detection is another token or value appearing after the root, not formatting whitespace.

## 2. Default behavior and FAIL_ON_TRAILING_TOKENS

`DeserializationFeature.FAIL_ON_TRAILING_TOKENS` controls whether Jackson checks for remaining tokens after deserializing the root value.

In standard Jackson configuration, this feature is disabled by default to maintain compatibility with legacy behavior. When disabled, a read call may bind the first root value without strictly checking the remainder of the input. This is especially noteworthy when data comes from clients or external systems.

Enabling the feature:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
    .build();
~~~

When using this mapper to read an object:

~~~java
OrderRequest request = mapper.readValue(
    json,
    OrderRequest.class
);
~~~

Jackson verifies that no tokens remain after the root value. If a second root value exists, the read operation throws an exception instead of silently accepting the first part.

This feature has been available since Jackson 2.9. For applications using an older version, check the APIs available in the actual version and consider upgrading to a supported dependency set.

Do not assume a framework always enables or always disables this feature. Spring Boot and applications may customize `ObjectMapper` using builders, customizers, or custom configurations. Check the mapper actually used at the data ingestion boundary.

## 3. Enabling the check for an ObjectReader

Not every read flow shares the same policy. One endpoint may accept only a single JSON document, while an import job intentionally reads a sequence of multiple root values.

You can create a strict `ObjectReader` specifically for the request type:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectReader strictOrderReader = mapper
    .readerFor(OrderRequest.class)
    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

OrderRequest order = strictOrderReader.readValue(json);
~~~

`ObjectReader` is an immutable reading configuration. Calling `with(...)` returns a new reader without mutating the original mapper or reader. Thus, you can keep a strict reader for single-value APIs and another reader for multi-value data streams when the protocol requires it.

Example creating a reader per request type:

~~~java
public final class OrderRequestReader {
    private final ObjectReader reader;

    public OrderRequestReader(ObjectMapper mapper) {
        this.reader = mapper.readerFor(OrderRequest.class)
            .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public OrderRequest read(String body) throws JsonProcessingException {
        return reader.readValue(body);
    }
}
~~~

This keeps the trailing-data check policy next to where the request type is defined. In a Spring MVC application, if requests are automatically deserialized by `HttpMessageConverter`, configure the mapper used by the converter; creating a standalone reader without using it on the request path will not alter endpoint behavior.

## 4. Distinguishing trailing data after root from unknown properties inside an object

The following two situations are different:

**An unknown property inside the root object:**

~~~json
{
  "orderId": "ORD-100",
  "unexpectedField": true
}
~~~

**Another root value following the object:**

~~~json
{
  "orderId": "ORD-100"
}
true
~~~

The first case still has one root object. `unexpectedField` is a property of that object. This behavior is controlled by `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`.

The second case has one root object followed by a boolean root value. This behavior is controlled by `DeserializationFeature.FAIL_ON_TRAILING_TOKENS`.

The two features serve separate purposes:

| Feature | Checks |
|---|---|
| `FAIL_ON_UNKNOWN_PROPERTIES` | Properties inside an object that do not map to the target Java type. |
| `FAIL_ON_TRAILING_TOKENS` | Remaining tokens after the root value has been deserialized. |

If the contract requires rejecting both unknown fields and a second root value, enable both:

~~~java
ObjectReader strictReader = mapper
    .readerFor(OrderRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
~~~

Note that a framework may have disabled `FAIL_ON_UNKNOWN_PROPERTIES` so consumers remain compatible with new fields from producers. Decide the policy based on the contract and API evolution requirements. Do not use `FAIL_ON_TRAILING_TOKENS` as a substitute for unknown-field checking, nor use `FAIL_ON_UNKNOWN_PROPERTIES` to detect a second JSON document.

Other cases such as duplicate property names within the same object are a separate issue. If the contract needs to reject duplicate keys, configure the parser's duplicate-field detection mechanism; `FAIL_ON_TRAILING_TOKENS` does not handle that case.

## 5. Input forms that should be tested

Suppose the target type is:

~~~java
public record OrderRequest(String orderId) {}
~~~

The inputs below carry different meanings:

| Input | Expected result with a reader checking trailing tokens |
|---|---|
| `{"orderId":"ORD-100"}` | Accepted: a single root object. |
| `{"orderId":"ORD-100"}` followed by spaces | Accepted: the remainder is only whitespace. |
| `{"orderId":"ORD-100"}` followed by newline/tab | Accepted: newline and tab are whitespace. |
| `{"orderId":"ORD-100"} {"orderId":"ORD-101"}` | Rejected: there is a second root object. |
| `{"orderId":"ORD-100"} true` | Rejected: there is a second root boolean. |
| `{"orderId":"ORD-100"} []` | Rejected: there is a second root array. |
| `[{"orderId":"ORD-100"},{"orderId":"ORD-101"}]` | Accepted if the target type is an appropriate collection; this is one root array. |

Malformed JSON such as:

~~~text
{"orderId":"ORD-100"} garbage
~~~

is also not valid input. The parser typically detects a syntax error when trying to read what follows. `FAIL_ON_TRAILING_TOKENS` adds the guarantee that a second root value with valid tokens is also not ignored.

Do not confuse the parser accepting whitespace with the parser arbitrarily ignoring trailing content. Whitespace is permitted by JSON; another standalone value is not whitespace.

## 6. Testing the behavior with JUnit

A test should prove both sides: JSON with one root value is accepted, while JSON with a second root value is rejected.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class TrailingTokensTest {

    record OrderRequest(String orderId) {}

    private final ObjectMapper mapper = JsonMapper.builder().build();

    private final ObjectReader strictReader = mapper
        .readerFor(OrderRequest.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    @Test
    void acceptsOneRootValueAndTrailingWhitespace() throws Exception {
        OrderRequest order = strictReader.readValue(
            "{\"orderId\":\"ORD-100\"} \n\t"
        );

        assertEquals("ORD-100", order.orderId());
    }

    @Test
    void rejectsASecondRootValue() {
        String input =
            "{\"orderId\":\"ORD-100\"} {\"orderId\":\"ORD-101\"}";

        assertThrows(
            JsonProcessingException.class,
            () -> strictReader.readValue(input)
        );
    }
}
~~~

The first test confirms whitespace is not treated as trailing data. The second test confirms the reader does not accept two standalone objects in the same input.

You can add tests for a second root boolean or array to cover other JSON types. There is no need to test every whitespace combination; the goal is to verify the boundary between one root value and multiple root values.

## 7. When the application truly needs to read multiple root values

Some interchange formats intentionally transmit multiple consecutive JSON values, such as a stream consisting of multiple standalone objects. This case differs from an API request that accepts only one JSON document.

If the protocol allows multiple root values, you can use `ObjectReader.readValues(...)` to obtain a `MappingIterator`:

~~~java
import com.fasterxml.jackson.databind.MappingIterator;
import com.fasterxml.jackson.databind.ObjectReader;

String sequence = """
    {"orderId":"ORD-100"}
    {"orderId":"ORD-101"}
    """;

ObjectReader sequenceReader = mapper.readerFor(OrderRequest.class);

try (MappingIterator<OrderRequest> values =
         sequenceReader.readValues(sequence)) {
    while (values.hasNextValue()) {
        OrderRequest order = values.nextValue();
        process(order);
    }
}
~~~

This is a stream of multiple values at the root level. The reader reads each value in order. Do not enable `FAIL_ON_TRAILING_TOKENS` on this reader, because the next token is the next element in the stream.

If a producer can send multiple records, define framing explicitly:

- JSON array: a single JSON document containing a list.
- NDJSON/JSON Lines: each line is a separate JSON document.
- JSON root-value sequence: multiple JSON values read sequentially under an agreed protocol.

Do not let a single-value endpoint accidentally behave like a multi-root-value sequence parser. When the protocol is a single document, use a strict reader; when the protocol is a sequence, use the sequence-reading API and control record boundaries.

## 8. Checking at the data ingestion boundary

Enabling the feature on one mapper has no effect if the endpoint uses a different mapper. This is easy to overlook in Spring Boot applications or systems with multiple JSON-reading adapters.

With Spring MVC, bodies are usually deserialized through an HTTP message converter. If you need to reject trailing data for every request passing through the converter, configure the exact mapper used by the converter and verify the behavior with an HTTP integration test. If only one ingestion flow needs a strict policy, using an `ObjectReader` directly in that flow can be clearer.

Pay attention to different reading paths:

- Controllers using `@RequestBody` usually do not call a reader you create manually inside a service.
- Message queue consumers may have a separate mapper configured by the framework or serializer.
- Batch imports may read streams with `MappingIterator` and need to allow multiple root values.
- Code calling `mapper.readValue(...)` directly is governed by the configuration of the mapper or reader used in that call.

Check at the exact data ingestion boundary where the application decides which payloads are accepted before running business logic.

## 9. Why checking trailing data matters

If one layer reads only the first root value and ignores the remainder, while another layer interprets or processes the entire input, the two layers can interpret the same string differently. This discrepancy makes the contract unpredictable and can create data-validation gaps.

For example, a gateway checks that the first object is a valid request, yet a downstream component reads another root value. If two layers do not agree on parsing, the validated data and the processed data may no longer be the same message.

Checking trailing tokens helps bind payloads to exactly one root value where that rule is needed. However, it is not a replacement for signature verification, authorization, business validation, or request size limits. Each control mitigates a different kind of risk.

For untrusted data, combine:

1. Body size limits at the HTTP or transport layer.
2. Parsing JSON with an appropriate parser configuration.
3. Enabling `FAIL_ON_TRAILING_TOKENS` when the contract allows only one root value.
4. Applying validation for required fields, value ranges, and structure.
5. Performing authorization and business rules before changing state.

## 10. Choosing the appropriate policy

| Need | How to implement |
|---|---|
| API accepts exactly one JSON document | Create an `ObjectReader` with `FAIL_ON_TRAILING_TOKENS` or configure the mapper used by the HTTP converter. |
| Entire application accepts only one root value | Enable the feature on the shared mapper after reviewing existing read flows. |
| One endpoint needs strict, another flow needs sequence | Create separate `ObjectReader` instances with different policies. |
| Read a list within a single document | Deserialize a root array into `List<T>` using `TypeReference` or `JavaType`. |
| Read consecutive root values | Use `readValues(...)` and `MappingIterator`, following a defined sequence protocol. |
| Reject unknown fields inside an object | Consider `FAIL_ON_UNKNOWN_PROPERTIES`; this is a different policy from trailing tokens. |

Before enabling the feature globally, audit flows that intentionally read multiple root values. If no such flows exist, a global strict policy can simplify payload control. If they do exist, separating readers by purpose avoids accidentally breaking ingestion pipelines.

## Conclusion

`FAIL_ON_TRAILING_TOKENS` helps Jackson verify that no other tokens remain after deserializing the root value. It distinguishes a single JSON document from input containing multiple consecutive root values, while still allowing valid whitespace after the document.

Use a strict `ObjectReader` at boundaries that accept only one JSON document, or enable the feature on the mapper actually used by the framework if that is the global policy. For intentional multi-value streams, use `readValues` and `MappingIterator`. Distinguish trailing-token checks from unknown-property checks, duplicate keys, and business validation so each rule is applied in the right place.
