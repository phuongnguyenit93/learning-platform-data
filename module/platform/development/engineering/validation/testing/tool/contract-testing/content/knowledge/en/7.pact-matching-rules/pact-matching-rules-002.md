# Exact-Value Matching vs. Type Matching

In the **Pact Matching Rules** chapter, one of the most important decisions is choosing **exact-value matching** or **type matching**. Both approaches check compatibility at the consumer–provider boundary, but they answer two different questions:

- **Exact-value matching:** Does the provider or consumer send/return the **exact agreed value**?
- **Type matching:** Does the field exist at the expected location with an **appropriate value type**, even if the concrete value varies?

With Java/Spring, Pact JVM lets you write matchers in consumer tests, generate Pact JSON, and use that same specification to verify the provider. Pact Broker stores contracts and verification results by version, helping detect integration-breaking changes in CI/CD. Choosing the right matcher determines the quality of evidence: overly strict matchers create false failures when dynamic data changes; overly loose matchers can allow a change that causes the consumer to misbehave.

Goal after this lesson: distinguish exact and type matchers, know how to apply them to requests/responses, read test results, select sensible example data, and explain what each matcher **can** and **cannot** guarantee.

## 1. What does Pact match?

A Pact HTTP interaction typically consists of:

```text
Consumer: checkout-service
Provider: order-service
Provider state: order ORD-42 is paid

Request:
  GET /v1/orders/ORD-42
  Accept: application/json

Expected response:
  HTTP 200
  Content-Type: application/json
  {
    "orderId": "ORD-42",
    "status": "PAID",
    "totalCents": 125000,
    "currency": "VND"
  }
```

The consumer test describes the interaction and then calls the **consumer's real HTTP client** against the Pact mock server. The mock server matches the request the client sent and returns the declared example response. When provider verification runs, Pact sends the corresponding request to the **provider running in the test environment**, then matches the actual response against the rules in the pact.

Thus, the same interaction has two places to pay attention to:

| Stage | Target Being Matched | What Can Be Detected |
|---|---|---|
| Consumer test | Request sent by the real client to the Pact mock server | Wrong method, path, header, field name, type, or request value |
| Provider verification | Provider response against expectations in the pact | Wrong HTTP status, body, type, or field value the consumer relies on |
| Client logic after receiving mock response | Deserialized object and consumer behavior | DTO/codec, enum mapping, consumer error handling if the test actually exercises that code path |

The contract needs to define *where values must be exact* and *where only matching type is needed*. When no flexible matcher is declared for a body value, Pact normally compares against the example value using equality rules. When a type matcher is present, **the example value serves to build the mock response and represent sample data**; the provider does not necessarily have to return that exact example value.

A change in provider code will not be automatically detected by Pact if the corresponding interaction has not been published by the consumer or the provider has not verified that consumer's pact.

## 2. Exact-value matching

### 2.1. Nature

Exact matching requires actual data to equal the value declared in the contract. For instance:

```json
{
  "status": "PAID",
  "currency": "VND"
}
```

If `status` is checked as exact `PAID`, a provider returning `PENDING` will not match, even though both are strings. If `currency` must be `VND`, returning `USD` is likewise incompatible with this **specific interaction**.

Pact JVM provides DSL methods to express that intent, for example:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("status", "PAID")
    .stringValue("currency", "VND")
    .numberValue("totalCents", 125000);
