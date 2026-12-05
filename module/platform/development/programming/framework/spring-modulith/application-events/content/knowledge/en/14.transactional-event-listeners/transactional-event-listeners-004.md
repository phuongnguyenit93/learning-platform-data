# AFTER_ROLLBACK Phase in Spring Modulith Transactional Event Listeners

An application using Spring Modulith application events does not only need to react when a business operation **commits successfully**, but sometimes also needs to recognize when a **transaction has rolled back**: recording operational metrics, releasing temporary external resources outside the database, marking a failed attempt in an independent tracking system, or performing controlled compensation work.

In Spring Framework, `@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)` lets a listener react **after the transaction containing the event publication ends in rollback**. This is a lifecycle-based callback execution mechanism; it **does not automatically create a new transaction**, **does not guarantee the callback survives a JVM crash**, and **does not mean every exception causes the callback to run**.

This lesson belongs to the **Transactional listener** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. It focuses on accurately understanding the `AFTER_ROLLBACK` phase, designing events and listeners, distinguishing it from `AFTER_COMMIT`, handling side effects, configuring a new transaction when needed, pitfalls regarding the Event Publication Registry, retries/idempotency, testing, and observability so cross-module communication always preserves clear business boundaries.

> **Key point to remember:** The `AFTER_ROLLBACK` phase reflects **the source transaction's outcome**, not durable proof that "a business failure has been recorded." The callback only has a chance to run when the event is published inside an eligible transaction and that transaction actually rolls back.

## 1. When is AFTER_ROLLBACK needed?

Suppose the `orders` module is processing order creation. The flow may include writing data to the database, recording an attempt ID, and publishing an event. If the transaction rolls back, some auxiliary tasks may still need to know so they can clean up resources or measure failures.

Common scenarios:

| Need | Is `AFTER_ROLLBACK` suitable? | Why |
| --- | --- | --- |
| Record a metric counting rolled-back order transactions | Yes, if best-effort is acceptable | No need to write into the aborted source transaction |
| Release temporary external resources created during the attempt | Possibly, but needs durable compensation if critical | Post-rollback callback avoids cleanup on successful commit |
| Send an "order placed successfully" email | No | That email belongs to `AFTER_COMMIT` consequences |
| Write a failure history record **that must never be lost** | Should not rely solely on the callback | JVM may die before callback; new writes require a separate transaction |
| Publish a "place order failed" integration event with guaranteed delivery | Requires a dedicated workflow/outbox design | A publication belonging to a rolled-back transaction may not be durable |
| Undo database changes made inside the source transaction | Not needed | Database rollback already discarded those transaction changes |
| Release a hold on an external service created before rollback | May be needed, though stateful compensation workflow is preferred | External side effects are not rolled back automatically |

Common misconception: if code inserts an `Order` within the same transaction and then rolls back, the database has already discarded the `Order` row. An `AFTER_ROLLBACK` listener **does not need to and should not** execute `DELETE FROM orders`. Post-rollback work makes sense primarily for **resources outside the transaction**, observability, or data written in an independent transaction.

## 2. Phases of TransactionalEventListener

Spring Framework allows binding event handling to multiple points in the transaction cycle:

| Phase | Timing | Typical scenario |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before proceeding with commit | Work that must happen prior to commit and can affect the outcome |
| `AFTER_COMMIT` | After successful commit; the default | Generating invoices, sending notifications for committed facts |
| `AFTER_ROLLBACK` | After rollback | Observation/cleanup work related to a failed transaction |
| `AFTER_COMPLETION` | After completion, both commit and rollback | Cleanup or timing measurements independent of outcome |

`AFTER_ROLLBACK` and `AFTER_COMPLETION` **are not identical**. If behavior must run only on failure, choose `AFTER_ROLLBACK`. If both outcomes require cleanup, use `AFTER_COMPLETION`, while avoiding inferring a rollback simply because the callback ran.

### Commit vs. rollback timeline

```mermaid
flowchart TB
    A[Begin orders transaction] --> B[Modify data and publish event]
    B --> C{Transaction outcome}
    C -->|Commit succeeds| D[AFTER_COMMIT listeners]
    C -->|Rollback| E[AFTER_ROLLBACK listeners]
    D --> F[AFTER_COMPLETION]
    E --> F
```

