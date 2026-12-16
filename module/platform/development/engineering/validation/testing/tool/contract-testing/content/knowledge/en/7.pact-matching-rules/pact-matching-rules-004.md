# Matching Nested Objects and Unexpected Properties

An API change that seems harmless is when a provider adds `customer.profile.avatarUrl` to the returned JSON. Another change is when the provider drops `pricing.total.currency`. If contract tests require the response to **match every single property strictly**, the `avatarUrl` field can make tests fail unnecessarily. If tests only check that "the response is an object", missing `currency` can slip through even though the consumer cannot calculate prices accurately.

That is why it is necessary to understand **Pact's matching rules at each level of the JSON tree** and distinguish **properties required by the consumer** from **extra properties the consumer does not require**.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this lesson belongs to the **Pact Matching Rules** chapter, focusing on Pact JVM in Java/Spring; connecting to Pact Broker, provider verification, and how contract testing supports API evolution in CI/CD. Content moves from JSON examples to matchers, consumer tests calling real clients, provider checks, handling matching limitations, and a hands-on exercise. The lesson covers **the contract for a single interaction**, without trying to turn a pact into a replica of the entire API schema.

## 1. Goal: strict on what is needed, flexible on what is not

Suppose `checkout-service` calls `pricing-service` to get a quote:

```http
POST /v1/quotes
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-42",
  "sku": "SKU-42",
  "quantity": 2
}
```

The provider returns:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42",
    "profile": {
      "displayName": "Minh",
      "avatarUrl": "/images/minh.png"
    }
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    },
    "discounts": [],
    "calculatedBy": "pricing-engine-v3"
  },
  "traceId": "req-789"
}
```

Checkout code reads only:

- `quoteId` to link the quote with the payment step;
- `customer.id` to verify the quote belongs to the right customer;
- `pricing.total.amount` to display and compute totals;
- `pricing.total.currency` to identify the currency unit.

It **does not read** `customer.profile`, `pricing.discounts`, `pricing.calculatedBy`, or `traceId`.

The response contract may require only the following:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    }
  }
}
```

This is **an example expected body**, not yet telling the whole story of matching rules. In standard Pact JSON response matching, additional properties not declared by the consumer **are generally accepted**. Yet declared properties must still be present and satisfy type, format, or value rules.

Principle:

> A response contract protects **the part of the interface the consumer depends on**, without forcing the provider to stop evolving parts that do not affect the consumer.

This is different from relaxing everything: if checkout needs `currency="VND"`, checking only that `currency` is a string may be insufficient.

## 2. A JSON object is a tree of paths, not a flat string

JSON objects can contain objects, arrays, or primitive values. In the example above, the important paths take the form:

```text
$
├── quoteId                         string
├── customer                        object
│   ├── id                          string
│   └── profile                     object (unused by consumer)
├── pricing                         object
│   ├── total                       object
│   │   ├── amount                  number
│   │   └── currency                string
│   ├── discounts                   array (unused by consumer)
│   └── calculatedBy                string (unused by consumer)
└── traceId                         string (unused by consumer)
```

When reading matchers, ask questions by **JSON path**:

| Path | Used by Consumer? | Suggested Constraint |
|---|---|---|
| `$.quoteId` | Yes | ID following convention/format |
| `$.customer` | Yes | Object must be present |
| `$.customer.id` | Yes | Value or format consumer needs |
| `$.customer.profile` | No | Do not put in pact just to copy response |
| `$.pricing.total` | Yes | Object must be present |
| `$.pricing.total.amount` | Yes | JSON number; currency rules if needed |
| `$.pricing.total.currency` | Yes | `"VND"` for this interaction |
| `$.pricing.discounts` | No | Ignore if consumer does not read |
| `$.traceId` | No | Ignore if consumer does not read |

**There is no rule that "checking the parent object automatically checks all children".** Merely asserting `pricing` is an object does not prove `total.amount` exists. Likewise, a matcher at `$.pricing.total.amount` does not automatically verify other invariants such as `amount >= 0` unless declared or tested separately.

