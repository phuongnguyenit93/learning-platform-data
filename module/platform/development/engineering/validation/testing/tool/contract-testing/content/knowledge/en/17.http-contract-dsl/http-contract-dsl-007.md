# Body Matchers and JSON Verification Conditions

An HTTP contract typically verifies **status code**, **headers**, and **body**. For JSON bodies, simply comparing the whole JSON string or copying a sample response into an assertion is insufficient: some fields need exact values, some only need the right type, some are dynamic like IDs/timestamps, and arrays need element-count rules. **Body matchers** express what consumers actually depend on, rather than making tests brittle over unimportant values or so loose that integration-breaking changes slip through.

In the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract, this lesson belongs to the **HTTP Contract DSL** chapter. You will write JSON body expectations for both requests and responses, select exact/type/regex matchers, express array structures and JSONPath, handle null/absent fields, and understand matcher limitations during provider verification and CI/CD design.

## 1. The Problem: One JSON Has Multiple Constraint Levels

Suppose `checkout-app` calls `order-service`:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

Provider returns:

```json
{
  "orderId": "O-700",
  "status": "PAID",
  "createdAt": "2026-12-12T10:15:30Z",
  "total": {
    "amountMinor": 125000,
    "currency": "VND"
  },
  "items": [
    { "sku": "SKU-42", "quantity": 2 }
  ]
}
```

Not all fields require the same conditions:

| JSON field | What does the consumer need? | Matcher/check to consider |
|---|---|---|
| `orderId` | Exact ID of queried order or valid ID format | Exact if tied to path; regex/type if ID varies by state |
| `status` | Enable feature only when `PAID` | Exact `PAID` in this interaction |
| `createdAt` | Parseable ISO-8601 timestamp with offset | Tool-compatible date-time/regex matcher |
| `total.amountMinor` | Integer, not string | Integer type; separate value/range check if business-critical |
| `total.currency` | Consumer computes/displays in VND | Exact `VND` |
| `items` | Has at least one item | Array matcher and min size |
| `items[*].sku` | Domain-formatted SKU | Appropriate string/regex |
| `items[*].quantity` | Valid integer | Integer type + positivity rule if needed |

A good matcher reflects the **data-usage contract**. If the consumer needs exact status `PAID` to continue checkout, replacing it with "any string" loses an important guarantee. Conversely, if the consumer merely displays `createdAt` and does not care about the exact second, hardcoding the timestamp causes false provider test failures.

## 2. Distinguishing Example, Matching Rule, and Assertion

Three concepts often appear together:

1. **Example value**: a concrete value inside the sample body, e.g., `"O-700"`. The Pact mock server uses this example when returning responses to consumer tests.
2. **Matching rule (matcher)**: a condition applied to values the provider actually returns, e.g., "is string", "matches regex", "is integer", "array has at least one element".
3. **Assertion/verification**: the execution outcome when the tool compares actual request/response against declared expectations.

An example body matcher can be expressed as:

```text
Example:
  "orderId": "O-700"

Rule:
  $.orderId matches ^O-[0-9]+$

Actual provider response:
  "orderId": "O-928"

Verification:
  PASS per regex, even though actual does not equal example
```

Note: if the consumer calls `/orders/O-700` and requires the response to return that exact ID, a regex matcher allowing `O-928` can be **semantically too loose**. Request–response correlation must be checked via appropriate conditions, provider state, or supplementary business tests. Matchers do not automatically know that a body value must equal an ID in the path.

## 3. Common JSON Matching Types

| Matcher | Question answered | PASS example | FAIL example |
|---|---|---|---|
| **Equality / exact** | Does value equal expectation? | `"PAID"` = `"PAID"` | `"CREATED"` |
| **String type** | Is value a string? | `"abc"` | `42` |
| **Integer type** | Is value an integer? | `2` | `"2"` |
| **Decimal/number type** | Is value a valid JSON number per rule? | `125.50` | `"125.50"` |
| **Regex** | Does string follow format? | `"SKU-42"` with `^SKU-[0-9]+$` | `"abc"` |
| **Datetime format** | Is string a formatted timestamp? | `"2026-12-12T10:15:30Z"` | `"yesterday"` |
| **Array size/type** | Enough elements? Valid item shape? | Array with 1 valid item | Empty array if min=1 |
| **Null / presence** | Must field be null, present, or allowed absent? | Per agreed schema | Missing field when required |

