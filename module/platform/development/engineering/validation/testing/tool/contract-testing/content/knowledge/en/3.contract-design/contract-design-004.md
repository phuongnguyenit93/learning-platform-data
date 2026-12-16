# Choosing Sufficient Detail to Protect Integration Needs

In **contract design**, a key decision is *how much detail a contract should check*. If you only check that the API returns HTTP 200, the contract will easily miss changes that break the consumer. If you compare the entire JSON payload exactly—including fields the consumer never uses—the contract will fail whenever the provider adds or modifies unrelated data.

The goal of this lesson is to choose **the smallest set of constraints that still sufficiently protects the assumptions the consumer actually relies on**. This principle is especially useful when practicing contract testing for Java/Spring with Pact, Pact Broker, and Spring Cloud Contract: teams can develop, verify, and deploy services independently while retaining compatibility evidence at the communication boundary.

After this lesson, learners should be able to identify which parts of a request/response must be checked, choose appropriate matching approaches for each data field, decide when additional interactions are needed, and explain why contracts that are either too strict or too loose create risk.

## 1. What Does "Sufficient Detail" Mean?

A contract is the set of observable expectations when two components communicate with each other. For HTTP, expectations may involve method, path, query, headers, status code, and response body. For asynchronous messaging, they may include payload, metadata, and event type.

In **consumer-driven contract testing**, the consumer records exactly what it needs to function. Provider verification then proves that a provider version satisfies the described expectations. A contract does not need to mirror every API field or every internal provider rule.

Each constraint can be viewed as a statement:

> If the provider violates this, the consumer may process incorrectly or fail to complete its intended function.

If you cannot explain how the consumer depends on a constraint, examine whether that constraint is overly strict. Conversely, if dropping a constraint would allow a provider change to break the consumer while contract tests remain green, the contract lacks sufficient detail.

Two types of mistakes to distinguish:

| Type | Example | Consequence |
|---|---|---|
| **Under-specification** | Consumer performs arithmetic on an amount, yet the contract only checks that `totalCents` exists | Provider changes it to a string; verification may fail to catch it if type is not checked |
| **Over-specification** | Consumer only needs `status`, yet the contract requires every field and value in the response to match a snapshot | Provider adds `updatedAt` or alters internal metadata; tests fail even though the consumer is unaffected |

There is no single level of detail that applies to every field. Choose based on how the consumer uses each piece of data and the consequences if that piece changes.

## 2. Start from Consumer Behavior, Not from the Entire Provider Schema

Suppose `checkout-web` calls `order-service` via the endpoint:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

The provider may return:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPriceCents": 62500
    }
  ],
  "updatedAt": "2026-12-12T08:00:00Z",
  "internalRiskScore": 0.18
}
```

Suppose the checkout screen only does three things: identifies the order, displays the payment status, and displays the total amount with its currency unit. It does not read `items`, `updatedAt`, or `internalRiskScore`.

A reasonable contract outline is:

| Communication part | Actual consumer need | Recommended constraint level |
|---|---|---|
| `GET /v1/orders/{id}` | Client must call the right endpoint | Method and path per interaction |
| HTTP `200` for existing order | Client enters the success handling branch | Check status code |
| JSON `Content-Type` | Client parses response as JSON | Check appropriate media type; avoid locking unnecessary charset details |
| `orderId` | Client correlates the order being displayed | Present, right type; match value if functionality truly requires it |
| `status` | Client decides whether to show "Paid" or pending | Present and within values the consumer handles; create separate scenarios for important branches |
| `totalCents` | Client computes/displays the amount | Integer type and field presence |
| `currency` | Client determines display unit | Value or set of values the consumer supports |
| `items`, `updatedAt`, `internalRiskScore` | Client does not use them | Do not constrain in this consumer's pact |

The contract can still check additional conditions with clear justification—for example, the consumer needing the response to return the exact order requested. Yet the fact that the provider *has* a field does not mean the consumer *needs* to check that field.

If checkout later begins displaying item counts, the contract must be expanded to protect the parts of `items` newly used by the consumer. **The level of detail should change when integration needs change**, not every time the provider's schema changes.

## 3. Choosing Matching Strategies for Each Data Kind

A JSON field can be matched in multiple ways. The question to ask is: *Does the consumer depend on an exact value, a value type, a format, or a set of values?*

### 3.1. Exact Value

Use exact matching when **the value itself** determines consumer behavior. For example:

- HTTP status `201` after creating a resource and `409` on conflict.
- `status: "PAID"` in a "paid order" interaction, if the consumer executes a dedicated branch for that status.
- `currency: "VND"` when the interaction describes a VND order and the consumer needs to ensure the currency unit.
- `error.code: "ORDER_NOT_FOUND"` if the consumer uses that error code to decide the UI.

There is no need to use exact values for dynamic timestamps, tokens, correlation IDs, or totals that vary with data, unless the consumer actually depends on the specific value in the scenario under test.

An illustrative example:

```text
Interaction: paid order
Response:
  HTTP status = 200              # exact
  body.status = "PAID"           # exact for this scenario
  body.currency = "VND"          # exact if this is a VND order
