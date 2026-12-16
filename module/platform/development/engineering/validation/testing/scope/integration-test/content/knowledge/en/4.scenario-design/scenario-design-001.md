# Translating Interaction Requirements into Input Conditions and Observable Outcomes

> **Chapter:** Scenario Design  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learning integration test design to verify real interactions between APIs, services, databases, messaging, and external dependencies. Examples use JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Analyze an interaction description across multiple components to identify **inputs**, **preconditions**, **triggering actions**, **integration boundaries**, and **observable outcomes**.
2. Write Given–When–Then scenarios with concrete values, initial state, and final state, including both effects that **must occur** and effects that **must not occur**.
3. Turn scenarios into assertions at the right places: HTTP response, committed data rows, outbox records, broker messages, or consumer-side state changes.
4. Design scenarios for success, invalid data, boundaries, retries, timeouts, duplicates, and concurrency; and clearly state the limits of each test.
5. Prepare fixtures, transactions, and asynchronous waiting mechanisms so that results are reliable in CI.

## 2. Why Is an Interaction Requirement Not Yet a Test Case?

Consider the requirement: **“When a customer creates an order, the service must check inventory, save the order, and notify the payment system.”** This sentence describes intent, yet still leaves critical questions unanswered:

- What data does the customer send? Does the product exist, and how much stock is available?
- Is inventory checked via an external API or in the database? Does the operation only read stock or also reserve it?
- Does “save the order” mean calling `repository.save()`, flushing SQL, or a **successful commit**?
- Does “notify” mean writing to the outbox, broker acknowledgment of receiving the message, or the consumer having updated the payment?
- If stock is insufficient, which HTTP status code is returned? Must there be no order and no new event?
- If the request is sent twice or two requests arrive concurrently, what outcomes are permitted?

A test that merely sends a request and asserts `HTTP 201` can still pass when the order is not committed or when the event carries the wrong `orderId`. Scenario design requires turning vague descriptions into **independently verifiable conditions and signals**.

**Principle:** Do not equate a single successful call with correct business behavior. Every assertion must tie to a specific risk or requirement; every conclusion must be limited to the components actually exercised.

## 3. Seven Elements of an Integration Scenario

A scenario can be documented using the framework below:

| Element | Design Question | Example |
|---|---|---|
| **(1) Requirement / Invariant** | What must hold true in every valid outcome? | One request key produces at most one order; stock is never negative |
| **(2) Boundary** | Which real components participate in the test? | HTTP mapping → `OrderService` → PostgreSQL |
| **(3) Given** | What are the initial state, configuration, fixtures, and dependencies? | SKU has 5 items available; no order exists with this request key |
| **(4) When** | What exact action, payload, and timing trigger the flow? | `POST /orders`, the above SKU, `quantity=2`, unique request key |
| **(5) Then — positive outcomes** | Which values, rows, and events **must exist**? | `201`, `orderId`, one order row with `quantity=2`, remaining stock is 3 |
| **(6) Then — negative outcomes** | What **must not** happen? | No second order for the same request key; no event published on failure |
| **(7) Timing and oracle** | Where to observe, after commit or after how long? | Read PostgreSQL after the request; wait up to 10 seconds for the event using a consumer test |

A **test oracle** is the source of truth used to decide PASS/FAIL. An oracle can be a business rule, API contract, unique constraint, database state change, or an event actually read by a consumer. You should not compute all expected values using the output of the same function under test, because both sides could be wrong together.

A short template description:

```text
ID: SC-ORDER-01
Requirement: Create an order successfully and persist the correct state.
Boundary: API + service + real PostgreSQL.
Given: SKU A has available=5; requestKey K has not been used.
When: POST /orders with SKU A, quantity=2, requestKey=K.
Then(+): HTTP 201; valid orderId; exactly 1 order for K is committed;
         order.quantity=2; inventory.available=3.
Then(-): No second order for K.
Observation: HTTP body and SQL query from a read connection after the request.
```

Workflow diagram for turning a requirement into a test:

```mermaid
flowchart TD
    A[Interaction requirement] --> B[List components and boundaries]
    B --> C[Identify invariants and business rules]
    C --> D[Choose Given and fixture data]
    D --> E[Write When with concrete payload]
    E --> F[Define Then: present and absent]
    F --> G[Choose observation points + timing]
    G --> H[Automated test + PASS/FAIL verification]
```