In the diagram, phase-bound listeners only consider events published **within an active transaction** without enabling fallback arbitrarily. Do not interpret `publishEvent` as a signal that the transaction has ended.

## 3. Which public events should be used for rollback?

To avoid creating misleading business contracts, distinguish:

- **Committed-fact event**, e.g., `OrderPlaced`: `AFTER_COMMIT` listeners can rely on the fact that the order was saved.
- **In-transaction attempt event**, e.g., `OrderPlacementAttempted`: published while processing an attempt and usable with `AFTER_ROLLBACK` to know an attempt's transaction was aborted.
- **Durable failure-fact event**, e.g., `OrderPlacementFailed`: should only be claimed as recorded when the system genuinely has a separate workflow/transaction confirming and persisting the failed state.

Do not name an event `OrderPlaced` and then use an `AFTER_ROLLBACK` listener to report "order placed," because after rollback the fact "order placed" **is no longer true**.

Minimal public event example:

```java
// com.example.shop.orders.OrderPlacementAttempted.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlacementAttempted(
        UUID attemptId,
        UUID correlationId,
        Instant attemptedAt
) {}
```

The event above carries only safe metadata—no mutable JPA entities, transaction handles, or personal data. It describes **an attempt performed**, without claiming the order was committed.

### Event ownership still belongs to the business module

In a modular application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlacementAttempted.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── PlaceOrderService.java
│       └── OrderRepository.java
├── operations
│   └── internal
│       └── OrderRollbackObserver.java
└── notifications
    └── internal
        └── OrderPlacedListener.java
```

`orders` decides valid attempts/orders by its own rules. The `operations` module can listen to public events to observe failed transactions; it does not import `orders.internal.OrderRepository`. The `notifications` module listens to `OrderPlaced` at `AFTER_COMMIT` to send success notifications.

Do not create a "common-events" module containing all domain logic just for convenient imports everywhere. Events belong to the module owning the fact or an intentionally separated integration contract.

## 4. The publisher must execute inside a real transaction

Public command example:

```java
// com.example.shop.orders.PlaceOrder.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(UUID customerId, String sku, int quantity) {}
```

Application service:

```java
// com.example.shop.orders.internal.PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlacementAttempted;
import com.example.shop.orders.PlaceOrder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        UUID attemptId = UUID.randomUUID();

        // Attempt is registered within the current transaction.
        publisher.publishEvent(new OrderPlacementAttempted(
                attemptId,
                UUID.randomUUID(),
                Instant.now(clock)
        ));

        // Order and OrderRepository must be implemented in the orders module.
        // Subsequent persistence/validation errors can cause a rollback.
        Order order = Order.place(
                command.customerId(),
                command.sku(),
                command.quantity()
        );

        orders.save(order);
        return order.id();
    }
}
```

The snippet uses hypothetical `Order`, `OrderRepository`, and `Clock` beans, which must be added to run in a real project. It only illustrates **registering an event inside a transaction before the final outcome is known**.

When `place(...)` is invoked through a Spring transactional proxy, Spring opens a transaction and registers callbacks for matching listeners. If the transaction commits, the `AFTER_ROLLBACK` listener **is not run**. If the transaction rolls back after the event was published, the `AFTER_ROLLBACK` callback is triggered.

### What if an error occurs before publishing?

A listener cannot receive an event **that was never published**. For instance, if a command fails validation at the controller before entering `PlaceOrderService`, there is no publication bound to a transaction. If tracking every failed request is mandatory, observe at **the HTTP boundary or an outer non-transactional workflow**, rather than expecting `AFTER_ROLLBACK` to cover all business errors.

### What if the method returns, yet commit fails?

A transaction can fail at flush/commit time after the Java method returns. When the transaction manager decides to roll back and completes the rollback, `AFTER_ROLLBACK` can be called for events registered in that transaction. However, if the process dies before the callback, the application has no guarantee the callback will run.

## 5. A basic AFTER_ROLLBACK listener

Example of `operations` consuming `OrderPlacementAttempted` to record metrics not requiring durable persistence:

```java
// com.example.shop.operations.internal.OrderRollbackObserver.java
package com.example.shop.operations.internal;

