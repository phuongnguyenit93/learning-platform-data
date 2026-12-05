# Verifying That an Event Is Published Exactly Once

## 1. What Does "Exactly Once" Refer To?

In a Spring Modulith application, a common requirement is that **each valid business state transition publishes exactly one corresponding event**. For example, when an order transitions from `CREATED` to `COMPLETED`, the `orders` module should publish one `OrderCompleted`. If a user resends a request or the service is invoked repeatedly, the system should not publish additional `OrderCompleted` events for the same completion.

However, the statement "the event is published once" can be interpreted at three distinct layers:

| Layer | Verification question | Appropriate technique |
| --- | --- | --- |
| **Publication at the source** | Did the use case call publish for **one** `OrderCompleted` for this transition? | `@ApplicationModuleTest` + `PublishedEvents`, unit tests with a mock publisher. |
| **Tracking / delivery to listeners** | When multiple transactional listeners exist, is each publication recorded and tracked properly? | Integration tests with Event Publication Registry and database. |
| **Business effect at consumers** | Even if an event is redelivered or retried, does the listener update data / send external requests only the allowed number of times? | Integration tests, unique constraints, idempotency keys, checking final data. |

These three layers are **not equivalent**. An event published once yet redelivered to a listener after an error can still run the consumer multiple times. Conversely, an idempotent listener might write only one record even if the producer accidentally published two events. Therefore, tests must make clear which layer they are protecting.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is to build proficiency in verifying architectural boundaries with `ApplicationModules`, testing module behavior with `@ApplicationModuleTest`, testing events/databases, and integrating checks into CI quality gates. This lesson focuses on **publication counts at the source**, then broadens out to prevent confusion with exactly-once delivery.

### After This Lesson, You Can

1. Write assertions that accurately count events by **event type and business key** using `PublishedEvents`.
2. Test single-call, repeated-call, invalid-condition, and multi-order scenarios.
3. Guard single-event emission per state transition using business guards, transactions, and concurrency strategies.
4. Distinguish "published" from "transaction committed" and "listener succeeded."
5. Test listener idempotency when a publication is reprocessed.
6. Integrate architecture tests, publisher module tests, and integration tests into CI quality gates.

## 2. Example Model: One Event per Order Completion

Assume the application has root package `com.example.shop`. Under Spring Modulith's default module detection, direct sub-packages `orders` and `notifications` are application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── OrderCompleted.java
│   │   └── package-info.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderJpaRepository.java
└── notifications
    ├── OrderCompletedListener.java
    └── package-info.java
~~~

Business requirements:

- A new order starts in an incomplete state.
- The first `complete(orderId)` call transitions the state to completed and publishes **one** event.
- Subsequent calls with the same `orderId`, if the order is already completed, perform no new transition and **publish no new event**.
- For a nonexistent `orderId`, the use case fails with an error and publishes no `OrderCompleted`.
- Two different orders completing validly produce **one event each**, totaling two events.

~~~mermaid
flowchart TD
    A["orders.complete(orderId)"] --> B{"Order exists?"}
    B -->|"No"| E["Throw error; do not publish"]
    B -->|"Yes"| C{"Already COMPLETED?"}
    C -->|"Yes"| F["Return; do not publish again"]
    C -->|"No"| D["Transition state"]
    D --> G["publishEvent(OrderCompleted)"]
    G --> H["Transaction commits"]
~~~

The diagram shows a simple business path. If the transaction fails after `publishEvent` was invoked, an event-counting test might still observe that publish call; this **does not mean the order state committed**.

### 2.1. The Event Payload Should Uniquely Identify the Event