### 2.1. Paths describe locations, matchers describe conditions

Two parts typically work together:

1. **Expected body:** states the example structure and required fields.
2. **Matching rules:** allow a path to accept values other than the example, such as UUIDs, numbers, strings, or regexes.

For example, `quoteId` might be `Q-202` in the mock but `Q-937` in the real provider. If the contract locks exact `Q-202`, a provider creating a new quote will fail unreasonably; if the consumer only requires the `Q-<digits>` format, a corresponding regex is more suitable.

In Pact JVM, the DSL may support `stringType`, `stringMatcher`, `numberType`/`decimalType`, and object/array APIs. How rules are stored in the pact file also depends on the Pact specification in use. **Do not confuse example values with rules enforced by provider verification.**

## 3. Fundamental rule: requests and responses are asymmetric

One of the easiest things to misunderstand when learning Pact is what happens to **properties outside the expected body**.

### 3.1. For JSON responses

Suppose the expected response is:

```json
{
  "customer": {
    "id": "CUS-42"
  }
}
```

The provider returns:

```json
{
  "customer": {
    "id": "CUS-42",
    "vipLevel": "GOLD"
  },
  "serverVersion": "3.1"
}
```

In typical Pact JSON response matching, the response can be accepted because:

- `customer.id` is still present and satisfies constraints;
- `customer.vipLevel` is an **extra field inside a nested object**;
- `serverVersion` is an **extra field at the root object**;
- the consumer did not require those two extra fields.

This is a mechanism that allows providers to add fields without forcing every consumer to release a new pact.

### 3.2. For JSON requests

The same expected body used on a **request** has a different meaning. The consumer is saying: "Here is the data I will send to the provider". In standard Pact JSON request matching, Pact strictly checks request fields, and **unexpected properties can cause the request not to match**.

For example, the consumer test expects:

```json
{"customerId":"CUS-42"}
```

but the HTTP client code actually sends:

```json
{"customerId":"CUS-42","legacyMode":true}
```

The request can be treated as differing from the declared interaction. If `legacyMode` is actually sent by the consumer, the team must decide whether it belongs to the contract interface rather than deleting it from the expected request for convenience.

**Note:** Matching details depend on Pact specification version, body content, matchers, and transport type. This section describes important defaults of **HTTP JSON request/response matching**; do not apply them mechanically to every matcher or content type.

### 3.3. Comparison table

| Scenario | Provider JSON Response | Consumer JSON Request |
|---|---|---|
| Adding a field at root object | Usually still matches if unconstrained | May fail to match expected request |
| Adding a field inside nested object | Usually still matches | May fail to match |
| Missing a declared field | Mismatch | Mismatch |
| Declared field changes type | Mismatch if rule requires old type | Mismatch if rule requires old type |
| Undeclared field is absent | No issue | Depends on expected request and rules |
| Extra field changes application logic | Pact does not automatically know | Pact does not automatically know; test behavior |

**Extra-key rules do not replace business rules.** If a response contains an extra `secretToken`, Pact response matching may still pass, yet exposing sensitive data can be a critical bug requiring separate security/provider tests.

## 4. Four questions at every object level

When designing a nested response contract, ask in order:

1. **Is the parent object required to appear?** For example, can `pricing` be missing?
2. **Is the parent object allowed to be `null`?** Is `{"pricing":null}` valid?
3. **Which child properties are required?** For example, is `total.currency` necessary?
4. **Are undeclared child properties ignored?** If so, do not accidentally turn them into constraints.

Example table for an expected response having `pricing.total.currency = "VND"`:

| Provider Returns | Expected Outcome | Reason |
|---|---|---|
| `{"pricing":{"total":{"currency":"VND"}}}` | Matches declared part | Correct path and value |
| `{"pricing":{"total":{"currency":"VND","scale":2}}}` | Usually matches | `scale` is an extra field in `total` |
| `{"pricing":{"total":{"currency":"USD"}}}` | Mismatch if exact `VND` expected | Business-dependent value changed |
| `{"pricing":{"total":{}}}` | Mismatch | Missing `currency` |
| `{"pricing":{}}` | Mismatch | Missing `total` |
| `{"pricing":null}` | Mismatch | Parent object became null |
| `{}` | Mismatch | Missing entire `pricing` |
| `{"pricing":{"total":{"currency":null}}}` | Mismatch | `null` is not string `"VND"` |
| `{"pricing":{"total":{"currency":"VND"}},"debug":true}` | Usually matches | `debug` is an extra field at root |

