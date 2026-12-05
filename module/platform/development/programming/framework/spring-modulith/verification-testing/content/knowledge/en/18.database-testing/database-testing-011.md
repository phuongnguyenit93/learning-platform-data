# Waiting for Transaction Commit Before Observing Events

A test invokes `inventory.reserve(...)`, observes `StockReserved` in `PublishedEvents`, and concludes Fulfillment received and processed the reservation. That conclusion can be false: **an event being published** does not mean **the transaction holding the data change committed**, nor does producer commit mean **an asynchronous consumer finished**.

This lesson directly answers: **which checkpoint must we wait for, how do we observe it, and how do we write tests without false greens?** We verify three distinct checkpoints with runnable tests: *publish → commit → consumer side effect*. This belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events/databases/integration, and wiring these checks into CI quality gates.

> **Practical rule:** When asking “did the consumer process a business change successfully?”, **let the producer transaction genuinely commit**, await the consumer's post-processing condition, and assert on durable data/side effects. Never substitute a single assertion that an event was published for those two steps.

## 1. Three Checkpoints That Must Be Measured Separately

Suppose Inventory saves a reservation and emits `StockReserved`; Fulfillment creates a picking task from the event.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant I as Inventory service
    participant DB as PostgreSQL
    participant E as Spring event bus
    participant F as Fulfillment listener
    T->>I: reserve(command)
    I->>DB: BEGIN + UPDATE + INSERT reservation
    I->>E: publish StockReserved
    Note over E: Checkpoint 1: publication
    I->>DB: COMMIT
    Note over DB: Checkpoint 2: producer committed
    E-->>F: dispatch AFTER_COMMIT
    F->>DB: BEGIN + INSERT picking_task + COMMIT
    Note over F,DB: Checkpoint 3: consumer persisted
    I-->>T: receipt (depends on dispatch mode)
    T->>DB: poll by reservationId
```

The diagram depicts **causal ordering**, not a fixed interleaving between async callbacks and when the service proxy returns. With a synchronous post-commit listener, the callback may execute during commit processing before the caller receives a return value; with an async `@ApplicationModuleListener`, the consumer may begin **only after the service returned**.

| Checkpoint | Proper way to observe | What it **does not** prove yet |
| --- | --- | --- |
| **1. Publish** | `PublishedEvents`, test event publisher, or recording listener | Producer transaction committed |
| **2. Producer commit** | Call `@Transactional` service outside test transaction and read DB afterward; or commit `TransactionTemplate` explicitly | Async listener persisted its result |
| **3. Consumer commit** | Poll consumer table/read model or a reliable completion signal matching `reservationId` with timeout | Every other consumer finished too |

**You do not “wait for commit” using `sleep`.** Either control the transaction boundary directly or wait for an **observable committed postcondition**.

## 2. When Is an Event Listener Actually Invoked?

Distinguish three styles:

```java
@EventListener
void onPublished(StockReserved event) { ... }
```

`@EventListener` with the default synchronous multicaster can run immediately when the publisher calls `publishEvent`, **before commit**. If the multicaster/event infrastructure is configured asynchronously, execution timing depends on that config. This annotation **does not bind the callback to commit**.

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void onCommitted(StockReserved event) { ... }
```

`@TransactionalEventListener` fires only at the specified phase of a compatible transaction; default `fallbackExecution = false` means events published **without an active transaction** are ignored. `AFTER_COMMIT` runs **after a successful commit**, not “after the publisher called publish.”

```java
@ApplicationModuleListener
void onCommittedAsync(StockReserved event) { ... }
```

Spring Modulith's `@ApplicationModuleListener` combines transactional event listening with asynchronous execution and separate transactions per framework version and config. It is the common choice for inter-module event communication, yet **consumer completion is not guaranteed when the producer service returns**. Integration tests must verify side effects and idempotency.

### 2.1. Phases Are Not Equivalent

| Spring phase | Verification meaning | Key caveat |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction commits | Listener can run and the transaction still roll back or fail at commit |
| `AFTER_COMMIT` | After successful commit | Does not run when the transaction rolls back under matching semantics |
| `AFTER_ROLLBACK` | After rollback | Suits failure/compensation tracking, not successful domain workflows |
| `AFTER_COMPLETION` | After transaction ends, commit or rollback | Must inspect outcome if logic depends on commit vs. rollback |

**Important note:** An `AFTER_COMMIT` callback needing to **persist additional data** must not rely on the finished producer transaction. During the callback phase, producer transaction resources may still sit bound to the thread, yet new writes will not auto-commit durably. When a consumer must write to the DB, open an independent transaction properly via a Spring proxy, or use `@ApplicationModuleListener`'s transaction handling per actual config.

## 3. Core Test: Proving the Callback Has NOT Run Before Commit

First write a test **testing transaction-phase semantics alone**, without needing Inventory services. It explicitly publishes an event inside `TransactionTemplate`, asserts the listener has not seen it **inside** the transaction, and then asserts the listener saw it **after the scope commits**.