```

In this example, `stringValue` requires the specified string value. `numberValue` describes the specified numeric value. Corresponding DSL methods or JSON literals can be used for other fixed values. Exact API names may differ across Pact JVM versions; the essence of the choice is a **value constraint**.

**Note:** Exact matching is not merely "right type". `"PAID"` and `"paid"` are two different strings; the JSON number `125000` and the JSON string `"125000"` also differ. For JSON numbers, examine the matcher semantics of the Pact version in use; do not rely on textual representation differences if the goal is checking `integer` or `decimal` types.

### 2.2. When should exact be used?

Use exact when **the consumer makes decisions based on a specific value**:

- `status = "PAID"` in the "paid order" interaction.
- `error.code = "ORDER_NOT_FOUND"` if the consumer uses that code to display the right message.
- `currency = "VND"` when the scenario describes a VND transaction and the client must understand the currency unit.
- HTTP status `201 Created` if the client only enters the success branch upon receiving `201`.
- Static request values such as `action = "CONFIRM"` or `channel = "WEB"` if the consumer must send that exact value.
- An agreed query parameter such as `includeArchived=false` when consumer behavior depends on it.

Do not use exact merely because current fixture data happens to have a certain value. `orderId = "ORD-42"`, `createdAt = "2026-12-12T08:00:00Z"`, or `traceId = "trace-001"` may just be sample data. If the consumer accepts other valid values, hard-coding them makes verification fail even though the integration still works.

### 2.3. Exact speaks only to the described scenario

A pact with provider state "order ORD-42 is paid" and expectation `status = PAID` **does not require all orders in the system to have status PAID**. It verifies that the provider returns the right value when the conditions of that interaction are set up.

If the consumer needs to handle `PENDING`, `CANCELLED`, and `PAID`, write interactions appropriate to the scenarios the consumer uses, rather than replacing exact matchers with "any string" and assuming all handling branches are protected.

## 3. Type matching

### 3.1. Nature

A type matcher places a constraint on the **kind of value** rather than every byte or specific value. For example:

```json
{
  "orderId": "ORD-42",
  "totalCents": 125000,
  "refundable": false
}
```

The consumer does not need the provider to always return `ORD-42`; it only needs `orderId` to be a string the client can read. A total-amount field at the integration boundary needs to be an integer; the value can differ across orders. `refundable` needs to be a boolean.

In Pact JVM, this can be written as:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .integerType("totalCents", 125000L)
    .booleanType("refundable", false);
```

The values `"ORD-42"`, `125000L`, and `false` here are **examples**. If the provider returns `orderId = "ORD-99"` (still a string) and `totalCents = 200000` (still an integer), the corresponding type matchers can match. If the provider returns `orderId = 99` or `totalCents = "200000"`, they do not match the type.

Type matchers do not automatically prove that `ORD-99` belongs to the right user, that `totalCents` was calculated accurately, or that `refundable` conforms to business rules. They only check what is described at the boundary.

### 3.2. Commonly used types

| Required Type | Example in Pact DSL | Acceptable | Not Acceptable |
|---|---|---|---|
| String | `stringType("orderId", "ORD-42")` | `"ORD-99"` | `99`, `null` |
| Integer | `integerType("totalCents", 125000L)` | `200000` | `"200000"`, `true` |
| Decimal | `decimalType("rate", 0.15)` | Appropriate decimal-formatted value | String `"0.15"` |
| Boolean | `booleanType("active", true)` | `false` or `true` | `"true"`, `1` |

JSON numbers do not directly carry Java types such as `long`, `BigDecimal`, or `Double`. Pact has matcher rules for integer, decimal, and number; the strictness between integer and decimal representations depends on the matcher kind and Pact version. Prefer `integerType` for data like `quantity` or `totalCents` if the API commits to integer values, and use a decimal matcher when the API actually allows fractional parts.

**Do not use a "same type" matcher to check business conditions.** For example, an integer type does not automatically guarantee `quantity > 0`, cap the total amount, or validate currency unit conversion.

### 3.3. Type matchers still require the field to appear in the right place

Suppose the pact requires `body.order.totalCents` to be an integer:

```json
{
  "order": {
    "totalCents": 125000
  }
}
```

A type matcher at `order.totalCents` **does not** allow the provider to rename the field to `amount` or move it outside `order`. The parent object, path, and field presence remain part of the described structure.

If a field can be absent or `null`, design that case explicitly. Do not assume `stringType` means "string or absent or null"; `null` is not a string. For optional variants that the consumer distinguishes, use appropriate interactions or matching strategies.

### 3.4. Example values still matter in consumer tests

This is an easy point to confuse: type matchers allow the provider to return values different from the example **during provider verification**, whereas the Pact mock server typically sends the **example value** to the consumer test.

Pact DSL example:

```java
.stringType("orderId", "ORD-42")
```

The consumer test can receive `ORD-42` and assert that `OrderClient` reads that ID. The provider can return `ORD-84` when verification runs, provided it satisfies the type matcher and other constraints.

Therefore, an example is not "meaningless data". It must be valid, clear, and able to pass through consumer logic. If the client parses IDs with a special format, the example must follow that format; also add a format matcher or separate test if the format is genuinely an integration commitment.

## 4. Direct comparison of exact and type on a single response

