# Identifying Overly Strict or Overly Loose Contracts

## 1. Why Must You Identify Contract Strictness?

In contract testing, a contract describes the conditions a service must satisfy for its consuming service (consumer) to keep working. An overly strict contract causes even valid provider changes to fail tests. An overly loose contract lets dangerous changes pass CI, causing failures only when the consumer runs for real.

Therefore, a contract's quality is not measured by the number of assertions or checked fields. A good contract must verify **enough of the guarantees the consumer depends on**, while allowing the provider to change details the consumer does not care about.

This lesson belongs to the **Contract Design** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. In Java/Spring practice with Pact, Pact Broker, and Spring Cloud Contract, you will need to evaluate the strictness of matchers, sample data, provider states, and how tests run on both sides. The goal is catching integration-breaking changes without generating floods of false alarms.

We use an example of **checkout-service** calling **inventory-service** to retrieve stock information:

~~~http
GET /api/stock/SKU-123
Accept: application/json
~~~

The provider returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "name": "Bàn phím cơ",
  "available": 12,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

The consumer uses **sku** to correlate the result with the requested item, uses **available** to decide whether checkout is allowed, uses **backorder** to choose a processing flow, and parses **updatedAt** to display the update time. **name** is merely displayed on screen.

This dependency is the foundation for contract design. The sample response is illustrative data; it does not by itself imply that every field must always hold those exact values.

## 2. Two Extremes and Signs to Recognize Them

### Over-Specified (Overly Strict) Contracts

An overly strict contract imposes requirements beyond what the consumer actually needs. It may hard-code variable values, meaningless ordering, every header, or implementation details. Consequently, valid provider changes are flagged as incompatible.

Example: Pact requires **available** to always equal 12, **updatedAt** to always equal a specific timestamp, and **name** to always be `"Bàn phím cơ"`. When the provider updates stock to 7 or renames the display label, provider verification fails even though the consumer handles both properly.

Common signs:

- Equality matchers applied to dynamic data such as generated IDs, timestamps, quantities, balances, or display names.
- The contract copies the entire sample response, including fields the consumer never reads.
- Exact element ordering checked in arrays even when the consumer treats the array as an unordered collection.
- Hard-coding every header, query parameter, or formatting detail the consumer does not depend on.
- A change purely to the provider's internal representation breaks numerous consumer contracts.
- Test interactions rely on fixtures with unique values that do not reflect other valid data in real environments.

### Under-Specified (Overly Loose) Contracts

An overly loose contract fails to protect the conditions the consumer needs. Matchers might merely confirm a field exists or has a very generic type, while the consumer relies on formats, value sets, or relationships between fields.

Example: **sku** is only checked as a string, so a provider returning `"SKU-999"` for request `"SKU-123"` still passes. **updatedAt** is only checked as a string, so `"yesterday"` passes even though the consumer parses with `OffsetDateTime`.

Common signs:

- Checking only string/number types while omitting formats or value sets handled by the consumer.
- Not checking required fields, HTTP status, content type, or headers that affect decoding.
- Allowing nulls, absent fields, or empty arrays when the consumer does not handle those cases.
- Omitting relationships between request and response—for example, a returned identifier not matching the sent identifier.
- Using regexes broad enough to accept invalid data.
- Running only consumer tests against mocks without verifying whether the real provider fulfills the contract.
- Provider state data fails to represent key branches such as in stock, out of stock, or SKU not found.

### Distinguishing Contract Bugs from Test Bugs

A failing test does not automatically prove the provider broke compatibility. The cause may be overly strict matchers, wrong fixtures, missing provider state setup, or an unisolated test environment.

Conversely, a green test does not prove a contract is strong enough. If matchers omit a condition the consumer needs, tests can stay green while the application breaks on real data.

When investigating, ask two questions:

1. **If the provider makes this change, can the consumer observe it and be affected?**
2. **If this change is allowed through, does the contract still protect every assumption the consumer uses?**

If the first answer is no yet the test fails, check whether the contract is too strict. If the second answer is no yet the test stays green, the contract may be too loose.

## 3. Evaluating Each Component of an Interaction

Do not label an entire contract strict or loose based on a single matcher. One contract can be overly strict on **name**, overly loose on **sku**, yet balanced on **available**. Evaluate each part against consumer behavior.

