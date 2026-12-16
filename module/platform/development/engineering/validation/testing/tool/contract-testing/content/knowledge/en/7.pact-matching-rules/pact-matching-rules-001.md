# Matching Rules (Matchers) and Example Values in Pact

In **consumer-driven contract testing**, a sample JSON response may be enough for a mock server to return data to client code, but it is not enough to express **which provider responses are accepted**. For example, a consumer might read any order code formatted as `ORD-<digits>` and any non-negative integer amount. If the contract accidentally requires the code to always be `ORD-42` and the amount to always equal `125000`, provider verification will fail when the provider returns a new, completely valid value. Conversely, if every field is checked only by the `string` type, a change in `status` from `PAID` to `CANCELLED` could slip through even though the consumer cannot handle that state.

Pact solves this problem by storing **example values** alongside **matching rules (matchers)**. This lesson belongs to the **Pact Matching Rules** chapter in the Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. The focus is on understanding how these two components work differently in consumer tests, provider verification, and CI/CD; choosing the right matcher for data types; reading matching results; and avoiding contracts that are too strict or too loose.

> **Goal:** After this lesson, you can explain why a mock server returns `ORD-42` yet a provider returning `ORD-73` can still pass; write Pact JVM DSL declaring exact/type/regex/array matchers; recognize the limits of matchers regarding business logic; and review the impact of matcher changes when publishing contracts.

## 1. One sample response, many possible different contracts

Suppose `checkout-web` calls the Spring Boot service `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Illustrative response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": 125000,
  "customerName": "Lan"
}
```

One team might want:

- `orderId` to be a code starting with `ORD-`, followed by digits.
- `status` to be **exact** `PAID` in the paid-order scenario.
- `currency` to be **exact** `VND` because the screen only supports VND.
- `totalAmount` to be an **integer**; its value varies across orders.
- `customerName` to be a **string**; the exact name `Lan` is not required.

Another team might need `orderId` to return the exact code from the URL, or `totalAmount` to be non-negative. The example JSON is identical, yet the **contracts differ**, because the consumer's actual dependencies differ.

That is why a Pact author should not ask "what does the sample body look like?" and stop there, but must go on to ask **"which values returned by the provider still allow the client to work properly?"**.

## 2. Clear definition: example vs. matcher

An **example value** is concrete data used to construct a sample request/response, generate a stub, help the client deserialize, and observe behavior. A mock server must return a concrete body; it cannot send the abstract concept of "any string".

A **matcher** is a condition used to evaluate whether an actual value conforms to the corresponding part of the contract: equal to the exact value, matching the type, satisfying a regular expression, matching an array structure, etc.

| Component | Example Value | Matcher |
|---|---|---|
| Purpose | Provide concrete sample data that can be sent/received | Define the set of accepted values |
| Example | `"ORD-42"` | Regex `^ORD-[0-9]+$` |
| When consumer runs against Pact mock server | May appear in the mock response | May be used to match requests sent to the mock server |
| When provider verification runs | May be used in requests sent to the provider or sample context | Used to validate the real response against the declared rules |
| If changed | May only change simulated data | May change compatibility conditions of the contract |
| Common mistake | Assuming every sample value is a mandatory fixed value | Using overly broad matchers so tests fail to protect consumer dependencies |

In many cases, **if no separate matcher is declared**, Pact compares the actual value against the example value using **exact/equality** at that location. This is important: `"ORD-42"` in a Pact file does not automatically mean "any code starting with ORD is valid".

### Single-field example

Suppose the Pact DSL declares:

```java
// Concrete example only; the default expectation may be exact.
.stringValue("orderId", "ORD-42")

// With a matcher: another code can still be valid if it matches the regex.
.stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
```

Both declarations can produce a sample response with `"orderId": "ORD-42"`. However, during provider verification, they do not accept the same set of data.

## 3. Matchers on both sides of an HTTP interaction

A Pact HTTP interaction typically contains:

```text
Provider state: "order ORD-42 is paid"

Request:
    GET /orders/ORD-42
    Accept: application/json

Response:
    200 OK
    Content-Type: application/json
    JSON body + matching rules
```

Depending on where the matcher is placed, the verification responsibility differs:

**Request side (consumer → Pact MockServer):** The consumer test invokes the real HTTP client code. The Pact mock server checks whether the actual method, path, query, headers, and body sent by the client match the declared interaction. If the request body has matchers, the mock server applies the corresponding rules to the request.