File `orders/events/OrderCompleted.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderCompleted {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

The three fields have distinct meanings:

- `orderId`: business key allowing filtering of events belonging to **one order**.
- `eventId`: identifier of a **business event emission**; if a consumer receives the same event again, this value must remain unchanged.
- `occurredAt`: timestamp when the source created the event; not proof that a listener processed it.

Do not generate a fresh `eventId` on **each redelivery** inside a listener. A retried message must retain its event identity so consumers can detect it was already processed.

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The named interface exposes the event type as part of the `orders` module's API. Publishing events frees `orders` from calling `notifications`'s internal services directly, though the receiving module still depends on the exposed `OrderCompleted` type.

## 3. Preventing Duplicate Publication in Business Logic

Counting one event in a test only verifies current behavior. To **prevent duplicate emissions on repeated service calls**, clear business rules are required.

### 3.1. Entity Managing State Transitions

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private boolean completed;

    protected OrderEntity() {} // Constructor for JPA.

    public OrderEntity(UUID id) {
        this.id = Objects.requireNonNull(id);
    }

    public boolean completeIfNeeded() {
        if (completed) {
            return false;
        }
        completed = true;
        return true;
    }
}
~~~

`completeIfNeeded()` returns `true` **only when a state transition occurs**. Never let a service publish events unconditionally and expect listeners to deduplicate every scenario.

### 3.2. Locking Repository Reads When Concurrent Calls Must Be Prevented

File `orders/internal/OrderJpaRepository.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;
import java.util.UUID;

public interface OrderJpaRepository
        extends JpaRepository<OrderEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from OrderEntity o where o.id = :id")
    Optional<OrderEntity> findByIdForUpdate(@Param("id") UUID id);
}
~~~

`PESSIMISTIC_WRITE` asks the database to lock the target row during an active transaction. Two completion requests for the **same order** cannot simultaneously read an incomplete state and both publish events, provided every relevant code path follows the same locking strategy, transactions are active, and the database actually supports the lock. In other systems, you might use optimistic locking with proper retries, conditional updates, or idempotency keys.

Note that `OrderJpaRepository` is `public` in Java so the service can import it, yet it still resides in an **internal package of the `orders` module**; other modules must not import it.

### 3.3. Service Publishes Only When the Transition Succeeds

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderCompleted;
import com.example.shop.orders.internal.OrderJpaRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.NoSuchElementException;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderJpaRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderJpaRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        var order = orders.findByIdForUpdate(orderId)
                .orElseThrow(() ->
                        new NoSuchElementException("Order not found"));

        if (!order.completeIfNeeded()) {
            return; // Already completed: do not publish a new event.
        }

        // JPA dirty checking persists entity changes on commit.
        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()));
    }
}
~~~

This code relies on **JPA managed entities** and real transactions. `@Transactional` applies when invoked via the Spring proxy. Tests require a datasource, transaction manager, JPA schema, and the corresponding Spring Modulith test dependencies.

**Why not move `publishEvent` outside the `if`?** Because every repeated API call would emit another event with no new business fact. **Why does locking matter?** Because an `if (completed)` guard alone does not protect against two concurrent transactions reading stale data; a race condition could cause both to publish.

When using distributed databases, failure retries, optimistic locking, or `UPDATE ... WHERE completed=false` queries, concurrency protection designs vary; verify the exact transaction semantics of your system.

## 4. Verifying Single Publication with @ApplicationModuleTest

Spring Modulith provides `PublishedEvents` to observe events emitted during a module test. Place the test in package `com.example.shop.orders` so `@ApplicationModuleTest` bootstraps the `orders` module:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderCompleted;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;
    @Autowired OrderJpaRepository repository;

    @Test
    void publishesOneOrderCompletedForFirstTransition(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        repository.saveAndFlush(new OrderEntity(id));

        orders.complete(id);

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, id))
                .hasSize(1);
    }

    @Test
    void repeatedCallDoesNotPublishAnotherEvent(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        repository.saveAndFlush(new OrderEntity(id));

        orders.complete(id);
        orders.complete(id);

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, id))
                .hasSize(1);
    }

    @Test
    void unknownOrderDoesNotPublishCompletedEvent(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();

        assertThatThrownBy(() -> orders.complete(id))
                .isInstanceOf(java.util.NoSuchElementException.class);

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, id))
                .isEmpty();
    }

    @Test
    void countsOneEventPerOrderWhenTwoOrdersComplete(
            PublishedEvents events) {
        UUID first = UUID.randomUUID();
        UUID second = UUID.randomUUID();
        repository.saveAndFlush(new OrderEntity(first));
        repository.saveAndFlush(new OrderEntity(second));

        orders.complete(first);
        orders.complete(second);

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, first))
                .hasSize(1);
        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, second))
                .hasSize(1);
        assertThat(events.ofType(OrderCompleted.class))
                .hasSize(2);
    }
}
~~~

