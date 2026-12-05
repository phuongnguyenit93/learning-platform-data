# Failures When a Publication Listener Fails

## 1. An Event Was Published Yet a Listener Failed: What Actually Failed?

In a Spring Modulith application, the `orders` module can persist an order and publish `OrderPlaced` within a transaction. The `inventory` module listens to reserve stock; the `notifications` module listens to send a notification. Suppose `orders`'s transaction commits, yet the stock reservation listener throws an exception because its database is temporarily unreachable.

The actual outcome is not "everything rolls back":

- **Source data committed**: the order may already be durably persisted.
- **The `publishEvent` call occurred**: a `PublishedEvents` test can observe the event.
- **One target listener failed**: the inventory reservation likely did not succeed.
- **Other listeners may succeed**: each transactional listener has a separate target publication when using Event Publication Registry.
- **Failed publications must be tracked/recovered** if the system requires reliable event delivery.

This is a critical boundary between the **publishing module's transaction** and the **receiving module's transaction/effects**. A listener failing *after commit* cannot simply force an already-committed source transaction back to its prior state.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, this lesson connects module dependency verification via `ApplicationModules` with `@ApplicationModuleTest`, transactions, databases, Event Publication Registry, and CI quality gates to prevent regressions.

### Learning Objectives

After this lesson, you can:

1. Distinguish failures in `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
2. Determine whether an error happened **before commit** or **after commit** and its effect on the source transaction.
3. Explain pending, completed, failed, and reprocessed publications per target.
4. Write tests simulating a listener throwing an exception to inspect both the source database and incomplete publications.
5. Design strategies for retries, idempotency, timeouts, and non-recoverable errors.
6. Integrate listener-failure tests, module boundary tests, and recovery tests into CI.

## 2. Classifying Errors by Execution Timing

`ApplicationEventPublisher.publishEvent(...)` publishes a Java object to Spring's event infrastructure. It does not open a transaction itself, nor does it guarantee listeners always succeed.

| Listener | When does it run under default configuration? | What happens if it throws an exception? |
| --- | --- | --- |
| Synchronous `@EventListener` | Immediately when the event is dispatched. | Exception typically propagates to the publisher; if inside a transaction and it triggers rollback, the source transaction can roll back. |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Before commit. | Exception can cause commit to fail, rolling back the source transaction. |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit. | Source transaction **already committed**; error does not undo source data. For synchronous listeners, exception may propagate to caller or be handled by infrastructure, depending on configuration. |
| `@ApplicationModuleListener` | Spring Modulith convenience for async transactional event listener with a new transaction. | Failure occurs during async execution; do not assume the `publishEvent` caller receives the exception. The publication may remain needing reprocessing. |

Avoid saying generically "the listener failed so it rolled back" without specifying **which transaction**. For post-commit listeners, database writes in the receiving module typically execute in a new or separate transaction created by annotations/configuration.

### Success and Failure Paths Diagram

~~~mermaid
sequenceDiagram
    participant Client
    participant Order as orders.OrderService
    participant DB as Database
    participant Pub as Event Publisher/Registry
    participant Stock as inventory.Listener
    participant Mail as notifications.Listener

    Client->>Order: place(orderId)
    Note over Order,DB: Source transaction
    Order->>DB: Save order
    Order->>Pub: publishEvent(OrderPlaced)
    Pub->>DB: Persist publication per target listener
    Order->>DB: Source COMMIT
    par Target inventory
        Pub-->>Stock: Deliver event
        Stock->>Stock: Process in separate transaction
        Stock-->>Pub: Throw exception
        Note over Pub,Stock: Publication remains incomplete
    and Target notifications
        Pub-->>Mail: Deliver event
        Mail-->>Pub: Succeed
        Note over Pub,Mail: Publication completed
    end
    Note over Order,DB: Order remains committed
~~~

This diagram is a conceptual model; listeners may execute sequentially or asynchronously depending on annotations and executor setup. Event Publication Registry tracks publications and completion; it is not a broker and does not automatically handle all retries unless a recovery policy is configured.

## 3. How Pre-Commit Errors Differ from Post-Commit Errors

### 3.1. A Regular Listener Can Cause the Source Transaction to Roll Back

~~~java
@Component
class ValidationListener {

    @EventListener
    void on(OrderPlaced event) {
        throw new IllegalStateException("Synchronous listener failed");
    }
}
~~~

If `OrderService.place(...)` calls `publishEvent` inside a transaction, the default multicaster dispatches `@EventListener` synchronously. An unchecked exception from the listener can propagate to `place` and trigger rollback of the source transaction under default `@Transactional` rules.

**Avoid** using synchronous `@EventListener` for work that only makes sense after commit if side effects cannot roll back (sending emails, HTTP calls, writing files). An external side effect could occur right before the source transaction fails.

### 3.2. An After-Commit Transactional Listener Does Not Roll Back a Completed Transaction

~~~java
@Component
class StockListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        throw new IllegalStateException("Inventory database unavailable");
    }
}
~~~

When an event is published in a source transaction that commits successfully, an `AFTER_COMMIT` listener runs **after commit**. A listener exception may surface a technical error to the caller, yet it is **not evidence that the source transaction failed to commit**.

A system must not blindly re-invoke the order placement use case just because the client saw an exception unless idempotency is in place: doing so could create duplicate orders or side effects. Tests must verify **actual database state**, not rely solely on exceptions or HTTP statuses.

### 3.3. @ApplicationModuleListener and Asynchronous Errors

~~~java
@Component
class StockListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservationService.reserve(event.orderId());
    }
}
~~~

`@ApplicationModuleListener` combines transactional handling, async execution, and a fresh transaction via Spring Modulith. If `reservationService.reserve(...)` throws, the exception belongs to event processing; the caller of `orders.place` will not necessarily observe that error because it runs on another thread.

Because processing is asynchronous, **do not assert immediately** that the publication failed or an inventory record was created. Wait on appropriate conditions or use Spring Modulith's `Scenario` support with bounded timeouts in tests.

### 3.4. A Listener Failing Yet Swallowing Exceptions

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservationService.reserve(event.orderId());
    } catch (Exception ex) {
        log.warn("Reservation failed", ex);
        // Normal return -> infrastructure may treat this as succeeded.
    }
}
~~~

This is an **anti-pattern when the registry is expected to record failures for reprocessing**. A listener returning normally may be marked completed even though downstream business logic failed.

You can classify non-retryable errors and route them to an operational queue, but that must be an **explicit business policy**, not a `catch` block silently turning failure into success.

## 4. Event Publication Registry Tracks Failed Targets

Spring Modulith Event Publication Registry records one publication per **matching transactional listener target** when persistence is properly configured. Thus, a single event can yield:

~~~text
OrderPlaced(eventId = E-17)
├── Publication P-1 -> inventory.StockListener     : incomplete / failed
└── Publication P-2 -> notifications.EmailListener : completed
~~~

| Property | Meaning |
| --- | --- |
| **Business event ID** | Event identifier, useful for idempotency; must be explicitly defined in payload if used. |
| **Publication ID** | Identifier of the delivery record to a target, managed by the registry. |
| **Target identifier** | Identity of the destination listener, not automatically a module name. |
| **Completion** | Confirmation that a target listener finished successfully, independent of other targets. |
| **Incomplete / failed** | Publication needing observation, evaluation, and possible reprocessing per version/policy. |

If one listener succeeds, the registry marks only **that target's publication** complete, without completing publications to other listeners. Record status must be understood at the **event + target** level, not just by event type.

### 4.1. Incomplete vs. FAILED Status

`EventPublicationRegistry.findIncompletePublications()` returns publications not yet completed. That set can contain publications waiting in a queue or processing normally; **incomplete does not mean all of them errored**.

Spring Modulith versions with detailed lifecycle states (2.0+) also provide statuses such as:

| Status | Interpretation |
| --- | --- |
| `PUBLISHED` | Publication recorded, awaiting processing. |
| `PROCESSING` | Target has started processing. |
| `COMPLETED` | Listener confirmed successfully completed. |
| `FAILED` | Processing failed or publication marked stale by supported mechanisms. |
| `RESUBMITTED` | Publication entered the retry flow. |
| `ABANDONED` (supported versions) | Publication abandoned per error-handling policy; **not** success. |

In 1.x versions, observation relies primarily on **incomplete/completed** and corresponding APIs; do not copy 2.x status APIs verbatim into older applications. When deciding retries, combine status, **publication age**, error type, and active instance state.

### 4.2. Completion Mode Affects How Outcomes Are Read

The `spring.modulith.events.completion-mode` property configures strategies for storing completed publications:

| Mode | After target completes | What to watch out for in tests |
| --- | --- | --- |
| `UPDATE` | Keeps the row and updates completion info. | Allows querying completed history. |
| `DELETE` | Deletes the completed record. | Not finding a record **does not prove** the listener succeeded. |
| `ARCHIVE` | Moves completed records to an archive area as supported by storage. | Tests must query the appropriate store/API. |

A listener-failure test typically checks that the publication **remains incomplete**. If a listener-success test checks completed records, know the environment's completion mode. With `DELETE`, verify **the actual side effect occurred** and the publication is no longer incomplete rather than expecting a completed record.

### 4.3. Registry Transactions

When an event is published inside a source transaction and the registry uses an appropriate store:

1. Publications are written inside the source transaction.
2. If the source transaction rolls back, those publications roll back as well.
3. If the source commits, publications persist to track listener execution.
4. A listener failing after commit leaves its publication **not yet marked completed**, while the source remains committed.

This is not a distributed transaction spanning every module. A receiving module can have its own transaction that rolls back on listener error; that never reverses an already-committed source transaction.

## 5. Module Design Example: orders and inventory

Assume `ShopApplication` is in `com.example.shop`, using Spring Modulith's default module detection:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── inventory
    ├── StockReservationListener.java
    ├── StockReservationService.java
    └── package-info.java
~~~

### 5.1. Public Event

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

`eventId` is the unique identifier of the **business event**, not the publication ID. One event can produce multiple publications to multiple targets; when retrying the same event, `eventId` must remain unchanged. Payloads should not contain internal entities, repositories, or services.

### 5.2. Source Module Saves Order and Publishes Event

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId) {
        orders.save(new OrderEntity(orderId));
        publisher.publishEvent(
                new OrderPlaced(UUID.randomUUID(), orderId, Instant.now()));
    }
}
~~~

`OrderEntity` is a JPA entity with a `UUID` key, and `OrderRepository` is a `JpaRepository<OrderEntity, UUID>` in the source module. Full definitions are omitted to focus on listener failure. The example assumes Spring Boot with working JPA, datasource, schema, and transaction manager.

The `publisher.publishEvent` call is inside `place`'s transaction. Once `place` commits, `AFTER_COMMIT` listeners are permitted to run. If a listener fails **after commit**, the order record does not disappear automatically.

### 5.3. Receiving Module with Its Own Listener

File `inventory/StockReservationListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockReservationListener {

    private final StockReservationService reservations;

    StockReservationListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId(), event.eventId());
    }
}
~~~

