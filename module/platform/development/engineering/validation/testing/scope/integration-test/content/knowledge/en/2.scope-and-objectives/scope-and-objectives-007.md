# Defining Behavioral Pass Criteria Instead of Only Checking Connectivity

> **Chapter:** Scope and Objectives  
> **Module scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, data isolation, and stable CI operations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why HTTP `200`, a successful database connection, or a broker `ACK` is **not sufficient** to prove a business operation executed properly.
2. Convert a business requirement into concrete pass criteria using the **Given – When – Then** model, verifiable through observable outcomes.
3. Define **integration boundaries**, inputs, precondition data, end states, side effects, defects to catch, and test time limits.
4. Design assertions for APIs, services, PostgreSQL, messaging, and external HTTP dependencies; distinguish recorded results from truly committed or asynchronously processed outcomes.
5. Produce criteria and tests that remain stable when run standalone, in parallel, and in CI.

## 2. How Does "Connected" Differ from "Correct Behavior"?

Consider an ordering system consisting of `OrderController` → `OrderService` → PostgreSQL, while emitting `OrderCreated` over a broker for a payment service to process. Some tests only check:

```java
assertThat(dataSource.getConnection().isValid(2)).isTrue();
assertThat(mockMvc.perform(get("/health")).andReturn()
    .getResponse().getStatus()).isEqualTo(200);
```

Those two assertions have value as narrow **reachability/liveness checks**. They cannot answer whether a user successfully placed an order, quantities and totals were saved accurately, the transaction committed, data was duplicated, or downstream processed the event.

Similarly, the following observations are merely **intermediate signals**:

| Signal | What does it prove? | What does it NOT yet prove? |
|---|---|---|
| HTTP `201 Created` | Endpoint returned the expected status code | Whether the record, order lines, and state were saved properly |
| `repository.save()` was called | Code invoked the repository method | Whether SQL ran cleanly, constraints applied, or the transaction committed |
| PostgreSQL accepts a connection | Database is reachable at test time | Whether queries, schema, migrations, keys, and data rules are right |
| Producer receives ACK from Kafka | Broker acknowledged the produce call per ack settings | Whether consumers received, parsed, and processed it properly |
| Mock HTTP dependency returns `200` | Client received a simulated response | Whether the client interpreted data, retried/fell back right, or matches the real provider |
| Message received by consumer | One message delivery occurred | Whether downstream DB side effects succeeded and are safe on redelivery |

**Core principle:** pass criteria must describe **observable behavior at a business-meaningful boundary**, not stop at signals like "connected," "invoked," "threw no exception," or "returned a success status."

```mermaid
flowchart LR
    A[Request accepted] --> B[Service executes rules]
    B --> C[(Data committed)]
    C --> D[(Outbox / broker)]
    D --> E[Consumer processes]
    E --> F[Observable business state]
```

Not every test has to reach the final node. What matters is **stating explicitly which node is being verified**, then writing assertions for that node. If you only test API + database, do not claim you verified event delivery to the consumer.

## 3. Structure of Verifiable Pass Criteria

A strong criterion typically answers seven questions:

| Component | Question to answer | Example |
|---|---|---|
| **Preconditions** (`Given`) | What data and dependencies are ready? | SKU `BOOK-1` has 5 in stock, valid customer, PostgreSQL and app ready |
| **Stimulus** (`When`) | What action triggers the behavior? | Send `POST /orders` with SKU `BOOK-1`, `quantity=2`, new request key |
| **Direct output** | What does the API or method return? | HTTP `201`, response contains `orderId`, `status=CREATED` |
| **Durable state** | What result sits in the database/transaction? | Exactly one order and one matching line item committed; quantity is `2` |
| **Side effects** | Which messages, HTTP calls, audits, or downstream behaviors must match? | One logical `OrderCreated` event for `orderId`; content matches persisted record |
| **Invariants / prohibited outcomes** | What must never happen? | No duplicate order when resending same key; no order on invalid input |
| **Timing and scope** | Within what window and on which components? | Check database after request finishes; wait up to 10 seconds for event in broker integration test |

You can write this in **Given – When – Then** form:

```gherkin
Scenario: Valid order creation persists one order and emits event
  Given product "BOOK-1" exists with stock 5
    And no order exists with request key "req-123"
  When client sends POST /orders with "BOOK-1", quantity 2
    And header Idempotency-Key is "req-123"
  Then API returns 201 and body contains orderId, status "CREATED"
    And PostgreSQL contains exactly one order with request key "req-123"
    And order has one line item "BOOK-1", quantity 2
    And logical event "OrderCreated" with the same orderId
      is observed within the allowed time limit
```