### 4.1. Which Assertion Actually Proves "Once"?

The core assertion is:

~~~java
assertThat(events.ofType(OrderCompleted.class)
        .matching(OrderCompleted::orderId, id))
        .hasSize(1);
~~~

- `events.ofType(OrderCompleted.class)` selects only events of the target type.
- `matching(OrderCompleted::orderId, id)` filters to **the order under test**, avoiding miscounting events from other orders.
- `hasSize(1)` fails if zero events or **two or more matching events** were published.

Never write only `isNotEmpty()`: both one and multiple events pass that assertion. Nor should you rely solely on `ofType(...).hasSize(1)` in a test involving multiple orders, since events for unrelated orders are not what you intend to assert.

### 4.2. Why Must You Test Repeated Calls?

A test that "calls once and sees one event" **fails to catch** this bug:

~~~java
@Transactional
public void complete(UUID id) {
    var order = orders.findByIdForUpdate(id).orElseThrow();
    order.completeIfNeeded();

    // Bug: publishes an event even if the order was already completed.
    events.publishEvent(new OrderCompleted(
            UUID.randomUUID(), id, Instant.now()));
}
~~~

The first call still emits one event, so happy-path tests pass. A test calling `complete(id)` **twice** and asserting a total count of one catches this regression.

If the domain allows completing an order multiple times after **reopening the order**, the requirement shifts from "one event per order ID forever" to **one event per valid state transition**. In that case, include a `transitionId`, version, or another correlation key in the payload to test the lifecycle accurately instead of hardcoding the wrong business constraint.

### 4.3. Inspecting Event Fields Instead of Only Counting

Counting one event does not guarantee the payload is valid. Add AssertJ checks:

~~~java
assertThat(events.ofType(OrderCompleted.class)
        .matching(OrderCompleted::orderId, id))
        .singleElement()
        .satisfies(event -> {
            assertThat(event.eventId()).isNotNull();
            assertThat(event.occurredAt()).isNotNull();
        });
~~~

`singleElement()` both asserts that exactly one matching element exists and lets you validate the payload. For domains carrying version or status fields, assert those fields as well.

## 5. Counting a Publication Does Not Mean the Transaction Committed

Suppose code publishes an event **inside a transaction** and the transaction then rolls back:

~~~java
transactions.executeWithoutResult(status -> {
    publisher.publishEvent(new OrderCompleted(
            UUID.randomUUID(), orderId, Instant.now()));
    status.setRollbackOnly();
});
~~~

The `publishEvent` call **occurred**, so an observer capturing events at publish time can still count it. Yet data changes in the source transaction rolled back, and a `@TransactionalEventListener(AFTER_COMMIT)` will **not be invoked**.

Therefore, clarify what each assertion proves:

| Assertion | What it proves | What it does not prove |
| --- | --- | --- |
| `PublishedEvents` has one event | The use case made **one matching publish call** in the test. | That the source transaction committed or listeners succeeded. |
| Checking order status in the DB after service returns | Persistence result of the current call's transaction. | Whether the event was durably recorded for listeners. |
| Event Publication Registry has a publication for target | A delivery tracking record exists for the listener. | That external side effects executed exactly once. |
| Listener has a processing record with unique key | Consumer recorded a marker in its database. | That external email/API calls were never duplicated on mid-flight crashes. |

Do not annotate the **entire test class** in Section 4 with `@Transactional` if your goal is for each `orders.complete(id)` call to run and commit in its own transaction. Spring Test may wrap the test in an outer transaction that rolls back at the end; in that setup, the service's transaction typically joins the test transaction and no real commit happens between calls.

If you need to explicitly test commits and rollbacks, write a separate test **without an enclosing test transaction**, using `TransactionTemplate` or `TestTransaction` with explicit commit control.

### 5.1. Using TransactionTemplate to Illustrate the Two Phases