**Type matching does not check all business bounds.** An integer matcher can accept `-100` even though `quantity` must be positive; a string matcher can accept a new enum status even though the consumer cannot handle it. Likewise, regex checks only strings and cannot prove data was persisted, queried, or linked accurately across services.

### Exact vs Type Example

Given response:

```json
{
  "status": "PAID",
  "quantity": 2
}
```

If both fields are exact-matched, `"status": "CREATED"` and `"quantity": 3` both fail. If rules require only `status` as string and `quantity` as integer, both changes pass even if consumer branching breaks. Therefore, prefer exact constraints on business constants **when specific values govern consumer behavior**.

## 4. Pact JVM: Declaring JSON Bodies and Field Matchers

In a Pact JVM consumer test (illustrative DSL syntax; verify APIs against your project's Pact JVM version), we can describe the response:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("orderId", "O-700")
        .stringValue("status", "PAID")
        .stringMatcher(
            "createdAt",
            "^\\d{4}-\\d{2}-\\d{2}T.*(?:Z|[+-]\\d{2}:\\d{2})$",
            "2026-12-12T10:15:30Z")
        .object("total")
            .integerType("amountMinor", 125000)
            .stringValue("currency", "VND")
        .closeObject();

    return pact
        .given("order O-700 is paid")
        .uponReceiving("read a paid order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(response)
        .toPact();
}
```

In this snippet:

- `stringValue` specifies a string value that must match exactly.
- `integerType` requires a JSON number representing an integer; the sample number gives the mock a meaningful value to return.
- `stringMatcher` creates a regex matcher with an example.
- `object(...)` and `closeObject()` construct nested JSON structures.
- `given(...)` names the provider state so provider verification prepares the order.

The example focuses on body matchers; imports/dependencies and DSL methods matching your Pact JVM version are required. For timestamps, library datetime matchers (when available and suitable) are usually more maintainable than hand-written regexes. The regex here illustrates basic shape, **not a full ISO-8601 validator**, since a simple regex can accept non-existent dates or unintended precision.

### Why Must Pact Consumer Tests Still Call the Real Client?

Merely constructing `PactDslJsonBody` does not verify consumer code. Consumer tests must send requests through the production HTTP client to the Pact mock server, then assert how the client deserializes and uses the response:

```text
OrderHttpClient (production code)
      |
      v
Pact Mock Server -> example response
      |
      v
Consumer assertions -> Pact interaction output
```

Directly instantiating a DTO with `PAID` and asserting does not test HTTP method, URL, headers, JSON mapping, or client behavior. Provider verification happens separately when the provider reads the Pact and runs against its real implementation.

## 5. Request Bodies Also Have Matchers, Not Just Responses

For `POST /orders`, the consumer sends JSON:

```json
{
  "customerId": "C-18",
  "items": [
    { "sku": "SKU-42", "quantity": 2 }
  ],
  "paymentMethod": "CARD"
}
```

The provider needs to know how valid the request must be. For instance:

- `customerId` must match the agreed ID format.
- `items` needs at least one item.
- `quantity` is a positive integer; type matching alone may be insufficient.
- `paymentMethod` belongs to methods currently supported by the provider.

In Pact consumer tests, request body expectations verify **the consumer sends the right request to the mock server**. In Spring Cloud Contract, contract request bodies are used when generated provider tests send requests to the provider and when stub matching accepts requests from consumers. Both tools share the goal of protecting boundaries, though DSL, matching semantics, and test/stub generation differ.

Do not allow arbitrary request bodies simply because the provider currently manages to parse JSON. A request changing `quantity` from number to string can be a breaking change despite the same displayed value.

## 6. JSONPath: Selecting the Right Field and Verification Scope

**JSONPath** is syntax pointing to components within JSON, commonly seen in Spring Cloud Contract `bodyMatchers` and JSON assertion tools:

| JSONPath | Illustrative meaning | Use case |
|---|---|---|
| `$.orderId` | Root `orderId` field | Verify ID |
| `$.total.amountMinor` | Nested field inside `total` | Verify monetary amount |
| `$.items` | Entire `items` array | Verify element count |
| `$.items[0].sku` | First item's SKU | When ordering is part of contract |
| `$.items[*].sku` | SKUs of elements in `items` | Rule applied across items |
| `$.shipping.address.city` | City inside nested object | Verify required field |

Given JSON:

```json
{
  "items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-73", "quantity": 1 }
  ]
}
```

Path `$.items[0].sku` selects a single specific field; `$.items[*].sku` selects multiple fields. Do not confuse:

- A rule for **all existing elements**.
- A rule **requiring at least one element to exist**.
- A rule **requiring element count to equal a concrete number**.
- A rule **requiring element ordering** to matter or not matter.

A rule pointing only to `$.items[*].sku` might fail to catch an empty array, depending on missing-path handling and matcher version. If the consumer requires at least one item, specify minimum size explicitly. Also, JSONPath patterns in SCC do not mean every wildcard behaves identically to Pact array matchers; check semantics per tool and version.

## 7. Array Bodies: Element Shape, Length, and Order

Arrays are the source of many overly rigid or overly loose contract tests:

```json
{
  "items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-73", "quantity": 1 }
  ]
}
```

If a contract exact-matches the entire sample array, it can fail just because the provider returns one extra valid item. If it only checks that `items` is an array without checking elements, the provider can return a broken inner schema.

Distinguish:

1. **Min/max occurrence**: can the array be empty; is item count bounded?
2. **Element shape**: does every item need `sku`, `quantity`, etc.?
3. **Ordering**: is the list sorted according to an API commitment?
4. **Uniqueness**: may `sku` repeat? Check separately if tooling does not support it.
5. **Cross-element constraints**: do item quantities or line totals match summaries? Usually needs extra business tests.

### Pact DSL for Minimum Array

An illustrative structure using Pact JVM's array matcher:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringMatcher("sku", "^SKU-[0-9]+$", "SKU-42")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

`minArrayLike` expresses an array with at least one element where each element conforms to the declared rules. Exact DSL chaining/overloads, example counts, and return types of `closeObject()/closeArray()` must match your Pact JVM version. Do not treat this illustrative snippet as evidence of tests already run in a project.

### Ordered and Unordered Arrays

If the API promises transactions sorted newest-first, ordering is part of the contract. If the provider only promises "a list of addresses", ordering may not matter and consumers should not rely on the first element. Pact array matching, list assertions, and unordered matching libraries have differing semantics; **do not assume `eachLike` or `minArrayLike` verifies business sorting**. Test sorting at the service/API level or with suitable assertions when consumers depend on it.

## 8. Present, Absent, `null`, and Optional Fields

JSON distinguishes these cases:

```json
{ "discountCode": null }
```

```json
{}
```

```json
{ "discountCode": "" }
```

```json
{ "discountCode": "WELCOME" }
```

These are four different structures, not necessarily sharing the same meaning. With Java DTOs, deserialization can produce `null` for both a missing field and an explicit JSON `null`; consumers need a deterministic strategy when business semantics require distinguishing them.

### Design Rules

- **Required** fields: must exist per contract, have the right type, and satisfy matching rules.
- **Optional** fields: may be absent, yet if present must be valid; ability to express optionality depends on Pact Specification and DSL version.
- **Explicit `null`**: accepted only when the contract gives `null` meaning; never assume string matchers accept `null`.
- **Empty string**: still a string, though it may violate `non-empty` or format rules.
- **Extra fields**: providers may return extra fields unused by consumers; matcher behavior depends on request/response and configuration. Do not assume all checks are "strict JSON schema".

For JSON responses, consumers should generally constrain only fields they actually use. For requests, providers may require extra fields or reject unknown fields depending on convention; tests must reflect real behavior rather than applying a blanket assumption.

### Avoid Masking Missing Required Fields

If a Java DTO assigns a default value when a field is omitted, consumer tests might PASS even when the provider dropped a required field. Enforce contract matching rules and explicit consumer validation tests when the field is essential.

## 9. JSON Numbers, Money, and Value Bounds

JSON has a single `number` type, without separate "integer" or "double" syntax; matching and deserialization libraries may distinguish integers vs decimals by representation or data type. `2`, `2.0`, and `"2"` must not be treated identically just because they look numerically similar.

For money:

```json
{
  "total": {
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Use integer minor units when the contract adopts that convention. If the API uses decimals, document consistent scale/precision and rounding, typically using `BigDecimal` in Java rather than relying on `double` arithmetic for financials.

| What to protect | Matcher suitable? | Need other tests? |
|---|---|---|
| `amountMinor` is an integer | Integer type | Not if only type is needed |
| `currency` equals `VND` | Exact string | Not if interaction uses only VND |
| `amountMinor >= 0` | Bounded matcher/rule if tool supports | Validation test may be needed |
| `total = sum(items)` | Cannot be inferred from type matcher | Logic/cross-field test needed |
| `amountMinor` matches consumer-sent amount | Cannot be inferred from example | State/request–response relation check needed |

**Type matchers do not protect financial correctness.** If the consumer displays or charges amounts, add explicit business assertions for those interactions.

## 10. Regex, Formatting, and Syntactic Limits

Regex fits strings that need format validation while carrying dynamic values:

```text
^O-[0-9]+$        # illustrative order ID: O-700
^SKU-[0-9]+$      # illustrative SKU: SKU-42
^[A-Z]{3}$        # three uppercase letters, does not check valid ISO currency
```

Overly broad regexes like `.*` or `[a-zA-Z0-9]+` let providers return invalid values while tests still PASS. Overly tight regexes make tests FAIL when providers adopt an agreed format extension.

Important limits:

- `^[A-Z]{3}$` permits `ZZZ`; it does not prove a valid ISO currency.
- Date regexes can match `2026-99-99` unless a validator actually parses calendar dates.
- UUID regexes confirm format without proving the UUID corresponds to a real resource.
- Open-enum regexes do not prove the consumer handles every matching value.
- Anchors, escaping, and matching rules can differ across DSL engines; verify matchers with concrete pass/fail examples.

Prefer domain-meaningful matchers or datetime/UUID/enum helpers when provided and appropriate by tooling. Use regex when textual structure genuinely needs description, not as a substitute for all business checks.

## 11. One Pact Interaction Can Combine Strict and Loose Matchers

Within the same response, check at the right level:

```text
HTTP status:        200             (exact)
orderId:            "O-700"         (exact per provider state)
status:             "PAID"          (exact for paid branch)
createdAt:          ISO-8601 UTC    (format)
total.currency:     "VND"           (exact)
total.amountMinor:  integer         (type; add exact total check if needed)
items:              >= 1 item       (min occurrence)
items[*].sku:       SKU pattern     (regex)
items[*].quantity:  integer         (type plus separate domain constraint)
```

There is no rule that the entire body must be strict or the entire body must use type matching. A useful contract normally **combines multiple matcher types per field**, because consumers depend on different fields to different degrees.

## 12. Spring Cloud Contract Groovy DSL: `bodyMatchers`

Spring Cloud Contract (SCC) can describe HTTP contracts using Groovy DSL to generate provider tests and stub mappings. For JSON, `bodyMatchers` typically combines rules like `byType`, `byRegex`, and `byEquality` attached via JSONPath.

Illustrative contract for creating an order (check API/version and SCC plugin configuration for your project):

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Create an order"

    request {
        method POST()
        url("/orders")
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: "C-18",
            items: [
                [sku: "SKU-42", quantity: 2]
            ],
            paymentMethod: "CARD"
        ])
        bodyMatchers {
            jsonPath('$.customerId', byRegex('^C-[0-9]+$'))
            jsonPath('$.items', byType {
                minOccurrence(1)
            })
            jsonPath('$.items[*].sku', byRegex('^SKU-[0-9]+$'))
            jsonPath('$.items[*].quantity', byType())
            jsonPath('$.paymentMethod', byEquality())
        }
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: "O-700",
            status: "CREATED",
            total: [
                amountMinor: 125000,
                currency: "VND"
            ]
        ])
        bodyMatchers {
            jsonPath('$.orderId', byRegex('^O-[0-9]+$'))
            jsonPath('$.status', byEquality())
            jsonPath('$.total.amountMinor', byType())
            jsonPath('$.total.currency', byEquality())
        }
    }
}
```

In this example:

- `request.body` describes the JSON sent by the consumer.
- `request.bodyMatchers` expresses rules so the stub matches valid requests and tests verify conditions per SCC semantics.
- `response.body` is the sample response generating stubs and serving as the expectation base in provider tests.
- `response.bodyMatchers` describes how generated provider tests evaluate actual values.
- `byEquality()` preserves example values as exact-match conditions for key fields.
- `byType()` checks corresponding shape/type without requiring exact sample values.
- `byRegex(...)` checks string format.
- `minOccurrence(1)` specifies non-empty arrays where occurrence matchers are supported.

**Important note:** `byType` semantics for objects, arrays, and JSON numbers, where response matchers execute, and `minOccurrence` capabilities depend on SCC version. Other DSLs use YAML contracts or differing matcher APIs; the snippet above illustrates structure, not a guarantee every SCC version compiles it verbatim. Keep the plugin and generated test framework aligned on versions compatible with Spring Boot.

### Why Do Request and Response Have Different Verification Directions?

In SCC, provider-side generated tests build requests per contract and send them to the real provider, then assert the response. Stub mappings generated from the contract supply simulated responses when the consumer sends matching requests.

```text
                   CONTRACT DSL
                request + response
                   /       \
                  /         \
   Generated provider test   Stub mapping/artifact
      -> real provider        -> consumer test
      -> verifies response    -> returns example response