`StockReservationService` should be implemented inside `inventory` with proper transactions and idempotency policy. Suppose it calls a repository saving a stock reservation record. If the database hits a transient error, the exception should propagate out of the listener so the registry can track the incomplete publication.

File `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

`inventory` may only import the public event API, never `orders.internal.OrderRepository`. A runtime listener error is **fundamentally different** from a static boundary violation.

## 6. Testing the Publisher: What Was Published?

In an `@ApplicationModuleTest` under `com.example.shop.orders`, `PublishedEvents` verifies the source use case emits the right payload:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        orders.place(orderId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.occurredAt()).isNotNull();
                });
    }
}
~~~

This test is valuable, yet **does not prove the `inventory` listener handled the event or that the publication completed**. Under default `STANDALONE` scope, other listener modules may not be bootstrapped into the context. Even when the event is published, integration tests with real listeners and registry persistence are required to verify downstream failures.

## 7. Integration Test: Source Commits, Listener Throws, Publication Remains

To test the failure path without depending on networks or real mailers, register a **test-only transactional listener**. It intentionally throws an exception **after commit** for a `ProbeEvent`, confirming that the registry persists the incomplete publication.

### Prerequisites

- Spring Boot + Spring Modulith with an Event Publication Registry persistence starter (e.g., JDBC/JPA).
- Working datasource, transaction manager, registry schema, and serializer.
- Valid Spring Boot application class (`ShopApplication`) for `@SpringBootTest` to bootstrap.
- Test **not wrapped in an auto-rolling-back `@Transactional`**.
- This example uses a **synchronous** `@TransactionalEventListener` instead of async `@ApplicationModuleListener` so post-`TransactionTemplate` observation is deterministic.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(ListenerFailureRegistryTests.TestListeners.class)
class ListenerFailureRegistryTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired EventPublicationRegistry registry;
    @Autowired PlatformTransactionManager transactionManager;

    public record ProbeEvent(UUID eventId) {}

    @Test
    void failedAfterCommitListenerLeavesPublicationIncomplete() {
        UUID eventId = UUID.randomUUID();
        var tx = new TransactionTemplate(transactionManager);

        try {
            tx.executeWithoutResult(status ->
                    publisher.publishEvent(new ProbeEvent(eventId)));
        } catch (IllegalStateException expected) {
            // Test listener intentionally throws in AFTER_COMMIT.
            // Whether exception reaches caller depends on infrastructure.
        }

        assertThat(registry.findIncompletePublications())
                .anyMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.eventId().equals(eventId));
    }

    @Test
    void rollbackDoesNotLeaveDurablePublication() {
        UUID eventId = UUID.randomUUID();
        var tx = new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent(eventId));
            status.setRollbackOnly();
        });

        assertThat(registry.findIncompletePublications())
                .noneMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.eventId().equals(eventId));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestListeners {
        @Bean
        FailingListener failingListener() {
            return new FailingListener();
        }
    }

    static class FailingListener {
        @TransactionalEventListener
        public void on(ProbeEvent event) {
            throw new IllegalStateException(
                    "Simulated failure in listener");
        }
    }
}
~~~

### Interpreting Results Properly

**Test 1 — commit yet listener fails:** the source transaction committed before the `AFTER_COMMIT` callback failed. The registry retains an incomplete publication for the test event.

**Test 2 — source rollback:** the transaction containing `publishEvent` rolled back, so publications written in that transaction do not exist durably. The `AFTER_COMMIT` listener also did not run.

These two tests complement each other. If you only test rollback, an application missing registry configuration or listener registration could still "pass" because no publication was ever created. The commit test with a failing listener proves the infrastructure actually tracks publications.

**Limitation:** this example depends on Spring Modulith version, record serialization, and sync/async configuration. If exceptions are wrapped in another type, adapt exception handling to actual configuration; the key assertion is that the publication remains persisted after commit. Do not run against mock-only databases when the goal is verifying durability.

### 7.1. Proving Source Data Still Committed

The test above focuses on publications. When verifying real business behavior, persist an order inside the same source transaction:

~~~java
tx.executeWithoutResult(status -> {
    orderRepository.save(new OrderEntity(orderId));
    publisher.publishEvent(new ProbeEvent(eventId));
});
~~~

After the `AFTER_COMMIT` listener throws (and the test handles any propagated test-only exception), assert:

~~~java
assertThat(orderRepository.existsById(orderId)).isTrue();
assertThat(registry.findIncompletePublications())
        .anyMatch(publication ->
                publication.getEvent() instanceof ProbeEvent event
                        && event.eventId().equals(eventId));
~~~

These are **supplemental snippets** for integration tests that have `orderRepository`/`OrderEntity` and a transaction manager. What needs proving is that **source commit succeeded** and **listener still failed** can occur together. Never write `assertThatThrownBy(service::place)` and assume the DB rolled back.

## 8. Multiple Listeners: One Target Failing Does Not Automatically Fail All

Suppose `OrderPlaced` has two after-commit listeners:

- `inventory`: reserves stock, encounters a timeout.
- `notifications`: writes a notification, succeeds.

In the registry, each listener has its **own publication**. Under asynchronous processing, they can progress independently:

| Publication | Target | Outcome | What to observe |
| --- | --- | --- | --- |
| `P1` | `inventory.StockReservationListener` | Incomplete / failed | Error, publication age, retry eligibility. |
| `P2` | `notifications.OrderNotificationListener` | Completed | Saved side effect, completion timestamp. |

**Caution:** With **synchronous** listeners in the same callback chain, an exception from one callback can affect the order or execution of subsequent callbacks. Never assume "listener B definitely succeeded" just because both were registered. To test two targets independently, use appropriate listener configuration and assert each target's actual outcome.

In multi-listener integration tests:

1. Publish the same event in a genuinely committed transaction.
2. Let listener A succeed and listener B fail in a controlled way.
3. Wait if processing is async; avoid fixed `Thread.sleep`.
4. Verify A's side effect exists in the database.
5. Verify B's publication is incomplete (or `FAILED` in supported versions).
6. Reprocess B and verify A is not unexpectedly re-executed.

When using `completion-mode=DELETE`, A's completed record may already be gone; combine **actual side effects** with remaining publication status. Never conclude A ran just from "A's publication is absent."

## 9. Controlled Reprocessing of Failed Publications

The registry persists evidence of incomplete publications, yet **you should not blindly retry all incomplete publications immediately**. One publication might be processing normally on another thread or instance.

### 9.1. Querying and Evaluating Before Retrying

~~~java
@Service
class PublicationInspector {

    private final EventPublicationRegistry registry;

    PublicationInspector(EventPublicationRegistry registry) {
        this.registry = registry;
    }

    void reportStuckPublications() {
        registry.findIncompletePublicationsOlderThan(
                Duration.ofMinutes(15))
            .forEach(publication -> {
                var target = publication.getTargetIdentifier();
                var id = publication.getIdentifier();
                // Emit authorized metrics/logs; avoid logging full payloads.
                System.out.printf("%s target=%s%n", id, target);
            });
    }
}
~~~

This is an **abbreviated** Java snippet; add `@Service`, `EventPublicationRegistry`, `Duration` imports, and bean wiring. Age-based querying helps prioritize investigation; **old age alone does not prove an exception occurred**.

### 9.2. Resubmission APIs

Spring Modulith provides `IncompleteEventPublications` to reprocess incomplete publications, for example:

~~~java
@Service
class PublicationRecoveryJob {

    private final IncompleteEventPublications incomplete;

    PublicationRecoveryJob(IncompleteEventPublications incomplete) {
        this.incomplete = incomplete;
    }

    void retryOldPublications() {
        incomplete.resubmitIncompletePublicationsOlderThan(
                Duration.ofMinutes(15));
    }
}
~~~

This is a **controlled operational job pattern**, not something to attach directly to every business request. Check your API version, filter criteria, deployment topology, batching, processing duration, and duplication risk. In versions offering `FailedEventPublications`, you can target failed publications specifically with supported resubmission options instead of reprocessing every incomplete record.

Property to consider for republishing outstanding publications on restart:

~~~properties
spring.modulith.events.republish-outstanding-events-on-restart=true
~~~

Do not enable this unconditionally if multiple instances run simultaneously or listeners are not idempotent. A restart should not trigger a "retry storm" against an already-failing dependency.

### 9.3. Classifying Errors Before Resubmission

| Error category | Example | Typically appropriate policy |
| --- | --- | --- |
| **Transient** | Database unavailable, network timeout, HTTP 503. | Bounded retries with backoff; monitor attempt counts. |
| **Invalid payload** | Missing required field or deserialization failure after upgrade. | Fix contract/migration; do not infinitely retry broken data. |
| **Permanent business error** | Nonexistent SKU, disallowed state. | Dedicated exception workflow / mark unrecoverable; make an explicit publication decision. |
| **External dependency with unknown side effect** | Timeout after sending email or charging card. | Check status / idempotency key before retrying. |
| **Listener configuration error** | Renamed method/target, missing bean, wrong transaction manager. | Fix deployment/configuration before recovery; inspect leftover records from older versions. |

In Spring Modulith 2.x, status tracking and staleness features help manage stuck publications; exact behaviors depend on version and configuration. A publication marked `ABANDONED` in supported versions does **not** mean the business task succeeded.

## 10. Idempotency: Retries Can Invoke Listeners Multiple Times

Suppose a listener sends an email:

1. The listener calls the email provider; the email is sent.
2. The application stops right afterward **before** the registry marks the publication completed.
3. On retry, the listener is invoked once more.
4. Without deduplication, the customer receives two emails.

Therefore, the Event Publication Registry **does not automatically provide exactly-once guarantees** for external services. It assists with tracking and recovery; consumers must design retry-safe operations.

### 10.1. Stable Idempotency Keys

Use an `eventId` generated **once** by the source module:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

When the same event is resubmitted, `eventId` stays identical. For database changes in `inventory`, store a `ProcessedEvent(eventId)` record inside the **same transaction** as the stock reservation:

~~~java
@Transactional
public void reserveOnce(OrderPlaced event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    // Update inventory and save marker in the same transaction.
    reservations.reserve(event.orderId());
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

This is an **illustrative snippet**: you need the entity/repository, unique constraint, and concurrency handling. Checking `existsById` then `save` alone does not fully prevent races: two concurrent transactions could both see it unprocessed. Rely on a DB unique key, transaction, and constraint-violation handling. For external side effects, use provider-supported idempotency keys or an appropriate dispatch/outbox pattern.

### 10.2. Never Mark Completed Before Side Effects Finish

Registry APIs may expose infrastructure-level completion operations. Normal business code **should not** call `markCompleted` to mask an unresolved error. A publication marked completed before inventory actually reserved stock disappears from retry queues.

Tie success conditions to **business outcomes**: actual stock quantities, persisted records, or explicit confirmations from external services. Only then let infrastructure complete the publication lifecycle.

## 11. Testing Asynchronous Listeners and Databases

With `@ApplicationModuleListener`, callbacks can run on another executor after commit. Tests written like:

~~~java
orders.place(id);
assertThat(reservations.existsByOrderId(id)).isTrue();
~~~

can fail intermittently even when the code is right, because the test queries the database before the listener finishes.

If the project includes Awaitility, replace with condition-based waiting:

~~~java
orders.place(id);

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(reservations.existsByOrderId(id))
                        .isTrue());
~~~

This is an assertion snippet in an integration test that already has `orders`, `reservations`, `id`, and corresponding imports. You can use Spring Modulith's `Scenario` to verify events and state transitions where appropriate.

### 11.1. Testing Fail-Once Then Succeed

A thorough scenario for listeners:

1. Put the listener in **failure mode** via a controllable test dependency (e.g., a fake external service).
2. Publish the event in a committed transaction; wait for the listener error or for the registry to show the incomplete publication.
3. Assert **no durable side effect** exists in the receiving module if the listener's transaction rolled back.
4. Restore the test dependency and invoke resubmission using the appropriate API/configuration.
5. Wait for the publication to complete and verify **the side effect occurred exactly once**.
6. Resubmit/replay the same `eventId` to confirm idempotency.

If retries are tested with a fake service, add real-database integration tests to cover transaction rollbacks, unique constraints, and commit boundaries. Do not replace all tests with mock publishers.

### 11.2. Testing Multiple Targets

With two listeners `inventory` and `notifications`, each target has an independent publication. When one target fails:

- Assertions for **incomplete publications** must filter by both event ID and target.
- Assertions for **side effects** must check the respective receiving module's data.
- Asserting "all publications for the event completed" holds only when **every target** finished or another explicitly recorded policy applied.

Publication record counts do **not** always equal `publishEvent` call counts: one event can have multiple targets.

### 11.3. Never Confuse Source Rollback with Listener Rollback

| Case | Source module order | Receiving module data | Publication |
| --- | --- | --- | --- |
| Source rolls back before commit | Not committed. | `AFTER_COMMIT` listener does not run. | Written in source tx, rolled back. |
| Source commits, listener succeeds | Committed. | Side effect persisted. | Completed per storage mode. |
| Source commits, listener rolls back | **Remains committed.** | Work inside listener tx rolled back. | Remains incomplete or failed status per version. |
| Listener finishes external side effect then crashes before completion | Committed. | Side effect may have occurred. | May remain incomplete and get retried. |

Use this table as the basis for designing assertions, error reporting, and recovery policies.

## 12. Verifying Architectural Boundaries When a Listener Fails

A listener throwing an exception is **not** proof of an invalid module boundary. Conversely, an acyclic architecture does **not** guarantee listeners will succeed at runtime. Both are needed:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` detects cyclic dependencies, access to unexposed types, and `allowedDependencies` violations. In this example, `inventory` only uses `orders.events.OrderPlaced` through a named interface and never imports `orders.internal.OrderRepository`.

