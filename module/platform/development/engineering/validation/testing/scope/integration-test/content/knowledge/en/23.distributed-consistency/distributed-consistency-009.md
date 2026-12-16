# Verifying Business Invariants Instead of Just Checking Individual Calls

## 1. Why Can an Invocation-Checking Test Pass Even When Business Logic Is Wrong?

Consider an order-placement system built with Spring Boot, PostgreSQL, Kafka, Redis, and an HTTP payment provider:

~~~text
POST /orders → OrderService
  → PostgreSQL: order + transactional outbox
  → Kafka: OrderRequested
  → InventoryService: reserve stock
  → PaymentService: collect payment
  → Kafka: PaymentSucceeded / PaymentFailed
  → OrderProjector: read model + Redis
  → GET /orders/{id}: final status
~~~

A test written as:

~~~java
verify(inventoryGateway).reserve(any());
verify(paymentGateway).charge(any());
verify(kafkaTemplate).send(anyString(), any());
~~~

proves only that mock methods were invoked. It proves nothing about whether PostgreSQL committed, a consumer processed the record, an out-of-stock order stayed unconfirmed, retries avoided double charging, duplicate requests created only one order, out-of-order events did not regress state, or the API/read model actually converged.

**A business invariant is a statement about system state and behavior that must hold under policy, not a checklist of method calls.** Reliable integration tests verify real outcomes across real boundaries: APIs, transactions, brokers, databases, caches, and safely stubbed external services.

This lesson belongs to the **Distributed Consistency** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Its scope is designing integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep suites stable in CI.

### Learning Outcomes

After this lesson, you will be able to:

1. Express safety invariants, liveness properties, and eventual convergence with explicit scope and timing bounds.
2. Design independent oracles backed by DB/outbox/event ledgers, provider simulators, and read APIs.
3. Write tests for no-duplicate, conservation, valid transitions, no-loss, and tenant safety.
4. Distinguish send, broker ack, DB commit, message processing, and cache update milestones.
5. Apply Testcontainers, Spring TestContext, JUnit, Awaitility, HTTP stubs, and concurrency barriers.
6. Reproduce retries, crash windows, duplicate/reordered events, and compensation failures.
7. Evaluate test coverage by business invariants rather than call counts or HTTP status alone.
8. Isolate fixtures, topics/groups, payment intents, cleanup, and CI diagnostics.

## 2. Defining Invariants by Business Meaning and Timing

Example requirements:

- **No duplicate:** one purchase intent `(tenantId, requestId)` creates at most one committed order.
- **No over-reservation:** valid reserved units never exceed allocatable stock under the chosen inventory model.
- **No double charge:** one `paymentIntentId` produces at most one successful business charge.
- **Valid confirmation:** an order becomes `CONFIRMED` only when reservation and payment authorization/capture are valid per policy.
- **No silent loss:** every committed non-terminal order has a durable work item to advance orchestration or reaches a terminal outcome.
- **Tenant isolation:** events/read models never expose or mutate another tenant's data.
- **Eventual progress:** when dependencies are healthy and no permanent errors occur, orders reach terminal outcomes within the published deadline.
- **Monotonic version:** replaying older events never reverts state to a lower version.

Every invariant statement should specify **scope** (order, tenant, SKU, customer, payment intent), **authoritative observation point**, and **timing boundary**.

### 2.1. Safety Differs from Liveness

| Category | Example | How to check |
|---|---|---|
| Safety | Never two successful charges for the same intent | Query payment ledger/provider state after all retries |
| Safety | Never `CONFIRMED` without a valid reservation | Check order + inventory + payment records |
| Safety | Never create duplicate orders for the same request ID | DB unique constraint and concurrency tests |
| Safety | Tenant B's event never mutates tenant A's order | Negative end-to-end test |
| Liveness | Valid order eventually finishes processing | Bounded poll until terminal outcome |
| Liveness | Committed outbox eventually dispatches/retries | Measure backlog and progress within deadline |
| Convergence | Read projection eventually matches the order | Compare projection/API against authoritative DB |
| Monotonicity | Version 2 is never overwritten by version 1 | Reordered delivery tests |

**Safety** forbids illegal states; **liveness** demands progress. Seeing `CONFIRMED` at the end does not prove there wasn't a double charge followed by a refund earlier. If policy forbids two successful charges at any moment, inspect the charge event ledger rather than only the final net balance.

### 2.2. Never Leave “Eventually” Unbounded

A test contract might state:

~~~text
Given:
  POST order K created order O and outbox transaction COMMITTED.
  Kafka and payment stub are healthy.
When:
  Relay and listeners run normally.
Then:
  Within the 15-second IT environment deadline,
  O reaches CONFIRMED or a valid FAILED/REJECTED state;
  zero duplicate business effects occur;
  final projection matches authoritative state.
~~~

15 seconds is **the test deadline**, not automatically a production SLO. If real external payments take minutes, tests should use a simulator with controlled responses and separate long-running stages appropriately.

## 3. Sample Workflow Model and Authoritative Sources

~~~mermaid
flowchart LR
    C[Client] --> A[Order API]
    A --> DB[(Orders + outbox PostgreSQL)]
    DB --> REL[Outbox relay]
    REL --> K[Kafka]
    K --> INV[Inventory handler]
    INV --> IS[(Inventory ledger)]
    INV --> PAY[Payment HTTP adapter]
    PAY --> ST[Controlled payment stub]
    PAY --> K
    K --> CO[Order coordinator]
    CO --> DB
    DB --> PROJ[Projection updater]
    PROJ --> RED[(Read model / Redis)]
    RED --> C
~~~

This is a **learning model**: not every system splits every box into its own microservice. In integration tests, you can wire one Spring Boot context, PostgreSQL + Kafka Testcontainers, an HTTP stub, and a DB-backed read projection.

### 3.1. Illustrative State Machine

~~~text
PENDING
  ├─ out of stock → REJECTED
  └─ stock reserved → RESERVED
                         ├─ payment succeeded → CONFIRMED
                         └─ payment failed → COMPENSATING
                                                  └─ stock released → FAILED
~~~

Transitions `REJECTED → CONFIRMED`, `FAILED → CONFIRMED` from stale events, or `CONFIRMED → RESERVED` from replays are forbidden under this policy. A higher monotonic version alone does not make an invalid transition legal.

### 3.2. Authoritative Source for Each Fact

| Fact | Where to observe | Insufficient if checking only |
|---|---|---|
| Order exists and committed | PostgreSQL `orders` | Java object returned from service |
| Inventory reserved stock | Inventory DB/ledger | Mock `reserve()` |
| Payment charged exactly once | Provider simulator/ledger | Mock `charge()` |
| Event publish intent is durable | Transactional outbox committed row | `publishEvent()` |
| Broker accepted record | Kafka producer ack/broker | Calling `send()` without waiting |
| Consumer processed cleanly | Business DB / processed-event ledger | Producer future completion |
| Read API converged | Read projection + HTTP API | Kafka offset commit |
| Zero cross-tenant leakage | Authorization-aware HTTP + DB fixtures | `isAuthenticated()` |

**Avoid circular oracles:** never read expected status from the very Redis entry under suspicion and compare it against an API reading that same entry. Compare against authoritative sources or independent ledgers.

