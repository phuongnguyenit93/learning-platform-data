# Events After Rollback in Spring Modulith

When an order transaction fails, data changed in the database can be undone. However, an application event already passed to `publishEvent(...)` before the failure **does not automatically vanish from every listener**, and an external operation such as sending an email or calling an API is not rolled back alongside the database. Therefore, it is essential to understand **events after rollback**: which listeners execute, when they run, what data they see, and what they can safely do.

In the **Transactions and Events** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, we examine Spring's `@TransactionalEventListener(phase = AFTER_ROLLBACK)` mechanism and how to apply it across Spring Modulith modules. The broader goal of this learning module is inter-module communication via application events to reduce coupling and preserve business boundaries while managing publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and observability for reliable event delivery.

> **Main takeaway:** `AFTER_ROLLBACK` is a **condition triggering a callback when the source transaction rolls back**, not a mechanism that automatically creates durable failure events, not a promise that in-transaction side effects were undone, and not automatic retry support.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the differences between a standard `@EventListener` and a phase-bound `@TransactionalEventListener`.
2. Explain the conditions under which an `AFTER_ROLLBACK` listener is invoked and when it is not.
3. Design meaningful events that distinguish an **intent/attempt** from a **committed business fact**.
4. Use `REQUIRES_NEW` in an independent service to record audits/metrics after rollback when the application truly needs to persist them.
5. Distinguish rollback of the source transaction from new transactions or external side effects.
6. Identify tricky cases: rollback-only, checked exceptions, non-proxied internal calls, missing transactions, `NESTED`, and `REQUIRES_NEW`.
7. Write integration tests verifying post-rollback callbacks without being misled by Spring Test's default rollback behavior.
8. Evaluate when an outbox, registry, retry, or durable workflow is needed rather than relying solely on a post-rollback callback.

## 2. Context: An Order Rejected After Publishing an Event

Suppose the `ordering` module executes this flow:

1. Create an order in a provisional state.
2. Publish an event representing **an attempt to process the order**.
3. Perform additional business checks such as fraud screening.
4. If validation fails, throw an exception so the transaction rolls back.

The `operations` module wants to count rolled-back order placement attempts, while `notification` must send confirmation emails only when the order **has committed**. The two consumers care about **two opposite transaction outcomes**.

~~~mermaid
flowchart TD
    A["ordering: open transaction"] --> B["Save provisional order"]
    B --> C["publish OrderPlacementAttempted"]
    C --> D{"Business checks"}
    D -->|Pass| E["Commit"]
    D -->|Fail| F["Rollback"]
    E --> G["AFTER_COMMIT listener<br/>Order notification"]
    F --> H["AFTER_ROLLBACK listener<br/>Track failed attempt"]
~~~

In this model, `OrderPlacementAttempted` **is published before knowing the transaction outcome**. The two listeners react based on commit or rollback. You should not name that event `OrderPlacementRolledBack` at publish time, because at that moment the transaction has not rolled back yet.

## 3. Listener Transaction Phase Table

Spring's `@TransactionalEventListener` lets a listener method bind to a phase of the event-publishing transaction.

| Phase | When is it triggered? | Common use cases |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the source transaction executes commit via synchronization | Checks/additional work during commit preparation; do not use for irreversible side effects |
| `AFTER_COMMIT` | After the source transaction commits successfully | Sending notifications, updating read models, reacting to persisted facts |
| `AFTER_ROLLBACK` | After the source transaction actually rolls back | Collecting failure signals, cleanup, or designed auditing |
| `AFTER_COMPLETION` | After the transaction finishes, whether commit or rollback | Releasing resources, measuring completion time regardless of outcome |

The default for `@TransactionalEventListener` is `AFTER_COMMIT`. To receive callbacks on rollback, declare `phase = TransactionPhase.AFTER_ROLLBACK` **explicitly**:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
public void afterRollback(OrderPlacementAttempted event) {
    // Runs only after rollback of the transaction that called publishEvent(...).
}
~~~

Unlike this callback, a regular synchronous `@EventListener` may run **right when the publisher calls `publishEvent(...)`** and thus before the transaction commits or rolls back. Never assume every listener knows the final transaction outcome.

### What If There Is No Transaction?

By default, `@TransactionalEventListener` is **not invoked** when publishing outside an active transaction. You can set `fallbackExecution = true` to handle events when no transaction exists, but that option **does not manufacture a real rollback event**. If business rules require "only on rollback," keep the default `fallbackExecution = false` and enforce explicit transaction boundaries.

