# JSON Looks Similar but Differs in Type, Null, or Structure

Two JSON responses can look nearly identical to the naked eye and still be incompatible with the consumer. For example, `125000` and `"125000"` differ only by quotation marks; `null` and an absent field might both appear as "no value" in truncated logs; `[]` and `{}` are both empty yet represent two different data types. In Java/Spring, these differences directly affect Jackson deserialization, DTOs, validation, and business logic.

In **contract testing**, Pact or Spring Cloud Contract compares the actual response against the described expectations. If the contract requires an integer but the provider returns a string, or the consumer expects a nested object while the provider returns an array, verification can fail even though the payload looks plausible at a glance. Conversely, an overly broad matcher can let tests pass while the real client fails to read the data.

This lesson guides you through diagnosing JSON mismatches involving **data types, null, missing fields, objects/arrays, and nested structures**. It covers JSON tokens and Java types, how Jackson maps data, how to design Pact matchers and the Spring Cloud Contract DSL, the workflow for reading mismatch reports, reproducing with minimal payloads, and fixing the exact layer causing the defect. The goal is to distinguish three questions: **is the JSON valid, does the JSON conform to the contract, and can the consumer deserialize/handle it**.

## 1. Valid JSON is not necessarily contract-compliant

JSON syntax allows several value types:

| JSON token | Example | Data type |
|---|---|---|
| String | `"125000"` | String |
| Number | `125000`, `12.5` | Number |
| Boolean | `true`, `false` | Boolean |
| Null | `null` | Null value |
| Object | `{"currency":"VND"}` | Object |
| Array | `["VND","USD"]` | Array |

A response can parse as valid JSON without meeting the contract. For example:

**Expected contract:**

~~~json
{
  "orderId": "ORD-42",
  "totalCents": 125000,
  "paid": true
}
~~~

**Actual provider response:**

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "125000",
  "paid": "true"
}
~~~

Both are valid JSON. However, the types of `totalCents` and `paid` changed from number/boolean to string. A consumer with a DTO containing `Integer` and `Boolean` might fail deserialization, undergo coercion depending on configuration, or exhibit behavior different from the published contract.

**Do not use "parses as JSON" as the compatibility criterion.** The contract also constrains types, structure, business values, and the fields used by the consumer.

## 2. Reading mismatches at the JSON token level

When two payloads differ, compare JSON trees or tokens, not just formatted text.

| Difference | Expected | Actual | Classification |
|---|---|---|---|
| Number/string | `125000` | `"125000"` | Wrong type |
| Boolean/string | `true` | `"true"` | Wrong type |
| Null/missing | `"currency": null` | No `currency` | Different field state |
| Empty string/null | `""` | `null` | Different value and semantics |
| Object/array | `{"id":"I1"}` | `[{"id":"I1"}]` | Wrong structure |
| Array/object | `[]` | `{}` | Wrong container type |
| Nested path | `{"error":{"code":"NOT_FOUND"}}` | `{"code":"NOT_FOUND"}` | Field at wrong path |
| Number representation | `1` | `1.0` | Same JSON number category, but may differ in mapping/precision |
| Case-sensitive key | `"orderId"` | `"orderID"` | Different field name |

JSON object keys are case-sensitive. `orderId` and `orderID` are two distinct keys. In contrast, HTTP header names are case-insensitive, but that rule **does not apply to JSON field names**.

### 2.1. Integers and decimals

JSON has a single number token type; syntactically one can write `1` or `1.0`. However, the consumer may map them into Java `Integer`, `Long`, `BigDecimal`, or `Double` depending on DTO types and mapper configuration. If the contract requires monetary amounts in cents as integers, express the example and appropriate matcher clearly, then verify the consumer receives the right type.

For currency, do not use `double` if calculations require decimal precision. Typically use an integer in the smallest unit (e.g., cents) or `BigDecimal` with defined scale rules. A payload of `12.50` is not equivalent to the string `"12.50"`; changing a number to a string can break arithmetic or validation.

### 2.2. Large values exceeding type limits

A long numeric ID or large monetary amount can exceed `Integer` limits or the precision representable by `Double`. If the value is actually an identifier, consider contracting it as a string. If it is a quantity/total amount, choose `Long` or `BigDecimal` and explicitly bound the value range.