The table assumes the expected body only requires `pricing.total.currency` as described, with no special matching rules altering semantics. If the contract also requires `amount`, the provider must satisfy the condition for `amount` as well.

## 5. Defining nested objects with Pact JVM DSL

Pact JVM provides a DSL to describe a JSON body as a tree. The snippet below illustrates common `PactDslJsonBody` APIs; when applying to a project, use dependencies and syntax matching your pinned Pact JVM version.

```java
PactDslJsonBody expectedBody = new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-202"
    )
    .object("customer")
        .stringValue("id", "CUS-42")
    .closeObject()
    .object("pricing")
        .object("total")
            .decimalType("amount", 125000.50)
            .stringValue("currency", "VND")
        .closeObject()
    .closeObject();
```

This structure is intended to describe:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    }
  }
}
```

Explanation:

- `.object("customer")` enters a nested object; `.closeObject()` returns to the parent object.
- `customer.id` is locked to value `CUS-42` via `stringValue`.
- `pricing.total.amount` is described with a decimal matcher: the provider can return another decimal value and still satisfy the **appropriate type**. If the consumer needs exactly `125000.50` in this scenario, use an exact-value constraint.
- `pricing.total.currency` is locked to `"VND"`, because monetary amounts cannot be interpreted accurately if the unit changes unexpectedly.
- `customer.profile`, `pricing.discounts`, and `traceId` **are omitted from the expected response** because the consumer does not use them.

Crucially, **omitting a field from the expected response does not mean requiring the provider never to send that field**.

### 5.1. Do not be too loose when choosing matchers for child objects

If you replace the entire `pricing.total` with a matcher requiring only an object type (if supported by DSL/version), the contract may no longer protect `amount` and `currency`. If the consumer depends on both, a parent-only matcher is insufficient.

Similarly, `stringType("currency", "VND")` could allow `"USD"` since it is still a string. If serving only the VN market, the right rule must reflect the currency scope supported by the consumer.

### 5.2. Parent is an object, yet child fields can vary

Suppose `customer.id` is any identifier and the consumer only requires a non-empty string. The team can use a regex or format matcher instead of exact `CUS-42`. However, the **non-empty condition** must also be expressed if required: a matcher checking only JSON string does not necessarily forbid `""`.

A meaningful identifier regex example:

```java
.stringMatcher("id", "^CUS-[0-9]+$", "CUS-42")
```

Do not use overly broad regexes like `.*` if the goal is catching empty or malformed IDs.

## 6. Consumer Pact tests must invoke the production HTTP client

A pact describing expected JSON alone is not enough. Consumer tests must pass through the actual deserializer and adapter used in production.

### 6.1. DTOs for only the fields the consumer actually reads

With Jackson and Java records:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record QuoteResponse(
    String quoteId,
    CustomerView customer,
    PricingView pricing
) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record CustomerView(String id) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record PricingView(MoneyView total) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record MoneyView(
    BigDecimal amount,
    String currency
) {}
```

The `@JsonIgnoreProperties(ignoreUnknown = true)` annotation is placed on **each nested DTO** where the consumer needs flexibility toward extra fields.

For example, if the provider adds `pricing.calculatedBy`, Jackson needs to know it can ignore undeclared properties in `PricingView`. Placing `ignoreUnknown` only on `QuoteResponse` and not on child objects makes behavior depend on `ObjectMapper` configuration, and a nested DTO could reject unknown fields.

Do not use `ignoreUnknown = true` unconditionally if the application has valid reasons to reject out-of-schema data. Still, in consumer-driven HTTP response models, **ignoring unused fields** usually avoids coupling to non-breaking provider extensions.