## 4. What Rollback Does and Does Not Mean

Rolling back a database transaction can undo data changes participating in that transaction. It **does not necessarily**:

- Unsend an email already dispatched from a pre-commit `@EventListener`.
- Cancel an HTTP request already sent to a partner.
- Undo a `REQUIRES_NEW` transaction that committed separately.
- Delete logs, metrics, or data written by tools outside the source transaction.
- Erase a message already pushed to an external broker.
- Guarantee every `AFTER_ROLLBACK` callback runs if the process terminates abruptly.

This distinction matters in Spring Modulith because the publishing module and receiving modules have separate responsibilities. If `notification` sends an email immediately when `OrderPlacementAttempted` is published and then the order rolls back, the email **cannot be recalled automatically** merely by `@Transactional` on `ordering`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as ordering
    participant DB as Database
    participant E as Spring events
    participant L as AFTER_ROLLBACK listener
    C->>O: placeOrder()
    O->>DB: Provisional INSERT in transaction
    O->>E: publish OrderPlacementAttempted
    Note over E,L: Register phase callback
    O->>O: Validation exception
    O->>DB: Rollback
    DB-->>O: Undo data changes
    E-->>L: AFTER_ROLLBACK callback
    L->>L: Track / clean up if appropriate
    O-->>C: Report failure
~~~

This illustrative sequence assumes the rollback listener runs on the transaction thread as configured by default. If the handler uses `@Async`, its body may run later on a worker thread; do not assume the callback finished before the caller receives the error.

## 5. Event Contract for an Order Placement Attempt

To illustrate safely, we use an event representing an **attempt**, without asserting that the order committed:

~~~java
// com/example/shop/ordering/events/OrderPlacementAttempted.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlacementAttempted(
        UUID attemptId,
        UUID orderId,
        Instant attemptedAt
) {
    public OrderPlacementAttempted {
        Objects.requireNonNull(attemptId, "attemptId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(attemptedAt, "attemptedAt");
    }
}
~~~

Meaning of the three fields:

| Field | Meaning | Note for consumers |
| --- | --- | --- |
| `attemptId` | Identifier of the business attempt | Can serve as an idempotency key for recording the attempt |
| `orderId` | Identifier of the order being attempted | This order **may not exist in the DB after rollback** |
| `attemptedAt` | Timestamp when the attempt was recorded | Not the commit or rollback timestamp |

With the default module layout, the `ordering.events` subpackage should be exposed via a named interface so other modules can consume the contract:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

Suppose the `operations` module only needs this event group:

~~~java
// com/example/shop/operations/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.operations;
~~~

`operations` is permitted to use contracts from `ordering::events`, without importing `ordering.internal.OrderRepository`. Module boundaries control source-code dependencies; they do not by themselves prove callbacks fired or side effects saved successfully.

## 6. Publisher Emitting an Event While the Transaction Is Active

A hypothetical service in the `ordering` module:

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCreationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderCreationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID tryPlaceOrder(OrderDraft draft, boolean simulateFailure) {
        UUID orderId = orders.insertDraft(draft);

        events.publishEvent(new OrderPlacementAttempted(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));

        if (simulateFailure) {
            throw new IllegalStateException("Order validation failed");
        }

        orders.markAccepted(orderId);
        return orderId;
    }
}
~~~

**Example scope:** `OrderDraft`, `OrderRepository`, the `Clock` bean, and repository methods are illustrative components that must be implemented by the application. The `simulateFailure` parameter clarifies the mechanism rather than representing a production API where callers dictate validation outcomes.

When `tryPlaceOrder(...)` is called through a Spring-managed bean and an appropriate transaction manager:

1. The transaction begins.
2. The event is published **while the transaction is active**.
3. The transactional listener is registered via transaction synchronization.
4. If `IllegalStateException` escapes the transactional method, Spring normally marks rollback and the transaction rolls back under default unchecked-exception rules.
5. The `AFTER_ROLLBACK` listener can be triggered; the `AFTER_COMMIT` listener is not triggered for this transaction.

**Important limitation:** if code throws an exception **before the publish statement**, no event enters Spring's event infrastructure for that listener to receive. If the source transaction actually commits despite an earlier error being caught and swallowed, the rollback listener will not run either.

## 7. A Listener Reacting Only on Rollback

An operations module may want to record metrics on rolled-back order attempts:

~~~java
package com.example.shop.operations.internal;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderRollbackMetricsListener {

    private final OrderAttemptMetrics metrics;

    OrderRollbackMetricsListener(OrderAttemptMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        metrics.recordRollback(event.attemptId());
    }
}
~~~

`OrderAttemptMetrics` is an abstraction owned by `operations`, which might increment a counter in a metrics system. For non-transactional metrics meant strictly for observability, decide whether missing a single count on a crash is acceptable.

### Why Do Metrics Differ from Legal Audits?

A best-effort counter can tolerate **slight inaccuracy** if the process terminates right after a rollback. A legally required audit record or a failure event that external systems must learn about **cannot** rely solely on an in-memory `AFTER_ROLLBACK` callback and claim "zero loss."

For durable proof, decide write timing, independent transactions, recovery mechanisms, and crash resilience. If you must prove even attempts that fail before a transaction starts, record them in an appropriate outer layer rather than relying only on events published inside the transaction.

## 8. Writing Audit Records After Rollback: Must Open a New Transaction

An important pitfall: an `AFTER_ROLLBACK` callback runs **after the source transaction has ended**, yet transaction resources (such as connections/sessions) may still remain bound while callbacks finish. If you call a repository write without an explicit new transaction, do not expect that change to commit.

A common solution is for the listener to call **an independent service bean** whose audit-writing method opens a new transaction:

~~~java
// com/example/shop/operations/internal/RollbackAuditService.java
package com.example.shop.operations.internal;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class RollbackAuditService {

    private final RollbackAuditRepository repository;

    RollbackAuditService(RollbackAuditRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderPlacementAttempted event) {
        repository.insertIfAbsent(
                event.attemptId(),
                event.orderId(),
                event.attemptedAt()
        );
    }
}
~~~

~~~java
// com/example/shop/operations/internal/OrderRollbackAuditListener.java
package com.example.shop.operations.internal;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderRollbackAuditListener {

    private final RollbackAuditService audit;

    OrderRollbackAuditListener(RollbackAuditService audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        audit.record(event);
    }
}
~~~

Points to understand:

- `RollbackAuditService.record(...)` uses `REQUIRES_NEW` to create a transaction independent of the rolled-back order transaction.
- Calling from the listener to **another bean** goes through the Spring proxy, avoiding the common self-invocation bug when `@Transactional` is called internally via `this`.
- `insertIfAbsent(...)` is just an example method. Preventing duplicate inserts requires a unique constraint on `attemptId` and handling conflicts inside an appropriate transaction.
- Do not let a successful audit write be misinterpreted as meaning the order transaction also committed; the two transactions have independent outcomes.

**Do not overstate guarantees:** even with `REQUIRES_NEW`, if the process is killed before or during the callback, the audit record may still go unwritten. For stricter guarantees, use a durable design for both the **attempt** and **failure outcome**—such as recording the request in an independent transaction before starting the rollbackable step and updating its status through a workflow.

## 9. `AFTER_ROLLBACK`, `AFTER_COMMIT`, and `AFTER_COMPLETION` Receiving the Same Event