## 4. Running Example: The Order Creation Flow

### 4.1. Locking Down the Contract of the Illustrative System

To avoid turning assumptions into facts, first state the system conventions used in this lesson:

1. The client sends `POST /orders` with `requestKey`, `sku`, `quantity`, and `customerId`.
2. `OrderService` reads and reserves stock in the **application's PostgreSQL**, executed within a single transaction. When creating an order with `quantity=q`, available stock decreases by exactly `q`.
3. A new order has status `PENDING_PAYMENT`; the server returns `HTTP 201`, `orderId`, `status`, and `Location` pointing to the order resource.
4. In the **same transaction**, the service writes an `OrderCreated` row into the outbox table with `aggregate_id=orderId`. An independent publisher relays events from the outbox to Kafka after commit.
5. `Payment Service` receives `OrderCreated` and creates a `PENDING` payment; payment processing completes later and is not part of the order creation response.
6. `requestKey` identifies a single order creation operation. Resending the same key with the same payload does not create another order or reduce stock again. Reusing a key with a different payload returns `409`.
7. Invalid quantity returns `400`; nonexistent product returns `404`; quantity exceeding stock returns `409`. Rejected requests create no order or outbox row.

These fields, error codes, SLAs, and idempotency policies are an **illustrative contract for practice**, and must be replaced by real product decisions when applied.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant S as OrderService
    participant D as PostgreSQL
    participant O as Outbox publisher
    participant K as Kafka
    participant P as Payment Service
    C->>A: POST /orders (requestKey, sku, quantity)
    A->>S: createOrder(...)
    S->>D: transaction: check + deduct inventory
    S->>D: insert order + outbox event
    D-->>S: COMMIT
    S-->>A: orderId, PENDING_PAYMENT
    A-->>C: 201 Created
    O->>D: read committed outbox
    O->>K: publish OrderCreated
    K-->>P: OrderCreated
    P->>P: create PENDING payment
```

**Clearly delineate observation milestones:** API–database tests verify the segment from `POST /orders` to **committed order and outbox rows**. Publisher–Kafka tests verify publishing. Consumer–payment database tests verify event processing. You must not use the existence of an `outbox row` as proof that the Payment Service has created a payment.

### 4.2. Converting Initial Requirements into Given–When–Then

```gherkin
Feature: Order creation with inventory and integration events

Scenario: Create a new order successfully
  Given SKU "BOOK-123" exists and has 5 available items
    And no order exists with requestKey "K-001"
  When the client sends POST /orders with requestKey "K-001"
    And the payload contains sku "BOOK-123" and quantity 2
  Then the API returns 201 with a non-empty orderId and status "PENDING_PAYMENT"
    And there is exactly one order for requestKey "K-001" in PostgreSQL
    And the order contains sku "BOOK-123" and quantity 2
    And stock for "BOOK-123" has 3 remaining
    And there is exactly one outbox row "OrderCreated" linked to orderId

Scenario: Reject due to insufficient stock
  Given SKU "BOOK-123" only has 1 available item
    And requestKey "K-002" has not been used
  When the client orders 2 items of "BOOK-123" with requestKey "K-002"
  Then the API returns 409 with error code "INSUFFICIENT_STOCK"
    And stock remains 1
    And no order exists with requestKey "K-002"
    And no outbox row "OrderCreated" exists for that request