## 4. Translating Requirements Into Falsifiable Checks

Requirement: “Each order for a `requestId` is processed once, never oversells stock, and never double-charges.”

Formalized:

~~~text
I1  For each (tenantId, requestId):
    COUNT(committed orders) <= 1.

I2  For each SKU:
    0 <= reserved_units <= total_units.
    And reserved_units equals SUM(active reservation quantity)
    under the same inventory model.

I3  For each paymentIntentId:
    COUNT(successful charges) <= 1.

I4  If order.status == CONFIRMED:
    reservation ACTIVE && payment authorized/succeeded.

I5  If order committed and non-terminal:
    A durable work item or viable recovery mechanism exists.

I6  When broker/payment stub are healthy:
    final business state and read model converge within deadline.
~~~

### 4.1. Check at Least Three Dimensions

1. **Scope:** which test-owned tenant, SKU, and request key IDs apply?
2. **Timing:** checked after command response, after commit, or once downstream settles?
3. **Independent evidence:** SQL queries, HTTP stub event ledgers, broker records, API responses.

A test asserting:

~~~java
assertThat(result.status()).isEqualTo("CONFIRMED");
~~~

proves only that the returned object/response holds that string. It does not prove a reservation exists, only one charge occurred, state persisted durably, or projections resist subsequent downgrade messages.

### 4.2. Right Predicates Still Do Not Cover All Schedules

An integration test can exercise hundreds of controlled interleavings without proving “always correct” across every production state. Combine **DB constraints, transactional design, version fencing, and idempotency** with tests that deliberately trigger race/failure windows. Report exact evidence boundaries rather than calling one HTTP happy path “proof of distributed correctness.”

## 5. Counterexamples to Call-Verification Testing

### 5.1. Provider Timeout Followed by Retry Causes Double Charge

~~~text
T1: charge(intent=K) succeeds on the provider.
T2: Response times out; client does not know the outcome.
T3: Client retries charge(K).
T4: Provider creates a second successful charge.
T5: Order moves to CONFIRMED.
~~~

`charge()` may have been called twice strictly according to retry configuration while invariant `COUNT(successful charges for K) <= 1` broke. Tests must observe a **stateful provider simulator** or controlled idempotency behavior rather than method call counts.

### 5.2. Broker Delivered Yet Database Never Committed

~~~text
T1: Kafka polls E.
T2: Listener ACKs/commits offset before the business transaction.
T3: Database write fails and rolls back.
T4: Listener restarts and does not replay E.
T5: Order stays stuck in PENDING forever.
~~~

`verify(handler).handle(E)` still passes. Tests must verify committed DB state, offset/recovery policies, and eventual progress.

### 5.3. Stale Event Regresses Projection

~~~text
E2: OrderConfirmed(version=2) → projection CONFIRMED.
E1: OrderReserved(version=1) arrives late → projection RESERVED.
~~~

Asserting right after E2 passes before E1 arrives. Tests must send E1 after E2, wait for the consumer to handle both, and then assert `version=2` and `status=CONFIRMED`.

### 5.4. Compensation Called Yet Never Completed

~~~text
Payment failed.
Saga calls release(reservationId).
Network timeout.
Saga marks order FAILED.
Inventory still has an ACTIVE reservation.
~~~

`verify(release)` does not prove stock returned to inventory. Tests must inspect reservation state, inventory aggregates, and compensation status after bounded recovery.

## 6. Commit Milestones That Do Not Share a Transaction

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as PostgreSQL
    participant K as Kafka
    participant L as Listener
    participant R as Read Model
    C->>O: POST /orders with requestId
    O->>D: BEGIN; INSERT order + outbox
    O->>D: COMMIT
    D-->>O: COMMIT OK
    O-->>C: 202 PENDING
    O->>K: Relay outbox E
    K-->>O: Producer ack
    K-->>L: Deliver E
    L->>D: Update business state + COMMIT
    L->>R: Refresh projection / cache
    R-->>C: Eventually terminal state
~~~

- Reaching the end of a `@Transactional` body does not yet mean the transaction committed.
- PostgreSQL `COMMIT` does not prove Kafka received the record.
- Kafka producer ack does not prove a consumer processed or committed DB.
- Kafka offset commit does not prove remote HTTP side effects succeeded.
- Fresh DB state does not mean Redis/read projections updated immediately.
- Saga compensation can still be `IN_PROGRESS` after an HTTP API already responded.

### 6.1. Never Assert Instant Equality on an Eventual Pipeline

~~~java
mvc.perform(post("/api/orders") /* ... */)
    .andExpect(status().isAccepted());

// Never read the projection immediately expecting CONFIRMED
// when the contract is asynchronous processing.
~~~

Use bounded polling for eventual outcomes; however, safety checks must evaluate invariants directly rather than waiting for transient violations to disappear.

### 6.2. “Eventually Right” Does Not Erase Intermediate Violations

If two charges and one refund occur, the net balance may look right even though “no double charge” was violated. Provider stub/ledger tests must count all successful charge attempts, not just final totals. Likewise, two `ACTIVE` reservations followed by a `RELEASE` may have oversold stock during an intermediate window hidden by the final state.

## 7. Complementary Test Tiers

| Test level | Protects well | Gaps |
|---|---|---|
| Unit/state-machine | Business transition rules | Broker/DB commits, networks |
| Mockito interactions | Adapter arguments and branch calls | Real durability/ordering |
| HTTP contract stubs | HTTP methods/bodies/retry semantics | Real providers / DB coherence |
| Repository integration | Constraints, SQL, transaction isolation | End-to-end event delivery |
| Kafka + PostgreSQL Testcontainers | Message processing + durable DB effects | Read caches/APIs unless tested |
| Full API + broker + DB + stateful stub | Cross-boundary invariants in test topology | Multi-region / production vendor SLAs |
| Fault injection / concurrency | Specific race/failure windows | All possible interleavings |
| Property-based sequences | Broad combinations of actions/events | Real timing if strictly in-memory |

Not every test needs every dependency. Start with **the invariant first**, then choose the minimal real boundaries needed to prove or falsify it.

## 8. Data Constraints Are Part of the Invariant

Illustrative PostgreSQL schema (not a mandatory migration for every app):

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'PENDING','RESERVED','CONFIRMED',
            'REJECTED','COMPENSATING','FAILED'
        )),
    reservation_id UUID,
    payment_intent_id UUID,
    version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, request_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    tenant_id UUID NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    dispatched_at TIMESTAMPTZ
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`UNIQUE (tenant_id, request_id)` enforces per-tenant no-duplicate at the database level. If request IDs are globally scoped, adjust the constraint. `processed_events` includes `consumer_name`: one event can validly serve multiple independent subscribers.

### 8.1. Inventory Ledger

~~~sql
CREATE TABLE inventory_stock (
    sku VARCHAR(64) PRIMARY KEY,
    total_units INTEGER NOT NULL CHECK (total_units >= 0),
    reserved_units INTEGER NOT NULL DEFAULT 0
        CHECK (reserved_units >= 0),
    CHECK (reserved_units <= total_units)
);

CREATE TABLE inventory_reservations (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    sku VARCHAR(64) NOT NULL REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('ACTIVE', 'RELEASED'))
);
~~~