```

A properly formatted stub response does not prove the real provider returns that response. Provider evidence exists only when generated provider tests run and PASS against the appropriate implementation. Conversely, provider tests passing do not prove new consumers deserialize and handle every case properly.

## 13. Distinguishing `byEquality`, `byType`, and `byRegex` in SCC

Suppose sample response:

```json
{
  "status": "CREATED",
  "orderId": "O-700",
  "quantity": 2
}
```

Three distinct options:

```groovy
bodyMatchers {
    jsonPath('$.status', byEquality())
    jsonPath('$.orderId', byRegex('^O-[0-9]+$'))
    jsonPath('$.quantity', byType())
}
```

- `status`: only `CREATED` is valid in this interaction; returning `CANCELLED` fails.
- `orderId`: can be `O-700` or `O-701` if matching the regex; **does not verify it equals the ID in the URL**.
- `quantity`: must match the example's numeric type; **does not prove positivity or equality with requested quantity**.

If the consumer needs exact `quantity=2` matching the request, enforce an appropriate constraint or add tests for that relation rather than assuming `byType` guarantees it.

### Response Matchers Can Mask Business Bugs

For example, the provider returns `total.amountMinor=1` instead of `125000`. If the contract uses only `byType()`, verification can PASS. This is not necessarily wrong: the contract may commit only to type while pricing math is checked by separate logic tests. However, if the consumer depends on the exact amount of a created order, the contract should enforce tighter expectations for the known scenario.

Constraint strictness should follow **actual consumer needs**, not how many matchers exist in the DSL.

## 14. Relationships Simple Matchers Cannot Express Alone

A JSON contract sometimes has cross-field constraints:

```json
{
  "requestedQuantity": 2,
  "reservedQuantity": 2,
  "items": [
    { "quantity": 1, "unitPriceMinor": 50000 },
    { "quantity": 1, "unitPriceMinor": 75000 }
  ],
  "totalMinor": 125000
}
```

We can check each field is an integer, the array has elements, and currency is right. Yet the following conditions require separate thought:

- `reservedQuantity` equals `requestedQuantity`.
- `totalMinor` equals the sum of `quantity * unitPriceMinor` across items.
- Response `orderId` corresponds to the request or provider state.
- `expiresAt` is exactly 15 minutes after `createdAt`.
- `status` transitions validly per the order state machine.

Do not claim type/regex matchers can verify all these conditions. You can:

1. Use **exact examples** for scenarios with fixed fixtures when the condition under check is accurately described.
2. Use **unit/integration tests** for service calculations and invariants.
3. Use **consumer orchestration tests** when relationships span multiple APIs.
4. Use **provider states** to set up reproducible data.
5. Use advanced matcher/generator capabilities of tooling if truly needed and version-supported.

Contract tests and business tests complement each other. A Pact interaction should not turn into a test of the entire pricing algorithm, nor should all fields be loosened just to avoid failing when the algorithm breaks.

## 15. Provider State Directly Affects JSON Matchers

In Pact provider verification, an interaction can declare:

```java
.given("order O-700 is paid")
```

Provider-side tests prepare fixtures so that:

- Order `O-700` exists.
- Status is `PAID`.
- Totals and currency are consistent with the scenario.
- Required fields like `createdAt` are validly populated.
- External dependencies are isolated if outside the contract boundary.

Illustrative state handler example (Pact JVM with Spring/JUnit, wiring depends on version):

```java
@State("order O-700 is paid")
void paidOrderExists() {
    fixture.removeOrder("O-700");
    fixture.insertOrder(
        "O-700",
        OrderStatus.PAID,
        125000L,
        "VND",
        Instant.parse("2026-12-12T10:15:30Z")
    );
}
```

If `status` matcher requires exact `PAID` while the fixture inserts `CREATED`, verification fails due to wrong state setup, not necessarily an implementation contract breach. If timestamps are dynamic and matchers check ISO date-time, ensure serialization includes proper offsets; if exact timestamps are needed, inject a fixed `Clock` rather than calling `Instant.now()` directly.

Never let one interaction's provider state depend on an earlier test; never share mutable rows across parallel tests without database/schema isolation. The stricter the matcher, the more accurately fixtures must mirror the scenario.

## 16. HTTP Error Cases Also Need Body Matchers

Contracts are not only for 2xx responses. Consumers may branch on error codes and messages:

```json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order was not found",
  "traceId": "a35e8f"
}
```

For HTTP 404, the consumer might need:

- `code` strictly equal to `ORDER_NOT_FOUND` to distinguish from permission errors.
- `message` as a string for display or logging, not necessarily exact if wording is not an API guarantee.
- `traceId` in the right format for tracing support, without matching one fixed value.

Pact body example:

```java
PactDslJsonBody errorBody = new PactDslJsonBody()
    .stringValue("code", "ORDER_NOT_FOUND")
    .stringType("message", "Order was not found")
    .stringMatcher("traceId", "^[0-9a-f]{6,32}$", "a35e8f");
