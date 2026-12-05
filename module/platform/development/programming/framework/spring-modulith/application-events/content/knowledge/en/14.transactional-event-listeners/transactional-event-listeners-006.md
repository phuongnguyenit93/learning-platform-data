# No transaction: does a transactional event listener run?

## 1. The problem: published yet the listener doesn't react

In **SPRING_MODULITH_APPLICATION_EVENTS**, Spring Modulith modules use application events to communicate without depending on each other's implementations. For example, the `orders` module publishes `OrderPlaced`, the `notifications` module sends an email, and the `reporting` module updates reports. Secondary tasks usually must run **after business data commits successfully**, avoiding sending a confirmation email for a rolled-back order.

Spring provides `@TransactionalEventListener` to bind listener invocation timing to the transaction lifecycle. However, there is an easy-to-miss pitfall:

**If an event is published without an eligible active transaction, `@TransactionalEventListener` does not handle that event by default.**

For example, a method annotated with `@TransactionalEventListener` is never called even though `ApplicationEventPublisher.publishEvent(...)` executed without errors. The publisher logs "published," while the receiver shows no logs, exceptions, or processing records.

This is not "Spring randomly dropping an event": without a transaction, the framework cannot determine the `AFTER_COMMIT` or `AFTER_ROLLBACK` timing of that transaction. Skipping the event is part of the **default semantics**. This lesson focuses on how to diagnose it, choose `fallbackExecution`, fix transaction boundaries, and test so business side effects are not lost.

## 2. Why does `@TransactionalEventListener` need a transaction?

`@TransactionalEventListener` is a transaction-aware variant of `@EventListener`. It lets a method be invoked when a transaction reaches a specific phase:

| `TransactionPhase` | Meaning when a valid transaction exists |
| --- | --- |
| `BEFORE_COMMIT` | Invoked before the transaction commits; commit failure or rollback is still possible |
| `AFTER_COMMIT` | Invoked after the transaction commits successfully; **default** when `phase` is omitted |
| `AFTER_ROLLBACK` | Invoked after the transaction rolls back |
| `AFTER_COMPLETION` | Invoked after the transaction ends, regardless of commit or rollback |

The framework uses transaction synchronization to register a callback for the listener. A listener with `phase = AFTER_COMMIT` is not simply "run after the `publishEvent(...)` line"; it must know **which transaction committed**.

When no suitable transaction exists, those phases **do not exist to wait on**. By default, the listener skips the event unless the developer explicitly enables `fallbackExecution = true`.

```mermaid
flowchart TD
    A["publishEvent(OrderPlaced)"] --> B{"Eligible active transaction exists?"}
    B -->|"Yes"| C["Register callback for phase"]
    C --> D{"How does transaction finish?"}
    D -->|"Commit"| E["AFTER_COMMIT listener runs"]
    D -->|"Rollback"| F["AFTER_COMMIT does not run"]
    B -->|"No"| G{"fallbackExecution = true?"}
    G -->|"No (default)"| H["Transactional listener is skipped"]
    G -->|"Yes"| I["Fallback invokes listener without waiting for commit"]
```

The diagram considers **`AFTER_COMMIT`** and standard thread-bound transactions. For other phases, the corresponding callback triggers according to the table above. Fallback does not simulate a commit: it simply permits event handling despite the absence of a transaction.

## 3. Comparison when publishing without a transaction

Suppose an event is published from a method **with no active transaction**, and the application uses the default synchronous multicaster with no other async configuration:

| Listener declaration | Behavior when published outside a transaction | Key point to remember |
| --- | --- | --- |
| `@EventListener` | Runs immediately via standard dispatch | Does not wait for commit; side effects can occur before writes elsewhere finish |
| `@TransactionalEventListener` | **Does not run** | Defaults to `phase = AFTER_COMMIT` and `fallbackExecution = false` |
| `@TransactionalEventListener(fallbackExecution = true)` | Runs via fallback path | No transaction to wait on; may run at publish time |
| `@Async @EventListener` | Dispatched to executor per async config | Does not inherently guarantee post-commit or durability |
| `@Async @TransactionalEventListener` | Still does not run by default without a transaction | `@Async` does not create a transaction for the publisher |
| `@ApplicationModuleListener` | Follows default transactional semantics; not intended to accept arbitrary non-transactional events | Does not enable fallback by default; check publish context |

Even when a listener runs, that does not guarantee sending an email or updating an external system will succeed. Publishing an event within the same JVM **is not inherently a durable queue or message broker**.