The `CHECK` constraint bounds `reserved_units` on the stock row, yet does not automatically guarantee the counter equals the sum of `ACTIVE` reservations. Verify both aggregate ledger and counter, updating them in one transaction; if stock lives in another service/database, observe that authoritative inventory service.

### 8.2. Payment Intent and Ledger

~~~sql
CREATE TABLE payment_intents (
    intent_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE payment_charges (
    charge_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES payment_intents(intent_id),
    provider_ref VARCHAR(120) NOT NULL UNIQUE,
    outcome VARCHAR(20) NOT NULL
);

CREATE UNIQUE INDEX uq_successful_charge_per_intent
    ON payment_charges(intent_id)
    WHERE outcome = 'SUCCEEDED';
~~~

A DB index guards the internal ledger, **not whether the remote provider double-charged**. If the provider collected twice while the app recorded one row, the business invariant still failed. Tests need stateful provider simulators supporting idempotency to observe real business effects, not local DB counts alone.

### 8.3. Version Fences Alone Are Insufficient for State-Machine Consistency

~~~sql
UPDATE orders
SET status = :nextStatus,
    version = :incomingVersion
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version < :incomingVersion;
~~~

A version guard rejects older events when the order is at a higher version. It does not forbid a higher-version event from transitioning `FAILED` to `CONFIRMED` against policy. Enforce valid transitions too, ideally atomically in the same update.

## 9. Keeping Counters and Ledgers Consistent Inside One DB Transaction

If Inventory runs inside one PostgreSQL database, a reservation transaction can look like:

~~~java
@Service
public class StockReservationService {
    private final JdbcTemplate jdbc;

    public StockReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean reserve(
            UUID reservationId, UUID orderId,
            String sku, int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }

        int changed = jdbc.update("""
            UPDATE inventory_stock
            SET reserved_units = reserved_units + ?
            WHERE sku = ?
              AND total_units - reserved_units >= ?
            """, quantity, sku, quantity);

        if (changed == 0) {
            return false;
        }

        jdbc.update("""
            INSERT INTO inventory_reservations(
                id, order_id, sku, quantity, state)
            VALUES (?, ?, ?, ?, 'ACTIVE')
            """, reservationId, orderId, sku, quantity);

        return true;
    }
}
~~~

The guarded SQL `UPDATE` prevents exceeding capacity when two transactions contend on one SKU row. Inserting the reservation in **the same transaction** rolls back the counter if the insert fails.

**Critical caveat:** the code above is not yet idempotent. On duplicate events for the same order, the counter update runs before the insert conflicts. If the exception rolls back the transaction cleanly, the counter does not stay inflated; if code swallows exceptions or bypasses transactions, corruption occurs. Production requires tested idempotent protocols (lookup/unique key + rollback + controlled retry), invoked through Spring proxies rather than self-invocation.

### 9.1. Releases Must Be Idempotent

~~~sql
UPDATE inventory_reservations
SET state = 'RELEASED'
WHERE id = :reservationId
  AND state = 'ACTIVE'
RETURNING sku, quantity;
~~~

Only when a row actually transitions from `ACTIVE` to `RELEASED` do you decrement the counter **in the same transaction**. A second release leaves the counter unchanged. Tests verify returned stock counts, not just `verify(release)` called twice.

### 9.2. Key Concurrency Conditions

- Two distinct orders competing for the last unit: total reservations never exceed stock.
- Two duplicate requests for the same order: at most one reservation created.
- Concurrent reserve and release: counter never goes negative and ledger matches counter.
- Transaction failing at reservation insert: prior counter increment rolls back.
- Lock ordering/timeouts/retries well-defined; deadlocks never loop endlessly.

## 10. Atomic Order + Outbox Does Not Make Kafka Atomic with the DB

Anti-pattern:

~~~java
repository.save(order);
kafkaTemplate.send("orders", json);
~~~

A local JPA/JDBC transaction **does not** combine broker and database into an XA transaction. Failure windows include:

~~~text
DB COMMIT → process crashes → Kafka never sent.
Kafka send succeeds → DB ROLLBACK → consumer sees event for non-existent order.
~~~

Transactional outbox writes both order and publish intent in **one DB transaction**:

~~~java
@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID create(
            UUID tenantId, UUID requestId,
            String sku, int quantity) {

        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, request_id,
                sku, quantity, status, version)
            VALUES (?, ?, ?, ?, ?, 'PENDING', 0)
            """, orderId, tenantId, requestId, sku, quantity);

        String json = toJson(
            new OrderRequested(eventId, tenantId,
                orderId, sku, quantity));

        jdbc.update("""
            INSERT INTO order_outbox(
                event_id, aggregate_id, tenant_id,
                event_type, payload)
            VALUES (?, ?, ?, 'OrderRequested', CAST(? AS jsonb))
            """, eventId, orderId, tenantId, json);

        return orderId;
    }

    private String toJson(Object event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(ex);
        }
    }
}

public record OrderRequested(
    UUID eventId, UUID tenantId, UUID orderId,
    String sku, int quantity) {}
~~~

This is a domain sketch requiring real imports and bean setup. When duplicate `requestId` hits the unique constraint, the service must map it to an idempotent HTTP response or conflict per contract; the sketch omits that step. Serializing via `ObjectMapper` avoids concatenating user input directly into JSON.

### 10.1. Outbox Only Prevents Loss; Duplicates Still Occur

~~~text
PostgreSQL COMMIT order + outbox E.
Relay sends E to Kafka, broker ACKs.
Relay crashes before UPDATE outbox dispatched_at.
Relay restarts → sends E again.
~~~

Durable outbox intent enables crash-recovery retries, yet consumers must tolerate duplicates. Never write `verify(kafka.send, times(1))` and claim effectively-once business effects.

## 11. Consumers Need an Idempotency Ledger Sharing the Business Transaction

~~~java
@Service
public class InventoryReservedHandler {
    private final JdbcTemplate jdbc;

    public InventoryReservedHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(
            UUID eventId, UUID orderId,
            UUID tenantId, UUID reservationId) {

        int first = jdbc.update("""
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES ('inventory-reserved-handler', ?)
            ON CONFLICT DO NOTHING
            """, eventId);

        if (first == 0) {
            return; // Duplicate event, repeat no business effect.
        }

        int updated = jdbc.update("""
            UPDATE orders
            SET status='RESERVED',
                reservation_id=?,
                version=version+1
            WHERE id=? AND tenant_id=? AND status='PENDING'
            """, reservationId, orderId, tenantId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Invalid order state or tenant");
        }
    }
}
~~~

The handler assumes a **valid `InventoryReserved` event from a trusted source** whose `reservationId` genuinely matches order/tenant/quantity; production must verify provenance. Transitioning to `RESERVED` merely upon receiving `OrderRequested` before stock is reserved violates the business invariant.

The DB transaction keeps ledger and update atomic. Anti-pattern:

~~~text
COMMIT processed_events(eventId=E)
Business UPDATE fails/ROLLBACK
Replay E → ledger already exists → skipped forever
~~~

Hence both writes must share one transaction—avoid propagation settings like `REQUIRES_NEW` committing the ledger separately. If another service keeps its ledger in an independent database, use a recovery/reconciliation protocol rather than pretending a local transaction covers both.

### 11.1. At-Least-Once Delivery Does Not Mean Duplicate Business Effects

Kafka/RabbitMQ can redeliver E. An idempotent handler achieves effectively-once **business effects within its defined scope**. That differs from claiming the broker delivers only once. Tests must prove at least two real deliveries/attempts occurred **while** DB effects stayed at one, rather than asserting `count=1` before the duplicate ever ran.

## 12. Deriving Test Infrastructure from Invariants

| Invariant | Required test boundaries |
|---|---|
| One order per `requestId` | PostgreSQL + concurrent commands |
| Atomic order/outbox | PostgreSQL + forced rollback |
| No oversell | Inventory DB + concurrent reserves |
| One successful charge | Stateful payment stub + ledger |
| Duplicate events do not multiply effects | Kafka + DB + attempt evidence |
| Outbox relay crash loses no events | DB outbox + broker + fault/restart |
| Projection never downgrades | Real event handler + DB/cache |
| Order reaches terminal state | Selected full pipeline + bounded polling |
| Cross-tenant safety | Auth/API + scoped DB/consumers |
| Compensation release succeeds | Inventory ledger + Saga outcome |

**Start from the rules**, not from a list of mocks retroactively labeled “integration coverage.”

## 13. Spring TestContext + PostgreSQL/Kafka Testcontainers

Skeleton JUnit 5 / Spring Boot 3.x class:

~~~java
@SpringBootTest
@Testcontainers
@AutoConfigureMockMvc
class OrderInvariantIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0"));

    static final String TOPIC = "it.orders." +
        UUID.randomUUID().toString().replace("-", "");

    static final String GROUP = "it.order-consumer." +
        UUID.randomUUID().toString().replace("-", "");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", DB::getJdbcUrl);
        r.add("spring.datasource.username", DB::getUsername);
        r.add("spring.datasource.password", DB::getPassword);
        r.add("spring.kafka.bootstrap-servers",
              KAFKA::getBootstrapServers);
        r.add("it.orders-topic", () -> TOPIC);
        r.add("it.orders-group", () -> GROUP);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired KafkaTemplate<String, String> kafka;
}
~~~

Appropriate imports, Spring Kafka/Testcontainers/PG dependencies, schema migrations, and listener wiring are required. `KafkaContainer` class/package and supported Docker images change across Testcontainers versions; the example uses `org.testcontainers.kafka.KafkaContainer`. This test class is not a standalone runnable project without those pieces.

### 13.1. Listeners Must Also Use Isolated Topics/Groups

~~~java
@KafkaListener(
    topics = "${it.orders-topic}",
    groupId = "${it.orders-group}")
public void receive(String json) {
    handler.process(json);
}
~~~

Spring placeholders beginning with `$` are written literally in Markdown. The Spring context must create the topic before listener startup, and tests should wait for assignment/readiness appropriately. `auto.offset.reset=latest` can miss records published before consumer assignment; use fresh topics + `earliest` or await assignment per contract.

### 13.2. Container / Context Lifecycles

Static `@Container` instances live per test class, whereas Spring TestContext can cache contexts across classes. If a cached context reuses Kafka/DB clients after a container stopped, ports vanish. Align container lifetimes to be at least as long as the context, use Spring-managed containers, or apply `@DirtiesContext` appropriately—never using `@DirtiesContext` as fixture cleanup.

### 13.3. Never Fall Back to Production Endpoints

`spring.kafka.bootstrap-servers`, datasource URLs, and payment provider URLs must point to test-owned Testcontainers/stubs. Never keep staging/env defaults as fallbacks, and never put real provider credentials in PR CI.

## 14. Dedicated Fixtures per Invariant

Each scenario generates distinct UUIDs for `tenantId`, `requestId`, `orderId`, `eventId`, `paymentIntentId`, and correlation IDs. When testing stock contention, two orders must compete for **the exact same limited-quantity SKU** owned by that test.

~~~java
UUID tenantId = UUID.randomUUID();
UUID requestId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
UUID paymentIntentId = UUID.randomUUID();
String sku = "it-" + UUID.randomUUID();
String traceId = "it-" + UUID.randomUUID();
~~~

### 14.1. Committed Fixtures and Safe Cleanup

- Seed rows must **COMMIT** before independent consumer threads/processes read them.
- Never use `@Transactional` on JUnit methods to create uncommitted fixtures and wait on Kafka consumers.
- Stop test-owned producers/outbox relays/listeners/async tasks before deleting DB rows.
- Delete by exact IDs/keys; never `TRUNCATE` whole tables or `FLUSHDB` a shared Redis.
- Namespace Kafka topics/groups and HTTP provider stubs; never delete all `it.`-prefixed topics while parallel suites run.
- Capture failure logs before cleanup so root causes are not erased.

## 15. SQL Oracles Must Query by Business Keys

### 15.1. No Duplicate Order

~~~sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id=:tenantId AND request_id=:requestId;
~~~

Expect 1 after all duplicate requests settle. Querying only by the first response's `orderId` can miss a second order created under a different ID.

### 15.2. Inventory Conservation

~~~sql
SELECT total_units, reserved_units
FROM inventory_stock WHERE sku=:sku;
~~~

~~~sql
SELECT COALESCE(SUM(quantity), 0)
FROM inventory_reservations
WHERE sku=:sku AND state='ACTIVE';
~~~

Assert `0 <= reserved_units <= total_units` and that the reserved counter equals the sum of active ledger entries. If inventory lives in a separate DB/service, query that authoritative source.

### 15.3. Event Ledger, Outbox, and Valid Confirmation

~~~sql
SELECT COUNT(*) FROM processed_events
WHERE consumer_name=:consumer AND event_id=:eventId;

SELECT event_type, dispatched_at
FROM order_outbox WHERE aggregate_id=:orderId;

SELECT status, reservation_id, payment_intent_id
FROM orders
WHERE tenant_id=:tenantId AND id=:orderId;
~~~

A `CONFIRMED` order needs real valid reservation and payment records, not merely non-null IDs. `processed_events` count = 1 does not prove the handler did not double-charge outside the transaction. `dispatched_at` does not prove downstream consumers committed.

## 16. HTTP Integration Test: Same Request Key Yields One Committed Order

Suppose `POST /api/tenants/{tenantId}/orders` enforces `Idempotency-Key`; Spring Boot + MockMvc + PostgreSQL Testcontainers:

~~~java
@Test
void repeatingCreateIsIdempotent() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID request = UUID.randomUUID();
    String body = """
        {"sku":"BOOK-001","quantity":2}
        """;

    mvc.perform(post("/api/tenants/{t}/orders", tenant)
            .header("Idempotency-Key", request.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isAccepted());

    mvc.perform(post("/api/tenants/{t}/orders", tenant)
            .header("Idempotency-Key", request.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().is2xxSuccessful());

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders
        WHERE tenant_id=? AND request_id=?
        """, Integer.class, tenant, request);

    assertThat(count).isEqualTo(1);
}
~~~