import com.example.shop.orders.OrderPlacementAttempted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderRollbackObserver {

    private final RollbackMetrics metrics;

    OrderRollbackObserver(RollbackMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        metrics.incrementOrderRollback();
    }
}
```

`RollbackMetrics` in this example is a user-defined abstraction, such as a bean using a Micrometer counter; it is not a built-in Spring Modulith interface.

**Three key characteristics:**

1. `@TransactionalEventListener` binds the handler to a transaction phase; `AFTER_ROLLBACK` must be specified explicitly because the default phase is `AFTER_COMMIT`.
2. The handler **is not async by default**. With standard transaction managers, it can run on the thread completing the rollback.
3. An in-memory/best-effort metric may be appropriate, but it is not a reliable data source for mandatory financial or audit reporting.

If the callback runs slowly or calls a slow external system, it can still prolong the completion time of the transactional call. When offloading is needed, consider controlled async; async by itself does not guarantee durability either.

## 6. AFTER_ROLLBACK vs. @EventListener and AFTER_COMMIT

| Annotation | When does the handler run? | If the transaction rolls back? | Suitable for |
| --- | --- | --- | --- |
| `@EventListener` | Usually runs immediately at publish | May already have run **before** rollback | Lightweight handling intentionally tied to publisher flow |
| `@Async @EventListener` | Worker may run immediately upon publish | May run even if source rolls back | Tasks not dependent on committed facts |
| `@TransactionalEventListener` | Default `AFTER_COMMIT` | Does not run on rollback | Consequences of committed business operations |
| `@TransactionalEventListener(phase = AFTER_ROLLBACK)` | After rollback | Runs when rollback actually occurs | Observing/cleaning up aborted attempts |
| `@TransactionalEventListener(phase = AFTER_COMPLETION)` | After commit or rollback | Yes | Work applying to both outcomes |
| `@ApplicationModuleListener` | By Spring Modulith design: after commit, async, separate transaction | **Not** an AFTER_ROLLBACK listener | Cross-module reactions to committed facts |

Spring Modulith's `@ApplicationModuleListener` is a convenient shortcut for many post-commit tasks. **Do not substitute it for `@TransactionalEventListener(phase = AFTER_ROLLBACK)`** just because you want to handle failures: you need the specific phase and its transaction contract.

### Should you create two listeners for the same event?

If you want to measure both commit and rollback outcomes of an attempt, you can register two methods with different phases:

```java
@Component
class OrderAttemptOutcomeObserver {

    private final OrderAttemptMetrics metrics;