**Limitation:** architecture tests do not invoke `OrderService.place`, simulate database timeouts, fail publications, or test idempotency. They guard static boundaries, complementing module and integration tests.

## 13. CI Quality Gates and Post-Deployment Monitoring

A practical test suite for the `SPRING_MODULITH_VERIFICATION_TESTING` module:

| Quality gate | Goal | Typical check |
| --- | --- | --- |
| **Architecture test** | Prevent invalid dependencies and module cycles. | `ApplicationModules.of(...).verify()` |
| **Publisher module test** | Publish the right event type and payload. | `@ApplicationModuleTest` + `PublishedEvents` |
| **Commit/rollback test** | Distinguish pre-commit source errors from post-commit listener errors. | `TransactionTemplate`, DB assertions, listener probe |
| **Registry integration test** | Incomplete publication persists after listener failure. | `@SpringBootTest`, persistence starter, `findIncompletePublications()` |
| **Per-target test** | Successful listener is unaffected by another target failing. | Inspect publication and side effect per target |
| **Recovery/idempotency test** | Retries reach final state without duplicating business effects. | Fail-once fake, resubmit, unique key, DB |
| **Serialization/upgrade test** | Long-lived stored publications remain readable. | Round-trip serializer/schema tests |

Run these groups in CI using Gradle/Maven test tasks per project setup. Database tests need schema and transaction managers matching production; async tests must use condition-based waits with timeouts rather than fixed `Thread.sleep`.

