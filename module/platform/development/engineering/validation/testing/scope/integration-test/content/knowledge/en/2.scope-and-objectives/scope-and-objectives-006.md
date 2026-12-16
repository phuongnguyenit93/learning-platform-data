# Defining Functional Requirements and Failure Conditions to Verify

> **Chapter:** Scope and Objectives  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Precisely define the business behaviors and failure scenarios to test when APIs, services, databases, messaging, and external dependencies interact. Turn those requirements into integration test cases with observable evidence, using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run stably in CI.

## Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **functional requirements**, **failure conditions**, **invariant rules**, and **incident-handling expectations**.
2. Build a requirements catalog with clear IDs, sources, preconditions, behaviors, and postconditions.
3. Derive integration test cases from success flows, boundary inputs, business errors, dependency failures, and asynchronous failures.
4. Determine what each case must inspect in HTTP responses, PostgreSQL state, Kafka events, and external systems; distinguish committed outcomes from eventual outcomes of asynchronous workflows.
5. Build a traceability matrix from requirements → scenarios → evidence and prioritize test execution in CI.

## 1. Start from the Behavior to Guarantee

**Functional requirements** describe what the system must do when given valid inputs and state: create an order, reject quantities exceeding limits, persist a transaction, emit an event, or return data to the caller. **Failure conditions** describe situations where the normal flow cannot proceed: invalid input, business-rule violations, database write rejections, external dependency timeouts, broker outages, or duplicate message processing.

A meaningful integration test does not merely answer "did method A call B?" It must answer: **does real collaboration across components produce the observable state mandated by the contract?**

| Element | Question to answer | Example |
|---|---|---|
| Functional requirement | Given valid input, what is the expected outcome? | Create exactly one order and one outbox event |
| Business rule | What conditions allow or forbid the operation? | `quantity` from 1 to 20; `requestId` does not create duplicate orders |
| Data invariant | What must always hold true after commit? | Every committed order has a corresponding outbox event |
| Failure condition | What can fail in inputs, processing, or dependencies? | PostgreSQL outbox write fails; HTTP provider times out |
| Response policy | How does the system return errors, roll back, retry, or compensate? | Roll back entire transaction; retry with backoff on transient errors |
| Test evidence | Where must we observe to confirm the outcome? | HTTP status/body, SQL rows, events, consumer state |

**Note:** HTTP codes, retry intervals, timeout thresholds, duplicate-request reply rules, and compensation mechanisms are **system contract decisions**. This lesson uses a hypothetical contract for illustration; when applying to a real project, verify the specification and behavior approved by the owning team rather than assuming every API shares the same conventions.

## 2. Gathering Requirements from Verifiable Sources

Never derive all tests solely from endpoint names. Sources to cross-reference include:

1. **Use cases and acceptance criteria:** what does the user do, what counts as success, and where are the business limits?
2. **API contracts:** OpenAPI, request/response schemas, status codes, validation rules, versioning, and idempotency mechanisms.
3. **Domain invariants:** which records must exist together, quantity limits, valid order statuses, state transition conditions.
4. **Schemas and migrations:** foreign keys, unique constraints, data types, `NOT NULL` checks, transactions, and isolation.
5. **Messaging contracts:** topic names, event schemas, keys, `eventId`, publish timing, delivery guarantees, retry and dead-letter mechanisms.
6. **Dependency contracts:** error modes, timeouts, rate limits, retryability, side effects, and sandbox environments.
7. **Operations and past incidents:** errors in logs, incidents, resource limits, latency, and CI constraints that can affect tests.

If two sources conflict, log an **open issue for clarification** with the contract owner. For instance, API docs may specify `409` on duplicate requests while business requirements demand returning the existing order: never write assertions based on guesswork. A scenario without an agreed expected outcome is not ready for approval as a test.

### Template for describing a testable requirement

```text
ID: FR-02
Name: Order created successfully
Source: POST /orders contract and order-creation transaction rules
Given: requestId does not exist; valid sku; quantity in [1, 20]
When: Client sends POST /orders
Then: API returns 201 with orderId
And: Database has exactly 1 order matching requestId
And: Same transaction has exactly 1 OrderCreated outbox event
Observed at: HTTP response + PostgreSQL post-commit
Out of scope: Kafka received the event or email was sent
```