### 3.1. Test with a Synchronous Probe and Isolated ID

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(CommitPhaseTests.ProbeConfig.class)
class CommitPhaseTests {

    record ReservationRecorded(UUID id) {}

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired AfterCommitProbe probe;

    @Test
    void eventIsNotObservedByAfterCommitListenerBeforeCommit() {
        UUID id = UUID.randomUUID();
        var template = new TransactionTemplate(transactionManager);

        template.executeWithoutResult(status -> {
            publisher.publishEvent(new ReservationRecorded(id));

            // Event is published, yet the transaction has not committed.
            assertThat(probe.hasSeen(id)).isFalse();
        });
        // executeWithoutResult concluded with a successful commit.
        // This probe is a synchronous listener; no sleep is needed.
        assertThat(probe.hasSeen(id)).isTrue();
    }

    @Test
    void eventIsNotDeliveredToAfterCommitListenerWhenRolledBack() {
        UUID id = UUID.randomUUID();
        var template = new TransactionTemplate(transactionManager);

        template.executeWithoutResult(status -> {
            publisher.publishEvent(new ReservationRecorded(id));
            status.setRollbackOnly();
        });

        assertThat(probe.hasSeen(id)).isFalse();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfig {
        @Bean
        AfterCommitProbe afterCommitProbe() {
            return new AfterCommitProbe();
        }
    }

    static class AfterCommitProbe {
        private final Set<UUID> observed =
            ConcurrentHashMap.newKeySet();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void on(ReservationRecorded event) {
            observed.add(event.id());
        }

        boolean hasSeen(UUID id) {
            return observed.contains(id);
        }
    }
}
```

**Why is this test valuable?**

- Each event gets **its own scenario-specific random ID**; the probe never needs `clear()` on a global list shared across tests.
- `TransactionTemplate` opens a scoped transaction; `executeWithoutResult` ends the transaction when the callback returns.
- The listener is a **synchronous** `@TransactionalEventListener(AFTER_COMMIT)` updating only an in-memory `Set`, cleanly separating phase semantics from consumer DB write transactions.
- The first test separates **pre-commit state** from **post-commit state**.
- The second test proves **rollback never triggers the success callback**.

**Limitation:** This verifies Spring transaction/event infrastructure semantics and the probe, **not** that Inventory saved a reservation or async Fulfillment persisted to the database. Real use-case tests follow in the next sections.

### 3.2. Conditions Making This Test Trustworthy

1. The Spring Test context needs **one unambiguous transaction manager**; with multiple datasources/managers, qualify or target the right one.
2. The transaction manager must support transaction synchronization; the app's PostgreSQL/JPA datasource qualifies when configured properly.
3. Never put `@Transactional` on **the test class** here; we want `TransactionTemplate` controlling the commit point.
4. Never make the probe `@Async` while still asserting immediately after `executeWithoutResult`: async listeners require conditional waiting.
5. If another listener for that event throws or alters transactions, isolate scope/fixtures deliberately—e.g., use a dedicated test event type to isolate phase semantics.

## 4. Trap: `@Transactional` on a Test Holds Back Commit Until the End

In Spring Test, a test annotated with `@Transactional` runs inside a **test-managed transaction** and **rolls back** by default afterward.

```java
@ApplicationModuleTest
@Transactional
class ReservationPublicationTests {

    @Autowired InventoryReservations inventory;

    @Test
    void publishesAReservationEvent(PublishedEvents events) {
        UUID requestId = UUID.randomUUID();
        var receipt = inventory.reserve(
            new ReserveStock("SKU-FIXTURE", 1, requestId)
        );

        assertThat(
            events.ofType(StockReserved.class)
                .matching(event ->
                    event.reservationId().equals(receipt.reservationId())
                )
        ).hasSize(1);
    }
}
```

This assumes `SKU-FIXTURE`, `InventoryReservations`, `ReserveStock`, `StockReserved`, and imports (including `org.springframework.modulith.test.PublishedEvents`) exist. Filtering method signatures may vary slightly across Spring Modulith versions; match your dependency version.

**This test proves one narrow fact:** an event with the expected ID was published. Because the service has `@Transactional(REQUIRED)` and the test already opened an outer transaction, the service **joins the test transaction**. When `inventory.reserve(...)` returns, the physical transaction **has not committed**; Spring Test rolls back at the end by default. `AFTER_COMMIT` listeners never fire because no producer commit ever happened.

### 4.1. `PublishedEvents` Is Not a Commit Receipt

`PublishedEvents` helps verify **event contracts/payloads** in module tests, yet does not prove:

- Producer DB rows committed.
- `AFTER_COMMIT` listeners ran.
- Another module's `@ApplicationModuleListener` was even inside bootstrap scope.
- Async consumers finished.
- The Event Publication Registry recorded/completed the publication per config.

**Never name a test `listenerProcessedAfterCommit` if its assertion only inspects `PublishedEvents`.**

### 4.2. When Should You Keep Rollback Tests?

When verifying that an aggregate emits the right events, data mappings work, or pure module logic behaves properly, rolling-back transaction tests are fast and keep fixtures clean. Simply state the **narrow claim**. Whenever verifying post-commit events, switch to the strategies in Sections 5–7.

## 5. Two Intentional Ways to Move Tests Past Commit

### Approach A — Preferred: No Wrapping Transaction on the Test

```java
@ApplicationModuleTest
class InventoryCommitTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void producerStateIsCommittedWhenServiceReturns() {
        // Given: stock SKU is seeded and committed.
        UUID requestId = UUID.randomUUID();