### Production Metrics Worth Monitoring

- Incomplete publication count **per target**.
- Age of oldest publication and completion latency.
- `FAILED` counts, retry counts, and `ABANDONED` publications in supported versions.
- Error/timeout rates grouped by exception type and dependency.
- Completion throughput per listener after deployments.
- Duplicate-processing rate caught by idempotency.

Do not log full payloads if they contain sensitive data. Alert based on business SLAs; for example, "stock reservation publication pending too long" matters more than raw total events published.

## 14. Common Misconceptions

1. **"Listener failed so the source transaction rolled back."** Only possible for pre-commit or synchronous in-transaction errors; **false** when failure happens after the source committed.
2. **"Publisher threw no exception so the listener succeeded."** False for async listeners and many error-handling paths.
3. **"PublishedEvents shows the event so the registry marked it completed."** False. It observes published events, not listener completion.
4. **"Incomplete definitely means FAILED."** False. A publication may be newly created or actively processing; inspect age, status, and policy.
5. **"One event always creates one publication."** False when multiple transactional listener targets exist.
6. **"Retries guarantee side effects happen once."** False if consumers are not idempotent.
7. **"Catching every exception and logging it is enough."** False if the listener returns normally and the registry mistakes it for completed.
8. **"After-commit tests can run inside a default-rollback @Transactional test."** You cannot rely on callbacks firing; a real commit is needed.
9. **"Not seeing a completed row means failure."** False when using `DELETE` completion mode.
10. **"Every exception should be retried infinitely."** False for malformed payloads, permanent business errors, or incompatible listeners/targets.