A single `OrderPlacementAttempted` event can interest multiple listeners:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void onAccepted(OrderPlacementAttempted event) {
    // Only when the attempt's transaction committed.
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void onRolledBack(OrderPlacementAttempted event) {
    // Only when the attempt's transaction rolled back.
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void onCompleted(OrderPlacementAttempted event) {
    // Whenever the transaction finished, whether commit or rollback.
}
~~~

These methods illustrate phases rather than prescribing three mandatory listeners in every application. `AFTER_COMPLETION` does not automatically pass a parameter indicating commit vs. rollback; if you need to distinguish outcomes, prefer phase-specific listeners or explicitly designed transaction observation hooks.

| Transaction outcome | `AFTER_COMMIT` | `AFTER_ROLLBACK` | `AFTER_COMPLETION` |
| --- | --- | --- | --- |
| Commit succeeds | Yes | No | Yes |
| Actual rollback | No | Yes | Yes |
| No transaction, default fallback | No | No | No |
| Published before an error, yet exception did not roll back and it still committed | Yes | No | Yes |

Actual conditions depend on the transaction manager, how the transaction was created, and whether the event was published **inside an active transaction**.

## 10. `@ApplicationModuleListener` Is Not a Rollback Listener

Spring Modulith provides `@ApplicationModuleListener` to structure communication between application modules. This annotation supports the **post-commit** listener model, running asynchronously and using a new transaction under appropriate execution configuration.

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {

    private final OrderConfirmationService confirmations;

    OrderConfirmationListener(OrderConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlacementAttempted event) {
        confirmations.prepareConfirmation(event.orderId());
    }
}
~~~

In this example, `notification` should confirm the order only when **the source transaction commits**. Therefore:

- When the order transaction **commits**, the `@ApplicationModuleListener` can be triggered and executed via the application's async/transaction infrastructure.
- When the order transaction **rolls back**, a post-commit listener **is not a rollback listener** and must not be used to record failures.
- If you need dedicated rollback handling, use `@TransactionalEventListener(phase = AFTER_ROLLBACK)` or an explicitly designed durable failure workflow.

When using an event contract like `OrderPlacementAttempted` across multiple phases, document each handler's semantics clearly. In stricter domain designs, you may prefer emitting `OrderPlaced` only after successful confirmation rather than overloading a single "attempt" event for every purpose.

### Does the Event Publication Registry Handle Rollback Events Automatically?

**Do not assume so.** Spring Modulith's Event Publication Registry focuses on tracking publications to supported listeners/infrastructure according to its configured mechanism and persistence. If writing the publication participates in the source transaction and that transaction rolls back, the associated publication record may be rolled back as well.

Consequently, adding the registry **does not automatically turn every `AFTER_ROLLBACK` callback into a durable failure message**. Verify the actual execution path for your Spring Modulith version, listener registration, transaction manager, and storage. For failure events that must be durably stored/delivered, design an independent transaction or stateful workflow rather than relying solely on events emitted inside a transaction about to roll back.

## 11. When Should You Not Publish `"OrderFailed"` Inside a Transaction About to Roll Back?

Consider this code:

~~~java
@Transactional
public void placeOrder(PlaceOrderRequest request) {
    events.publishEvent(new OrderFailed(request.requestId()));
    throw new IllegalStateException("Cannot place order");
}
~~~

This approach has semantic and operational flaws:

1. At publish time, the rollback has not yet completed, so `OrderFailed` may describe a fact **not yet confirmed**.
2. A synchronous `@EventListener` can receive `OrderFailed` immediately, before rollback.
3. A `@TransactionalEventListener(AFTER_COMMIT)` will not react if the transaction rolls back.
4. If the publication record is written in the same transaction, it may be rolled back together with the data.
5. An external side effect performed prior to rollback is not automatically undone.

If business logic needs to emit an event stating **an order failed and that failure must be durably stored**, a clearer pattern is an **orchestrating service outside the order-placement transaction**:

~~~text
OrderRequestCoordinator (outside the order-placement transaction)
    |
    +-- calls OrderCreationTx.placeOrder(...) via Spring bean
    |       |
    |       +-- COMMIT -> returns orderId
    |       +-- ROLLBACK -> throws error to coordinator
    |
    +-- Coordinator receives failure outcome
            |
            +-- calls FailureRecordingService.record(...) in a NEW transaction
                    |
                    +-- persists failure + outbox message (if needed)
~~~

Here `OrderCreationTx` is a separate transactional bean; the coordinator catches the exception **only after Spring has finalized the inner transaction**. `FailureRecordingService` persists the failure status in another transaction, optionally paired with an outbox if externalization is needed.

There is still a **failure window**: the process can crash after rollback and before the coordinator records the failure. If you must guarantee that every accepted request is tracked, persist a **durable request/attempt record before the failure-prone step**, then use a state machine/recovery process to establish the final outcome. An in-memory callback cannot replace this mechanism.

## 12. Rollback Edge Cases Commonly Misunderstood

### 12.1. Checked Exceptions May Not Trigger Default Rollback

Under common `@Transactional` settings, Spring rolls back by default on `RuntimeException` or `Error`, but not necessarily on every checked exception.

~~~java
@Transactional(rollbackFor = BusinessCheckedException.class)
public void process() throws BusinessCheckedException {
    // When this checked exception escapes, the transaction is instructed to roll back.
    throw new BusinessCheckedException("Invalid request");
}
~~~

`BusinessCheckedException` is an illustrative class to define in a real project. Without configuring `rollbackFor` or an equivalent rollback policy, the transaction may commit even though the caller receives a checked exception. In that case, `AFTER_ROLLBACK` is **not** the selected callback.

Always check **the actual outcome of the transaction**, not merely whether the method threw an exception.

### 12.2. Catching and Swallowing Exceptions Can Allow Commit

~~~java
@Transactional
public void process() {
    try {
        callBusinessRule();
    } catch (IllegalStateException exception) {
        // Only logs and continues without marking rollback.
    }
}
~~~

If the transaction has not been marked rollback-only by another layer, the method completing normally may commit. To roll back, design explicit error propagation or rollback marking rather than treating exceptions as signals invisible to the transaction manager.

### 12.3. Transactions Marked Rollback-Only

A participating component can call `setRollbackOnly()` or cause the transaction to be marked rollback-only. Even if the outer method appears to finish normally, the final commit can result in a rollback and an exception such as `UnexpectedRollbackException`.

When an event was registered, `AFTER_ROLLBACK` can fire according to the **actual rollback** outcome; do not predict the phase merely from an inner method's return value.

### 12.4. Internal Calls Bypassing the Spring Proxy

~~~java
@Service
class OrderFacadeImpl {

    public void handle() {
        createTransactional(); // Self-invocation on the same object.
    }

    @Transactional
    public void createTransactional() {
        // May NOT open a transaction through the proxy when called as above.
    }
}
~~~

Under standard Spring AOP proxy mode, `this.createTransactional()` does not pass through the Spring proxy and `@Transactional` advice on the target method may not execute. If the publisher emits an event **without a transaction**, `AFTER_ROLLBACK` listeners are skipped by default.

Place transaction boundaries on public service beans invoked through Spring-managed proxies or use an appropriate explicit transaction boundary.

### 12.5. `REQUIRES_NEW` in a Child Service

If a child service runs a `REQUIRES_NEW` transaction and **commits successfully**, and afterward the outer transaction rolls back:

- The child transaction's changes may still have committed.
- Events registered inside the child transaction bind to the **child transaction's** outcome, not automatically to the outer transaction's outcome.
- An `AFTER_ROLLBACK` listener registered inside the child transaction **is not invoked** just because the outer transaction later rolled back.

Always determine **which transaction actually contains the `publishEvent(...)` call** instead of casually saying "the whole request failed."

### 12.6. `NESTED` and Savepoint Rollbacks

`Propagation.NESTED` may use savepoints within a single physical transaction when supported by the transaction manager/infrastructure. Rolling back to a savepoint **is not necessarily equivalent to rolling back the entire outer transaction**. `@TransactionalEventListener(AFTER_ROLLBACK)` normally binds to the completion of the Spring-managed transaction, so do not assume the callback fires immediately upon every savepoint rollback.

If an application relies on nested transactions, test specifically against your actual transaction manager and propagation configuration.

## 13. `@Async` and Rollback: Two Independent Concerns

If a listener carries both annotations:

~~~java
@Async("eventExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
public void onRollback(OrderPlacementAttempted event) {
    rollbackReportingService.report(event);
}
~~~

The idea is that **after the transaction rolls back**, Spring schedules the task on an executor. However:

- Asynchrony keeps the source thread from waiting for the task; it **does not make the callback durable** across process crashes.
- The source transaction **is not carried over** to the worker thread. If the consumer writes to the DB, it needs its own transaction.
- A full queue can reject scheduling; exceptions on the worker thread do not propagate back like synchronous calls.
- If the event must be reliably reported, use storage/recovery rather than treating `@Async` as a substitute.

Conversely, `@Async @EventListener` **has no `AFTER_ROLLBACK` phase**, so it can start right at publish time before knowing whether the transaction rolls back or commits. Never substitute that combination for `@TransactionalEventListener(AFTER_ROLLBACK)` when you need to react strictly to rollbacks.

## 14. Testing: Must Exercise Real Source-Transaction Rollbacks

A unit test calling directly:

~~~java
listener.on(event);
~~~

proves only the method's internal logic; **it does not prove Spring triggers it in the rollback phase**. Verifying the lifecycle requires an integration test with a real transaction manager and Spring event dispatch.

### 14.1. Designing a Probe to Observe the Callback

The following example uses a test-only probe that records `orderId` values received by a rollback listener. The test explicitly uses `TransactionTemplate` to create transactions and commit or roll back. The test application needs an appropriate `PlatformTransactionManager` and configured Spring Boot infrastructure.

~~~java
package com.example.shop.ordering.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlacementAttempted;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(RollbackEventIntegrationTest.RollbackProbe.class)
class RollbackEventIntegrationTest {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired TransactionTemplate transactions;
    @Autowired RollbackProbe probe;

    @BeforeEach
    void clearProbe() {
        probe.orderIds.clear();
    }

    @Test
    void notifiesRollbackListenerForFailedTransaction() {
        UUID orderId = UUID.randomUUID();
        OrderPlacementAttempted event = new OrderPlacementAttempted(
                UUID.randomUUID(), orderId, Instant.now()
        );

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(event);
            status.setRollbackOnly();
        });

        assertThat(probe.orderIds).contains(orderId);
    }

    @Test
    void doesNotNotifyRollbackListenerAfterCommit() {
        OrderPlacementAttempted event = new OrderPlacementAttempted(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        transactions.executeWithoutResult(status ->
                publisher.publishEvent(event)
        );

        assertThat(probe.orderIds).isEmpty();
    }

    @TestConfiguration
    static class RollbackProbe {

        final List<UUID> orderIds = new CopyOnWriteArrayList<>();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
        void onRollback(OrderPlacementAttempted event) {
            orderIds.add(event.orderId());
        }
    }
}
~~~

This is an integration test for an application with a Spring transaction manager; it requires no order data because it demonstrates only **that the event is published in a transaction and the callback runs in the matching phase**. To prove the full order-creation business logic also rolls back properly, add separate tests calling `OrderCreationService` and asserting database state plus emitted events on the failure path.

Crucially, the test method **does not annotate itself with `@Transactional`**, because Spring Test normally rolls back the test transaction at the end. If the test already holds an outer transaction, commits or rollbacks performed inside the service may behave differently than you expect; control transaction boundaries explicitly in tests.

### 14.2. Testing with `TransactionTemplate`

Another approach is creating a transaction and explicitly forcing a rollback:

~~~java
@Autowired TransactionTemplate transactionTemplate;
@Autowired ApplicationEventPublisher publisher;

@Test
void onlyRunsAfterRollback() {
    OrderPlacementAttempted event = createAttemptEvent();

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        status.setRollbackOnly();
    });

    // Assertion on a synchronous AFTER_ROLLBACK probe/listener.
    assertThat(rollbackProbe.received(event.attemptId())).isTrue();
}
~~~