Do not turn a number into a string just to avoid overflow without checking the consumer contract. That is an intentional schema change requiring versioning and client updates.

## 3. Distinguishing missing fields, null, and default values

The following three responses are not synonymous:

~~~json
{ "currency": "VND" }
~~~

~~~json
{ "currency": null }
~~~

~~~json
{}
~~~

- **Present with value:** the field exists and holds a value.
- **Present with null:** the field exists, and its JSON value is null.
- **Absent:** the field is not in the object.

A consumer can handle these three cases differently. For instance, a missing `currency` field might mean the provider does not yet support currency; `null` might mean the order has not yet determined a currency; `VND` is a determined value.

### 3.1. Java DTOs can erase the difference

Example:

~~~java
public record OrderResponse(
    String orderId,
    String currency
) {}
~~~

After deserialization, if `currency` is missing or `null`, the record can receive `null` in both cases. A plain DTO does not preserve whether the field appeared in the JSON.

If business logic needs to distinguish missing from explicit null, represent presence explicitly, use a JSON tree/`JsonNode`, a custom deserializer, or a wrapper type with explicit state. Do not assume `String` or `Optional<String>` automatically preserves all three states across every Jackson configuration.

### 3.2. Primitives and wrappers

| Java field | When JSON field is null/missing | Notes |
|---|---|---|
| `int` | Cannot hold null; may become default value or fail depending on deserialization path/config | Easily masks differences |
| `Integer` | Can be null | Distinguishes null in object, but does not automatically distinguish missing |
| `boolean` | Cannot hold null | Watch out for default `false` |
| `Boolean` | Can be null | Still needs presence logic if missing differs from null |
| `String` | Can be null | Does not distinguish absent from explicit null under default mapping |
| `List<T>` | Can be null or empty | `null` and `[]` are different |
| `Optional<T>` | Mapping depends on modules/configuration | Should not be treated as a general-purpose presence wrapper |

If `paid` is missing and a DTO primitive `boolean` becomes `false`, the consumer might mistakenly treat the order as unpaid. A technical default must not silently become a business decision.

### 3.3. Default values are not a contract

Suppose the provider drops the `retryable` field. The consumer DTO has a default of `false` and the test still passes. Yet the provider may have accidentally omitted a required field. If the contract states the consumer needs this field, Pact/SCC must verify its presence and type; do not rely on DTO defaults to mask errors.

## 4. Null, empty, and absent in collections

Collections frequently produce subtle mismatches:

~~~json
{ "items": [] }
~~~

~~~json
{ "items": null }
~~~

~~~json
{}
~~~

These three forms can mean:

- `[]`: queried successfully, zero elements.
- `null`: collection undetermined or API uses null by convention.
- Absent: field not provided or not part of this representation.

A consumer iterating over `items` can handle `[]` safely, but throw an exception on `null`. If the field is required, the contract should require an array, even when empty. If the field is optional, explicitly define whether absent/null/empty are allowed and how the client must handle them.

### 4.1. An empty object is not an empty array

~~~json
{ "items": [] }
~~~

and

~~~json
{ "items": {} }
~~~

have different container types. A Java `List<Item>` does not deserialize from an ordinary JSON object; Jackson usually reports a mapping error. If the provider changes a collection into a keyed object, that is a schema change:

~~~json
{
  "items": {
    "primary": { "sku": "SKU-1" }
  }
}
~~~

The consumer needs a map type or corresponding DTO. Do not alter the test to "accept any JSON" if the production client only processes arrays.

### 4.2. Distinguishing an array of elements from an object with fields

~~~json
{
  "customer": {
    "id": "C-1"
  }
}
~~~

differs from:

~~~json
{
  "customer": [
    { "id": "C-1" }
  ]
}
~~~

Changing from an object to an array is typically a breaking change for both contract and DTO. If the API needs to support multiple customers, design a new field or a new endpoint/representation version rather than silently changing the type of `customer`.

## 5. Nested structures and JSON paths

When a mismatch report says a field was not found, inspect the entire path from the root.

**Expected:**

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order not found"
  }
}
~~~