**Response side (provider → consumer):** The consumer test receives the **example response** returned by the mock server and verifies how the client code handles it. Later, during **provider verification**, Pact calls the real provider application and compares the actual response against the response expectations/matching rules in the contract.

Diagram:

```mermaid
sequenceDiagram
    participant T as Consumer Pact test
    participant C as Real HTTP client
    participant M as Pact MockServer
    participant P as Real Provider
    T->>M: Start with examples + matchers
    T->>C: Invoke business logic
    C->>M: Actual HTTP request
    M->>M: Match request against contract
    M-->>C: Example HTTP response
    C-->>T: Decoded DTO
    Note over T,M: Export Pact file after consumer test
    Note over M,P: In separate provider pipeline
    M->>P: Verification uses request from Pact
    P-->>M: Actual HTTP response
    M->>M: Match response using matching rules
```

In the diagram, the arrows in the provider stage illustrate **the verifier flow using the contract**; the consumer mock server is not the component that directly performs provider verification in the same run. The two tests have separate roles and environments.

## 4. Matching levels to recognize

| Type | Typical Expectation | Passing Value | Failing Value |
|---|---|---|---|
| Exact | `status = "PAID"` | `"PAID"` | `"CANCELLED"` |
| String type | `customerName` is a string | `"Minh"` | `17`, `null` |
| Integer type | `totalAmount` is an integer | `150000` | `"150000"`, `12.5` |
| Decimal/number type | `discountRate` is a decimal number per chosen matcher | `0.1` | `"0.1"` |
| Boolean type | `giftWrapped` is a boolean | `false` | `"false"` |
| Regex | `orderId` matches `^ORD-[0-9]+$` | `"ORD-73"` | `"ORDER-73"` |
| Repeated-structure array | `items` has elements with valid structure | Array of one or more valid elements per cardinality | Element with wrong type |
| Formatted date/time | `createdAt` is a properly formatted time | String matching chosen pattern | String with invalid format |

The "Passing/Failing Value" columns illustrate **the rule under consideration**, not that the entire response passes. A valid `orderId` field could still belong to the wrong user or not correspond to the requested order. A matcher only proves the constraints it expresses.

The exact syntax and precision of each matcher can vary by **Pact JVM version, Pact specification version, and DSL**. When applying them, inspect the generated matching rules and run provider verification to verify intent.

## 5. Pact JVM DSL: declaring a response with both examples and matchers

The following example illustrates a consumer interaction in Pact JVM. `PactDslJsonBody` allows placing JSON matchers. The full JUnit test appears in the next section.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .stringValue("status", "PAID")
        .stringValue("currency", "VND")
        .integerType("totalAmount", 125000L)
        .stringType("customerName", "Lan")
        .booleanType("giftWrapped", false);

    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads a paid order")
        .path("/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(body)
        .toPact();
}
```

Line-by-line breakdown:

| DSL | Example Data Returned by Mock Server | Rule During Provider Verification |
|---|---|---|
| `stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")` | `"ORD-42"` | String matching pattern `^ORD-[0-9]+$` |
| `stringValue("status", "PAID")` | `"PAID"` | Exact match `PAID` |
| `stringValue("currency", "VND")` | `"VND"` | Exact match `VND` |
| `integerType("totalAmount", 125000L)` | `125000` | JSON value is of integer type |
| `stringType("customerName", "Lan")` | `"Lan"` | JSON value is of string type |
| `booleanType("giftWrapped", false)` | `false` | JSON value is of boolean type |

**Key point:** The Pact mock server returns the example values in the interaction. The real provider can return `totalAmount = 150000`, `customerName = "Hà"`, or `giftWrapped = true` and still satisfy the **type matchers**, provided the remaining exact/regex fields are also satisfied.

This example does not yet require `totalAmount >= 0`, a non-empty `customerName`, or `orderId` to reflect the exact URL resource. Such constraints must be described using appropriate matchers or separate tests if the consumer depends on them.

## 6. Using the real production client in the consumer test