## 4. Minimal example reproducing the behavior

### 4.1. Event contract belonging to the publishing module's API

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

`eventId` identifies an event for correlation and retry deduplication; `orderId` identifies the order. The event type lives in the `orders` module's public API, without requiring consumers to import internal entities or repositories.

### 4.2. Publisher without a transaction

```java
// com/example/shop/orders/internal/OrderEventTrigger.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderEventTrigger {
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderEventTrigger(ApplicationEventPublisher events, Clock clock) {
        this.events = events;
        this.clock = clock;
    }

    // Intentionally WITHOUT @Transactional to illustrate a design mistake.
    public void emitWithoutTransaction(UUID orderId) {
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, Instant.now(clock)));
    }
}
```

This snippet assumes no outer transaction opened by the caller; the project must supply a `Clock` bean. Looking at the method signature alone is not enough to prove there is no transaction: it might be called from another service that already opened one.

### 4.3. Two listeners, two different outcomes

```java
// Example with two listener beans in the same Spring application context.
@Component
class OrdinaryOrderListener {
    @EventListener
    public void on(OrderPlaced event) {
        System.out.println("Ordinary listener: " + event.orderId());
    }
}

@Component
class AfterCommitOrderListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        System.out.println("After-commit listener: " + event.orderId());
    }
}
```

When `emitWithoutTransaction(...)` is called from a non-transactional context, the regular listener prints the first line; **the post-commit listener does not print the second line**. `publishEvent(...)` still returns normally. If the method is later called **from a real active transaction**, the post-commit listener gets registered and runs only when the transaction commits.

> **Primary diagnostic:** Do not check solely "was the publisher called?" Check whether **a transaction actually exists at the moment `publishEvent` is invoked**.

## 5. `fallbackExecution = true`: allows running, creates no commit

Spring allows choosing to handle events even without a transaction:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderLoggingListener {
    private final OrderAuditLogger auditLogger;

    OrderLoggingListener(OrderAuditLogger auditLogger) {
        this.auditLogger = auditLogger;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT,
            fallbackExecution = true
    )
    public void on(OrderPlaced event) {
        auditLogger.record(event.eventId(), event.orderId());
    }
}
```

`OrderAuditLogger` is an illustrative application-defined abstraction. Distinguish these behaviors:

| Context at publish time | Behavior of the listener above |
| --- | --- |
| Transaction present, then commits | Waits for `AFTER_COMMIT` phase and runs |
| Transaction present, then rolls back | **Does not run** because expected phase is `AFTER_COMMIT` |
| No transaction | Runs via fallback path, **without waiting for a commit** |

In other words, enabling fallback gives **the same listener two different semantics depending on how the publisher is called**. With a transaction, it handles post-commit; without a transaction, it executes at publish time (or via async if the listener is configured asynchronously).

### Risks of overusing fallback

- If the publisher thinks data is committed while another service is still writing, the listener may read unready state.
- If the event is meaningful only after successful persistence, fallback weakens the contract "the event corresponds to committed business state."
- The fallback path does not automatically persist publications to a durable registry, nor does it grant retries or a transaction for side effects.
- A bug where the publisher is called outside a transaction can be **masked** instead of detected and fixed.
- If the listener accesses an external system, there is no source database transaction to correlate success/failure.

**When to consider it?** A listener that only logs diagnostics or performs best-effort work can accept both transactional and non-transactional callers, with the dual-mode contract documented and tested.

**When not to use it?** If emails, payment integrations, or read-model updates must only happen after business data commits, **do not use fallback as a substitute for a transaction**. Fix the publishing service and design proper publication durability.

## 6. Real-world reasons a publisher has no transaction

### 6.1. Method forgot `@Transactional`

A command handler saves data and publishes an event without a shared transaction boundary:

```java
public UUID place(PlaceOrderCommand command) {
    var order = orders.save(command);
    events.publishEvent(new OrderPlaced(
            UUID.randomUUID(), order.id(), Instant.now(clock)));
    return order.id();
}
```

If the repository opens its own transaction and commits before returning, the subsequent publish occurs **after the repository's transaction**. The `AFTER_COMMIT` listener has no matching transaction to register against.

You cannot simply read a repository method name or spot an annotation on a lower-level method and conclude the event lies inside the caller's transaction.

### 6.2. Self-invocation causes `@Transactional` not to apply

```java
@Service
class OrderWorkflow {
    public void run(PlaceOrderCommand command) {
        placeAndPublish(command); // Calls this.method: may bypass the proxy.
    }

