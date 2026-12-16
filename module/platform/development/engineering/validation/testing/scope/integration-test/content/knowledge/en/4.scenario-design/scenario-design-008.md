# Defining Cross-Component Business Invariants

> **Chapter:** Scenario Design  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for CI stability.

## Learning Objectives

After this lesson, you will be able to:

1. Formulate a **business invariant** as a verifiable condition over the state of multiple components.
2. Distinguish invariants that must hold at **every committed state** from conditions that must hold **after an asynchronous system converges**.
3. Identify authoritative data sources, transaction boundaries, output evidence, and events that mutate invariants.
4. Translate invariants into integration test scenarios for success, rejection, duplicate requests, resource contention, retries, partial failures, and delayed processing.
5. Write valuable assertions using real HTTP, PostgreSQL via Testcontainers, real events/brokers, and deadline-bounded polling while avoiding fragile implementation-detail checks.

## 1. What Is a Business Invariant?

A **business invariant** is a rule about data state or relationships that the system must preserve at **explicitly defined observation points** during business processing. When a rule spans APIs, services, databases, queues, consumers, or external systems, we call it a **cross-component** invariant.

For example, in an ordering system:

- **Never oversell stock:** available inventory cannot be negative after a reservation transaction commits.
- **Never reserve twice for one unique command:** resending the same `idempotencyKey` with identical content must not create an extra order or reservation.
- **No confirmed order without a reservation:** if an order has status `RESERVED`, a matching reservation with the exact quantity must exist.
- **Never grant benefits twice on duplicate events:** a consumer receiving the same `eventId` again still grants the benefit only once.

An invariant requires far more information than “API returns HTTP 201.” HTTP 201 only shows the response at the API boundary; an integration test must also inspect persisted state or side effects on the other side of the boundary.

**Not every expectation is an invariant.** “Order creation requests typically complete under 500 ms” is a performance requirement; “every event will eventually be processed within 10 seconds” is a liveness/progress condition in the test environment. These can be tested too, yet must be distinguished from safety constraints to pick the right observation method.

## 2. Writing Invariants as Exact Conditions

A useful phrasing template:

> For every **business entity** and **state milestone**, if **preconditions** hold, then the **constraint** must hold across the chosen **data sources**, even under **retries, concurrency, or failures**.

Example:

> For every SKU with no restocking during the test window, after every committed reservation or sale confirmation transaction, `available + reserved + sold` must equal `initialTotal`, and all three quantities must be non-negative.

Formalized notation:

```text
For every SKU s, at committed state milestones:
  available(s) >= 0
  reserved(s)  >= 0
  sold(s)      >= 0
  available(s) + reserved(s) + sold(s) = initialTotal(s)

Assumptions: no inventory replenishment/cancellation during observation window;
             each unit of inventory belongs to strictly one of the three buckets.
```

That formula is **valid only if the inventory model genuinely uses those three buckets**. If the project manages stock via a ledger, snapshots, warehouse units, or backorders, express the invariant according to that model. Tests must not impose a formula outside the business contract.

### Distinguishing Three Rule Types

| Type | Example | When to Check? | How to Check |
| --- | --- | --- | --- |
| **Safety invariant**: what must never happen | `available >= 0`, no double entitlement grant for one transaction | After every commit point, including errors/retries/concurrency | Read authoritative source state and verify constraints |
| **Consistency relation at transaction boundary** | `RESERVED` order must have a reservation and outbox record in the same transaction | Immediately after service/DB commit | SQL on real DB checking related tables |
| **Convergence / eventual consistency condition** | Consumer read model eventually reflects the emitted `orderVersion` | After message processing, within designed deadline | Poll by correlation ID/version; verify target system |

Never call “immediately after HTTP 201, every consumer sees the order” an invariant if the architecture uses asynchronous messaging. Temporary out-of-sync states can be **valid**; stale or wrong state after processing completes or after the committed deadline is the violation to investigate.

## 3. Mapping a Business Flow Across Multiple Components

Suppose a simple sales system has:

1. `Order API` receives an order request carrying `idempotencyKey`.
2. `OrderService` coordinates stock reservation through `InventoryService`.
3. PostgreSQL persists `orders`, `reservations`, `inventory`, and `outbox_events`. These writes share **one database transaction** in the primary example.
4. `Outbox relay` reads committed events and sends `OrderReserved` to Kafka.
5. `OrderProjectionConsumer` reads the event and updates `order_read_model` for queries.
6. `PaymentClient` may call an external payment service in a separate step; do not assume a shared ACID transaction with the provider.

```mermaid
flowchart LR
    Test["JUnit / REST client"] -->|"POST /orders"| API["Order API"]
    subgraph APP["Spring Boot Application"]
        API --> Order["OrderService"]
        Order --> Inventory["InventoryService"]
        Order --> Repo["OrderRepository"]
        Order --> Outbox["OutboxWriter"]
        Relay["Outbox relay"]
        Consumer["OrderProjectionConsumer"]
    end
    Inventory -->|"SQL"| DB[("PostgreSQL: inventory,<br/>reservations, orders, outbox")]
    Repo --> DB
    Outbox --> DB
    Relay -->|"read committed records"| DB
    Relay -->|"produce"| Kafka["Kafka Testcontainers"]
    Kafka -->|"consume"| Consumer
    Consumer -->|"update"| ReadModel[("Read model")]
    Order -.->|"separate payment step"| Payment["Payment HTTP client<br/>→ stub/sandbox"]
```

**Critical boundary:** if `InventoryService` lives in a separate microservice with its own database, writes no longer share a single PostgreSQL transaction automatically. Invariants must then be redesigned around reservation protocols, intermediate states, idempotency, and compensation. Service names do not determine atomicity; **real resource and transaction boundaries** do.

## 4. Identifying Invariants per State

### 4.1. Baseline Data of the Example

Assume entities carry these minimal fields:

| Source | Key Fields | Role |
| --- | --- | --- |
| `inventory` | `sku`, `initial_total`, `available`, `reserved`, `sold` | Authoritative source for stock counts |
| `orders` | `id`, `idempotency_key`, `sku`, `quantity`, `status` | Order status and duplicate-submission key |
| `reservations` | `order_id`, `sku`, `quantity` | Link between order and reserved stock |
| `outbox_events` | `event_id`, `order_id`, `event_type`, `aggregate_version` | Event emission intent committed with business data |
| `order_read_model` | `order_id`, `version`, `status` | Materialized/projection state maintained by consumer |
| Payment provider | `providerReference`, transaction status | External information requiring separate reconciliation rules |

This is an **assumed schema for explanation**, not a mandatory schema for every system.

### 4.2. Invariants to Track

| ID | Statement | Verification Place | Observation Point |
| --- | --- | --- | --- |
| **INV-01** | `available >= 0`, `reserved >= 0`, `sold >= 0` and sum remains constant without out-of-band stock adjustments | PostgreSQL `inventory` | After every commit |
| **INV-02** | One `idempotencyKey` with identical payload produces at most one business order, one reservation, and one corresponding event | `orders` + `reservations` + `outbox_events` | After request retry |
| **INV-03** | If order status is `RESERVED`, a reservation with matching `sku` and `quantity` exists; outbox record was created in the same commit | Transactional tables | After successful HTTP and commit |
| **INV-04** | For requests rejected due to insufficient stock, no successful reservation/order is created and stock stays unchanged | API + PostgreSQL | After rejection response |
| **INV-05** | Redelivering the same `eventId` never causes the consumer to apply the business side effect twice | Consumer + target read model/ledger | After retry processing |
| **INV-06** | Once event version `v` has succeeded, the read model never regresses to a lower version; it eventually reflects `v` or newer | Kafka + read model | After convergence, within deadline |

A “cross-component invariant” can be decomposed into **local guarantees** and **relationships across guarantees**. For instance, `INV-03` places an atomicity requirement on order/reservation/outbox in the same database. `INV-06` places an ordered-update requirement on the Kafka consumer and read model. Together, they build a reliable business journey.

### 4.3. Distinguishing “Always True” from “Eventually True”

Consider two timelines:

```text
T0: HTTP POST /orders starts
T1: DB transaction commits (order + reservation + outbox)
T2: HTTP 201 returned
T3: relay reads outbox and publishes to Kafka
T4: consumer commits effect to read model

INV-01, INV-02, INV-03: verify after T1.
INV-06: require only after T4, or eventually true within the
        test's convergence deadline measured from the committed event.
```

In practice, `T2` may happen before `T3`/`T4`. If the service crashes after `T1` and before sending the response, the client may not know the request succeeded and resend: hence `INV-02` is an essential business guarantee, not merely a technical optimization.

**Never promise “exactly-once delivery” merely because Kafka is used.** Brokers/consumers can redeliver under retry policies. The invariant needed is an **idempotent business effect**: e.g., an event increments benefits once, backed by a unique constraint on `eventId` or a `processed_events` table.

## 5. From Invariants to Integration Scenarios

### Step 1: Pick a Business Journey and External Outcome

Example:

> When a customer orders 2 units of a SKU with 3 units available, the API returns success; after commit, available stock is 1, reserved is 2, and there is exactly one order and one outbox event.

This scenario is observable from the API to the real database. Complementary scenarios verify from outbox through Kafka to projection.

### Step 2: List Variables That Challenge Rules

Typical variables:

- Input quantities: positive, zero, negative, exact match, exceeding stock.
- Resource states: in stock, out of stock, stock altered before commit.
- Business keys: first request, replay with same key/same payload, reusing key with different payload.
- Timing: concurrent requests, post-commit timeout, delayed relay, consumer reprocessing.
- Integration faults: database constraint violation, transaction rollback, temporarily unavailable broker, provider HTTP 5xx.

### Step 3: Identify Checkpoints and Sources of Truth

Do not stop at `verify(repository.save(...))`. If inventory relations live in PostgreSQL, read back committed data with real SQL or repositories. If the goal is events reaching Kafka, an outbox row is **not enough**: use a test consumer or downstream effect. If the goal is real payment, an HTTP stub verifies the app's request yet **does not prove** the provider approved it.

### Step 4: Design a Fault-Detecting Scenario Set

| Scenario | Trigger | Invariant to Hold | Key Assertions |
| --- | --- | --- | --- |
| **S1. Successful order** | Stock 3, order 2 | INV-01, INV-03 | `RESERVED` order, reservation 2, available 1, outbox 1 |
| **S2. Insufficient stock** | Stock 1, order 2 | INV-01, INV-04 | Rejected response, no reservation increase; total stock preserved |
| **S3. Request replay** | Two requests same key, same payload | INV-02 | One order/reservation/outbox, no second stock deduction |
| **S4. Duplicate key, different payload** | Same key, changed SKU/quantity | Idempotency contract unbroken | Rejected per agreed error code; old state unchanged |
| **S5. Concurrent contention** | Stock 1, two distinct keys order 1 each | INV-01 | At most one request succeeds; non-negative stock, no oversell |
| **S6. DB fails before commit** | Fault injected saving reservation or outbox | INV-03 | Transaction rolls back group writes; no orphaned `RESERVED` order |
| **S7. Relay publishes late** | Outbox committed, Kafka temporarily lacks message | INV-03, INV-06 | DB right immediately; projection converges after relay recovers |
| **S8. Consumer redelivery** | Replay same `eventId` | INV-05 | Side effect applied strictly once |
| **S9. Out-of-order events** | Version `v+1` arrives before `v` | INV-06 | Projection does not regress to older state |

Status codes and state names are **illustrative contracts**. In real projects, align them with your API/Domain rather than copying blindly.

## 6. Example Testing HTTP → Service → PostgreSQL with Spring Boot

To isolate scope, assume:

- `POST /orders` returns `201 Created` on new reservation success, and `200 OK` on identical replay of the same `idempotencyKey`.
- `InventoryService`, `OrderService`, repositories, and outbox writer share the same PostgreSQL transaction.
- Tables match section 4; `orders.idempotency_key` and `outbox_events.event_id` have appropriate unique constraints.
- Kafka relay is **disabled via an application test property** for transaction-focused scenarios; messaging gets its own test suite.
- Each test generates fresh `sku` and `idempotencyKey`, cleaning fixtures by owned keys on finish.