A proper Pact consumer test should invoke the real HTTP client against `MockServer`. Below is the test illustrating the same `paidOrder` interaction from section 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientPactTest {

    // Place the @Pact paidOrder(...) method from section 5 in this class.

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            RestClient.builder(),
            mockServer.getUrl()
        );

        OrderView result = client.findById("ORD-42");

        assertEquals("ORD-42", result.orderId());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
        assertEquals("Lan", result.customerName());
    }
}
```

`OrderClient` and `OrderView` are illustrative production/DTO classes of the application; this snippet needs the corresponding imports, dependencies, and client methods to compile. `mockServer.getUrl()` is a dynamic base URL. When the test runs, the Pact mock server verifies the client's actual request and returns the declared **sample response**.

If you replace the entire `OrderClient` with a Mockito mock and manually return `OrderView`, the test will not prove that the HTTP request matches the contract. If the client accidentally calls the real provider instead of `mockServer.getUrl()`, the value of verifying the consumer interaction is also lost.

**Limitation of the test:** That the client handles `totalAmount = 125000` does not mean it has been tested with every integer. Additional unit/component tests can use boundary values or error scenarios. Pact response matchers express criteria for provider verification, while JUnit assertions verify the client's behavior with **concrete example data**.

## 7. Experiment table: same sample body, different verification outcomes

Assuming the request and provider state are valid, focusing only on `orderId` and `totalAmount`:

| Actual Response | `orderId` exact `ORD-42` | `orderId` regex `^ORD-[0-9]+$` | `totalAmount` exact `125000` | `totalAmount` integer type |
|---|---:|---:|---:|---:|
| `ORD-42` and `125000` | Pass | Pass | Pass | Pass |
| `ORD-73` and `125000` | Fail | Pass | Pass | Pass |
| `ORD-42` and `150000` | Pass | Pass | Fail | Pass |
| `X-42` and `125000` | Fail | Fail | Pass | Pass |
| `ORD-42` and `"125000"` | Pass | Pass | Fail | Fail |
| `ORD-42` and `12.5` | Pass | Pass | Fail | Fail (for integer matcher) |
| `ORD-42` and `null` | Pass | Pass | Fail | Fail |

To evaluate the **entire response**, expectations must be combined across **all relevant locations**. For instance, status changing from `PAID` to `CANCELLED` will cause the interaction to fail if status is declared exact, even when the ID and amount are valid.

Note: if an overly broad regex `.*` is used for `orderId`, the provider could return an empty string or a value not resembling an order code and still be accepted by the regex. Precise matchers are a way to express requirements, not simply "the more flexible the better".

## 8. Being careful with regex: too broad, too narrow, and escaping

An appropriate regex matcher must reflect the exact format that the consumer actually uses.

Example for code `ORD-42`:

- `^ORD-[0-9]+$`: one or more digits after `ORD-`.
- `^ORD-[0-9]{6}$`: requires **exactly six digits**.
- `ORD-[0-9]+`: unanchored at start/end; may behave differently depending on the library's matching mode.
- `.*`: too broad, offering almost no format protection.
- `^ORD-42$`: equivalent to locking down one code in the example, usually unnecessary.

When written in Java, regular expressions must also go through **Java string literal syntax**. To avoid escaping confusion, using `[0-9]` is often easier to read:

```java
.stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
```

If using `\d` in the regex, Java code must escape the backslash, for example `"^ORD-\\d+$"`. Then the Pact serializer also stores the string in the Pact file's JSON using JSON escaping. **Do not reason by looking at only a single layer of escaping** when inspecting generated files.

### Regex does not check every business property

The regex `^ORD-[0-9]+$` does not guarantee that:

- The order exists in the database.
- The order belongs to the authenticated user.
- `orderId` in the body matches the exact ID from the URL.
- `totalAmount` matches the actual amount of the order.
- The value makes sense for the business state.

Those require provider states, application rules, and appropriate tests. A format matcher **does not replace business logic testing**.

## 9. Exact matcher: when is locking a value truly needed?

Not every field needs a flexible matcher. **Exact matching** is very important when the consumer depends on the exact value:

- HTTP status `200` for the success branch.
- Business status `PAID` when the screen only handles paid orders.
- Currency code `VND` when the consumer only knows how to display/price in VND.
- An enum case that changes display logic.
- An ID field that must equal the scenario fixture if the requirement is to verify the requested record.

Example:

```java
.stringValue("status", "PAID")
.stringValue("currency", "VND")
```

If both are changed to `stringType`, the provider could return `"UNKNOWN"` or `"USD"` and still satisfy the string type. When the consumer does not handle those values, the contract has been **over-relaxed**.

Conversely, if the consumer only displays the customer's name and does not depend on an exact name, using:

```java
.stringValue("customerName", "Lan")
```

can lock down incidental data. When the provider returns another valid-type name, verification can fail unreasonably. The choice must come from **consumer dependencies**, not the habit of using an entire snapshot.

## 10. Type matcher: right type does not guarantee valid value

With helpers like `stringType`, `integerType`, `decimalType`, or `booleanType`, one must distinguish **JSON type** from **business constraints**.

Example:

```json
{
  "totalAmount": -500,
  "customerName": "",
  "giftWrapped": true
}
```

This body can satisfy the corresponding type matchers:

- `-500` is still an integer even though it is invalid if amounts must be non-negative.
- `""` is still a string even though the UI requires a non-empty name.
- `true` is a boolean but says nothing about the correctness of the gift-wrap state.

If the consumer truly needs `totalAmount >= 0`, another tool-supported constraint or an additional test is needed. If a non-empty string is required, an appropriate regex or domain test can satisfy it. If the provider returns the amount as `"125000"` (a JSON string), an integer matcher will not accept it automatically just because the string can be parsed as a number.

For decimal values, consider the representation: `0.1` is a JSON number, whereas `"0.1"` is a JSON string. An `integer` matcher differs from a decimal/`number` matcher. Details of numeric classification and matching across library versions should be verified when selecting a specific API.

## 11. Arrays and repeated structures: a single-element example does not mean always one element

Suppose an endpoint returns a list of items:

```json
{
  "items": [
    { "sku": "SKU-A", "quantity": 2 }
  ]
}
```

If the consumer only needs an array with **at least one item**, where each item has `sku` as a string and `quantity` as an integer, a Pact JVM DSL pattern can be used:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-A")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

Meaning:

1. `"SKU-A"` and `2` are **examples for one element** generated so the mock server returns a response with data.
2. `minArrayLike("items", 1)` expresses the requirement of at least one element.
3. Each actual element must satisfy the declared rules for the repeated structure.
4. The result does not automatically guarantee all `sku` values are unique, `quantity > 0`, or items are sorted by `sku`.

If the API allows an empty array, a minimum constraint of 1 is too strict. If the API promises exactly two elements with positional business meaning, a "same-type array of items" matcher is too loose. Pact has helpers and matchers for arrays, but **cardinality, ordering/position, and uniqueness are different requirements**; check which APIs the Pact JVM version supports and choose accordingly.

### When order matters

Two arrays:

```json
["CREATED", "PAID"]
```

and:

```json
["PAID", "CREATED"]
```

contain the same strings but in different order. If the consumer renders a timeline based on position, rules or tests expressing order are needed. A repeated matcher that only checks types does not automatically know `CREATED` must come before `PAID`.

Conversely, for a list of permissions that the consumer treats as a set, enforcing exact order can cause false negatives when the provider changes order while keeping the same permissions. Choose the matcher according to the semantics of each endpoint.

## 12. Missing fields, `null`, optional fields, and extra fields

The following four bodies have different meanings:

```json
{ "customerName": "Lan" }
```

```json
{ "customerName": "" }
```

```json
{ "customerName": null }
```

```json
{}
```

- **Valid string present:** The field is present and of string type.
- **Empty string:** Can still satisfy a string type matcher, but not a non-empty rule if one exists.
- **`null`:** Not a string; if the consumer can receive null, that requirement must be explicitly modeled.
- **Missing field:** Different from null. If Java code lacks an appropriate default, the DTO may miss data and fail.

A matcher attached to a JSON path is typically a constraint at the **declared location**, and does not mean Pact automatically accepts the field disappearing. How optional fields/nullability are specified depends on matchers and the Pact spec/version. Never assume "`stringType` means the field can be omitted".

### Provider adds a new field

A response with an extra `internalNote` typically does not break a consumer that ignores unknown fields. Pact generally matches responses with a focus on the fields requested by the consumer, though details of handling extra properties depend on **body type, matchers, and version**. One should not conclude that any added field is always compatible: a Jackson deserializer configured to reject unknown properties or a closed schema can cause the client to fail. Test the client's actual behavior in risky cases.

## 13. Matchers on requests: letting MockServer check client code

Do not think matchers are only for responses. The consumer sends real requests to the Pact MockServer, and requests also have locations that need matching.

For example, the consumer calls the order creation API:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-7",
  "quantity": 2
}
```

