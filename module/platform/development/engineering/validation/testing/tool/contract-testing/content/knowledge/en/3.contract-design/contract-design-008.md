# Semantic Guarantees That Cannot Be Inferred from Data Types

In API contract design, a schema tells you what **shape** the data has: `quantity` is an integer, `status` is a string, `expiresAt` is a date-time formatted string. Yet consumers also rely on the **meaning** of that data: quantity must be positive, status must reflect real outcomes, expiration must come after creation time, and retrying the same request must not deduct stock twice.

Those are **semantic guarantees**: rules about meaning, relationships between values, business preconditions, state transitions, and API behavior over time. They can be violated even when every request/response is valid under JSON Schema, OpenAPI, or Java types.

In Java/Spring, Pact and Spring Cloud Contract help turn observable expectations into contract tests; Pact Broker helps track contracts and verification results by version. However, no data-type matcher proves all business rules by itself. This lesson shows how to identify semantic guarantees, express them as verifiable scenarios, and choose the right test layer for each kind of guarantee.

## 1. A Type-Valid Response Can Still Violate the Contract

Suppose Inventory Service returns reservation details:

```json
{
  "reservationId": "res-421",
  "sku": "SKU-42",
  "quantity": 2,
  "availableRemaining": 3,
  "status": "RESERVED",
  "createdAt": "2026-12-12T09:00:00Z",
  "expiresAt": "2026-12-12T09:15:00Z"
}
```

A schema can require `reservationId`, `sku`, and `status` to be strings; `quantity` and `availableRemaining` to be integers; and the two timestamps to be `date-time` strings. None of that answers:

- Is `quantity = -2` accepted, even though it is still an integer?
- If stock before reserving was 5 and 2 were reserved, why must `availableRemaining` be 3?
- Is `status = "RESERVED"` valid if data was not actually reserved?
- Must `expiresAt` be greater than `createdAt`?
- Does resending the request due to a timeout create another reservation or deduct more stock?
- Is a consumer in tenant A allowed to view a reservation belonging to tenant B?
- When stock is insufficient, which error must the API return and may stock be modified?

These questions are *semantic*, because their answers depend on agreed communication and business rules, not inferable solely from `string`, `integer`, or `boolean`.

| Guarantee | Data-type constraint | Semantic rule that must be published |
|---|---|---|
| Order quantity | `quantity: integer` | Must be greater than 0, not exceeding allowed reservation limit |
| Currency | `amount: integer`, `currency: string` | What unit is used, how rounding works, which currency codes are supported |
| Expiration | `expiresAt: string(date-time)` | UTC or which timezone, whether after creation time, how expiration is interpreted |
| Status | `status: string` | Valid statuses, state transition conditions, and consequences of each status |
| Identity | `customerId: string` | Which tenant the ID belongs to, who has access, whether reusable |
| Pagination | `cursor: string` | How long the cursor stays valid, ordering, and page stability |
| Retrying requests | `idempotencyKey: string` | Whether resending with the same key causes additional side effects |
| Asynchronous processing | `status: "ACCEPTED"` | Whether accepted means completed or merely enqueued |

Data types are a necessary condition. A trustworthy contract must explicitly state the behaviors the consumer actually relies on.

## 2. Categories of Semantic Guarantees to Look For in API Design

### 2.1. Value Domains, Units, and Rounding Rules

A numeric field can carry very different meanings depending on the domain. `amount = 12500` could mean 12,500 VND, 125.00 USD if stored in cents, or another measurement. The `integer` type carries no unit information.

For example, a payment API should clarify:

- Does `amountMinor` represent the currency's minor unit by convention, or does `amount` represent the major unit?
- Does `currency` use ISO 4217 codes or a custom set?
- Are negative amounts strictly for refunds or never accepted?
- Which rounding method do tax, discount, and fee calculations use?
- Is `0` accepted for free transactions?

Even a schema with `minimum: 0` cannot express "total equals sum of line items plus tax minus discount under rounding rule X". That is a **cross-field invariant**; verifying it requires test data and an expected-result oracle.

### 2.2. Meaning of HTTP Status Codes and Business Error Codes

Two APIs both returning `200 OK` and valid JSON can still differ in meaning. Consumers need to know whether `200` means processing completed, only accepted, or returning current state. Similarly, `202 Accepted` typically indicates a request was accepted for further processing, not that the task has succeeded.

For a reservation API, teams might agree:

- `201 Created`: reservation created and persisted.
- `422 Unprocessable Content`: syntactically valid request violating business rules, e.g., `quantity <= 0`.
- `409 Conflict`: insufficient stock or idempotency key reused with a different payload, with distinct business error codes to tell them apart.
- `404 Not Found`: SKU does not exist or is hidden under access policy.

The key is not picking that exact code set for every system; **the contract must record the codes and meanings the API itself has committed to**. Consumers must not guess that `409` always means out-of-stock or `404` always means the resource permanently does not exist.

### 2.3. Relationships Between Fields

Per-field type constraints cannot express relationships between them. For example:

- `createdAt < expiresAt`;
- `availableRemaining = stockBefore - reservedQuantity` assuming no other concurrent transactions;
- `total = subtotal + tax - discount` under the rounding policy;
- if `status = "REJECTED"`, `reservationId` may have to be absent;
- if `status = "RESERVED"`, the reservation must be lookable and stock updated.

Specifications can partially assist via enums, conditional rules, or composite schemas. Yet invariants depending on system state usually must be checked against the real provider, where storage and data operations live.

### 2.4. Lifecycle and State Transitions

`status: string` does not reveal the state machine. For reservations, rules might be:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Reservation succeeded
    RESERVED --> CONFIRMED: Confirm order
    RESERVED --> CANCELLED: Cancel before deadline
    RESERVED --> EXPIRED: Expired
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The diagram is a design example, not a Pact or Spring Cloud Contract default. The contract must decide whether `CONFIRMED → CANCELLED` is allowed, whether confirmation is possible after expiration, and what error the API reports on invalid state transitions. Checking that `status` belongs to an enum covers only a tiny fraction of the guarantee.

### 2.5. Idempotency and Side Effects

A POST request can be schema-valid yet cause severe bugs if a client retries after a timeout and the provider executes the business action twice. Therefore, define **idempotency** rules: with the same key and same payload within the committed validity window, the provider returns an equivalent result without repeating side effects.

This guarantee must clarify key scope (per tenant, endpoint, or system-wide), key retention period, how same-key different-payload conflicts are handled, and the response on replay. An `idempotencyKey` of type `string` carries none of those rules automatically.

### 2.6. Time, Ordering, Consistency, and Asynchronous Processing

The `date-time` type is insufficient to tell whether a timestamp is interpreted in UTC or an offset, which timestamp anchors expiration, and what update lag is permitted. In event-driven systems, event JSON can be valid while the consumer still fails if events arrive out of order, duplicated, or published before a transaction commits.

Agree explicitly on:

- Does the read API provide **strong consistency** or **eventual consistency**; after a successful write, when is the record readable?
- Can a message be delivered multiple times; which key must the consumer deduplicate by?
- Is ordering guaranteed per aggregate, per partition, or not guaranteed?
- What does `202 Accepted` mean and where does the consumer obtain the final outcome?
- Do pagination cursors guarantee no skipped or duplicated items under concurrent data changes?

Time-dependent or multi-step guarantees often need integration/scenario tests or specialized messaging tests. Avoid turning a CI-specific latency into a contract condition unless the API actually commits to it.

### 2.7. Identity, Access Control, and Data Scope

`userId`, `tenantId`, and tokens may all have valid string types, yet access control may still be broken. For example, a provider returning tenant B's reservation to tenant A's token is a severe semantic violation. Contracts can note `403` or `404` responses per API policy, yet dedicated authorization tests are needed to prove data is truly isolated. Contract tests do not replace full security testing.

## 3. Running Scenario: Reserving Stock in Inventory Service

Suppose Order Service is the consumer and Inventory Service written in Spring Boot is the provider. Both agree on the request:

```http
POST /api/reservations
Content-Type: application/json
Idempotency-Key: order-501-reserve

{
  "sku": "SKU-42",
  "quantity": 2
}
```