This snippet belongs in a test configured with `PlatformTransactionManager`, `ApplicationEventPublisher`, and `PublishedEvents`. It confirms that **a publish call is observed even when rolled back**:

~~~java
@Test
void publishingBeforeRollbackIsStillAnAttempt(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    var transaction = new TransactionTemplate(transactionManager);

    transaction.executeWithoutResult(status -> {
        publisher.publishEvent(new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()));
        status.setRollbackOnly();
    });

    assertThat(events.ofType(OrderCompleted.class)
            .matching(OrderCompleted::orderId, orderId))
            .hasSize(1);
}
~~~

This is an **additional example**, not a complete test class: beans and imports must be declared. This outcome is not a framework bug. `PublishedEvents` answers "how many times was publish called during the test," whereas rollback/commit is a separate measurement.

For durable post-commit publication requirements, use integration tests with the registry/persistence and real listeners; `PublishedEvents` alone is insufficient.

## 6. Concurrent Calls: Sequential Tests Do Not Protect Against Race Conditions

This bug occurs when code checks a status guard **without locking or concurrency control**:

~~~text
Transaction A                  Transaction B
Read completed=false           Read completed=false
Check: needs completion        Check: needs completion
Set completed=true             Set completed=true
publish OrderCompleted         publish OrderCompleted
COMMIT                         COMMIT
=> Can emit two events for a single logical state transition.
~~~

A test calling `orders.complete(id)` twice **sequentially** will still pass, because the second call sees the already-completed state. To catch concurrency bugs, you need an integration test executing two calls truly in parallel.

**How to build a meaningful concurrency test:**

1. Insert an order in a real test database with `completed=false`.
2. Start two threads behind a synchronization gate such as `CountDownLatch` so they concurrently call `orders.complete(sameId)`.
3. Ensure each call goes through the Spring service proxy in its **own transaction**; do not run both inside an outer test transaction.
4. Wait for both threads via `Future.get`/timeout and assert exceptions according to the expected policy.
5. Assert the database has one completed order and that recorded events for **the same transition** do not exceed one. Use a durable listener marker, outbox/registry, or synchronized counter; do not assume `PublishedEvents` captures every event from arbitrary background threads under the same test scope.
6. Run the test on a database engine supporting the expected production locking/isolation behavior; H2 or mock repositories may not accurately reflect PostgreSQL/MySQL lock behavior.

In the Section 3 example, `PESSIMISTIC_WRITE` serializes the two transactions accessing the same row. The second transaction reads the state after the first commits, then returns without publishing again.

If using optimistic locking, one call may fail due to conflict. Define how retries behave; retries must not emit a second event for an already-completed transition. Note that tests counting publications **before commit** may observe rolled-back attempts; to assert **durable post-commit events**, check the registry/outbox alongside business state.

## 7. One Event, Multiple Targets: Do Not Confuse Registry Publication Counts

Suppose `orders` publishes **one** `OrderCompleted`, with two listeners:

~~~java
// Module inventory
@ApplicationModuleListener
void on(OrderCompleted event) {
    // Update inventory.
}

// Module notifications
@ApplicationModuleListener
void on(OrderCompleted event) {
    // Send notification.
}
~~~

If the Event Publication Registry is configured with persistence and both listeners are in the application context, there can be **two target publications** for the same business event. This is expected behavior:

~~~mermaid
flowchart LR
    S["orders.complete(id)"] --> E["1 OrderCompleted"]
    E --> R["Event Publication Registry"]
    R --> P1["Publication #1: inventory"]
    R --> P2["Publication #2: notifications"]
    P1 --> C1["COMPLETED"]
    P2 --> C2["Incomplete / needs reprocessing"]
~~~

**Do not use registry row counts to assert how many times the service called publish.** One event with multiple targets creates multiple publications. Conversely, when a target is absent from the test context, the registry may create no publication for it even though the service published the event.

Proper testing separates responsibilities:

- In the **source module**, `@ApplicationModuleTest` + `PublishedEvents` verifies the count of events emitted for a business key.
- In **integration tests** with real listeners and the registry, verify per-target publications, completed/incomplete status, and event deserialization after commit.
- In **receiving modules**, test the business side effects of each listener, including duplicate processing.