Depending on actual dependencies, the consumer wants to verify the request has `customerId` formatted as `CUS-<digits>` and an integer `quantity`. Illustrative Pact DSL:

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact createOrder(PactDslWithProvider builder) {
    PactDslJsonBody requestBody = new PactDslJsonBody()
        .stringMatcher("customerId", "^CUS-[0-9]+$", "CUS-7")
        .integerType("quantity", 2);

    return builder
        .uponReceiving("checkout creates an order")
        .path("/orders")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(requestBody)
        .willRespondWith()
        .status(201)
        .toPact();
}
```

The mock server applies request expectations when the consumer client sends a request. If the consumer accidentally changes `customerId` from a string to a JSON number, Pact can detect it via the matcher. However, if the consumer always sends `CUS-7` in the test, it does not yet prove the client code sends all possible IDs correctly; add tests when dynamic data matters.

**Avoid loosening request matchers too much just to make tests pass.** If the consumer is required to send a specifically formatted code, a `stringType` matcher could let malformed codes slip through. If the protocol requires a header or status, do not check only the JSON body and ignore the other components.

## 14. Headers, path, and query may also need rules

HTTP contracts are not just JSON. Consumers often depend on:

- **Path:** `/orders/ORD-42`.
- **Method:** `GET`, `POST`.
- **Query:** `status=PAID`, `page=0`, or `sort=createdAt,desc`.
- **Header:** `Accept`, `Content-Type`, trace IDs, or tokens in a defined format.
- **Status:** `200`, `201`, `404`, etc.

A fixed value may be right for a method or status, but unsuitable for a header that changes per request such as a correlation ID. For dynamic values, matchers for header/path/query may be needed according to the DSL/Pact spec the project uses; exact matchers and APIs for locations outside the JSON body can vary by version.

### Review example

If the consumer sends:

```http
GET /orders/ORD-42?expand=items
Accept: application/json
X-Correlation-Id: 8b4e5c31-0ea4-4a4d-81f1-91c07df4eb2f
```

`X-Correlation-Id` might be a new UUID on every call. If the requirement is merely "a UUID-formatted header", locking the exact example UUID can make the test brittle. However, if the provider handler depends on the mandatory header, checking it should not be dropped completely either.

Similarly, if `expand=items` changes the response and the consumer needs it, the request contract must express that query. No matter how good the body matchers are, they will not save a client bug that omits a query parameter.

## 15. How should example values be chosen?

Good examples have the following characteristics:

1. **Valid against their own matcher.** A `stringMatcher` requiring `^ORD-[0-9]+$` with example `"foo"` is a contradictory specification.
2. **Meaningful to consumer behavior.** If the UI displays an amount, an example like `125000` makes assertions clearer than a meaningless default 0.
3. **Stable in tests.** Avoid relying on current time, uncontrolled random IDs, or shared environments.
4. **Free of real sensitive data.** Use fake order codes, customer names, emails, tokens, and addresses meant for testing.
5. **Do not lock what does not need locking.** If the consumer handles any name, give a sample name and use `stringType` instead of exact.
6. **Cover meaningful cases.** Alongside success cases, create separate interactions for errors like `404` or `409` if the consumer handles them.

There is no single "best sample value" for every scenario. Choose data so consumer tests are readable and reproducible, while matchers accurately reflect the set of data the provider is allowed to return.

### Samples should not be too trivial to hide bugs

If the example is `totalAmount = 0`, a buggy client that always produces 0 could still pass superficial assertions. For consumer tests, using a non-default value like `125000` makes mapping bugs easier to spot. If a sample `customerName` is empty, incorrect rendering may be hard to notice; using a distinctive string like `"Lan"` is more helpful.

This is one reason example values **still matter** even when provider verification uses type matchers: they determine the quality of the consumer-side test.

## 16. Reading matching rules in a Pact file

A Pact test can generate a JSON file containing requests, example responses, and matching rules. With a modern Pact format version, you may encounter a `matchingRules` structure organized by category and JSONPath.

An **illustrative snippet with metadata omitted**, not a directly usable Pact file:

```json
{
  "response": {
    "status": 200,
    "body": {
      "orderId": "ORD-42",
      "status": "PAID",
      "totalAmount": 125000
    },
    "matchingRules": {
      "body": {
        "$.orderId": {
          "combine": "AND",
          "matchers": [
            { "match": "regex", "regex": "^ORD-[0-9]+$" }
          ]
        },
        "$.totalAmount": {
          "combine": "AND",
          "matchers": [
            { "match": "integer" }
          ]
        }
      }
    }
  }
}
```

The exact representation of `matchingRules`, JSONPath, matchers, and metadata varies by Pact specification version; this example only conveys the **concept**: the body still holds sample values, while matchers are stored separately and point to locations in the payload.

Reading the example above:

- `orderId = "ORD-42"`: sample value for the mock server to return.
- `$.orderId` + regex: condition during provider verification.
- `totalAmount = 125000`: sample value.
- `$.totalAmount` + integer matcher: type condition.
- `status = "PAID"` without a separate matcher: typically matched exact against the sample value at that location.

**When reviewing a contract, do not diff only the `body`.** Two Pact files with identical bodies but different matchingRules can accept very different sets of responses.

## 17. Matchers and generators: two concepts not to conflate

Pact also has the concept of a **generator**, used to generate or substitute values at specific locations during interaction execution, depending on the context and Pact version capabilities. Generators can be useful when a value such as an ID or timestamp needs to relate to a provider state or be generated appropriately for testing.

Comparison:

| Mechanism | Role | Example |
|---|---|---|
| **Example** | A concrete value stored in the contract | `"ORD-42"` |
| **Matcher** | Condition for accepting an actual value | `^ORD-[0-9]+$` |
| **Generator** | How to create/substitute the value used at runtime in supported contexts | ID taken from provider state or dynamic value via a tool-supported mechanism |

**A matcher does not automatically generate data for the mock server just because a type is declared.** If using `integerType("totalAmount", 125000L)`, the example response can still be `125000`. Conversely, a generator can replace the value used without automatically asserting compatibility conditions if an appropriate matcher is missing.

Attaching generators to provider state, request paths, or responses must be based on the **actual Pact spec/version**. When a guide shows usage valid for only one version, inspect the Pact file output and verifier behavior of the version the project is using.

## 18. Provider state and constraints between request and response

In the example:

```http
GET /orders/ORD-42
```

If the real response is:

```json
{
  "orderId": "ORD-999",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": 125000,
  "customerName": "Lan",
  "giftWrapped": false
}
```

then `ORD-999` **still matches the regex `^ORD-[0-9]+$`**. If the consumer genuinely depends on the response corresponding to the exact requested order, a regex matcher alone is not enough.

Ways to handle this:

- **Use deterministic fixtures:** Provider state prepares `ORD-42`, request hits that exact URL, and expectation requires `orderId` exact `ORD-42` if identity consistency is a scenario requirement.
- **Use dynamic value/provider state mechanisms:** When the ID is generated at verification time, use generators and states appropriate to the tool version.
- **Additional provider-side tests:** If the request-response relationship is a complex business rule, component tests can verify real data.

Provider state in consumer Pact DSL:

```java
.given("order ORD-42 is paid")
```

only names the required state. The **provider** performs the setup of that state during provider verification. The consumer test with the mock server does not connect to the provider database to create orders.

Isolate fixtures and clean up data appropriately. A flexible matcher cannot fix a provider state bug caused by shared data, because verification may pass or fail intermittently as IDs or states change.

## 19. When a matcher is too strict: false negatives

Suppose the consumer can display any customer name and any integer amount. Yet the Pact contains:

```java
.stringValue("customerName", "Lan")
.integerValue("totalAmount", 125000L)
```

In many Pact DSL versions, helpers taking concrete values express exact expectations (check the API details of the version in use). When the provider returns the name `"Minh"` and amount `150000`, verification can fail even though the consumer handles it properly.

Fix aligned with consumer needs:

```java
.stringType("customerName", "Lan")
.integerType("totalAmount", 125000L)
```

This change **widens the accepted value set**. It is appropriate only if the client does not depend on the exact name or amount. If logic actually compares the total amount against a prepared order, another constraint must be kept to avoid masking bugs.

A **false negative** in this case is when the test reports a contract violation even though the interface remains compatible with the consumer. Too many false negatives make teams reluctant to update the provider and inclined to bypass contract tests.

## 20. When a matcher is too loose: false positives

In the opposite direction, if the consumer only supports paid VND invoices, yet the contract uses:

```java
.stringType("status", "PAID")
.stringType("currency", "VND")
```

the provider can return `"CANCELLED"` and `"USD"` and still satisfy the string type. The contract test can stay green while the UI calculates or renders incorrectly.

Replace with exact expectations:

```java
.stringValue("status", "PAID")
.stringValue("currency", "VND")
```

A **false positive** here is when verification reports compatibility even though a provider change can break the consumer. A good contract strikes a balance: protecting the exact cases the consumer cannot handle, without locking incidental values.

### Quick design matrix

| Field | What Does the Consumer Actually Do? | Suggested Matcher |
|---|---|---|
| `status` | Renders a dedicated UI for the PAID state | Exact `PAID` in that interaction |
| `currency` | Only supports VND | Exact `VND` |
| `customerName` | Only displays content | String type; add non-empty constraint if needed |
| `orderId` | Builds links based on `ORD-<digits>` format | Appropriate regex |
| `totalAmount` | Displays an integer that may vary | Integer type; add non-negative constraint if needed |
| `lineItems` | Iterates a multi-element list | Array matcher with clear cardinality/structure |
| `discountCode` | May be absent | Configure optional/absence per Pact capability and client behavior |

These are suggestions from the sample scenario, not immutable rules for every system.

## 21. Changing a matcher can change compatibility even when sample JSON is unchanged

Suppose Pact v1 has:

```java
.stringValue("status", "PAID")
```

Pact v2 changes it to:

```java
.stringType("status", "PAID")
```

The sample body in both versions remains:

```json
{ "status": "PAID" }
```

However, v2 allows more statuses, weakening the constraint v1 protected. Conversely, changing `stringType` to `stringValue` **narrows** the accepted set and can cause provider verification to fail.

When reviewing code or upgrading a contract:

1. Inspect the diff of matching rules, not just the body diff.
2. Ask whether the change **widens or narrows the accepted value set**.
3. Compare against what the consumer can actually handle.
4. Run consumer tests to ensure the new example is still used properly by the client.
5. Run provider verification for relevant consumer versions before deploying.

Matchers are part of a **versioned contract**, not just convenience helpers for writing tests.

## 22. Connection to Pact Broker and CI/CD pipelines

A common workflow:

```mermaid
flowchart TD
    A["Consumer test uses example + matcher"] --> B["Generate Pact file"]
    B --> C["Publish Pact with consumer version"]
    C --> D["Pact Broker"]
    E["Provider build + provider state"] --> F["Provider verification"]
    D --> F
    F --> G["Publish verification with provider version"]
    G --> D
    D --> H["Check deployability per environment"]
    H --> I{"Sufficient compatibility evidence?"}
    I -->|Yes| J["Proceed with release"]
    I -->|No or missing| K["Investigate, fix, re-verify"]