A sample success response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-501",
  "sku": "SKU-42",
  "quantity": 2,
  "availableRemaining": 3,
  "status": "RESERVED"
}
```

Before the request, SKU-42 has 5 available units. The contract needs to describe more than "body contains strings and integers":

1. **Precondition:** SKU-42 exists and has 5 available units in test data.
2. **Bounds:** `quantity` must be greater than 0 and not exceed allocatable stock.
3. **Success outcome:** creates reservation with `status = RESERVED` and remaining available quantity 3.
4. **No side effects on error:** requests with invalid quantity or insufficient stock must not decrease stock.
5. **Replay:** resending the same `Idempotency-Key` with the same payload does not reserve more stock; returns the same `reservationId` per the published response policy.
6. **Key conflict:** reusing the same key with a different payload returns a deterministic error without silently creating a new reservation.
7. **Data scope:** tokens from another tenant cannot view or modify this reservation.

Table of concrete scenarios:

| Initial state | Action | Observable expectation |
|---|---|---|
| SKU-42 has 5 left | Reserve 2, key `key-1` | `201`; reservation created; 3 remaining |
| SKU-42 has 5 left | Reserve 0, key `key-2` | `422`, `code=INVALID_QUANTITY`; still 5 remaining |
| SKU-42 has 5 left | Reserve 6, key `key-3` | `409`, `code=INSUFFICIENT_STOCK`; still 5 remaining |
| SKU-42 already reserved 2 with `key-1` | Resend same body, same key | Same reservation ID; still 3 remaining |
| SKU-42 already reserved 2 with `key-1` | Send body quantity 1 with same key | `409`, `code=IDEMPOTENCY_CONFLICT`; still 3 remaining |

This is an **illustrative contract design**: status codes, error codes, and replay behavior apply only if both sides truly agreed on them. Another system might choose to return `200` on replay; in that case, describe and test that system's exact policy.

## 4. Turning Verbal Guarantees into Testable Conditions

Each guarantee should be written as **initial state → action → observable outcome**. Ask in turn:

1. What does the consumer depend on? If the provider acts differently, will the consumer miscalculate, misdisplay, or cause side effects?
2. Which initial conditions must be controlled to predict the outcome?
3. Which request or message represents the scenario?
4. What is observable at the API boundary: status, body, headers, or events?
5. Is it also necessary to observe state after the call or across a sequence of calls to prove invariants?
6. Should the guarantee be checked with one representative value, multiple boundary values, or multiple sequential states?

Examples turning vague phrasing into testable guarantees:

| Vague description | Testable guarantee |
|---|---|
| "Quantity must be valid" | If `quantity <= 0`, return `422/INVALID_QUANTITY` and create no reservation |
| "Do not over-reserve stock" | When 5 remain and 6 are requested, return `409/INSUFFICIENT_STOCK`; 5 still remain |
| "Safe retries" | Same key and body within validity window return same reservation ID, decrementing stock only once |
| "Correct status" | Return `RESERVED` only after persisting reservation and adjusting stock |
| "API returns expiration" | `expiresAt` is greater than `createdAt`, in UTC, matching TTL if TTL is an official commitment |
| "Customers only see their own data" | Tenant B cannot read Tenant A's reservations per access-control policy |

To catch real violations, construct counterexamples or boundary values: 0, negative, over-limit, missing field, replay with same key, replay with different payload, invalid state transition, ID belonging to another tenant. Testing only the "happy path" with one sample JSON easily misses the essence of the guarantee.

## 5. Pact: Expressing Interaction Expectations, While Knowing Limits

Pact is consumer-driven: consumer-side tests describe requests to send and responses to receive from the provider. The mock server checks whether the consumer generates the request per the contract; provider verification later replays that request against the real provider application and compares responses.

Pact DSL allows matching by type, regex, or exact value. For instance, `integerType("quantity")` describes an integer type; `stringValue("code", "INVALID_QUANTITY")` requires the exact error code. **Type matchers do not replace value rules.** Negative numbers are still integers; `"SUCCESS"` may be type-valid yet semantically wrong.

### 5.1. Turning a Business Error into a Pact Interaction

Java/Pact JVM example with JUnit 5; imports and dependency configuration are omitted for contract clarity:

```java
@Pact(consumer = "Order Service", provider = "Inventory Service")
RequestResponsePact quantityCannotBeZero(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 has five units available")
        .uponReceiving("a request to reserve zero units")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Idempotency-Key", "invalid-quantity-001"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerValue("quantity", 0))
        .willRespondWith()
        .status(422)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INVALID_QUANTITY"))
        .toPact();
}
```

Here, `quantity = 0` is an intentionally invalid input under business rules; `code = INVALID_QUANTITY` is a semantically meaningful expectation. This contract causes provider verification to catch if Inventory Service returns `201` or another error code for the described scenario.

However, a single interaction with value 0 **does not prove all negative numbers are rejected**, does not prove failed requests leave stock unchanged, and does not prove retry rules. Those obligations require additional interactions or appropriate stateful tests.

### 5.2. Provider States Create Reliable Preconditions

Pact provider verification uses state names in `given(...)` to set up the environment. An illustrative Spring handler could be:

```java
@State("SKU-42 has five units available")
void sku42HasFiveUnits() {
    inventoryTestFixture.replaceAvailable("SKU-42", 5);
}
```

`inventoryTestFixture` represents a project fixture utility, not a Pact API. It must prepare consistent data in the test database, handle pre-existing records, and isolate parallel runs. When provider verification calls the endpoint, the real application's response is compared against the Pact.

If the provider returns the right `422/INVALID_QUANTITY` yet accidentally deducts one unit of stock, **the standalone Pact interaction can still pass** because it does not observe post-request state. Therefore, combine it with provider tests that can inspect the repository or a state-reading API.

### 5.3. Distinguishing a Single Interaction from Multi-Call Relationships

Pact normally verifies interactions independently; do not rely on interaction execution order to prove a sequence of state changes. The guarantee "the same idempotency key does not reserve stock twice" is a relationship **between two requests and the subsequent state**. Test this relationship using stateful provider tests or integration tests with isolated data.

Spring Boot + MockMvc example illustrating the replay guarantee; real projects must supply `inventoryTestFixture` and dedicated test database configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationSemanticsTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired InventoryTestFixture inventoryTestFixture;

    @Test
    void retryWithSameKeyDoesNotReserveTwice() throws Exception {
        String sku = "SKU-SEMANTIC-42";
        inventoryTestFixture.replaceAvailable(sku, 5);

        String body = """
            {"sku":"SKU-SEMANTIC-42","quantity":2}
            """;

        MvcResult first = mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-retry-42")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        MvcResult replay = mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-retry-42")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        String firstId = mapper.readTree(
            first.getResponse().getContentAsString()
        ).path("reservationId").asText();

        String replayId = mapper.readTree(
            replay.getResponse().getContentAsString()
        ).path("reservationId").asText();

        assertEquals(firstId, replayId);
        assertEquals(3, inventoryTestFixture.available(sku));
    }
}
```