```

**Note:** An exact value in an interaction serves to prove one chosen case. It does not prove the provider has only one payment status. If the consumer handles `PENDING` and `FAILED`, describe and test those statuses according to consumer needs.

### 3.2. Type Matcher

Use a type matcher when the consumer needs a stable type while values can vary:

```text
orderId:    string
totalCents: integer
quantity:   integer
active:     boolean
```

Type matchers prevent hard-coding `orderId = "ORD-42"` in every response. They can also detect when the provider changes `totalCents` from a JSON number to `"125000"`, a change that can break the consumer's arithmetic handling.

However, an "is integer" check **does not automatically guarantee** that the amount is non-negative, matches the transaction, or stays within business bounds. Those rules must have complementary tests if needed, or be expressed as observable conditions at the boundary.

### 3.3. Format and Value Domain (Regex, Enum, Range)

When the consumer requires an explicit convention, a type matcher may not be enough:

| Data | Too loose | Better-founded check |
|---|---|---|
| `status` | Any string | Values the consumer handles, e.g., `PAID`, `PENDING`, `FAILED` |
| `orderId` | Any string | Pattern `ORD-[0-9]+` **if** the consumer actually parses or validates the format |
| `occurredAt` | Any string | Time format supported by the consumer's parser |
| `pageSize` | Any number | Integer type; add range if the consumer depends on that limit |

Regex helps express syntactic rules. Do not add a regex simply because an ID happens to look like `ORD-42`. If the consumer treats the ID as an opaque string, a regex can needlessly couple to the provider's internal convention.

For enums, distinguish **values the client can handle** from **values appearing in one interaction**. An interaction returning `PAID` proves the PAID case; proving consumer logic for `PENDING` requires a corresponding test. If the client receives a new enum value without a fallback branch, that risk must be reflected in contract design and consumer tests.

### 3.4. Required, Optional, and Null Values

If the consumer accesses `body.customer.name` directly, then `customer` and `name` must be present and have appropriate data types in the interactions that use them. If the consumer has a fallback when `promotionCode` is missing, do not force the provider to always return `promotionCode`.

The following three situations can behave differently for a client:

```json
{}
```

```json
{"promotionCode": null}
```

```json
{"promotionCode": ""}
```

If the client distinguishes *absent field*, *null*, and *empty string*, describe the relevant interactions. If the client handles all three identically and it is not an essential assumption, avoid writing overly strict matchers that enforce a single representation.

### 3.5. Lists and Nested Objects

For lists, decide at least four things separately:

1. Does the consumer require the list field to be present?
2. Is an empty list accepted, or must there be at least one element?
3. Which properties of each element does the consumer read?
4. Does the consumer actually depend on element ordering?

For example, a screen displaying a list of products should not hard-code the ID and price of each element simply because the fixture happens to have two products. If the screen allows empty results, an "at least one element" constraint conflicts with real needs.

Conversely, if the consumer always accesses `items[0]` without checking length, there is a risk that needs protection or the consumer needs fixing to handle empty lists. If the consumer displays a list in ascending order guaranteed by the provider, ordering is also part of the contract; if the client sorts on its own, ordering need not be locked in the contract.

Matchers of the form "each element has structure X" are usually better suited than comparing an entire fixed data array.

## 4. Not Only the Response Body: Choose Constraints Across the Entire Boundary

Many contracts omit important details because teams focus solely on the response JSON.

### Request

Check method, path, query, and the headers the provider needs to route or interpret the request. For instance, the consumer sends `POST /v1/orders` with `Content-Type: application/json` and a payload containing `productId` and `quantity`. The contract should accurately reflect what the consumer sends and what the provider accepts.

For query parameters, pay attention to parameter names and values, avoiding dependence on parameter order when order is meaningless. For paths with dynamic IDs, protect the path template the client builds; do not lock every test to a fixed ID if the ID is merely a fixture.

### Response Status and Errors

Success codes are not enough if the consumer handles errors purposefully. For example:

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order does not exist",
    "traceId": "7f4b..."
  }
}
```