This template forces the author to specify **input, initial state, action, outcome, and observation points**. The "Out of scope" line prevents misinterpreting a green test.

## 3. Running Example: Order Creation

Suppose a Spring Boot application receives `POST /orders` with `requestId`, `customerId`, `sku`, `quantity`. The application validates input, checks product availability (if applicable), saves the order to PostgreSQL, and writes an `OrderCreated` event to the outbox table **in the same database transaction**. A publisher reads the outbox and sends to Kafka; a consumer picks it up and updates the notification system.

```mermaid
flowchart LR
    C[Client] -->|POST /orders| API[Order API]
    API -->|Validation| S[OrderService]
    S -.->|HTTP availability check| INV[Inventory API]
    S -->|transaction| D[(PostgreSQL: orders)]
    S -->|same transaction| O[(PostgreSQL: outbox_events)]
    O -->|read pending| P[OutboxPublisher]
    P -->|OrderCreated| K[(Kafka)]
    K -->|consume| N[Notification Consumer]
```

To keep expected outcomes unambiguous, the **example contract** stipulates:

- `quantity` is an integer from **1 to 20**; `requestId` is a deduplication key within the defined caller scope.
- Valid, non-duplicate request succeeds: `201 Created`, body contains `orderId`; database contains one order and one outbox event.
- Resending the same `requestId` with **identical business payload** returns `200 OK` with the existing `orderId`, creating no extra order/event; resending the same key with a different payload returns `409 Conflict`.
- Valid SKU that is unavailable returns `409 Conflict`, creating no order/event. Failure responses from Inventory API have their own handling contract, such as `503 Service Unavailable` when the dependency is temporarily down.
- Publisher runs **after** the order-creation transaction commits. Kafka downtime does not lose the committed outbox row; publishing can complete later.
- Consumer must prevent duplicate side effects via `eventId` if the design allows at-least-once delivery.

These rules are **explicitly stated assumptions**, not mandatory standards for every service. If the Inventory API performs a **stock reservation** rather than just reading status, you must add a compensation requirement: rolling back PostgreSQL does not automatically undo a reservation made in an external service.

## 4. Turning Functional Requirements into Measurable Conditions

Assign stable requirement IDs so you can trace and update them when contracts evolve:

| ID | Requirement | Data / preconditions | Observable outcome required |
|---|---|---|---|
| `FR-01` | Validate request | Valid JSON; quantity from 1 to 20 | Accept only data valid under schema and business rules |
| `FR-02` | Create order | New `requestId`, valid SKU | `201`, exactly one order with mapped fields and one outbox event |
| `FR-03` | Reject when out of stock | Inventory returns unavailable status | `409`; create neither order nor event |
| `FR-04` | Idempotent order creation | Same `requestId`, unchanged payload | Return same `orderId`; do not increment order/event count |
| `FR-05` | Atomic order and outbox write | Single PostgreSQL transaction | Commit writes both; failure inside transaction rolls back both |
| `FR-06` | Publish committed events | Pending outbox event exists | Kafka receives contract-compliant payload; outbox status updates per publisher mechanism |
| `FR-07` | Process event | Consumer receives valid `OrderCreated` | Expected side effect occurs, linkable to `orderId`/`eventId` |

### Clarifying vague statements

**Not measurable:** "The system saves the order correctly."  
**Measurable:** "After `POST /orders` returns `201`, table `orders` contains exactly one row with `request_id = X`, `sku = Y`, `quantity = 2`, and table `outbox_events` contains exactly one `OrderCreated` row linked to that `order_id`."

**Not measurable:** "Retry must work."  
**Measurable:** "When Kafka is unavailable during the initial publish pass, the outbox retains the unacknowledged event; once Kafka recovers, the event publishes successfully within the test's wait budget without losing payload data."

Distinguish **business intent** (e.g., do not lose events) from **implementation mechanism** (e.g., using an outbox). Tests need contract evidence; testing the mechanism itself is warranted whenever that mechanism is the risky part needing verification.