        var receipt = inventory.reserve(
            new ReserveStock("SKU-FIXTURE", 1, requestId)
        );

        // Once the call through the @Transactional Spring proxy returns
        // WITHOUT an enclosing outer transaction, the service has committed.
        Integer rows = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation
             WHERE reservation_id = ?
            """, Integer.class, receipt.reservationId());
        assertThat(rows).isEqualTo(1);
    }
}
```

This is a **test skeleton**: add fixtures/migrations, cleanup, and real service implementation. Reading via `JdbcTemplate` after the service proxy returns proves producer data is observable in a fresh scope rather than reading uncommitted entities from the test's persistence context.

**Checks to verify:** the bean is Spring-injected and invoked via a transactional proxy; the transaction manager matches the datasource; the service's `@Transactional` is not joining a hidden outer transaction; assertions query the right database.

### Approach B — Deliberate: `TestTransaction` When the Test Is Transactional

```java
@ApplicationModuleTest
@Transactional
class InventoryExplicitCommitTests {

    @Test
    void observesOnlyAfterExplicitCommit() {
        var receipt = inventory.reserve(command);

        // Test-managed transaction is still active.
        assertThat(TestTransaction.isActive()).isTrue();

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Commits right at this checkpoint.

        assertThat(TestTransaction.isActive()).isFalse();

        // Only now assert AFTER_COMMIT callbacks / consumer side effects.
        // For async consumers, still await conditions with a timeout.
    }
}
```

This **excerpt** requires `inventory`, `command`, and importing `org.springframework.test.context.transaction.TestTransaction`. It illustrates the exact commit checkpoint rather than a full test. `TestTransaction` applies only when Spring Test started a test-managed transaction.

`@Commit` or `@Rollback(false)` requests committing **at the end of the test**, so assertions sitting **inside the test method before commit** still cannot observe post-commit effects. `TestTransaction.end()` lets you place the checkpoint explicitly; once committed, end-of-test rollback **cannot** undo committed work.

### 5.1. Data Cleanup Rules Vary by Commit Style

| Test style | Where does commit happen? | Cleanup |
| --- | --- | --- |
| `@Transactional` default rollback | No test-transaction commit | Changes in the same transaction roll back |
| No `@Transactional` on test; service opens tx | Inside the service's transactional proxy | Committed fixtures/side effects need explicit cleanup |
| `TestTransaction.flagForCommit(); end()` | At `end()` | Committed data needs explicit cleanup |
| `@Commit` | When Spring Test ends the test-managed tx | Never rely on end-of-test rollback to clean committed rows |

Never use `@DirtiesContext` as database cleanup: it evicts Spring context caches without deleting committed rows in PostgreSQL.

## 6. Real Example: Inventory Commits Reservation, Fulfillment Saves Picking Task

To verify consumers end-to-end, use a **production** flow and two tables owned by two modules.

```text
com.example.shop
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── InventoryReservationService.java
│       └── persistence/...
└── fulfillment/
    ├── package-info.java
    └── internal/
        └── PickingTaskOnStockReserved.java
```

PostgreSQL migration for the example:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
        CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

This is a minimal schema for **post-commit event testing**. Real projects must use Inventory/Fulfillment production migrations rather than copying a stripped-down test schema missing constraints. `picking_task.reservation_id UNIQUE` serves as an idempotency guardrail for the consumer.

### 6.1. Public Contracts and Events

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(String sku, int quantity, UUID requestId) {}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

```java
// inventory/events/StockReserved.java
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(
    UUID reservationId,
    String sku,
    int quantity
) {}
```

These records illustrate contracts; production needs input validation, quantity bounds, idempotency policies, and business retry rules. Carrying `reservationId` in the event payload allows consumers and tests to correlate a single scenario accurately.

### 6.2. Producer Service with a Real Transaction Boundary

```java
// inventory/internal/InventoryReservationService.java
@Service
class InventoryReservationService implements InventoryReservations {

    private final StockRepository stocks;
    private final ReservationRepository reservations;
    private final ApplicationEventPublisher events;

    InventoryReservationService(
        StockRepository stocks,
        ReservationRepository reservations,
        ApplicationEventPublisher events
    ) {
        this.stocks = stocks;
        this.reservations = reservations;
        this.events = events;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        int affected = stocks.decrementIfEnough(
            command.sku(), command.quantity()
        );
        if (affected != 1) {
            throw new InsufficientStock(command.sku());
        }

        UUID id = UUID.randomUUID();
        reservations.save(new ReservationRow(
            id, command.requestId(),
            command.sku(), command.quantity()
        ));
        events.publishEvent(new StockReserved(
            id, command.sku(), command.quantity()
        ));
        return new ReservationReceipt(id);
    }
}
```

This **illustrative service class** requires `StockRepository`, `ReservationRepository`, `ReservationRow`, `InsufficientStock`, and imports in a real project. `decrementIfEnough` executes conditional SQL inside the transaction to prevent overselling. Key observations:

- `events.publishEvent(...)` executes **inside** the service transaction.
- `save(...)` and publication **are not commits**.
- If the transaction later rolls back on an exception or constraint, `AFTER_COMMIT` callbacks **do not** process that event.
- When invoked through the Spring proxy from a test **with no outer transaction**, the service's transactional boundary finishes before returning success to the caller.

Place `@Transactional` on public methods invoked through the Spring bean; avoid `this.reserve(...)` self-invocations that bypass proxy interception under standard proxy mode.

### 6.3. Consumer in Another Module with Its Own Transaction

```java
// fulfillment/internal/PickingTaskOnStockReserved.java
@Component
class PickingTaskOnStockReserved {

    private final JdbcTemplate jdbc;

    PickingTaskOnStockReserved(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(StockReserved event) {
        jdbc.update("""
            INSERT INTO picking_task
              (task_id, reservation_id, sku, quantity)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (reservation_id) DO NOTHING
            """,
            UUID.randomUUID(),
            event.reservationId(),
            event.sku(),
            event.quantity()
        );
    }
}
```

This is a **PostgreSQL consumer sample**; add Spring Modulith imports (`org.springframework.modulith.events.ApplicationModuleListener`), Spring/JDBC, `UUID`, and real beans. `@ApplicationModuleListener` in your Spring Modulith version supports async/separate-transaction transactional event handling; verify active dependencies and event infrastructure configuration.

`ON CONFLICT (reservation_id) DO NOTHING` **avoids duplicate picking tasks** on event redelivery, yet production must also decide what to do if a replayed payload differs in `quantity` or `sku`. Never treat it as an automatic guarantee of exactly-once delivery or immunity to data corruption.

### 6.4. Module Boundaries Stay Intact

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Fulfillment may import the `StockReserved` **event DTO**, never `inventory.internal.ReservationRepository`. **Picking-task data belongs to Fulfillment**, even though both tables live in the same physical database.

## 7. Integration Test: Awaiting Consumer Conditions After Producer Commit

This is the decisive workflow test. It must bootstrap **both Inventory and Fulfillment**. In a modular monolith, `@SpringBootTest` on the full application is the clear choice; never use `@ApplicationModuleTest(STANDALONE)` on Inventory expecting Fulfillment's listener to exist in the context.

Spring Boot / Testcontainers / Awaitility example:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class StockReservedAfterCommitIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void fulfillmentCreatesTaskAfterReservationCommit() {
        // This test uses a dedicated database/container for this class.
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            sku
        );

        var receipt = inventory.reserve(
            new ReserveStock(sku, 2, requestId)
        );

        // Producer returned cleanly through the transaction proxy:
        // query via JdbcTemplate in a fresh scope, no test @Transactional.
        Integer producerRows = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation
             WHERE reservation_id = ?
            """, Integer.class, receipt.reservationId());
        assertThat(producerRows).isEqualTo(1);