## 15. Practice Exercise

An application has three modules:

- `payment` persists a payment transaction and publishes `PaymentCaptured` inside the transaction.
- `ledger` records accounting entries via `@ApplicationModuleListener`.
- `receipt` sends invoices via another `@ApplicationModuleListener`.

After `payment`'s transaction commits, `ledger` completes; `receipt` calls the email provider and times out.

**Questions:**

1. Should the committed payment record roll back just because `receipt` timed out?
2. Should the registry track status per event or per target listener?
3. If the email provider may have already sent the email before timing out, what risk does retrying carry?
4. Will a test checking only `PublishedEvents` in `payment` catch the receipt error?
5. How can a listener that catches an exception and returns normally break publication management?
6. Why must registry tests include a commit branch when testing listener failures, instead of only asserting that rollback leaves no publications?

**Suggested Answers:**

1. The source transaction already committed; post-commit listener errors do not undo source data. Apply business-appropriate recovery/compensation if truly needed.
2. **Per target**: `ledger`'s publication can complete while `receipt`'s remains incomplete.
3. It could send the invoice twice; use an idempotency key or appropriate deduplication mechanism.
4. No. `PublishedEvents` only confirms the source module emitted the event and expected payload.
5. The registry may mark it completed even though the side effect failed, losing the ability to retry from an incomplete state.
6. A rollback-only test can falsely pass when the registry is unconfigured or no listener exists. The failing-listener commit branch confirms publications are genuinely persisted.