```

The values `BOOK-123` and `K-001` in the scenarios are **readable illustrative data**. When writing tests that run in parallel, you must generate unique `sku` and `requestKey` values or use isolated schemas/containers, because hard-coding the same keys across multiple tests can make tests depend on one another.

## 5. Designing Preconditions (Given) from the Dependency Graph

The input conditions of an integration test encompass more than the request body. You must know what **already exists** before the action:

| Dependency | Given Data / Configuration | How to Prepare | Evidence of Proper Preparation |
|---|---|---|---|
| API and Spring context | Routes, validation, and security matching test config | `@SpringBootTest`, `@AutoConfigureMockMvc`, or `RANDOM_PORT` | Context starts; request reaches the right controller |
| PostgreSQL | Migrations have run; SKU exists; stock=5; no requestKey K | Testcontainers, SQL fixture, or repository | Pre-test query returns the expected state |
| Transaction | Unique constraint for request key; stock update constraint | Real schema migration | DB enforces constraints, not just mocks |
| Broker | Controlled topic, serializer, consumer group/offset | Kafka Testcontainers in test broker | Consumer can receive test messages |
| External HTTP | Specified status or response | WireMock / HTTP stub | Stub receives expected URL, headers, and payload |
| Clock | Explicit timestamp and time zone when expiry applies | Inject fixed `Clock` | Expected time is independent of the runner machine |

### 5.1. Distinguishing Preconditions from Outcomes

“The product exists and has stock 5” is **Given**. “After placing the order, remaining stock is 3” is **Then**. If a test creates an order beforehand and reads back that same order without proving that the request altered it, the test does not verify order creation behavior.

One way to avoid confusion is to read the **baseline state** beforehand and check the delta after the operation:

```text
Given: inventory.available = 5, count(order where requestKey=K) = 0
When:  POST /orders(quantity=2, requestKey=K)
Then:  inventory.available = 3, count(order where requestKey=K) = 1
```

If tests share a database, do not assert `count(orders) = 1` across the entire table. Filter by keys owned by the test to avoid valid rows created by other tests.

### 5.2. Input Data Partitioning

For the `quantity` field and the rule `1 <= quantity <= available`, construct equivalence classes and boundary values:

| Class | Given | When | Then |
|---|---|---|---|
| Negative value | `available=5` | `quantity=-1` | `400`, no data changes |
| Zero value | `available=5` | `quantity=0` | `400`, no data changes |
| Minimum valid | `available=5` | `quantity=1` | `201`, remaining stock is 4 |
| Equal to remaining stock | `available=5` | `quantity=5` | `201`, remaining stock is 0 |
| Exceeding remaining stock | `available=5` | `quantity=6` | `409`, remaining stock is 5 |
| Nonexistent SKU | Selected SKU does not exist | `quantity=1` | `404`, no order created |

Other cases can include `quantity=null`, malformed JSON types, missing `requestKey`, or invalid customer. Most pure validation should live in unit tests or slice tests; keep a few critical cases in integration tests to prove that API mapping, transactions, and the database work according to the contract.

## 6. Designing Observable Outcomes (Then)

An integration scenario often has **multiple observation points**. Write assertions against real outcomes rather than using mock verification as a substitute for commit or delivery.

| Milestone | Oracle / Observation Point | Sample Assertion | Cannot Be Inferred from That Milestone Alone |
|---|---|---|---|
| API response | HTTP status/headers/JSON | `201`, `$.orderId` has value, `$.status=PENDING_PAYMENT` | That the database committed |
| Saved order | Real PostgreSQL | Row has matching request key, SKU, quantity, and status | That Kafka received the message |
| Deducted stock | Real PostgreSQL | Value decreased from 5 to 3, non-negative | That the payment service ran |
| Durable outbox | Committed outbox row | `OrderCreated.aggregate_id == orderId`, correct payload | That the publisher succeeded in sending the message |
| Broker received | Consumer test reading Kafka | Correct topic/key, event ID, payload within timeout | That the business handler applied the side effect |
| Processed downstream | Payment database or API | Payment `PENDING` for `orderId`, no duplicate by `eventId` | That payment has completed |

### 6.1. Positive and Negative Outcomes

When an operation is rejected, checking only HTTP `4xx` is insufficient. You must add **negative assertions**: no order row, unchanged inventory, and no outbox event. When an operation succeeds, verify **exactly one business effect**, not merely “at least one row.”

Example:

```sql
-- Positive assertion: exactly one order for the request under test.
select count(*) from orders where request_key = :requestKey;

-- Verify order status and contents.
select id, sku, quantity, status
from orders where request_key = :requestKey;