        // Consumer runs asynchronously: succeeds only once the
        // postcondition commits in Fulfillment's owned table.
        await()
            .atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                Integer count = jdbc.queryForObject("""
                    SELECT count(*) FROM picking_task
                     WHERE reservation_id = ?
                    """, Integer.class, receipt.reservationId());

                assertThat(count).isEqualTo(1);
            });
    }
}
```

### 7.1. Conditions Making This Example Meaningful

- Producer–consumer beans/contracts and Flyway/Liquibase migrations from Section 6 are in place.
- Spring Modulith test/events dependencies, PostgreSQL JDBC driver, Spring Boot Testcontainers integration, and a Testcontainers runtime are present.
- **Awaitility** or an equivalent condition-polling utility is in test scope.
- The test has **no** `@Transactional`, because the producer must commit on its own before awaiting the consumer.
- `@SpringBootTest` starts the real Fulfillment listener and event infrastructure; if external services must be stubbed, document clearly what is replaced.
- `@ServiceConnection` is supported by your Spring Boot version; match the PostgreSQL image to production.
- The container/database belongs exclusively to this test class with valid migrations; random IDs avoid colliding with other tests' fixtures.
- If other classes share Spring context caching, coordinate container/context lifecycles so no cached datasource points at a stopped container.

### 7.2. Why Is This Not a `Thread.sleep(...)` Test?

Anti-pattern:

```java
inventory.reserve(command);
Thread.sleep(1000);
assertThat(countPickingTasks()).isEqualTo(1);
```

One second can be unnecessarily slow on fast machines or too short under CI load. It measures elapsed time rather than **whether a business condition completed**. `await().atMost(...).untilAsserted(...)` finishes immediately once data commits and fails with a clear timeout if the consumer never commits.

### 7.3. Never Poll Inside a Fixed Transaction Snapshot

If the test places `@Transactional` on the method or holds a stale JPA persistence-context snapshot, repeated queries may **never observe changes committed by the consumer's transaction** depending on isolation/ORM caching. When polling for consumers, read via `JdbcTemplate` outside any long-lived test transaction, or open a fresh read transaction per poll. Keep engine `READ COMMITTED`/isolation rules in mind.

### 7.4. Poll by Exact ID, Not Whole-Table Counts

```sql
-- False green easily occurs when leftover rows from another test exist:
SELECT count(*) FROM picking_task;