### 6.2. Production HTTP adapter

```java
record CreateQuoteRequest(
    String customerId,
    String sku,
    int quantity
) {}

final class QuotesClient {
    private final RestClient client;

    QuotesClient(String baseUrl) {
        this.client = RestClient.create(baseUrl);
    }

    QuoteResponse create(CreateQuoteRequest request) {
        return client.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

`RestClient` requires Spring Framework 6.1+ (commonly seen with Spring Boot 3.2+). This snippet omits imports and error handling to focus on the contract. Real applications should use production beans and serializer/interceptor configurations, swapping only the provider address when running against the Pact mock server.

### 6.3. Full Pact interaction and test

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class QuotesClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact createQuote(PactDslWithProvider pact) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-202")
            .object("customer")
                .stringValue("id", "CUS-42")
            .closeObject()
            .object("pricing")
                .object("total")
                    .decimalType("amount", 125000.50)
                    .stringValue("currency", "VND")
                .closeObject()
            .closeObject();

        return pact
            .given("SKU-42 is quotable for CUS-42")
            .uponReceiving("checkout creates a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("customerId", "CUS-42")
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuote")
    void parsesOnlyTheFieldsCheckoutNeeds(MockServer server) {
        QuotesClient client = new QuotesClient(server.getUrl());

        QuoteResponse response = client.create(
            new CreateQuoteRequest("CUS-42", "SKU-42", 2)
        );

        assertEquals("Q-202", response.quoteId());
        assertEquals("CUS-42", response.customer().id());
        assertEquals(
            0,
            new BigDecimal("125000.50")
                .compareTo(response.pricing().total().amount())
        );
        assertEquals("VND", response.pricing().total().currency());
    }
}
```

The `quantity` value in the **request** here uses a type matcher and example value `2`. If the client is required to send exactly quantity 2 in this interaction, switch to an appropriate exact-value matcher. This differs from the topic of response extra fields: **both request matching and response matching must reflect what the consumer actually does and needs**.

The test above verifies that the consumer can parse a sample response containing the required fields. Yet because the mock response currently **lacks** `customer.profile` or `pricing.calculatedBy`, this test **does not yet empirically prove** that the client can handle responses containing extra fields. The next section shows how to protect that behavior.

## 7. Testing that the consumer tolerates extra fields at multiple levels

Allowing extra fields in **Pact response matching** and **Jackson client's ability to ignore unknown fields** are **two different questions**.

- Pact can confirm the provider returns constrained fields and accept extra fields.
- The Java consumer may still throw deserialization errors upon encountering extra fields if Jackson is configured to fail on unknown properties.
- Because the Pact mock server usually returns the **example response declared by the consumer**, the consumer test is not automatically tried against every field the provider might add.

### 7.1. Unit test for decoder with unknown fields

A dedicated test can be created for actual DTO deserialization:

```java
@Test
void ignoresFieldsNotUsedByCheckout() throws Exception {
    String json = """
        {
          "quoteId": "Q-202",
          "customer": {
            "id": "CUS-42",
            "profile": {
              "displayName": "Minh",
              "avatarUrl": "/images/minh.png"
            }
          },
          "pricing": {
            "total": {
              "amount": 125000.50,
              "currency": "VND",
              "internalScale": 2
            },
            "calculatedBy": "pricing-engine-v3"
          },
          "traceId": "req-789"
        }
        """;

    ObjectMapper mapper = new ObjectMapper();
    QuoteResponse result =
        mapper.readValue(json, QuoteResponse.class);

    assertEquals("CUS-42", result.customer().id());
    assertEquals("VND", result.pricing().total().currency());
}
```

This test shows that unknown fields at the **root** (`traceId`), in **customer** (`profile`), in **pricing** (`calculatedBy`), and in **total** (`internalScale`) do not break deserialization when annotations are configured correctly.

In a Spring Boot project, prefer the `ObjectMapper` used by the application if it has important Jackson configuration; instantiating `new ObjectMapper()` in the snippet above is only to demonstrate the annotation mechanism.

### 7.2. Testing the adapter with stubs returning extra fields