The registry tracks publications and provides recovery when configured; it **does not promise "exactly once" across every layer**. Listeners can be invoked again after errors or restarts; callback execution counts can exceed the number of times the event was originally published.

## 8. Consumers Must Be Idempotent If Events Can Be Reprocessed

Consider `OrderCompleted(eventId, orderId, ...)`. If a listener finishes processing yet the process crashes before the registry marks the publication completed, the system may resubmit the publication and the listener receives **the same event again**.

A common strategy is storing `eventId` in the same transaction as the receiving module's database changes.

### 8.1. Example: Persisting a Processing Marker

File `notifications/ProcessedEvent.java`:

~~~java
package com.example.shop.notifications;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import java.util.UUID;

@Entity
class ProcessedEvent {

    @Id
    private UUID eventId;

    protected ProcessedEvent() {}

    ProcessedEvent(UUID eventId) {
        this.eventId = eventId;
    }
}
~~~

File `notifications/ProcessedEventRepository.java`:

~~~java
package com.example.shop.notifications;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface ProcessedEventRepository
        extends JpaRepository<ProcessedEvent, UUID> {}
~~~

File `notifications/OrderCompletionHandler.java`:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderCompleted;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCompletionHandler {

    private final ProcessedEventRepository processed;
    private final NotificationLogRepository logs;

    OrderCompletionHandler(ProcessedEventRepository processed,
                           NotificationLogRepository logs) {
        this.processed = processed;
        this.logs = logs;
    }

    @Transactional
    public void handle(OrderCompleted event) {
        if (processed.existsById(event.eventId())) {
            return;
        }

        // Persist business outcome and processing marker in the same transaction.
        logs.save(new NotificationLog(event.orderId()));
        processed.save(new ProcessedEvent(event.eventId()));
    }
}
~~~

`NotificationLogRepository` and `NotificationLog` are sample components of the `notifications` module to implement against a real database. The example illustrates the **sequential path**: after the first success, reprocessing the same `eventId` does not write another log entry.

**Concurrency limitation:** Two concurrent transactions may both see `existsById=false` before either inserts the marker. Rely on a unique constraint (the `eventId` primary key), a transaction enclosing both the business update and the marker, and proper constraint/rollback handling so duplicate side effects never commit. For sending emails or calling external APIs, database transactions **do not automatically roll back** external side effects; use provider-side idempotency keys or an appropriate outbox/dispatch design.

### 8.2. Transactional Listener in Spring Modulith

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    private final OrderCompletionHandler handler;

    OrderCompletedListener(OrderCompletionHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        handler.handle(event);
    }
}
~~~

`@ApplicationModuleListener` provides transactional listener, asynchronous execution, and new-transaction semantics in Spring Modulith. Calling a `@Transactional` service with default `REQUIRED` propagation typically joins the active listener transaction; verify against your actual transaction configuration. The `notifications` module should only import event types from `orders`'s public API, never internal repositories from the source module.