-- Scoped to the exact scenario:
SELECT count(*) FROM picking_task
WHERE reservation_id = :reservationId;
```

Under parallel tests, total picking-task counts say nothing about the specific event just emitted. A correlation ID is essential to both fixtures and assertions.

## 8. Testing Rollback: Success Must Never Follow a Published Event That Rolled Back

A negative test must deliberately construct a case where **an event was published yet the producer transaction rolled back**. Never throw before calling the publisher: that skips testing the listener phase altogether.

### 8.1. Using `TransactionTemplate` for Guaranteed Rollback

```java
@Autowired PlatformTransactionManager txManager;
@Autowired ApplicationEventPublisher publisher;
@Autowired JdbcTemplate jdbc;

@Test
void rolledBackProducerDoesNotCommitReservation() {
    UUID reservationId = UUID.randomUUID();
    String sku = "IT-" + UUID.randomUUID();
    // Seed a SKU if the scenario needs one; fixtures must have explicit owners.

    var tx = new TransactionTemplate(txManager);
    tx.executeWithoutResult(status -> {
        jdbc.update("""
            INSERT INTO stock_reservation
              (reservation_id, request_id, sku, quantity)
            VALUES (?, ?, ?, 1)
            """, reservationId, UUID.randomUUID(), sku);

        publisher.publishEvent(new StockReserved(
            reservationId, sku, 1
        ));

        // Intentionally roll back AFTER publication already occurred.
        status.setRollbackOnly();
    });

    Integer rows = jdbc.queryForObject("""
        SELECT count(*) FROM stock_reservation
         WHERE reservation_id = ?
        """, Integer.class, reservationId);
    assertThat(rows).isZero();
}
```

This is an **integration excerpt**: place it in a test class with full beans/imports, and seed a **committed** `inventory_stock(sku)` prior to `INSERT` to satisfy foreign keys before publishing. A leaner option is publishing `StockReserved` inside the transaction without inserting rows if testing only phase behavior; keep the `INSERT` when also proving producer data rolls back.

### 8.2. Proving the Callback Never Ran: Do Not Rely Only on “Zero Tasks Right Now”

An immediate `countPickingTask = 0` right after rollback can pass even if an async consumer simply hasn't run yet. Stronger verification:

1. Use Section 3's test to prove **synchronously and deterministically** that `AFTER_COMMIT` callbacks never dispatch on rollback.
2. Run a service rollback integration test reading the DB post-transaction to confirm zero committed producer rows.
3. To verify no consumer side effects, place a **probe at a controlled scheduling/dispatch point** or observe over a bounded window under consistent conditions—never treat “0 right away” as absolute proof of future async absence.
4. On infrastructure with a registry/retry loop, verify no valid publication from the rolled-back transaction is replayed by persistence recovery.

Waiting with a timeout reliably verifies the **eventual presence** of a side effect once it arrives; “wait 100ms and see nothing” is weak evidence for **permanent absence**. Separate deterministic phase tests from negative integration tests.

### 8.3. When a Transaction Rolls Back Due to a Commit-Time Error

Some constraints fail **at commit** after the service method returned inside the transaction boundary. Calling the service through a Spring proxy without a test transaction lets the exception surface when the proxy completes. `AFTER_COMMIT` listeners **must never** treat a failed transaction as completed.

To catch this, test real conflicts/constraints and verify transaction rollback, rather than calling `save()` and asserting publication alone.

## 9. `@ApplicationModuleTest` Sees Events Yet May Not Load Consumers

`@ApplicationModuleTest` helps focus on **a single module**, yet having `PublishedEvents` does not mean every listener in the system was bootstrapped.

| Test scope | Suitable assertion | Caution |
| --- | --- | --- |
| `@ApplicationModuleTest` in Inventory, `STANDALONE` | Inventory publishes `StockReserved` with right payload | Fulfillment listener may sit outside context |
| `@ApplicationModuleTest` in listener module with direct deps | Listener and direct dependency contracts load per config | Bootstrapped dependency may lack fixtures/workflows |
| `@SpringBootTest` running full app | End-to-end producer/consumer events, registry, DB | Heavier; needs isolated infrastructure |
| Pure `TransactionTemplate` test with probe | `AFTER_COMMIT`/rollback phases | Does not verify real business producer or consumer |

### 9.1. Two Tests with Different Goals

**Producer contract test:**

```java
@ApplicationModuleTest
class InventoryEventContractTests {

