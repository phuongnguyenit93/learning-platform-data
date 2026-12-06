# Structural JSON Comparison Instead of Plain String Comparison

In serialization testing, a straightforward approach to write is serializing an object to JSON and comparing the resulting string against an expected string. This approach can produce brittle tests: two JSON documents representing the exact same data can differ in property order, whitespace, line breaks, or character escaping. Conversely, simply normalizing strings before comparison does not give clear insight into differences in data types, missing fields, nulls, or element ordering.

JSON is a data structure. An object is a collection of named members; an array is an ordered sequence of elements; strings, numbers, booleans, and null are scalar values. Therefore, for most Jackson tests, you should **parse both expected and actual JSON into a data tree, then compare structures**. The Jackson Tree Model provides `JsonNode`, `ObjectNode`, and `ArrayNode` for this purpose.

Structural comparison ignores insignificant presentation differences while still preserving meaningful differences such as string versus number types, null versus non-existent fields, and array ordering. When a contract has special rules—for example, an array treated as an unordered set, or `1` and `1.0` considered equivalent—normalize or compare specifically according to those rules rather than relaxing the entire comparison.

## 1. Why Comparing JSON Strings Produces Brittle Tests

Suppose a serializer outputs:

~~~json
{"id":42,"name":"An","active":true}
~~~

While the expected string in the test is:

~~~json
{
  "name": "An",
  "active": true,
  "id": 42
}
~~~

Both texts differ in whitespace, line breaks, and property order, yet they represent the exact same JSON object. If you use string comparison:

~~~java
assertEquals(expectedJson, actualJson);
~~~

the test will fail even though the JSON data has the same meaning.

Another example is string escaping:

~~~json
{"message":"A"}
~~~

and:

~~~json
{"message":"\u0041"}
~~~

After parsing, both contain the same string. Their textual representation differs, but the string value is identical.

Presentation differences are usually not what the test intends to verify:

- Whitespace between tokens.
- Newlines and indentation.
- Order of object members.
- Escape sequences for the same character.
- Certain differences in how a formatter prints numbers.

If the goal is to verify the JSON contract, compare the data trees. Only compare text or bytes directly when the goal is truly to verify a specific output format, such as a signed snapshot file or a protocol requiring exact bytes.

## 2. Objects, Arrays, and Scalars Have Different Comparison Rules

Understand the semantics of each node kind before writing assertions:

| JSON node | Common structural rule |
|---|---|
| Object | Compare member set by name and value; member order is insignificant |
| Array | Compare elements by position; order is significant |
| String | Compare string content after parsing |
| Number | Compare by node/value and the application's numeric policy |
| Boolean | `true` equals only `true`; `false` equals only `false` |
| Null | Must be distinguished from a non-existent field |

For example, these two objects have equivalent structure:

~~~json
{
  "user": {
    "id": 42,
    "name": "An"
  },
  "enabled": true
}
~~~

~~~json
{
  "enabled": true,
  "user": {
    "name": "An",
    "id": 42
  }
}
~~~

However, these two arrays are not equivalent if order is part of the contract:

~~~json
["created", "validated", "published"]
~~~

~~~json
["published", "created", "validated"]
~~~

Do not apply a blanket rule that ignores order across all JSON. Objects and arrays have different semantics.

## 3. Using JsonNode for Structural Comparison