    OrderAttemptOutcomeObserver(OrderAttemptMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void committed(OrderPlacementAttempted event) {
        metrics.incrementCommittedAttempts();
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void rolledBack(OrderPlacementAttempted event) {
        metrics.incrementRolledBackAttempts();
    }
}
```

Assuming proper imports and beans placed in the right package, when **one** transaction ends, only one of the two commit/rollback phases is invoked; that is not a reason to claim "the listener was called twice."

Note: if multiple attempt events are published in the same transaction, **each event** can trigger a callback, not necessarily once per transaction. Do not equate callback count with rolled-back transaction count if one transaction can publish multiple attempts.

## 7. When does a rollback actually happen?

The `AFTER_ROLLBACK` phase is driven by **the final outcome of the transaction manager**, not by whether a method throws an exception.

Scenarios:

| Scenario | Final transaction outcome | Does `AFTER_ROLLBACK` run? |
| --- | --- | --- |
| Runtime exception escapes `@Transactional` method and default rollback applies | Rollback | Yes, if event was published and callback registered |
| Code calls `TransactionStatus.setRollbackOnly()` | Rollback | Yes |
| Code throws an exception but catches and handles it without marking rollback | May commit | No, if it ultimately commits |
| Checked exception escapes method with no matching rollback rule | May commit per traditional defaults | No, if it ultimately commits |
| Bad data causes commit/flush failure and transaction rolls back | Rollback | Yes, if callback was registered and process stays alive |
| Transaction commits successfully even though caller treats response as an error | Commit | No |
| No active transaction at publish time | No rollback phase | No by default |
| JVM is killed before Spring executes callback | Unknown / callback may not run | Not guaranteed |

Spring `@Transactional` defaults to rolling back on unchecked exceptions and `Error`; for checked exceptions, behavior depends on rollback rules, version, and configuration. Do not use "an exception occurred" as a proxy for transaction state.

### Rollback-only and UnexpectedRollbackException

An inner method can mark a transaction **rollback-only**, while an outer method catches the exception and continues:

```text
outerMethod()       // @Transactional
  -> innerMethod()  // same physical transaction, marks rollback-only
  -> catch or ignore exception
  -> outerMethod() returns
transaction manager -> rolls back
caller may receive UnexpectedRollbackException
AFTER_ROLLBACK callback -> runs after rollback outcome
```

If an event was published in this transaction, the listener still reacts to the rollback outcome. The outer method returning normally does not prove commit succeeded.

### REQUIRES_NEW and NESTED are not the same

- `REQUIRES_NEW` opens a **separate physical transaction**: an event published in that transaction binds to the outcome of that separate transaction, not automatically to the outer transaction.
- `NESTED` typically uses a savepoint within the same physical transaction when supported by the transaction manager: rolling back to a savepoint **is not equivalent** to rolling back the entire physical transaction and does not necessarily trigger `AFTER_ROLLBACK`.
- When an application must react specifically to a savepoint rollback, understand the transaction manager's lifecycle/savepoint support; do not expect an `AFTER_ROLLBACK` phase listener to act as a dedicated listener for every nested block.

This is one of the easiest places to introduce bugs in codebases with multiple service layers.

## 8. Writing data after rollback: mandatory consideration of a new transaction

Per Spring Framework documentation, immediately after commit or rollback, transaction resources (such as a JDBC connection or persistence context) **may still remain bound to the thread** while completion callbacks execute. If a handler accesses the database at this point, it may participate in the old resource context with **no new commit**, causing writes not to persist as expected.

Therefore, if you need to save a failure record after rollback, call a **separate bean** using `@Transactional(propagation = Propagation.REQUIRES_NEW)`.

```java
// com.example.shop.operations.internal.RollbackAuditService.java
package com.example.shop.operations.internal;

import com.example.shop.orders.OrderPlacementAttempted;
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
        // Repository/record are user-defined types.
        repository.save(RollbackAuditRecord.from(event));
    }
}
```

Listener calling the service:

```java
// com.example.shop.operations.internal.PersistRollbackObserver.java
package com.example.shop.operations.internal;