**Actual:**

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found"
}
~~~

The `code` value is the same, but the path changed from `$.error.code` to `$.code`. A consumer deserializing into a DTO with an `error` field will fail to read the data as expected.

Another example:

**Expected:**

~~~json
{
  "customer": {
    "address": {
      "city": "Da Nang"
    }
  }
}
~~~

**Actual:**

~~~json
{
  "customer": {
    "address": "Da Nang"
  }
}
~~~

`address` changed from an object to a string. Truncated logs can make this change hard to spot; JSON paths and token types pinpoint it accurately.

### 5.1. Field names and naming strategies

Spring/Jackson can use naming strategies to map Java `orderId` to JSON `order_id` or another format. If provider and consumer use different configurations, the JSON wire format may not match even though the Java DTOs look identical.

Check:

- Whether `@JsonProperty` overrides the field name.
- Whether `@JsonNaming` or an `ObjectMapper` naming strategy is enabled.
- Whether getters/record components have different names from fields.
- Whether mix-in annotations are applied in the test profile.
- Whether generated SCC tests and the production `ObjectMapper` share the same serialization configuration.

The contract must describe the **JSON on the wire**, not internal Java property names.

## 6. Jackson in Spring: why local DTOs look right yet the JSON differs

Spring Boot typically configures Jackson via auto-configuration and customizers. The same DTO can serialize differently if profiles, modules, or `ObjectMapper` instances differ.

### 6.1. Null inclusion during serialization

Example:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record OrderResponse(
    String orderId,
    String currency
) {}
~~~

With this configuration, null properties can be omitted from the JSON during serialization. If the contract requires an explicit null, the response may become absent. If the consumer accepts absent but does not accept null, this also has an effect.

Distinguish class/property annotations from global `ObjectMapper` configuration. Contract tests must run the true production serializer or an equivalent configuration; do not construct a separate manual `ObjectMapper` just for fixtures.

### 6.2. Unknown properties and strict deserialization

A consumer can be configured to ignore unknown fields or fail when encountering unrecognized fields. If a provider adds a new field, lenient consumers are typically more compatible, whereas strict consumers can fail. Check the actual `ObjectMapper` configuration rather than inferring defaults from a different Spring/Jackson version.

### 6.3. Coercion and scalar conversion

Some Jackson configurations can convert numeric strings into numbers or accept other scalar representations. Relying on implicit coercion carries risks:

- The provider changes schema without the consumer noticing.
- Behavior differs between production and test `ObjectMapper` instances.
- Invalid strings fail only for certain values.
- Null/empty strings are handled differently depending on type and config.

If the contract requires a JSON number, require the provider to return a JSON number. Do not treat coercion as proof that two wire types are equivalent.

### 6.4. Date/time and formatting

A timestamp can be an ISO-8601 string, an epoch number, or a multi-component object. These forms are not interchangeable if the consumer uses a specific parser. Specify format, timezone, and precision explicitly in the contract; use format matchers when values are dynamic but format is what the consumer needs.

## 7. Designing Pact matchers for JSON

Pact matching should reflect what the consumer depends on. Choosing overly exact matchers makes tests brittle on dynamic data; choosing overly broad matchers allows the provider to return the wrong schema and still pass.

| Consumer need | Appropriate matcher/expectation |
|---|---|
| Field must be a number | Type matcher for number; if an integer domain is needed, check additional bounds/semantics |
| Field must be a boolean | Boolean type matcher |
| Error code must be exact | Exact string matcher |
| ID varies per request | Appropriate string/type or regex matcher |
| Field is required | Declare the field in expected body and verify the matcher |
| Array contains items of the same shape | Per-element / each-like matcher appropriate for the Pact version |
| Field may be null | Nullable matcher if supported by Pact implementation/spec, or describe separate interactions |
| Field may be absent | Express optionality per matcher/spec; do not equate with nullable |

### 7.1. Pact JVM example: checking types instead of locking dynamic values

~~~java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .integerType("totalCents", 125000)
    .booleanType("paid", true)
    .stringValue("currency", "VND");
~~~

Here:

- `orderId` only needs to be a string if the consumer does not depend on an exact ID.
- `totalCents` must be a number/integer according to the matcher used.
- `paid` must be a boolean.
- `currency` must be exactly `VND` if the consumer only supports that currency.

Exact matcher names and semantics must match the project's Pact JVM/Pact Specification version. If positive integer bounds are needed, a pure type matcher may not express the full business constraint; supplement with appropriate assertions or interactions.

### 7.2. Matchers do not replace deserialization verification

A Pact consumer test needs to invoke the production client so the mock response is deserialized through the real `ObjectMapper`. A DSL declaring `integerType("totalCents")` without the test calling the client method may not verify the application's actual mapping/logic.

### 7.3. Extra fields and strictness

Do not assume Pact matchers always require the response object to have only the declared keys. Object matching typically focuses on expected keys; handling of extra keys depends on matching rules/specification and integration behavior. If the consumer uses a strict schema or fail-on-unknown, test that behavior separately.

Conversely, do not delete an expected key from a Pact just because the provider omits the field. If the client needs that field, fix the provider or update the client/contract intentionally.

## 8. Nullability and optionality in Pact

Nullability and optionality are two distinct concepts:

- **Nullable:** the field appears and its value can be null or a typed value.
- **Optional:** the field may appear or be absent.
- **Required non-null:** the field must appear with a value of the right type, never null.

Illustrative example:

~~~json
{
  "middleName": null,
  "currency": "VND"
}
~~~

If `middleName` is nullable, the consumer can accept null. If `currency` is required, omitting `currency` is a mismatch. Do not deduce that a nullable field is automatically optional, or that optional automatically means explicit null is permitted.

### 8.1. When the library lacks the required matcher

Nullable/optional features can vary by Pact Specification and Pact JVM version. If the current DSL cannot express the exact requirement, safe options include:

1. Using separate interactions for when the field has a value versus null/absent.
2. Upgrading Pact JVM/specification to a version supporting the needed matcher after checking compatibility.
3. Using plugin/schema validation if already part of a managed workflow.
4. Designing the contract so optionality is unambiguous.

Do not hand-write fake matchers or manually edit Pact JSON and treat it as a test-generated contract.

## 9. Spring Cloud Contract: verifying types and structure with the DSL

Spring Cloud Contract describes responses in Groovy or YAML contracts, and the plugin generates provider tests and stubs. JSON response example:

~~~groovy
Contract.make {
    description "Paid order returns numeric total"

    request {
        method GET()
        url "/v1/orders/ORD-42"
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            totalCents: 125000,
            paid: true,
            currency: "VND"
        )
    }
}
~~~

The body here expresses numbers and booleans as JSON native values, unquoted. If the provider returns `"125000"` or `"true"`, the generated provider test should catch the difference according to the contract and test mode.

### 9.1. Type-based matchers

The SCC DSL supports consumer/producer-side matchers depending on contract type and version. Conceptual example:

~~~groovy
body(
    orderId: $(consumer(regex('[A-Z0-9-]+')), producer('ORD-42')),
    totalCents: $(consumer(regex(number())), producer(125000)),
    paid: true
)
~~~

This illustrates matcher syntax; verify the DSL API of the SCC release in use, especially regex and JSON number matchers. The objective is to allow IDs to vary while preserving the types and rules required by the consumer.

### 9.2. Explicit null and absent

If the contract requires a field to hold `null`, describe an explicit null using the appropriate DSL/JSON syntax. If a field is optional, do not simply put `null` into the body and call it optional. A contract body with an absent field and one with a null field express two different responses.

For important structures, use separate contracts for each case handled differently by the consumer. That ensures generated provider tests and stubs represent the exact semantics.

## 10. Testing Java DTOs and ObjectMapper independently

When Pact/SCC reports a mismatch, inspect the JSON response first, then check the consumer DTO. A small unit test with `ObjectMapper` can separate wire-schema errors from mapping errors.

Example:

~~~java
ObjectMapper mapper = applicationObjectMapper;

OrderResponse response = mapper.readValue(
    """
    {
      "orderId": "ORD-42",
      "totalCents": 125000,
      "paid": true
    }
    """,
    OrderResponse.class
);

assertThat(response.totalCents()).isEqualTo(125000);
assertThat(response.paid()).isTrue();
~~~

