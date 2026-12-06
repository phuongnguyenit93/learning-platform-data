# Distinguishing Unit, Integration, Contract, and End-to-End Testing

An API can pass thousands of tests and still break a partner's system. The pricing calculation function is tested properly, the repository writes to the database accurately, and the entire service can start up — yet the client still receives `422` instead of `201`, a new field prevents an old SDK from parsing JSON, or the gateway returns `504` after an order has already been created, causing the partner to send duplicates. The reason is not necessarily a “lack of tests”, but rather that **the tests are checking the wrong boundaries relative to the risks that need protection**.

In API design as a **communication contract between systems**, it is necessary to distinguish four common categories of testing:

- **Unit test** verifies the logic of a small unit in isolation.
- **Integration test** verifies that real components or dependencies interact properly across a specific boundary.
- **Contract test** verifies that the provider and consumer adhere to verifiable agreements at an interface.
- **End-to-end test (E2E)** verifies that a complete journey across key real components leads to the expected outcome.

They are **not four names for the same test of different lengths**. Each type has its own questions, scope, strengths, and limitations. A contract test may use a real backend or a stub according to the published methodology; an integration test may be smaller than E2E while using a real database and message broker; a very broad E2E test can still **miss** a schema constraint on a rarely encountered field.

The lesson **“Distinguishing Unit, Integration, Contract, and End-to-End Testing”** belongs to the chapter **Contract Testing and Design Quality Evaluation** of the `INTEGRATION_API_FUNDAMENTALS` module. The module's goal is to build a foundation for API design from request–response, HTTP, data exchange, and version compatibility to security, reliability, and performance. Therefore, the focus is not merely having a “green” test suite, but **proving that parties understand the contract correctly and that the system behaves properly under real-world conditions**.

Running scenario: a partner calls `Orders API` to create an order; the system checks permissions, inventory, writes to the database, and emits an `order.created` webhook. We will design test layers over this same workflow to see where fakes are needed, where real dependencies must be used, and where requests must go through the public API/gateway.

After this lesson, you will be able to:

1. Choose the right test type for the type of risk and boundary.
2. Distinguish unit/integration/contract/E2E using observable criteria, not merely test folder names.
3. Write example tests for validation, database, HTTP provider contract, and the order creation workflow.
4. Identify gaps in mocks, consumer-driven contracts, and E2E tests.
5. Build a test matrix for HTTP status, schema, auth, idempotency, retry, async jobs, and webhooks.
6. Place tests in CI/CD according to speed, reliability, and impact.
7. Evaluate API quality through behavior and compatibility instead of counting tests.

## 1. One System — Four Testing Perspectives

Picture the order creation call:

~~~mermaid
flowchart LR
    C["Partner Client"] --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> D[("Orders Database")]
    O --> I["Inventory Service"]
    O --> Q["Outbox / Event Queue"]
    Q --> W["Webhook Dispatcher"]
    W --> P["Partner Webhook Receiver"]
~~~

On this same flow, the test groups ask different questions:

| Test Type | Core Question | Example |
| --- | --- | --- |
| **Unit** | Is a rule or function correct for defined inputs? | Calculate total amount and reject `quantity <= 0` |
| **Integration** | Do real parts coordinate properly at the chosen boundary under test? | Repository writes/reads PostgreSQL, transaction + outbox |
| **Contract** | Do provider and consumer communicate according to the contract? | `POST /orders` returns `201`, body/headers/schema are valid, old SDK accepts it |
| **E2E** | Does a critical journey reach the right business outcome? | Partner creates order, inventory is processed, GET sees the order, webhook is received |

These categories are not mutually exclusive. An **API integration** test can simultaneously verify part of a contract; however, when classifying by purpose, we should clearly state **the primary risk the test protects against**.

## 2. Do Not Classify Solely by Lines of Code or Execution Time

Defining “unit tests run under 100 ms” is not entirely accurate. A unit test can be slow due to an algorithm; a contract test between two mock processes can run very fast. Similarly, using HTTP does not automatically make a test production E2E.

Ask instead:

1. What is the **System under test (SUT)**?
2. Which dependencies are **real**, and which are fake/stub/mock?
3. At which boundary are observations and assertions made?
4. Does the test aim to prove a local rule, an interaction, a contract, or a cross-system outcome?
5. If the test fails, which team can identify the root cause?
6. Can it run independently, repeatably, and reliably?

For example, making an HTTP call to an in-memory server with a fake Inventory can be a **component/contract test**, not production E2E. Conversely, a DB integration test might only verify writing two tables in the same transaction without creating any HTTP request.

**Test names are organizational tools; scope and intent determine their value.**

## 3. Comparison Table by Scope, Cost, and Failure Types

| Criterion | Unit | Integration | Contract | End-to-end |
| --- | --- | --- | --- | --- |
| Target | Small function/module/rule | Two or more real components | Interface between provider/consumer | Full end-to-end journey |
| Focus | Local logic | Wiring, persistence, protocol | Promised shape and semantics | Real business outcome |
| Dependencies | Usually fake or pure | One or a few real dependencies | Real provider or verified against stub/contract | Multiple real components of the test system |
| Environment | In-process | Local/test container or test service | Contract verification pipeline/test environment | Staging/E2E environment |
| Relative speed | Usually fast | Medium | Varies by method | Usually slower and higher cost |
| Stability | High if deterministic | May require setup/cleanup | High if contract/test data are stable | Susceptible to environment effects |
| Diagnosability | Usually very clear | Clear by dependency | Clear by field/operation/consumer | Can be hard due to multiple hops |
| Catches well | Edge logic, calculations | DB mapping, transactions, serialization | Breaking changes, status/schema mismatch | Wiring, config, and workflow errors |
| Often misses | Real network/DB | Other journeys or consumers | Deep business effects outside the contract | Broad combinations of edge cases |

One should not conclude “E2E is best because it tests the most.” E2E suites can cover very few scenarios, be slow, flaky, and produce hard-to-investigate failure messages. **A good strategy uses multiple testing layers together to cover different risks.**

## 4. Unit Test: Isolating a Business Rule

Suppose an order has quantities and unit prices in minor currency units, and zero or negative quantities are disallowed.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Item:
    quantity: int
    unit_price_minor: int

def order_total_minor(items: list[Item]) -> int:
    if not items:
        raise ValueError("order must contain an item")

    total = 0
    for item in items:
        if item.quantity <= 0:
            raise ValueError("quantity must be positive")
        if item.unit_price_minor < 0:
            raise ValueError("price must be non-negative")
        total += item.quantity * item.unit_price_minor
    return total
~~~

Unit tests:

~~~python
import pytest

def test_total_for_two_items():
    items = [Item(2, 12000), Item(3, 5000)]
    assert order_total_minor(items) == 39000

@pytest.mark.parametrize("quantity", [0, -1])
def test_reject_non_positive_quantity(quantity):
    with pytest.raises(ValueError):
        order_total_minor([Item(quantity, 12000)])

def test_reject_empty_order():
    with pytest.raises(ValueError):
        order_total_minor([])
~~~

This illustrative Python code assumes the `pytest` library is available. It tests **local calculation and validation** within Python integer bounds; it does not yet cover quantity ceilings, DB numeric type overflow, currency, and business pricing outside the example.

### What Unit Tests Can Answer

- Are boundary values 0, negative, and empty handled properly?
- Does total calculation multiply quantities accurately?
- Does a pure function produce the same output for the same input?
- Does a state machine reject invalid state transitions?

### What Unit Tests Cannot Answer Yet