    @Transactional
    public void placeAndPublish(PlaceOrderCommand command) {
        // Saves and publishes, assuming it is inside a transaction.
    }
}
```

Under standard **Spring proxy** transaction management, an internal call on the same object does not pass through the transactional proxy, so `@Transactional` on `placeAndPublish(...)` may fail to open a transaction. A cleaner fix is moving the transactional operation into a separate bean and invoking it via a Spring-managed bean/proxy, or designing an appropriate transactional entry point.

Similar situations: instantiating objects with `new` instead of letting Spring manage them, calling from a constructor before the proxy is ready, annotating methods not intercepted in the active configuration, or transaction management not being enabled/configured properly.

### 6.3. `@Async` changes threads and transaction context

```java
@Async
public void publishLater(UUID orderId) {
    events.publishEvent(new OrderPlaced(
            UUID.randomUUID(), orderId, Instant.now(clock)));
}
```

If `publishLater(...)` is called from a `@Transactional` method, the source transaction **does not automatically transfer to the executor thread**. When the event is published on the async thread, transactional listeners may be skipped even though the caller is still in a transaction or just committed.

`@Async` does not mean "run after commit," nor does it create a new transaction unless the invoked method itself has proper transactional configuration. Never copy `TransactionSynchronizationManager` or `EntityManager` across threads to try dragging the source transaction along.

### 6.4. Scheduled jobs, message consumers, or startup hooks

A scheduled job, `CommandLineRunner`, startup callback, or broker message consumer may lack a transaction wrapping the business method:

```java
@Scheduled(fixedDelayString = "PT1M")
public void scanAndPublish() {
    for (UUID id : pendingOrders.findIds()) {
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), id, Instant.now(clock)));
    }
}
```

`pendingOrders.findIds()` is an illustrative abstraction. A `@Scheduled` method **does not open a transaction automatically**. If a job must update state and emit an event in the same transaction, invoke a transactional service per order or per batch with a clearly defined scope.

### 6.5. Propagation deliberately avoids opening a transaction

| `@Transactional(propagation = ...)` | Behavior when called without a transaction |
| --- | --- |
| `REQUIRED` (default) | Opens a new transaction |
| `REQUIRES_NEW` | Opens a new transaction |
| `MANDATORY` | Throws an exception because an existing transaction is required |
| `SUPPORTS` | Runs without an actual transaction if the caller has none |
| `NOT_SUPPORTED` | Runs outside a transaction; suspends an existing transaction if present |
| `NEVER` | Only allows running without a transaction; errors if caller has one |

`SUPPORTS` is especially misleading: having `@Transactional` **does not always mean a real transaction exists**. With `NOT_SUPPORTED`, publishing inside the method is intentionally detached from any transaction; default transactional listeners usually have no transaction to bind to.

### 6.6. Publishing in tests where the test transaction never commits

A `@Transactional` test is typically **rolled back** at the end by Spring TestContext. The event is published *with a transaction*, yet `AFTER_COMMIT` listeners do not run because the test transaction never commits. This differs from **no transaction**; distinguish them by checking whether a transaction is active and whether it ends in commit or rollback.

## 7. Inspecting transactions at the exact point in time

When suspecting a listener is being skipped, log diagnostics **right before `publishEvent(...)`**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.transaction.support.TransactionSynchronizationManager;

final class TransactionDiagnostics {
    private static final Logger log =
            LoggerFactory.getLogger(TransactionDiagnostics.class);

    static void logAtPublish() {
        log.info("actualTx={}, synchronizationActive={}, txName={}",
                TransactionSynchronizationManager.isActualTransactionActive(),
                TransactionSynchronizationManager.isSynchronizationActive(),
                TransactionSynchronizationManager.getCurrentTransactionName());
    }
}
```

The first two methods **are not synonymous**:

- `isActualTransactionActive()` indicates whether an actual transaction is bound to the thread under traditional synchronous transaction management.
- `isSynchronizationActive()` indicates synchronization is active. In certain propagation modes like `SUPPORTS`, a synchronization scope can exist **without an actual resource transaction**.

Therefore, to confirm business semantics, do not treat the synchronization flag alone as proof a database transaction can commit. Understand the transaction manager type, propagation, thread, and actual proxy call path.

