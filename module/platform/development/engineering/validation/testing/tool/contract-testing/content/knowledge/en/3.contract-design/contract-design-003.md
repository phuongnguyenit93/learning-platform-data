# Distinguishing Concrete Examples from Data Acceptance Rules

In contract testing, a sample response may look identical to the result a consumer expects. However, **values used to illustrate an interaction** and **rules deciding which values are accepted** are two different things. Confusing them can produce an overly rigid contract that flags a compatible change as an error, or an overly loose contract that lets an integration-breaking change slip through.

This lesson belongs to the **Contract Design** section, set in the context of automating contract testing for Java/Spring applications using **Pact, Pact Broker, and Spring Cloud Contract**. The goal is to read, write, and choose examples and matching rules properly, and then understand their impact on consumer tests, provider verification, stubs, version management, and CI/CD.

## 1. Two Components with Different Roles

Suppose the `checkout-web` application calls the Spring Boot `order-service` to display a paid order:

```http
GET /orders/42 HTTP/1.1
Accept: application/json
```

The provider returns:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND",
  "amount": 125000
}
```

In documentation and in a test, the JSON above can serve as a **concrete example**: an illustrative payload for the consumer to try reading data or for a stub to return when an API is called. Yet it does not by itself answer whether the provider is allowed to return `"ORD-83"` instead of `"ORD-42"`, or `125001` instead of `125000`.

A **concrete example** is a representative value or interaction. It helps construct test data, simulate a provider, illustrate usage, and serve as test input.

A **data acceptance rule (matching rule / acceptance rule)** is an evaluable condition used to conclude whether actual data satisfies the contract. For example: the `orderId` field must match `^ORD-[0-9]+$`, `amount` must be an integer, and `status` must equal `PAID`.

Both components appear in the same contract, yet they are not synonymous:

| Property | Concrete example | Data acceptance rule |
|---|---|---|
| Answers the question | "What does a sample value look like?" | "Which values are accepted?" |
| Example | `"orderId": "ORD-42"` | `orderId` is a string matching `^ORD-[0-9]+$` |
| Role in consumer tests | Generates a response for the consumer to process | Governs which requests the mock server accepts or what data needs checking |
| Role in provider verification | Can be used to build the request sent to the provider | Compares the provider's actual response against agreed conditions |
| Risk when misused | Hard-codes incidental values | Permits data outside handling capability or over-narrows the contract |

In many tools, **if a position has no matcher**, the example value at that position is matched **exactly** (exact matching). Therefore, "just writing an example" does not mean the system automatically understands that the value may vary arbitrarily.

## 2. Three Ways to Express Expectations for the Same Field

Consider the `orderId` field with the sample value `ORD-42`:

1. **Exact match:** the actual value must be `ORD-42`. `ORD-43` fails.
2. **Type match:** the actual value must be a JSON string. `ORD-43` can pass; the number `43` fails. This rule does not yet ensure the string follows the order ID format.
3. **Pattern match:** the actual value must be a string prefixed with `ORD-`, followed by one or more digits. `ORD-43` passes; `ORDER-43` and `ORD-ABC` fail.

Whether a rule should be strict or loose must come from how the consumer uses the field. If the consumer merely displays `orderId` as a string, type checking may suffice. If the consumer uses the code to call another API and requires the `ORD-<digits>` format, use a format matcher. If the consumer handles a specific fixed record, an exact match may be reasonable.

### Comparison Across a Set of Values

| Value actually returned by provider | Exact `ORD-42` | Any string | Regex `^ORD-[0-9]+$` |
|---|---:|---:|---:|
| `"ORD-42"` | Pass | Pass | Pass |
| `"ORD-83"` | Fail | Pass | Pass |
| `"X-42"` | Fail | Pass | Fail |
| `""` | Fail | May pass under a type-only string rule | Fail |
| `42` | Fail | Fail | Fail |
| `null` | Fail | Fail | Fail |

A string type-checking rule **does not implicitly** enforce a non-empty value, valid ID format, or an existing database record. Every requirement must be expressed explicitly via an appropriate matcher or another test.

## 3. Java Pact Example: Sample Values Alongside Matchers

Pact allows consumers to write the HTTP interactions they depend on. The code below illustrates contract declaration using the Pact JVM DSL; an actual JUnit test class needs mock server initialization and client execution code as well.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .stringValue("status", "PAID")
        .stringValue("currency", "VND")
        .integerType("amount", 125000L);

    return builder
        .given("order 42 is paid")
        .uponReceiving("a request for paid order 42")
        .path("/orders/42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(body)
        .toPact();
}
```