- Is the JSON request deserialized properly into `Item`?
- Is an invalid request mapped to HTTP `422` or `400` per the contract?
- Does the DB store the exact value, column type, and transaction?
- Does the token have permission to act on the right tenant?
- Does the gateway route the request to the handler?
- Can the partner SDK parse the response?

**Unit tests build a reliable logic foundation, but do not by themselves prove the API contract.**

## 5. Unit Tests with Substituted Dependencies

An order creation service depends on inventory and repository:

~~~python
class OrderService:
    def __init__(self, inventory, repository):
        self.inventory = inventory
        self.repository = repository

    def create(self, customer_id, items):
        if not items:
            raise ValueError("empty items")
        if not self.inventory.has_stock(items):
            raise OutOfStockError()
        return self.repository.save(customer_id, items)
~~~

To unit test the out-of-stock branch, a fake can be used:

~~~python
class InventoryWithoutStock:
    def has_stock(self, items):
        return False

class RepositoryThatMustNotBeCalled:
    def save(self, customer_id, items):
        raise AssertionError("must not save")

def test_not_save_when_out_of_stock():
    service = OrderService(
        InventoryWithoutStock(),
        RepositoryThatMustNotBeCalled(),
    )
    with pytest.raises(OutOfStockError):
        service.create("cus_104", [Item(1, 1000)])
~~~

This example needs `OutOfStockError` and imports defined when actually run; it focuses on **unit behavior when inventory rejects**.

A fake can satisfy the interface without having the latency, timeouts, eventual consistency, or race conditions of a real Inventory service. If every test stubs `has_stock=True`, we do not know whether real integration exchanges sku/quantity properly or handles `503` errors.

### Unit Testing Does Not Mean Mocking Everything

For a pure function, no mocks are needed at all. Mocks/fakes are used when **controlling a dependency is necessary to focus on a rule**. Over-mocking can lock tests to internal call details and make refactoring difficult.

## 6. Integration Test: Checking Real Interaction Boundaries

Integration tests typically focus on a single boundary:

- Service ↔ database.
- API layer ↔ serialization/validation middleware.
- Worker ↔ queue/broker.
- Adapter ↔ a dependency over a real protocol.
- Repository ↔ transaction and unique constraints.
- Gateway ↔ routing/auth policy in a controlled environment.

A critical example in the Orders API is **writing the order and the outbox event in the same transaction**. If the two operations are not atomic, the process could crash after creating the order but before saving the event.

Integration test objective:

~~~text
BEGIN TRANSACTION
  INSERT orders
  INSERT outbox_events
COMMIT

→ Both exist, or neither exists upon rollback
~~~

### Why Is a Real Database Needed in This Kind of Test?

A fake dictionary does not faithfully reproduce:

- Isolation levels and lock contention.
- Unique constraints/indexes.
- Foreign key violations.
- Transaction rollback.
- NULL/encoding/precision behavior.
- Real database query syntax.
- Connection pooling and migrations.

When checking **database semantics**, using an engine and version sufficiently close to production is much more meaningful than a mock repository. However, the production DB need not be used; a dedicated test database with isolated data should be used.

## 7. Integration Test Example for Transaction and Outbox

A repository creates an order and an event in a transaction:

~~~sql
BEGIN;

INSERT INTO orders (
    id, tenant_id, customer_id, status
)
VALUES (:id, :tenant_id, :customer_id, 'pending');

INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id, event_type
)
VALUES (
    :event_id, :tenant_id, :id, 'order.created'
);

COMMIT;
~~~

Integration tests should cover:

| Scenario | Verification |
| --- | --- |
| Valid write | One order and one corresponding outbox event exist |
| Outbox insert fails | Transaction rolls back, no orphan order |
| Duplicate order ID | Unique constraint triggers and error maps properly |
| Different tenant with same external reference | Uniqueness constraint is properly scoped |
| Migrations applied | Queries are compatible with deployed schema |
| Concurrent inserts with same idempotency key | Does not create multiple logical orders |

Pseudocode:

~~~python
def test_order_and_outbox_commit_together(test_database, repository):
    order = repository.create_with_outbox(
        tenant_id="org_a",
        customer_id="cus_104",
        items=[{"sku": "SKU-A", "quantity": 2}],
        event_id="evt_test_001",
    )

    assert test_database.count("orders", id=order.id) == 1
    assert test_database.count(
        "outbox_events", aggregate_id=order.id
    ) == 1
~~~

`test_database`, `repository`, and the methods above are **hypothetical fixtures**, not a directly runnable module. To test failure atomicity, there must be a way to inject failure at the exact point and verify DB state after rollback.

### A Query Test Is Not E2E

Even with a real PostgreSQL instance, the test only verifies the **service–database boundary**; it does not prove that tokens, the gateway, or the partner workflow are correct.

## 8. Contract Test: Focusing on Promises at an Interface

An **API contract** describes what the provider commits to the consumer: path/method, headers, media types, schemas, status/errors, and verifiable semantics.

Example:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted-token>
Content-Type: application/json
Idempotency-Key: order-intent-017

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":2}]
}
~~~

Published response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517

{
  "id": "ord_517",
  "status": "pending"
}
~~~

A contract test verifies that the provider actually satisfies the promised parts of that interaction, such as:

- `POST /v1/orders` is supported.
- Valid request body/headers are accepted.
- Response status, `Content-Type`, and `Location` match.
- Body contains required fields and types.
- Error representation is stable for invalid requests.
- Auth/authorization requirements are not bypassed.
- If the contract includes idempotency, the same intent does not create duplicates.

**A body matching a schema is not enough to prove the entire contract.** Behaviors such as side effects, temporal ordering, rate limits, and idempotency require dedicated test scenarios.

## 9. Different Approaches to Contract Testing

There are at least three commonly used approaches that should not be conflated:

| Approach | Source of Contract | Verification Method |
| --- | --- | --- |
| **Specification-based** | OpenAPI/JSON Schema/AsyncAPI or approved contract | Call provider and validate responses, constraints, and scenarios |
| **Consumer-driven** | Interaction expectations of a consumer, often saved as a pact/contract | Provider verifies it meets published consumer expectations |
| **Provider-driven examples** | Examples/fixtures published by the provider | Verify examples and runtime match the contract |

### Specification-Based

Well-suited for catching:

- Missing required fields.
- Type changed from integer to string.
- HTTP status differing from the spec.
- Wrong media type/header.
- Path parameters not handled properly.
- Certain format, min/max, and enum violations.

**Limitation:** Specs may omit semantics; a validator does not automatically know that creating an order twice is wrong without a scenario.

### Consumer-Driven

The consumer records “I send this request; I need these fields and this error behavior.” A provider verification test checks whether the new implementation meets them.

**Limitation:** Not every consumer participates; a consumer's contract does not replace all provider policies; if mocks/stubs are configured differently from real runtime, false confidence can arise.

## 10. Provider and Consumer Must Properly Distinguish Responsibilities

The provider is the party **providing the operation/message**; the consumer is the party **calling/reading** that operation/message.

Example:

~~~mermaid
sequenceDiagram
    participant C as Partner Consumer
    participant P as Orders Provider
    C->>P: POST /v1/orders
    P-->>C: 201 + Order body
    Note over C,P: Contract defines request/response
~~~

With consumer-driven testing:

~~~text
Consumer test:
  - Set up stub from a contract interaction
  - Run client code and record expectations
  - Output contract artifact

Provider verification:
  - Fetch contracts of supported consumers
  - Set up corresponding provider state
  - Send real request to provider
  - Compare response against expectations
~~~

### Do Not Mistake a Consumer Test Against a Stub for Proof of Provider Compatibility