```

A good error contract describes both the right HTTP status and the fields the consumer needs. Do not turn exact `code` into a string type just because the provider started returning a new error code; that can be a breaking change causing consumer mishandling.

### Testing Invalid Requests

For a POST request missing `customerId`, the contract can describe HTTP 400 with error code `VALIDATION_ERROR` and a `details` structure. Distinguish:

- **Contract interaction**: the consumer actually has to handle this error category.
- **Provider validation tests**: the provider must reject all schema/bound violations (many combinations).

There is no need to create a Pact for every invalid data combination if the consumer does not depend on each variant. Use dedicated validation tests for the provider and Pact for agreements the consumer uses.

## 17. Which JSON Changes Can Be Breaking Changes?

Compare the old contract with a new provider body:

| Provider change | Potential impact | Matcher to review |
|---|---|---|
| `quantity: 2` to `quantity: "2"` | Java consumer expecting number may fail deserialization | Integer type |
| `status: "PAID"` to `status: "SETTLED"` | Consumer branches on unexpected status | Exact or enum policy |
| Drop `total.currency` | Consumer loses currency unit | Field presence / required |
| `items` changes from array to object | Consumer cannot iterate list | Array/element shape |
| `items` becomes empty array | Violates invariant if orders must have >= 1 item | Min occurrence |
| Add field `promotionName` | Often compatible if consumer ignores unknown fields | Extra-field policy |
| Timestamp loses timezone | Consumer fails parsing or misinterprets instant | Datetime format matcher |
| `amountMinor` replaced by floating decimal | Precision or serialization errors | Type and money contract |
| Return `null` instead of required value | Consumer may hit NPE or parse failure | Null vs required |
| Rename `orderId` to `id` | Client cannot find old field | Presence/exact name |

There is no absolute rule that "adding a field is always safe" or "changing an example value always breaks contracts". Conclusions depend on whether consumers actually use the field, matching rules, business semantics, and deserializer configuration. For instance, adding a new enum value can break a consumer using a closed Java enum even though `status` remains a string.

### Choosing Matchers According to Evolution Strategy

If `status` is a closed enum, contracts normally need explicit values for key interactions. If the API declares an open enum, consumers need unknown fallbacks and dedicated fallback tests; Pact's string-type matcher proves only that the body value is a string, not that the consumer handles future enum values.

If the provider adds response fields unused by the consumer, consumers should not be forced to update tests unless the contract defines exact-key objects. For request bodies, providers may enforce policies rejecting unknown fields; test per actual agreement.

## 18. Comparing Pact, Spring Cloud Contract, and Schema Validation

| Aspect | Pact HTTP body matching | Spring Cloud Contract `bodyMatchers` | JSON Schema/validation |
|---|---|---|---|
| Primary goal | Agreement consumer expects from a provider | Contract generating provider tests and stubs | Describing/validating data shape |
| Configuration source | Consumer Pact DSL and Pact file | Groovy/YAML contract DSL | JSON Schema/OpenAPI schema |
| Response example | Mock server returns sample values | Stub artifacts contain sample responses | Schema does not necessarily hold runtime examples |
| Matchers | Exact/type/regex/array/date... per spec/DSL | `byEquality`, `byType`, `byRegex`, JSONPath... | `type`, `required`, `enum`, `pattern`, `minItems`... |
| Real provider check | Pact provider verification | Generated provider tests | Requires wiring validator into tests/runtime |
| Cross-field logic check | Does not guarantee all invariants | Does not guarantee all invariants | Certain structural constraints; does not replace logic |
| Contract versioning | Consumer/provider versions via Pact Broker | Artifacts/versions via build/repository | Requires separate versioning organization |

Choose tooling based on your agreed workflow. Do not bring SCC's `jsonPath(..., byType())` into Pact DSL expecting identical syntax; nor treat Pact `stringType` as equivalent to JSON Schema `type: string` in every context.

Pact typically prioritizes contracts driven by consumer needs, while SCC typically organizes contract sources and generates provider tests/stubs during builds. Both require real consumer tests and provider tests running against real code to create trustworthy evidence.

## 19. Reading Body Matcher Failures When Provider Verification Fails

When a test FAILS, do not immediately loosen the matcher. Classify first:

| Message/symptom | Possible cause | Investigation |
|---|---|---|
| Expected string, got number | Provider changed JSON type | Compare actual body vs API contract; check serializer |
| Regex mismatch | Malformed value, missing offset, or overly tight regex | Compare raw value, pattern, escaping, DSL version |
| Missing key | Provider dropped or renamed field, or wrong state | Compare provider response and fixture |
| Expected array, got object | Provider changed structure | Check endpoint/serialization |
| Array size mismatch | Test missing data or provider returned too few items | Check state, min occurrence, pagination |
| Exact value mismatch | Provider behavior changed or wrong fixture | Check state handler and logic branches |
| Null mismatch | Field null when contract requires value | Check mapping, data, and optional semantics |
| Test PASSES despite wrong amount | Overly broad matcher | Review consumer needs and invariants |
| Test PASSES yet consumer fails parsing | Matcher didn't protect deserializer; response differs from example | Run consumer tests with new/unknown fields |

Example:

```text
JSON path: $.total.amountMinor
Expected: integer
Actual:   "125000"
Reason:   JSON string is not an integer value
```

If the real issue is a type change from number to string, fix the provider or agree on a contract change. Never switch `byType` to `stringType` just to turn tests green if consumers still parse a number.

### Distinguishing Fixture Errors from Contract Errors

An interaction "order is paid" needs provider state setting `PAID`. If the test receives `CREATED`, the provider implementation might be right for the data it saw while state setup is wrong. Verify:

1. Was the provider state handler invoked?
2. Did the fixture create the right record/status/ID?
3. Did the transaction commit so the test HTTP request sees it?
4. Did the test call the right endpoint and provider target?
5. After fixing setup, which rule does the actual JSON still violate?

Only after clarifying should you modify implementation, contract, or fixture. Loosening matchers prematurely weakens breaking-change detection.

## 20. Body Matchers and CI/CD Workflows

In consumer-driven contract testing with Pact:

```mermaid
flowchart TD
    A[Consumer test designs JSON body matchers]
    B[Mock server returns example response]
    C[Consumer client test PASSES]
    D[Publish Pact with consumer version]
    E[Provider verification reads Pact]
    F[Provider state sets up fixture]
    G[Match actual JSON against matching rules]
    H[Publish verification result with provider version]
    I[can-i-deploy evaluates evidence]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Controls to maintain:

- Use **immutable application versions** for consumer and provider when publishing.
- Ensure contract tests actually create interactions, not zero tests.
- Never publish a stale Pact from build cache under a new version.
- Generated provider tests or Pact verification must run against the right provider implementation and fixtures.
- Fail when key Pacts or verification results are missing per release policy.
- Track deployed/released lifecycles so Broker selects contracts of versions actually in use.
- Do not treat `can-i-deploy` PASS as a guarantee of performance, resilience, or business logic outside contract scope.

With SCC, the flow is contract DSL → generated provider tests + stub mappings → provider verification → publish stub artifact → consumer test with stub. Matcher DSL is the source for tests/stubs; never manually edit generated stubs to "fix" a bug without updating the contract.

### Keep Sensitive Data Out of Sample Bodies

JSON examples should use synthetic IDs, test amounts/addresses, and fixed timestamps. Never put real tokens, payment cards, PII, or secrets into Pact files, stub artifacts, or CI logs. If contracts require authentication headers, verify name/scheme/structure per safe test-data principles and use secret stores for live environments.

## 21. Thought Exercise: Choosing the Right Matchers

Consider response:

```json
{
  "id": "R-193",
  "decision": "APPROVED",
  "authorizedAmountMinor": 125000,
  "currency": "VND",
  "authorizedAt": "2026-12-12T10:15:30Z",
  "warnings": []
}
```

