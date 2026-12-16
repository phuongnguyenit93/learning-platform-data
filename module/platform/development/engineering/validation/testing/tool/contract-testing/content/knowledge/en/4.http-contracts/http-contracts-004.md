# JSON Objects, Nested Properties, and Additional Fields

In Java/Spring systems, an HTTP API often returns JSON composed of multiple nested objects. For example, an endpoint fetching an order provides buyer details, shipping address, total amount, and product line items. One consumer may need only `order.id`, `shipping.address.city`, and `total.currency`; another consumer needs all line items. When the provider adds a new field or reorganizes the JSON structure, the crucial question in contract testing is: **can the existing consumer still read and process the data it depends on?**

This lesson belongs to the **HTTP Contracts** chapter, focusing on how to describe JSON objects, nested property paths, and additional fields in contracts. Examples use Java/Spring together with Pact, Pact Broker, and Spring Cloud Contract, from writing consumer expectations and verifying provider responses to managing changes in CI/CD.

## 1. What Contract Boundaries Does a JSON Response Have?

Suppose `orders-api` exposes endpoint `GET /orders/ord-42`:

```http
GET /orders/ord-42 HTTP/1.1
Accept: application/json
```

Sample response:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "buyer": {
    "id": "cus-7",
    "displayName": "Lan"
  },
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "postalCode": "100000"
    },
    "method": "STANDARD"
  },
  "total": {
    "amount": 199.50,
    "currency": "VND"
  },
  "lines": [
    {
      "sku": "SKU-1",
      "quantity": 2
    }
  ],
  "traceId": "tr-123"
}
```

This is a **root JSON object** containing scalar properties (`id`, `status`), object properties (`buyer`, `shipping`, `total`), and an array (`lines`). Inside the `shipping` object is another object `address`. A consumer may use only a subset of this structure.

For instance, `checkout-service` needs order status and currency, whereas `shipping-service` needs the destination city. Do not assume both consumers depend on `traceId` or `buyer.displayName`. A good contract describes **the observable and used portion of the interface**, rather than blindly copying every field present in a response at a single point in time.

### Distinguishing JSON structure from field location

| JSON path | Value type in example | Meaning for the contract |
|---|---|---|
| `$.id` | String | Order identifier |
| `$.status` | String | Business status |
| `$.buyer` | Object | Buyer information group |
| `$.buyer.id` | String | Property inside the `buyer` object |
| `$.shipping.address.city` | String | Three-level nested property |
| `$.total.amount` | Number | Monetary amount |
| `$.total.currency` | String | Currency code |
| `$.lines` | Array | List of line items |
| `$.lines[0].sku` | String | SKU of the first element |
| `$.traceId` | String | Tracing metadata |

The `$` symbol represents the root object in JSONPath expressions. `$.shipping.address.city` points to a specific location. If the provider moves `city` from `shipping.address.city` to `shipping.city`, the field name `city` still exists, yet **the path has changed**; a consumer reading the old path can break.

## 2. Contracts Are Described from Consumer Needs

Under consumer-driven contract testing, `checkout-service` might depend only on:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "total": {
    "currency": "VND"
  }
}
```

This is an **expectation template**, not necessarily the entire response the provider must return. The provider may also return `buyer`, `shipping`, `lines`, and `traceId`. Under Pact's standard response matching rules, extra keys from the provider are accepted as long as the keys and values described in the pact still match.

Distinguish three cases:

1. **Fields required by the contract:** must be present and satisfy the declared matcher or value.
2. **Fields not mentioned in the contract:** normally do not affect Pact provider response verification; however, consumer logic or JSON decoders may still be affected.
3. **Business-optional fields:** may appear or be absent according to a specific rule. That rule must be tested with appropriate scenarios; it cannot be inferred simply by omitting the field from a pact.

A minimal mock response can still let client tests confirm required fields, yet it does not automatically prove the client tolerates every real-world JSON variation. When tolerance for extra fields is an important requirement, directly test how the client decodes payloads containing additional fields.

## 3. Matching JSON Objects in Pact JVM