**Limitation:** `TransactionSynchronizationManager` relies on thread-bound context for imperative transactions. With reactive transactions, transaction state lives in the Reactor context under a different model; do not use these two ThreadLocal flags as a universal probe for reactive flows.

Operationally, log only essential diagnostic metadata alongside event type, `eventId`, thread name, and method name; do not log full payloads containing sensitive data.

## 8. Preferred fix: open a transaction on the use case owning the change

If the event means "the order has been durably recorded," the publisher should emit it **inside the business transaction**, once business rules are satisfied:

```java
// File: com/example/shop/orders/internal/OrderPlacementService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPlacementService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderPlacementService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        var saved = orders.create(command);
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), saved.id(), Instant.now(clock)));
        return saved.id();
    }
}
```

This is illustrative code; you must supply `OrderRepository`, `PlaceOrderCommand`, the returned order type, and `Clock`. The `place(...)` method must be invoked **through a Spring-managed bean/proxy**, not internally from another method on the same bean bypassing the proxy.

Expected outcome:

1. `OrderPlacementService.place(...)` is called through the transactional proxy; a transaction starts.
2. `orders.create(...)` persists changes and `events.publishEvent(...)` emits the event **within the same transaction**.
3. `@TransactionalEventListener(AFTER_COMMIT)` registers a callback against this transaction.
4. If commit succeeds, the listener triggers; if it rolls back, the listener does not run.

**However:** placing publish inside a transaction **does not by itself guarantee the event survives a crash immediately after commit**. For critical operations, check the Event Publication Registry and a suitable storage backend to durably record publications within that transaction.

## 9. Fix when you don't want annotations: `TransactionTemplate`