-- Negative assertion for a rejected request:
-- count(*) must be 0 for the test's own requestKey.
select count(*) from orders where request_key = :rejectedKey;
```

These queries are only valid when the input variables are keys controlled by the test and the schema reflects the stated contract.

### 6.2. Distinguishing Transaction Milestones

When a service writes an order, the sequence may be `save` → `flush` → **commit**. Verifying a mock `repository.save()` only proves a method call; even flushed SQL can still be rolled back. For a requirement stating “the order is durably persisted,” you must observe from an independent read transaction **after** the order creation transaction finishes. On failure, confirm there is no partially committed data.

Putting `@Transactional` on a test can cause operations inside the test-managed transaction to roll back after the test. That is a convenient isolation tool for some repository tests, but unsuitable when the goal is to prove commit or after-commit behavior. Requests through a real server or asynchronous consumers typically execute transactions in other threads/processes and are not automatically rolled back by the test.

### 6.3. Distinguishing Asynchronous Milestones

For the outbox → Kafka → consumer flow, explicitly declare which milestone each test guarantees:

- **Outbox persisted:** An event row is committed alongside the order, preventing loss if the process crashes right after commit.
- **Published to broker:** The producer sent the event and the test consumer read it from the broker under the selected configuration.
- **Processed downstream:** The consumer updates payment state properly, even when the event is redelivered.

Do not write “the message must arrive immediately.” Use measurable conditions, such as “within 10 seconds after commit, the test consumer reads an event with `requestKey=K`.” The 10-second limit here is an **illustrative test threshold**, which must be chosen based on real system behavior and CI budget. Finite timeouts and clear polling conditions avoid fixed sleeps and reduce flaky tests.

## 7. Building a Scenario Matrix by Interaction Failures

After writing the happy path, expand across risks at the boundaries between components:

| ID | Given and When | Then / Observed Invariants | Suitable Test |
|---|---|---|---|
| SD-01 | Stock 5, order 2, new request key | `201`; one order, stock 3, one outbox row with same `orderId` | API + service + PostgreSQL |
| SD-02 | Stock 1, order 2 | `409`; 0 new orders/outbox rows; stock stays 1 | API + DB |
| SD-03 | Order with `quantity=0` | `400`; 0 durable side effects | API + validation + DB |
| SD-04 | Same key and same payload resent | Returns same order; no further stock deduction; no extra logical `OrderCreated` effect | API + DB |
| SD-05 | Same key but different payload | `409`; original order unchanged | API + DB |
| SD-06 | Two concurrent requests competing for the last 1 unit | No overselling; total committed quantity does not exceed available stock | Two clients + PostgreSQL transaction/locking |
| SD-07 | DB fails before commit | No partial commit of order or outbox; API returns appropriate error | Service + DB, controlled fault injection |
| SD-08 | Publisher temporarily loses broker connection | Committed outbox remains retryable; event publishing intent is not lost | Outbox publisher + broker failure/reconnect |
| SD-09 | One event delivered twice to consumer | One payment creation effect per `eventId`; consistent state | Kafka consumer + payment DB |
| SD-10 | HTTP dependency returns `503` or times out | Applies retry/fallback per contract; creates no invalid side effects | HTTP client + stub + DB when needed |
| SD-11 | Event payload missing required field | Consumer handles per error policy (reject/DLQ); creates no invalid payment | Contract + consumer integration |

**You do not need to cram everything into a single E2E test.** Each row should run within the **narrowest boundary that still detects the target failure**. For example, SD-06 requires a real database with concurrency control; SD-11 requires schema/consumer verification, not a browser.

### 7.1. Concurrency Scenarios: Expected Values Must Be Invariants

If only 1 item remains and two different requests simultaneously order 1 item, you cannot assert ahead of time whether request A or B wins when running concurrently. The proper expected values are:

```text
Number of committed successful orders <= 1
Final stock >= 0
Sum of successful order quantities + final stock = 1
No outbox event for the rejected order
```

If business requirements dictate that exactly one request must succeed, you can assert `successCount == 1` when both requests are valid and the system is guaranteed to accept at least one. Consider timeouts and retry policies before deciding the oracle. Use `CountDownLatch`/barriers to increase execution overlap; **do not use `Thread.sleep` to assume a race condition was reproduced**.

### 7.2. Retries and Idempotency

Inputs for an idempotency test are not just the same payload, but also the **same request identifier**. Each resend must observe a consistent `orderId`, unchanged order row count, no further stock deduction, and no duplicate logical events created. If the broker uses at-least-once delivery, multiple physical deliveries may occur; a reasonable criterion is typically **a single business effect** and safe duplicate handling by the consumer, rather than assuming the broker delivers each message strictly once.

## 8. Implementing a Scenario with JUnit, Spring TestContext, and Testcontainers

The following example turns **SD-01** into an automated test. Assume the Spring Boot application already has tables created via migrations:

```text
inventory(sku VARCHAR PRIMARY KEY, available INTEGER NOT NULL)
orders(id UUID PRIMARY KEY, request_key VARCHAR UNIQUE,
       sku VARCHAR, quantity INTEGER, status VARCHAR)