The test inspects both the response and the remaining state, thereby proving the side effect occurs exactly once in this scenario. Keys and SKUs must be isolated per test, data must be reset, and if the system supports concurrent requests, dedicated concurrency tests are also needed. The example assumes the API returns `201` on replay per the agreement chosen in Section 3.

## 6. Spring Cloud Contract: Encoding Meaningful Cases

With Spring Cloud Contract (SCC), the provider can manage contract files and use Verifier to generate tests running against the Spring application; Stub Runner provides stubs for consumers. A Groovy contract for rejecting an invalid quantity:

```groovy
Contract.make {
    description "Reject a reservation with zero quantity"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Idempotency-Key", "invalid-quantity-001")
        }
        body(
            sku: "SKU-42",
            quantity: 0
        )
    }

    response {
        status 422
        headers {
            contentType(applicationJson())
        }
        body(code: "INVALID_QUANTITY")
    }
}
```

Verifier can generate tests confirming the provider truly returns the committed response for this request. Generated stubs help the consumer verify how the client handles the `INVALID_QUANTITY` error. They do not by themselves prove the provider preserves stock on error or maintains idempotency across multiple calls.

Data states used by generated tests must be prepared in the provider's test base class or appropriate fixtures. To verify "deducts stock only once", add corresponding stateful tests; do not try to express every invariant with a body matcher.

A public API can also publish an OpenAPI schema with `minimum`, `enum`, `format`, and required rules, and then use SCC or integration tests to verify business behavior. **Schemas, contract interactions, and stateful tests are complementary layers of evidence**, not three ways to rewrite the same check.

## 7. Selecting Test Layers by Guarantee Type

Not every semantic clause fits the same kind of test. Choose tools based on observability conditions:

| Guarantee to prove | Recommended test layer | Reason |
|---|---|---|
| Body has published fields, types, and formats | Schema check, Pact matcher, or SCC matcher | Observable within a single request/response |
| When quantity = 0, returns `422` and specific error code | Pact interaction or SCC contract | Deterministic request and response |
| When stock is 5, reserving 2 returns values per rule | Pact/SCC with deterministic provider state | Response depends on precondition |
| Failed request leaves stock unchanged | Provider integration test reading state after call | Must check side effects outside the response |
| Replay with same key creates no second reservation | Stateful integration test with at least two calls | Multi-step relationship |
| Two concurrent requests do not over-reserve | Concurrency test on provider | Must observe contention and atomicity |
| Tenant A cannot read Tenant B's data | Access-control and tenant-isolation tests | Depends on identity, policy, and state |
| Duplicate events are processed once | Consumer/subscriber integration test with broker or fixture | Involves multiple messages and processing state |
| Response latency stays below SLO | Performance/load test | Unstable if measured as an ordinary contract interaction |
| Vendor API still behaves as documented | Sandbox smoke tests and monitoring, beyond consumer stub tests | Only the vendor controls the real provider |