Pact JVM allows the consumer to declare JSON response structure using `PactDslJsonBody`. The following example uses JUnit 5 and Pact consumer tests to describe both flat fields and nested objects:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order")
                .method("GET")
                .path("/orders/ord-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("id", "ord-42")
                    .stringValue("status", "CONFIRMED")
                    .object("total")
                        .decimalType("amount", 199.50)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "confirmedOrder")
    void canReadConfirmedOrder(MockServer server) {
        OrdersClient client = new OrdersClient(server.getUrl());

        OrderSummary summary = client.findSummary("ord-42");

        assertEquals("CONFIRMED", summary.status());
        assertEquals("VND", summary.currency());
    }
}
```

This is an illustrative Pact JVM/JUnit 5 snippet; imports, dependencies, and `OrdersClient`/`OrderSummary` depend on actual project structure. Meaning of each element:

- `@Pact(consumer = "checkout-service")` declares the API consumer; `@PactTestFor(providerName = "orders-api")` identifies the provider.
- `given(...)` names the data state the provider must prepare during verification.
- `uponReceiving(...)` describes an interaction in terms of consumer behavior.
- `object("total") ... closeObject()` specifies that `total` is an object containing the properties of interest to the contract.
- `stringType("id", "ord-42")` matches a string type and uses `ord-42` as an example value.
- `stringValue("status", "CONFIRMED")` asserts the exact `CONFIRMED` value for this scenario.
- `decimalType("amount", 199.50)` expresses a decimal number type expectation rather than locking to one fixed total amount.
- The consumer test points the real client to the Pact mock server, thereby verifying both the request and how the client reads the response.

Note: Java distinguishes numeric types, whereas JSON has only the `number` value type—there is no JSON `BigDecimal` or `Double` type. Numeric matchers should accurately reflect boundary JSON requirements; verifying financial precision is a separate concern of business logic and monetary representation.

### 3.1. When multi-level nested objects are needed

If the consumer needs `shipping.address.city`, the body can be extended:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("id", "ord-42")
    .object("shipping")
        .object("address")
            .stringType("city", "Ha Noi")
        .closeObject()
    .closeObject();
```

The contract expresses that:

- The root object has a `shipping` field of type object.
- Inside `shipping` is an `address` field of type object.
- Inside `address` is a `city` field of type string.

If the provider changes `address` to a string, returns `shipping: null`, removes `address`, or moves `city` elsewhere, the response no longer satisfies the described path.

If the provider adds `shipping.address.postalCode` or `shipping.address.country`, those properties normally will not cause Pact response matching to fail when the contract only declares `city`. This is the basis enabling providers to evolve APIs additively without forcing all consumers to update contracts immediately.

## 4. How Are Additional Fields Interpreted?

An **additional field** is a property present in the actual JSON that does not appear in the corresponding object section of the contract. For example, the contract cares about:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi"
    }
  }
}
```

While the provider returns:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "postalCode": "100000",
      "country": "VN"
    },
    "method": "STANDARD"
  },
  "updatedAt": "2026-01-15T09:30:00Z"
}
```

The fields `postalCode`, `country`, `method`, and `updatedAt` are additional relative to the expected template. Under Pact's typical response matching, the provider may return these extra fields provided the parts declared in the contract still match.

### 4.1. Responses and requests do not share the same assumption

Do not apply the "ignore undeclared fields" rule to every side of an HTTP contract. In Pact, response matching usually allows extra keys beyond the template; **request** matching can be stricter, because the request is data sent by the consumer and the provider is entitled to react differently when unexpected keys/headers appear. Exact matcher behavior also depends on the Pact specification version and body type.

Therefore, when a consumer POSTs an object to a provider, describe the exact fields the client sends, even if the provider later accepts additional optional properties. A change in the request body can alter provider routing or business processing; safety cannot be inferred solely from response matching rules.

### 4.2. "Fields can be added" does not mean "every consumer is safe"