```

The **Consumer** owns describing real dependencies and writing Pact tests that generate interactions. The **Provider** owns preparing provider states, running verification against the real application, and fixing contract-breaking changes. The **Broker** stores Pacts, links versions, and tracks verification results; the Broker does not run tests on the provider's behalf.

When using `can-i-deploy`, results must be tied to the **consumer version, provider version, and environment** matching the deployment setup. A matcher passing against an older provider version is not automatic evidence for a new provider build.

In environments using **Spring Cloud Contract** for another boundary, it is also necessary to separate stub sample values from matchers used in generated provider tests. However, SCC's DSL syntax and stub generation differ from Pact JVM; do not copy Pact helpers into SCC.

## 23. Common mistakes when choosing matchers

| Symptom | Cause | Remedy |
|---|---|---|
| Provider changes a valid name, verification fails | Exact string from an incidental example | Use string type if the consumer only needs a string |
| Provider changes `PAID` to `CANCELLED` and still passes | Matcher only checks type | Keep exact/enum rule matching consumer-supported statuses |
| `ORD-ABC` passes when it should be a numeric code | Overly broad regex | Use anchored regex with a digit section |
| `totalAmount = -1` passes | Integer type does not constrain value domain | Add non-negative rule/test if needed |
| Empty array passes even though UI requires at least one item | Cardinality not expressed | Use an array matcher with appropriate minimum bound |
| Adding a valid item causes verification to fail | Exact comparison of the whole sample array | Switch to structural matcher if count varies |
| Response is missing a field yet test stays green | Interaction/test does not cover dependency or rule is too broad | Review required fields and consumer DTO |
| Pact mock server returns valid sample but client fails on other values | Consumer test uses only one example | Supplement with unit/component tests using varying data |
| Provider returns wrong ID yet regex still passes | Matcher checks format only, not URL-body relationship | Use exact fixture/generator/business test |
| CI looks only at Pact body, ignoring matchingRules | Reviewing the wrong accepted dataset | Review rules, generators, and request/response together |
| Provider verification fails intermittently | Fixture/state uses shared or time-dependent data | Isolate state, synchronize data or clock |
| Stub/consumer test passes but new provider breaks | Corresponding provider verification not run | Verify and publish results for the right version |

## 24. Practice exercise: choosing matchers for a shopping cart

Consumer `checkout-web` expects a response:

```json
{
  "cartId": "CART-42",
  "state": "OPEN",
  "currency": "VND",
  "items": [
    { "sku": "SKU-1", "quantity": 2, "unitPrice": 80000 }
  ],
  "couponCode": null
}
```

Requirements:

- `cartId` starts with `CART-` followed by digits.
- `state` must be `OPEN` in this interaction.
- `currency` supports VND only.
- `items` can have multiple elements, but the confirmation page requires at least one product.
- `sku` is a product code string; `quantity` and `unitPrice` are integers. Quantity and price must be positive by business rules, though simple type matchers do not yet enforce that.
- `couponCode` can be null or contain a code; the consumer handles both.

### Classification

| Field | Rule to Consider | Example |
|---|---|---|
| `cartId` | Regex `^CART-[0-9]+$` | `CART-42` |
| `state` | Exact `OPEN` | `OPEN` |
| `currency` | Exact `VND` | `VND` |
| `items` | Array with minimum 1 element | One sample item |
| `items[*].sku` | String type or regex if standardized format | `SKU-1` |
| `items[*].quantity` | Integer type + positivity check when needed | `2` |
| `items[*].unitPrice` | Integer type + positivity check when needed | `80000` |
| `couponCode` | Optional/null rule per spec and Pact version | `null` |

The main body DSL can be written as:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringMatcher("cartId", "^CART-[0-9]+$", "CART-42")
    .stringValue("state", "OPEN")
    .stringValue("currency", "VND")
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-1")
        .integerType("quantity", 2)
        .integerType("unitPrice", 80000L)
    .closeObject()
    .closeArray();
```