If a client test runs only against a stub created by the client itself, it proves the client handles **that stub**; it does not prove the production server satisfies it. Provider verification against a proper implementation is required.

Conversely, a provider validating only its own OpenAPI spec may not know that an old SDK uses a strict enum decoder or only accepts a specific subset of fields.

**Both sides must meet via a version-controlled contract and a verification process.**
## 11. Contract Tests Verify *Observable Behavior*, Not Every Internal Detail

A consumer receives:

~~~json
{
  "id": "ord_517",
  "status": "pending",
  "totalAmountMinor": 350000
}
~~~

If the contract states the response object is extensible, a consumer's contract should not demand **the JSON has exactly those three fields** unless the consumer has a reason and the provider promised that. An overly strict test:

~~~python
assert response.json() == {
    "id": "ord_517",
    "status": "pending",
    "totalAmountMinor": 350000,
}
~~~

can fail as soon as the provider adds `fulfillmentChannel`, even though the client **does not use** this field.

Instead, for a contract allowing unknown response fields, one can assert:

~~~python
body = response.json()
assert isinstance(body["id"], str)
assert body["status"] in {"pending", "confirmed", "cancelled"}
assert isinstance(body["totalAmountMinor"], int)
~~~

Yet it should not be **too loose** either: if `status` takes a new value that actually crashes an old client, a contract/compatibility test needs to catch it. Strictness should reflect **the promised contract and consumer needs**, not the test author's personal preference.

### Absent Fields vs. Null

If `deliveryNote` is optional, tests should consider:

~~~json
{}
~~~

and:

~~~json
{"deliveryNote": null}
~~~

these can be two semantically different cases. A schema test can catch part of the difference; a business test verifies the corresponding behavior.

## 12. API Contract Tests and Integration Tests May Both Use HTTP with Different Goals

The same test sending a request to an in-process server:

~~~text
POST /v1/orders → 201 + Location
~~~

If the goal is to verify HTTP status, headers, response schema, and SDK readability, it is a **contract-focused test**.

If the goal is to verify the request passes through controller, ORM, and real database and the transaction writes the right record, it is an **integration-focused test**.

They can be combined in a single test, provided you know **which failures remain uncovered**:

| Test | May Use HTTP? | Real DB? | Primary Risk |
| --- | --- | --- | --- |
| Controller unit test | May use mock request | No | Local mapping and branching |
| API contract test | Usually yes | Depending on config | Published shape/status/semantics |
| API + DB integration | May use | Yes | Persistence/transaction/wiring |
| E2E partner flow | Yes | Usually multiple real services | Journey outcome |

**Do not simply rename `api_test` to `e2e_test` and claim the full end-to-end flow has been tested.**

## 13. E2E: Verifying a Journey, Not Every Isolated Detail

An important E2E test for the Orders API:

~~~mermaid
sequenceDiagram
    participant C as Partner Test Client
    participant G as Public API Gateway
    participant O as Orders Service
    participant D as Orders DB
    participant I as Inventory
    participant E as Event Dispatcher
    participant R as Partner Test Receiver
    C->>G: POST /orders with credential + key
    G->>O: Auth, route, forward
    O->>I: Check stock reservation
    I-->>O: Reservation OK
    O->>D: Commit order + outbox
    D-->>O: Success
    O-->>C: 201 + Location
    C->>G: GET /orders/{id}
    G-->>C: 200 + resource
    E->>R: POST webhook order.created
    R-->>E: 204 ack
    C->>C: Assert state and side effects
~~~

A **successful E2E test** can prove the critical path works in the test environment: credentials are valid, gateway routes properly, backend creates the order, DB persists it, event leaves the system, and receiver receives it.

However, a **happy-path E2E** does not yet prove:

- Every boundary value like quantity 0 or overflow.
- Every error code is mapped properly.
- All old consumers remain compatible.
- Retry is safe when a callback response is lost.
- Latency SLOs are met under high load.
- All tenants are properly isolated.
- System recovers from a region outage or slow dependency.
- All job/webhook states are correct.

E2E tests should be **a carefully selected set of critical journeys**, while details and edge cases are verified at test layers closer to the source of errors.

## 14. “Realistic” E2E Is Completely Different from “Touching Production”

E2E does not have to run on production. Usually a **test/staging environment configured close to production behavior** should be used, with test data and test credentials.

An E2E test is dangerous if it:

- Sends real payments with no reversal plan.
- Uses real customer data in fixtures.
- Sends webhooks to production partners during pipeline runs.
- Deletes resources used by others.
- Uses tokens with unnecessary maximum permission scopes.

### How to Build Safe E2E Tests

- Dedicated test tenant/resources with lifecycle cleanup.
- Least-privilege, short-lived credentials.
- Explicitly designated payment/inventory provider sandboxes.
- Test event receiver with signature verification and inbox.
- Request ID/correlation ID for diagnosis.
- Per-test-run isolation to prevent overlapping data.
- Execute side-effecting tests per policy, never arbitrarily on production.

**E2E must represent the critical path without causing side effects outside the test scope.**

## 15. The “Test Pyramid” Model: Understand the Idea, Not as a Rigid Ratio

One way to visualize it:

~~~mermaid
flowchart TD
    A["Few E2E: critical journeys"] --> B["Some contract + integration at boundaries"]
    B --> C["Many unit tests: logic and edge cases"]
~~~

The number of unit tests is usually large because they:

- Run fast, are deterministic, and provide early feedback.
- Easily cover many input combinations and boundaries.
- Usually pinpoint the failing rule when broken.

Integration and contract tests need to be sufficient to protect **risky touchpoints**, not necessarily equal in count. E2E tests are more expensive, so choose end-to-end journeys that truly matter.

### Avoid Misinterpreting the Pyramid

- There is no mandatory ratio like “70% unit, 20% integration, 10% E2E.”
- A service primarily doing mapping/DB work may need more integration tests than an algorithm library.
- A gateway/API platform needs many contract/security tests.
- A multi-service payment workflow needs significant E2E/saga tests.
- Simply increasing unit test counts cannot compensate for missing provider verification.

**The test mix should be based on risk, architecture, and maintenance cost**, not chasing percentage charts.

## 16. Test Doubles: Stub, Fake, Mock, and Spy

In unit/contract tests, we often replace a dependency with a **test double**. Naming varies across frameworks, but meanings are generally:

| Double | Characteristic | When to Use |
| --- | --- | --- |
| **Stub** | Returns predefined responses | Need to control execution branches |
| **Fake** | Simplified working implementation, e.g., in-memory repository | Need simulated state |
| **Mock** | Has expectations about interactions/calls | Verify dependency was called properly |
| **Spy** | Records interactions for later assertions | Want to observe calls with minimal setup |
| **Dummy** | Only fills parameter slots, unused | Dependency is irrelevant to the test |

For example, stubbing Inventory to return “in stock” helps test the successful order creation branch. However, if the stub returns a response that **real Inventory never returns**, the test can produce false confidence.

### The “Mock Matching Our Own Assumptions” Problem

Suppose the consumer expects:

~~~json
{"available": true, "reservedQuantity": 2}
~~~

But the real Inventory provider changes `reservedQuantity` to `reservedUnits`. A unit test using the old mock stays green, while in production the consumer reads the wrong field. A **contract test between consumer and provider**, or an integration test with the real provider, must catch this mismatch.

### Do Not Abuse Interaction Assertions

A unit test asserting an internal method is called exactly three times can fail during refactoring even when the business outcome is unchanged. Prefer asserting **observable behavior**, unless call count is a real invariant such as preventing double charges or limiting outbound requests.

## 17. Different Test Environments Determine Which Errors Are Observable