Use the `ObjectMapper` configured by the Spring application, not another default mapper instance, if the goal is to reproduce production mapping.

If the actual payload has `"totalCents": "125000"`, the test reveals whether mapper coercion accepts it. Even if parsing succeeds, decide based on the contract: if the wire type must be a number, the provider still needs to return a number.

### 10.1. Using JsonNode to verify presence and token type

When you need to distinguish absent from null:

~~~java
JsonNode root = mapper.readTree(payload);

boolean hasField = root.has("currency");
boolean explicitlyNull = hasField && root.get("currency").isNull();
boolean isText = hasField && root.get("currency").isTextual();
boolean isNumber = hasField && root.get("currency").isNumber();
~~~

Note that `has` and `hasNonNull` have different semantics in the Jackson tree model. Use the right node API to check presence; avoid a boolean expression that conflates null and absent when that is what you are investigating.

## 11. Reading mismatch reports by JSON path

The Pact verifier or generated SCC test typically reports expected/actual mismatches. Read them in order:

1. **Interaction:** which request/response is being verified?
2. **Provider state:** which fixture was prepared?
3. **Path:** is the field at root or a nested path?
4. **Expected token/type:** does the contract expect string, number, boolean, null, object, or array?
5. **Actual token/type:** what did the provider actually return?
6. **Presence:** is the field absent or explicit null?
7. **Consumer mapping:** how does the client DTO/mapper accept and process it?
8. **Source:** does the bug lie in the contract, provider serializer, fixture, or consumer expectation?

Example:

~~~text
Mismatch:
  path: $.items[0].quantity
  expected: integer
  actual: string

Interaction:
  a request for an order with items

Provider state:
  order TEST-ORD-42 contains one item
~~~

How to read it: the root object and `items` array may be fine, but the first element has `quantity` as a string instead of a number. Focus on the item mapper/DTO; no need to rewrite the entire contract.

### 11.1. Do not look only at formatted JSON

Pretty printers can make payloads look alike or hide token distinctions in truncated logs. Grab the raw response body or parsed JSON tree from the test harness, preserving exact content-type and encoding. Compare token types and paths before looking at whitespace or formatting.

JSON object member order is usually not a contract factor; neither is whitespace. Do not investigate key ordering before checking types, field presence, and structure.

## 12. Bottom-up diagnostic workflow

When seeing "JSON looks alike yet Pact fails", follow this sequence:

**Step 1 — Grab the exact artifacts.** Confirm the Pact revision or SCC contract source used in the failed run, along with consumer/provider application versions and build IDs.

**Step 2 — Locate the interaction.** Identify the specific request, provider state, and response. Do not use the latest Pact if investigating an older run.

**Step 3 — Extract expected and actual.** Retrieve the redacted response body from the verifier log/test report. Do not use production data.

**Step 4 — Compare JSON tokens.** Check type, null, missing, array/object, nested path, key spelling, and numeric range.

**Step 5 — Inspect the provider serializer.** Review DTOs, Jackson annotations, custom serializers, `ObjectMapper` config, profiles, and content negotiation.

**Step 6 — Inspect the consumer deserializer.** Use the production `ObjectMapper` to parse the payload; check wrappers/primitives, unknown properties, null handling, and custom modules.

**Step 7 — Choose where to fix.** Fix the consumer test/contract source if the contract is wrong; fix the DTO/mapper/handler if the provider is wrong; fix the client/DTO if consumer mapping is wrong. Do not alter matchers to mask a schema regression.

**Step 8 — Re-run the exact test.** Use the same commit, toolchain, profile, fixture, and contract revision; publish new verification results with a new application version if source code changed.

## 13. Common error table and remediation