The consumer completes checkout only if `decision=APPROVED`, and amount and currency match what was requested. It displays `authorizedAt` and does not interpret `id` details beyond storing it.

| Field | Suggested choice | Reason |
|---|---|---|
| `id` | String + reference-format regex | Value differs across authorizations |
| `decision` | Exact `APPROVED` | Directly controls business branching |
| `authorizedAmountMinor` | Exact `125000` in scenario with deterministic fixture | Consumer must not accept wrong amount |
| `currency` | Exact `VND` | Changing currency alters the transaction |
| `authorizedAt` | Date-time format | Consumer does not need exact second |
| `warnings` | Array, allowed empty | Use matching rule; do not set min=1 if `[]` is valid |

Evaluate three provider responses yourself:

1. `"decision": "DECLINED"`, all other fields valid: **must fail** in the approved interaction because the business branch differs.
2. `"authorizedAt": "2026-12-12T10:15:31Z"`: **can pass** if the rule only requires a valid timestamp and exact instant is not required.
3. `"authorizedAmountMinor": "125000"`: **must fail** if the contract requires a JSON number / exact amount.

If your current contract lets all three responses PASS, matchers may be too loose. If all three FAIL, the timestamp may be unnecessarily locked exact. The right constraint level is determined by consumer needs in that interaction.