Suppose a pact describes the response when retrieving an order:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND"
}
```

Choose matchers per field as follows:

| Field | Matcher | Why |
|---|---|---|
| `orderId` | Type: string | IDs vary across orders; consumer needs to read an ID |
| `status` | Exact: `PAID` | Provider state is "paid"; client must take the right branch |
| `totalCents` | Type: integer | Total varies; client requires integer type |
| `currency` | Exact: `VND` | Interaction describes a VND order; client uses this unit to display properly |

Several trial provider responses:

| Changed Response | Expected Result | Explanation |
|---|---|---|
| `orderId: "ORD-99"` | Pass | Still a string |
| `orderId: 99` | Fail | Wrong type |
| `status: "PENDING"` | Fail | Does not match exact value |
| `totalCents: 200000` | Pass | Still an integer |
| `totalCents: "200000"` | Fail | String instead of integer |
| `currency: "USD"` | Fail | Wrong exact value for the interaction |
| Missing `totalCents` | Fail | Required field in expected structure is missing |
| Added `deliveryEta` | Usually passes on response | Consumer does not require that field; Pact follows flexible response matching for extra fields |

By default, Pact tends to be **stricter with requests** sent by the consumer and **flexible with extra fields in responses** from the provider. With special matchers or configurations, exact behavior depends on the interaction type and Pact version; do not assume all extra fields or all parts of a body are ignored.

## 5. Complete Pact JVM example: combining exact and type

Here is an illustrative consumer contract test with Pact JVM/JUnit 5. Assume the application already has an `OrderClient` using a real HTTP client and JSON decoder, with a `getOrder(String id)` method returning `OrderSummary`.

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.net.URI;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            // Different from example value is still valid if it is a string:
            .stringType("orderId", "ORD-42")
            // Fixed status for the paid interaction:
            .stringValue("status", "PAID")
            // Total varies by order, but must be an integer:
            .integerType("totalCents", 125000L)
            // The described order uses VND currency:
            .stringValue("currency", "VND");

        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("checkout reads a paid order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsOrderUsingRealClient(MockServer mockServer) {
        OrderClient client = new OrderClient(
            URI.create(mockServer.getUrl())
        );

        OrderSummary result = client.getOrder("ORD-42");

        assertThat(result.orderId()).isEqualTo("ORD-42");
        assertThat(result.status()).isEqualTo("PAID");
        assertThat(result.totalCents()).isEqualTo(125000L);
        assertThat(result.currency()).isEqualTo("VND");
    }
}
```

*Example assumptions:* `OrderClient` and `OrderSummary` are existing application code, not Pact APIs. `@Pact` imports, Jackson/Spring dependencies, and client instantiation need to be added per project. The annotation and matcher structure reflects Pact JVM concepts, while exact setup depends on the library version.

Key takeaways from the example:

1. **Pact DSL declares requirements** at the HTTP boundary: path, method, headers, status, and body matchers.
2. **The real client sends the request** to the Pact mock server, helping catch wrong paths or headers constructed by the consumer.
3. **The mock response carries example values** to exercise the client's deserializer and data-handling code.
4. **Pact JSON stores matching rules** so later provider verification accepts a different `orderId` or total amount, while rejecting a `status` other than `PAID` in this provider state.

Some test authors intentionally turn every field into `stringValue` and `numberValue` because the code looks simpler. That makes the contract brittle against dynamic data. Conversely, turning every field into `stringType` or `integerType` can strip away value guarantees the consumer actually uses.

## 6. Request matching: why more careful consideration is needed?

On the consumer side, Pact checks the **actual request** the application sends to the mock server. Choosing overly loose matchers on requests can hide bugs in the consumer itself.

Suppose the client creates a payment:

```http
POST /v1/payments
Content-Type: application/json

{
  "orderId": "ORD-42",
  "amountCents": 125000,
  "currency": "VND"
}
```

If the test aims to prove the user checks out **order ORD-42**, `orderId` in the request may need to be exact `ORD-42`, because the client sending `ORD-99` is a real bug even though it has the same string type. Using only `stringType("orderId", "ORD-42")` can let a request with `ORD-99` slip through Pact.

For `amountCents`, one must also ask what the consumer needs to prove:

- If the test verifies a sample order totaling **125000 cents**, use exact to catch the client calculating/sending the wrong amount.
- If the amount is dynamically generated and the test scope only protects schema, an integer type can be used; at the same time, a separate unit/integration test is needed to check the amount calculation.
- If the API requires a threshold or non-negative value, a plain type matcher is insufficient. Appropriate constraints or business tests at the right layer are needed.