The consumer might decide to display "Order not found" using `error.code`. In that case, an interaction receiving HTTP 404 with `error.code = ORDER_NOT_FOUND` is needed. If the consumer does not use `message` or `traceId`, do not hard-code the error text or trace ID.

### Headers and Authentication

Headers representing the integration protocol can matter: `Content-Type`, `Accept`, API version headers, correlation IDs, or tenant headers when consumer/provider rely on them. However, do not exact-match temporary access tokens or dynamic request IDs.

Contract tests can verify certain behaviors such as receiving 403 when lacking permission if the consumer relies on them. They do not replace full security testing. Also avoid assuming that an expected JSON response proves authentication and authorization are properly enforced.

### Asynchronous Messages

For an `OrderPaid` event, consumers typically depend on message name/type, `orderId`, `paymentId`, `amountCents`, `currency`, and possibly `eventVersion`. The contract should protect those fields and metadata according to actual needs. There is no need to lock the producer's entire payload if the consumer only reads part of it.

A matching message contract does not prove the broker delivers in order, avoids duplicates, or succeeds under heavy load; those are goals for other integration and durability tests.

## 5. Practical Example with Pact in Java/Spring

Suppose consumer `checkout-web` only uses four fields: `orderId`, `status`, `totalCents`, and `currency`. When testing the "paid order" interaction, we want to keep **status as PAID**, keep **currency as VND**, yet allow `orderId` and `totalCents` to vary within their respective data types.

Condensed example using Pact JVM:

```java
@Pact(provider = "order-service", consumer = "checkout-web")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L)
        .stringValue("currency", "VND");

    return builder
        .given("đơn ORD-42 đã thanh toán")
        .uponReceiving("checkout đọc đơn đã thanh toán")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(response)
        .toPact();
}
```

This is an example of **matcher selection intent**; imports, dependencies, and test runner setup depend on the Pact JVM version in use.

Key points in the code above:

- `stringType("orderId", "ORD-42")`: the example for the mock response is `ORD-42`, while verification focuses on string type. If the client truly requires the response ID to equal the request ID, add a way to verify that relationship.
- `stringValue("status", "PAID")`: exact value in the paid interaction.
- `integerType("totalCents", 125000L)`: requires an integer without forcing all orders to have the same total amount.
- `stringValue("currency", "VND")`: exact value meaningful if the interaction describes a VND order.
- No matchers for `internalRiskScore`, `items`, or `updatedAt` because the consumer in this example does not use them.

A consumer-side test must actually invoke `OrderClient` against the Pact-provided mock server and check behavior after reading the response. Merely declaring a pact without running the real client will not sufficiently prove the consumer-generated request matches the interaction. After the consumer test generates the pact, provider verification must run against the real `order-service` in a test environment with the corresponding provider state.

For example, if the provider adds a `deliveryEta` field: this consumer still works because it does not read that field. However, if the provider changes `totalCents` to a string or removes `status`, verification of the corresponding interaction must fail.

### If the Consumer Uses Different Statuses

Do not use an "any string" matcher for `status` and conclude all statuses are compatible. Add interactions matching how the client handles them:

| Provider state | Key response | Consumer behavior to protect |
|---|---|---|
| Paid order | 200, `status = PAID` | Display payment confirmation |
| Pending order | 200, `status = PENDING` | Display waiting state |
| Order does not exist | 404, error code `ORDER_NOT_FOUND` | Display not-found message |
| Order does not belong to user | 403, agreed error code | Switch to access-denied handling |