## 5. Classifying Failure Conditions by Origin

Failure conditions should be cataloged **by integration boundary**, not merely as "happy path / unhappy path." The same error code can stem from different causes, and the same cause can lead to different outcomes depending on the contract.

| Error category | Example triggered fault | Expected response in example contract | State & side-effect checks |
|---|---|---|---|
| Bad input | Missing `sku`, unparseable JSON | `400 Bad Request` | No order/event for the request |
| Out-of-bounds value | `quantity = 0` or `21` | `400 Bad Request` | Nothing persisted; consistent validation message |
| Business violation | SKU out of stock | `409 Conflict` | No order/event created; no transition to success state |
| Idempotency conflict | Same `requestId` with different payload | `409 Conflict` | Existing data untouched; no extra order/event |
| Concurrent contention | Two requests with same `requestId` arrive nearly simultaneously | Only one order created; response per contract | Unique constraint enforces single row; no duplicate events |
| HTTP dependency unavailable | Inventory returns `503` or times out | `503` if contract specifies; bounded retries if appropriate | No order/event written without meeting business conditions |
| HTTP dependency malformed schema | Inventory returns `200` with invalid body | E.g., `502 Bad Gateway` per contract | Never treat malformed response as "in stock" |
| Database write failure | SQL constraint or insert error | Return appropriate error, never success | Transaction rolls back; no half-written order/event |
| Outbox write failure | Event insert fails inside order transaction | Request fails | Never commit order if outbox write fails |
| Kafka temporarily down | Publisher cannot send / misses ack | Post-commit retry per policy | Outbox remains intact; do not mark published without confirmation |
| Consumer duplicate delivery | Broker redelivers same `eventId` | Idempotent per consumer rule | Only one logical side effect; safe reprocessing |
| Invalid event | Unknown schema version, missing required field | Reject/dead-letter per policy | No false success processing; observable error/status |

Three failure types must be separated in tests:

- **Permanent failures:** invalid requests, unauthorized access, malformed schemas that cannot self-heal. Retrying the same request usually does not help; return a clear error or route the message to an error-handling path.
- **Transient failures:** timeouts, `429`, `503`, broker restarts. Retrying can help, yet must have limits, backoff, timeouts, and outcome tracking.
- **Ambiguous outcomes:** the request reached the dependency, then the client timed out before learning whether the remote side committed. Never assume "nothing was created"; use an idempotency key, status lookup, or reconciliation.

**Caution with retries:** retry safely only when the operation is idempotent or backed by deduplication/reconciliation. Re-POSTing a reservation or payment without idempotency can duplicate side effects even when the HTTP client saw a timeout.

## 6. From Requirements to Given–When–Then Scenarios

Each scenario should have a `scenarioId`, linked `requirementId`, isolated data, and an **oracle** (pass/fail criterion). Key cases:

### SC-01 — Order and outbox created successfully (`FR-02`, `FR-05`)

**Given** `requestId` does not exist, valid SKU, `quantity = 2`, required dependencies ready.  
**When** client sends `POST /orders`.  
**Then** API returns `201`, body contains `orderId`; PostgreSQL has exactly one order tied to `requestId` with accurate fields; exactly one `OrderCreated` outbox row tied to `orderId`.  
**Proof scope:** HTTP → application → PostgreSQL. Does not prove Kafka received the event.

### SC-02 — Boundary values and validation (`FR-01`)

| `quantity` | Expectation | Value verified |
|---:|---|---|
| `0` | Reject | Invalid lower boundary |
| `1` | Accept | Valid lower boundary |
| `20` | Accept | Valid upper boundary |
| `21` | Reject | Invalid upper boundary |
| `null`, unparseable string | Reject | Data type/schema |

For rejected cases, verify **no new data** exists for `requestId`. For accepted cases, ensure fixtures provide available stock; otherwise, an out-of-stock error could mask the validation requirement under test.

### SC-03 — Request replay and concurrency (`FR-04`)