Each line in `body` carries a different meaning:

| DSL declaration | Sample value | Condition during provider verification |
|---|---|---|
| `stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")` | `ORD-42` | String matching regular expression |
| `stringValue("status", "PAID")` | `PAID` | Exact value `PAID` |
| `stringValue("currency", "VND")` | `VND` | Exact value `VND` |
| `integerType("amount", 125000L)` | `125000` | Integer under type-matching rule |

In Pact, sample values enable the mock provider to have a concrete response to return to the consumer. When provider verification runs, Pact compares the actual response against the corresponding **matching rules**; the sample values of `orderId` and `amount` do not become mandatory exact values when a flexible matcher is present. Conversely, `status` and `currency` using `stringValue` here are exact expectations.

### Why Have Both Examples and Matchers?

A mock server cannot return an abstract "string type" to an HTTP client; it must produce a real string, such as `ORD-42`. A real provider can return `ORD-83` and still satisfy `^ORD-[0-9]+$`. The Pact file stores interaction details and matching rules so both sides understand how verification works; the example should be valid under the declared rule.

If you drop the matcher on `orderId` and use only:

```java
.stringValue("orderId", "ORD-42")
```

then changing to `ORD-83` can cause provider verification to fail even though the consumer handles all valid order IDs. This is an **overly strict contract caused by mistaking a sample value for a business requirement**.

Conversely, if you replace `currency` with a matcher requiring only a string, the provider could return `USD` and still pass the contract test. If `checkout-web`'s screen only supports VND, that rule is **too loose**. Choosing exact versus matcher must be grounded in actual consumer dependencies.

## 4. Spring Cloud Contract: Separating Stub Data from Verification Conditions

Spring Cloud Contract (SCC) commonly defines interactions in Groovy DSL or YAML, from which it can **generate provider tests** and **generate stubs** for consumers. The same contract may need stable sample values for the stub to return and matchers for generated tests to accept valid provider responses.

Condensed Groovy DSL example for a response:

```groovy
Contract.make {
    request {
        method GET()
        url '/orders/42'
    }
    response {
        status OK()
        body(
            orderId: $(consumer('ORD-42'),
                       producer(regex('^ORD-[0-9]+$'))),
            status: 'PAID',
            currency: 'VND'
        )
    }
}
```

For the **response**, `consumer(...)` supplies the sample value the stub can return, whereas `producer(regex(...))` expresses the condition the generated test uses to evaluate the provider's response. Thus, the `orderId` line does not force the provider to always return `ORD-42`. The two fields using literals `PAID` and `VND` in the example still mean exact match.

You must read the `consumer` / `producer` direction according to **whether the value sits in the request or the response** in the DSL. For instance, when describing a **request**, the consumer-side value can govern how the stub matches incoming requests, while the producer side supplies the value used to call the provider in generated tests. Do not mechanically copy matcher placement from response to request without considering data direction.

Example values and rules in SCC serve different testing purposes. **A stub returning sample data** proves the consumer can run against a contract-based simulation; it does not yet prove the real provider fulfills the contract. That is only verified when the provider tests generated from the contract pass.

## 5. Acceptance Rules Are Not Limited to Exact and Regex

An HTTP/JSON contract can contain many kinds of conditions. Pick the form suited to the consumer's real needs.