import com.example.shop.orders.OrderPlacementAttempted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PersistRollbackObserver {

    private final RollbackAuditService audit;

    PersistRollbackObserver(RollbackAuditService audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        audit.record(event); // Independent transaction with its own commit.
    }
}
```

If using both the metrics listener and the audit listener from the two examples, they serve two different responsibilities; do not configure two listeners to write the same audit record without clear intent and idempotency.

**Note:** `REQUIRES_NEW` gives the write operation a new transaction **when the listener actually runs**. It **does not solve** cases where the JVM dies before the callback, a network error occurs while writing the audit, or the event was never published.

### Why is calling a `@Transactional` method on `this` not enough?

Default Spring AOP proxies do not apply transaction advice when a bean calls `this.record(...)` on its own method. Placing the transaction on **another service and calling through a Spring-managed bean** is the clear way to ensure `REQUIRES_NEW` takes effect.

### What if the audit record must exist even when rollback occurs?

Do not rely on an `AFTER_ROLLBACK` listener as the sole source of audit persistence. You need an **independent transaction** that records the attempt before/after processing per business policy, or a durable workflow/job tracking attempt state, failure state, and recovery mechanisms. That design carries different costs and semantics, but avoids relying on an in-memory callback when the process crashes severely.

## 9. Durability: does the Event Publication Registry guarantee AFTER_ROLLBACK?

Spring Modulith's **Event Publication Registry** records publications for transactional listeners via its integration mechanism. In standard persistence configurations, writing the publication happens **within the source business transaction**, ensuring events from committed business operations can be processed after commit and recovered if a listener fails.

This marks a crucial difference for `AFTER_ROLLBACK`:

**If the publication record is written inside the source transaction, when that transaction rolls back, the publication record rolls back as well.** Therefore, you cannot assume the registry is a durable store for `AFTER_ROLLBACK` notifications or tasks. Even though the listener may be called when Spring runs completion callbacks, do not assume a persisted publication remains available for retry after a restart.

| Scenario | What can be concluded |
| --- | --- |
| Source transaction commits | Publications stored in the same transaction can be durable and tracked per configured registry |
| Source transaction rolls back | Publications stored in the same source transaction are gone as well |
| `AFTER_ROLLBACK` listener runs immediately in-JVM and succeeds | Side effect may happen; does not mean a durable event record exists in the registry |
| JVM crashes after rollback but before callback | Cannot rely on in-memory callbacks for recovery |
| Side effect from rollback must execute after restart | Needs workflow/compensation/outbox/attempt record **in an independent transaction** |

The registry may recognize transactional listeners per framework configuration, yet **having a recognized listener does not turn a rolled-back record into a durable one**. Check the implementation, version, and transaction boundaries before making operational commitments.

### Contrast with AFTER_COMMIT

With `AFTER_COMMIT`, a properly configured registry can persist publications inside a source transaction **that committed** and mark them completed once the listener succeeds; incomplete publications can be recovered per API/policy.

With `AFTER_ROLLBACK`, the source transaction **cannot commit that publication record**. Hence, if "never lose failure information" is a business requirement, design a flow **independent of the aborted transaction** rather than mechanically applying the `AFTER_COMMIT` model.

## 10. Cleanup and compensation after rollback: limits of callbacks

A complex scenario occurs when the application reserves inventory in an external system and then the order database transaction rolls back. The external hold may still exist.

An `AFTER_ROLLBACK` callback can request releasing the hold:

```java
// Pseudocode: requires defining ExternalReservationClient and retry policy.
@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void releaseRemoteHold(OrderPlacementAttempted event) {
    reservationClient.releaseIfHeld(event.attemptId());
}
```

However, this is strictly **best-effort compensation**:

1. The JVM can die before the callback runs.
2. Network calls to the external system can fail.
3. The release request might succeed externally yet time out on the application side.
4. The callback could be registered multiple times or invoked across retries; releasing must be idempotent.
5. The callback must not depend on entities/rows that were rolled back in the database.

For high-reliability holds, real money, or critical resources, use a **durable workflow / Saga / compensation coordinator**:

- Persist an attempt/operation record in an independent transaction before calling the external service.
- Track states such as `RESERVING`, `RESERVED`, `RELEASE_PENDING`, `RELEASED`.
- Use a reliable worker with retries/backoff and idempotency keys to perform the release.
- Support periodic reconciliation with the external system to catch stuck holds.
- Log and alert when compensation cannot finish.

Do not confuse a post-rollback callback with a **distributed transaction**. Your application database transaction does not automatically roll back HTTP APIs, emails, payments, or brokers.

## 11. @Async with AFTER_ROLLBACK

If a rollback listener calls a slow service, you may consider asynchronous execution:

```java
// com.example.shop.operations.internal.AsyncRollbackObserver.java
package com.example.shop.operations.internal;