In real tests, the request key must be **unique per run**; `req-123` is only a placeholder in the spec. Agree upfront whether "emitting an event" means durable outbox persistence, publication to the broker, or successful consumer processing; those three milestones are three distinct outcomes.

### Write criteria strict enough without coupling to implementation details

**Weak:** "Service calls `orderRepository.save()` once."  
**Better:** "After a valid request, querying PostgreSQL from a separate transaction sees exactly one order containing the request key and matching line items."

**Weak:** "Kafka producer reports no errors."  
**Better:** "The test consumer reads `OrderCreated` for that exact `orderId` from the configured topic; the payload contains `eventId`, `orderId`, `eventVersion`, and required values."

**Weak:** "No exception when inventory API returns `503`."  
**Better:** "When inventory returns `503`, the API returns the agreed contract error response, commits no new order, and writes no order-creation event."

Avoid tying criteria to private method call counts, specific SQL strings, or log lines unless that behavior is part of the product contract. Inspect internal details only when they carry standalone significance (e.g., retry limits to avoid spamming a billable API).

## 4. From Business Goals to a Scenario Matrix

### 4.1. Running example: idempotent order creation

Suppose the system specifies:

- Clients send `POST /orders` with `Idempotency-Key`; each key maps to one specific order-creation request and payload.
- API returns `201` when creating a new order, body containing `orderId` and status `CREATED`.
- PostgreSQL stores orders and line items; a unique constraint protects the request key.
- `OrderCreated` is published via the broker after data is durably stored, carrying info for downstream identification/deduplication. A **transactional outbox** can be used if state drift between DB and broker must be prevented.
- When called again with the same key and same payload, the system returns the existing order info without creating another order or new business effect. Same key with a different payload returns `409` under this example's convention.

The HTTP codes and idempotency strategy below are **assumed contracts of the illustrative system**, not mandatory rules for every API. Teams must confirm expectations with product before writing tests.

| ID | Given / When | Behavioral pass criteria | Boundary verified |
|---|---|---|---|
| AC-01 | Product in stock; valid POST with new key | `201`; valid `orderId`; exactly one order row and line item row, consistent fields | API → service → PostgreSQL |
| AC-02 | Request has `quantity=0` | `400` with matching error code; no new order or outbox event | API → validation → PostgreSQL |
| AC-03 | Resend same key and same payload | Same `orderId` returned; no second row or business effect | API → service → PostgreSQL |
| AC-04 | Resend old key with different payload | `409`; original order data untouched | API → service → PostgreSQL |
| AC-05 | Two requests with same key arrive concurrently | At most one order can commit, both responses honor idempotency contract; never two orders | API → service → real PostgreSQL under contention |
| AC-06 | Order persisted successfully | Logical `OrderCreated` event exists for matching `orderId`; test consumer can parse it | Outbox/producer → broker → test consumer |
| AC-07 | Consumer redelivers same `eventId` | Downstream side effect applies only once in business terms | Consumer → downstream database |
| AC-08 | Inventory HTTP returns `503` or times out | Agreed error code/fallback returned; no order created without stock confirmation | HTTP client → HTTP stub + service → PostgreSQL |
| AC-09 | Order-save transaction fails | No partially created order, no committed outbox event for the failed order | Service → PostgreSQL transaction |

Some requirements should be split across tests: AC-01 does not need to wait on Kafka; AC-06 tests the broker; AC-07 tests consumer idempotency. Splitting helps CI failures point straight to the broken area and saves infrastructure startup time for tests not needing a broker.

### 4.2. Rules for success, failure, and boundary cases

Do not write only happy paths. For each critical behavior, include at least:

1. **Success:** valid input produces the right output and side effects.
2. **Rejection:** invalid input leaves data untouched and causes no unintended messages.
3. **Dependency failure:** unavailable database, broker, or HTTP dependency triggers designed handling; never claim false success.
4. **Replay / contention:** retries, duplicate messages, and concurrent requests do not break unique constraints or business invariants.
5. **Time boundaries:** synchronous tasks checked immediately upon completion; asynchronous tasks use measurable timeouts and correlation-key matching.

## 5. Choosing the Right Observation Points