The testing layers can be visualized as follows:

```mermaid
flowchart TD
    A[Verbally described guarantee] --> B{Observable in one interaction?}
    B -->|Yes| C[Pact or Spring Cloud Contract]
    B -->|No| D{Depends on multiple calls, state, or concurrency?}
    D -->|Yes| E[Provider integration or scenario test]
    D -->|No| F[Security, performance, end-to-end, or monitoring]
    C --> G[CI checks contract versions]
    E --> G
    F --> G
```

The goal is having **sufficient evidence for guarantees**, not forcing every check into Pact or SCC files. A complete semantic contract can be expressed through documentation, contract interactions, stateful tests, and release policies combined.

## 8. Designing Matching Values Without Losing Meaning

### 8.1. When to Match Exactly?

Use exact values for values with stable meaning in the test scenario:

- Error code `INVALID_QUANTITY` when `quantity = 0`.
- Status `RESERVED` after reservation succeeds.
- `availableRemaining = 3` when input stock is fixed at 5 and 2 are reserved with no concurrent updates.
- Behavior-driving headers the consumer needs exactly, if the API explicitly commits to them.

If relying on a deterministic test state yet still using an "any integer" matcher for `availableRemaining`, tests can miss cases where the provider returns 0, -1, or 5 without updating stock.

### 8.2. When to Use Matchers?

Use matchers for varying values where the consumer does not depend on a single concrete value:

- `reservationId`: right type and published ID format, not necessarily equal to `res-501`.
- `createdAt`: valid timestamp in the agreed format, not fixed to test execution time.
- `traceId`: valid ID syntax, not locked to a specific UUID.

However, date-time matchers do not prove `expiresAt > createdAt`; ID matchers do not prove the ID belongs to the accessing tenant; numeric matchers do not prove calculation formulas. Those guarantees require additional assertions over two fields, preconditions, or system state.

### 8.3. Distinguishing Absent, Null, Empty, and Default Values

The following responses may be type-compatible yet semantically different:

```json
{}
```

```json
{"discount": null}
```

```json
{"discount": 0}
```

Consumers need to know: does absent `discount` mean no discount applied, unknown, or missing-data error? Does `0` mean discount was calculated as zero or the system used a default? For booleans, `false` differs from "unknown" if the API is tri-state.

Explicitly document required fields, the meaning of null, and default policies. For Java consumers, also inspect how Jackson deserializes missing, null, and zero values, especially when using primitives versus wrapper types.

## 9. Contract Evolution: Breaking Changes Might Not Alter the Schema

A change is considered safe when supported consumers continue functioning properly under the guarantees they rely on. Certain changes break semantics while producing almost no data-type diffs:

| Provider change | Why dangerous despite valid schema? | Needed test/measure |
|---|---|---|
| `amount` previously in VND, now in thousands of VND | Same integer yet displayed/charged amount is wrong | Contract states unit explicitly; representative value assertions |
| `status = "PAID"` previously meant settled, now means processing | Consumer permits shipping too early | State transition tests and status documentation |
| Reservation TTL previously 15 minutes, now 5 minutes | Same timestamp type yet consumer expires unexpectedly | TTL commitment, boundary tests, and migration plan |
| POST replay now creates a new ID | JSON and HTTP status may still look valid | Multi-step idempotency tests |
| List switched from newest-first to arbitrary order | Consumer may skip items while paginating | Ordering, cursor, and concurrency tests |
| `404` now used for out-of-stock | Consumer misinterprets SKU as nonexistent | Pact/SCC for error scenarios with business codes |
| Added enum `PARTIALLY_RESERVED` | Some consumers use exhaustive switches and fail on new values | Check real clients, manage versioning/feature negotiation |

Never conclude "no breaking change" solely because an OpenAPI diff tool detects no schema change. Clauses covering units, side effects, state, or ordering must be reviewed as part of the contract.

With Pact Broker, `can-i-deploy` checks compatibility evidence for consumer/provider versions with recorded contracts and verification results. It cannot automatically detect semantic guarantees not encoded into interactions or tests. When changing behavior, update test scenarios before or together with deployment, verify affected consumers, and manage transition windows if needed.