This snippet **does not yet declare `couponCode`** because optional/null is a separate topic that must be determined based on library capabilities and interactions to cover; omitting a field from the sample must not be treated as proof that the provider can arbitrarily return null and the consumer has been tested for it. Additional scenarios with/without a coupon or optional/null matchers supported by the Pact version can be added.

In addition, integer matchers **do not yet guarantee positive numbers** and array matchers **do not yet guarantee unique SKUs**. If those are critical dependencies, add rules or tests at the appropriate layer.

### Self-check questions

1. MockServer returns `cartId = CART-42`, provider verification receives `CART-77`. With regex `^CART-[0-9]+$`, does this field alone pass? **Yes**.
2. Provider returns `state = CLOSED`. Does it pass with `stringValue("state", "OPEN")`? **No**.
3. Provider returns `unitPrice = -1`. Is it guaranteed to be rejected by an integer matcher? **No**; it is still an integer.
4. The consumer needs a non-empty cart. Does `eachLike` with default settings always guarantee this exact requirement in every Pact version? **Do not assume so**; choose a matcher with an explicit minimum and check the output.
5. Does changing only the example `SKU-1` to `SKU-2` while keeping the same type matcher necessarily change the set of responses accepted by the provider? **Not necessarily**; however, the change can affect how the consumer test runs with the new stub.
6. Why should you not default to regex `.*` for every string? **Because it fails to protect the formats and values the consumer actually needs**.