import com.example.shop.orders.OrderPlacementAttempted;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AsyncRollbackObserver {

    private final RollbackAuditService audit;

    AsyncRollbackObserver(RollbackAuditService audit) {
        this.audit = audit;
    }

    @Async("rollbackEventsExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        audit.record(event);
    }
}
```

The example assumes async execution is enabled via `@EnableAsync`, the `rollbackEventsExecutor` exists, and `RollbackAuditService` opens a `REQUIRES_NEW` transaction. Combining these annotations only **schedules post-rollback work** onto a worker; it does not guarantee scheduling succeeds if the executor is full or the JVM crashes.

### Thread context is not automatically inherited

Spring's thread-bound transaction does not propagate to an async worker. MDC, trace context, `SecurityContext`, and request-scoped beans are also not copied by default. You should:

- Put `attemptId`, `correlationId`, business type, and timestamp into an immutable event.
- Avoid passing lazy-loaded entities or connections from the rolled-back transaction.
- Use appropriate context-propagation integrations if tracing is required.
- Avoid relying on the HTTP request thread's identity to authorize sensitive side effects on workers.
- Monitor executor queue depth, rejections, processing duration, and handler errors.

If a rollback event carries sensitive details, do not dump all of it into logs or an internal multi-subscriber event just for debugging convenience.

### Does a callback exception undo the rollback?

No. When `AFTER_ROLLBACK` runs, the source transaction has already rolled back. An exception in the callback **cannot restore** rolled-back data. It may be logged or handled by completion/async infrastructure depending on configuration, but there is no source transaction left to "roll back again."

If the callback is important, it must have independent error management and a durable recovery mechanism; letting an exception merely get logged provides no operational guarantee.

## 12. Publishing outside a transaction and fallbackExecution

By default, `@TransactionalEventListener` **does not run** if an event is published without an active transaction:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_ROLLBACK
)
void on(OrderPlacementAttempted event) {
    // Does not run when published without a transaction.
}
```

Spring allows `fallbackExecution = true`:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_ROLLBACK,
    fallbackExecution = true
)
void on(OrderPlacementAttempted event) {
    // If there is no transaction, it may be invoked via fallback.
}
```

However, **fallback does not mean a rollback occurred**. Without a transaction, the listener is allowed to run along the fallback path, not because Spring observed a rollback outcome. For compensation or "only on rollback" audit logic, enabling fallback is **semantically dangerous**; it should usually remain `false` by default.

### Diagnosing a listener that does not run

If `@Transactional` is present yet `AFTER_ROLLBACK` does not run, check:

1. Did the publishing method actually execute inside a Spring-managed transaction?
2. Did the `@Transactional` call go through a proxy, or was it self-invocation?
3. Was the event published **before the transaction ended**?
4. Did the transaction ultimately **commit or roll back**?
5. Is a callback registered for the exact event type?
6. Did an async executor reject the task or was the application context shutting down?
7. Was the exception caught without marking rollback-only?
8. Did a different transaction propagation bind the event to an unexpected transaction?

The mere fact that a method threw an exception **is not enough** to conclude the transaction rolled back.

## 13. Testing AFTER_ROLLBACK with TransactionTemplate

To verify the phase, the clearest way is driving a real transaction with `TransactionTemplate`. Do not merely invoke `listener.on(event)` directly: a direct Java call **bypasses** Spring's registration and phase conditions.

### 13.1. Simple observer probe

Create a test bean counting rollback events:

```java
// com.example.shop.testing.RollbackProbe.java
package com.example.shop.testing;