| Component | Overly strict | Overly loose | Balanced for the stock example |
| --- | --- | --- | --- |
| HTTP status | Accepts only one status in all cases even though consumer supports multiple error flows. | Accepts any status. | Define separate interactions for success and each error response the consumer must handle. |
| Content-Type | Hard-codes unaffected parameters such as charset when the library does not depend on them. | Does not verify media type, letting consumer receive unexpected HTML or text. | Verify JSON media type matching how the consumer decodes it. |
| sku | Hard-codes one SKU for every request in the system. | Checks only string type. | In the interaction for SKU-123, require response to return exact SKU-123; other interactions use their own SKUs. |
| name | Equality match against sample name. | Accepts any JSON value, including object or null. | String if consumer only displays name; specify nullable if consumer supports null. |
| available | Must always be 12. | Checks only number while consumer needs non-negative integer. | Numeric type matching DTO; add domain-range check if that is a commitment the consumer needs. |
| backorder | Always false. | Checks only string or ignores field. | Boolean; provide interactions/provider states for both branches if consumer handles them. |
| updatedAt | Timestamp must match exact fixture instant. | Any string passes. | Timestamp format consumer can parse, with agreed timezone. |
| warehouses | Hard-codes exact elements and order when ordering has no meaning. | Verifies only array type without checking element structure. | Check element types/fields and minimum count if consumer requires it. |

### Consumer Dependency Matrix

Before writing matchers, note what the consumer does with each field:

| Field | What does the consumer do? | Observable condition needing protection |
| --- | --- | --- |
| sku | Compares against the sent SKU. | Must equal the code in the interaction's request. |
| name | Displays text. | String if UI does not support other types. |
| available | Compares with purchase quantity. | Number parseable into DTO type; value within supported business domain. |
| backorder | Chooses branch allowing backorder. | Boolean with accurate value in each scenario. |
| updatedAt | Parses and displays time. | Follows agreed format and timezone. |

This matrix separates three groups:

- **Structural conditions:** required fields, data types, objects/arrays, and nullability.
- **Representational conditions:** date-time format, UUID, identifier patterns, units, or character sets.
- **Semantic conditions:** returned code matches request, status belongs to values consumer understands, quantity satisfies business branch.

Not every condition fits a single matcher. Some conditions should be expressed via a separate interaction, dedicated provider state, or assertions in business tests. Place each condition in the test layer that proves it reliably.

## 4. Example of Spotting an Overly Strict Contract