**Given** a valid request already created `orderId = O`.  
**When** resending the same `requestId` and payload.  
**Then** returns `O`, and order/outbox counts for that key remain one.  
**And** when two concurrent fresh requests arrive with the same key, ultimately only one order exists; responses from both follow the agreed contract.

Do not just `verify` the service called `save()` once: proving real deduplication requires observing constraints and committed data, especially under concurrency.

### SC-04 — Never commit half a transaction (`FR-05`)

**Given** a test hook capable of failing the outbox write **inside the transaction**.  
**When** sending a valid order-creation request.  
**Then** the request fails per contract, with no order row and no outbox row for that request.

Atomicity cannot be proven from SC-01 alone: seeing both rows on success does not prove both roll back on failure.

### SC-05 — HTTP provider timeout (`FR-03`, dependency failure policy)

**Given** an HTTP stub simulating Inventory API responding slower than the timeout.  
**When** sending an order-creation request.  
**Then** API returns a transient error per contract without saving order/event; call count, retries, and backoff stay within policy.  
**Must verify:** the real HTTP client enforces timeouts and maps exceptions accurately. A controlled HTTP stub makes the scenario repeatable without depending on a live service.

### SC-06 — Broker outage and duplicate consumer processing (`FR-06`, `FR-07`)

**Given** outbox holds a committed event while Kafka is unavailable on the first publish attempt.  
**When** the publisher attempts to send and the broker subsequently recovers.  
**Then** the outbox loses no events during the outage; the publisher resumes per policy and the consumer receives the right payload.  
**And** when the same `eventId` is consumed a second time, the system produces no extra logical side effect.

This is **eventual consistency**: the API's `201` response may arrive before Kafka receives the event. Expecting "Kafka must already have the event when HTTP returns" is wrong when the architecture uses an asynchronous outbox.

## 7. Building a Requirements-and-Evidence Traceability Matrix

A matrix prevents ending up with many tests while a critical requirement goes unverified.

| Requirement | Scenario | Real boundaries to run | Primary oracle | Example priority |
|---|---|---|---|---|
| `FR-01` | `SC-02` | HTTP → validation | Response and no row written on bad input | P0 |
| `FR-02` | `SC-01` | HTTP → service → PostgreSQL | `201`, order fields, event row | P0 |
| `FR-03` | `SC-05` + out-of-stock case | HTTP client → HTTP stub | Contract error, no data written | P1 |
| `FR-04` | `SC-03` | API → transaction → DB unique constraint | One order/event per key; consistent response | P0 |
| `FR-05` | `SC-01`, `SC-04` | Service → PostgreSQL | Both rows commit; both roll back on error | P0 |
| `FR-06` | `SC-06` publisher part | Publisher → real Kafka | Event eventually sent; outbox not lost | P1 |
| `FR-07` | `SC-06` consumer part | Kafka → consumer → persistence | Right payload and side effect; no duplicates | P1 |

**P0/P1 are example classifications**, not fixed priorities for every project. Raise priority for behaviors carrying financial impact, data loss, security breaches, non-recoverability, or past incidents. Lower investment on low-risk combinations already well covered at an appropriate layer.

One requirement may need multiple test types: unit tests covering all calculation branches, integration tests verifying persistence/network/serialization, contract tests catching provider–consumer drift, and a few end-to-end tests for business journeys. **Never infer sufficient requirement coverage from test count alone.**

## 8. Implementing a Slice with JUnit, Spring TestContext, and Testcontainers