An illustrative request body:

```java
PactDslJsonBody requestBody = new PactDslJsonBody()
    .stringValue("orderId", "ORD-42")  // must match the order being paid
    .numberValue("amountCents", 125000) // the amount under test
    .stringValue("currency", "VND");
```

Which fields can be type-checked alone must be decided based on consumer logic—not on a habit of "requests use exact, responses use type". Both requests and responses can combine both kinds of matching, but **constraints must be tied to the consequences of change**.

For URLs, `/v1/payments` is a fixed path so it can be exact. A path containing a varying ID can use path-matching mechanisms if truly needed; when doing so, still ensure the consumer puts the right ID in the right place. A type matcher for a JSON field does not automatically check consistency between that field and the path or another field.

## 7. Response matching: constrain needs, allow provider evolution

A provider may add fields, change IDs, increase totals, or change timestamps. These changes do not necessarily break the consumer. Pact should protect the fields the consumer reads and makes decisions on.

Example response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "updatedAt": "2026-12-12T08:00:00Z",
  "internalRiskScore": 0.18
}
```

If checkout only reads `orderId`, `status`, `totalCents`, and `currency`, do not put `updatedAt` and `internalRiskScore` into the pact just because the provider returns them. A well-chosen response contract generally allows the provider to add fields that the consumer ignores.

However, if the consumer parses JSON with a deserializer configured to reject unknown properties, a new field can break the client even though the pact only describes four fields. Therefore, in addition to choosing flexible matchers, the consumer still needs to run **real deserialization code** in tests and consider responses with extra fields if future compatibility requires it.

Keep the distinctions clear:

- **Type matcher:** "`orderId` is a string" — says nothing about its relationship to the request ID.
- **Exact matcher:** "`status` equals PAID in this state" — does not verify all other states.
- **Consumer assertion:** "DTO decodes, display logic works" — does not prove the real provider runs properly.
- **Provider verification:** "Provider satisfies the selected pact" — does not prove all business logic or infrastructure.

## 8. Special cases: null, arrays, and nested objects

### 8.1. Null and optional fields

Compare three responses:

```json
{}
```

```json
{"couponCode": null}
```

```json
{"couponCode": "SAVE10"}
```

`stringType("couponCode", "SAVE10")` is suitable for an interaction where the field is a required string. It does not by default permit the field to be absent or `null`. If the application supports those scenarios, describe appropriate interactions or optional rules and test the client's real behavior.

Do not make a matcher overly broad just to let any response pass. If the consumer calls `couponCode.length()` when the field does not exist, that bug should be caught by the consumer's deserialization and handling path.

### 8.2. Arrays and elements

Given:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2}
  ]
}
```

Putting a type matcher on `quantity` of a single example element **does not automatically prove** the list has a minimum count, is always ordered, or that every element conforms to the structure if no matcher is declared at the list scope. Pact has collection matchers like `eachLike` and `minArrayLike` (depending on DSL/version), used when the consumer depends on a repeating structure.

Decisions should be driven by needs:

- Does the consumer accept an empty array?
- Is at least one element required?
- Does it read every element or only a subset?
- Does it depend on element order?
- Does `sku` need string type or a specific code?

If an empty array is a valid scenario, do not impose an "at least one" constraint just because the fixture happens to have one product. If the consumer uses `items[0]` without checking length, this bug should be tested or the empty-list handling fixed.

### 8.3. Parent types and JSON paths

A child field's type cannot substitute for the parent structure. If the consumer needs `customer.address.city`, a pact that only checks `city` is a string while dropping the nested path constraint will not protect the real requirement. Matchers must be placed at the exact path in JSON.

At the contract resource level, Pact stores matching rules alongside the path to the part being checked. Consequently, placing a matcher on the wrong path can leave the intended field matched by fixed value or unchecked as intended.

## 9. When exact or type alone is still not enough

There are requirements that fall between "exact value" and "right type":