| Symptom | Possible cause | How to handle |
|---|---|---|
| Expected integer, actual string | Provider serializes number as string or DTO declares `String` | Fix provider DTO/serializer; keep numeric contract |
| Expected boolean, actual string | Boolean value formatted as text | Fix mapper/DTO, avoid silent coercion |
| Expected field missing | Null inclusion, naming strategy, or mapper drops field | Check serialized response and annotations |
| Expected null, actual absent | `NON_NULL` inclusion or custom serializer | Determine whether contract wants null or absent |
| Expected absent, actual null | Provider always serializes null | Check `Include` policy and optionality |
| Expected array, actual object | DTO/map shape changed | Fix schema/provider or version the API |
| Expected object, actual array | Single field turned into a collection | Assess breaking change and migration |
| Nested field not found | Field moved path or renamed | Read JSON path, `@JsonProperty`, and naming strategy |
| Local passes, CI fails | Different `ObjectMapper`/profile/dependency | Compare effective config/toolchain |
| Consumer parse passes yet Pact fails | Coercion masks wire-type mismatch | Keep contract at exact wire type and fix provider |
| Pact passes yet client fails at runtime | Interaction did not call real client or used different mapper | Use production client/`ObjectMapper` in consumer test |
| SCC generated test passes unexpectedly | Overly broad matcher or test did not run | Check generated source and test count |
| Number loses precision | Used `Double` for large numbers/money | Use `Long`/`BigDecimal` or contracted string representation |
| Null turns primitive into default | DTO uses primitive or coercion config | Use wrapper/presence model and validation |

## 14. Designing contracts to be strict yet tolerant of dynamic data

A good contract distinguishes:

- **Required types:** string, number, boolean, object, array.
- **Fixed business values:** status codes, enums, currency if consumer depends on them.
- **Dynamic values:** IDs, timestamps, correlation IDs.
- **Optionality:** required, nullable, or optional.
- **Shape:** field paths, object/array, collection element structure.
- **Constraints:** value ranges, length, format, precision when required by the consumer.

Example order response:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "paid": true,
  "items": [
    {
      "sku": "SKU-1",
      "quantity": 2
    }
  ],
  "note": null
}
~~~

This can be specified as:

- `orderId`: string matcher.
- `status`: exact `PAID` if the consumer branches on status.
- `totalCents`: number/integer and non-negative range.
- `currency`: exact `VND` if the consumer only supports VND.
- `paid`: boolean.
- `items`: array of objects with string `sku` and integer `quantity`.
- `note`: nullable if the API commits to explicit null; optional if the field may be absent; do not conflate the two forms.

Do not exact-match IDs or timestamps just to keep tests stable. Likewise, do not use type matchers for error codes or enums that the consumer needs to match exactly.

## 15. End-to-end example: fixing a number/string mismatch

Consumer contract requires:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": 125000
}
~~~

Provider actually returns:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "125000"
}
~~~

Provider DTO:

~~~java
public record OrderResponse(
    String orderId,
    String totalCents
) {}
~~~

Consumer DTO:

~~~java
public record OrderView(
    String orderId,
    Integer totalCents
) {}
~~~

Steps:

1. Verifier points to `$.totalCents` expected number, actual string.
2. Inspect provider DTO: `totalCents` is currently `String`.
3. Confirm business domain is integer cents within appropriate bounds.
4. Change provider DTO/property to an appropriate numeric type, such as `Long`.
5. Verify the serializer emits a JSON number, not a string.
6. Re-run provider verification against the exact fixture.
7. Publish the verification result with the new provider version.
8. Run environment-specific `can-i-deploy` before rollout.

Do not change the Pact matcher to string if the consumer needs to perform arithmetic on `totalCents`. If the API intentionally wants to transmit numbers as strings to preserve precision or client compatibility, update the contract and consumer DTO intentionally; do not treat it as a harmless technical tweak.

## 16. End-to-end example: null and missing

Consumer contract expects response:

~~~json
{
  "orderId": "ORD-42",
  "currency": null
}
~~~

Provider returns:

~~~json
{
  "orderId": "ORD-42"
}
~~~

Verifier reports missing `currency`. Check:

- Does the provider DTO have a null `currency` field?
- Is Jackson configured to omit nulls during serialization?
- Does the contract truly require explicit null, or is the field merely optional?
- Does the consumer distinguish "currency undetermined" from "provider did not send the field"?

If the semantics are nullable and the field must always appear, fix the serializer/config to emit null or fix the provider response model. If the semantics are optional, update the contract and consumer logic to permit absence. Do not arbitrarily change matchers just to pass the test; decide the semantics first.