| Environment | Suitable For | Main Limitation |
| --- | --- | --- |
| Pure in-memory | Unit, property-based | Does not reflect network/DB |
| Local database container | DB integration | Does not prove real gateway/region |
| Mock HTTP server | Consumer contract/unit | Real provider may differ |
| Provider verification instance | Contract | May miss edge configs |
| Ephemeral integration stack | Integration, component E2E | Setup/cost, not identical to prod |
| Multi-service staging | Critical E2E | Shared state, flakiness, speed |
| Controlled production synthetic checks | Availability/health, limited smoke | Must not create sensitive side effects |

Do not treat production as the best place for every test. Issues involving tokens/credentials, quotas, data leakage, and financial transactions require controlled environments and permissions.

### Criteria for a Good Environment

- Independent tests, clear data seeding/cleanup.
- Known and recorded dependency versions.
- Observability and request correlation.
- No out-of-scope sharing of sensitive data.
- Reproducible failures.
- Realistic consistency requirements, not assuming every component is instantaneous.

## 18. Each Testing Level Should Have Appropriate Test Data

**Unit:** small inputs, full boundary values, deterministic.

**Integration:** data with foreign keys, unique constraints, transaction scenarios, and migration states.

**Contract:** requests/responses representing schemas, field presence, statuses, headers, content types, error types, and consumer expectations.

**E2E:** one or a few user journeys with isolated resource IDs and traceable side effects.

Example using the same `quantity` field:

| Test | Data | What It Aims to Prove |
| --- | --- | --- |
| Unit | `-1`, `0`, `1`, very large numbers | Validation/overflow rules |
| Integration | Valid quantity, DB column constraint | DB stores/rolls back properly |
| Contract | Request with `quantity=0` | HTTP status and error body match spec |
| E2E | Quantity 2, in-stock test SKU | Order completion and final state |

There is no need to rerun **the entire boundary range** through the gateway and webhook if lower layers already protect the logic, though some cross-layer tests are needed to catch miswiring.

## 19. Fake Data Must Have Business Meaning

A JSON payload like:

~~~json
{"customerId":"x","sku":"y","quantity":1}
~~~

may be schema-valid yet meaningless to the test system if customer `x` and SKU `y` do not exist. In E2E tests, fixtures must properly link to tenants, permissions, and inventory.

Scenarios to cover:

- Customer belongs to tenant A, token belongs to tenant B.
- SKU does not exist or is out of stock.
- Quantity exceeds business limits even though schema allows integer.
- Different currencies and rounding.
- Resource in a state that forbids confirm/cancel.
- Duplicate key/payload and key conflict.
- Job in `queued/running/succeeded/failed` states.
- Duplicate, out-of-order, or invalidly signed webhook events.

**Having a real fixture in sandbox is not proof a request is valid** if you do not yet know the permissions, state, and business rules applying to it.

## 20. Assertions Must Tie to the Primary Risk

For example, an order creation test that only asserts:

~~~python
assert response.status_code == 201
~~~

is weak if the goal is preventing duplicates after a timeout. It also needs:

~~~text
One idempotency key + same payload
→ a single logical order
→ no double stock reservation
→ no two distinct business events emitted for the same intent
→ reconciliation endpoint returns the same valid result
~~~

Similarly, a webhook test that only asserts the receiver returns `204` is insufficient if you want to verify durable inbox persistence, single worker processing, and local data convergence.

### Assertion Depth by Objective

| Objective | Useful Assertions |
| --- | --- |
| Unit | Return values, exceptions, invariants |
| Integration | DB records, transactions, message persistence |
| Contract | Method/path/status/headers/schema/error semantics |
| E2E | Final outcome observed through API and side effects |
| Security | Unauthorized resources/fields **are neither disclosed nor modified** |
| Reliability | After fault injection, idempotency/consistency still holds |

**Number of assertions is not quality.** An assertion is valuable when it proves a risk of concern is controlled.
## 21. HTTP Contract Testing: Do Not Check Only the JSON Body

An API contract typically has multiple independent components:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517
Cache-Control: no-store
X-Request-Id: req_82a

{"id":"ord_517","status":"pending"}
~~~

A response contract test should check at the promised level:

1. **Status code:** `201` when resource created, `202` when accepted for processing.
2. **Content-Type:** `application/json` or `application/problem+json` per response.
3. **Headers:** `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow` when applicable.
4. **Body schema:** required fields, types, enums, array shapes, nullability.
5. **Semantics:** what `status=pending` means, which outcome the resource ID refers to.
6. **Versioning:** whether old clients can ignore optional response fields.
7. **Security:** headers do not contain secrets and body does not leak another tenant's resources.

### Do Not Force Every Status to Have the Same Body

`204 No Content` has no response body per HTTP semantics. `304 Not Modified` likewise carries no representation body like `200`. A gateway may return HTML or no body on error, so SDKs need appropriate fallbacks.

For instance, a test requiring a JSON body for every `2xx` will fail on `204`. A test requiring every timeout to produce `504` is also wrong because a client-side network timeout may **receive no HTTP response at all**.

### Design Assertions with Appropriate Strictness

`Content-Type: application/json; charset=utf-8` can be represented/normalized differently across libraries; check media type and relevant parameters rather than arbitrary exact string matching if the contract does not require an exact value.

## 22. Negative Contract Tests: Invalid Requests Must Fail *Properly*

A good contract does not only describe the happy path.

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":0}]
}
~~~

Suppose the contract defines validation errors as `422 Unprocessable Content`:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid input data",
  "status": 422,
  "errors": [
    {"pointer":"/items/0/quantity","code":"MUST_BE_POSITIVE"}
  ]
}
~~~

`errors` is an extension field per the **application contract**, not a mandatory standard member of Problem Details.

Scenarios to verify:

| Error | What to Verify |
| --- | --- |
| Malformed JSON | HTTP status and error body per contract, no crash |
| Missing required field | Field error points to exact location |
| Wrong field type | No silent dangerous type coercion |
| Out-of-range value | Validation catches it |
| Unsupported media type | `415` when appropriate |
| Unsatisfiable Accept | `406` when appropriate |
| Unsupported method | `405` and `Allow` per HTTP semantics |
| Missing/expired credentials | `401` and appropriate authentication challenge |
| Caller lacks permission | `403` or `404` hiding existence per policy |
| State conflict | `409`/`412` depending on cause |
| Limit exceeded | `413`/`429` depending on situation |

Not every API must use the exact same code for every data error. **Specification and runtime must agree**, and learners must distinguish syntax, validation, state, and permission errors.

## 23. Testing Authentication and Authorization Across Multiple Layers

Authentication and authorization are frequently misunderstood when there are only unit tests for a `hasPermission` function.

### Unit

~~~python
def test_order_owner_can_read(permission_policy):
    assert permission_policy.can_read(
        principal={"tenantId": "org_a", "role": "reader"},
        order={"tenantId": "org_a"},
    ) is True

def test_other_tenant_cannot_read(permission_policy):
    assert permission_policy.can_read(
        principal={"tenantId": "org_a", "role": "reader"},
        order={"tenantId": "org_b"},
    ) is False
~~~

`permission_policy` is a hypothetical fixture; this is a local policy test.

### Integration

- Token claims are read by middleware and passed to the handler properly.
- Repository queries automatically bind the tenant and never omit the filter.
- Scope/role mapping matches the actual policy.
- A DB change does not cause permission queries to return wrong rows.

### Contract

- `401` when valid credentials are absent.
- `403`/`404` when principal lacks permission.
- Error body/headers do not disclose the object/tenant.
- Sensitive fields appear only when field-level permissions allow.