## 16. Checklist for Handling Listener Failures

- [ ] Identify whether the listener is synchronous, `BEFORE_COMMIT`, `AFTER_COMMIT`, or `@ApplicationModuleListener`.
- [ ] Distinguish the committed source transaction from the listener's own transaction.
- [ ] Publish events in an appropriate transaction and ensure payloads are serializable when the registry persists durably.
- [ ] Ensure the registry has a working persistence starter, schema, and transaction manager.
- [ ] Do not swallow exceptions in listeners, which causes failures to be falsely marked completed.
- [ ] Test source commit + failing listener; do not rely solely on rollback tests.
- [ ] Assert incomplete publications by exact event/target and verify actual database state.
- [ ] Test that fixing the listener and reprocessing succeeds without duplicate side effects.
- [ ] Configure retries with caps, backoff, and error classification; do not infinitely retry all incomplete records.
- [ ] For multi-instance deployments or async listeners, account for concurrency and execution latency in tests and recovery policies.
- [ ] Verify event APIs and allowed dependencies with `ApplicationModules.verify()`.
- [ ] Cover failure paths across `@ApplicationModuleTest`, integration tests, serialization tests, and CI quality gates.

**Conclusion:** When a publication listener fails, the question is not just "was there an exception," but **whether the exception occurred before or after commit, which target failed, whether the publication remains incomplete, and which side effects already occurred**. Spring Modulith's Event Publication Registry provides per-target tracking and recovery foundations; retries, idempotency, database testing, and boundary tests are what make event flows reliable in practice.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, completion, and recovery.
- [EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): querying and managing publications.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): execution phases of `@TransactionalEventListener`.

> Note: Detailed status APIs or resubmission options depend on the Spring Modulith version. Check your application's version before using status enums, staleness marking, and retry options.