The example below verifies `SC-01` and part of `SC-02` using a real API, real service, and real PostgreSQL. **This is sample code for a hypothetical application**: your project needs `POST /orders`, schemas `orders(id UUID, request_id, sku, quantity)` and `outbox_events(aggregate_id UUID, event_type)`, migrations, Spring Boot/JUnit/Testcontainers test dependencies, and fixtures making the SKU valid. If order creation calls an Inventory API, configure a ready HTTP stub/fixture for the success path before running this sample.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderRequirementsIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void useContainerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void fr02_validOrder_createsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var payload = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", payload, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("orderId").asText());

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ? AND sku = ? AND quantity = ?",
            Long.class, orderId, requestId, "BOOK-001", 2
        );
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Long.class, orderId
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }

    @Test
    void fr01_zeroQuantity_returns400WithoutCreatingOrder() {
        String requestId = "it-" + UUID.randomUUID();
        var payload = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 0
        );

        ResponseEntity<String> response =
            client.postForEntity("/orders", payload, String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Long.class, requestId
        );
        assertThat(orderCount).isZero();
    }
}
```

### What this test covers and does not cover

- `@SpringBootTest(RANDOM_PORT)` opens an HTTP server and runs the real app; `TestRestTemplate` sends requests over HTTP. This checks serialization, validation, service, and persistence in one slice.
- `@DynamicPropertySource` points the datasource to the PostgreSQL container started by Testcontainers; migrations must run on that DB. This test catches SQL dialect, mapping, and constraint discrepancies that mock repositories miss.
- Each test uses its own `requestId`, so assertions do not depend on rows created by other tests. `FR-01` here proves `quantity = 0` and no **order** created; to also prove "no outbox event," the schema/event payload needs a queryable correlation field or a dedicated observation mechanism.
- Neither test yet checks idempotency, concurrency, rollback when outbox write fails, the Inventory HTTP client, Kafka, or the consumer. Those items need dedicated scenarios/tests per the matrix.
- A class-level static container works well for illustration, yet if Spring caches and reuses the context across classes after the container stops, adjust container/context lifecycles to avoid pointing at a dead datasource.

**Important transaction note:** `@Transactional` on a Spring test method normally rolls back the **test-managed transaction**. With HTTP running on a separate server thread like `RANDOM_PORT`, server-side transactions lie outside the test transaction; rolling back on the test thread **does not** remove rows committed by the server. Use isolated fixtures/correlation IDs and controlled cleanup, or a dedicated DB per test/suite. Tests for outbox write failure must trigger the error **before commit** and verify no corresponding order/event remains.

## 9. Simulating Failures While Preserving Integration Boundaries

Choose test doubles based on **what you want to verify**, not merely setup speed:

| Goal | Keep real | Control with | Evidence limits |
|---|---|---|---|
| Persistence, mapping, constraints, transactions | Spring repository + PostgreSQL | Fixture data; fault injection inside transaction | Does not prove broker or external providers |
| HTTP client timeout/`503`/malformed JSON | Real HTTP client + serialization/timeouts | WireMock or HTTP stub server | Does not prove production provider works |
| Kafka producer/consumer, schemas, acks, retries | Real Kafka broker, serializers, listeners | Kafka Testcontainers and test producer/consumer | Does not verify the whole system if other adapters are stubbed |
| Pure business rules | Service logic | Mock collaborators in unit tests | Does not prove SQL/network/serialization |

### Steps for an HTTP timeout test

1. Start an HTTP stub with endpoints and bodies matching the Inventory API contract.
2. Configure the HTTP client URL in Spring TestContext to point to the stub; choose a controlled test timeout value.
3. Have the stub deliberately return `503` or delay beyond the timeout; verify whether the client retries, max retry count, and stop timing.
4. Send a request via the Orders API; assert contract status/error code and no order/outbox created.
5. Verify the request sent to the stub had the right path/headers/body; for retry cases, observe exact invocation counts.

To test **disconnect after the remote side received the request**, the stub should simulate a failure response after recording the request. This differs from a connect failure before sending: the provider's outcome may be **unknown**, so assertions must not assume no side effect occurred.

### Steps for a messaging test

1. Create an outbox event with a unique `eventId` and `orderId`; start Kafka via Testcontainers.
2. Let the real publisher emit the event; verify schema/key and that the consumer actually processes the event.
3. Use bounded-timeout polling (e.g., Awaitility) to wait for side effects; never use a fixed `Thread.sleep` and then read results.
4. Resend the same `eventId` to check idempotency on **the final side effect**, not just checking the consumer was invoked once.
5. Inject transient errors and poisoned events; verify retry/dead-letter handling per system policy, avoiding infinite loops or hanging CI runs.

Example assertion for an asynchronous consumer (assuming fixtures, Kafka, and repository are set up):

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByOrderId(orderId)).isEqualTo(1L);
});
```