### E2E

A client in `org_a` cannot read, write, or download artifacts belonging to `org_b` even when knowing the ID. The test goes through the public gateway, API, and storage/result path, not just a mocked handler.

**A green policy unit test does not prove the entire system always invokes that policy.** E2E/security integration helps catch new routes missing middleware or download URLs issued with wrong permissions.

## 24. Testing Idempotency: The Risk Lies After a Response Timeout

An order creation request has side effects:

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: order-intent-017
Content-Type: application/json

{"customerId":"cus_104","items":[{"sku":"SKU-A","quantity":2}]}
~~~

Failure journey:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant D as DB
    C->>G: POST with Idempotency-Key K
    G->>O: Forward
    O->>D: COMMIT order + key mapping
    D-->>O: Success
    Note over G: Response lost or upstream timeout
    G-->>C: 504 or client receives no response
    C->>G: Retry same K and payload
    G->>O: Forward retry
    O-->>C: Same logical order per contract
~~~

**A test covering only the `201` happy path will not detect** duplicates when the first attempt committed but the client received no response.

| Layer | What to Verify |
| --- | --- |
| Unit | Key/payload matching function, TTL and conflict policies |
| Integration | Unique constraint + key/order transaction under concurrency |
| Contract | Same key/same payload and same key/different payload have proper response semantics |
| E2E/fault injection | Commit then drop response, retry and reconcile without creating two orders |

If Inventory or Payment also has side effects, tests must verify they are not duplicated either, not just the order row count.

### Use Fault Injection at the Right Point

To test “commit before timeout,” you must deliberately drop the response **after commit**; merely mocking `504` before the request reaches the service does not verify the critical ambiguous scenario.

## 25. Retry, Timeout, and Deadline Require Different Types of Tests

An SDK or service may retry on `503`, `429`, network errors, and timeouts, yet must respect the **total deadline**.

### Unit Tests for Retry Policy

- `429 Retry-After` is parsed properly.
- Backoff has cap and jitter within specified ranges.
- Do not retry `403` if policy states permission errors are permanent.
- Do not reset the total deadline across attempts.
- Do not blindly retry non-idempotent POSTs.
- Stop once the attempt budget is exhausted.

### Integration Tests

- How the real HTTP client library reports DNS/connect/read timeouts.
- Whether connection pool waits stay within appropriate timeouts.
- Whether cancellation signals propagate downstream.
- Whether a slow failing dependency exhausts threads/pools.

### Contract Tests

- Provider returns `503`/`429` with error schema and `Retry-After` per policy.
- SDK distinguishes HTTP error responses from **network errors without a response**.
- If the provider publishes per-endpoint retry policies, SDK handles them properly.

### E2E/Fault Tests

- Inject latency across gateway and DB to test the end-to-end deadline.
- Slow down downstream to trigger circuit breaker/fail-fast behavior.
- Drop response after commit to verify reconciliation.
- Ensure multiple layers do not multiply retries into a storm.

**Increasing a timeout is a config change, not proof of system reliability.** You must measure real client-side timing and side effects when requests are interrupted.

## 26. Testing Async APIs: `202` Is Not Yet the Outcome

An export flow:

~~~text
POST /v1/export-jobs                → 202 + jobId
GET  /v1/export-jobs/{jobId}        → 200 + status
GET  /v1/export-jobs/{jobId}/result → file
~~~

### Unit

Does the state machine permit:

~~~text
queued → running → succeeded
queued → running → failed
running → cancellation_requested → cancelled
~~~

Prevent a stale update from reverting `succeeded` back to `running` when the contract requires terminal monotonicity.

### Integration

- Job queue persists durably before `202` if the contract promises acceptance.
- Worker claims/leases/retries and updates status store properly.
- Result artifact is completely written before `succeeded` status is published.
- Cancelling a job is not confused with the client stopping polling.

### Contract

- `202` includes a tracking URI.
- `GET status 200` can have body `status=failed` and still be valid HTTP.
- Terminal states/schema and polling hints are accurate.
- `404`/`410` for missing or expired result/job per policy.

### E2E

An export from test input to a valid result file with proper download authorization. Add an intentional failed-job journey to confirm the client stops polling and reports appropriately.

**E2E testing only `succeeded` jobs does not adequately protect `failed/cancelled/timed_out` behavior.**

## 27. Testing Webhooks: Returning HTTP 204 Does Not Prove Correct Processing

Webhooks usually have at-least-once delivery and can arrive duplicated or out of order. Architecture:

~~~mermaid
flowchart LR
    O["Orders DB"] --> X["Outbox"]
    X --> W["Webhook Sender"]
    W --> R["Receiver Endpoint"]
    R --> I[("Durable Inbox")]
    I --> P["Partner Business Logic"]
~~~

### Test Role Allocation

| Layer | Valuable Tests |
| --- | --- |
| Unit | Signatures, event parser, version guard, dedup key |
| Integration | Outbox transaction, inbox unique constraint, worker retry |
| Contract | Event envelope, signature headers, ack policy, error responses, version |
| E2E | Create real order → emit event → receiver stores → partner state converges |
| Reliability/fault | Receiver commits inbox but `204` is lost; sender redelivers without duplicating effects |

### Cases Not to Forget

- Event `order.cancelled v13` arrives before `order.paid v12`.
- Duplicate event with different `deliveryId` but same `eventId`.
- Signature timestamp of a new replay attempt differs from `occurredAt`.
- Receiver acks before durable inbox commit (dangerous design).
- DLQ after retry window exhaustion.
- Event past retention, requiring reconciliation instead of replay.

**Payload contract tests do not replace outbox/inbox transaction and business convergence tests.**

## 28. Schema Evolution: A New Version Can Break Old Clients Even When Provider Self-Tests Are Green

Provider adds a field:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

Spec diff may call it **adding an optional response property**. Yet an old SDK might strict-deserialize and reject unknown fields.

The test suite should include:

1. **Contract diff** looking for structural breaking changes.
2. **Provider contract test** against the new schema.
3. **Consumer compatibility test** using the real old SDK/adapter against the new response.
4. **Unit test** for unknown enum/optional field fallback.
5. **E2E canary** for key journeys, measuring parse/client-side errors.
6. **Security review** if the new field contains sensitive data.
7. **Performance regression** if a large field pushes responses past SLO.

Not every optional field is safe; conclusions must be based on **supported consumers and how their parsers behave**.

### Basic Compatibility Matrix

| | Server v1 | Server v2 |
| --- | --- | --- |
| Client v1 | Baseline | Backward compatibility |
| Client v2 | Rolling-deploy compatibility | New feature behavior |

If a new client calls an endpoint not yet present on an older server in a region, unit/contract tests running only against v2 will not catch it. You may need **server support rolled out first, client usage later** or capability detection.

## 29. Security Testing Is Not Just an Add-On at the End

An API can match all fields/types and still suffer from BOLA (Broken Object Level Authorization). Example:

~~~http
GET /v1/orders/ord_b_of_org_b HTTP/1.1
Authorization: Bearer <valid-token-of-org_a>
~~~

If a `200` response exposes an order belonging to `org_b`, the API is still broken even though the schema matches OpenAPI perfectly.

A strategy:

- **Unit:** policy decisions across multiple roles/tenants.
- **Integration:** repository query scoped by tenant; real auth middleware.
- **Contract:** status/error privacy on denial, without leaking the object.
- **E2E:** call through public API with two test tenants and real test-environment tokens.
- **Negative/abuse:** rate, payload size, enumeration, logging/signed URL boundaries.

### Do Not Use Real Production Test Data