If the system needs certainty that the HTTP client handles extra fields, create **an HTTP adapter integration test** using WireMock/MockWebServer or an appropriate stub tool, returning JSON with unknown fields and calling the production `QuotesClient`. This test complements the Pact consumer test; there is no need to force the pact response to list fields the consumer does not use.

Another approach is designing a separate Pact interaction with extra fields to test consumer tolerance for expansion. However, putting those fields into a **pact expectation** turns them into provider constraints during verification, contradicting the goal of "not depending on unknown fields". Hence, when the goal is purely testing unknown-field tolerance, **separate unit/integration tests** are usually more appropriate.

## 8. Undeclared objects vs. missing fields are two different matters

Consider the expected response:

```json
{
  "customer": {
    "id": "CUS-42"
  }
}
```

Compare two provider responses:

**Response A – extra property added:**

```json
{
  "customer": {
    "id": "CUS-42",
    "tier": "GOLD"
  }
}
```

**Response B – expected property missing:**

```json
{
  "customer": {
    "tier": "GOLD"
  }
}
```

A usually **matches**, because `customer.id` is still there. B **does not match**, because `customer.id` has disappeared.

Learners easily draw the wrong conclusion: "Pact ignores undeclared fields, so missing fields are fine". In reality, **fields declared by the consumer are usually required in the response**. Requiredness can be adjusted via matchers/optional capabilities when supported by the tool and specification, yet **never assume optional just because it is a JSON response**.

### 8.1. Missing, null, and empty object

Three different values:

```json
{}
```

```json
{"customer": null}
```

```json
{"customer": {}}
```

If the consumer needs `customer.id`, all three fail to provide that path. If the application has a valid branch for "no customer", define semantics and tests separately; do not drop `customer` from the expected body and conclude the provider is forbidden from sending the field.

One concrete Jackson note:

```java
JsonNode root = mapper.readTree(json);

boolean present = root.has("customer");
JsonNode node = root.get("customer");
```

`root.has("customer")` distinguishes a present key from an absent key; `root.get("customer")` returns Java `null` when absent and `NullNode` when JSON has explicit null. If the consumer must distinguish them, preserve that information rather than deserializing directly into a DTO where both may collapse to Java `null`.

## 9. Objects nested in arrays: constraints must reach elements

Real JSON often contains arrays of objects:

```json
{
  "orderId": "ORD-42",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "inventory": {
        "warehouse": "HN-1",
        "reserved": true
      }
    }
  ]
}
```

If the consumer only reads `items[*].sku` and `items[*].quantity`, it does not necessarily need `inventory`. The provider can add `inventory.batchId`, `promotion`, or `metadata` without breaking the consumer.

However, at least three questions must be resolved:

1. **Structural type:** must `items` be an array, with each element an object?
2. **Element count:** does the consumer accept `[]` or must there be at least one element?
3. **Per-element constraints:** must every object have `sku` and `quantity` or only the first sample element?

An `eachLike` matcher in Pact JVM can describe the structure **of each element** and count conditions depending on DSL/specification. Guiding example:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("orderId", "ORD-42")
    .eachLike("items", 1)
        .stringType("sku", "SKU-42")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

This DSL snippet requires checking `eachLike`/`closeObject`/`closeArray` APIs for your pinned Pact JVM version. The key meaning is that matchers must apply to **every matching element**, rather than checking only the first element and ignoring the rest.

### 9.1. Extra fields inside each item

Expected item:

```json
{"sku":"SKU-42","quantity":2}
```