`createAttemptEvent()` and `rollbackProbe` are hypothetical test fixtures to implement. With a **synchronous** `AFTER_ROLLBACK` callback, exiting `executeWithoutResult(...)` gives a clean observation point. If the listener uses `@Async`, poll the outcome condition with a timeout instead of asserting immediately; do not use fixed `Thread.sleep(...)` calls to simulate commit/rollback.

### 14.3. Minimum Test Matrix

| Scenario | Expectation for `AFTER_ROLLBACK` | Additional verification |
| --- | --- | --- |
| Commit succeeds | Not invoked | `AFTER_COMMIT` (if present) runs properly |
| Rollback after publish | Invoked | No rolled-back order record remains persisted |
| Error occurs before publish | No callback for unpublished event | Dedicated failed-request tracking if needed |
| Publish outside transaction | Not invoked by default | How the application handles non-transactional calls |
| Checked exception without rollback config and TX commits | Not invoked | `rollbackFor` rules |
| Transaction marked rollback-only | Invoked on actual rollback | Presence/absence of `UnexpectedRollbackException` |
| Listener writes audit via `REQUIRES_NEW` | Audit commits independently | Transaction/table/unique constraint |
| Process crashes before callback | May be missed | Independent durability/recovery mechanism |
| Reprocessing the same attempt ID | Does not create duplicate audit/side effects | Idempotency and data constraints |