import com.example.shop.orders.OrderPlacementAttempted;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class RollbackProbe {

    private final AtomicInteger rollbacks = new AtomicInteger();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderPlacementAttempted event) {
        rollbacks.incrementAndGet();
    }

    int count() {
        return rollbacks.get();
    }

    void reset() {
        rollbacks.set(0);
    }
}
```

This is a test helper, not a component to be used as durable auditing. Using `AtomicInteger` works for synchronous tests; if the listener runs asynchronously, wait on a condition with a timeout.

### 13.2. Rollback must invoke the listener; commit must not

```java
// com.example.shop.testing.RollbackPhaseTest.java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlacementAttempted;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class RollbackPhaseTest {

    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired RollbackProbe probe;

    @BeforeEach
    void reset() {
        probe.reset();
    }

    @Test
    void rollbackTriggersListener() {
        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(event());
            status.setRollbackOnly();
        });

        assertThat(probe.count()).isEqualTo(1);
    }

    @Test
    void commitDoesNotTriggerRollbackListener() {
        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(event());
            // Without setRollbackOnly, normal completion -> commit.
        });

        assertThat(probe.count()).isZero();
    }

    private static OrderPlacementAttempted event() {
        return new OrderPlacementAttempted(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.now()
        );
    }
}
```

This test assumes the Spring Boot test context has a real transaction manager, `RollbackProbe` is component-scanned, the application module event contract is available, and tests do not contend on the same probe concurrently. To test real code, use a suitable test database and prevent the test framework from opening an unexpected outer rolling-back transaction.

**Do not put `@Transactional` by default on test methods** when you need to explicitly test both commit and rollback, because test frameworks typically roll back after each test. That can cause listener observations to differ from expectations.

### 13.3. Essential test cases

| Case | Expected outcome |
| --- | --- |
| Publish in transaction then `setRollbackOnly()` | `AFTER_ROLLBACK` runs |
| Publish in transaction and commit | `AFTER_ROLLBACK` does not run |
| Publish outside transaction, default fallback `false` | Listener does not run |
| Checked exception does not roll back transaction per config | Does not run if it ultimately commits |
| Runtime exception actually leads to rollback | Listener runs if published and callback executes |
| Event not published before error | Listener cannot receive it |
| `REQUIRES_NEW` rolls back while outer transaction commits | Callback binds to inner transaction if event was published there |
| Listener writes DB via `REQUIRES_NEW` | Audit record exists after source rollback |
| JVM crashes before callback | Do not assume registry automatically holds durable publication |
| Async executor rejects task | Side effect must not be considered completed |
| Compensation invoked twice | Does not trigger dangerous duplicate external release/action |

### 13.4. Testing independent audit persistence

A solid integration test for `RollbackAuditService`:

1. Create an event with a deterministic `attemptId`.
2. Open a source transaction and publish the event.
3. Mark rollback-only and finish the transaction.
4. Query `RollbackAuditRecord` in a **new transaction** or after the callback.
5. Verify the attempt was persisted, even though the order data in the source transaction does not exist.
6. Verify unique constraints/idempotency when the callback is invoked again.

This test proves that **when the callback runs, writing data in a new transaction works**. It still does not prove the callback survives a JVM crash; that requirement must be ensured by a durable workflow design.

## 14. Observing and tracing rollback events

When investigating why an order was not created, distinguish:

- HTTP request rejected before entering a transaction.
- Use-case validation failed and the transaction rolled back.
- Transaction marked rollback-only in an inner method.
- Commit/flush failed in the database.
- Transaction rolled back, `AFTER_ROLLBACK` callback ran and completed.
- Transaction rolled back, but auxiliary callback failed or was never scheduled.

An **application-defined** structured log (not a default Spring Modulith format):

```json
{
  "eventType": "OrderPlacementAttempted",
  "attemptId": "81d61dc5-4f96-44bf-8b82-4b8045f674a3",
  "sourceModule": "orders",
  "listener": "operations.OrderRollbackObserver",
  "transactionPhase": "AFTER_ROLLBACK",
  "correlationId": "06f3e367-fb5e-429d-ab9d-f91df419416e",
  "callbackOutcome": "COMPLETED"
}
```

A log entry with `callbackOutcome = COMPLETED` only states that the callback executed; it does not prove an external action succeeded or ran exactly once.

Useful metrics:

| Metric | Interpretation |
| --- | --- |
| Total rolled-back transactions per use case | Detect spikes in business or DB errors |
| Executed rollback callbacks count | Distinguish event publish count from transaction count |
| Rollback callback execution time | Callback prolonging request completion |
| Failed audit write count | Assess dependency on separate DB |
| Pending/failed compensations count | Alert on unreleased external resources |
| Compensation completion latency | Analyze post-rollback eventual consistency |
| Attempt records needing reconciliation | Detect crash windows and missed callbacks |

Do not put payment details, sensitive customer data, or raw request bodies into events/logs solely for debugging convenience.

## 15. Anti-patterns when using AFTER_ROLLBACK

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `AFTER_ROLLBACK` like `AFTER_COMMIT` | Sends success notifications for failed transactions | Choose phase matching business truth |
| Using `@ApplicationModuleListener` to catch rollbacks | That listener is primarily for post-commit | Use `@TransactionalEventListener(phase = AFTER_ROLLBACK)` |
| Assuming throwing an exception always means rollback | Transaction may commit depending on rollback rules | Verify actual transaction outcome |
| Publishing event after transaction already finished | No callback bound to source transaction | Publish inside an active transaction |
| Writing DB audit directly in post-rollback callback without new TX | May lack a new commit | Call a `REQUIRES_NEW` service through a Spring proxy |
| Assuming registry alone persists all rollback events | Publication in same source transaction gets rolled back | Design audit/workflow in an independent transaction |
| Callback sends release to external API without retry/reconciliation | JVM crash or network error leaves hold stuck | Durable Saga/workflow, idempotency |
| Enabling `fallbackExecution = true` for rollback-only listener | Handler may run when no rollback happened | Keep fallback default `false` |
| Passing rolled-back JPA entity as callback input | Entity/state is untrustworthy or nonexistent | Use immutable event metadata |
| Believing post-rollback callback adds zero latency | Sync listener can still run on completion thread | Keep lightweight, consider managed async |
| Treating `NESTED` savepoint rollback as physical rollback | Callback does not run as expected | Understand propagation/savepoint semantics |
| Logging an error and treating compensation as done | External side effect has not succeeded | Track state and real recovery mechanisms |

## 16. Self-assessment exercises

### Exercise A — Distinguish phases

`OrderPlacementAttempted` is published inside a transaction, and then the transaction ends in three ways:

1. Transaction commits successfully.
2. Transaction rolls back via `setRollbackOnly()`.
3. There was no transaction at publish time.

Listener declaration:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void on(OrderPlacementAttempted event) {
    rollbackMetrics.increment();
}
```