One way to check payload before mapping:

~~~java
JsonNode node = objectMapper.readTree(responseBody);

if (!node.has("currency")) {
    throw new AssertionError("currency field is absent");
}
if (!node.get("currency").isNull()) {
    throw new AssertionError("currency must be explicit null");
}
~~~

This assertion fits when the API requires explicit null. If the contract permits both absent and null, the test needs to describe both states rather than enforcing only one.

## 17. Provider state and data must produce the right JSON shape

A provider state can generate a fixture with the wrong types even when database columns are right:

- JDBC projection returns numeric, yet the mapper converts it to `String`.
- Entity field is `Long`, yet DTO mapping calls `toString()`.
- Empty collection is replaced with an empty `Map`.
- Null is omitted by `@JsonInclude`.
- Nested entity is flattened in the response mapper.
- Test fixture lacks child records so array/object differs from expectations.

When a mismatch occurs, inspect the entire chain:

~~~text
Provider state
    ↓
Test fixture / repository
    ↓
Entity or projection
    ↓
DTO mapper
    ↓
Jackson ObjectMapper
    ↓
HTTP response body
    ↓
Pact/SCC matching
~~~

Do not inspect only the database row. Contracts are evaluated on the serialized response/message, so mappers and serializers are part of the path to inspect.

## 18. Checklist before concluding a JSON mismatch

- [ ] Obtained the exact Pact revision/SCC contract and provider build from the failed run.
- [ ] Identified the specific interaction and provider state.
- [ ] Compared raw JSON tokens, not just formatted text.
- [ ] Verified string/number/boolean/object/array types.
- [ ] Distinguished missing, explicit null, empty string, and empty collection.
- [ ] Checked JSON path, field names, and case sensitivity.
- [ ] Checked number range, precision, and scale.
- [ ] Checked Jackson annotations, naming strategy, and actual `ObjectMapper`.
- [ ] Checked primitive/wrapper and DTO null handling.
- [ ] Consumer Pact test calls the production client and uses the real mapper.
- [ ] Pact/SCC matchers protect the right types and business values.
- [ ] Matchers were not relaxed to hide a provider regression.
- [ ] Provider state fixture produces stable and independent responses.
- [ ] After fixing, verification was re-run and published with a new version.
- [ ] Data/logs are redacted; no production payloads used.

## 19. Relationship between Pact, Pact Broker, and Spring Cloud Contract

| Component | Role when investigating JSON |
|---|---|
| Pact consumer test | Creates interactions and matchers reflecting client needs |
| Pact mock server | Returns sample responses to run the real consumer HTTP client |
| Pact artifact | Stores expected status/header/body and matching rules |
| Pact provider verifier | Compares real provider response against the Pact |
| Pact Broker | Stores pact versions and verification results so pipelines coordinate |
| Spring Cloud Contract DSL | Describes request/response, types, and structure to generate provider tests/stubs |
| SCC generated test | Verifies provider response against the contract source |
| Jackson/ObjectMapper | Converts JSON wire format to Java DTOs and vice versa |

Pact Broker does not fix JSON mismatches by itself; it stores contracts and verification evidence. Nor does Spring Cloud Contract automatically make DTOs compatible; generated tests are only meaningful when running against the right provider implementation, base class, test mode, and serializer.

## 20. References

- [Pact — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Boot — JSON](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Jackson Databind](https://github.com/FasterXML/jackson-databind)

Matcher names, nullability, and optional-field behavior depend on the Pact Specification, Pact JVM, and Spring Cloud Contract versions. Cross-check the exact release your project pins; do not copy API examples from another version and assume identical semantics.

**Conclusion:** JSON that looks similar does not mean it satisfies the same contract. Numbers vs. strings, booleans vs. strings, explicit null vs. absent, arrays vs. objects, or fields with the right value at the wrong path can all break the consumer. Read mismatches by JSON path and token type, inspect the full chain from provider state → DTO mapper → Jackson serializer → wire response, and compare against Pact/SCC matchers and the consumer's `ObjectMapper`. Fixing the exact layer introducing the discrepancy, keeping matchers strict enough, and re-running verification with the right version yields reliable compatibility evidence.