```mermaid
flowchart TD
    A[Criterion to prove] --> B{Where does the outcome live?}
    B -->|Immediate response| C[Assert HTTP status, body, headers]
    B -->|Durable state| D[Query real database post-transaction]
    B -->|Emitted message| E[Read broker via test consumer]
    B -->|HTTP client behavior| F[HTTP stub + assert request/response]
    B -->|Consumer processing| G[Assert downstream data / side effect]
    C --> H[Cross-check same requestId/orderId]
    D --> H
    E --> H
    F --> H
    G --> H
```

### 5.1. API: check the meaning of the response

For HTTP, typically assert **status code**, **body structure**, **business values**, and when in contract, **`Location` header**, `Retry-After`, or machine-readable error codes. `status().isCreated()` is a necessary condition for a creation API, yet rarely sufficient.

Avoid assertions checking only that a JSON string contains the word `CREATED`: check the exact path `$.status`, `$.orderId` format, and consistency between those values and persisted data.

### 5.2. Database and transactions: check committed state

When persistence is the target, use the same database type as production if behavior depends on engine, SQL dialect, locks, constraints, or transaction isolation. Assertions should query by **test-owned keys**, checking both **present** and **absent** data:

```sql
-- Using a test-specific external_id
select count(*)
from orders
where external_id = :externalId;

select status, currency, total_amount
from orders
where external_id = :externalId;
```

If line-item integrity is in scope, check `order_items` and matching totals; if proving rollback, verify **no** committed row/outbox event exists. Avoid asserting "`save` was called" and concluding the transaction succeeded: calling `save` does not mean flushed or committed.

**Spring TestContext note:** A test annotated with `@Transactional` may automatically roll back operations inside a test-managed transaction, making it look as if data never had to survive a real commit. For tests meant to prove a real commit, pick explicit transaction boundaries, avoid wrapping the entire test in default rollback, or observe state from an independent transaction. Requests sent over a real HTTP server, handled on another thread, or published events do not automatically roll back with the test transaction.

### 5.3. Messaging: verify business consequences, not just ACK

Message criteria must specify **which milestone is guaranteed**:

1. **Outbox committed:** event row sits in the same transaction as the order; evidence of durable intent to publish.
2. **Broker received event:** test consumer reads matching topic/key/payload and correlation ID within the stated deadline.
3. **Consumer processed:** downstream business state is accurate, even on broker redelivery or handler retry.

An at-least-once system can deliver the same event multiple times. Therefore, "exactly one business effect" is usually more realistic than claiming "the broker delivers only one message" unless the architecture guarantees exactly-once. Use `eventId`, idempotency keys, and duplicate-handling tests aligned with the design.

### 5.4. HTTP dependencies: test controlled client behavior

If a service calls an inventory API, use an HTTP stub (e.g., WireMock) to verify outbound requests and how the app handles `200`, `404`, `429`, `503`, timeouts, or malformed bodies. Clear criterion example: "When inventory returns consecutive `503`s, `OrderService` writes no order; the API returns `503` with code `INVENTORY_UNAVAILABLE` within the configured time limit; retry count stays within configuration."

Stub tests prove client logic against canned responses; to confirm real provider compatibility, add a **contract test** or a dedicated integration test against the provider in a controlled environment.

## 6. Implementing Criteria with JUnit, Spring TestContext, and Testcontainers

### 6.1. Assumed conditions for the example

The illustrative Spring Boot application provides:

- `POST /orders` accepting `{ "externalId": "...", "amount": 120000, "currency": "VND" }`, returning `201` and `{ "orderId": "...", "status": "CREATED" }` when valid.
- PostgreSQL has table `orders(id, external_id, amount, currency, status)` with migrations running under the test profile. `external_id` has a unique constraint.
- Amount is in the application's smallest unit; this example uses integers for VND. Real pricing rules require separate verification if totals are calculated from items/tax.
- Systems outside the persistence test boundary (if any) are intentionally mocked or disabled; never let live networks cause random failures.