Actual item:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "inventory": {"warehouse":"HN-1"}
}
```

Under corresponding JSON response rules, the extra `inventory` property usually does not break matching. Yet if the second element is missing `quantity`, the per-element matcher must catch it. Element-count conditions remain a **separate** constraint from item structure conditions.

### 9.2. Avoid conflating array matching with object matching

Two arrays:

```json
{"items":[{"sku":"A"},{"sku":"B"}]}
```

and:

```json
{"items":[{"sku":"B"},{"sku":"A"}]}
```

may differ in order. Standard Pact array matchers should not be assumed to mean "order does not matter" unless a corresponding rule applies. If the consumer requires a list sorted by priority, design tests protecting order. If it only needs a set, set logic can be tested at the application layer without locking irrelevant details in the pact.

## 10. Objects with dynamic keys: not every object is a fixed DTO

Another API style returns a map whose property names depend on data:

```json
{
  "exchangeRates": {
    "USD": 25000.0,
    "EUR": 27000.0,
    "JPY": 170.0
  }
}
```

Here `USD`, `EUR`, and `JPY` are **data keys**, not fixed fields like `amount` or `currency`. The consumer might:

- need only one key `USD`;
- iterate the whole map and require every value to be a positive number;
- require the key set to belong to a list of supported currencies;
- need at least one exchange rate.

An expected body with only `USD` does not equate to checking values of all other keys. If the consumer iterates the entire map, matchers must reflect **rules applied to dynamic keys/values**. Capabilities like `eachKey`/`eachValue` or equivalents depend on Pact specification/version; do not assume older Pact JVM versions have every V4 DSL feature.

If the tool cannot express a full business rule, supplement with provider integration tests or consumer unit tests. Do not put every real currency into a pact just to pretend the key list is immutable.

### 10.1. Dynamic map does not mean all fields are optional

An API might require `exchangeRates.USD` while allowing other currencies. In that case, define a dedicated constraint for `USD`, while extra keys are allowed if the application supports them. Conversely, if the consumer must iterate every entry, checking only `USD` leaves the remaining entries unprotected.

## 11. What if unexpected properties must be forbidden?

A business or security requirement sometimes **genuinely wants a closed object**: never return password hashes, internal emails, or another tenant's data.

For instance, the provider must never send:

```json
{
  "customer": {
    "id": "CUS-42",
    "passwordHash": "..."
  }
}
```

If the expected Pact response contains only `customer.id`, the response can still be accepted under standard extra-field policies. Therefore, **you cannot prove a field is forbidden simply by omitting it from the expected response**.

There are two complementary approaches depending on the goal:

1. **Provider integration/security tests** verify that actual HTTP JSON does not contain forbidden keys at the given paths, or contains no keys outside a published allowlist.
2. **A contract/schema validation mechanism capable of enforcing closed-object policies** if the ecosystem supports it and the team truly needs that rule. Do not assume Pact response matchers have a strict-object mode across every version.

### 11.1. Checking that a specific field does not exist

Example with Jackson `JsonNode` in a provider HTTP integration test:

```java
JsonNode root = objectMapper.readTree(responseBody);

JsonNode customer = root.path("customer");

assertTrue(customer.isObject());
assertTrue(customer.has("id"));
assertFalse(customer.has("passwordHash"));
```

`responseBody` must be JSON captured from the **real provider HTTP response** in the test environment, not hand-written JSON. `has(...)` checks whether the key appears, even if its value is null. If a field is forbidden yet the response returns `"passwordHash": null`, the assertion still catches it.

### 11.2. Using an allowlist for a subtree that must truly be closed

If only `id` and `displayName` are allowed inside `customer`:

```java
Set<String> allowed = Set.of("id", "displayName");
JsonNode customer = objectMapper
    .readTree(responseBody)
    .path("customer");

assertTrue(customer.isObject());

Iterator<String> names = customer.fieldNames();