File `notifications/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.notifications;
~~~

### 8.3. Testing Duplicate Handling in the Consumer

In an integration/module test with `OrderCompletionHandler` and a database:

~~~java
@Test
void processingSameEventTwiceCreatesOneLog() {
    UUID id = UUID.randomUUID();
    var event = new OrderCompleted(
            UUID.randomUUID(), id, Instant.now());

    handler.handle(event);
    handler.handle(event); // Retry of the same eventId.

    assertThat(logs.countByOrderId(id)).isEqualTo(1);
    assertThat(processed.existsById(event.eventId())).isTrue();
}
~~~

This is an **illustrative test snippet**: you need test fixtures, injected `handler`, `logs`, `processed`, JUnit/AssertJ/Java imports, and `countByOrderId` on the repository. Assert business record counts **alongside** the idempotency marker; asserting only the marker does not prove side effects were not duplicated.

Consumer deduplication tests do not replace producer tests. A producer could accidentally emit two events with **two different `eventId` values** for the same `orderId`; a consumer deduplicating solely by `eventId` would treat them as two valid events. Thus, you need both **business guards at the producer** and **idempotency at the consumer**.

## 9. Verifying Module Boundaries with ApplicationModules

In Spring Modulith, using events does not mean all dependencies vanish. `notifications` imports `OrderCompleted` from `orders.events`, so the `events` package must be part of the exposed API, and the receiving module's `allowedDependencies` must permit it.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches architectural dependency violations checked by Spring Modulith, such as `notifications` importing an implementation class in `orders.internal` or introducing invalid module cycles.

**Never infer that passing the architecture test means the event is published once.** `verify()` inspects dependency structure; it does not execute `OrderService.complete`. Conversely, a passing `PublishedEvents` test does not automatically prove listener modules only use public APIs. The two test groups complement each other.

## 10. Anti-Patterns That Make Event Counts Wrong or Weak

### 10.1. Checking Only That at Least One Event Exists

~~~java
// Too weak: two or three events still pass.
assertThat(events.ofType(OrderCompleted.class)).isNotEmpty();
~~~

If the requirement is **exactly one** event for the current order, filter by `orderId` and assert `hasSize(1)`.

### 10.2. Testing Only the First Single Call

~~~java
orders.complete(id);
assertThat(events.ofType(OrderCompleted.class)
        .matching(OrderCompleted::orderId, id)).hasSize(1);
~~~

This test is useful, yet does not prove idempotency. Add a **repeated-call** test to catch re-emission when the entity is already `completed`.

### 10.3. Counting All Events of That Type Across the Entire Test Suite

If tests share a context, data, or non-isolated listeners, counting all `OrderCompleted` events without filtering by ID causes flaky failures. Generate a fresh `UUID` per test, filter strictly on business keys, and clean up database fixtures as needed.

Spring Modulith's `PublishedEvents` observes events within a single test's scope; it is not a replacement for durable persistence or cross-thread counters in concurrency tests.

### 10.4. Using Registry Row Counts to Count Publish Calls

One event with multiple transactional listeners creates multiple publications, one per target. Row counts do not equal `publishEvent` call counts.

### 10.5. Asserting Async Callbacks Immediately

~~~java
orders.complete(id);
assertThat(notificationLogs.countByOrderId(id)).isEqualTo(1);
~~~

With `@ApplicationModuleListener`, the callback may run later on another executor. Immediate assertions can be flaky. Wait on conditions using Spring Modulith's `Scenario` API or Awaitility if included in the project:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(notificationLogs.countByOrderId(id))
                        .isEqualTo(1));
~~~

This is an integration-test assertion snippet. For deduplication verification, also replay the event / trigger retry and assert side effects do not increase.

### 10.6. Deduplicating Only with an In-Memory Collection

~~~java
private final Set<UUID> processed = ConcurrentHashMap.newKeySet();
~~~

In-memory state in a single instance fails across restarts or multiple replicas. An in-memory cache can optimize lookups, yet business deduplication decisions require a consistent, durable mechanism.

### 10.7. Swallowing Listener Exceptions and Treating Them as Completed

~~~java
@ApplicationModuleListener
void on(OrderCompleted event) {
    try {
        externalService.call(event);
    } catch (Exception ignored) {
        // Wrong if you want the registry to treat this as failed for retry.
    }
}
~~~

If a listener returns normally, infrastructure may mark the publication completed even though the side effect failed. Rather than ignoring exceptions, handle errors per policy, classify retryable errors, and ensure the registry and monitoring reflect actual outcomes.

## 11. Suggested CI Test Matrix

| Test | Scenario | Primary assertion |
| --- | --- | --- |
| **Module publication test** | Complete a new order. | `PublishedEvents` has exactly one `OrderCompleted` matching `orderId`. |
| **Idempotent command test** | Call `complete(id)` twice sequentially. | Total events for that ID remains one. |
| **Negative-path test** | Order does not exist or business rule rejects it. | Zero matching `OrderCompleted` events. |
| **Multiple-aggregate test** | Complete two distinct orders. | One event per order, two events total. |
| **Concurrent-transition test** | Two transactions complete the same order concurrently. | Only one transition commits; durable event count matches policy. |
| **Commit/rollback test** | Publish inside a transaction and roll back. | Separates publish calls from durable publications and `AFTER_COMMIT` side effects. |
| **Consumer idempotency test** | Same `eventId` is processed twice. | One final business data outcome. |
| **Registry integration test** | One event has two targets. | Per-target publications, independent completion, accurate target retry. |
| **Architecture test** | Module dependencies change. | `ApplicationModules.verify()` catches unauthorized internal access. |

Run these tests in your project's CI quality gate. For example, use the Gradle/Maven `test` task with real database integration where needed. Lock/concurrency tests should run against a database with production-equivalent transaction semantics; mocks or embedded databases may not reproduce real race conditions.

**Do not claim "exactly once delivery" from a single `hasSize(1)` assertion.** That check proves something narrower and valuable: exactly one matching event was published in that use case/test. Exactly-once effects at consumers require additional guarantees.

## 12. Scenario Exercise

The `payment` module has this API:

~~~java
@Transactional
public void capture(UUID paymentId) {
    Payment payment = repository.findById(paymentId).orElseThrow();
    payment.markCaptured();
    publisher.publishEvent(new PaymentCaptured(
            UUID.randomUUID(), paymentId));
}
~~~

A UI calls `capture(paymentId)` twice because the first request timed out. Two transactional listeners exist: `ledger` posts an accounting entry and `receipt` sends an invoice.

**Questions:**

1. Will a test that calls `capture` once and asserts `PublishedEvents.hasSize(1)` catch duplicate publication on retry?
2. Is a state guard or transaction lock needed on `Payment`?
3. If the producer truly emits one event yet two listeners exist, how many publications can appear in the registry?
4. If `receipt` already sent the email yet the registry did not mark completion, could the email be sent again?
5. Which test proves **published once**, and which test proves **posted to ledger once**?
6. What role does `ApplicationModules.verify()` play in this scenario?

**Suggested Answers:**

1. No. A single-call happy-path test does not cover retry calls. Call `capture(paymentId)` repeatedly and assert the total matching events equals one.
2. Yes. Checking a `CAPTURED` state guard and handling concurrency prevents two transactions from both emitting events for a single business transition.
3. There can be **two publications**, one per transactional listener, even though only one business event was published.
4. Yes. A redelivery can run the listener again; an idempotency key / durable processing marker or provider-side deduplication is needed.
5. `@ApplicationModuleTest` + `PublishedEvents` in `payment` verifies publication at the source. An integration test in `ledger` reprocessing the same `eventId` verifies non-duplicated accounting effects.
6. `verify()` checks that `ledger` and `receipt` depend only on `payment`'s exposed event API and do not import internal repositories/services from the source module.

## 13. Checklist for Verifying Single Event Publication

- [ ] Clearly define whether "once" means **per request**, **per order ID**, **per state transition**, or **per event ID**.
- [ ] The use case has a guard preventing duplicate publication when the business state is already reached.
- [ ] A concurrency strategy is in place for parallel calls: pessimistic/optimistic locking, conditional update, or idempotency key.
- [ ] `@ApplicationModuleTest` invokes the real use case; `PublishedEvents` filters by **exact type and business key**.
- [ ] Use `hasSize(1)` or `singleElement()` rather than just `isNotEmpty()`.
- [ ] Tests cover repeated calls, rejection paths, and multiple aggregates.
- [ ] Distinguish `publishEvent` invocation from a committed transaction.
- [ ] If using Event Publication Registry, account for one event creating multiple publications across listener targets.
- [ ] Consumers handle reprocessing of the same event idempotently; test both markers and side effects.
- [ ] Async tests use condition-based waits; concurrency tests use real transactions/databases.
- [ ] Event types belong to public APIs and module dependencies are checked by `ApplicationModules.verify()`.
- [ ] Module tests, integration tests, and architecture tests are integrated into CI.

**Conclusion:** To prove **a state transition publishes exactly one event**, execute the business operation and filter `PublishedEvents` by event type and business identifier, then assert **exactly one**. Complement this with repeated-call, transaction, and concurrency tests to prevent duplicate publication at the source. When the requirement is **exactly-once business processing at listeners**, test idempotency and final data state separately, because retry mechanisms alone do not produce exactly-once effects.