`15` seconds here is only an illustrative wait limit. Actual thresholds must fit CI characteristics and system timing policies; if the expected condition is not met before timeout, the test must fail with adequate diagnostics.

## 10. Prioritizing Scenarios for Depth and Stability

When input and failure combinations grow large, do not take the Cartesian product of every input with every dependency failure. Select tests by **boundary risk**, bug-detection value, and state recovery difficulty.

Suggested priority order:

1. **Data integrity:** commit/rollback, unique constraints, idempotency, zero lost outbox events.
2. **Observable contracts:** API success/error responses, schemas, mappings across HTTP/SQL/events.
3. **Failure-prone dependencies:** timeouts, retry/backoff, rate limits, broker disconnects, duplicate consumer handling.
4. **Boundaries and edge combinations:** min/max values, invalid transaction states, null/malformed payloads, concurrent contention.
5. **Recovery scenarios:** publisher restarts, event replay, reconciliation when remote transaction outcome is unknown.

For each CI test, document **run prerequisites** (container runtime, migrations, topics), **isolated data**, **reasonable timeouts**, **diagnostics** (`requestId`/`eventId` in logs), and **parallelizability**. Prefer filtering by correlation key over counting every row in the database or every message on a shared topic.

In asynchronous systems, tests should wait conditionally for final state rather than asserting right after publish. In HTTP systems, configure explicit timeouts; in database systems, verify constraints/transactions against real PostgreSQL if production uses PostgreSQL. Those choices cut down "green locally, red in CI" failures caused by environment drift, timing, and shared state.

## 11. Practice Exercise: Designing Scope for a New Feature

**Problem:** a user sends `POST /payments` with `idempotencyKey`, `orderId`, `amount`; the service writes a payment request to PostgreSQL, calls a payment gateway over HTTP, and publishes `PaymentCompleted` upon confirmation. The payment gateway sometimes times out after already processing the request.

**Tasks:**

1. Write at least **5 functional requirements** with IDs, preconditions, and observable postconditions; include invariants "never double-charge" and "event is published only upon proper confirmation."
2. List at least **8 failure conditions**, including invalid amount, duplicate idempotency key, DB write failure, provider `4xx`, provider `5xx`, timeout **before/after sending request**, Kafka outage, and duplicate event processing.
3. For each condition, specify expected behavior: return error, roll back, query status, retry, compensate, or enqueue for later; never assume database rollback undoes a provider-side transaction.
4. Choose **4 integration test scenarios** with real boundaries to run and evidence at API/DB/HTTP stub/Kafka; present a requirement → scenario matrix.
5. Explain how to generate per-test `idempotencyKey`/`eventId`, perform cleanup, and use bounded polling so CI never flakes.

### Evaluation criteria for the exercise

A design passes when someone else can read a scenario and identify exactly **which fixtures to build, which dependencies stay real, which fault to induce, which state to verify, and when PASS/FAIL is decided**. If "gateway timeout" is handled by unconditionally retrying the charge call, revise the design because it fails to guard against double-charging when the prior outcome is unknown.

## 12. Pre-Integration-Suite Checklist

- [ ] Requirements have IDs, sources, and agreed expected outcomes.
- [ ] Success, input error, business error, and dependency failure cases are defined for each key boundary.
- [ ] Invariants/atomicity/idempotency rules have independent verification evidence.
- [ ] Scenarios specify Given–When–Then, fixtures, triggered fault conditions, and pass/fail oracles.
- [ ] **Local commit**, **event publication**, and **final async processing** states are clearly distinguished.
- [ ] Real vs. stubbed dependencies are listed along with limitations the test does not prove.
- [ ] Traceability exists from requirement to test, prioritized by risk, with a contract owner.
- [ ] Tests use isolated data/correlation keys, finite timeouts, cleanup, and adequate CI diagnostic logging.

**Key takeaway:** A strong integration test suite starts with **requirements and failure conditions falsifiable with evidence**, then selects frameworks and environments. Only when we know the exact behavior, commit point, dependency boundaries, and state to observe can we write tests that reflect real application risks.