This fragment defines **the target contract** for an idempotent API, not a claim that the `create` sketch in section 10 already handles duplicates. Real auth/tenant fixtures, idempotency response/retry logic, and imports are required. For same key with a different payload, the API must define conflict or replay behavior rather than silently creating a new order.

### 16.1. Why Verifying `repository.save` Is Not Enough

One `save` call can cascade multiple rows; two calls might commit only one row via a unique constraint. The invariant is **the count of committed business orders for that key**, not method invocation counts.

## 17. Eventual Assertion: Bounded Wait for Processing

Producer ack does not equal consumer DB commit. Kafka + PostgreSQL test:

~~~java
@Test
void eventEventuallyUpdatesProjection() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();
    UUID event = UUID.randomUUID();

    seedCommittedOrderWithValidPrerequisites(tenant, order);

    String json = serializeEvent(
        event, tenant, order, "CONFIRMED", 2L);

    kafka.send(TOPIC, order.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM order_projection
                WHERE tenant_id=? AND order_id=?
                """, Integer.class, tenant, order);

            assertThat(count).isEqualTo(1);

            String state = jdbc.queryForObject("""
                SELECT status FROM order_projection
                WHERE tenant_id=? AND order_id=?
                """, String.class, tenant, order);

            assertThat(state).isEqualTo("CONFIRMED");
        });
}
~~~

Helpers, projection schema, and event serialization/listeners are application code to implement. In flows involving payment/reservation, seed valid prerequisites before `OrderConfirmed`; never inject fake events lacking preconditions to claim a Saga works. When testing only the read projector, seed verified state and scope claims strictly to the projection boundary.

### 17.1. Bounded Polling Must Not Mask Every Error

- Query `COUNT(*)` before `SELECT`ing rows to avoid repeatedly throwing row-not-found exceptions.
- Fail clearly on schema/migration errors rather than retrying until the deadline.
- Never call `basicGet` on a RabbitMQ queue owned by a live service listener: the test can steal messages.
- Never place a Kafka observer in **the same consumer group** as the handler: it steals partitions.
- Wait for in-flight processing to finish before cleanup; never treat `send().get()` as completion.

### 17.2. Liveness and Safety Need Separate Assertions

Reaching `CONFIRMED` proves only a final liveness state. Also check successful charge counts, reservation states, and event ledgers after all retries to prove safety.

## 18. Stateful HTTP Payment Simulators Verify Real Business Effects

An HTTP stub merely enqueuing `200` responses does not know how many times the provider collected payment. Use a stateful simulator keyed by `paymentIntentId`:

~~~text
POST /charges (Idempotency-Key=P):
  If P already has a successful charge:
    return the same charge reference without creating a new charge.
  Otherwise:
    create exactly one charge record and return its reference.

Fault mode:
  Persist successful charge in simulator.
  Delay/drop response so the client times out.
  When client retries with same P, return existing charge.
~~~

Implement via a MockWebServer `Dispatcher` or WireMock stateful extension. For concurrent requests, synchronize updates (`computeIfAbsent` or `synchronized`) so the simulator itself does not double-record charges under races.

### 18.1. Timeout-After-Side-Effect Scenario

~~~text
Given: Provider simulator has 0 charges for intent P.
When:
  App sends charge(P).
  Provider creates a successful charge and drops the response.
  App retries charge(P) with the same idempotency key.
Then:
  Provider ledger contains exactly 1 successful charge(P).
  2 HTTP attempts may appear (valid).
  Order reaches outcome per business policy.
~~~

If a real provider lacks idempotency support, blind retries are dangerous; require query-by-reference or reconciliation contracts. Never equate “`charge()` called once” with “no double charge.”

### 18.2. Local Ledgers Do Not Prove Remote State

If the provider collected funds while `OrderService`'s DB failed, local payment tables may hold zero rows. Tests must inspect the **simulator-owned ledger** rather than concluding “0 charges” solely from `OrderService`'s PostgreSQL.

## 19. Replays, Duplicates, and Stale Late Events

### 19.1. Wait for Both Deliveries to Finish Processing

~~~java
String payload = serializeEvent(
        eventId, tenantId, orderId, "RESERVED", 1L);

kafka.send(TOPIC, orderId.toString(), payload)
        .get(10, TimeUnit.SECONDS);
kafka.send(TOPIC, orderId.toString(), payload)
        .get(10, TimeUnit.SECONDS);
~~~

Observing processed ledger count = 1 right after two sends **does not prove** the consumer handled both. Use a test-owned attempt probe keyed by `eventId`, completion signals, or consumer committed offsets past both records. Only then assert a single business effect and zero duplicate payment/stock changes.

### 19.2. Reordering and Monotonic Versions

~~~text
E2: OrderConfirmed(version=2) processed first.
E1: OrderReserved(version=1) delivered late.
Wait for both events to finish processing.
Expected: projection stays CONFIRMED, version=2.
~~~

If version 2 is invalid without confirmed payment, seed valid authoritative state first. Version fences only stop downgrades; they do not replace state-transition validation.

### 19.3. Conflicting Duplicate IDs

Two messages sharing `eventId` with different payloads/tenants indicate corruption or an error. Consumers must not silently ignore corruption via the `eventId` ledger without monitoring; compare event fingerprints, log/audit, or route to a DLT per contract. Tests must verify no wrong-tenant mutations occur.

## 20. Valid Intermediate States vs. Truly Broken States

Under eventual consistency, not every replica/table matches immediately:

| State | When valid? | Oracle |
|---|---|---|
| `PENDING`, outbox undispatched | DB just committed, relay not yet run | Durable outbox row exists |
| `RESERVED`, payment pending | Stock held, payment in progress | `ACTIVE` reservation, not yet `CONFIRMED` |
| Payment succeeded, order not yet `CONFIRMED` | Coordinator/projection lagging | Recoverable work item exists |
| `CONFIRMED` without reservation | **Invalid** per example policy | Safety violation |
| `FAILED` with `ACTIVE` reservation | Temporarily valid while compensation runs | Compensation work + deadline |
| `FAILED`, `ACTIVE` reservation, no remaining work | **Invalid** per mandatory release policy | Permanent stock leak |
| Projection at lower version | Allowed within eventual SLA | Bounded convergence |
| Projection overwritten backward by older event | Invalid when monotonicity is an invariant | Out-of-order regression |

“Eventually right” never excuses a forbidden intermediate state. Conversely, do not flag `PENDING` or `RESERVED` as bugs while workflows are legitimately progressing within bounds.

### 20.1. Distinguishing Pending from Stuck

While the payment simulator has not replied, `RESERVED` is valid. Once payment returned `FAILED` and no retry/compensation work exists, remaining in `RESERVED` forever is a liveness failure. Tests must verify recovery contracts, not just one status string.

## 21. Fault Matrix Before/After Side Effects

| Fault injection point | Risk | Invariant |
|---|---|---|
| Before PostgreSQL COMMIT | Order/outbox not durable | Atomic rollback |
| After DB COMMIT, before Kafka relay | Pending outbox | No-loss recovery |
| After Kafka ACK, before outbox mark | Replay duplicates | Effectively-once business effect |
| Consumer DB write fails before broker ACK | Redelivery | No partial DB effect |
| Consumer DB COMMIT, offset uncommitted | Event re-read | Idempotency |
| Provider charged, response lost | Unknown remote outcome | No double-charge |
| Stock reserved, payment fails | Stock must be returned | Compensation |
| Release succeeded, response lost | Retried release | Never decrement twice |
| Redis fails after DB commit | Stale reads | Fallback/repair/TTL contract |
| Old event arrives late | Projection downgrade | Version + transition checks |
| Process restarts mid-Saga | Durable pending work | Resume/reconciliation |
| Extended network partition | Pending may stall | Bounded failure/degraded policy |

### 21.1. Inject Right After the Real Effect

To test “provider charged yet client timed out,” let the simulator **persist the successful charge before** delaying/dropping the HTTP response. Throwing before the request tests “never charged”—a different scenario requiring a different oracle.

### 21.2. Never Induce Faults on Shared Brokers/Containers

Stopping Kafka, killing PostgreSQL, or severing networks is safe only when the test owns the resource exclusively without breaking parallel tests. Use dedicated Testcontainers instances, Toxiproxy, or test-scoped fault hooks. Never trigger random faults against shared production/sandbox environments.

### 21.3. DB Rollback Does Not Undo Remote Effects

Spring `@Transactional` rolls back PostgreSQL, not sent emails, captured charges, or independent Kafka publishes. Tests must observe each system boundary and compensation policy rather than only checking an exception.

## 22. Saga Compensation Must Verify Stock Returned

~~~mermaid
sequenceDiagram
    participant S as Order Saga
    participant I as Inventory
    participant P as Payment Stub
    participant D as PostgreSQL
    S->>I: Reserve 2 units
    I-->>S: Reservation R ACTIVE
    S->>P: Charge intent P
    P-->>S: Declined
    S->>D: COMPENSATING + durable release task
    S->>I: Release R
    I-->>S: Released / Already released
    S->>D: FAILED
~~~

### 22.1. Lost-Response Retry Scenario

~~~text
Given:
  Stock S total=2, reserved=0.
  Order O quantity=2.
  Payment simulator returns permanent decline.
  Release(R) executes side effect successfully,
  yet the first response drops.
When:
  Saga retries Release(R).
Then:
  Reservation R = RELEASED.
  Stock reserved_units = 0.
  SUM(active reservation quantity) = 0.
  Order reaches FAILED per policy.
  Zero successful charges.
  Two release attempts yet one business decrement.
~~~

`verify(release)` does not prove the inventory ledger updated. When inventory is a separate service, use a stateful stub/test instance with authoritative reservation state rather than mocking a void method and assuming stock returned.

### 22.2. Not All Compensations Undo Completely

Refunds may stay pending, processing fees may be non-refundable, and sent emails cannot be recalled. Distinguish `REFUND_REQUESTED`, `REFUNDED`, `MANUAL_REPAIR_REQUIRED`, or suitable business terminal states. Testing “called refund” does not prove the provider completed the refund.

## 23. Concurrency: Check-Then-Act Bugs Surface Only Under Parallel Execution

~~~text
Thread A: SELECT finds no order for request K.
Thread B: SELECT finds no order for request K.
Thread A: INSERT order OA.
Thread B: INSERT order OB.
~~~

`UNIQUE(tenant_id, request_id)` in PostgreSQL enforces safety against concurrent inserts. The API must translate unique-constraint races into valid idempotent outcomes without duplicating business effects.

### 23.1. Barriers Instead of `Thread.sleep`

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch go = new CountDownLatch(1);

UUID tenant = UUID.randomUUID();
UUID request = UUID.randomUUID();
List<Future<CommandResult>> responses = new ArrayList<>();

try {
    for (int i = 0; i < 2; i++) {
        responses.add(pool.submit(() -> {
            ready.countDown();
            if (!go.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Barrier timeout");
            }
            return invokeCreateApi(tenant, request);
        }));
    }

    assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
    go.countDown();

    for (Future<CommandResult> response : responses) {
        assertAllowedOutcome(
            response.get(10, TimeUnit.SECONDS));
    }

    assertThat(countCommittedOrders(tenant, request))
        .isEqualTo(1);
} finally {
    go.countDown();
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
~~~

This is a skeleton requiring `CommandResult`/helpers and imports. One request may return `200`/`202` idempotent replay or `409` conflict per contract—never require both to return `201` and break the oracle. Once both settle, also verify outbox/charge ledgers to ensure no out-of-transaction side effect leaked even with a single order row.

### 23.2. Race for the Last Unit of Stock

Seed stock `S` with `total=1, reserved=0`. Two different orders concurrently reserve 1 unit:

- At most one `ACTIVE` reservation.
- `0 <= reserved_units <= 1` and equals the `ACTIVE` ledger sum.
- Winning order proceeds; losing order is never `CONFIRMED`.
- If business rules require reserving before charging, the losing order is never charged.
- Zero duplicate outbox/payment effects from the rejected request.

Two orders targeting different SKUs **never test contention** for a scarce resource.

## 24. Read Models and Redis: Convergence Is Not Linearizability

### 24.1. Define the Read Consistency Property Being Protected

- **Eventual consistency:** read models may lag and converge over time.
- **Read-your-writes:** a client that just wrote can read its own result.
- **Monotonic reads:** a client never sees versions regress from newer to older.
- **Strong consistency:** every read after a write sees the latest state globally; standard cache-aside does not guarantee this.

~~~text
PostgreSQL order O: CONFIRMED version 3
Read model:          RESERVED version 2
After event handling (within test deadline):
  GET /orders/O → CONFIRMED version >= 3
Then deliver a late event version 2:
  GET /orders/O must not downgrade
~~~

Tests must observe both the projection/API and the authoritative source. Asserting GET right after v3 without subsequently delivering a late v2 leaves downgrade protection untested.

### 24.2. Stale Cache Repopulation Race

~~~text
Reader R1 Redis miss → SELECT DB version 2 → pauses.
Writer COMMITs DB version 3 → Redis DEL.
Reader R1 resumes → SET Redis version 2.
Next reader GETs Redis version 2 (stale).
~~~

Post-commit invalidation does not prevent this race. If monotonic reads are required, use generation/version-aware cache writes, fencing, or authoritative bypasses. Test deterministically with a barrier between `SELECT` and cache `SET` and verify real Redis state, rather than merely mocking `@CacheEvict`.

### 24.3. Tenant and Resource Scoping

Events, Redis keys, and read projections must preserve tenant ID and object ID trust boundaries. Tenant B's event must never mutate tenant A's row via a spoofed order ID. Verify negative behavior across consumer DB writes and HTTP authorization rather than trusting valid tokens or caller-supplied tenant paths alone.

## 25. Testing No-Loss via Durable Work Lifecycles

A committed non-terminal command needs a valid continuation path:

~~~text
Committed order PENDING
  → undispatched outbox record
  → Kafka record accepted
  → consumer processing / retry / DLT
  → compensation or reconciliation task
  → terminal CONFIRMED / REJECTED / FAILED
~~~

An order does not stay in an outbox `PENDING` state at every instant: rows become dispatched/archived once received, or work moves to subsequent tasks. **No-loss oracles follow the durable work state machine**, not merely `COUNT(outbox)=1`.

### 25.1. Crash After Kafka ACK Before Outbox Mark

1. Seed committed order + outbox E.
2. Let relay publish E to Kafka successfully.
3. Stop relay at checkpoint before `dispatched_at` update.
4. Restart relay and confirm E can be resent.
5. Wait for consumer to process or skip **both deliveries**.
6. Assert exactly one business effect, outbox progress, and zero stuck work.

If a fault hook throws **before** Kafka send, the test fails to exercise this failure window.

### 25.2. Poison Events Must Have a Recovery Contract

Malformed schemas or invalid tenants need bounded retries and DLT/quarantine/audits per policy. Never let infinite requeues stall an entire partition/queue. Isolate DLT/retry topics per scenario so tests never confuse poison messages from other tests on a shared `orders.dlt`.

## 26. Observability Tied to Invariants Rather Than Call Counts

A useful trace links a single business intent across components:

~~~text
trace=it-42 tenant=T request=K order=O event=E
phase=order-db-commit status=PENDING version=0
phase=outbox-relay-attempt event=E
phase=kafka-ack topic=it.orders.X partition=0 offset=12
phase=inventory-reserve-success reservation=R quantity=2
phase=payment-attempt intent=P attempt=2
phase=payment-result providerRef=CR success=true
phase=order-db-commit status=CONFIRMED version=3
phase=projection-applied version=3
~~~

When a test fails, a log saying “`handler called`” does not tell you which event ran, whether it committed, or if the provider double-charged. Track:

- **Idempotency key:** groups retries of one intent.
- **Event ID and version:** spots replays and out-of-order arrivals.
- **Order/tenant/SKU/intent:** scopes data and guards cross-tenant safety.
- **DB transaction outcome:** commit/rollback, before/after versions.
- **Broker coordinates:** topic/group/partition/offset or queue/delivery tag.
- **Remote provider reference:** reveals external success despite local DB failure.
- **Outbox age/retry status:** confirms workflow progressability.
- **Projection version and lag:** tracks eventual convergence.

Never log raw JWTs, credentials, payment card details, real customer data, or sensitive payloads. Synthetic test IDs are preferable to PII.

### 26.1. Suggested Metrics

| Metric | Monitored invariant |
|---|---|
| Idempotent request conflicts/duplicates suppressed | One order per request |
| Inventory reservation conflicts | No oversell |
| Successful charge count per intent | No double-charge |
| Invalid state transitions rejected | Valid confirmation |
| Outbox pending age/backlog | No-loss / liveness |
| Saga terminal latency | Progress |
| Stale event versions discarded | Monotonicity |
| Projection lag | Eventual convergence |
| DLT/poison message rate | Recoverability |
| Unauthorized tenant event attempts | Tenant safety |

A metric reporting 0 violations does not prove correctness if instrumentation misses paths. In tests, **independent DB/provider assertions** remain the primary evidence.

## 27. Combining Test Tiers in CI

| Tier | What to run | Characteristics |
|---|---|---|
| Unit/state-machine | Valid/invalid transitions | Fast, no DB |
| Database integration | Unique keys, stock CAS, outbox atomicity | PostgreSQL Testcontainers |
| Broker integration | Kafka duplicates, replays, retries/DLT | Kafka + PostgreSQL |
| HTTP provider contract | Timeout after charge, idempotent retries | Stateful local stub |
| Selected full flows | API → outbox → Kafka → payment/inventory → projection | Slower, end-to-end evidence |
| Fault injection | Relay crashes, Redis outages, stuck compensations | Needs test-owned resources |
| Long-running / soak | High concurrency, rebalances/restarts | Stage separately by risk |

Not every unit test needs Kafka/Redis. Conversely, never replace all integration tests with Mockito and treat line coverage as system verification. **Pick the invariant to protect and the minimal real boundaries required.**

### 27.1. Readiness Before Injecting Events

~~~text
1. Start owned PostgreSQL/Kafka/Redis/HTTP stub.
2. Wait for DB migrations, topic metadata, listener assignment.
3. Inject dynamic endpoints before Spring context startup.
4. Commit synthetic fixtures.
5. Trigger request/event with correlation ID.
6. Poll business outcome within deadline.
7. Assert safety from authoritative sources.
8. Stop owned background work.
9. Clean up owned rows/keys/topics/stub state.
10. Close Spring context/containers per lifecycle.
~~~

Spring TestContext may cache `ApplicationContext` while class-scoped static JUnit `@Container` instances stop after the class. Match container lifetimes to context lifetimes or keep contexts separate. Never use `@DirtiesContext` as DB fixture cleanup.

### 27.2. Test Discovery and Artifacts

With Maven Failsafe, `*IT` tests must be picked up in `integration-test`/`verify`. If 0 integration tests execute while the build passes, no invariant was verified. Archive JUnit reports, broker logs, query snapshots for owned IDs, provider stub journals, and redacted failure traces. When an eventual assertion times out, print the **last state** (`PENDING`/`RESERVED`), `eventId`, and outbox/consumer status to pinpoint the failure window.

### 27.3. CI Deadlines Are Not Production SLOs

A 10–20 second deadline in Testcontainers is a technical guard against hanging CI jobs, not proof of real-world latency SLOs. Measure real latency in staging/production under defined contracts. When slow CI CPUs cause flakiness, adjust resources and readiness checks rather than using unbounded polling.

## 28. Anti-Patterns to Eliminate

| Anti-pattern | Risk | Better verification |
|---|---|---|
| `verify(kafkaTemplate).send` | Broker may never have received it | Producer ack + consumer outcome |
| `verify(paymentGateway).charge` | Remote side effect missing or duplicated | Stateful provider ledger |
| `verify(inventory.release)` | Stock may not actually be released | Reservation ledger + counter |
| Assert only HTTP `202` | Async work not yet executed | Bounded terminal outcome |
| Assert only final `CONFIRMED` | Earlier double-charge may be hidden | Successful-charge event history |
| Query by returned `orderId` | Second duplicate order ID may exist | Count by `requestId` |
| Query only local payment DB | Provider charged yet app failed to save | Remote simulator reference |
| Assert ledger=1 right after second send | Duplicate still pending | Completion/attempt evidence |
| Test only v2 without sending late v1 | Misses state downgrade | Reordering tests |
| Test requests sequentially only | Misses check-then-act races | Concurrent barriers |
| `Thread.sleep` instead of readiness | Arbitrary CI timing | Assignment + bounded polling |
| Wrap async flow in test-managed transaction | Hides fixtures/commits from consumers | Seed committed, observe independently |
| Mock Redis in cache convergence tests | Misses stale refills / network behavior | Real Redis Testcontainer |
| Share topics/groups across tests | Leaks messages and offsets | Namespace per class/run |
| Delete fixtures while listener runs | Late writes recreate data | Stop work before cleanup |
| Global topic deletion / DB truncate | Breaks parallel tests | Exact ownership registry |
| Check version only, skip transition rules | Newer events still allow illegal jumps | Atomic transition guards |
| Catch all exceptions and report `SUCCESS` | Hides partial failures | Explicit outcome policies and failure states |
| Skip negative/failure paths | Happy paths are insufficient | Risk-based fault matrix |
| See metric 0 and conclude correctness | Instrumentation may be incomplete | Independent authoritative checks |

## 29. Practice Exercises

### Exercise 1 — Mock Passes, Invariant Fails

Order is `CONFIRMED`; both `reserve()` and `charge()` mocks were called, yet the inventory ledger has no `ACTIVE` reservation.

**Task:** specify which sources the oracle must observe. **Hint:** order status, authoritative reservations, and payment ledger.

### Exercise 2 — Two `POST` Requests Sharing `Idempotency-Key`

Same tenant/request ID submitted across two concurrent HTTP requests.

**Task:** design latches, response contract, and SQL `COUNT`. **Hint:** database unique constraint, idempotent replay/`409`, and outbox cardinality.

### Exercise 3 — One Unit of Stock, Two Orders

Two orders contend for a SKU with `total=1`.

**Task:** prove zero oversell even when both read stock simultaneously. **Hint:** guarded `UPDATE`, transaction ledger, final counts, and order outcomes.

### Exercise 4 — Provider Succeeds Then Response Times Out

First charge succeeds yet returns timeout; client retries.

**Task:** what must the stub persist? **Hint:** idempotency key and successful charge reference; distinguish HTTP attempts from business effects.

### Exercise 5 — DB Commits Then Crashes Before Kafka Send

Order/outbox committed; relay has not yet sent.

**Task:** write a no-loss test after restart. **Hint:** pending outbox and eventual consumer state, never demanding instantaneous Kafka delivery.

### Exercise 6 — Kafka Sends Then Crashes Before Outbox Mark

Relay sent successfully; restart re-emits the event.

**Task:** test duplicates and invariants. **Hint:** await both deliveries, processed-event ledger, and exactly one business effect.

### Exercise 7 — Offset Committed Before DB

Consumer committed offset then DB rolled back.

**Task:** which invariant breaks? **Hint:** no-loss/liveness; requires retry/recovery architecture.

### Exercise 8 — Stale Event Reverts Read Projection

Version 2 `CONFIRMED` arrives, then version 1 `RESERVED`.

**Task:** specify oracle and timing. **Hint:** wait for both handlers then verify version/state did not regress.

### Exercise 9 — Release Times Out After Returning Stock

Inventory release succeeded remotely yet response dropped; Saga retries.

**Task:** what must be protected? **Hint:** counter decrements once, reservation `RELEASED`, valid terminal order.

### Exercise 10 — Redis Stale Repopulation

Reader reads DB version 2 before commit; writer commits version 3 and `DEL`s; reader writes v2 back.

**Task:** build a deterministic race. **Hint:** hook between DB read and Redis `SET`, plus version/generation fencing.

### Exercise 11 — Payment Simulator Only Returns 200

Mockito/web stub always returns success with no ledger.

**Task:** what is the test missing? **Hint:** stateful remote-effect simulator, fault after charge, and retry verification.

### Exercise 12 — Briefly Oversold Then Compensated

Two `ACTIVE` reservations existed when stock had 1 unit; one was `RELEASED` before the test ended.

**Task:** why is final `reserved=1` insufficient? **Hint:** safety broke in an intermediate state; enforce guarded DB transactions/concurrency.

### Exercise 13 — Cross-Tenant Event

Event carries tenant A and order ID B while the consumer uses a privileged DB account.

**Task:** what must be tested to prevent cross-tenant writes? **Hint:** scoped SQL, source trust, and negative no-side-effect assertions.

### Exercise 14 — Read Model Times Out Even Though Kafka Send ACKed

Projection is not `CONFIRMED` when the deadline expires.

**Task:** what evidence must be collected? **Hint:** pending outbox, Kafka coordinates/assignment, consumer exceptions, DB state, provider ledger.

### Exercise 15 — One Slow E2E Test Asserting Only 200

Team runs one multi-second full-flow test checking only HTTP status.

**Task:** propose an invariant-driven test matrix. **Hint:** state-machine unit, DB atomicity, Kafka duplicates, provider idempotency, selected end-to-end flows.

## 30. Checklist for Verifying Business Invariants

- [ ] Invariants state explicit scope, condition, and timing bounds.
- [ ] Safety, liveness, convergence, and monotonicity are distinguished.
- [ ] Authoritative sources are identified for orders, inventory, payments, and outboxes.
- [ ] Method invocation counts are never used as business-effect oracles.
- [ ] DB `COMMIT`, producer ACK, consumer ACK/offset, and Redis updates are clearly separated.
- [ ] `UNIQUE`/`CHECK`/`CAS` or transaction guards enforce data invariants.
- [ ] Idempotency ledgers and business writes share a DB transaction where applicable.
- [ ] Local transactions are never promised to span Kafka, Redis, or HTTP providers.
- [ ] Outbox intents commit alongside business records.
- [ ] Relay crash tests distinguish before vs. after broker ack precisely.
- [ ] Consumer duplicates never multiply business effects.
- [ ] Duplicate tests await all processing attempts before final assertions.
- [ ] Out-of-order events enforce both version and state-transition guards.
- [ ] No-oversell tests contend on the exact same scarce SKU.
- [ ] Payment tests separate HTTP attempts from successful charges.
- [ ] Lost response after provider success has dedicated test coverage.
- [ ] Compensations are idempotent, leaving stock and ledgers accurate after retries.
- [ ] Projections/APIs converge within published test deadlines.
- [ ] When monotonic reads are required, stale Redis refill races are tested.
- [ ] Tenant/resource scoping is enforced across Kafka events, SQL, and read models.
- [ ] Negative operations emit no unauthorized outbox/charge/stock side effects.
- [ ] Test fixtures generate isolated tenant/request/event/order/payment IDs.
- [ ] Testcontainers and listeners confirm readiness before producing events when needed.
- [ ] Test-managed transactions never hide uncommitted rows from consumers.
- [ ] Read-only polling never steals messages from Rabbit queues or Kafka consumer groups.
- [ ] Fault injection hits exact before/after business-effect boundaries.
- [ ] Cleanup stops background tasks before deleting rows or topics.
- [ ] CI never exposes production provider credentials or hits external systems out of scope.
- [ ] Failure logs capture `eventId`/`requestId`/`orderId` and last known state safely.
- [ ] JUnit/CI actually executes `*IT` tests rather than false-passing with 0 tests.
- [ ] Deadlines are never raised indefinitely to mask deadlocks or stuck Sagas.
- [ ] Correctness claims remain bounded to the tested topology and scenarios.

## 31. Summary

**Verifying business invariants means shifting from “which methods were called?” to “which states and effects actually committed, how many times, in which systems, and after what milestone?”.** In distributed systems, a successful send never implies the consumer committed, payment avoided double-charging, or read models converged.

Start from the invariants: one order per request key, no overselling, no double charging, no invalid confirmations, no lost durable work, no projection regression, and timely terminal outcomes. Select matching independent oracles: PostgreSQL constraints/ledgers, transactional outboxes, Kafka, stateful HTTP simulators, Redis, and HTTP read APIs.

With JUnit, Spring TestContext, Testcontainers, bounded polling, and deterministic concurrency/fault injection, integration suites prove **critical business data and effects stay valid under contracts despite retries, duplicates, delays, rollbacks, crashes, and out-of-order messages**. That is the foundation of trustworthy distributed-consistency testing in CI.