| Consumer Requirement | Is Exact Suitable? | Is Type Sufficient? | How to Design |
|---|---|---|---|
| ID is always a string, content varies | Usually too strict | Yes, if ID is opaque | `stringType` |
| Order code has a format the client parses | Too strict if ID is dynamic | No | Format/regex matcher if it is a real commitment |
| Status must be `PAID` in paid provider state | Yes | No | Exact `PAID` |
| `quantity` is a positive integer | Single example too strict | Integer alone cannot verify positive | Appropriate matcher or additional validation tests |
| Date is an ISO 8601 string | Specific timestamp too strict | Arbitrary string too loose | Format matcher and real parser test |
| Amount must be calculated accurately | Can verify one concrete scenario | No | Exact for sample scenario + unit/domain tests |
| `status` must belong to a supported enum set | Single value does not cover all | String is insufficient | Interactions for key values, value-set matcher, and client tests |
| ID in response must match ID in request | Exact in one example catches some bugs | No | Value-relationship assertions in appropriate tests |

Pact supports other matcher kinds such as regex, element-count bounds, example data, and value generators depending on spec/DSL. This lesson focuses on **exact** and **type** because they are the foundation of choice; more complex matchers should only be used when integration requirements genuinely call for them.

In particular, if one field must **match another field**, two independent type matchers cannot prove that relationship. Verify relationships at the appropriate layer and avoid assuming schema compatibility automatically implies valid business data.

## 10. Choosing matchers by producer/consumer side and test state

### Provider state example

An interaction must be verified in its corresponding state:

```java
@State("order ORD-42 is paid")
void orderIsPaid() {
    orderTestData.savePaidOrder("ORD-42", 125000L, "VND");
}
```

Illustrative snippet for the provider side, where `orderTestData` is a provider-owned test helper. During provider verification, Pact invokes the state handler before executing the interaction. If the provider state sets up a `PAID` order yet the provider returns `PENDING`, the exact matcher is meaningful and will catch the discrepancy.

If the fixture generates a random amount, setting exact `totalCents = 125000` can make the test flaky without protecting any extra consumer requirement. In such cases, type matchers and isolated state are better choices. If the amount must match a specific value from input data, create a deterministic fixture and check the exact value in that interaction.

### Provider verification and Pact Broker

Typical deployment flow:

1. Consumer runs Pact tests with the real client and publishes the pact with the consumer version to **Pact Broker**.
2. Provider fetches relevant pacts, sets up isolated provider states, and runs verification against a specific provider version.
3. Provider publishes verification results tied to the exact tested version.
4. Before deployment, CI/CD can use `can-i-deploy` and recorded version/deployment data to evaluate compatibility.

**What do the results mean?** If the provider changes `status` from `PAID` to `PENDING`, this interaction's exact matcher catches the breaking change. If the provider changes `orderId` from `ORD-42` to `ORD-99` while keeping it a string, the type matcher does not report an error; this is intentional when the consumer does not depend on a fixed ID.

The Broker does not automatically evaluate whether current matchers are "strict enough" in business terms. An overly loose pact can be verified successfully even though the consumer later misbehaves. Contract quality still depends on authors understanding consumer needs, and tests must run against the versions actually intended for deployment.

## 11. How to read matcher mismatch errors

When a consumer Pact test or provider verification fails, inspect the **element being matched**, the **declared matcher**, and the **actual value**. Example:

```text
Expected (type matcher): $.body.totalCents is integer
Actual:                 "125000"
Reason:                  actual value is a string
```

Another example:

```text
Expected (exact): $.body.status == "PAID"
Actual:           "PENDING"
Reason:            value mismatch
```

The paths and messages above are illustrative descriptions; exact output formatting depends on Pact JVM/version and reporting tools. Troubleshooting should proceed in order:

1. Check whether the test is checking the **consumer's request** or the **provider's response**.
2. Confirm that the provider state and test data were set up properly.
3. Confirm that the actual field exists at the right path, with the right type and/or expected value.
4. Read the declared matcher, distinguishing example values from exact constraints.
5. Determine whether the change is a real integration bug, a compatible change, or a misconfigured fixture/test.
6. Adjust a matcher only when consumer needs permit; avoid switching fields wholesale to type matchers just to turn the pipeline green.

If verification fails because the total amount changed from `125000` to `200000`, ask whether the consumer depends on exactly `125000`. If not, exact is too strict. But if `status` changed from `PAID` to `PENDING` in a "paid" state, switching to `stringType` to silence the error could hide a serious bug.

## 12. Common mistakes when choosing matchers