Create two test tenants and corresponding resources. Check status endpoints, export files, webhook subscriptions, replays, and list/count/cursor if the API has them. Do not check only the body, as headers/cache/totalCount can also leak data.

## 30. Performance and Load Testing Do Not Fit Neatly Inside Four Labels

A question like “Does GET /orders have p99 under 800 ms under increasing load?” requires **performance/load testing**, which can combine integration or E2E environments.

| Additional Test Type | Objective |
| --- | --- |
| Load test | Behavior at target traffic |
| Stress test | Saturation point and load shedding mechanisms |
| Soak test | Resource leaks, memory, queue growth over time |
| Chaos/fault injection | Recovery when dependencies/network fail |
| Security testing | Authorization, input abuse, secret handling |
| Property-based/fuzz | Discover inputs/edge cases beyond manual examples |
| Migration/upgrade test | Preserve data and API behavior across upgrades |
| Accessibility/UI tests | User experience when a frontend exists |

These types can run at one or more unit/integration/E2E scopes. They are not a mandatory “fifth level” replacing contracts.

### Performance Assertions Need Clear Measurement Points

- Is latency measured from **client** or **handler**?
- Does it include DNS/connect/pool wait/gateway/response download?
- Does test data represent realistic size distributions?
- What are client concurrency and request mix?
- Over how many samples is p99 calculated?
- Are retries counted in request amplification?

A 50 ms service handler does not prove the client receives results in 50 ms. Nor should heavy throughput tests run on every commit if they make CI slow/flaky; run them on a schedule or pre-release.
## 31. Organizing Tests in CI/CD by Feedback Loop

A sensible pipeline should catch errors **early, close to the source, and at appropriate cost**.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Unit tests + static checks"]
    B --> C["Schema/OpenAPI diff + linter"]
    C --> D["Integration tests DB/broker"]
    D --> E["Provider + consumer contract verification"]
    E --> F["Build artifact + deploy isolated environment"]
    F --> G["Critical E2E smoke"]
    G --> H["Release gate + canary"]
    H --> I["Post-deploy synthetic/observability"]
~~~

There is no rigid rule requiring every team to run steps in that exact order. A project can run unit, integration, and contract tests **in parallel** to save time. What matters is **never shipping a release with obvious interface-breaking changes to production merely because the E2E happy path passed**.

### Suggested Cadence Allocation

| Stage | Priority |
| --- | --- |
| While coding | Unit tests, small fast-running tests |
| Pull request | Unit + lint/spec diff + critical integration/contract tests |
| Before merge/release | Provider verification, consumer contracts, negative tests |
| After staging deploy | E2E workflows, gateway/security, async/webhook |
| Before major infra change | Load/stress/migration/fault scenarios |
| After canary/prod rollout | Safe synthetic checks and real metrics |

**A green CI only proves the assumptions tested in that version/environment**, not absolute proof that every client is safe.

## 32. Test Quality: Deterministic, Independent, and Diagnosable

An E2E test that fails 1 out of 20 runs and turns green on rerun may indicate a **real race condition**, or unisolated test data. You should not simply allow infinite reruns until green.

Common causes of flakiness:

- Using fixed `sleep(2)` instead of waiting on a condition.
- Multiple tests sharing the same account, order ID, or idempotency key.
- Depending on real system clock and unfixed timezones.
- Queue/eventual consistency yet asserting results immediately.
- Failing to clean up created resources.
- Fluctuating shared staging network and quotas.
- One test emitting events that cause another test to receive webhooks.
- Relying on test execution order or leftover state from previous suites.

### Wait on Conditions with a Deadline, Never Indefinitely

Pseudocode:

~~~python
from time import monotonic, sleep

def await_job_terminal(get_status, *, timeout_seconds=30):
    deadline = monotonic() + timeout_seconds
    terminal = {"succeeded", "failed", "cancelled", "timed_out"}

    while monotonic() < deadline:
        status = get_status()
        if status["status"] in terminal:
            return status
        sleep(0.5)

    raise TimeoutError("Job did not become terminal in test budget")
~~~

This example uses polling to **check** whether a job reaches a terminal state within budget, not a complete production polling SDK. Production tests must handle HTTP errors, cancellation, and data resets; do not use fixed `sleep` before a single assertion.

### Required Evidence When a Test Fails

- Test/run ID and environment.
- Redacted request/response, HTTP status, and error code.
- Trace ID across gateway/backend.
- Test DB/job/event IDs.
- Versions of provider/consumer/SDK.
- Deadline and retry attempts.
- Timestamps/wait points and actual state.

Do not log tokens, secrets, or PII just to diagnose a test.

## 33. False Confidence: When a Test Is Green but Does Not Protect What We Think

Some patterns:

| Test Is Green Because... | Remaining Risk |
| --- | --- |
| Unit stubs Inventory to always succeed | Real Inventory has different timeouts/schemas |
| Fake repository uses a dict | Real DB has unique/lock/transaction bugs |
| Contract test uses consumer-created mock provider | Runtime provider differs from mock |
| Spec linter/validator passes | Backend does not implement spec |
| Provider tests only happy path | Error/status/migration paths unprotected |
| E2E runs with a single tenant | Cross-tenant access undetected |
| E2E only asserts HTTP `201` | Side effects may be duplicated |
| Webhook test only asserts `204` | Inbox/ERP may not have committed |
| Local and staging run the same version | Client v1/server v2 compatibility untested |
| Measured handler p50 | Gateway/client p99 may exceed deadline |
| Retry test calls the same stub | Does not prove post-commit effects do not repeat |
| Queue empty after replay | Consumer data may not have converged |

The antidote to false confidence is not endlessly writing more E2E tests, but **explicitly documenting which invariant each test protects and which dependency assumptions remain**.

### Establishing Traceability Between Risks and Tests

A control artifact can record:

~~~text
Risk: duplicated order after gateway timeout
Invariant: one logical order per idempotency key+payload
Unit: key/payload matching
Integration: unique mapping transaction + concurrency
Contract: same key/different payload response
E2E/fault: commit then drop response, retry and reconcile
Monitoring: duplicate prevention/error rate
~~~

This helps the team spot gaps far better than simply looking at “85% coverage.”

## 34. Coverage Is Useful, Not a Substitute for Test Design Quality

Code coverage shows **which lines of code were executed by tests**; it does not prove assertions were appropriate or business outcomes were right.

For example, `100% line coverage` can still:

- Miss 0/1/max boundary tests.
- Miss real JSON requests through the validator.
- Miss DB concurrency tests.
- Miss HTTP status/error mapping tests.
- Miss old SDKs against new responses.
- Miss gateway auth/tenant policy tests.
- Miss commit-before-timeout tests.
- Miss late webhooks or duplicate event tests.

### Evaluate a Test Portfolio Better Through Questions

1. Which business invariants are protected?
2. Which multi-consumer interfaces have contract verification?
3. Which technical boundaries have real integration tests?
4. Which happy/negative E2E journeys are exercised?
5. Which security and reliability failure modes have been simulated?
6. Which schema/version changes trigger early warnings?
7. How many tests are flaky, skipped, or ownerless?
8. When a real incident occurs, which test should have prevented it?
9. How long does it take to identify root cause when a pipeline fails?

**Coverage is a signal**, not the sole measure of quality.

## 35. API Risk-Based Testing Matrix