Interactions should be chosen according to paths the consumer actually has, rather than generating infinite cases for every value the provider can produce.

## 6. Applying the Same Mindset with Spring Cloud Contract

Spring Cloud Contract supports writing contracts in a DSL and then generating provider-side tests and stubs that consumers can use. The principle for choosing detail remains similar to Pact: **protect the integration boundary with sufficiently clear conditions, without turning sample data into immutable requirements**.

A simple Groovy contract example illustrating the expected response:

```groovy
Contract.make {
    description "Đọc đơn đã thanh toán"

    request {
        method GET()
        urlPath("/v1/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            status: "PAID",
            totalCents: 125000,
            currency: "VND"
        )
    }
}
```

The example above uses concrete values to make the contract structure easy to see; in a real project, examine which fields should use Spring Cloud Contract matchers rather than fixed comparisons. For instance, a dynamically generated `orderId` may suit a type or format matcher, while `status = PAID` should remain exact in the paid interaction. Test data must be configured so the provider returns the right response for the scenario's provider state.

In Spring Cloud Contract, the side used to generate stubs and the side used to generate provider test assertions may require concrete examples and matchers aligned with the consumer/producer direction. Therefore, when replacing a fixed value with a matcher, understand clearly whether the matcher applies to the request or response and the DSL's consumer/producer direction. Do not add matchers just to make a test pass.

What both tools share is: consumer stubs enable independent development, while provider tests/verification confirm the provider fulfills the contract. **A working stub does not equate to a compatible provider**.

## 7. Scoping by Asking "If This Field Changes, Does the Consumer Break?"

A practical contract design workflow can be implemented as follows:

1. **Observe the real call flow.** Read how `OrderClient` builds the request and how consumer code branches on the response. Note fields read, statuses handled, and essential headers or queries.
2. **Identify consequences of change.** For each field/condition, answer what happens if the field disappears, is renamed, changes type, changes value, or is absent.
3. **Choose the minimal matcher strong enough to catch integration failures.** Use exact for values driving branching, type for dynamic data, pattern when format is a real requirement, and minimal structure for nested objects.
4. **Separate business states with different behavior.** Instead of stuffing every scenario into one sample JSON, use separate interactions and provider states for success, errors, or major states.
5. **Deliberately test hypothetical changes.** Ask: if `totalCents` turns into a string, `status` is removed, an unused field is added, a timestamp changes, or a list item is added, should the contract pass or fail? Adjust constraints accordingly.
6. **Tie into the development and deployment cycle.** Consumer publishes pacts/contracts with versions; provider runs verification; Pact Broker can use verification results and version/deployment metadata to support `can-i-deploy` decisions.

Step 5 can be done through design review or paper thought experiments—modifying real source code is not required. The purpose is to clarify the boundary between **compatible changes** and **changes that break consumer needs**.

### Quick Decision Table

| Consumer assumption | How to express in contract | What not to do |
|---|---|---|
| Reads amount for calculation | Require field and integer type | Only check field presence |
| Needs `PAID` status to show confirmation | Interaction with corresponding state and exact value | Pass any string |
| Only displays an opaque ID | Require string | Regex enforcing unagreed internal prefix |
| Parses timestamp in a specific format | Matcher for format consumer can parse | Require timestamp exact to the second |
| Does not read a new provider field | Do not add that field to consumer expectations | Match entire JSON snapshot |
| Displays a potentially empty array | Allow empty array, check element types as needed | Require array to always have two items |
| Handles errors using `error.code` | Separate error interaction with exact status and error code | Hard-code `traceId` or free-text message |
| Relies on result ordering | Constrain ordering if it is an API commitment | Constrain ordering merely caused by incidental fixture data |

## 8. Sufficient Detail Also Depends on Data and Versioning

### Provider States Must Be Clear and Isolated

An interaction is only meaningful when the provider is tested in the right state. For example, to verify `status = PAID`, the provider needs paid-order data. If relying on random data in a shared database, a test may fail due to wrong state even though the API has no breaking change.