**Question:** In which case(s) does the listener run? If `fallbackExecution=true` is enabled, what does the answer for case 3 mean?

### Exercise B — Audit logging after rollback

An `AFTER_ROLLBACK` listener calls a repository directly to save an error record, but the data is missing after the callback finishes.

**Question:** Why? How should the transaction boundary be fixed? Does that fix guarantee the audit record isn't lost if the JVM dies before the callback?

### Exercise C — Releasing an external hold

An application service calls an external inventory service to reserve stock, then the `orders` transaction rolls back. An `AFTER_ROLLBACK` listener sends a cancel-hold command.

**Question:** If the application crashes before the callback or the inventory service times out after receiving the command, is a callback-only solution reliable enough? Propose a workflow design to protect the resource.

<details>
<summary>Suggested solutions</summary>

**A:** The listener runs in case 2. It does not run on commit (1) and by default does not run without a transaction (3). If fallback is enabled, the callback can run in case 3 even though **no rollback occurred**, making it unsuitable for "only on rollback" semantics.

**B:** Old transaction resources may still be bound to the thread after rollback, yet there is no new commit for the write operation. Delegate to a separate bean with `@Transactional(propagation = REQUIRES_NEW)`. This commits the audit when the callback executes, **not** across a crash; a durable workflow/attempt record is needed if auditing is mandatory.

**C:** Not sufficient. Persist the attempt outside the source transaction, track hold/release state, use a worker with retries/backoff, idempotency keys, and reconciliation with the inventory system. The `AFTER_ROLLBACK` callback can act as an opportunistic optimization, not the sole recovery path.

</details>

## 17. Takeaways

- `@TransactionalEventListener(phase = AFTER_ROLLBACK)` runs after **the source transaction actually rolls back**, provided the event was published inside an eligible transaction.
- **Exception ≠ rollback**. Rely on the transaction manager's outcome; checked exceptions, caught exceptions, and rollback-only can produce different results than expected.
- `AFTER_ROLLBACK` differs from `AFTER_COMMIT` (default) and `AFTER_COMPLETION` (any outcome). Spring Modulith's `@ApplicationModuleListener` primarily serves **post-commit** flows, not the rollback phase.
- Post-rollback callbacks **are not automatically async**, do not open a new transaction, and do not guarantee durability; for DB writes, use a `REQUIRES_NEW` service.
- The Event Publication Registry typically writes publications in the source transaction. **If that transaction rolls back, the publication record rolls back too**, so do not assume the registry recovers missed rollback callbacks.
- For critical compensation/auditing, use durable workflows, retries, idempotency, and reconciliation. A rollback callback is one link in the chain, **not** a distributed transaction.
- Tests must verify real commit/rollback behavior using `TransactionTemplate`, test callbacks and new-transaction audits, and observe failure/compensation states.

**Official references:**

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TransactionalEventListener API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)
- [Spring Framework — TransactionSynchronization and afterCompletion](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html)
- [Spring Modulith — Working with Application Events and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