**Mistake 1 — Hard-coding every response value.** For instance, forcing `orderId`, `createdAt`, `traceId`, and all `items` to fixed fixtures. Consequence: provider verification fails when dynamic data changes even though the API remains compatible. Remedy: use type or format matchers for dynamic data, using exact only for values the consumer needs.

**Mistake 2 — Switching every field to type to reduce failures.** `status` changing from `PAID` to `CANCELLED` is still a string; if the consumer takes the wrong branch, the test let the change slip through. Remedy: use exact for key status codes and enums in specific interactions.

**Mistake 3 — Confusing example values with matching rules.** `stringType("orderId", "ORD-42")` does not force the provider to always return `ORD-42`. The value `ORD-42` is mainly an example for the mock response. Read the matchers, not just the generated JSON body.

**Mistake 4 — Using type matchers for requests with exact business meaning.** A client sending the wrong `orderId` or wrong amount of the same type can pass an overly loose matcher. Remedy: use exact when the test needs to prove the client actually sends the right business value.

**Mistake 5 — Thinking type matchers guarantee every invariant.** `integerType("quantity", 1)` does not automatically guarantee quantity > 0, maximum bounds, or accurate totals. Appropriate matchers/validation/business tests are needed.

**Mistake 6 — Ignoring null, optional, and collection cases.** String type does not imply nullable; a single sample element does not prove an array always has one element. Declare the scenarios and structures the consumer actually relies on.

**Mistake 7 — Writing Pact DSL and sending requests via different code.** When the consumer test does not use the real HTTP client and serializer, Pact can verify a test-constructed request while production code remains broken. Tests should call the actual deployed client and assert DTO values after deserialization.

**Mistake 8 — Mixing up consumer and provider results.** A green consumer test proves client code aligns with mock interactions. A green provider verification proves the provider aligns with the pact under test conditions. Evaluating a deployable version requires both sides with the right versions/artifacts.

## 13. Case study exercise: choosing matchers for an order placement endpoint

The provider returns a response upon order creation:

```json
{
  "orderId": "ORD-2026-001",
  "status": "CREATED",
  "amountCents": 490000,
  "currency": "VND",
  "createdAt": "2026-12-12T09:15:00Z",
  "trackingCode": "TRK-A9"
}
```

The consumer uses:

- `orderId` to navigate to the detail page, treating it as an opaque ID.
- `status` to confirm the order was created.
- `amountCents` to display an integer.
- `currency` to display VND.
- `createdAt` to display time in ISO 8601 format.
- Does not read `trackingCode`.

A suggested design:

| Field | Choice | Reason |
|---|---|---|
| `orderId` | Type string | ID can vary; consumer does not parse structure |
| `status` | Exact `CREATED` | Determines branch handling for the creation-success scenario |
| `amountCents` | Type integer, with separate calculation tests if needed | Needs right numeric type; value can vary |
| `currency` | Exact `VND` | Interaction is for VND orders |
| `createdAt` | Time format (extending beyond basic exact/type) | Plain string does not protect the parser |
| `trackingCode` | Omit from this pact | Consumer does not depend on it |

Ask two questions: if the provider returns `status = "PENDING"`, should the contract fail? If the provider only changes `trackingCode`, should the contract fail? The answers reflect the core principle: **protect consumer needs while allowing provider data to evolve when it does not break integration**.

## 14. Checklist before publishing a pact

- Clearly distinguish which fields the consumer needs **exact values** for and which only need **data types**.
- Use `stringValue`/literals for meaningful codes and statuses; use `stringType`, `integerType`, `booleanType` for appropriate dynamic data.
- Determine whether requests need exact business-value matching or structural matching; avoid type matchers that let wrong IDs or amounts slip through.
- Review whether missing fields, changed types, renamed fields, nulls, or extra fields in responses affect the client.
- Choose valid example data so the mock response passes through the consumer's deserializer.
- Use the real HTTP client, DTOs, and mappers in consumer tests so requests/responses are verified by actual application code.
- Place matchers at the right JSON paths; create isolated, reproducible provider states.
- Ensure Pact Broker receives pacts and verification results with proper versions; use deployment data when evaluating `can-i-deploy`.
- Separate schema/contract tests from business rules, performance, security, and end-to-end flows.

**Remember:** exact matching answers *"is this value right?"*; type matching answers *"is this data the right type?"*. The two matcher types complement each other. A good contract uses constraints **just strict enough to detect changes that break what the consumer actually uses**, while not tying the provider to sample values that have no integration meaning.