Provider verification may pass while a real consumer still fails if its decoder rejects unknown fields. For instance, a Jackson DTO configured with `FAIL_ON_UNKNOWN_PROPERTIES = true` will reject JSON containing extra fields. Conversely, many Spring Boot/Jackson configurations ignore unknown fields; exact behavior must be verified in the application.

You can make DTO extensibility explicit:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderSummaryDto(
    String id,
    String status,
    TotalDto total
) {}

public record TotalDto(
    BigDecimal amount,
    String currency
) {}
```

The `@JsonIgnoreProperties(ignoreUnknown = true)` annotation instructs Jackson to ignore undeclared properties on `OrderSummaryDto`. If a nested object such as `TotalDto` may also receive additional fields, ensure unknown-property handling also applies to that nested type.

Contract tests should check the fields the consumer uses, while decoder unit/integration tests should include at least one payload with unknown fields at both the root and nested object levels if client tolerance is required. Passing Pact verification does not replace testing decoder configuration.

### 4.3. Adding fields can carry risks beyond compatibility

A new field can expose personal data, bloat response size, or cause a consumer to pick the wrong property. Thus, "Pact does not fail when a field is added" speaks only to one technical compatibility layer. The provider team must still review access controls, sensitive data, payload size, and business contracts before adding fields.

## 5. Required, Missing, Null, and Empty Are Four Different Cases

When working with nested objects, a common mistake is treating an absent field, a `null` field, an empty string, and an empty object as the same thing. They are different:

| Response | Syntactic meaning | Risk to consumer |
|---|---|---|
| `{}` | No properties | Accessing a required field may fail |
| `{"shipping": null}` | Field present with null value | Consumer may hit a null dereference |
| `{"shipping": {}}` | Field is an empty object | Object exists but child properties are missing |
| `{"shipping": {"address": null}}` | `shipping` is an object, `address` is null | Nested structure lost at `address` level |
| `{"shipping": {"address": {"city": ""}}}` | `city` is an empty string | Right type, potentially invalid meaning |
| `{"shipping": {"address": {"city": "Ha Noi"}}}` | Full path with a value | Satisfies many string-type expectations |

If an interaction requires `shipping.address.city` to exist as a string, any response missing an object at any level fails that expectation. Yet a `stringType` matcher only enforces string type; if business logic requires a non-empty city, add a value constraint or appropriate format matcher.

Do not express an optional field by simply omitting it from all contracts if the consumer behaves differently when the field is present versus absent. Instead, create interactions representing each branch:

- An order with a shipping address.
- An in-store pickup order with no shipping address.
- An order with an address where postal code is not yet provided.

Some DSLs have matchers for nullable or optional values, though exact syntax and semantics must be chosen per tool version. When business logic has two distinct handling paths, two explicit interactions are usually easier to understand and debug than one overly generic template.

## 6. Arrays of Objects: Element Count and Item Shape

Order lines in `lines` are a **JSON array**, distinct from an object. Example:

```json
{
  "lines": [
    { "sku": "SKU-1", "quantity": 2 },
    { "sku": "SKU-2", "quantity": 1 }
  ]
}
```

With Pact, distinguish:

1. **Container type:** `lines` must be an array, not an object or string.
2. **Item type:** each item of interest is an object with string `sku` and numeric `quantity`.
3. **Element count:** does the consumer require exactly one item, at least one item, allow empty, or accept any count?
4. **Order:** does the consumer depend on item ordering, e.g., the first line is the primary line?
5. **Additional fields inside items:** the provider may return extra fields like `unitPrice` on each line as long as keys needed by the consumer match.

If you use a single-element example array without configuring a length matcher, the verifier may enforce count or positional matching in ways unsuitable for real lists. Pact DSL provides list matchers such as `eachLike` and variants with minimum length constraints to express a repeating item template. Choose based on real rules, not just test convenience.

Examples of business requirements:

| Consumer need | Appropriate matcher design |
|---|---|
| List can be empty | Have an interaction for an empty array; test consumer's empty handling branch |
| List has at least one line | Use an item matcher with a minimum length |
| Consumer uses only `sku`, `quantity` | Do not force `unitPrice` and other metadata onto every item |
| Order has business significance | Verify order or sorting rules with suitable tests |
| Consumer needs an exact line count | Enforce size when that is an actual API commitment |

An easily missed detail: **allowing extra keys in an object does not automatically mean allowing extra items in an array**. Those are two orthogonal axes of change; array matchers must express exact expectations about element counts.

## 7. Which Changes Are Compatible and Which Break the Contract?

Suppose `shipping-service` reads `shipping.address.city` and `checkout-service` reads `total.amount`, `total.currency`.

| Provider change | Typical impact | Reason |
|---|---|---|
| Add `shipping.address.country` | Usually compatible with older consumers | Paths used by consumers still remain |
| Add `updatedAt` at root level | Usually compatible with Pact response matching | Field outside expected scope |
| Rename `shipping.address.city` to `shipping.city` | Breaking for consumers using the old path | JSON path changed |
| Remove `total.currency` | Breaking for consumers using that field | Required field missing |
| Change `total.amount` from number to string | Breaking for consumers expecting a number | Wrong JSON type |
| Change `shipping.address` to `null` | Potentially breaking | Needed object no longer present |
| Add `tax` object | Usually compatible | Additive data; still check clients and access controls |
| Change `lines` from array to object | Breaking for list-reading consumers | Wrong container shape |
| Append a new element to `lines` | Depends on matchers and consumer logic | Depends on list size/order expectations |
| Change `status` from `CONFIRMED` to `PAID` | Potentially business-breaking | Even though still a string, consumer may branch on values |

Do not infer compatibility merely because JSON remains valid. Contract testing verifies **whether each consumer's expectations are met**, including property paths, data types, critical values, and cardinality rules.

### 7.1. Example of safely refactoring nested objects

The provider wants to move from:

```json
{
  "shipping": {
    "address": { "city": "Ha Noi" }
  }
}
```

to:

```json
{
  "delivery": {
    "destination": { "city": "Ha Noi" }
  }
}
```

Dropping `shipping.address.city` immediately can break older consumers. An expand-and-contract migration path:

1. The provider temporarily returns **both** `shipping.address.city` and `delivery.destination.city`.
2. New consumers adopt the new path; update relevant Pacts or contracts.
3. Provider verification runs against both old and new consumer pacts.
4. Pact Broker records results by version; the pipeline runs `can-i-deploy` for the target environment.
5. Remove the old path only when no active consumer version still depends on it.

This allows gradual transition with evidence of impact. If the provider cannot return both forms because the fields carry different semantics, consider endpoint versioning or a clearly designed compatibility phase.

## 8. Spring Cloud Contract: Nested JSON Paths and bodyMatchers

In Spring Cloud Contract (SCC), the provider team can describe JSON responses using Groovy DSL, generate provider verification tests, and distribute stubs to consumers. Nested structures can be expressed as nested maps:

```groovy
Contract.make {
    description "checkout retrieves a confirmed order"

    request {
        method GET()
        urlPath("/orders/ord-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ord-42",
            status: "CONFIRMED",
            total: [
                amount: 199.50,
                currency: "VND"
            ],
            shipping: [
                address: [
                    city: "Ha Noi"
                ]
            ]
        )
        bodyMatchers {
            jsonPath('$.id', byType())
            jsonPath('$.total.amount', byType())
            jsonPath('$.shipping.address.city', byType())
        }
    }
}
```

In this example:

- `body` provides the structure and example response values.
- Nested map `shipping: [address: [city: ...]]` expresses nested objects.
- `bodyMatchers` uses JSONPath to specify values matched by type at particular paths.
- `status OK()` and `contentType(applicationJson())` specify status code and media type.

Spring Cloud Contract Maven/Gradle plugins and test base classes must be configured properly to generate and run provider tests. Generated stub artifacts can be used via Spring Cloud Contract Stub Runner in consumer tests.

### 8.1. Caution with additional fields in SCC

Pact uses consumer-side response matching rules that normally tolerate extra keys. In Spring Cloud Contract, what happens when a provider returns an extra field depends on the generated test, assertion type, DSL matchers, and framework configuration. **Do not assume every SCC test accepts or rejects additional fields identically to Pact.**

If the provider should be allowed to expand responses without breaking consumers, choose JSON matchers and checks aligned with the API's compatibility policy. If a consumer requires full JSON schema validation, that is a stronger commitment that may intentionally block extra properties.

If a provider serves multiple consumers, each contract group should lock only the fields genuinely needed by its corresponding consumer. Generated stub artifacts must carry consistent versions and be consumed in a controlled way to avoid wrong assumptions about the running provider's responses.

## 9. Pact Broker and Evidence When Adding Properties

Suppose provider `orders-api` adds `shipping.address.country`. Valuable verification is not just checking whether the change compiles, but testing the new provider version against relevant pacts.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy pipeline
    C->>B: Publish pact + consumer version
    P->>B: Fetch pacts to verify
    P->>P: Run provider states and check JSON
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy for target environment
    B-->>D: Evidence-based compatibility result
```