    @Test
    void publishesStockReserved(PublishedEvents events) {
        // Given: dedicated Inventory fixture, prepared beforehand.
        // When: inventory.reserve(...)
        // Then: PublishedEvents contains StockReserved with right reservationId.
    }
}
```

**Consumer integration test:** Use `StockReservedAfterCommitIT` from Section 7, ensuring Fulfillment's listener is bootstrapped, the producer genuinely commits, and `picking_task` is queried from a separate read transaction.

Never switch every producer module test from `STANDALONE` to `ALL_DEPENDENCIES` just to “catch events”: **dependency direction** matters. Fulfillment imports `StockReserved`, meaning the Java dependency runs `fulfillment → inventory::events`, while runtime events flow from Inventory to Fulfillment.

### 9.2. Verifying Boundaries with `ApplicationModules`

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void publishedDependenciesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Declaring `allowedDependencies = "inventory::events"` on Fulfillment blocks importing Inventory's internal repository under closed-module rules. `verify()` **does not automatically prove** transactions commit, events dispatch, or consumers complete. Run the architecture gate alongside event and database tests.

## 10. Event Publication Registry: Waiting for Commit Is Not Guaranteed Delivery

Spring Modulith tracks **event publications** for qualifying listeners via the Event Publication Registry. With persistence and resubmission configured, incomplete publications can replay during recovery.

Trace the lifecycle carefully:

```text
Producer transaction begins
  → save reservation
  → publish StockReserved
  → persist publication state per configured infrastructure
  → COMMIT producer
  → asynchronous listener processes
        ├─ commit picking_task and mark publication complete
        └─ or fail → publication may stay incomplete
                     for retry/resubmission per policy
```

This is a **logical diagram**, not a guarantee of internal SQL order or exact schema across every Spring Modulith version. Exact behavior depends on persistence dependencies, listener registration, and retry/republication policies. **Never** assume adding `@ApplicationModuleListener` alone persists every event to the database.

### 10.1. What to Test When Using the Registry

| Scenario | What to verify |
| --- | --- |
| Producer commits, consumer succeeds | Producer data durable; consumer task exists; publication marked completed per mechanism |
| Producer rolls back after publish | Zero valid publications from failed tx replayed as business successes |
| Consumer throws exception | No false completion mark; publication stays incomplete per policy |
| Restart / resubmit | Incomplete publication replays and eventually completes |
| Same event delivered twice | Only one business side effect (`reservation_id` unique/idempotent) |
| Registry schema wrong/unmigrated | CI catches migration/persistence error loudly instead of skipping silently |

A reliable restart/republication test typically needs an **integration lifecycle test** with a committed DB registry, where the consumer is disabled/faulted in a controlled way and then restarted/resubmitted. A `PublishedEvents` assertion in the same test method cannot verify this.

### 10.2. Idempotency Is Essential When Waiting for Eventual Completion

Suppose the listener commits `INSERT picking_task` yet crashes before marking the publication complete. On retry, the same `StockReserved` arrives again. When a consumer needs at most one task per reservation, enforce an **idempotent business key**:

```sql
CREATE UNIQUE INDEX ux_picking_task_reservation
    ON picking_task(reservation_id);