| Risk / Behavior | Unit | Integration | Contract | E2E |
| --- | --- | --- | --- | --- |
| Accurate total calculation | **Primary** | Optional supplement | Published shape/semantics only | Sample journey |
| `quantity=0` validation | Local rule | Middleware/DB | **Status + error schema** | One negative flow |
| Database transaction rollback | Fakes insufficient | **Primary** | Observable error outcome | Selected fault journey |
| Adding optional response field | Parser fallback | Serialization | **Provider/consumer compatibility** | Canary some clients |
| Adding workflow status enum | **State machine** | Persist/serialize | **Schema + unknown state** | Sample job journey |
| Adding new endpoint | Handler rule | Router/gateway wiring | **Route/status/headers** | End-to-end accessibility |
| Tenant authz | Policy unit | DB/query/middleware | Denial response contract | **Cross-tenant negative E2E** |
| POST retry after timeout | Key/payload rule | Unique/transaction | Retry semantics | **Commit-before-timeout fault** |
| HTTP 429/503 and backoff | Retry scheduler | Client/gateway behavior | Header/error schema | Load/fault scenarios |
| GET pagination/cursor | Cursor policy | Query ordering | Page representation | Multi-page workflow |
| Async `202`/job lifecycle | State transitions | Queue/status/artifact | Status/result contract | **Request-to-result** |
| Webhook duplicate/out-of-order | Dedup/version guard | Inbox/outbox | Event envelope/ack | **Delivery-to-convergence** |
| Webhook signature | Signing/verification | Raw body handler | Header/alg contract | Signed delivery smoke |
| Gateway `504` | Deadline policy | Proxy/app behavior | Observable error semantics | Fault recovery |
| Cache `ETag/304` | Validator builder | Cache/revalidation | Header/body rules | Client stale data smoke |
| New response PII | Field policy | Serializer/log/cache | Authorized fields | Cross-tenant/leak test |
| Performance p99 | Algorithm complexity | Query/DB benchmark | SLO doc, not schema alone | Load/E2E measure |

**“Primary” does not mean other types are skipped.** It shows where to place the strongest test for that risk to achieve fast feedback and reasonable cost.

## 36. Case Study: Green Units, Red Contract, Undetected by E2E

A team upgrades Orders API from v1 to v2. Change:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

All Orders **unit tests** still pass because pricing rules and the state machine did not change. DB **integration tests** also pass because the `fulfillment_channel` column stores properly.

**Provider specification conformance** passes against the new OpenAPI spec, since the new field is validly optional. An E2E test using the new client also passes.

However, a **supported old SDK** enables rejecting unknown JSON properties. It fails to deserialize the response upon seeing `fulfillmentChannel`. **Consumer contract/compatibility tests running the old SDK** catch the failure.

### Analysis

| Result | True Meaning |
| --- | --- |
| Unit pass | Internal logic remains correct |
| Integration pass | DB and new mapping work |
| Spec-based contract pass | Provider matches the **new spec** |
| E2E with new client pass | New journey succeeds |
| Consumer SDK v1 fail | Backward compatibility with old client is broken |

### Resolution

- If the old contract published an extensible response object and the SDK failed due to an inappropriate strict config, update/support the SDK per policy.
- If old clients were promised a closed-shape response by the provider, provide an appropriate profile/capability/version before sending them the new field.
- CI tests must include supported SDKs/consumers in a compatibility matrix.
- Rollout can deploy server capability first, client opt-in later, and monitor parser errors.
- Never conclude “API is safe” merely because schema diff reports no breaking changes.

**Lesson:** “Contract test” is not a single button. Provider specifications and consumer expectations are two sources of evidence that must be reconciled.

## 37. Case Study: Order-Creation E2E Is Green Yet Duplicates Occur on Gateway Timeout

**Context:** QA has an E2E test running:

~~~text
POST /orders → 201
GET /orders/{id} → 200
Webhook order.created → 204
~~~

The test passes every release. In production, the gateway times out after Orders commits. The client retries POST with a new key and creates two orders.

### What Did the Tests Miss?

- Unit tests did not check idempotency policy per **single business intent**.
- Integration tests did not check concurrent inserts or key/order transactions.
- Contract tests did not specify and verify same-key/same-payload behavior.
- E2E ran only on healthy networks with no fault injection after commit.

### Adding Tests at the Right Boundaries

~~~mermaid
flowchart TD
    A["Unit: key/payload semantics"] --> B["Integration: DB unique + transaction"]
    B --> C["Contract: same key responses"]
    C --> D["Fault E2E: commit then drop response"]
    D --> E["Assert: one order + no double side effects"]
~~~

Test conditions:

1. Generate a new idempotency key per logical intent in the test.
2. Send POST, let backend commit, then intentionally drop the response.
3. Retry with the same key and payload.
4. Query status via the published API.
5. Verify **one** order, with no double reservation/payment.
6. Ensure event outbox reflects only one business event per contract.

**Asserting only that the retry HTTP response is 201/200 is insufficient**; side effects and final state must be verified.

## 38. Common Misconceptions

| Misconception | Why It Is Wrong | Correction |
| --- | --- | --- |
| “With enough unit tests, integration isn’t needed” | Fakes do not simulate real DB/network | Test necessary boundaries |
| “Making an HTTP request makes it E2E” | May just be an in-process controller | Specify SUT and real dependencies |
| “Integration tests must always run all services” | Can target just DB/queue boundary | Keep scope risk-based |
| “Contract tests only validate JSON” | Contracts include status, headers, semantics | Test everything promised |
| “Valid OpenAPI means the backend obeys the contract” | Spec is a declaration; runtime can drift | Provider conformance |
| “Green mock contract means green provider” | Stubs may differ from provider | Provider verification |
| “New provider schema passes, so old clients work” | Old SDKs may have strict parsers | Consumer compatibility |
| “E2E is best for every edge case” | Slow and hard to cover combinations | Unit/property/contract for edges |
| “Green E2E proves authz is secure” | Cross-tenant may be untested | Negative security tests |
| “Only need to test HTTP 201” | Side effects can be wrong/duplicated | Assert business and DB/event state |
| “Testing webhook `204` means processing succeeded” | Receiver may have only saved inbox | Test worker + reconciliation |
| “Timeout means transaction rolled back” | Commit may have already happened | Fault after commit + idempotency |
| “Each retry is independent, no budget needed” | Can cause storms/duplicates | Retry policy + total deadline |
| “Fake DB test proves atomicity” | Fakes lack real isolation/unique constraints | Real DB integration |
| “100% line coverage means high quality” | Coverage does not measure correctness | Risk/invariant mapping |
| “One long E2E covers everything” | Hard to diagnose failures, lacks edges | Layer tests appropriately |
| “Production E2E is most realistic so always run it” | Side-effect and privacy risks | Safe test environments |
| “Sleep 3s is enough to wait for jobs” | Timing varies and is flaky | Poll on condition with deadline |
| “Flaky tests can be rerun indefinitely” | Masks real races/defects | Diagnose root cause |
| “One tenant test suffices for authz” | Cannot catch BOLA | Test multiple scopes/tenants |
| “Testing 429 requires real load on every PR” | Costly and noisy | Separate policy unit/contract from load tests |
| “Mocking the interface proves the provider is right” | Mocks can encode wrong assumptions | Verified consumer/provider contracts |
| “Non-breaking schema diff means safe rollout” | Behavioral/operational changes | Compatibility + E2E canary |
| “No need to test message ordering” | Queues can redeliver or reorder | Version guard + fault tests |
| “Tests passed yesterday prove today’s version works” | Dependencies/configs can change | Versioned artifacts + CI |
| “No 5xx errors means clients are healthy” | SDKs can fail deserializing after 200 | Client telemetry and compatibility tests |

## 39. API Test Suite Design Checklist

### Scope and Objectives