## 15. Checking Module Boundaries When Handling Rollbacks

A listener in an operations or monitoring module can receive events from `ordering`, yet it must not directly read `ordering`'s repository or entities looking for the "rolled-back order": after rollback, that record may not exist, and importing internal implementations breaks module boundaries.

Keep the public API clean:

~~~text
com.example.shop
├── ordering/
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlacementAttempted.java
│   └── internal/
│       ├── OrderCreationService.java
│       └── OrderRepository.java
└── operations/
    ├── package-info.java
    └── internal/
        ├── OrderRollbackAuditListener.java
        ├── RollbackAuditService.java
        └── RollbackAuditRepository.java
~~~

Pair this with an architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The test verifies dependencies and named interfaces according to current Spring Modulith rules. **It does not prove that rollback callbacks ran**, so pair it with the transaction tests from the previous section.

### Why Must Event Payloads Not Be Treated as Committed Data?

`OrderPlacementAttempted` may contain an `orderId` generated inside a transaction about to roll back. Consumers may infer only that **an attempt with that ID occurred during execution**, never that a corresponding `OrderEntity` currently exists in the DB.

If a consumer needs to look up state after rollback, use **independently persisted data/state with its own lifecycle** or a failure contract containing the necessary details; do not force consumers to depend on rolled-back entities.