`TransactionTemplate` makes transaction boundaries explicit, convenient for jobs and entry points not relying on proxy annotations:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class OrderBatchPublisher {
    private final TransactionTemplate transactions;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderBatchPublisher(
            TransactionTemplate transactions,
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.transactions = transactions;
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    public UUID process(PlaceOrderCommand command) {
        return transactions.execute(status -> {
            var saved = orders.create(command);
            events.publishEvent(new OrderPlaced(
                    UUID.randomUUID(), saved.id(), Instant.now(clock)));
            return saved.id();
        });
    }
}
```

When `TransactionTemplate` is configured with the right transaction manager, the `execute(...)` callback runs inside a proper transaction; `AFTER_COMMIT` callbacks trigger after that transaction commits.

Check the `TransactionTemplate`'s propagation and the case where it **joins an outer transaction**: if it merely joins, the actual commit point belongs to the outer transaction, not when the template callback ends. Do not use `TransactionTemplate` to wrap a remote HTTP operation in a "fake transaction."

## 10. When the business flow intentionally has no transaction, what should you choose?

Not every event needs to be tied to a database transaction. For example, an in-memory notification like "configuration reloaded," a UI event, or a best-effort cache invalidation with no commit/rollback meaning.

There are three intentional options:

### Option A: Regular `@EventListener`

```java
@Component
class LocalCacheListener {
    @EventListener
    public void on(CacheInvalidated event) {
        cache.evict(event.key());
    }
}
```

If the callback should run immediately on publish and is unrelated to transactions, `@EventListener` usually expresses intent more accurately. `CacheInvalidated` and `cache` are illustrative examples. Do not assume this event has retries or durability if the JVM stops.

### Option B: Intentional fallback

Use `@TransactionalEventListener(fallbackExecution = true)` if you **truly want** the same listener to run after commit when a transaction exists, or run immediately when none exists. Document the dual-mode contract and test both.

### Option C: Create a real business transaction, or switch to an appropriate architecture

If downstream consumers must know a business operation completed durably, yet the source is a message broker, remote API, or batch flow lacking a suitable database transaction, model an explicit **durable unit of work**:

- Write state/outbox to the database inside a real transaction, then publish for post-commit listeners.
- Process directly via a business API if the result is needed before replying to the caller.
- Use a consumer/broker with acknowledgments and proper retry/idempotency mechanisms, instead of trying to rely on the `AFTER_COMMIT` phase of a nonexistent transaction.

Do not "open an empty transaction" just to force `@TransactionalEventListener` to fire when there is no business state to commit. An empty transaction shifts callback timing yet **provides no useful atomicity guarantee** between an external event source and the database.

## 11. `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` so cross-module listeners run **asynchronously, after commit, and in the consumer's own transaction**. It is a common choice for sending notifications or updating projections when the publisher has a transaction:

```java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderReportListener {
    private final ReportProjection projection;

    OrderReportListener(ReportProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        projection.applyOnce(event.eventId(), event.orderId());
    }
}
```

`ReportProjection.applyOnce(...)` is an application-designed API; it must prevent duplicate processing to tolerate retries. It is essential to separate **the transaction used to decide whether to trigger the listener** from **the transaction the listener uses to write data**:

| Part | Transaction |
| --- | --- |
| Publisher `orders` | Order-creation transaction, at event publish time |
| `AFTER_COMMIT` callback registration | Bound to the publisher's transaction |
| `@ApplicationModuleListener` listener | Handler's own separate transaction when triggered |
| External API/email | Does not automatically join publisher or consumer database transactions |

If `orders` publishes `OrderPlaced` **outside a transaction**, the listener's ability to open its own transaction when executing **does not register a post-commit callback** at the publisher. Those two concerns must be addressed separately.

### Event Publication Registry does not fix missing transactions

Spring Modulith's Event Publication Registry can track publications to supported transactional listeners when the application configures a suitable storage implementation. However, if the required transaction is absent at publish time:

- Do not assume the registry created a durable publication record for an untriggered listener.
- There is no publisher commit to enforce atomicity between business data and the publication.
- Retries only help when a publication **was validly recorded** and a corresponding recovery mechanism exists.
- An event existing only in memory does not become a durable message merely because the listener method carries a Spring Modulith annotation.

Therefore, when an `@ApplicationModuleListener` does not run, check **the publisher's transaction first**, before investigating storage, serialization, executors, and recovery mechanisms.

## 12. Differences in reactive environments

The examples above focus on thread-bound imperative transactions. Starting with **Spring Framework 6.1**, transactional event listeners also support **reactive transactions** managed by `ReactiveTransactionManager`. However, in the reactive stack, transaction state lives in the **Reactor context**, not `ThreadLocal`.

Therefore:

- Do not use imperative `TransactionSynchronizationManager.isActualTransactionActive()` to detect reactive transactions.
- Publishing events from a reactive transaction must ensure the transaction context reaches listeners via a supported mechanism; Spring documentation describes `TransactionalEventPublisher` for attaching transaction context to the event source.
- Do not assume `ApplicationEventPublisher.publishEvent(...)` inside an arbitrary reactive callback sees a transaction via `ThreadLocal`.
- If your Spring Modulith project uses imperative persistence, test transactions on that stack first; do not mechanically apply reactive solutions.

**Important:** "no transaction on the current thread" and "no reactive transaction" are two different statements. Always identify the actual transaction manager and execution model before diagnosing.

## 13. Integration tests verifying default and fallback

Tests must distinguish **publishing without a transaction**, **transaction commit**, and **transaction rollback**. The example below uses a Spring Boot test context with an active `PlatformTransactionManager` and `TransactionTemplate`; your project needs an appropriate transaction manager configuration.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(NoTransactionEventIntegrationTest.ListenerConfiguration.class)
class NoTransactionEventIntegrationTest {

    @Autowired ApplicationEventPublisher events;
    @Autowired TransactionTemplate transactions;
    @Autowired Probe probe;

    record ProbeEvent(UUID eventId) {}

    static class Probe {
        final AtomicInteger strict = new AtomicInteger();
        final AtomicInteger fallback = new AtomicInteger();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void strictAfterCommit(ProbeEvent event) {
            strict.incrementAndGet();
        }

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_COMMIT,
                fallbackExecution = true
        )
        public void afterCommitOrFallback(ProbeEvent event) {
            fallback.incrementAndGet();
        }
    }

    @TestConfiguration
    static class ListenerConfiguration {
        @Bean
        Probe probe() {
            return new Probe();
        }
    }

    @BeforeEach
    void reset() {
        probe.strict.set(0);
        probe.fallback.set(0);
    }

    @Test
    void withoutTransaction_onlyFallbackRuns() {
        events.publishEvent(new ProbeEvent(UUID.randomUUID()));

        assertEquals(0, probe.strict.get());
        assertEquals(1, probe.fallback.get());
    }

    @Test
    void afterCommit_bothListenersRun() {
        transactions.executeWithoutResult(status -> {
            events.publishEvent(new ProbeEvent(UUID.randomUUID()));
            // No listener is invoked before commit.
            assertEquals(0, probe.strict.get());
            assertEquals(0, probe.fallback.get());
        });

        assertEquals(1, probe.strict.get());
        assertEquals(1, probe.fallback.get());
    }

    @Test
    void afterRollback_neitherListenerRuns() {
        transactions.executeWithoutResult(status -> {
            events.publishEvent(new ProbeEvent(UUID.randomUUID()));
            status.setRollbackOnly();
        });

        assertEquals(0, probe.strict.get());
        assertEquals(0, probe.fallback.get());
    }
}
```

**Condition for meaningful tests:** do not place `@Transactional` on the test class or on `withoutTransaction_onlyFallbackRuns()`; the test must run in a context with no outer transaction. The listeners in this example are **synchronous**, without `@Async`, so asserting immediately after commit is valid. For `@ApplicationModuleListener` or `@Async` listeners, await results with a timeout rather than assuming the handler finished as soon as `TransactionTemplate.execute...` returns.

In a real project, tests may need to declare a `TransactionTemplate` bean if current auto-configuration does not supply one; do not infer from this example alone that every Spring Boot project provides that bean.

### Testing the "published yet listener doesn't run" scenario

Do not merely mock `ApplicationEventPublisher` and assert `publishEvent(...)` was called. Such a mock does not run the real event listener infrastructure and **does not prove post-commit execution**. Integration tests must go through the Spring application context, transaction manager, and registered listeners.

When verifying database state, let real transactions **commit or roll back**, rather than keeping a default test transaction that always rolls back on teardown.

## 14. Diagnostic workflow when listener logs are missing

If a user reports "the order saved, yet no email was sent," follow this sequence:

1. **Identify the entry point:** did an HTTP request, job, callback, async task, or message consumer invoke the publisher?
2. **Locate the publish point:** was `publishEvent(...)` actually called with the expected event class?
3. **Verify the actual transaction:** right before publish, verify transaction manager, propagation, proxy, and thread.
4. **Check completion outcome:** if a transaction existed, did it commit or roll back? `AFTER_COMMIT` listeners only run on commit.
5. **Check listener registration:** was the bean scanned, and do method signature, phase, and condition match?
6. **Check fallback:** if receiving non-transactional events is intentional, was `fallbackExecution` set and the semantic difference accepted?
7. **Check async:** was the event published inside an executor; which bean actually opens a transaction?
8. **Check registry:** if relying on durability, was a publication record created and are storage backend/recovery configured?
9. **Check consumer errors:** was an exception swallowed, did a thread pool reject the task, or did downstream fail?
10. **Verify with tests:** reproduce all three cases—*no transaction / commit / rollback*—and verify retries or restarts if business requirements demand them.

Do not conclude "the event was lost" simply because listener logs are absent; the transaction may have rolled back and the listener skipped it by design, or an async listener may be delayed. Distinguish **skipped by contract**, **incomplete**, **redelivered**, and **genuinely unrecoverable loss**.

## 15. Checklist before using transactional listeners

1. **Semantics:** Does the event truly need to be tied to commit/rollback of a business transaction?
2. **Publisher:** Is `publishEvent(...)` inside a valid active transaction at call time, not detached by self-invocation/`@Async`?
3. **Propagation:** Are `SUPPORTS`, `NOT_SUPPORTED`, or separate-transaction repository calls stripping the publisher's transaction?
4. **Phase:** Is the listener using `AFTER_COMMIT`, `BEFORE_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION` as required?
5. **Fallback:** If `fallbackExecution = true`, is immediate non-transactional execution documented and tested?
6. **Consumer:** Does it open a new transaction when writing to the database post-commit, rather than relying on the finished transaction?
7. **Modulith:** Is `@ApplicationModuleListener` triggered from a transactional publisher and does the consumer depend only on public module events/APIs?
8. **Durability:** If post-commit tasks cannot be lost, does the publication registry or outbox persist atomically with business data?
9. **Retries and idempotency:** Does the event have a stable ID, and can the consumer tolerate redeliveries and downstream failures?
10. **Testing:** Are there tests for no-transaction, commit, rollback, async, restart/recovery, and observability matching SLAs?

**Takeaway:** `@TransactionalEventListener` by default **skips events when there is no transaction**, because no commit/rollback phase can be determined to trigger the callback. `fallbackExecution = true` enables immediate fallback execution **without creating a transaction or post-commit guarantees**. In Spring Modulith, prefer placing `publishEvent(...)` inside a **real business transaction**, using `@ApplicationModuleListener` when appropriate for async post-commit handling, and adding the Event Publication Registry, retries, idempotency, and tests whenever reliable event delivery is required.