Jackson can parse both expected and actual JSON into `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

JsonNode expected = mapper.readTree("""
        {
          "id": 42,
          "name": "An",
          "active": true
        }
        """);

JsonNode actual = mapper.readTree("""
        {"active":true,"name":"An","id":42}
        """);

assertEquals(expected, actual);
~~~

`JsonNode` implements `equals()` structurally. For objects, members are compared by name and value, so property serialization order does not cause assertion failures. For arrays, elements are compared by order and count. Nested nodes are compared recursively.

This approach fits most serializer tests:

~~~java
String actualJson = mapper.writeValueAsString(response);

JsonNode expected = mapper.readTree("""
        {
          "orderId": "ORD-42",
          "status": "PAID",
          "total": 1250.50
        }
        """);

JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

The test confirms that the JSON output has the right data and structure. It does not depend on pretty printing or property order produced by reflection or annotations.

### 3.1. Creating a Reusable Helper

If many tests compare JSON, you can create a small helper:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;

public final class JsonAssertions {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private JsonAssertions() {
    }

    public static void assertJsonEquals(String expected, String actual)
            throws JsonProcessingException {
        JsonNode expectedTree = MAPPER.readTree(expected);
        JsonNode actualTree = MAPPER.readTree(actual);

        assertEquals(
                expectedTree,
                actualTree,
                () -> "JSON structures differ.\nExpected:\n"
                        + expectedTree.toPrettyString()
                        + "\nActual:\n"
                        + actualTree.toPrettyString()
        );
    }
}
~~~

The helper parses both texts and compares trees. Pretty output is used only in the error message to help readers spot differences; it does not participate in the comparison itself.

In real projects, the helper can accept the application's configured `ObjectMapper` instead of creating a new mapper. This matters when tests need the same modules, coercions, custom node factories, or parser policies as production code.

## 4. Comparing Serializer JSON Output

A serializer test should create a Java object, serialize it to JSON, parse the result, and compare it against the expected JSON contract.

Example DTO:

~~~java
public record PaymentResponse(
        String paymentId,
        String status,
        BigDecimal amount,
        boolean successful
) {
}
~~~

Test:

~~~java
@Test
void serializesPaymentResponseWithExpectedStructure() throws Exception {
    PaymentResponse response = new PaymentResponse(
            "pay-100",
            "COMPLETED",
            new BigDecimal("1250.50"),
            true
    );

    String actualJson = mapper.writeValueAsString(response);

    JsonNode expected = mapper.readTree("""
            {
              "paymentId": "pay-100",
              "status": "COMPLETED",
              "amount": 1250.50,
              "successful": true
            }
            """);

    JsonNode actual = mapper.readTree(actualJson);

    assertEquals(expected, actual);
}
~~~

This test verifies property names, values, JSON types, required fields, and extra/missing members. If the serializer accidentally turns `amount` into a string, tree comparison detects the difference between a `TextNode` and a numeric node. If an out-of-contract property is added, object equality catches the extra member as well.

## 5. Comparing JSON Input After Deserialization

For deserializers, you can read JSON into a Java object and serialize it back into a tree to compare the canonical representation. However, inspect both the Java object and the JSON output, because round-trip alone can hide bugs when serializer and deserializer share an incorrect assumption.

Example:

~~~java
@Test
void deserializesRequestAndProducesExpectedDomainValues() throws Exception {
    String input = """
            {
              "customerId": "cus-7",
              "quantity": 3,
              "enabled": true
            }
            """;

    CreateOrderRequest request =
            mapper.readValue(input, CreateOrderRequest.class);

    assertEquals("cus-7", request.customerId());
    assertEquals(3, request.quantity());
    assertTrue(request.enabled());
}
~~~

If you want to verify the representation after binding and re-writing:

~~~java
JsonNode actualTree = mapper.valueToTree(request);
JsonNode expectedTree = mapper.readTree("""
        {
          "customerId": "cus-7",
          "quantity": 3,
          "enabled": true
        }
        """);

assertEquals(expectedTree, actualTree);
~~~

`valueToTree()` is useful for converting an object into a JSON tree using the configured serializer. For serialization integration tests, you can still use `writeValueAsString()` followed by `readTree()` to exercise the full text-writing path.

## 6. Object Member Order Is Insignificant, Array Order Is Significant

Under the JSON model, an object is a set of members; you should not rely on member order to convey business meaning. An array is an ordered sequence, so element position is meaningful.

Example objects:

~~~json
{"firstName":"An","lastName":"Nguyen"}
~~~

and:

~~~json
{"lastName":"Nguyen","firstName":"An"}
~~~

can be compared with tree equality and still match.

Conversely:

~~~json
{"steps":["validate","charge","notify"]}
~~~

differs from:

~~~json
{"steps":["charge","validate","notify"]}
~~~

if the workflow requires `validate` before `charge`.

When a tree comparison test fails on an array, do not rush to ignore order. Ask whether order is part of the contract. If it is, the assertion is doing its job.

## 7. When an Array Represents an Unordered Set

Some APIs use arrays to transfer sets of elements whose order does not matter, such as a list of roles or a set of permissions. JSON still defines arrays as ordered; the unordered meaning is an application-level contract convention.

There are two appropriate testing approaches:

1. Normalize the array by a stable key before comparing.
2. Convert elements into a map/set by business key and compare the value sets.

Do not discard array ordering globally, because that removes the ability to detect bugs in arrays that genuinely require order.

Example of normalizing an array of objects by `id`:

~~~java
private ArrayNode sortById(ArrayNode source) {
    List<JsonNode> items = new ArrayList<>();
    source.forEach(items::add);

    items.sort(Comparator.comparing(
            node -> node.path("id").asText()
    ));

    ArrayNode normalized = JsonNodeFactory.instance.arrayNode();
    items.forEach(normalized::add);
    return normalized;
}
~~~

Test:

~~~java
JsonNode expectedTree = mapper.readTree("""
        [
          {"id":"a-1","name":"An"},
          {"id":"b-2","name":"Binh"}
        ]
        """);

JsonNode actualTree = mapper.readTree("""
        [
          {"id":"b-2","name":"Binh"},
          {"id":"a-1","name":"An"}
        ]
        """);

assertEquals(
        sortById((ArrayNode) expectedTree),
        sortById((ArrayNode) actualTree)
);
~~~

This approach is only suitable when `id` is a unique key and order is insignificant. If duplicate `id` elements exist, the helper should detect and fail rather than silently producing an ambiguous comparison.

Another option is using a `Set` after mapping each element to an appropriate domain key/value type. Ensure the conversion does not drop duplicates if duplicate detection is required.

## 8. Distinguishing Missing Fields from Null Fields

JSON A:

~~~json
{"userId": "u-1"}
~~~

JSON B:

~~~json
{"userId": "u-1", "middleName": null}
~~~

The two objects do not have the same structure: JSON B has a `middleName` member with value `null`; JSON A has no such member.

With `JsonNode`:

~~~java
JsonNode node = mapper.readTree(json);

assertFalse(node.has("middleName"));
~~~

For a present and null field:

~~~java
assertTrue(node.has("middleName"));
assertTrue(node.get("middleName").isNull());
assertFalse(node.hasNonNull("middleName"));
~~~

Useful Jackson APIs:

| API | Meaning |
|---|---|
| `get("field")` | Returns the node or Java `null` if the field does not exist |
| `path("field")` | Returns a `MissingNode` if the field does not exist |
| `has("field")` | Checks whether the member is present, including JSON `null` values |
| `hasNonNull("field")` | `true` only when the member is present and not JSON `null` |
| `isNull()` | Checks whether the node is JSON `null` |
| `isMissingNode()` | Checks whether the node is `MissingNode` |

Do not casually call `asText()` or `asInt()` to check presence. Conversion methods can return default values for missing or mistyped nodes, causing tests to overlook bugs.

## 9. Checking JSON Types, Not Just Displayed Values

The following values are not of the same type:

~~~json
{"id": 42}
~~~

~~~json
{"id": "42"}
~~~

Similarly:

~~~json
{"enabled": true}
~~~

~~~json
{"enabled": "true"}
~~~

When parsed into a tree, you can assert types explicitly:

~~~java
JsonNode root = mapper.readTree(actualJson);

assertTrue(root.path("id").isNumber());
assertTrue(root.path("enabled").isBoolean());
assertTrue(root.path("name").isTextual());
~~~

For a nullable property:

~~~java
JsonNode nickname = root.get("nickname");

assertNotNull(nickname);
assertTrue(nickname.isNull());
~~~

This is helpful when testing custom serializers, coercions, or loosely typed DTOs. A test that only calls `asText()` can make the number `42` and the string `"42"` look identical; checking node types preserves the contract.

## 10. Comparing Numbers: Mind Representation and Precision

JSON has a single number syntax, but Jackson parsers can instantiate different numeric node classes such as `IntNode`, `LongNode`, `BigIntegerNode`, `FloatNode`, `DoubleNode`, or `DecimalNode` depending on the value and configuration.

Therefore, do not assume every mathematically equivalent way of writing a number will always compare equal under `JsonNode.equals()`. For instance, `1` and `1.0` may parse into different concrete numeric nodes; `BigDecimal` precision and scale can also affect equality depending on node factory/configuration.

If the contract requires comparing the exact numeric representation Jackson produces, tree equality fits well. If the contract requires comparing decimal values mathematically, assert explicitly with `BigDecimal`:

~~~java
JsonNode actual = mapper.readTree("""
        {"amount": 1.0}
        """);

assertTrue(actual.path("amount").isNumber());

BigDecimal expectedAmount = new BigDecimal("1.00");
BigDecimal actualAmount = actual.path("amount").decimalValue();

assertEquals(0, expectedAmount.compareTo(actualAmount));
~~~

`BigDecimal.compareTo()` compares numeric values and ignores scale differences; `BigDecimal.equals()` takes scale into account. Thus `1.0` and `1.00` may not compare equal with `equals()` despite having the same numeric value.

### 10.1. When Does Numeric Representation Matter?

Some contracts need to preserve integer versus decimal types, or preserve scale for display/formatting. For example, currency amounts might require two decimal places when serialized to JSON. In those cases, tests should assert the agreed node type/scale/format.

Other contracts care only about numeric value. In that case, use `decimalValue()` and `compareTo()` on the numeric fields being checked, while comparing the rest of the object with tree equality.

Do not convert numbers through `double` when decimal precision is required. For money and exact comparisons, `BigDecimal` is generally more appropriate.

## 11. String Escaping and Unicode

When parsing JSON, escape sequences are decoded into string content. Thus:

~~~json
{"letter":"A"}
~~~

and:

~~~json
{"letter":"\u0041"}
~~~

can yield the exact same `TextNode`.

However, do not automatically treat every visually identical string as equivalent. For example, a character can be encoded as a single precomposed code point or as a base code point followed by a combining accent. Those two Unicode strings look the same but have different code point sequences.

If the contract requires Unicode normalization, perform normalization explicitly—such as NFC—at the appropriate data layer and test that policy. Do not silently normalize inside a general-purpose JSON helper, because doing so could alter string values whose exact representation is meaningful.

Whitespace outside strings has no effect on JSON structure; whitespace inside strings is data and must be preserved:

~~~json
{"message":"hello world"}
~~~

differs from:

~~~json
{"message":"helloworld"}
~~~

## 12. Comparing Part of a JSON Tree with JSON Pointer

Tests do not always need to compare the entire payload. You can select a subtree using JSON Pointer:

~~~java
JsonNode metadata = actual.at("/metadata");
JsonNode customer = actual.at("/order/customer");
JsonNode firstLine = actual.at("/order/lines/0");
~~~

Then compare the subtree:

~~~java
assertEquals(
        expectedCustomer,
        actual.at("/customer")
);
~~~

JSON Pointer uses slashes to traverse object properties and array indices. If a property name contains special characters like slashes or tildes, escape them according to JSON Pointer rules.

If you only care about a few fields, direct assertions also work:

~~~java
assertEquals("PAID", actual.at("/payment/status").textValue());
assertEquals("ORD-42", actual.at("/order/id").textValue());
assertTrue(actual.at("/payment/confirmed").asBoolean());
~~~

However, assertions using `asText()`/`asBoolean()` should be paired with node-type checks if the JSON type is part of the contract:

~~~java
JsonNode status = actual.at("/payment/status");
assertTrue(status.isTextual());
assertEquals("PAID", status.textValue());
~~~

## 13. Comparing JSON While Ignoring Dynamic Fields

Some responses include fields that change on every run, such as `generatedAt`, `requestId`, or `traceId`. If the test is not intended to verify those fields, you can copy the trees and remove those fields before comparing.

~~~java
ObjectNode expectedComparable = expected.deepCopy();
ObjectNode actualComparable = actual.deepCopy();

expectedComparable.remove("generatedAt");
actualComparable.remove("generatedAt");

expectedComparable.remove("traceId");
actualComparable.remove("traceId");

assertEquals(expectedComparable, actualComparable);
~~~

Use `deepCopy()` so you do not mutate the original trees. Do not strip a field from `actual` and skip checking whether it exists or has a valid format; write separate assertions for dynamic fields if the contract still requires them.

For nested fields, navigate to the child `ObjectNode` and remove the field at that exact location. For arrays, locate the elements containing the field using indices or appropriate business keys.

Do not create an ignore-all-unknown helper for every test. Ignoring extra fields can mask a serializer accidentally exposing internal data or changing the contract.

## 14. Full Object Comparison and Subset Checking Have Different Goals

Full-tree comparison requires no extra or missing members. This is a good choice when testing the JSON contract of a response DTO.

If you only want to check part of a payload, write tests that make it clear they are subset assertions:

~~~java
assertEquals("PAID", actual.path("status").textValue());
assertEquals("ORD-42", actual.path("orderId").textValue());
~~~

Or compare a meaningful subtree:

~~~java
assertEquals(expectedCustomer, actual.path("customer"));
~~~

Do not take a small expected JSON and compare it against the whole `actual` if `actual` validly contains more fields. Conversely, do not use subset assertions for contract tests meant to catch unexpected fields.

You can structure two test layers:

- Full contract tests: compare the entire JSON tree to catch all missing/extra fields.
- Focused behavior tests: check fields/subtrees relevant to a specific rule.

## 15. Comparing Nested Objects and Collections

Tree equality works recursively, so you do not need assertions at every level when verifying the whole structure:

~~~json
{
  "order": {
    "id": "ORD-42",
    "customer": {
      "id": "CUS-7",
      "name": "An"
    },
    "lines": [
      {
        "productCode": "P-1",
        "quantity": 2
      },
      {
        "productCode": "P-2",
        "quantity": 1
      }
    ]
  }
}
~~~

Simply parse expected and actual and call `assertEquals`. If the test fails, print both trees pretty-printed to locate the mismatch.

If you want to inspect a single element in detail, you can use JSON Pointer:

~~~java
assertEquals(
        "P-1",
        actual.at("/order/lines/0/productCode").textValue()
);

assertEquals(
        2,
        actual.at("/order/lines/0/quantity").intValue()
);
~~~

Remember that array indices are order-dependent. If elements form an unordered set, normalize by key as shown earlier.

## 16. Duplicate Object Keys Must Be Caught Before Tree Comparison

JSON objects should have unique member names. A document like this has duplicate keys:

~~~json
{
  "role": "USER",
  "role": "ADMIN"
}
~~~

If the parser accepts the input and the tree model retains only one value for the key, subsequent tree comparison will no longer see the full original text. Duplicate key behavior can vary across parsers and configurations.

If duplicate keys are disallowed, enable strict duplicate detection on the parser:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper strictMapper = new ObjectMapper(factory);
~~~

Test:

~~~java
assertThrows(JsonProcessingException.class, () ->
        strictMapper.readTree("""
                {
                  "role": "USER",
                  "role": "ADMIN"
                }
                """)
);
~~~

Strict duplicate detection is a parsing policy, not a tree comparison feature. Enable it on mappers handling inputs requiring strict schemas, and verify compatibility with your Jackson version.

## 17. Test Serializers and Deserializers Separately Before Round-Trip

A round-trip test typically looks like:

~~~java
String json = mapper.writeValueAsString(value);
MyType restored = mapper.readValue(json, MyType.class);

assertEquals(value, restored);
~~~

This test helps confirm an object can survive both directions. However, it does not prove the JSON contract is right. A serializer could write a wrong field name and the deserializer could read that same wrong name; the round-trip would still pass.

Separate your tests:

1. Serializer: the Java object produces a JSON tree matching the expected contract.
2. Deserializer: canonical JSON input produces a Java object with the expected fields and semantics.
3. Round-trip: if required by the application, additionally verify writing and reading back without data loss.

Serializer test example:

~~~java
JsonNode actual = mapper.readTree(mapper.writeValueAsString(value));
assertEquals(expectedJsonTree, actual);
~~~

Deserializer test:

~~~java
MyType restored = mapper.readValue(inputJson, MyType.class);
assertEquals(expectedId, restored.id());
assertEquals(expectedStatus, restored.status());
~~~

This separation reveals whether a defect lies in writing, reading, or domain model semantics.

## 18. Testing Property Order When It Is Truly a Requirement

In JSON semantics, object member order should not be treated as data. Therefore, do not use JSON strings to test field order just because the current output happens to have a stable order.

There are some cases where byte order matters to an external system, such as:

- A legacy protocol requiring a specific textual order.
- Text snapshots managed as exact-format artifacts.
- JSON signed or hashed as bytes.
- A buggy downstream tool depending on property order.

In those cases, document the requirement explicitly and test at the text/byte output layer. You can configure `@JsonPropertyOrder` or `SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS` when appropriate, keeping in mind that POJO field order and `Map` key order are separate concerns.

If you need to sign JSON, do not merely sort keys and assume you have canonical JSON. Use an implementation of a standardized canonicalization rule, such as JSON Canonicalization Scheme (RFC 8785), which covers number and string-escaping rules too. Tree equality does not produce a canonical byte representation.

## 19. Using a JSON Assertion Library for Advanced Rules

`JsonNode` equality handles many cases without extra dependencies. When tests need a readable DSL or flexible rules, consider a specialized JSON comparison library such as JsonUnit or JSONassert.

Potentially useful features:

- Comparing by JSON path.
- Ignoring specified fields.
- Ignoring array order at specific paths.
- Comparing numbers with tolerance or specific numeric rules.
- More detailed diff output.

Read the semantics of comparison modes carefully. A lenient mode may allow extra fields or ignore array order, weakening tests when the contract needs to be strict. Do not enable global ignore modes just to make one test pass.

When you only need to ignore whitespace and object member order, Jackson tree comparison is usually simpler and clear enough.

## 20. Common Pitfalls When Comparing JSON

### 20.1. Comparing Raw Strings in Every Test

Tests fail due to indentation, newlines, or property order even when the data matches. Parse into `JsonNode` and compare structurally.

### 20.2. Ignoring Array Order Indiscriminately

Arrays may represent workflows, priority order, or history. Only normalize arrays when the contract specifies order does not matter.

### 20.3. Failing to Distinguish Null from Missing

A `null` field and an absent field can carry different meanings. Use `has()`, `hasNonNull()`, `isNull()`, and `isMissingNode()`.

### 20.4. Comparing Numbers via `asText()`

This can make numbers and strings look alike. Check `isNumber()`/`isTextual()`, then use `decimalValue()` or an appropriate numeric type.

### 20.5. Using `BigDecimal.equals()` While Ignoring Scale

`BigDecimal.equals()` accounts for scale. If you care only about numeric value, use `compareTo()`.

### 20.6. Ignoring Extra Fields in Contract Tests

If the expected tree is only a subset or the test runs in lenient mode, a serializer could accidentally expose sensitive fields undetected. Use full-tree equality for contract tests.

### 20.7. Testing Only Round-Trips

The serializer and deserializer can misinterpret the contract consistently. Test each direction independently using expected JSON and expected domain values.

### 20.8. Not Checking for Duplicate Keys

Once parsed into a tree, duplicate keys may already have been resolved. Enable strict duplicate detection if duplicate keys are prohibited in input.

### 20.9. Using Overly Broad Normalization Helpers

A helper that automatically strips nulls, sorts all arrays, or drops unknown fields can hide real bugs. Every normalization rule must tie directly to a specific contract.

### 20.10. Using Structural Equality for Canonical Byte Requirements

Two equal trees do not imply identical strings or bytes. If digital signatures or hashes depend on bytes, use standard canonicalization and separate byte comparison.

## 21. Sample Test Suite for a JSON Contract

Consider a response with a dynamic `requestId` field, a contract-ordered `lines` array, and an `amount` compared by decimal value:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class OrderResponseJsonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void writesStableOrderContract() throws Exception {
        OrderResponse response = createResponse();

        String json = mapper.writeValueAsString(response);
        JsonNode actual = mapper.readTree(json);
        JsonNode expected = mapper.readTree("""
                {
                  "orderId": "ORD-42",
                  "status": "PAID",
                  "amount": 1250.50,
                  "lines": [
                    {"code": "P-1", "quantity": 2},
                    {"code": "P-2", "quantity": 1}
                  ],
                  "requestId": "ignored-in-this-assertion"
                }
                """);

        ObjectNode expectedComparable = expected.deepCopy();
        ObjectNode actualComparable = actual.deepCopy();

        expectedComparable.remove("requestId");
        actualComparable.remove("requestId");

        assertEquals(expectedComparable, actualComparable);

        JsonNode amount = actual.path("amount");
        assertTrue(amount.isNumber());
        assertEquals(
                0,
                new BigDecimal("1250.50").compareTo(amount.decimalValue())
        );

        assertTrue(actual.path("lines").isArray());
        assertEquals("P-1", actual.at("/lines/0/code").textValue());
        assertEquals("P-2", actual.at("/lines/1/code").textValue());
    }
}
~~~

This illustrates combining full-tree equality—after deliberately removing a dynamic field—with dedicated assertions for numeric semantics and array ordering. In production tests, a helper can accept a fixed list of ignored fields and check the root node type before casting to `ObjectNode`.

Do not copy the same field-ignoring helper blindly to every endpoint. A response might still need verification that `requestId` is present and properly formatted even if its value varies. Assert those requirements explicitly before or after the normalized comparison.

## 22. Normalizing JSON Before Comparison: Do It Intentionally

Normalization converts two representations to a shared convention before comparison. Reasonable normalizations when permitted by the contract include:

- Removing auto-generated timestamp fields from the main comparison and checking their format separately.
- Sorting an array defined as an unordered set by a stable key.
- Comparing numbers with `BigDecimal.compareTo()` for monetary fields.
- Normalizing Unicode to NFC if mandated by the contract.
- Converting timezones to UTC if the contract defines instants in UTC.

Normalizations you should not apply arbitrarily:

- Removing all null fields.
- Removing all fields absent from expected.
- Sorting all arrays.
- Converting all numbers to strings.
- Trimming all strings.
- Converting all missing fields to null.

Those operations can erase differences that real consumers actually observe. Normalization helpers should be named after their contract, such as `normalizeUnorderedPermissions()`, rather than a generic `normalizeJson()` function with no clear policy.

## 23. A JSON Tree Is Not Canonical JSON Text

Once parsed, `JsonNode` holds the data structure for comparison. It does not preserve exact original formatting:

- Whitespace and newlines are stripped.
- Object member order is not part of the comparison.
- Escape sequences are decoded.
- Numeric literals may be parsed into numeric nodes.
- Comments are not standard JSON and do not appear in the tree.
- Duplicate keys may be resolved by the parser before tree construction.

Therefore, tree equality fits semantic verification. It does not prove two files are byte-identical, preserve source formatting, or generate signatures over original text.

If raw input must be retained for auditing, store the original bytes/string alongside the parsed result. If canonical output is required, use a separate canonicalization process and test against the chosen standard.

## 24. Workflow for Writing JSON Comparison Tests

When testing Jackson output or input, you can follow these steps:

1. **Define the goal:** Are you testing JSON semantics or byte/text formatting?
2. **Write clear expected JSON:** Use text blocks for readability.
3. **Parse expected and actual:** Use the same appropriate parser policy.
4. **Compare the full tree:** Use JUnit `assertEquals` on `JsonNode` when the contract requires full precision.
5. **Check intentional differences:** Array order, numeric precision, null/missing, and dynamic fields.
6. **Use JSON Pointer for subtrees:** Avoid repetitive nested path traversal code.
7. **Normalize only per contract:** Never ignore fields or sort arrays globally.
8. **Check duplicate keys:** Enable strict detection on inputs if duplicate keys are forbidden.
9. **Separate serializer and deserializer tests:** Avoid relying solely on round-trip tests.
10. **Use separate text/byte comparison:** Only when ordering, whitespace, or canonical bytes are genuinely required.

## 25. Choosing the Right Approach by Goal

| Testing goal | Appropriate approach |
|---|---|
| Ignore whitespace and object member order | Parse to `JsonNode` and call `assertEquals` |
| Verify full response contract, including extra/missing fields | Full-tree equality |
| Verify a single field or subtree | JSON Pointer or direct assertion |
| Verify `null` differs from missing | `has()`, `hasNonNull()`, `isNull()`, `isMissingNode()` |
| Verify JSON types | `isTextual()`, `isNumber()`, `isBoolean()`, `isArray()`, `isObject()` |
| Array with business ordering | Tree equality by index |
| Array defined as a set by contract | Normalize by key or compare `Set`/`Map` with duplicate checks |
| Decimals by mathematical value | `decimalValue()` and `BigDecimal.compareTo()` |
| Ignore dynamic fields | `deepCopy()`, remove specific fields, and assert separately if needed |
| Detect duplicate object keys | `StreamReadFeature.STRICT_DUPLICATE_DETECTION` |
| Verify byte format or canonical signature | Standard canonicalization or separate byte comparison |
| Test both write and read directions | Serializer contract test, deserializer behavior test, and supplementary round-trip |

## 26. Conclusion

JSON is a data structure, so most Jackson tests should compare structures rather than raw strings. Parse expected and actual payloads with Jackson into `JsonNode` and use equality to ignore whitespace, escape presentation, and object member order while still checking values, node types, and array order recursively. For arrays defined as sets, normalize by business key at the specific path; for numbers compared mathematically, use `BigDecimal.compareTo()`; for dynamic fields, remove them from a tree copy and assert them separately if required by the contract.

Always distinguish `null` from missing, strings from numbers, objects from arrays, and meaningful array order from unordered sets. Full-tree equality suits strict contract tests; JSON Pointer and field-level assertions suit focused tests. Enable strict duplicate detection when duplicate keys are disallowed, separate serializer tests from deserializer tests, and compare strings/bytes only when textual formatting or canonical bytes are genuinely part of the contract.