```

Or `reservation_id` is already `UNIQUE` in Section 6's schema, avoiding redundant indexes. When using `ON CONFLICT DO NOTHING`, verify that **retries never create a second task** and do not silently ignore corrupted differing payloads.

**Waiting for one side effect is insufficient** if redelivery creates duplicates. Quality gates should cover both *eventually one* and *replay still one*.

## 11. Reading Failure Signals: False Greens and False Failures

| Symptom | Common cause | How to verify / fix |
| --- | --- | --- |
| `PublishedEvents` sees event, `picking_task` missing | Test rolled back, listener out of scope, or consumer still running | Check transactions, bootstrap listener, poll with timeout |
| `AFTER_COMMIT` listener never runs | Event published outside tx, tx rolled back, or misconfigured | Check `fallbackExecution`, transaction manager, commit boundary |
| `@Transactional` test ends with zero post-processing | Test-managed tx rolls back by default | Remove wrapping tx or use `TestTransaction.end()` |
| `@Commit` test asserts inside method and still fails | Commit runs at end of test after assertions | Commit explicitly before asserting |
| Service returns, task missing | Async listener still executing | Poll by exact `reservationId` with timeout |
| Task exists in listener yet test misses it | Listener tx uncommitted or test holds stale snapshot/cache | Read in fresh scope; avoid long-lived test transactions |
| `Thread.sleep(1000)` passes intermittently | Timing depends on CI load and scheduler | Await durable DB condition |
| Test counts all picking tasks and gets `1` | Leftover row from earlier test/run | Filter by `reservation_id` or correlation ID |
| `AFTER_COMMIT` runs yet consumer `INSERT` disappears | Callback reused finished producer tx resource | Consumer opens fresh tx via proxy or configured `@ApplicationModuleListener` |
| Asserting “no task” right after rollback | Async consumer might not have run yet (weak negative proof) | Use deterministic phase test; observe integration over bounded window |
| Committed yet listener absent | `STANDALONE` test did not bootstrap Fulfillment | Use `@SpringBootTest` or proper module scope |
| Redelivered event creates two tasks | Missing idempotency / business `UNIQUE` | Unique `reservation_id` + replay test |
| Registry holds old publications | Shared DB lacked isolation/cleanup and retried on restart | Dedicated DB/schema, namespaces, inspect registry lifecycle |
| DB assertions flake in parallel runs | Shared fixture/query keys or whole-table deletes | Unique IDs, scenario-scoped cleanup, or isolated DBs |
| `verify()` passes yet events never arrive | Valid architecture does not guarantee runtime delivery | Full integration tests + logs/metrics |

### 11.1. Ordered Evidence-Based Debugging Sequence

1. **Where was the event published?** Before/outside a transaction or inside a `@Transactional` service?
2. **Was the service called through a Spring bean proxy?** Any `this.method()` self-invocation?
3. **Who owns the transaction?** Test-managed, application service, `TransactionTemplate`, or another resource?
4. **Did a real commit occur?** If the test has `@Transactional`, where is the commit point?
5. **Which phase does the listener use?** `@EventListener`, `AFTER_COMMIT`, or `@ApplicationModuleListener`?
6. **Is the listener bootstrapped?** Which beans are included in the test's module scope?
7. **Is the listener sync or async?** Does it have its own executor, retries, and transaction?
8. **Has the consumer committed?** Do assertions query the right datasource and a fresh transaction?
9. **What is the correlation key?** Exact event/reservation ID or table-wide count?
10. **Are there incomplete/retrying publications?** Are registry persistence and migrations enabled?
11. **Was a listener error swallowed/logged unseen by the test?** Check error handling and observability.
12. **Did cleanup run before the listener finished?** Teardown/`@Sql` may have fired prematurely.

Never increase sleep durations before answering these questions.

## 12. A Small Yet Distinct Acceptance Matrix

| ID | Scenario | Transaction / test setup | Decisive assertion |
| --- | --- | --- | --- |
| E1 | Event published in tx, not yet committed | Open `TransactionTemplate` | `AFTER_COMMIT` probe **has not seen** ID |
| E2 | Producer commits cleanly | End `TransactionTemplate` | Synchronous probe has seen ID |
| E3 | Rollback after publish | `setRollbackOnly()` | `AFTER_COMMIT` probe **never sees** ID |
| E4 | Production service commits reservation | Test **without** `@Transactional` | Producer row exists after service returns |
| E5 | Fulfillment processes event | Full integration context, async listener | `await` task by `reservationId` |
| E6 | Consumer handles duplicates | Replay same event ID | Only one picking task |
| E7 | Consumer fails then retries | Real registry/persistence | Publication stays tracked and completes after retry |
| E8 | Inventory module publishes contract | `@ApplicationModuleTest` | `PublishedEvents` has exact payload |
| E9 | Java boundaries remain intact | No DB needed | `ApplicationModules.verify()` passes |

At minimum, include **E1–E5 + E9** to verify commit checkpoints, adding **E6–E7** whenever retries/registries are used. Tests need not live in a single class or share one bootstrap scope.

## 13. Hands-On Exercise: Placing an Order Creates a Payment Request Only After Commit

A system has:

- `ordering`: creates `SalesOrder` in a transaction and publishes `OrderPlaced(orderId, amount)`.
- `payment`: uses `@ApplicationModuleListener` to create `PaymentRequest` after Ordering commits.
- `OrderPlaced` carries a distinct `orderId`; `PaymentRequest` has a unique key on `orderId`.

Current test:

```java
@ApplicationModuleTest
@Transactional
class OrderingTests {