outbox_events(id UUID PRIMARY KEY, aggregate_id UUID,
              event_type VARCHAR, payload JSONB)
```

The illustrative endpoint accepts JSON `requestKey`, `sku`, `quantity`, returning `201` with `orderId`, `status=PENDING_PAYMENT`. Upon successful commit, the service deducts inventory, inserts the order, and writes to the outbox in the **same transaction**. Fields, SQL, and annotations must be adjusted for the real application; this snippet cannot run standalone without the corresponding controller, entities, and migrations.

The example targets Java 17+, JUnit Jupiter, Spring Boot 3.1+ with `@ServiceConnection`, Spring Boot Test, JDBC, and Testcontainers PostgreSQL/JUnit Jupiter. Containers require a CI environment capable of running Docker or a compatible container runtime.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CreateOrderScenarioIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @Test
    void newOrderCommitsOrderInventoryAndOutboxTogether() throws Exception {
        // Given: data owned exclusively by this test; no dependency on order or preset IDs.
        String sku = "IT-" + UUID.randomUUID();
        String requestKey = "REQ-" + UUID.randomUUID();
        jdbc.update("insert into inventory (sku, available) values (?, ?)",
            sku, 5);

        Integer before = jdbc.queryForObject(
            "select available from inventory where sku = ?",
            Integer.class, sku);
        assertThat(before).isEqualTo(5);

        // When: send request through Spring MVC to service and PostgreSQL.
        String body = """
            {"requestKey":"%s","sku":"%s","quantity":2}
            """.formatted(requestKey, sku);
        MvcResult response = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("PENDING_PAYMENT"))
            .andReturn();

        String orderId = json.readTree(response.getResponse()
            .getContentAsString()).path("orderId").asText();

        // Then: real data persisted, verified by this test's own key.
        Integer count = jdbc.queryForObject(
            "select count(*) from orders where request_key = ?",
            Integer.class, requestKey);
        assertThat(count).isEqualTo(1);

        Map<String, Object> saved = jdbc.queryForMap(
            "select cast(id as varchar) as order_id, sku, quantity, status " +
                "from orders where request_key = ?", requestKey);
        assertThat(saved.get("order_id")).isEqualTo(orderId);
        assertThat(saved.get("sku")).isEqualTo(sku);
        assertThat(((Number) saved.get("quantity")).intValue()).isEqualTo(2);
        assertThat(saved.get("status")).isEqualTo("PENDING_PAYMENT");

        Integer stock = jdbc.queryForObject(
            "select available from inventory where sku = ?",
            Integer.class, sku);
        assertThat(stock).isEqualTo(3);

        Integer events = jdbc.queryForObject(
            "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
            Integer.class, orderId);
        assertThat(events).isEqualTo(1);

        String payload = jdbc.queryForObject(
            "select cast(payload as text) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
            String.class, orderId);
        JsonNode event = json.readTree(payload);
        assertThat(event.path("orderId").asText()).isEqualTo(orderId);
    }
}
```

**Scope of evidence:** This test runs `MockMvc` (no HTTP socket opened), the Spring context, service, queries, and transactions against **real PostgreSQL**. It proves the order, inventory, and outbox rows appear after the request completes, assuming the service does not hold an uncommitted transaction outside the request. It **does not yet verify Kafka**: add a separate integration test when the target is producer/broker/consumer.

**Notes on data and transactions:** Do not put `@Transactional` on the illustrative test if the goal is to observe real commits. The test creates unique SKUs and request keys; in a large suite, clean up only the data owned by the test after execution or use a separate database/schema per test group. If an asynchronous outbox publisher reads and deletes rows immediately upon publishing, set an appropriate observation criterion (such as an outbox status preserving history, or disabling the publisher in API–database scoped tests). Do not assert on a row that another job might delete before the assertion runs.