## 25. Checklist before publishing a Pact

- [ ] Each field is classified: **exact**, **type**, **regex**, **array**, **optional/null**, or another constraint.
- [ ] Example values are **valid against their matchers**, readable, stable, and free of sensitive data.
- [ ] Fields the consumer depends on exact values for (status, enum, currency...) are not relaxed to type-only.
- [ ] Varying fields (IDs, names, numeric values...) are not locked down to fixture values without reason.
- [ ] Regexes are sufficiently strict, anchored at start/end when needed; escaping is checked in Java and Pact files.
- [ ] Arrays have appropriate structure, cardinality, and ordering rules; a one-item sample is not confused with requiring exactly one item.
- [ ] Missing fields, `null`, and empty values are distinguished where the consumer is sensitive to them.
- [ ] Matchers are not treated as proof of business correctness they do not express.
- [ ] Request method/path/query/header/body and response status/header/body all reflect the real interface.
- [ ] Tests run the real HTTP client against Pact MockServer without mocking out the adapter under test.
- [ ] Provider states and fixtures are isolated and repeatable so provider verification is trustworthy.
- [ ] Review diffs of **body, matchingRules, and generators**, not just the example JSON.
- [ ] Pact is published with consumer version; provider verification is run and published with relevant provider version.
- [ ] CI/CD checks compatibility evidence for the right version combinations before making deployment decisions.

**Remember:** In Pact, **example values answer "what data is used to simulate the interaction?"**, while **matchers answer "what data is considered valid?"**. Placing them side by side gives the consumer a concrete mock response to test the real HTTP client, while allowing the provider to vary compatible values. An effective contract neither freezes every byte nor allows every value: it accurately expresses consumer dependencies, is verified by provider verification, and is version-managed through Pact Broker/CI/CD.