Each important interaction should have a reproducible provider state independent of test ordering; fixtures or dedicated test data setup can be used. The contract does not need to describe how the database stores everything. It only describes the preconditions and observable behavior the consumer relies on.

### Verification Results Must Be Tied to Exact Versions

A pact with accurate content that is not verified by the provider or not tied to deployed versions offers very little protection in CI/CD. With Pact Broker, publish pacts under consumer versions, verify needed pacts on the provider, and publish results under provider versions. The pipeline can use `can-i-deploy` to check compatibility evidence before deployment, provided version and environment data are recorded completely.

Contract detail and versioning discipline complement each other: an overly loose contract gives false greens; an accurate contract without verification or version info likewise fails to provide reliable deployment conclusions.

### Do Not Stretch Contracts to Cover Guarantees of Other Layers

Contract tests primarily prove that described interactions are compatible under test conditions. They do not by themselves prove that amounts are calculated accurately under all business rules, that the system handles load well, that the broker delivers messages in order, that the API is secure against attacks, or that the entire checkout flow works against production infrastructure.

Verify those with unit tests, integration tests, end-to-end tests, security tests, and load tests as appropriate. Cramming every rule into a single contract increases brittleness without verifying the system at the right layer.

## 9. Comparison Scenario: Two Contracts for the Same API

Suppose the consumer only needs to verify that order `ORD-42` is paid and display the amount. Two ways to express intent:

**Approach A — over-detailed snapshot**

```text
HTTP 200
JSON must equal the entire sample response exactly:
  orderId = "ORD-42"
  status = "PAID"
  totalCents = 125000
  currency = "VND"
  updatedAt = "2026-12-12T08:00:00Z"
  internalRiskScore = 0.18
  items = [ ... exact single item with all values ... ]
No additional fields allowed.
```

**Approach B — consumer-need-based contract**

```text
Provider state: ORD-42 is a paid order
Request: GET /v1/orders/ORD-42
Response: HTTP 200, JSON
  orderId: string present
  status: exact "PAID"
  totalCents: integer present
  currency: exact "VND"
Other fields: consumer does not depend on them
```

Consider four changes:

| Provider change | Approach A | Approach B | Evaluation for example consumer |
|---|---|---|---|
| Add `deliveryEta` | Likely fails if snapshot forbids new fields | Pass | Compatible change |
| `updatedAt` changes over time | Fail | Pass | Unrelated dynamic data |
| Change `totalCents` to a string | Fail | Fail | Risk of breaking client |
| Return `status = PENDING` for "paid" state | Fail | Fail | Violation of agreed interaction |

Approach B generally provides a better signal: it still catches the two dangerous changes for the consumer while introducing less noise from data the provider is free to change.

However, version B is only suitable if that is genuinely all the consumer needs. If the consumer requires `orderId` to match the URL ID to avoid displaying the wrong order, add a suitable check for that relationship. If the consumer uses `items` to display details, add matchers for the parts of `items` it reads. **Never use the "keep contracts small" argument to delete necessary guarantees.**

## 10. Self-Review Criteria Before Publishing a Contract

Before publishing a pact to Pact Broker or feeding a Spring Cloud Contract into test/stub generation, check yourself:

- Does the contract describe the request the consumer actually generates and the response it actually uses?
- Does every checked field have a clear justification in consumer behavior?
- Are required fields, nulls, empty arrays, and error cases described accurately when the consumer needs to distinguish them?
- Do type, pattern, and exact-value matchers reflect actual integration assumptions?
- Are dynamic fields such as IDs, timestamps, or trace IDs unnecessarily hard-coded?
- Is a change that does not affect the consumer allowed to pass?
- Is a change that breaks the consumer capable of failing verification?
- Are provider states reproducible and isolated?
- Are contracts, verification results, and service versions managed consistently in CI/CD?

The right level of detail is the level that makes test results meaningful for integration decisions: **changes that break the consumer must be detected; changes the provider is permitted to make should not needlessly fail tests**. This mindset turns Pact, Pact Broker, and Spring Cloud Contract into tools that safeguard independent service evolution rather than merely a brittle set of snapshots.