The example below illustrates **AC-01** using `MockMvc` and real PostgreSQL. It requires Spring Boot Test, Spring JDBC, Testcontainers PostgreSQL/JUnit Jupiter, Spring Boot Testcontainers, and a Docker-capable environment. `@ServiceConnection` requires a supporting Spring Boot version (Spring Boot 3.1+).

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderBehaviorIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void creatingOrderPersistsOneCorrectOrder() throws Exception {
        String externalId = "it-" + UUID.randomUUID();
        String requestBody = """
            {"externalId":"%s","amount":120000,"currency":"VND"}
            """.formatted(externalId);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("CREATED"));

        Integer count = jdbc.queryForObject(
            "select count(*) from orders where external_id = ?",
            Integer.class, externalId);
        assertThat(count).isEqualTo(1);

        Map<String, Object> order = jdbc.queryForMap(
            "select status, amount, currency from orders " +
                "where external_id = ?", externalId);

        assertThat(order.get("status")).isEqualTo("CREATED");
        assertThat(((Number) order.get("amount")).longValue())
            .isEqualTo(120000L);
        assertThat(order.get("currency")).isEqualTo("VND");
    }
}
```

This test verifies **HTTP mapping + application logic + JDBC/JPA + PostgreSQL** inside the Spring application. `MockMvc` does not open a real HTTP socket; if the target includes network ports/serialization over a real server, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client. Nor does the test prove the Kafka consumer receives events: that criterion needs its own broker test.

When adapting to a real project, match column names, request/response payloads, and fixtures to your existing schema. The sample assumes migrations create `orders` as described; it cannot run standalone without the corresponding application.

### 6.2. Criteria for rejected cases

Suppose `amount=0` is rejected by a business rule. Criteria must cover both **returned error** and **no side effects**:

```java
@Test
void invalidAmountDoesNotPersistOrder() throws Exception {
    String externalId = "it-" + UUID.randomUUID();
    String body = """
        {"externalId":"%s","amount":0,"currency":"VND"}
        """.formatted(externalId);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());

    Integer rows = jdbc.queryForObject(
        "select count(*) from orders where external_id = ?",
        Integer.class, externalId);
    assertThat(rows).isZero();
}
```

The snippet above is an **additional method inside `OrderBehaviorIT`**, sharing fields `mvc` and `jdbc` from the previous example. If the system uses an outbox, add an assertion that no outbox event exists for `externalId`; if the system permits `0` amount, pick a genuinely invalid input per business rules.

### 6.3. Criteria for asynchronous operations

Suppose a publisher pushes events from the outbox to Kafka. After the request, a broker test should use a separate consumer and wait for an event with the matching correlation key within a **finite timeout**:

```java
// Structured pseudocode: uses a test Kafka consumer subscribed before publishing.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var records = pollEventsFor(externalId);
    assertThat(records)
        .anySatisfy(event -> {
            assertThat(event.type()).isEqualTo("OrderCreated");
            assertThat(event.externalId()).isEqualTo(externalId);
        });
});
```

`pollEventsFor` is an illustrative helper, **not an Awaitility/Kafka API**. To run it, you need Kafka Testcontainers, a test topic, an isolated consumer group/offset, matching serializers/deserializers, and a poll helper that does not discard observed messages between attempts. Never use `Thread.sleep(5000)` as the criterion for "message sent," because processing speed and CI load fluctuate.

If the requirement is "the consumer finished its job," reading the message off the broker is insufficient: the test must observe downstream state or side effects at the consumer. With multiple messages on the broker, always filter by `eventId`/`orderId`/`externalId` instead of assuming the first message belongs to your test.

## 7. Fixtures, Transactions, and Data Isolation Are Part of Pass Criteria

A test that passes locally only thanks to leftover data or execution order is not a reliable integration test. Technical criteria should cover:

| Area | Test design rule | PASS indicator |
|---|---|---|
| Fixtures | Test creates minimal data for its exact scenario; test owns its products, customers, or stock | Independent of pre-existing DB records from prior tests |
| Data keys | Each test uses unique request keys/IDs | Re-running repeatedly never hits old data |
| Transactions | Clearly define commit/rollback and observation timing | Assertions from another transaction see committed data, or see nothing on rollback |
| Cleanup | Delete test-owned data, use isolated schemas/containers, or roll back when scope permits | Parallel runs never delete another test's data |
| Time | Fixed clock for date/time logic, finite timeouts for async | Independent of time zone, wall-clock time, or arbitrary `sleep` |
| Dependencies | Pinned PostgreSQL/broker versions; out-of-scope HTTP stubbed | Reproducible results in CI and locally |
| Order independence | Never rely on auto-increment ID order or expect other tests to seed data | Passes both standalone and as part of the full suite |

**Choose cleanup mechanism by boundary:**

- For unit tests or repository tests running inside the same test-managed transaction, rollback can fit well.
- For HTTP tests running through a separate server, message handlers, async handlers, or whenever proving commit, test-thread rollback does not guarantee cleaning up all side effects. Prefer isolated namespaces/schemas/containers or cleanup targeting test-owned records.
- If a database container is shared across tests to cut cost, avoid reckless `TRUNCATE` during parallel runs. A unique identifier enables scoped checks and cleanup.

If the test also verifies Kafka events, clean topics/groups or use distinguishing keys; cleaning the database alone does not stop stale messages from affecting later tests.

## 8. Defining "Pass" for CI

"Green tests" should mean the system met stated criteria **under reproducible infrastructure conditions**. A practical checklist:

- [ ] Each test is named after behavior (`createsOrderAndPersistsIt`) and linked to at least one AC.
- [ ] Assertions examine both the response and relevant business state; on error, assert no side effects occurred.
- [ ] Tests declare real boundaries: real PostgreSQL, real broker, or HTTP stub; never label a test "broker integration" when mocking `KafkaTemplate`.
- [ ] Migrations/schemas and dependencies are prepared in the test environment; container images use pinned versions.
- [ ] Fixtures are explicitly created or seeded; test data is isolated, independent of order/re-runs.
- [ ] Async operations have wait conditions, timeouts, and correlation IDs; avoid fixed `sleep`s.
- [ ] Failure logs expose request keys/order IDs, helpful SQL/exceptions, and container/broker info without leaking sensitive data.
- [ ] Tests pass both standalone and in the appropriate suite/CI; infrastructure failures (container startup failure) are separated from business assertion failures.

### Example definition of done for a pull request

A change to the order-creation endpoint can be considered ready when: unit tests verify relevant calculation/validation rules; integration tests **AC-01 through AC-05** verify responses and PostgreSQL state; broker or outbox tests **AC-06** verify the event milestone promised by the architecture; contract tests verify event schemas used downstream; and required CI tests all PASS. Exact test counts depend on risk and change scope, with no fixed percentage applying to every system.

## 9. Common Mistakes When Writing Criteria

| Loose phrasing | Problem | Fix |
|---|---|---|
| "Ensure the API works." | No measurable input or output | "Valid POST returns `201`, `orderId`, and one row with matching key" |
| "Can connect to database." | Can pass even with broken SQL/migrations | Run real queries and assert post-transaction state |
| "Sent to Kafka successfully." | Unclear whether ACK, broker receipt, or consumer processing | Specify publish, consume, or side-effect milestone to verify |
| "Data is always accurate." | No concrete invariants stated | Specify quantities, amounts, statuses, unique keys, and transaction constraints |
| "Event must arrive immediately." | No measurable time limit; async depends on load | Use an agreed finite timeout and specific event condition |
| "Works 100% on my machine." | Not reproducible, relies on personal environment | Use fixtures, versioned containers, and isolated data in CI |
| "Nothing changes on failure." | Unclear scope and effect types | Name which rows, outbox entries, messages, and states must remain unchanged |

## 10. Practice: Writing Your Own Pass Criteria

**Context:** `Payment Service` consumes `OrderCreated`. Upon receiving a valid event, it creates a payment in status `PENDING`. The broker may redeliver the same event.

**Exercise:** Write three Given – When – Then scenarios for (a) receiving a valid event for the first time, (b) receiving the same `eventId` again, (c) an event missing `orderId`. Each scenario must specify: test data source, observation conditions, database outcome, wait limit if any, and system state on error.

**Suggested answer:**

| Scenario | Verifiable criteria |
|---|---|
| First valid event | Within the wait limit, the payments database contains one payment referencing `orderId` in status `PENDING`; a processed `eventId` tracking record exists per design |
| Redelivered `eventId` | Only one business effect occurs for the payment; no extra payment created even if consumer runs multiple times; ack/retry per policy |
| Event missing `orderId` | No payment created; message rejected/routed to dead-letter or handled per agreed error policy; observable trace left without wedging the consumer indefinitely |

**Self-assessment:** A criterion meets the bar when another reader immediately knows **what to prepare**, **what to execute**, **where to observe**, **which values must hold**, **what must not happen**, and **when PASS/FAIL is concluded**. If removing a connectivity assertion still leaves the test protecting the right business invariant, the criteria are focused where they belong.

## 11. Key Takeaway

Integration tests add value when they prove components **collaborate to produce the right business outcome**. An API returning a success code, a reachable database, or a broker accepting a message are merely intermediate steps. Start from expected behavior, break it down along reasonable observation boundaries, describe measurable states and side effects, and organize fixtures, transactions, and CI environments so every run carries the exact same meaning.