This example demonstrates **cross-table assertions after commit**. Adapt endpoints, DTOs, table/column names, properties, and migrations to your actual repository.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = "app.outbox-relay.enabled=false")
class OrderReservationInvariantIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void replaySameCommandDoesNotReserveStockTwice() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = UUID.randomUUID().toString();

        jdbc.update("""
                insert into inventory
                  (sku, initial_total, available, reserved, sold)
                values (?, ?, ?, ?, ?)
                """, sku, 3, 3, 0, 0);

        try {
            Map<String, Object> command = Map.of(
                    "sku", sku,
                    "quantity", 2,
                    "idempotencyKey", requestKey);

            // Two real HTTP requests going through Spring service and PostgreSQL.
            var created = http.postForEntity("/orders", command, Map.class);
            var replay = http.postForEntity("/orders", command, Map.class);

            assertThat(created.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(replay.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
            assertThat(created.getBody()).isNotNull();
            assertThat(replay.getBody()).isNotNull();
            assertThat(created.getBody().get("orderId"))
                    .isEqualTo(replay.getBody().get("orderId"));

            // INV-01: non-negative and conserves total stock of the SKU.
            Map<String, Object> stock = jdbc.queryForMap("""
                    select initial_total, available, reserved, sold
                    from inventory where sku = ?
                    """, sku);
            int initial = ((Number) stock.get("initial_total")).intValue();
            int available = ((Number) stock.get("available")).intValue();
            int reserved = ((Number) stock.get("reserved")).intValue();
            int sold = ((Number) stock.get("sold")).intValue();

            assertThat(available).isGreaterThanOrEqualTo(0);
            assertThat(reserved).isGreaterThanOrEqualTo(0);
            assertThat(sold).isGreaterThanOrEqualTo(0);
            assertThat(available + reserved + sold).isEqualTo(initial);
            assertThat(available).isEqualTo(1);
            assertThat(reserved).isEqualTo(2);

            // INV-02: replay creates no extra order, reservation, or outbox.
            Integer orderCount = jdbc.queryForObject("""
                    select count(*) from orders where idempotency_key = ?
                    """, Integer.class, requestKey);
            Integer reservationCount = jdbc.queryForObject("""
                    select count(*) from reservations r
                    join orders o on o.id = r.order_id
                    where o.idempotency_key = ?
                      and r.sku = ? and r.quantity = 2
                    """, Integer.class, requestKey, sku);
            Integer outboxCount = jdbc.queryForObject("""
                    select count(*) from outbox_events e
                    join orders o on o.id = e.order_id
                    where o.idempotency_key = ?
                      and e.event_type = 'OrderReserved'
                    """, Integer.class, requestKey);

            assertThat(orderCount).isEqualTo(1);
            assertThat(reservationCount).isEqualTo(1);
            assertThat(outboxCount).isEqualTo(1);
        } finally {
            // Fixture cleanup; production schemas may require different delete
            // order if extra foreign keys or downstream workers exist.
            jdbc.update("""
                    delete from outbox_events where order_id in
                    (select id from orders where sku = ?)
                    """, sku);
            jdbc.update("delete from reservations where sku = ?", sku);
            jdbc.update("delete from orders where sku = ?", sku);
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
```

**Key takeaways:**

- `@SpringBootTest(RANDOM_PORT)` boots an HTTP server; responses return from real request-handling threads. `@ServiceConnection` wires PostgreSQL container connection details into Spring Boot (3.1+).
- Querying multiple tables with `JdbcTemplate` observes **real database state**, unlike verifying a mock method call.
- Checking `created.orderId == replay.orderId` covers the return contract, while row counts and stock checks prove duplicate side effects were avoided.
- `@TestPropertySource` takes effect only if the app defines `app.outbox-relay.enabled` and uses it to disable the worker. That is an **assumed property name**; substitute your real config when applying.
- UUID-generated data avoids key collisions yet still needs cleanup. If async workers remain active, ensure they stopped or finished before deleting, or use an isolated schema/database.
- This test proves **outbox rows exist after commit**, not yet that messages were published/consumed on Kafka.

### Caution with `@Transactional` on HTTP Tests

When a test uses a random-port HTTP server, request transactions run on server threads. Putting `@Transactional` on the JUnit method will not roll back data committed by the server. Therefore, test-side cleanup or data reset mechanisms must be designed explicitly; never rely on default rollback. For synchronous same-thread repository tests in Spring TestContext, rollback semantics differ.

## 7. Verifying Under Concurrent Contention

An invariant like “never oversell stock” is often **only broken when two requests run simultaneously**. Sequential tests cannot catch `read → check → write` bugs lacking locks or conditional updates.

Designing scenario `S5`:

1. Seed a SKU with `available = 1`.
2. Generate two **different** `idempotencyKey` values, each ordering 1 unit.
3. Use a `CountDownLatch` or barrier so both workers start HTTP requests nearly simultaneously; repeat across multiple rounds with fresh fixtures if needed to raise contention likelihood.
4. Await both responses within a bounded timeout; verify **exactly one succeeds** and one is rejected per out-of-stock/contract rules.
5. Query the database after both requests finish: `available == 0`, total `reserved == 1`, exactly one successful order, no negative values or orphaned reservations.

Concurrent execution example (illustrative snippet inside a test with prepared `http`, `sku`, fixture, and cleanup):

```java
var start = new java.util.concurrent.CountDownLatch(1);
var executor = java.util.concurrent.Executors.newFixedThreadPool(2);
try {
    var requestA = executor.submit(() -> {
        start.await();
        return http.postForEntity("/orders",
                Map.of("sku", sku, "quantity", 1,
                       "idempotencyKey", UUID.randomUUID().toString()),
                Map.class);
    });
    var requestB = executor.submit(() -> {
        start.await();
        return http.postForEntity("/orders",
                Map.of("sku", sku, "quantity", 1,
                       "idempotencyKey", UUID.randomUUID().toString()),
                Map.class);
    });
    start.countDown();
    var a = requestA.get(10, java.util.concurrent.TimeUnit.SECONDS);
    var b = requestB.get(10, java.util.concurrent.TimeUnit.SECONDS);
    // Assert HTTP statuses per contract: one succeeds, one rejected.
    // Then query real DB to assert stock and single reservation.
} finally {
    executor.shutdownNow();
}
```

**Note:** This snippet is Java 17 compatible. If tests leave tasks running, design shutdown and worker termination waits in `finally` per project strategy. Even when two requests launch closely together, concurrency tests cannot guarantee reproducing every interleaving. Combine locking/optimistic locking or conditional SQL updates (e.g., `UPDATE ... WHERE available >= ?`), DB constraints, and dedicated load/concurrency tests for critical risks.

## 8. Verifying Invariants with Messaging and Eventual Consistency

The next scope of the example is:

```text
PostgreSQL transaction commit
    -> outbox relay reads event
    -> Kafka broker receives record
    -> consumer processes
    -> order_read_model reflects final state
```

To verify `INV-05`/`INV-06`, run a separate integration test with real PostgreSQL/Kafka (e.g., via Testcontainers), enabling the real relay and consumer or a targeted test consumer. For each event, use `eventId`, `aggregateId`, and `aggregateVersion` to distinguish:

- **Duplicate event received:** no repeated business side effects.
- **Delayed event arrives:** read model still converges within the allowed deadline.
- **Stale event after newer event:** version on the projection never regresses to an older value.
- **Relay fails then recovers:** outbox row is never lost; records eventually reach the broker upon recovery.

Convergence checks should poll state rather than using fixed sleeps:

```java
// In a test with relay, consumer, and orderId/eventVersion configured.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        Integer version = jdbc.queryForObject("""
                select version from order_read_model where order_id = ?
                """, Integer.class, orderId);
        assertThat(version).isGreaterThanOrEqualTo(eventVersion);
    });
```

This snippet uses Awaitility; supply matching imports, fixtures, and an existing projection row when querying. In real apps where the projection row might not yet exist, let the query return `Optional`/empty list and assert inside `untilAsserted` instead of obscuring the root cause when `queryForObject` finds no row.

### What Does “Process Once” Guarantee?

Messaging commonly involves **at-least-once delivery**. If the consumer processes `OrderReserved` twice, the app must make the event's effect **idempotent** (e.g., via a unique constraint on `processed_event_id` combined with the target update transaction). Tests should send the same `eventId` at least twice and verify actual ledger rows/reward points/entitlements increased only once.

Do not merely `verify(consumer.handle())` was called once: the broker is fully allowed to redeliver events and call the consumer multiple times while the system remains correct. **What must remain invariant is the business side effect**, not necessarily the handler invocation count.

## 9. When Invariants Span Multiple Databases or External Systems

Suppose an order becomes `CONFIRMED` only after an external payment provider genuinely approves it. The payment provider owns its own state, the order sits in an internal database, and Kafka transports events. No single PostgreSQL transaction spans all of them.

In asynchronous/Saga architectures, document valid intermediate states such as:

```text
PENDING_PAYMENT
    ├── provider approves --> PAYMENT_AUTHORIZED --> CONFIRMED
    ├── provider declines --> PAYMENT_REJECTED
    └── outcome uncertain --> PAYMENT_UNKNOWN --> retry/reconcile
```

Instead of writing a flawed invariant like “at all times `order.status` and `provider.status` must match,” formulate a conditional rule:

> A `CONFIRMED` order must have valid payment proof linked to its `orderId`; repeated payment requests must create at most one charge effect per contract; when provider status is unknown, the system must never assert payment succeeded.

To test this rule:

- Use **HTTP stubs** when checking how the payment client builds requests and handles timeouts, retries, and uncertain outcomes; specifically simulate cases where the provider succeeded yet the response was lost.
- Use **sandbox/contract verification** when confirming the real provider accepts request structure, idempotency keys, and returns expected statuses.
- Use a **real database** to verify order, payment attempt, and committed reconciliation/compensation states.
- Assert **synchronized values only at defined milestones**, never assuming distributed atomic commits across provider and database.

If failure happens after provider approval yet before the app saves the result, the system may temporarily rest in `PAYMENT_UNKNOWN`. Here the primary safety invariant is **never falsely confirm and never double-charge**, while the liveness condition is that reconciliation eventually reaches a consistent state per business rules.

## 10. Fixture, Transaction, and Data Isolation Strategies for Invariant Tests

Invariant tests often read multiple tables and span APIs and workers, so test setup needs clear conventions:

| Need | Recommended Design | Failure Mode if Omitted |
| --- | --- | --- |
| Per-test data | Unique `sku`, `requestKey`, `eventId`, `correlationId` | Replayed data from prior runs causes false passes/failures |
| DB constraints | Real migrations, production-like unique/foreign/check constraints | Tests pass even when orphaned or duplicate data persists |
| Post-commit observation | Call HTTP on real server, read DB after response or poll as needed | Observes uncommitted state or assumes rollback happened |
| Async flows | Dedicated event keys, properly isolated consumer groups/topics, explicit deadlines | Misread events, race conditions, flakiness |
| Cleanup | Foreign-key-ordered deletes, isolated truncate/schema, or per-test DB | Order-dependent tests, data leaks, parallel collisions |
| Fault injection | Inject errors at exact steps (commit, outbox relay, broker, HTTP client) | Error scenarios skip real path, miss bad rollbacks/retries |
| Contention | Barriers to launch near-simultaneous requests, bounded timeouts, track all responses | Misses race conditions or hangs CI |
| Observability | Log `requestKey`/`eventId`, HTTP status, changed rows, consumer offsets as needed | Cannot pinpoint which boundary broke the invariant |

In CI, distinguish **invariant failures** from **environment failures**: e.g., container failed to start, migrations unapplied, sandbox offline. Both must be reported, yet fixes differ completely. Never raise timeouts blindly to hide an undiagnosed convergence failure.

## 11. Common Pitfalls in Reasoning

| Mistake | Why Insufficient | Better Verification |
| --- | --- | --- |
| Checking only `HTTP 201` to conclude stock reserved | Server can return success while reservation fails to save or saves twice | Cross-check order, reservation, and inventory after commit |
| Checking only one order record | Stock may still be deducted twice or two events emitted | Verify *relationships* across data sources |
| Using mocked repository to test unique constraints | Mocks do not enforce SQL constraints | Real database with matching schema/migrations |
| Treating an outbox row as a delivered Kafka event | Relay may fail or publish may not succeed | Dedicated broker/consumer test, polling to delivery point |
| Demanding read model updates immediately after HTTP response | Eventual consistency allows valid delay | Specify deadline and processing completion milestone |
| Expecting every handler to be called strictly once | Retries legitimately re-invoke handlers | Assert idempotent business effects |
| Reusing the same keys across all tests | Data across runs collides | Unique IDs/correlation keys and cleanup |
| Treating payment provider mocks as proof of real transactions | Stubs only express the app's expectations | Contract verification or sandbox when needed |
| Stating an invariant without assumptions | Conservation formulas break under restocking/adjustments | Document time window, business scope, and data assumptions |
| Measuring concurrency with two sequential requests | Fails to trigger stock-update race paths | Launch near-simultaneously, re-read DB and verify constraints |

## 12. Practice Exercise: Loyalty Points Wallet After Payment

**Context:** Payment API emits `PaymentCaptured` to Kafka; `LoyaltyConsumer` reads the event and writes `points_ledger` in PostgreSQL. Customers earn 10 points per valid payment transaction, yet events can be re-emitted or redelivered.

**Task:** State two invariants and design integration scenarios.

**Sample solution:**

**Invariant A — no duplicate rewards:**

```text
For every valid paymentId:
  count(points_ledger where payment_id = paymentId
        and reason = 'PAYMENT_REWARD') <= 1

Once the event has been processed successfully:
  count(...) = 1
  sum(points for paymentId) = 10
```

**Invariant B — no rewards if ineligible:**

```text
For every rejected/canceled paymentId never validly captured:
  count(points_ledger where payment_id = paymentId
        and reason = 'PAYMENT_REWARD') = 0
```

**Test scenarios:**

1. Run real Kafka and PostgreSQL via Testcontainers; enable the real consumer.
2. Emit the same `PaymentCaptured` twice with one `eventId` and `paymentId`; wait for consumer completion within a deadline.
3. Query `points_ledger`; verify strictly one record and 10 points, even after reprocessing.
4. Emit `PaymentRejected` for a new `paymentId`; verify no reward points are added.
5. Emit two `PaymentCaptured` events with different `eventId` values yet the same `paymentId`. If business rules reward once per payment, the invariant must deduplicate **by paymentId**, not only `eventId`.
6. Clean up test data and reset consumer state per project isolation strategy.

**Follow-up question:** If an update event `v2` for the same `paymentId` arrives before `v1`, which invariant protects state? Answer: a versioning/ordering rule is needed to handle stale messages intentionally, preventing the projection from applying `v1` and regressing state already updated by `v2`.

## 13. Pre-Test Invariant Design Checklist

- [ ] Rules are formulated as statements with clear **entity, preconditions, observation point, and data source**.
- [ ] Model assumptions are documented (e.g., no restocking, shared DB transaction, unit granularity).
- [ ] Constraints required after commit are separated from async convergence conditions.
- [ ] Scenarios cover success, failure, replay, contention, and retries matching risk.
- [ ] Assertions check **cross-component relations and aggregated state**, not just method invocations.
- [ ] Where SQL/constraints matter, real DB and real migrations run.
- [ ] Where delivery must be proven, real broker/consumer or downstream side effects are observed.
- [ ] `idempotencyKey`, `eventId`, and `correlationId` are used for their exact roles without conflating keys.
- [ ] Async tests use deadline-bounded polling with observable termination conditions.
- [ ] Cleanup, transactions, write ordering, and parallel test isolation are defined.
- [ ] External tests use stubs/sandboxes at exact boundaries without claiming unproven guarantees.
- [ ] When an invariant fails, reports contain enough detail to find the step that broke the rule.

## Takeaway

Designing integration tests around **business invariants** verifies what the system truly exists to protect: never overselling stock, never creating duplicate side effects, never leaving transactional data unlinked, and eventually converging async state to the right outcome. Define **when** rules must hold, **which component** is the source of truth, and **what evidence** proves them. Then use JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, fixtures, and transactions to turn those rules into CI-reproducible scenarios.