## 16. Reliability: Business Failure Does Not Mean the Publication Was Persisted

In Spring Modulith, application events can be published entirely within the same JVM. Event delivery reliability must be evaluated across at least three layers:

| Layer | Question | Corresponding control |
| --- | --- | --- |
| **Source transaction** | Was the event published before/outside/after commit? Which transaction rolled back? | `@Transactional`, phase listener, transaction manager |
| **Publication and callback** | Is there a record of incomplete work to recover after a crash? | Registry/persistence/outbox per configured mechanism |
| **Consumer side effects** | Does redelivery create duplicate data/emails? | Idempotency, separate transaction, key-aware target APIs |

When the source transaction rolls back, a publication **written inside that very transaction** is normally not a durable record for reprocessing. If the business genuinely requires persisting and emitting **failure events**, there must be a storage mechanism independent of the failing transaction.

### Options Based on Real Requirements

| Requirement | Design to consider |
| --- | --- |
| Only need best-effort metrics on rollback | `AFTER_ROLLBACK` listener |
| Audit logging where losing records in a crash window is acceptable | `AFTER_ROLLBACK` calling a `REQUIRES_NEW` service, with tests/idempotency |
| Never lose track of failed requests | Persist request/attempt **before** the failure-prone step in an independent transaction; workflow updates outcome |
| Send failure events to external systems | Record failure/outbox in an independent transaction, externalization/recovery, and idempotent consumers |
| Orchestrate mandatory steps upon failure | Stateful workflow/saga with compensation, not relying solely on rollback callbacks |

**Do not treat retries as a way to recover an event that was never persisted.** Retries can only redo work for which the system still holds evidence or state to locate it.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `publishEvent(OrderFailed)` and assuming the order rolled back | Event may be received before rollback, or transaction still commits | Use an attempt event; distinguish phases from actual outcomes |
| Using `@EventListener` to send emails inside a transaction | Sends emails for rolled-back orders | `AFTER_COMMIT` listener for success-only side effects |
| Thinking `@ApplicationModuleListener` automatically reports rollbacks | Post-commit listeners are not rollback listeners | Use `AFTER_ROLLBACK` or a dedicated failure workflow |
| Writing audits inside a rollback callback without opening a new transaction | DB writes may fail to commit as expected | `REQUIRES_NEW` bean with an explicit transaction |
| Treating any exception as a rollback | Checked exceptions may not roll back | Define explicit `rollbackFor` policy and inspect actual outcome |
| Catching exceptions and continuing without marking rollback | Transaction commits; rollback listener does not run | Handle errors properly and mark rollback |
| Expecting savepoint rollbacks to trigger every `AFTER_ROLLBACK` listener | `NESTED` is not necessarily a full rollback | Test against your transaction manager and propagation |
| Using `@Async` and assuming callbacks are durable | Crashes can lose tasks | Persist request/outbox/registry state when genuinely needed |
| Using the registry to "save every rolled-back event" | Publications inside a rolled-back TX may also roll back | Design an independent source for failure events |
| Testing only by calling the listener method directly | Does not test transaction lifecycle | Integration tests with real transactions |
| Putting `@Transactional` on a test and waiting for `AFTER_COMMIT` | Test rolls back by default so `AFTER_COMMIT` does not run | Trigger a real commit and verify the phase |
| Querying `OrderRepository` after rollback for provisional records | Record may no longer exist; violates module boundaries | Use event contracts or separately persisted failure state |

## 18. Hands-On Exercise: Observing and Recording Rollbacks

**Context:** The application has `ordering` and `operations` modules. Some order creation attempts fail final checks and must roll back. `operations` wants to count failures; `notification` sends confirmations only for orders that genuinely commit.

### Part A — Structure and Event Contract

1. Create `ordering` and `operations` modules as Spring Modulith packages.
2. Expose `OrderPlacementAttempted(UUID attemptId, UUID orderId, Instant attemptedAt)` in `ordering.events` via `@NamedInterface("events")`.
3. Restrict `operations` to depend on `ordering::events`; do not import the ordering module's repository.
4. Write `ApplicationModules.of(ShopApplication.class).verify()` to catch internal/cyclic dependencies.