### 8.1. Adding Error Cases at the Same Boundary

For SD-02, a similar test can seed `inventory.available=1`, send `quantity=2`, assert `409`, and then query:

```java
// Abbreviated code inside the test class, using a dedicated requestKey/sku.
Integer orderRows = jdbc.queryForObject(
    "select count(*) from orders where request_key = ?",
    Integer.class, requestKey);
Integer remaining = jdbc.queryForObject(
    "select available from inventory where sku = ?",
    Integer.class, sku);
assertThat(orderRows).isZero();
assertThat(remaining).isEqualTo(1);
```

To prove no outbox event was created in an error case, you need a **suitable correlation field** in the outbox event/row or a query key linked to `requestKey`. Do not simply count total outbox rows in a shared database. If no observable correlation key exists, that is a testability design limitation to address explicitly rather than writing weak assertions.

### 8.2. When an External HTTP Dependency Exists

Suppose `OrderService` calls an `Inventory Gateway` over HTTP instead of reading the `inventory` table. A test fixture can declare a response built by WireMock:

```java
// Illustrative snippet, assuming WireMockServer is initialized and
// InventoryClient's base URL is configured to point to the test server.
wireMock.stubFor(get(urlEqualTo("/stock/BOOK-123"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"available\":5}")));

// After POST /orders: besides the response and database, verify the real
// client sent the exact URL to the HTTP stub.
wireMock.verify(1, getRequestedFor(urlEqualTo("/stock/BOOK-123")));
```

This is an **illustrative snippet**, not a complete test; WireMock requires proper lifecycle and dynamic property configuration. To thoroughly test retries/timeouts, define Given states for `503`, `429`, latency, or malformed schema responses, and specify both the application's HTTP status and that **no order is created** when the dependency fails. Stubs verify how the **client** handles the protocol; a separate contract test or provider test verifies compatibility with the real service.

### 8.3. When Kafka and Asynchronous Processing Exist

To verify SD-08/SD-09, use a real Testcontainers broker, dedicated consumer group and offset for the test, and publish/subscribe with `eventId` or `requestKey` for filtering. Example oracle for event receipt:

```java
// Pseudocode: pollMatchingEvent is a project helper, not a built-in
// Kafka/Awaitility API. Register the consumer before publishing.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var event = pollMatchingEvent(requestKey);
    assertThat(event).isNotNull();
    assertThat(event.type()).isEqualTo("OrderCreated");
    assertThat(event.orderId()).isEqualTo(orderId);
});
```

Do not use `Thread.sleep(5000)` and conclude the message arrived; CI and the broker can process with varying latency. The polling helper must preserve offsets and not silently drop messages that need to be read. If the test requires consumer processing, after reading the message you must also verify the result in the payment database/API or a business-meaningful side effect indicator.

## 9. Isolating Data for Reliable Observations

Good assertions can still report false results when fixtures are not independent. For integration testing, clarify:

| Risk | Control Mechanism |
|---|---|
| Data from other tests inflates `count(*)` | Use unique `requestKey`, `sku`, `eventId`; query by owned keys |
| Re-running tests hits unique constraints | Seed fresh IDs each run or use an isolated database/schema |
| One test wipes out data of a parallel test | Clean up by owned keys; do not `TRUNCATE` shared tables when running in parallel |
| Asserting before transaction commits | Wait for the request to complete; observe from an independent transaction as appropriate |
| `@Transactional` test rollback hides commit errors | Design real-commit tests for persistence/after-commit scenarios |
| Consumer reads messages from previous tests | Controlled consumer group/offset and correlation ID |
| Retries or async make tests flaky | Condition-based waiting, finite timeouts, diagnostics with correlation ID |
| Date/time-dependent data | Inject `Clock`, specify explicit timezone, and test expiry at a fixed point |
| H2 SQL differs from PostgreSQL | Use Testcontainers with the same database type as production when dialect/constraints/locking matter |

Do not treat the number of passing tests on a single machine as sufficient proof. A good integration test must be reproducible in CI: versioned container images, migrations applied, out-of-scope dependencies controlled, owned data, and each failure pinpointing **which behavior failed**.