    @Test
    void createsPayment(PublishedEvents events) {
        ordering.placeOrder(...);
        assertThat(events.ofType(OrderPlaced.class)).hasSize(1);
        // Test is treated as confirming payment was created.
    }
}
```

This test **has not** confirmed Payment was created; the test transaction rolls back by default, Payment may not even be in context, and `PublishedEvents` proves only publication.

### 13.1. Tasks

1. Write a **phase test** using `TransactionTemplate` to publish `OrderPlaced` and assert an `AFTER_COMMIT` probe has not seen the event pre-commit.
2. Commit the transaction; assert the synchronous probe saw the exact `orderId`.
3. Roll back after publishing; assert the probe never sees the failed `orderId`.
4. Write an **application service test** without test-level `@Transactional`, calling Ordering via its Spring proxy and asserting `sales_order` committed.
5. Write a **full integration test** bootstrapping Payment's listener and using Awaitility to await `payment_request` by `orderId`.
6. Deliberately inject an error before Ordering commits; verify zero `sales_order` rows committed and `AFTER_COMMIT` callbacks never dispatched.
7. Re-publish the valid `OrderPlaced` event; assert Payment creates no duplicate second request.
8. If using the Event Publication Registry, fail Payment once, run retry/resubmit, and verify the publication completes.
9. Write `ApplicationModules.verify()` and declare `allowedDependencies = "ordering::events"` on Payment; Payment must not import `ordering.internal.SalesOrderRepository`.
10. Add these tests to CI using dedicated PostgreSQL instances and correlation keys to avoid false greens.

### 13.2. Expected Outcome Flowchart

```mermaid
flowchart TD
    A["OrderPlaced published in transaction"] --> B{"Producer commits?"}
    B -->|"No: rollback"| C["Do not dispatch AFTER_COMMIT"]
    B -->|"Yes"| D["Post-commit listener triggered"]
    D --> E{"Consumer finished?"}
    E -->|"Not yet"| F["Poll/retry per policy with timeout"]
    E -->|"Committed"| G["PaymentRequest for orderId exists"]
    F --> G
    G --> H["Event replay creates no second request"]
```

**Review question:** If `payment_request` does not exist immediately when `ordering.placeOrder(...)` returns, should the test fail right away? **No, if the listener is asynchronous**. In that case await a condition with a timeout. Yet if the timeout expires with nothing persisted, the test must **fail loudly** and investigate listeners/registries—never mark it passing simply because the event was published.

## 14. Verification Checklist Before Claiming an Event Was Handled

- [ ] Clarify whether asserting **publication**, **producer commit**, or **consumer commit**.
- [ ] Use `PublishedEvents` strictly as publication/contract proof, never as a consumer receipt.
- [ ] `AFTER_COMMIT` phase tests use a synchronous probe and an explicit commit point.
- [ ] Rollback tests publish the event **before** rolling back to prove callbacks do not fire.
- [ ] Never place `@Transactional` blindly on tests meant to verify real service commits.
- [ ] When using `TestTransaction`, invoke `flagForCommit()` and `end()` **before** post-commit assertions.
- [ ] Never use `@Commit` with in-method assertions assuming commit has already occurred.
- [ ] Call services via Spring proxies, avoiding bypassed `@Transactional` via self-invocation or `new`.
- [ ] Read producer state via a fresh transaction/connection after commit.
- [ ] `@TransactionalEventListener` uses the right phase, understanding default `fallbackExecution` when no tx exists.
- [ ] `AFTER_COMMIT` consumers writing to the DB open proper separate transactions rather than relying on the producer's finished resource.
- [ ] When using `@ApplicationModuleListener`, verify async/transaction config for your framework version.
- [ ] Consumer tests boot a context containing **real listeners**, not solely the `STANDALONE` producer module.
- [ ] Await side effects with bounded conditional polling (`Awaitility`/polling), never fixed `Thread.sleep`.
- [ ] Each poll can observe consumer-committed rows without being masked by persistence-context caches or long transactions.
- [ ] Filter assertions by `reservationId`/`orderId` instead of counting rows across the whole database.
- [ ] Never conclude “event never processed” from a single immediate `SELECT` returning `0`.
- [ ] Producer fixtures commit data whenever other transactions need to read it.
- [ ] Clean up tests after async workers finish; isolate schemas/databases for integration suites.
- [ ] If enabling the Event Publication Registry, test schema/persistence/retries and incomplete publications.
- [ ] Consumers are idempotent on event replay; unique keys guard business side effects.
- [ ] `ApplicationModules.verify()` runs to block internal imports and invalid dependencies.
- [ ] CI runs phase tests, producer DB tests, consumer integration tests, and architecture gates.
- [ ] When PostgreSQL/Testcontainers runtime is missing, integration gates fail loudly rather than skipping silently.

## 15. Conclusion

**Waiting for transaction commit before observing events** does not mean sleeping a few milliseconds. It means identifying **which guarantee checkpoint** is being verified:

1. **Publication:** an event fired inside a transaction flow—which may still roll back afterward.
2. **Producer commit:** business data committed, making `AFTER_COMMIT` listeners eligible for dispatch.
3. **Consumer completion:** an asynchronous listener processed and committed its side effect; tests must **await an observable postcondition**.

Once these three checkpoints are distinct, Spring Modulith suites stop reporting false greens from `PublishedEvents` alone or false failures from checking consumers prematurely. Use `TransactionTemplate` to prove phases, `@ApplicationModuleTest` to verify module event contracts, full integration tests with PostgreSQL and polling to verify consumers, and `ApplicationModules.verify()` with CI quality gates to protect both architectural boundaries and post-commit behavior.