## 22. Checklist for Designing Body Matchers in HTTP Contracts

- [ ] Request JSON and response JSON distinguished; clear which side produces and which consumes data.
- [ ] JSON examples carry business meaning without containing sensitive production data.
- [ ] Exact equality used only for values the consumer truly needs exact.
- [ ] Type matchers preserve JSON types, avoiding turning numbers into strings.
- [ ] Regex/format matchers have pass/fail examples and are no broader than the agreement.
- [ ] JSONPath points to exact fields, nesting depths, and wildcard meanings.
- [ ] Arrays define min/max/shape rules and ordering if consumer depends on it.
- [ ] Required, optional, missing, `null`, and empty string fields are distinguished.
- [ ] Nested objects and extra-field policies are understood per tool/spec version.
- [ ] Currency, amounts, and arithmetic rules are not masked by type matchers.
- [ ] New/unknown enum values have compatibility policies and consumer fallback tests when needed.
- [ ] Dynamic IDs/timestamps use suitable matchers while fixtures/`Clock` guarantee repeatability.
- [ ] Cross-field relationships or business invariants have extra tests if matchers cannot express them.
- [ ] 4xx/5xx error responses described if consumers rely on codes/bodies.
- [ ] Pact consumer tests invoke the real client; provider verification runs the real implementation.
- [ ] SCC generated tests and stub mappings come from the same contract revision.
- [ ] CI publishes exact Pact/verification versions; zero tests never treated as success.
- [ ] When verification FAILS, find the real cause before editing or loosening matchers.

**Takeaway:** body matchers explicitly define **which JSONs count as conforming to the contract**, not a way to make every JSON different from the example PASS. Use exact for meaningful values, type/regex/format for dynamic data, array rules for counts and structure, and JSONPath to pinpoint fields under check. Combine these rules with provider states, consumer tests, provider verification, and appropriate business tests to detect integration-breaking changes in Java/Spring without making contract tests brittle or overly permissive.