## 10. Traceability from Requirements to Assertions

A short traceability table helps spot requirements lacking evidence:

| Requirement ID | Scenario | Observation Point | Minimum Assertion |
|---|---|---|---|
| R-01: create valid order | SD-01 | API + PostgreSQL | `201`, correct order row, stock deducted accurately |
| R-02: reject insufficient stock | SD-02 | API + PostgreSQL | `409`, 0 new rows, stock unchanged |
| R-03: no duplicates on retry | SD-04/SD-05 | API + PostgreSQL | Same `orderId` on valid retry; same key with different payload rejected |
| R-04: atomic transaction | SD-07 | PostgreSQL | No partial commit of order/outbox on error |
| R-05: guarantee event publish intent | SD-01 | PostgreSQL outbox | Committed event row has correct `aggregate_id` and payload |
| R-06: deliver event successfully | SD-08 | Kafka consumer test | Read expected event within bounded timeout |
| R-07: handle duplicates safely | SD-09 | Payment database | One payment effect for the same `eventId` |

**Scenario completion criteria** are not “a test was written,” but rather: input conditions can be reconstructed, the action is specified, expected values derive from requirements and independent data, observation points lie within boundaries, and reliable PASS/FAIL evidence exists. Cases that cannot be observed (e.g., lacking `eventId`) must be documented as test gaps or observability improvement needs.

## 11. Practice Exercise

**Prompt:** A service accepts `POST /payments` with `paymentKey`, `orderId`, and `amount`. After verifying the order exists via the HTTP Order API, the service persists the payment in PostgreSQL and emits `PaymentRequested`. When the Order API returns `404` or times out, the service must not create a payment. When receiving the same `paymentKey` again, it must not create a second payment.

Design at least four scenarios for: (a) valid order; (b) nonexistent order; (c) timeout from Order API; (d) resending the same key. For each scenario, document `Given`, `When`, `Then(+)`, `Then(-)`, observation points, and required fixtures.

### Reference Answer

| Case | Given | When | Required Observable Outcomes |
|---|---|---|---|
| P-01 | Order stub returns `200` with valid order, no payment key K yet | POST payment K | API returns success per contract; 1 payment row with exact amount; outbox event linked to `paymentId` is committed |
| P-02 | Order stub returns `404`, no payment key K yet | POST payment K | API returns agreed business error code; no new payment row/outbox |
| P-03 | Order stub times out at configured limit | POST payment K | API returns appropriate error/fallback within finite timeout; payment not persisted; retries bounded per configuration |
| P-04 | Payment for K already exists with identical payload | Resend POST with K | Returns same `paymentId`; total payments for K remains 1; no new creation effect |

**Advanced question:** If the payment is committed but the publisher dies before sending `PaymentRequested`, where do you place assertions? Separate two goals: (1) there is a **committed outbox row** alongside the payment (atomic in the database), and (2) when the publisher recovers, the **broker receives the event**. A test that merely calls `KafkaTemplate.send()` and runs `verify()` on a mock proves neither.

### Self-Assessment Checklist

- [ ] Concrete input values and Given state are specified, not just “system is ready.”
- [ ] Real components inside the integration boundary and stubbed/mocked parts are identified.
- [ ] Then includes observable business outcomes, both what must exist and what must not happen.
- [ ] Assertions check post-commit state when the requirement specifies durable persistence.
- [ ] For messaging/async, the exact milestone (outbox, broker, or consumer) and corresponding timeout are specified.
- [ ] Fixtures, identifying keys, and data cleanup ensure tests are independent and safe in CI.
- [ ] Key cases for success, invalid data, boundaries, dependency failures, and retries are mapped to scenarios.
- [ ] A traceability table linking requirement → scenario → oracle → assertion exists for maintainability.

## 12. Summary

Designing an integration test scenario is the process of turning an **interaction requirement** into **an experiment with initial conditions, an action, and measurable outcomes**. Start from business invariants, construct controlled data, pick the right boundaries and oracles, and observe both immediate outputs and durable state plus asynchronous effects. By clearly separating “called,” “committed,” “published,” and “processed,” your test suite will catch the right classes of bugs across APIs, services, databases, messaging, and external systems, while remaining stable in CI.