### Part B — Two Listeners on Different Phases

1. Create a publisher emitting `OrderPlacementAttempted` inside the order creation transaction.
2. Create an `AFTER_ROLLBACK` listener recording a metric in `operations`.
3. Create an `AFTER_COMMIT` listener illustrating a reaction when the order succeeds.
4. Run both commit and rollback cases and compare which listener executes.
5. Try throwing an error **before publishing** and explain why the rollback callback for that event does not run.

### Part C — Writing Audits in a New Transaction

1. Create `RollbackAuditService` with `@Transactional(propagation = REQUIRES_NEW)`.
2. Have the rollback listener call that service and insert `attemptId` into a table with a unique constraint.
3. Verify the rolled-back order row does not exist while the independent audit row can exist.
4. Reprocess the same `attemptId` to confirm no duplicate audit record is created.
5. Describe the failure window between rollback and audit commit. List what additional measures are required if audit records must never be lost.

### Part D — Operational Questions

- If the system stops immediately after rollback, are metrics/audits guaranteed to be recorded?
- If the publisher fails to open a transaction due to self-invocation, will the rollback listener run?
- If a child `REQUIRES_NEW` transaction commits while the outer transaction rolls back, which phase does an event inside the child transaction bind to?
- If publishing failure events to a broker, where would you write a durable outbox so it does not roll back together with the order?

### Acceptance Checklist

| Criterion | Expected evidence |
| --- | --- |
| Event API does not expose internal packages | Spring Modulith verification passes |
| Real rollback after publish | `AFTER_ROLLBACK` invoked; `AFTER_COMMIT` not invoked |
| Successful commit | `AFTER_COMMIT` invoked; `AFTER_ROLLBACK` not invoked |
| Listener writes separate audit | Audit row commits via a new transaction |
| No provisional order data after rollback | Database assertion after transaction |
| Safe reprocessing | Unique constraint / check by attempt ID |
| Understands durability limits | Distinguishes in-memory callbacks from durable workflows/outboxes |

## 19. Self-Check Questions

**Question 1. Does `@TransactionalEventListener(AFTER_ROLLBACK)` mean the event is created only after rollback?**

No. The event is usually published **while the transaction is active**, and the listener binds to the rollback phase. The handler is triggered only once the source transaction finishes rolling back via synchronization.

**Question 2. If `publishEvent(...)` is called outside a transaction, does the rollback listener run?**

By default no, because there is no transaction to register a rollback phase on. Do not enable fallback merely to simulate a non-existent rollback outcome.

**Question 3. If you use `@ApplicationModuleListener` to receive `OrderPlacementAttempted`, will a transaction rollback trigger it?**

No. `@ApplicationModuleListener` is designed for post-commit reactions, not rollback notifications.

**Question 4. Why does writing to the database inside a post-rollback listener require `REQUIRES_NEW`?**

Because the source transaction has ended and resources may still be bound during the callback; a new transaction that actually commits is required to save the independent audit.

**Question 5. Does throwing a checked exception always make a rollback listener run?**

No. It depends on Spring's rollback rules and application configuration. Only when the transaction **genuinely rolls back** does `AFTER_ROLLBACK` apply.

**Question 6. Does the registry automatically guarantee that a failure event published inside a rolled-back transaction survives a crash?**

No. A publication written inside a rolled-back transaction may also be aborted. If failures must be durably recorded, use an independent transaction or a stateful workflow persistence design.

**Question 7. Can an `AFTER_ROLLBACK` listener "undo" an email sent before commit?**

No. Emails are external side effects outside the database transaction. Prevent this by not sending confirmations before source commit; if already sent, you may need a correction or compensation workflow.

## 20. Summary

**Events after rollback** in Spring are primarily **callbacks triggered when the transaction containing the `publishEvent` call terminates with a rollback**, via `@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)`. They are useful for metrics, cleanup, or policy-based failure recording, yet they do not automatically create durable failure events or reverse external side effects.

When applying this in Spring Modulith, keep contracts in public APIs, place listeners inside the modules owning those reactions, identify **which transaction contains the event**, use `REQUIRES_NEW` if the callback must persist independent data, and test with real rollbacks. When failure events must never be lost, use stateful persistence or a durable outbox/workflow alongside recovery, idempotency, and observability. Only by clearly separating **rollback callbacks**, **commit events**, and **reliable event delivery** can modules communicate via events without breaking boundaries or drawing false conclusions about consistency.