## 10. Process for Bringing Semantic Guarantees into CI/CD

A practical workflow for Java/Spring teams:

1. **Select guarantees from consumer code and business decisions.** Identify fields read, status-driven branches, and behaviors with side effects.
2. **Write testable agreements.** Record preconditions, requests, responses, postconditions, scope, and error policies. Avoid vague phrases like "must be valid" or "safe retry".
3. **Create isolated fixtures and provider states.** Prepare test databases, idempotency storage, tenant data, and mocked clocks when needed. Every test must run independently.
4. **Encode each interaction.** With Pact, consumer tests generate Pacts and provider verification runs against the provider app; with SCC, store contracts and run generated provider tests while publishing consumer stubs.
5. **Add stateful tests.** For invariants involving multiple requests, side effects, ordering, access control, or concurrency, run appropriate integration/scenario tests.
6. **Tie results to versions.** Publish Pacts and verification results per commit/build; or version SCC contract/stub artifacts. Ensure pipelines reference exact versions to be deployed.
7. **Block unhandled breaking changes.** Use `can-i-deploy` for appropriate Pact flows, run schema checks for public APIs, and enforce relevant business test gates.
8. **Observe post-deployment.** Monitor unusual error codes, retry behaviors, failure rates, idempotency conflicts, and consumer feedback to uncover missing guarantees.

Design repeatable tests: deterministic state creation, data cleanup, no test-order dependencies, no real system clock for millisecond-exact assertions, and no live external side-effecting calls on every build.

For third-party APIs not participating in provider verification, client-side contract tests only prove your adapter matches your fixtures or expectations. In that case, rely additionally on vendor documentation, schema validation, safe sandbox tests, and monitoring to catch drift from the real provider.

## 11. Common Mistakes

**Equating contracts with JSON Schema.** Schemas can catch missing fields or wrong types yet do not prove units, state, or side effects. Describe business guarantees separately.

**Using overly loose matchers.** `integerType` or `stringType` on every field reduces false failures yet can mask real bugs. For flow-determining values, use exact values or suitably constrained matchers.

**Testing only one representative value.** Testing `quantity=0` does not prove `quantity=-1` is rejected. Partition data domains into equivalence classes and boundary cases with risk-proportionate tests.

**Setting unstable preconditions.** If stock is altered by another pipeline, asserting `availableRemaining=3` will flake. Isolate state and avoid parallel runs sharing mutable fixtures.

**Mistaking API responses for postconditions.** `201 Created` and body `RESERVED` do not by themselves prove stock was reserved. For guarantees with side effects, inspect storage state or an independent observation API.

**Using Pact interaction order to prove multi-step behavior.** Provider verification normally verifies interactions independently, each with its own state. Cross-call relationships need explicitly ordered scenario tests.

**Ignoring timing and concurrency risks.** Single-request tests do not expose race conditions between two requests reserving the same batch. Atomicity invariants require dedicated concurrency tests.

**Changing meaning while keeping the same version.** If the meaning of `status`, `amount`, or retry rules changes, consumers can break even when the schema stays unchanged. Review semantic changes, publish versioning policies, and plan migrations.

## 12. Checklist Before Publishing a Contract

- [ ] Every key field has clear meaning, unit, and absence/null rules.
- [ ] Valid values, boundary cases, and cross-field relationships are defined.
- [ ] HTTP statuses and business error codes have consistent meaning per scenario.
- [ ] Valid states and state transitions are explicitly articulated.
- [ ] Side effects on success, failure, and retry are agreed upon.
- [ ] Idempotency has clear key scope, expiration, and conflict handling if supported.
- [ ] Timing, ordering, and consistency rules are published if the consumer depends on them.
- [ ] Multi-tenant data and access control are tested at the appropriate layer.
- [ ] Pact/SCC interactions verify what is observable via request/response.
- [ ] Multi-step or stateful invariants have complementary integration/scenario tests.
- [ ] Provider states and fixtures are sufficiently isolated for repeatable test stability.
- [ ] Contracts and verification results or stubs are tied to traceable versions.
- [ ] Every semantic change is evaluated as a potential breaking change, even when the schema stays unchanged.

A good contract describes *what the consumer can trust* when calling the provider. Data types only ensure message shape; semantic guarantees ensure interpretation and interaction outcomes. In practice with Pact, Pact Broker, and Spring Cloud Contract, encode concrete expectations at the API boundary, and then use stateful tests and other test layers to prove rules that a single request/response cannot verify on its own.