A reliable workflow includes:

1. Consumer CI runs Pact tests with real client code, then publishes the pact with consumer name, provider name, Git SHA/build version, and branch.
2. Provider CI selects relevant pacts, including pacts of consumers deployed in protected environments and new pacts needing verification.
3. Provider CI runs verification against the specific provider build with isolated provider states and fixtures.
4. Verification results are published against the immutable provider version.
5. Before deployment, the pipeline queries `can-i-deploy` with the exact participant, version, and target environment.
6. After successful deployment, record the deployment so the Broker knows which version is running.

Example pre-production check command for the provider:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

If a consumer contract stops matching because the provider removed `shipping.address.city`, verification fails for that specific consumer-provider pair. If the provider only added `country`, pacts not depending on the new field continue passing. Even so, a consumer-side integration test or JSON deserialization test remains valuable to catch unknown-field settings, nulls, and business rules outside pact scope.

`can-i-deploy` relies on published evidence and accurate deployment records. It does not guarantee the entire application works functionally; it evaluates compatibility solely across relationships known to the Broker.

## 10. Isolating Data to Test Nested Objects

A nested JSON contract easily produces false failures when input data changes unpredictably. For example, `shipping.address.city` might be missing because the order fixture lacks an address, not because the provider intentionally changed the API.