while (names.hasNext()) {
    String name = names.next();
    assertTrue(
        allowed.contains(name),
        "Unexpected customer field: " + name
    );
}
```

This test **does not require both fields to be present**; it only forbids fields outside the list. If both are mandatory, separate presence assertions are needed. When only forbidding `passwordHash`, a strict allowlist can be overly tight and cause test failures when the provider adds a harmless field. Choose the level of checking fitting the policy.

Additional note: forbidding a field at the `customer` level does not automatically forbid sensitive data inside `customer.profile`. When a policy covers an entire tree, recursive checks or appropriate schema validation are needed, not just a single assertion at the root.

## 12. Compatibility when the provider adds, removes, or changes fields

Some common scenarios:

| Provider Response Change | For a Consumer Needing Only `customer.id` and `pricing.total` | Risk |
|---|---|---|
| Add `customer.profile.avatarUrl` | Usually compatible at Pact matching level | Strict Jackson unknown-property settings can still fail |
| Add `pricing.total.taxIncluded` | Usually compatible | Consumer must ignore new fields properly |
| Add `traceId` at root | Usually compatible | Should not lock internal observability fields |
| Remove `customer.id` | Breaking | Consumer lacks ID |
| Change `pricing.total.amount` from number to string | Breaking if consumer needs number | Deserialization/money logic can break |
| Change `pricing.total.currency` from VND to USD | Potentially business-breaking | String type matcher alone is insufficient to catch |
| Change `customer` from object to array | Breaking | Structure no longer fits |
| Change `items` from array to null | Breaking if consumer iterates array | Needs array/presence matcher |
| Add `customer.passwordHash` | Pact may pass yet violates security | Requires separate forbidden-field test |
| Add `metadata` object with unstable keys | Usually does not affect consumers not reading it | Do not put metadata in pact unnecessarily |

Do not label every "field addition" change as unconditionally safe. If the provider adds a field while **simultaneously** altering old fields, the change can still be breaking. If the client uses strict deserialization, extra fields can also cause runtime errors even when response contracts usually pass them.

### Safe extension rules

A common design guideline:

- **Providers may add response fields** without forcing old consumers to use them.
- **Consumers ignore response fields they do not use.**
- **Providers do not remove/repurpose fields consumers still depend on** without a compatibility plan.
- **Consumer requests are described faithfully**, without adding unintended fields or omitting required ones.
- **Sensitive data is controlled separately**, without relying on permissive matching.

## 13. What do provider verification and Pact Broker verify?

The Pact consumer test creates a pact with declared interactions. Provider verification runs the real Spring application to check responses for each interaction, using provider states to set up data.

Provider state example:

```java
@State("SKU-42 is quotable for CUS-42")
void quoteState() {
    testCatalog.reset();
    testCatalog.put("SKU-42", /* valid pricing data */);
}
```

This is a conceptual skeleton: state setup must match Spring code and the data source actually used by the controller. A pact for a successful quote cannot by itself deduce that the provider handles every SKU or error state properly.

The real provider might return:

```json
{
  "quoteId": "Q-937",
  "customer": {
    "id": "CUS-42",
    "segment": "BUSINESS"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    },
    "calculatedBy": "engine-v4"
  }
}
```

If `quoteId` matches the regex, `customer.id` matches, and `pricing.total` satisfies its rules, the extra fields can be accepted. Provider verification does not force the provider to remove `segment` and `calculatedBy`.

### 13.1. What Pact Broker knows and does not know

Pact Broker helps:

1. Consumer publishes pact tagged with application version.
2. Provider fetches matching pacts and publishes verification tagged with provider version.
3. Teams use the compatibility matrix/`can-i-deploy` with appropriate environment data to evaluate deployment readiness.

Yet the Broker can only infer compatibility from **expectations recorded in pacts and available verification results**. If the consumer actually depends on `pricing.total.currency` yet the pact only checks that `pricing` is an object, the Broker cannot automatically detect that missing constraint.

Similarly, the Broker is not a data-leakage analyzer: an extra `passwordHash` response field may not violate pact matching yet must still be blocked by separate security tests or validation.

## 14. Comparison with Spring Cloud Contract

Spring Cloud Contract Verifier can generate provider tests from Groovy/YAML contracts, and Stub Runner serves stubs for consumers. For nested objects, its DSL also needs to express **important paths** and appropriate matchers.

Conceptual response contract example:

```groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/quotes'
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: 'CUS-42',
            sku: 'SKU-42',
            quantity: 2
        ])
    }
    response {
        status 201
        headers {
            contentType(applicationJson())
        }
        body([
            customer: [id: 'CUS-42'],
            pricing: [
                total: [
                    amount: 125000.50,
                    currency: 'VND'
                ]
            ]
        ])
    }
}
```

SCC has its own test generation and JSON matching depending on version, DSL, and matchers. **Do not assume SCC automatically applies the exact same extra-field policy as Pact.** Determine the JSON comparison mode and generated assertions of the exact version used in your project.

Tool differences do not change the design principle: **constrain only what the consumer needs**, yet if the system requires a closed schema or forbids fields, use explicit mechanisms asserting that.

## 15. Practice exercise: Address Management API

`delivery-service` returns JSON:

```json
{
  "shipmentId": "SHIP-42",
  "recipient": {
    "id": "CUS-42",
    "address": {
      "city": "Đà Nẵng",
      "postalCode": "550000",
      "geo": {
        "lat": 16.0544,
        "lng": 108.2022
      }
    },
    "phoneNumber": "0900000000"
  },
  "packages": [
    {
      "weight": 1.5,
      "unit": "kg",
      "warehouseCode": "DN-1"
    }
  ],
  "internalRouting": {
    "algorithm": "v5"
  }
}
```

The consumer displays only `recipient.address.city` and `recipient.address.postalCode`, and reads `packages[*].weight` and `packages[*].unit`. It does not read `recipient.phoneNumber`, `recipient.address.geo`, `packages[*].warehouseCode`, or `internalRouting`.

Answer:

1. Which paths must appear in the response contract?
2. Should `recipient.phoneNumber` be copied into the pact merely because the provider currently returns it?
3. If the provider adds `recipient.address.geo.altitude`, should standard Pact response matching fail?
4. If `recipient.address.postalCode` is dropped, what happens?
5. If another package is missing `unit` yet the matcher only checks the first element, what bug could slip through?
6. If the consumer uses strict Jackson unknown properties, what issue can a response with a new field cause even though Pact provider verification passes?
7. If the API must never expose `recipient.phoneNumber` to this consumer, is omitting the field from the pact enough to prove the security requirement?
8. If the provider changes `packages` to `null`, what test should exist?
9. If the consumer does not rely on package ordering, should ordering be arbitrarily locked?
10. When provider and consumer deploy independently, what evidence does Pact Broker bring into the deployment decision?

**Hint:** Create a minimal expected response with `recipient.address.city`, `recipient.address.postalCode`, `packages[*].weight`, `packages[*].unit`, and any other root fields the application truly needs. Parent objects must exist; array matchers should apply across all elements. Extra fields in responses are generally tolerated, while rules forbidding sensitive fields need dedicated provider integration/security tests. The consumer must have proper deserialization to ignore unused fields.

## 16. Checklist before finalizing matchers for nested objects

- [ ] Traced the JSON paths actually used by consumer code.
- [ ] Identified which parent objects and child fields are required.
- [ ] Distinguished missing fields, JSON `null`, empty objects, and extra fields.
- [ ] Understood that response and request matching handle extra keys differently.
- [ ] Chosen exact value or type/regex matchers per each path's actual requirement.
- [ ] Avoided overly broad object-level matchers that drop checks on necessary child fields.
- [ ] Did not copy the entire provider JSON just because it appears in a sample response.
- [ ] Verified consumer Jackson/DTOs tolerate unknown fields at all necessary nesting levels.
- [ ] Designed matchers for objects inside arrays and appropriate element-count conditions.
- [ ] Distinguished maps with dynamic keys from DTOs with fixed fields.
- [ ] Added dedicated assertions when a field must be **absent** for security or API conventions.
- [ ] Ran consumer Pact tests through the production HTTP adapter.
- [ ] Verified provider with isolated provider states and test data.
- [ ] Tagged pacts and verification results with consumer/provider versions in CI/CD.
- [ ] Evaluated field additions/removals against consumer needs, not merely HTTP `200`.

**Matching nested objects does not mean requiring the entire JSON tree to be immutable.** Pact excels when recording the exact paths a consumer uses while letting unrelated branches continue evolving. Conversely, **unexpected properties** must be understood properly: ignoring extra fields in responses is usually desired flexibility, whereas **forbidding** a field from appearing is a separate requirement that must be explicitly verified.