| Rule type | Example need | When to use | What is not guaranteed |
|---|---|---|---|
| Exact value | `status = PAID` | Logic depends on a single value, enum case, or specific status code | Does not verify other business branches |
| Type matcher | `amount` is an integer | Consumer handles a data type, independent of sample value | Does not guarantee `amount >= 0` |
| Regex matcher | `orderId` matches `^ORD-[0-9]+$` | Consumer depends on ID format | Does not guarantee the ID exists |
| Collection matcher | `items` is an array of properly structured elements | Consumer iterates over a variable-length list | Does not guarantee all business constraints of every item |
| Count rule | List has at least one element | Consumer cannot handle an empty list | Does not guarantee which element is business-valid |
| Property rule | Required field is present, correct type | Consumer accesses the field directly | Does not guarantee the value belongs to the right user |

Matchers differ in syntax and capability across Pact/SCC versions. For example, Pact's `eachLike` matcher typically describes the structure of repeating elements rather than locking an entire array to a snapshot; minimum counts and other constraints must be configured when the consumer has specific requirements.

### Lists: One Example Does Not Mean Always One Element

Suppose the stub returns:

```json
{
  "items": [
    { "sku": "SKU-1", "quantity": 2 }
  ]
}
```

If the consumer simply needs an array in which every element has a string `sku` and an integer `quantity`, the contract should allow different lists satisfying the same rule. Snapshotting the exact JSON above as an exact expectation inadvertently restricts the list to a single item `SKU-1` with quantity 2.

However, when the consumer needs to display at least one product to complete checkout, the matcher must also express the **at least one element** constraint. If the consumer must tolerate an empty cart, ensure tests cover that case rather than letting a one-element sample mislead the team into thinking it was tested.

### Missing Fields, `null`, Empty Strings, and New Fields

The following four cases are not equivalent:

- The `customerName` field **does not appear** in the object.
- The field is present with value `null`.
- The field is present with an empty string `""`.
- The field is present with a non-empty string, e.g., `"Lan"`.

If Java code calls `getCustomerName().trim()`, the first two cases can cause an error. A matcher checking only for string does not necessarily forbid empty strings; when the consumer genuinely requires non-empty data, choose a matcher or test expressing that requirement.

Adding response fields is generally compatible with consumers that ignore unknown fields, but JSON deserializer settings must be checked. If the client is configured to reject unknown properties or the schema enforces a closed policy, a new field can also break things. **Do not infer compatibility solely from the number of fields in an example.**

## 6. Distinguishing Expectations from Random Test-Environment Data

`ORD-42` in the example may be a fixed order ID created for one run, not an ID every provider in every environment must return. What should be kept stable might be:

- The request sends `GET /orders/42` for the scenario under test.
- The provider is in the state "order 42 is paid".
- The response has HTTP status 200 and `status = PAID`.
- `orderId` has a valid format and can be processed by the consumer.

However, if the response must correspond to **the exact record requested**, the matcher `^ORD-[0-9]+$` alone is insufficient: a provider returning `ORD-99` for `/orders/42` would still pass the matcher. When consistency between request and response is a consumer requirement, use fixture-bound values, matchers with appropriate constraints, values injected from provider state, or a complementary test verifying this relationship.

This scenario shows that acceptance rules are not merely choosing between "exact or regex", but **pinpointing the exact compatibility conditions the consumer depends on**.

### Provider State and Data Isolation

In Pact, `given("order 42 is paid")` describes the state that provider verification must prepare. With Spring Boot, a state handler can create test records via a repository or fixture. To keep examples meaningful and tests non-flaky:

1. Create the required state before each interaction, avoiding reliance on pre-existing data in a shared environment.
2. Fix or allocate IDs appropriate for the scenario; if IDs are generated dynamically, use a mechanism to pass values from provider state or design the request appropriately.
3. Isolate or clean up records after the interaction; inspect transaction boundaries carefully when requests are handled on another thread or process.
4. Keep provider states at the business-state level, without forcing the consumer to know table schemas or provider internals.

Flexible matchers prevent contracts from locking onto incidental data, but **do not replace** deterministic, repeatable test data setup.

## 7. Requests and Responses Have Different Verification Directions

An HTTP contract covers both the **consumer → provider** direction and the **provider → consumer** direction. Acceptance rules on each side answer different questions:

| Direction | What needs to be expressed | Example |
|---|---|---|
| Request from consumer | Which method, path, headers, body the consumer actually sends; if matchers exist, which requests the mock server accepts | `POST /orders` with JSON containing `customerId` and `items` |
| Response from provider | What status, headers, body the provider actually returns and which rules determine validity | `201 Created`; `orderId` matches pattern |

In a Pact consumer test, the mock server checks requests sent by consumer code and returns the example response. In provider verification, the tool uses the described request to call the real provider and then verifies the response against the contract. Thus, overly loose matchers on the **request** can hide a client sending the wrong format; overly loose matchers on the **response** can hide a provider returning data the consumer cannot understand.

An example like `Content-Type: application/json` is often an expectation directly tied to how the client decodes the response. Do not automatically omit headers, status, or path just because the body has matchers. Conversely, do not impose an unrelated header or field that the consumer does not actually depend on.

## 8. Designing Matchers Around Consumer Dependencies

Suppose the provider changes individual parts of the response in Section 1:

| Provider change | Overly strict example contract | Consumer-need-based contract |
|---|---|---|
| `orderId: "ORD-42"` → `"ORD-43"` | Fails if matched exact | Passes if consumer accepts any properly formatted ID |
| `amount: 125000` → `130000` | Fails if matched exact | Passes if consumer only needs an integer |
| `status: "PAID"` → `"CANCELLED"` | Fails | Also fails if the screen only handles paid orders |
| `currency: "VND"` → `"USD"` | Fails | Also fails if the consumer only supports VND |
| `amount: 125000` → `"125000"` | Likely fails | Fails when consumer requires a numeric type |
| Adding `discountCode` | May fail under whole-body snapshot comparison | Usually passes if consumer ignores new fields |

There is no "always use type matchers" or "always use exact" rule. Answer in order:

1. Does the consumer truly need an exact value or only the data type?
2. Does the consumer assume a format, non-emptiness, min/max thresholds, or relationships between fields?
3. If the provider returns a different value that still satisfies the matcher, will the consumer handle it properly?
4. If the provider returns the exact sample value in the wrong business context, will any test catch it?
5. When adding a field or increasing array length, do both the contract and consumer code permit it?

Only add matchers for clear reasons; at the same time, do not use sample values to mask a necessary rule.

## 9. Common Mistakes When Testing with Stubs

**Mistake 1: Consumer tests depend on the exact sample response.** The mock provider always returns `ORD-42`, so consumer code that accidentally writes `if (orderId.equals("ORD-42"))` still passes. Even though the contract allows `ORD-43`, consumer code is not necessarily generalized. Design client tests with varied appropriate values or verify variable-value handling outside the Pact-generating test.

**Mistake 2: Defining matchers broader than consumer capability.** If the consumer only accepts VND currency codes, using `stringType("currency", "VND")` lets a provider returning any string still pass verification. Contract tests stay green while the UI may display wrong prices.

**Mistake 3: Checking format and assuming semantics were checked.** The regex `^ORD-[0-9]+$` only speaks to the shape of the ID; it does not confirm the order exists, belongs to the right user, or matches the URL. Those conditions require provider state, application logic, and appropriate tests.

**Mistake 4: Inspecting only sample JSON when reviewing contracts.** Two Pact files with identical sample bodies yet different matching rules can accept vastly different responses. Reviews must examine examples, matchers, method/path, status, headers, and provider states alike.

**Mistake 5: Treating stubs as proof the provider is correct.** SCC stubs or Pact mock providers use sample data and rules to support consumer tests. Only provider verification checks whether the real provider implementation satisfies the contract.

## 10. Impact on Versioning, Pact Broker, and CI/CD

A contract is a versioned asset; changing a matcher also changes **the set of accepted data** even when the sample JSON does not change.

For example, version 1 accepts `orderId` matching regex `^ORD-[0-9]+$`. Version 2 changes it to exact `ORD-42`. Even though the sample response remains `ORD-42`, version 2 has narrowed the contract and can report incompatibility with providers returning other IDs. Conversely, switching from exact to `stringType` can widen the accepted set enough to let invalid IDs slip through.