Design provider states to be sufficiently specific:

```java
@State("order ord-42 has a shipping address")
void orderHasShippingAddress() {
    orderRepository.deleteAll();
    orderRepository.save(
        new OrderEntity(
            "ord-42",
            "CONFIRMED",
            new AddressEntity("Ha Noi", "100000")
        )
    );
}
```

This illustrates data seeding; entities and repositories must fit the actual project. Perform table cleanup only against an isolated test database. State handlers must establish the exact conditions required by the interaction, run independently, and produce repeatable results.

Things to keep stable:

- **Required objects:** fixtures must populate every level, such as `shipping`, `address`, and `city`.
- **Dynamic values:** timestamps, UUIDs, or varying monetary values should use appropriate matchers or be fixed when business logic requires exact values.
- **Shared data:** avoid later interactions depending on data created by earlier interactions.
- **External dependencies:** use test doubles, isolated environments, or controlled fixtures when the provider fetches addresses or exchange rates from another service.
- **Sensitive data:** use synthetic names, addresses, and IDs; never put real user data into pacts, stubs, or logs.

Also test branches such as absent addresses or empty `lines` arrays if the consumer handles them specially. Do not try to use a single "all-fields-populated" fixture to represent every business scenario.

## 11. Common Failures and Root-Cause Diagnosis

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pact reports missing `shipping.address.city` | Provider deleted or moved path, or fixture lacks object | Compare actual JSON, provider state, and pact path |
| Test passes even though provider added many fields | Pact response matching normally allows extra keys | Check whether consumer reads or rejects unknown fields |
| Consumer throws during deserialization of new response | DTO/mapper rejects unknown properties or type changed | Inspect Jackson settings and test decoding actual payload |
| `total.amount` returns string instead of number | Provider changed serializer/schema | Restore JSON type or version the API transition |
| `shipping.address` is `null` | Data state or domain allows missing address | Split interactions by business branch; clarify required fields |
| `lines` has two items but pact describes one | Array matcher does not match actual cardinality | Choose array matcher per length and item rules |
| Provider verification fails intermittently | Fixture data, clock, or external service fluctuates | Isolate data and fix test conditions |
| SCC generated test fails when response adds a field | Generated assertion too strict or config differs from expectation | Inspect contract DSL, matchers, and generated test |
| Broker reports missing evidence | Pact, verification result, or deployment not published for right version | Check participant name, Git SHA, selectors, and environment |