Suppose the consumer needs to know the SKU code and stock quantity data type. The Pact is written as:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 có tồn kho")
        .uponReceiving("lấy tồn kho của SKU-123")
        .path("/api/stock/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .stringValue("name", "Bàn phím cơ")
            .integerValue("available", 12)
            .booleanValue("backorder", false)
            .stringValue("updatedAt", "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

In this example, **stringValue**, **integerValue**, and **booleanValue** express concrete values. If provider verification matches these fields by equality, the following changes will fail the test:

- **available** changes from 12 to 7 because a customer just bought items.
- **name** changes to `"Bàn phím cơ TKL"` because catalog updated the label.
- **updatedAt** changes to a new update timestamp.
- **backorder** switches to true when supply policy changes.

If the consumer genuinely needs the exact value of **sku** in this interaction, equality for **sku** makes sense. Applying that same equality matcher to every field does not.

A better-balanced version:

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .integerType("available", 12)
    .booleanType("backorder", false)
    .stringMatcher(
        "updatedAt",
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        "2026-12-10T09:00:00Z"))
~~~

Here:

- **sku** is fixed because it must correlate with the specific request.
- **name** only needs to be a string.
- **available** must be an integer while its value can vary.
- **backorder** must be a boolean; test true and false branches in appropriate interactions/provider states.
- **updatedAt** must follow the chosen UTC timestamp pattern; the example value only serves the mock.

The regex above illustrates a UTC timestamp down to seconds, not a full calendar validator. If the API allows `+07:00` offsets, the regex must be expanded and checked with an appropriate parser. Avoid writing a regex narrower than the real commitment.

**How to tell whether to loosen a matcher:** prove that the consumer does not depend on the specific value. If consumer code compares **available == 12** to make a decision, the equality test reflects a real assumption—yet should that assumption exist? Usually the consumer must handle any valid quantity. In that case, fix consumer code and the contract together, rather than merely loosening the matcher to make CI green.

## 5. Example of Spotting an Overly Loose Contract

Consider a contract verifying only types:

~~~java
.body(new PactDslJsonBody()
    .stringType("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .numberType("available", 12)
    .stringType("backorder", "false")
    .stringType("updatedAt", "2026-12-10T09:00:00Z"))
~~~

This contract can miss issues:

- **sku** is a string yet does not match the requested SKU.
- **available** could be a decimal number while the Java DTO uses `int`.
- **backorder** is described as a string, whereas the API and DTO expect a boolean.
- **updatedAt** is a string yet might not parse.
- The contract leaves unspecified which fields are required, nullable, or allowed to be absent.

If the consumer deserializes directly into:

~~~java
record StockResponse(
    String sku,
    String name,
    int available,
    boolean backorder,
    OffsetDateTime updatedAt
) {}
~~~

then a wrong-type or wrong-format response can throw runtime errors. A broad type matcher does not protect this DTO's contract.

Fix it by designing matchers to match exact types and formats, while adding interactions expressing request/response correlation:

~~~java
.path("/api/stock/SKU-123")
.method("GET")
.willRespondWith()
.status(200)
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .integerType("available", 12)
    .booleanType("backorder", false)
    .stringMatcher(
        "updatedAt",
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        "2026-12-10T09:00:00Z"))
~~~

Do not stop here if the consumer has additional semantic conditions. For example, a negative integer can still satisfy an integer type matcher. If checkout rejects negative quantities, test the domain-range condition in the appropriate layer; type matchers do not replace validation.

## 6. Matcher Types and Their Limits

| Matcher type | What does it protect? | What can slip through? | When to use |
| --- | --- | --- | --- |
| Equality | Specific value equals expected value. | Other valid values may be rejected. | ID must match request, status code in a specific scenario, protocol constants. |
| Type | Data type compatible with consumer. | Wrong domain value, wrong format, broken relationships. | Names, quantities, booleans, or structures read by type. |
| Regex/pattern | String matches pattern. | Deep semantics, nonexistent dates, nonexistent IDs. | Identifiers, timestamps, reference codes with stable formats. |
| Type + format | Both right type and right representation. | Unexpressed business rules. | String fields carrying timestamps or UUIDs. |
| Value set (enum) | Value lies within set consumer understands. | Provider may introduce new states the consumer cannot handle yet. | Closed statuses or agreed business branches. |
| Array matcher | Element structure/shape per template and element count per matcher. | Cross-element relationships or business aggregates. | Warehouse lists, line items, or errors. |

In Pact, DSLs like **stringType**, **integerType**, **booleanType**, **stringMatcher**, and object/array matchers express varying commitment levels. In Spring Cloud Contract, **bodyMatchers** with **byEquality()**, **byType()**, or **byRegex()** capture similar ideas. Matcher details and syntax must follow your project's library version.

### Missing Fields, Nulls, and Default Values

The following three responses are not identical:

~~~json
{ "name": "Bàn phím cơ" }
~~~

~~~json
{ "name": null }
~~~

~~~json
{ "name": "" }
~~~

The first has the field absent; the second has the field present as null; the third is an empty string. Java DTOs, Jackson configuration, and consumer logic can process them differently. If the consumer requires **name** to always be a non-empty string, a string-type matcher alone is insufficient. If the consumer accepts null or absence, specify handling clearly and write tests for that exact state.

Similarly, a missing array differs from an empty array. If the consumer assumes at least one warehouse, the contract must protect that condition or a business test must verify it. Checking only array type is not enough.

### Extensible Objects and Arrays

Consumers can often ignore new fields in JSON objects, so adding a field on the provider does not necessarily break compatibility. However, this depends on deserializer configuration and how the consumer maps data. If the application enables rejecting unknown properties, a new field can cause errors even though contract matchers ignore that field.

For arrays, determine whether the consumer depends on:

- the type of each element;
- minimum or maximum count;
- element ordering;
- uniqueness of identifiers;
- relationships between elements.

If the consumer simply iterates through a list, hard-coding order is usually too strict. If the consumer picks the first element as the preferred warehouse, order may be part of the contract. Base this on consumer code and the agreed API specification.

## 7. Applying the Principles in Spring Cloud Contract

Spring Cloud Contract (SCC) allows defining contracts via DSL, generating provider-side tests and consumer stubs. A response contract can use fixed examples while applying matchers to fields permitted to vary:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_sku_123'
    request {
        method 'GET'
        url '/api/stock/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            name: 'Bàn phím cơ',
            available: 12,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.name', byType())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

Read the example in two parts:

- **body** holds sample data used when generating stubs/tests.
- **bodyMatchers** defines the matching level for each JSON path when checking responses.

Omitting all matchers and using equality on every sample value can make the contract overly strict. Using only **byType()** on every path can make it overly loose for SKU, timestamps, and statuses. Check matching direction, request/response rules, and the exact behavior of the SCC version in use.

In both Pact and SCC, do not copy matchers across DSLs without checking semantics. Matcher names may look similar while declaration placement, array handling, omitted-field behavior, or sample values differ.

## 8. Validating Contracts with Deliberate Changes

A useful way to evaluate strictness is creating a change table and predicting results before running verification. This checks whether matchers reflect actual consumer dependencies.

Suppose the balanced contract from Section 4:

| Provider change | Expected result | Explanation |
| --- | --- | --- |
| **available**: 12 → 7 | Pass | Integer type still holds; stock count is allowed to vary. |
| **available**: 12 → "12" | Fail | JSON type changed, risking deserialization failure. |
| **sku**: "SKU-123" → "SKU-999" | Fail | Response no longer matches request. |
| **name**: "Bàn phím cơ" → "Bàn phím cơ TKL" | Pass | Consumer only needs a string. |
| **backorder**: false → true | Passes type matcher | Yet needs a true-branch test to confirm consumer handles it properly. |
| **backorder**: false → "false" | Fail | String is not a boolean. |
| **updatedAt**: another valid UTC timestamp | Pass | Time varies with data. |
| **updatedAt**: "yesterday" | Fail | Does not match format. |
| **updatedAt**: "2026-99-99T09:00:00Z" | May pass sample regex | Regex checks character shape, does not validate calendar dates. |
| Add **category** | Usually passes | If consumer ignores new fields and tool does not require exact object. |
| Remove **backorder** | Fails if field required | Consumer needs the field to choose processing branch. |

### Verification Workflow

1. Pick a real interaction and explicitly record the provider state.
2. List one valid change the consumer must accept and one breaking change the consumer must reject.
3. Run consumer tests against the Pact mock server or SCC stub to confirm the client uses contract data properly.
4. Run provider verification with the matching provider state to check the real response.
5. Compare results with predictions. If a valid change is rejected, check if matchers are too strict. If a breaking change is accepted, check if matchers are too loose.
6. Adjust matchers only after confirming consumer dependencies; then re-run relevant interactions.

This is a contract-design validation exercise, not a reason to tamper with production responses. Perform it on fixtures, stubs, or an isolated test environment.

## 9. Provider States and Test Data Can Skew Evaluation

Provider states prepare data so an interaction can be verified independently. If states are unclear, tests may fail due to missing data or leftover state from previous tests. Developers sometimes loosen matchers to get past fixture bugs, inadvertently weakening the contract.

For example, state `"SKU-123 có tồn kho"` should set up a deterministic record for SKU-123 with explicit quantity and backorder flag. Every verification run needs reproducible input data. Avoid relying on a shared database or test execution order.

In Spring applications, use a dedicated test database, rolling-back transactions, fixture resets, or dedicated database containers. Pick an approach fitting the test architecture and lifecycle. Do not let tests wipe shared data.

Distinguish three kinds of failures:

- **State setup failure:** endpoint returns 404 because the fixture did not create the SKU. Inspect state handlers and data.
- **Contract failure:** provider returns string instead of integer or returns a different SKU. Fix provider or align contract to consumer needs.
- **Environment failure:** provider fails to start, wrong port, unavailable dependency. Fix test runner configuration.

Do not loosen matchers to mask an environment or provider-state bug. Nor should you keep equality on every value just to keep fixture tests green.

## 10. Connecting Contract Evaluation to CI/CD and Pact Broker

A well-designed contract must be checked against exact consumer and provider versions. A Pact Broker workflow usually comprises:

1. Consumer CI runs Pact tests, produces pact artifacts, and publishes them with the consumer's version/commit.
2. Provider CI fetches matching pacts from the Broker, sets up provider states, and runs provider verification.
3. Provider publishes verification results tagged with the tested provider version.
4. Before deployment, use **can-i-deploy** to check whether relevant versions have compatibility results for the target environment.

Example flow:

~~~text
checkout-service vA
    | consumer test + publish pact
    v
Pact Broker <---- provider verification ---- inventory-service vB
    |
    | can-i-deploy checkout-service vA / inventory-service vB
    v
Deployment gate
~~~

Pact Broker tracks participants, versions, and verification results. It does not automatically fix an overly strict contract, nor does it detect an overly loose matcher once verification passes. Matcher quality must still be designed and reviewed from the consumer perspective.

When consumer or provider changes:

- If renaming fields or changing types, identify which consumers depend on that field and which verifications must run.
- If adding optional fields, verify deserializer config and consumer unknown-properties behavior.
- If changing enums/statuses, confirm consumers handle new values or reject them explicitly.
- If changing timestamp or ID formats, verify parsers and matchers update together.
- If loosening a matcher is needed, require justification and a test demonstrating the valid change the consumer must accept.

With Spring Cloud Contract, use versioned contract/stub artifacts, provider tests generated from contracts, and consumer tests against the exact stub version. Even though management differs from Pact Broker, the principle remains verifying compatibility between versions bound for deployment, not testing against an arbitrary stub.

Do not put tokens, personal data, or real customer records into published pact/stub artifacts. Use synthetic data, test-dedicated IDs, and isolated states.

## 11. Checklist for Evaluating a Contract

Before accepting a new contract or matcher change, answer for yourself:

**On the consumer side**

- Does the consumer actually read or depend on this field?
- Does it compare exact values, parse formats, or branch on a set of values?
- Does the consumer handle missing fields, null, unexpected values, and empty arrays?
- Do DTOs, serializers/deserializers, and application logic share the same expectations as the matchers?

**On the matcher side**

- Is equality applied only to data that must stay fixed in this interaction?
- Are type matchers specific enough (integer/boolean/object/array) for the type the consumer needs?
- Do regexes reflect real formats without being too narrow or too wide?
- Are required fields and request/response relationships protected?
- Do array matchers check element structure and ordering according to actual needs?

**On testing and release**

- Do consumer tests invoke the real client through mocks/stubs?
- Does provider verification run against reproducible states?
- Are important business branches tested?
- Are test results tied to versions/commits and used at the deployment gate?
- Do matcher changes clearly explain why commitment levels increased or decreased?

If the answer for a condition the consumer depends on is "unchecked", the contract may be too loose. If the contract checks details the consumer does not care about, examine whether that constraint is overly strict.

## 12. Applied Exercise

Suppose **payment-service** returns:

~~~json
{
  "paymentId": "71d05e6b-2dd5-42d5-a7e5-e0c479607df3",
  "orderId": "ORD-508",
  "status": "PAID",
  "amount": 259000,
  "currency": "VND",
  "processedAt": "2026-12-10T10:15:30Z"
}
~~~

Consumer **order-service**:

- compares **orderId** against the sent order;
- handles only two statuses **PAID** and **DECLINED**;
- uses **amount** for display and total reconciliation;
- supports only **VND**;
- parses **processedAt** into `OffsetDateTime`;
- does not use **paymentId** beyond logging.

A reasonable design can be:

| Field | Recommendation | Reason |
| --- | --- | --- |
| paymentId | UUID format/type | Consumer does not depend on specific values yet needs ID format if logging/tracing. |
| orderId | Equality per request | Must not attach payment to another order. |
| status | Value set PAID/DECLINED; interactions for each branch | Consumer only understands two statuses. |
| amount | Appropriate numeric type and needed domain-range check | Do not lock to 259000 if amount depends on order; avoid floating point for money. |
| currency | Equality VND in this contract | Consumer only supports VND. |
| processedAt | Timestamp with timezone in agreed format | Timestamp varies yet must remain parseable. |

Evaluate these changes:

1. **paymentId** changes to another UUID: should pass.
2. **orderId** changes to ORD-999: must fail for request ORD-508.
3. **status** changes to REFUNDED: must be caught if consumer does not support it yet.
4. **amount** changes to string `"259000"`: must fail if contract requires a JSON number.
5. **processedAt** changes to `"10/12/2026"`: must fail because consumer cannot parse it.
6. Provider adds **processorReference**: may pass if consumer ignores new fields and deserializer config allows it.

Explain why each change must pass or fail. If a valid change fails, identify which matcher is hard-coding variable data. If a breaking change is accepted, add the condition in the right place and create an interaction representing the needed consumer behavior.

## 13. Conclusion

Identifying overly strict or overly loose contracts begins with understanding what the consumer truly depends on. Overly strict contracts turn example data into constants, hindering safe provider changes. Overly loose contracts check only the surface, letting type, format, value, and data-relationship bugs slip through.

In Pact and Spring Cloud Contract, choose equality for truly fixed value commitments, type for structures allowed to vary, and format or value sets for data bound to representational rules. Combine consumer tests, provider verification, isolated provider states, and pre-deployment version checks so contracts protect the true integration boundaries between Java/Spring services.