With Pact and Pact Broker, the basic flow is:

1. Consumer runs tests and publishes the Pact with a **specific consumer version**, such as a commit or build version.
2. Provider fetches relevant contracts, prepares provider states, and runs provider verification.
3. Provider publishes verification results with a **specific provider version**.
4. The pipeline checks compatibility results of versions intended for deployment (for example via `can-i-deploy` with suitable Broker configuration).

With Spring Cloud Contract, changing matchers affects both generated provider tests and stubs supplied to consumers. Pipelines should generate/run provider tests and distribute the right stub versions according to project conventions. A consumer build passing only against an old stub does not prove compatibility with a new provider.

When reviewing pull requests that modify contracts, do not just inspect which JSON lines changed: inspect **the set of values the new matcher accepts or rejects**, its impact on existing consumers, and the actual versions verified in CI/CD.

## 11. Practice Exercise: Reasoning from a Contract

Consumer `receipt-web` receives the response:

```json
{
  "receiptId": "RC-9001",
  "state": "ISSUED",
  "total": 42000,
  "customerEmail": "lan@example.com"
}
```

Business requirements: the screen only displays issued receipts, requires `receiptId` in the form `RC-` plus digits, `total` is a non-negative integer, `customerEmail` is for displaying to the user (not sending emails), and the consumer does not depend on fixed values for variable fields.

Determine the appropriate rule kind for each field before looking at the suggestions:

| Field | Suggested rule | Reason |
|---|---|---|
| `receiptId` | Regex `^RC-[0-9]+$` | Format is needed, not exact `RC-9001` |
| `state` | Exact `ISSUED` | The screen specifically handles issued receipts |
| `total` | Integer type and non-negative rule | A type matcher alone is insufficient to exclude negative numbers |
| `customerEmail` | String; add non-empty or format constraint if UI depends on it | Do not lock onto `lan@example.com`; avoid redundant rules if only displayed |

The `total >= 0` part may require a range-capable matcher or an additional test depending on the tool and version used. A `customerEmail` matching a regex does not guarantee an existing or deliverable email address. Valid examples are test data; appropriate rules must derive from the consumer's usage capability.

### Self-Check Questions

1. Pact mock server returns `ORD-42`, provider returns `ORD-77`, and the matcher is `^ORD-[0-9]+$`. Does provider verification evaluate against the sample value or the matcher? **Against the matcher**; the new ID can pass.
2. Provider returns `amount = -5`, and the contract only declares `integerType`. Is it guaranteed to fail? **No**; a negative number is still an integer and requires an additional constraint.
3. If `orderId` in the body is required to match the exact order requested in the URL, is regex alone sufficient? **No**; regex does not check the relationship between two locations.
4. Does changing an example in a stub while keeping the matcher the same always change provider verification criteria? **Not necessarily**; sample values can change while acceptance rules remain identical, though exact-matched parts and affected requests must be checked.

## 12. Checklist Before Finalizing a Contract

- [ ] Every field is clearly categorized: **exact value**, **type**, **regex**, **collection**, or another constraint.
- [ ] Sample examples are valid under the matchers; consumer tests do not rely on incidental values.
- [ ] Real consumer dependencies such as status, currency, ID format, nullability, and minimum element counts are expressed.
- [ ] Rules are neither so strict as to lock onto accidental test data nor so loose as to accept data the client cannot handle.
- [ ] Request matchers are distinguished from response matchers, as are stub values from provider verification conditions.
- [ ] Provider states prepare independent, deterministic data with isolation/cleanup mechanisms.
- [ ] Contract versions, stubs, and verification results are linked to exact consumer/provider versions in the pipeline.

**Remember:** An example says "use this data for illustration or simulation"; an acceptance rule says "any data meeting this condition is considered conforming". In Pact and Spring Cloud Contract, good design needs both: examples make tests runnable and stubs producible; matchers express the real compatibility boundary between consumer and provider. When the two are kept distinct, contracts are less brittle while accurately catching changes that threaten integration.