- [ ] Each test group explicitly states **SUT, boundary, and real/fake dependencies**.
- [ ] Business invariants and critical risks are mapped.
- [ ] Unit tests adequately cover validation, state transitions, and boundary values.
- [ ] Integration tests use real dependencies at boundaries needing proof.
- [ ] Contract tests verify paths, methods, media types, statuses, headers, and schemas.
- [ ] Provider verification does not rely solely on consumer-created stubs.
- [ ] Supported consumer/SDK versions have compatibility tests.
- [ ] E2E covers selected critical business journeys.
- [ ] Test types do not redundantly repeat the same happy path while neglecting failure modes.

### HTTP, Security, and Reliability

- [ ] Negative request tests exist for missing/invalid fields.
- [ ] Tests cover `401`, `403`/`404` per permission/tenant policy.
- [ ] Object-level and field-level authorization are verified across tenants.
- [ ] Error responses have stable schema/codes and leak no secrets.
- [ ] Unit/integration/contract tests cover idempotency and conflicts.
- [ ] Fault tests exist for **commit before response loss** on critical POSTs.
- [ ] Retry/deadline budget and `429`/`503` handling tests exist.
- [ ] Transport timeouts (no HTTP status) are distinguished from `504`.
- [ ] Contract/E2E tests cover `202` jobs, failed/cancelled/result TTL if used.
- [ ] Tests cover webhook signatures, dedup, out-of-order, and replay.
- [ ] ETag/cache, pagination, and schema evolution are tested when present in the API.
- [ ] Separate performance/load/fault tests exist for key SLOs.

### Test Suite Operational Quality

- [ ] Test data/tenants/credentials are isolated, using no production secrets.
- [ ] Tests have setup/cleanup and do not depend on execution order.
- [ ] Async waits use conditions and deadlines, never blind sleeps.
- [ ] Redacted traces/logs exist to investigate failures.
- [ ] Contract artifacts/specs/SDK versions are tied to releases.
- [ ] Pipeline separates fast checks from expensive checks.
- [ ] Flaky tests are investigated rather than infinitely rerun to mask errors.
- [ ] Contract changes include a client/server compatibility matrix.
- [ ] Owners maintain fixtures, mocks, and provider states.
- [ ] When production incidents occur, regression tests are added **at the exact failure boundary**.

## 40. Self-Practice: Choose the Right Test Type and Identify What Remains Unproven

**Scenario A — Pricing function.** Want to test 0, 1, negative quantities, and two items with the same currency. Which test type should you start with?

**Hint:** Unit tests for pure logic and boundary values; add integration if DB precision/rounding poses risks.

**Scenario B — Transaction.** Orders DB writes the order, outbox insert fails, yet the system still commits the order. Which test type is the primary focus?

**Hint:** Integration test with real DB/transaction, injecting outbox failure and asserting rollback.

**Scenario C — Header.** Provider renames `Location` to another header while JSON body stays valid. Which test catches this?

**Hint:** API contract test checking both headers and status, not just the body.

**Scenario D — Stub differs from provider.** Client tests pass because the stub returns `quantityAvailable`, while the real provider returns `availableQuantity`. What needs to be added?

**Hint:** Consumer contract needs provider verification or integration against the real provider.

**Scenario E — Old client.** Server adds a response field and OpenAPI validator passes, yet an old SDK crashes when parsing. Which test is missing?

**Hint:** Consumer compatibility test with supported legacy SDKs/parsers.

**Scenario F — Order creation journey.** Want to verify gateway, auth, Orders, Inventory, DB, and webhook all work together. Which test level to use?

**Hint:** E2E with a selected flow, isolated test data, and test credentials.

**Scenario G — E2E limitation.** An E2E test creates an order with quantity 2 and passes. Can we conclude the API rejects quantity 0?

**Hint:** No. Unit validation and negative contract tests are needed.

**Scenario H — Cross-tenant.** Policy unit test denies cross-tenant access, yet a new endpoint forgets middleware. Which tests can catch this?

**Hint:** API integration/security and negative E2E tests with two tenants.

**Scenario I — Retry after commit.** Gateway returns `504` after order creation. Client retries; system creates two orders. Where are tests needed?

**Hint:** Unit key rules, integration unique/transaction, contract retry semantics, and fault E2E commit-before-timeout.

**Scenario J — Network timeout.** SDK receives no response and assigns `HTTP 504` to the exception. Is that contractually right?

**Hint:** Not necessarily; a client-side timeout may have no HTTP response. Test SDK error classification.

**Scenario K — `failed` job.** GET status returns HTTP `200` with `status=failed`. Client treats the job as succeeded. Which tests catch this?

**Hint:** Contract semantics/SDK tests and E2E failed-job flow.

**Scenario L — Duplicate webhook.** Provider sends the same event three times and the receiver records three transactions. Which boundaries need fixing?

**Hint:** Unit dedup, inbox unique integration, consumer contract, fault E2E, and business receipt uniqueness.

**Scenario M — Flaky test.** E2E waits `sleep(3)` then asserts webhook received; sometimes passes, sometimes fails. How to improve?

**Hint:** Condition-based wait with deadline, inspect queue/trace, and isolate data rather than merely increasing sleep.

**Scenario N — 100% coverage.** Unit suite covers every line, yet production fails due to pool exhaustion. Why?

**Hint:** Coverage does not test connection pooling/load; integration, performance, and fault tests are needed.

**Scenario O — List API.** Cursor pagination drops an item when data is inserted between two pages. Which test type?

**Hint:** Query integration and contract pagination semantics; may need multi-page E2E under concurrent writes.

**Scenario P — Version change.** Server v2 passes E2E with client v2; client v1 is still supported. Ready to release?

**Hint:** Not yet. Client v1 ↔ server v2 compatibility is needed, plus client v2 ↔ server v1 if rolling deploy occurs.

**Scenario Q — Error body.** API returns `422` but body contains an HTML stack trace. Which tests should catch this?

**Hint:** Negative contract tests for media type/error schema, security tests against info leakage.

**Scenario R — Latency.** Handler p50 is 20 ms while client p99 exceeds 3 seconds. Where to verify?

**Hint:** Break down DNS/connect/pool/gateway/DB/downstream/download; load/E2E performance rather than just unit tests.

**Scenario S — Mock passes everything.** Self-configured mocks match the team's assumptions while provider changed schema. How to reduce false confidence?

**Hint:** Provider verification against published consumer contracts, with versioning and runtime conformance.

**Scenario T — Release gate.** Pull request adds an optional field, linter reports non-breaking; can we merge/deploy immediately?

**Hint:** Check old consumer parsers, semantics, auth/privacy, performance, and rollout; do not use schema diff as sole evidence.

## Takeaways

**Unit tests** protect local logic and boundary values; **integration tests** protect behavior when real components interact; **contract tests** protect promised interfaces and expectations between provider and consumer; **E2E tests** protect a select set of critical business journeys across the system. They complement each other rather than acting as four sequential replacement levels.

To test APIs effectively, start with **risks and correctness invariants to prove**, then place assertions at the appropriate boundaries. Failures such as **strict SDK parsers, database transactions, cross-tenant authz, retries after commit, duplicate webhooks, and network timeouts** cannot be solved by a single test type. Schema conformance, business correctness, security, and operational reliability require different forms of evidence.

Keep most feedback fast and diagnosable, deepen integration/contract coverage at critical boundaries, and reserve E2E for journeys that truly need end-to-end verification. Combine CI, isolated test data, controlled fault injection, and post-deploy observability. The goal is not **having many green tests**, but building APIs that **honor their contracts, preserve data integrity, and stay safe when the system changes or encounters failures**.