Do not fix every failure by deleting matchers or allowing any JSON type. If the consumer truly needs `total.currency` for monetary calculations, removing the assertion makes tests green while letting a breaking change slip through. Conversely, locking every response field creates unnecessary coupling between consumers and provider implementation details.

## 12. Practice Exercise: Evaluating a JSON Change

Given `shipping-service`'s contract:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi"
    }
  }
}
```

Suppose the consumer uses `id` and `shipping.address.city` to generate shipping labels. Examine the three response versions below.

**Version A — adding properties:**

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "district": "Ba Dinh"
    }
  },
  "tracking": {
    "enabled": true
  }
}
```

The paths the consumer uses are still present with the right types. Under standard Pact response matching, these new fields can be accepted. Additionally test the client deserializer if the consumer has a policy rejecting unknown fields.

**Version B — moving a property level:**

```json
{
  "id": "ord-42",
  "shipping": {
    "city": "Ha Noi"
  }
}
```

`shipping.address.city` no longer exists. The provider introduced a breaking change for consumers relying on the old path, even though the value `Ha Noi` still appears elsewhere.

**Version C — keeping the name while changing the type:**

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": {
        "name": "Ha Noi",
        "code": "HN"
      }
    }
  }
}
```

The path `shipping.address.city` still exists, yet its value became an object instead of a string. String matchers and clients expecting `String` will fail.

This exercise highlights a concrete checklist: **identify the paths, JSON types, and meaningful values of fields the consumer depends on; then inspect what changed**. A key still existing does not guarantee compatibility if its location or data type changed.

## 13. Checklist for Designing Extensible JSON Contracts

- [ ] Correctly identify consumer and provider, along with consumed endpoints or messages.
- [ ] Clearly distinguish object, array, string, number, boolean, and null in JSON.
- [ ] Record the exact nested field paths the consumer actually uses.
- [ ] Use type or format matchers when the consumer does not depend on example values.
- [ ] Use exact value matchers for critical statuses or business codes.
- [ ] Do not copy the entire response schema into Pact just because the provider returns all fields.
- [ ] Understand how Pact matches **responses** with additional fields and do not apply it mechanically to **requests**.
- [ ] Test Jackson/DTO decoders with additional fields if change tolerance is important.
- [ ] Separate scenarios for absent fields, null, empty objects, and empty values when consumer handling differs.
- [ ] For arrays, clarify element type, length, ordering, and whether extra items are allowed.
- [ ] With Spring Cloud Contract, use nested bodies and body matchers purposefully; inspect generated assertions.
- [ ] Use isolated, reproducible provider states and fixtures for each interaction.
- [ ] Publish pacts and provider verification results under immutable versions, checking `can-i-deploy` before deployment.
- [ ] Follow an expand-and-contract path when renaming paths or changing property types.
- [ ] Never leak sensitive data in new response fields or fixtures, even if adding fields is matcher-compatible.

**JSON objects, nested properties, and additional fields** determine the durability of HTTP contracts. A good contract binds the consumer only to the paths, types, and values it genuinely needs; the provider retains room to add information without breaking integrations. Pact lets you describe and verify expectations from the consumer side; Pact Broker links evidence to versions and deployments; Spring Cloud Contract lets providers generate tests and stubs from contract definitions. Combining proper matcher rules with JSON decoding tests and stable test data is how API-breaking changes are caught directly in CI/CD.
