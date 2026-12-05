# AFTER_COMPLETION Phase in Transactional Event Listeners

## 1. Why is AFTER_COMPLETION needed?

When an **Orders** module processes an order-confirmation request, the transaction can either **commit** or **roll back**. The **Notifications** module should send a confirmation notification only after commit; however, an observability component might want to know **that the transaction attempt has finished**, regardless of outcome. Spring Framework provides `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)` to express the second type of work.

In a **SPRING_MODULITH_APPLICATION_EVENTS** architecture, cross-module communication using application events reduces direct dependencies, yet does not eliminate transaction rules. Designers must answer: *when is the event published, has the source transaction ended yet, does the callback run on rollback, and does the listener have its own write transaction?*

**Definition:** `AFTER_COMPLETION` is the execution phase for a transactional event listener **after the transaction has finished**, not restricted to the successful commit branch. It is not an alias for `AFTER_COMMIT`, nor does it automatically supply an outcome parameter to the listener method.

This lesson belongs to the **Transactional listener** chapter, focusing on the `AFTER_COMPLETION` phase, proper usage, and its relationship with `@ApplicationModuleListener`, the registry, retries, testing, and event observability.

### Learning outcomes

After this lesson, you can:

- Explain when `AFTER_COMPLETION` is triggered and why the callback also runs on rollback.
- Distinguish `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.
- Identify side effects that **must not** be placed in a callback executed for every outcome.
- Distinguish post-completion listener callbacks from the `TransactionSynchronization.afterCompletion(int status)` API that carries outcome status.
- Persist data in a new transaction when needed, avoiding lingering committed-transaction resource traps.
- Design appropriate cleanup, audit, metrics, idempotency, and recovery tasks.
- Write commit/rollback/no-transaction tests and verify listeners are properly configured.

## 2. Comparison table of the four phases

| Phase | Timing | Runs on rollback? | Common purpose |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before commit step | Not a post-rollback callback | Checks/extra actions that must complete before commit |
| `AFTER_COMMIT` | After successful commit | **No** | Reacting to committed business facts |
| `AFTER_ROLLBACK` | After rollback | **Yes** | Cleanup or observing rollback |
| **`AFTER_COMPLETION`** | **After the transaction ends** | **Yes**; also runs on commit | Cleanup/observation independent of outcome |

`@TransactionalEventListener` defaults to **`AFTER_COMMIT`** if `phase` is omitted.

~~~mermaid
flowchart TD
    A["Publisher publishes event in T1"] --> B{"How does transaction T1 end?"}
    B -->|Commit| C["AFTER_COMMIT"]
    B -->|Rollback| D["AFTER_ROLLBACK"]
    C --> E["AFTER_COMPLETION"]
    D --> E
~~~

The diagram shows the phases that may trigger depending on the outcome. Do not infer from the box order that all callbacks execute in a fixed sequence across listeners with different `@Order` values. A listener registered for `AFTER_COMPLETION` receives the callback **once when the associated transaction finishes**, not once per branch.

### Most common misconception

Suppose a service publishes `OrderConfirmed` before commit. Even though the event name implies "confirmed," the transaction **can still fail** after publishing. An `AFTER_COMPLETION` listener will receive the callback even when the Order rolls back to its previous state. Therefore, do not use this phase to send an "order confirmed" email or award loyalty points for a paid order.

Distinguish **an event representing a processing attempt** (e.g., `OrderConfirmationAttempted`) from **an event representing a committed business fact** (e.g., `OrderConfirmed` consumed by an `AFTER_COMMIT` listener).

## 3. Timeline from publish to completion

An illustrative service:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.confirm();
    orders.save(order);

    publisher.publishEvent(new OrderConfirmationAttempted(
            UUID.randomUUID(), orderId, Instant.now(clock)
    ));
}
~~~

`OrderConfirmationAttempted` only asserts that a confirmation attempt was emitted inside the transaction, not that the transaction succeeded. The snippet assumes the domain model and repository are defined.

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders
    participant DB as Database
    participant P as Event Publisher
    participant L as AFTER_COMPLETION listener
    Client->>O: confirmOrder(orderId)
    O->>DB: BEGIN T1
    O->>DB: update Order
    O->>P: publish OrderConfirmationAttempted
    alt Commit succeeds
        O->>DB: COMMIT T1
    else Rollback
        O->>DB: ROLLBACK T1
    end
    P-->>L: after completion callback
    L->>L: Cleanup or metric
~~~

**The completion milestone** is when the transaction actually finishes, not when the Java method publishes the event, and not when all consumers have finished processing.

In a workflow spanning multiple modules and transactions, completion of the Orders transaction does not guarantee the Notifications or Reporting transactions have finished.

## 4. Declaring AFTER_COMPLETION in Java

An example focused on cleanup:

~~~java
package com.acme.shop.observability;

import com.acme.shop.orders.OrderConfirmationAttempted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ConfirmationCleanupListener {

    private final AttemptContextRegistry contexts;

    public ConfirmationCleanupListener(AttemptContextRegistry contexts) {
        this.contexts = contexts;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    public void on(OrderConfirmationAttempted event) {
        contexts.removeIfPresent(event.attemptId());
    }
}
~~~

`AttemptContextRegistry` is an illustrative abstraction for transient data keyed by `attemptId`. The business rule here is: *whether the transaction succeeds or fails, the attempt's temporary context is no longer needed after completion*.

Callback properties:

- It is registered as a **Spring event listener**, so the class must be a Spring bean.
- With standard transactions supporting synchronization, the framework defers handling until the `AFTER_COMPLETION` phase.
- Without a transaction, the listener does not receive events by default unless `fallbackExecution` is explicitly enabled.
- This annotation **does not create asynchronous execution automatically**.
- The method does not receive `TransactionStatus` or a `boolean committed` argument from the annotation.

Keep cleanup operations short, idempotent, and resource-bounded. If a resource must be released even when the JVM stops abruptly, a callback is only part of the solution; you need TTLs, leases, or reconciliation.

## 5. AFTER_COMPLETION does not provide the outcome to the method

This is a critical point:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void on(OrderConfirmationAttempted event) {
    // Only the event payload is available, no COMMITTED/ROLLED_BACK parameter.
}
~~~

`TransactionPhase` determines **when to invoke**. You cannot add an `int completionStatus` parameter to the method and expect Spring to inject the outcome code.

If a consumer must distinguish commit from rollback, there are three options:

| Need | Solution |
| --- | --- |
| Run only if committed | `@TransactionalEventListener(phase = AFTER_COMMIT)` |
| Run only if rolled back | `@TransactionalEventListener(phase = AFTER_ROLLBACK)` |
| Single callback needing outcome code | `TransactionSynchronization.afterCompletion(int status)` |

Do not query the database inside the callback and guess the old transaction's outcome based on current state: another transaction may have updated the data, or business state may not map 1-to-1 to the transaction's outcome.

## 6. Two specialized listeners instead of guessing the outcome

Suppose a team wants to count both successful completions and rollbacks:

~~~java
@Component
public class ConfirmationOutcomeListener {

    private final ConfirmationMetrics metrics;

    public ConfirmationOutcomeListener(ConfirmationMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void committed(OrderConfirmationAttempted event) {
        metrics.confirmationCommitted();
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void rolledBack(OrderConfirmationAttempted event) {
        metrics.confirmationRolledBack();
    }
}
~~~

For a transaction with a definite outcome, only the matching commit or rollback branch is invoked for that event. That is cleaner than attaching an `AFTER_COMPLETION` listener and relying on a flag inside an event constructed **before commit** to guess the outcome.

If you need a total count of finished transactions, you can add an `AFTER_COMPLETION` listener incrementing `attempt_finished_total`, but **never name the metric `orders_confirmed_total`** because that metric would include rollbacks.

### Should every rollback publish a domain event?

No. A rollback is merely an event about a technical transaction outcome. A business case rejecting an ineligible request can return a validation error instead of creating a domain event. Publish a dedicated event like `OrderRejected` only if it is a **business fact that needs to be stored and shared** with clearly designed transaction boundaries.

## 7. How is TransactionSynchronization.afterCompletion different?

Spring provides the `TransactionSynchronization` interface. The callback:

~~~java
void afterCompletion(int status)
~~~

receives the transaction's completion status code.

| Status | Meaning |
| --- | --- |
| `STATUS_COMMITTED` | Transaction reported as committed |
| `STATUS_ROLLED_BACK` | Transaction reported as rolled back |
| `STATUS_UNKNOWN` | Transaction state could not be determined reliably |

An observer example:

~~~java
package com.acme.shop.orders.internal;

import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Component
public class ConfirmationOutcomeObserver {

    private final ConfirmationMetrics metrics;

    public ConfirmationOutcomeObserver(ConfirmationMetrics metrics) {
        this.metrics = metrics;
    }

    public void register() {
        if (!TransactionSynchronizationManager.isSynchronizationActive()
                || !TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("No active transaction");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCompletion(int status) {
                        if (status == STATUS_COMMITTED) {
                            metrics.confirmationCommitted();
                        } else if (status == STATUS_ROLLED_BACK) {
                            metrics.confirmationRolledBack();
                        } else {
                            metrics.confirmationOutcomeUnknown();
                        }
                    }
                }
        );
    }
}
~~~

Inside a `@Transactional` use case, call `observer.register()` **while the transaction is active**. This callback binds to the current transaction, not automatically to other transactions or other JVMs.

### When should direct synchronization be used?

- When a single callback needs **the exact status**, including `UNKNOWN`.
- When building instrumentation tightly tied to the transaction manager.
- When the callback relates to a specific transaction rather than a broadly published domain event.

If you only need to react to a successfully committed business event, `@TransactionalEventListener(AFTER_COMMIT)` is simpler and more expressive. Do not use low-level status callbacks merely to replace all event listeners in a modular monolith.

## 8. Transaction resources may still linger after completion

A wrong assumption is: "Once we're in AFTER_COMPLETION, all persistence contexts are gone; calling a repository always starts a new transaction."

Under Spring's transaction synchronization semantics, after commit or completion, some transaction resources may **still remain temporarily bound to the thread during callbacks/cleanup**. If a callback accesses the DB using `REQUIRED`, it can participate in the finished transaction's resource without a new commit for the newly changed data.

The code below is risky:

~~~java
@Component
public class AuditListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    public void on(OrderConfirmationAttempted event) {
        auditRepository.save(AttemptAudit.finished(event.attemptId()));
    }
}
~~~

Do not assume `save(...)` will produce a durable record. The outcome depends on the transaction manager, resources, and how the service/repository manages transactions.

### Use REQUIRES_NEW when writing separate state

~~~java
@Service
public class AttemptAuditService {

    private final AttemptAuditRepository audits;

    public AttemptAuditService(AttemptAuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordFinished(UUID attemptId) {
        audits.save(AttemptAudit.finished(attemptId));
    }
}
~~~

The listener then calls `auditService.recordFinished(event.attemptId())` **through the Spring bean/proxy**, creating a new transaction independent of the completed one.

**Note:** `REQUIRES_NEW` solves the **data-write** boundary, not guaranteeing the callback will definitely run after a JVM crash. If auditing every attempt is mandatory, design a durable log/outbox/reconciliation source rather than relying solely on in-memory callbacks.

## 9. AFTER_COMPLETION cannot roll back the source transaction

Consider this scenario:

~~~text
T1 Orders: COMMIT Order
T1 completion: invoke cleanup
cleanup: throws exception
~~~

By the time cleanup throws an error, T1 **has already committed**. You cannot use this exception to reverse the commit. On the rollback branch, the source transaction has already rolled back as well.

The framework handles exceptions in after-completion callbacks according to the transaction synchronization/transaction manager mechanism; do not assume they always propagate back like an exception from a synchronous pre-commit `@EventListener`. In particular, never use "throw an exception in AFTER_COMPLETION" as a control flow tool to determine whether a business transaction succeeds or fails.

### Designing safe cleanup

- Keep work short; avoid network calls without timeouts.
- Handle repeated execution without errors (idempotent cleanup).
- Log/emit metrics when cleanup fails.
- If resources must be released even if the process stops, use TTLs/leases/reconciliation or a recoverable data source.
- Do not store unbounded transient data in singleton fields assuming every callback will always run.

If you only need to release resources within the same call stack unrelated to a transaction, `try/finally` is usually easier to reason about than `AFTER_COMPLETION`.

## 10. Why shouldn't you send emails in AFTER_COMPLETION?

This is a classic architectural mistake:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void on(OrderConfirmed event) {
    emailClient.sendConfirmation(event.orderId());
}
~~~

If Orders publishes `OrderConfirmed` before commit and then the transaction rolls back, the callback **still runs** and can send a false email: the customer receives a confirmation for an order that was never committed in the `CONFIRMED` state.

A better approach:

~~~java
@Component
public class OrderConfirmedListener {

    private final NotificationService notifications;

    public OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.enqueueIfAbsent(event.eventId(), event.orderId());
    }
}
~~~

With Spring Modulith's `@ApplicationModuleListener`, the listener is designed for **post-commit**, asynchronous communication in a separate transaction. `enqueueIfAbsent` should persist an idempotent notification job; a separate worker sends the email outside the source transaction according to proper rules.

**Do not equate** `@ApplicationModuleListener` with `@TransactionalEventListener(AFTER_COMPLETION)`. Modulith's shortcut targets post-commit, not every transaction outcome.

## 11. Is AFTER_COMPLETION automatically asynchronous?

**No.** Declaring `@TransactionalEventListener(phase = AFTER_COMPLETION)` does not spawn another thread. In standard thread-local transaction setups, the callback usually executes when the transaction manager finishes, and heavy work can increase request latency.

For lightweight cleanup/metrics, a synchronous listener can be appropriate. If offloading to an executor is truly needed:

~~~java
@Component
public class AsyncCleanupListener {

    @Async("lifecycleExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    public void on(OrderConfirmationAttempted event) {
        cleanupService.cleanup(event.attemptId());
    }
}
~~~

Prerequisites:

1. Enable `@EnableAsync`.
2. Register an executor named `lifecycleExecutor` in the Spring context.
3. Ensure the listener class/method is intercepted by a Spring proxy.
4. Ensure the event holds immutable data—never pass an `EntityManager`, HTTP request, or JDBC connection.
5. Configure appropriate queue capacity, rejection policy, timeout, and shutdown policy.

When the completion callback submits a task, actual execution can happen **later**, outside the original thread/transaction context. An in-RAM executor queue is not a durable queue for recovery after a process crash.

### Combining async with a new transaction

If the callback must write to the DB:

~~~java
@Component
public class AsyncAttemptAuditListener {

    @Async("lifecycleExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void on(OrderConfirmationAttempted event) {
        auditRepository.save(AttemptAudit.finished(event.attemptId()));
    }
}
~~~

This is an illustrative combination whose AOP proxy/transaction and executor behavior must be verified. Do not use it for side effects that assert a commit succeeded; `AFTER_COMPLETION` still fires on the rollback branch.

## 12. When there is no transaction: fallbackExecution

Given this code:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void on(OrderConfirmationAttempted event) {
    cleanupService.release(event.attemptId());
}
~~~

If the publisher emits the event **outside an eligible transaction**, the listener is **not invoked** by default. This differs from a standard `@EventListener`.

Spring supports the attribute:

~~~java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMPLETION,
        fallbackExecution = true
)
public void on(OrderConfirmationAttempted event) {
    cleanupService.release(event.attemptId());
}
~~~

When no transaction exists, fallback allows execution per the listener's policy. However, the callback running **does not prove** a transaction committed or rolled back: there simply was no transaction to wait for.

Avoid enabling fallback if the callback means "only after a real transaction ends." If events come from a non-transactional scheduler/batch job, clarify the architecture: should the use case start a transaction, or should it use a regular listener/independent cleanup task?

## 13. Rollback-only and checked exceptions

A transaction can roll back even when the business method does not throw an explicit exception to the caller. For example:

~~~java
@Transactional
public void confirm(UUID orderId) {
    publisher.publishEvent(new OrderConfirmationAttempted(
            UUID.randomUUID(), orderId, Instant.now()
    ));

    TransactionAspectSupport.currentTransactionStatus().setRollbackOnly();
}
~~~

In this case, the `AFTER_COMPLETION` callback is still called when the transaction finishes with a rollback. Never use "the method returned" as proof of a successful commit.

`@Transactional` rollback rules depend on exception type and configuration: common defaults roll back on `RuntimeException` and `Error`; for checked exceptions, evaluate `rollbackFor`, `noRollbackFor`, or application transaction configuration. **The actual outcome** matters more than guessing from a catch block.

An event published early may represent the fact of an "attempt," but not yet the fact of "order confirmed" for post-commit consumers.

## 14. Transaction propagation and which transaction an event binds to

When a use case calls multiple `@Transactional` methods, the event binds to **the transaction whose synchronization is active at publish time**, not simply the method or module name.

| Propagation | Impact on event completion |
| --- | --- |
| `REQUIRED` | Joins existing transaction; listener waits for that transaction to finish |
| `REQUIRES_NEW` | Opens a separate transaction; events published here bind to completion of the new transaction |
| `NESTED` | May use a savepoint depending on transaction manager; does not automatically trigger an independent completion callback per savepoint |
| `NOT_SUPPORTED` | Suspends current transaction; transactional listeners may not run by default |

Example:

~~~text
T1 (Orders workflow) starts
    T2 (REQUIRES_NEW) writes audit + publishes AuditRecorded
        T2 COMMITS
        T2's AFTER_COMPLETION runs
    T1 continues
    T1 ROLLS BACK
~~~

The callback bound to T2 can already have run even if T1 later rolls back. **T2's outcome is not T1's outcome.**

If you need to observe the outermost transaction's outcome, register synchronization or publish the event within the appropriate outer transaction.

### A savepoint is not a new transaction

`NESTED` with a savepoint does not share the semantics of `REQUIRES_NEW`. Rolling back a savepoint does not necessarily trigger an independent `AFTER_COMPLETION`. Do not build business logic expecting every savepoint rollback to fire a transactional event completion like a physical transaction.

## 15. Reactive transaction considerations

Imperative transactions typically use a thread-bound transaction context. In reactive programming, transactions propagate via the **Reactor context**, so the thread-local assumptions of all earlier examples cannot be applied directly.

In Spring Framework versions supporting transactional events in reactive transactions, the transaction context must be carried via the appropriate reactive mechanism; `TransactionalEventPublisher` can be used when transaction context needs to be attached to the event for listener processing.

If your project uses WebFlux/R2DBC or a reactive transaction manager:

- Do not call imperative `TransactionSynchronizationManager` assuming a reactive transaction is present.
- Check which reactive transaction/event APIs are supported in your Spring version.
- Keep this lesson's `TransactionTemplate` and `PlatformTransactionManager` examples separate from reactive workflows.
- Write tests targeting actual reactive transactions/contexts.

## 16. AFTER_COMPLETION and Event Publication Registry

Spring Modulith provides the **Event Publication Registry** to track application event delivery to transactional listeners when a suitable storage backend is configured, and supports republishing incomplete publications per the capabilities of your version and infrastructure.

However, `AFTER_COMPLETION` is a phase choice requiring careful evaluation:

- Because the callback runs on rollback too, do not treat it as a signal that "the business event definitely committed."
- If publication records are written inside the source transaction, those records can **roll back with the transaction**. Hence do not expect a standard registry to automatically retain audit history for rolled-back transactions.
- Do not assume every `AFTER_COMPLETION` listener has the same retry/registry semantics as post-commit `@ApplicationModuleListener`; verify listener registration and backend behavior.
- The registry tracks publication/handling—do not turn it into a source of `COMMITTED` or `ROLLED_BACK` outcomes for every transaction.
- There is no end-to-end exactly-once guarantee across an external database, broker, or email provider.

### What if rolled-back transactions must also be recorded?

You can design:

1. An attempt record created in an **independent** durable transaction per business requirement, if tracking must survive rollback.
2. Clear-outcome callbacks via `AFTER_COMMIT`/`AFTER_ROLLBACK` or `TransactionSynchronization.afterCompletion(status)`.
3. Outcome updates in `REQUIRES_NEW` keyed by business key/idempotency key.
4. Reconciliation if the process crashes before the callback or the outcome status is `UNKNOWN`.

Using an in-memory callback **cannot promise** every failed transaction is audited if the JVM dies abruptly. Stronger guarantees require an explicit persistence/recovery architecture.

## 17. Retries, idempotency, and side effects in callbacks

Good cleanup should be idempotent:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void on(OrderConfirmationAttempted event) {
    temporaryCache.removeIfPresent(event.attemptId());
}
~~~

Conversely, awarding loyalty points:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void on(OrderConfirmationAttempted event) {
    loyalty.creditPoints(event.orderId(), 100);
}
~~~

is wrong, because the callback runs after rollback and duplicate processing could credit points twice.

A better solution is publishing a clear business event like `OrderPaid` and using a post-commit listener:

~~~java
@ApplicationModuleListener
public void on(OrderPaid event) {
    loyalty.creditOnce(event.eventId(), event.orderId());
}
~~~

`creditOnce` must rely on a database constraint or a processed-event record inside the consumer's transaction, not merely a `Set<UUID>` in a singleton listener. Retries after processing errors can cause the consumer to receive the same event again, even long after the publisher committed.

## 18. Scenarios requiring a phase decision

| Requirement | Choose mechanism | Reason |
| --- | --- | --- |
| Stop a timer when transaction ends | `AFTER_COMPLETION` | Common across every outcome |
| Clean temporary memory bound to transaction attempt | `AFTER_COMPLETION` | Independent of commit or rollback |
| Count committed transactions | `AFTER_COMMIT` | Excludes rollbacks |
| Count rolled-back transactions | `AFTER_ROLLBACK` | Rollbacks only |
| Single callback recording exact outcome including UNKNOWN | `TransactionSynchronization.afterCompletion(status)` | Provides status parameter |
| Create email job after order confirmed | `@ApplicationModuleListener` / `AFTER_COMMIT` + new transaction | Committed fact |
| Send event to CRM outside JVM | Appropriate post-commit externalization/outbox | Never publish rolled-back state |
| Audit every attempt even on JVM crash | Durable audit/workflow + reconciliation | In-memory callback is insufficient |
| Release a lease that must expire even if JVM dies | TTL/lease + cleanup | Callback may not run after crash |

**Decision question:** is this action valid **only on commit**, **only on rollback**, or **on every completion**? Pick the phase from that answer, not just because a phase name sounds like "the latest."

## 19. Testing commit, rollback, and no-transaction cases

The most important test proves `AFTER_COMPLETION` runs after **both outcomes**.

### 19.1. Simple test probe

~~~java
public record TxProbeEvent(UUID id) {}

@Component
public class TransactionPhaseProbe {

    private final Set<UUID> completed = ConcurrentHashMap.newKeySet();
    private final Set<UUID> committed = ConcurrentHashMap.newKeySet();
    private final Set<UUID> rolledBack = ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    public void completed(TxProbeEvent event) {
        completed.add(event.id());
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void committed(TxProbeEvent event) {
        committed.add(event.id());
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void rolledBack(TxProbeEvent event) {
        rolledBack.add(event.id());
    }

    public boolean hasCompleted(UUID id) { return completed.contains(id); }
    public boolean hasCommitted(UUID id) { return committed.contains(id); }
    public boolean hasRolledBack(UUID id) { return rolledBack.contains(id); }
}
~~~

This is a **test probe**, not a production idempotency mechanism. Assume Java imports `UUID`, `Set`, `ConcurrentHashMap`, transaction annotations, and Spring bean registration are in place in the test context.

### 19.2. Integration test with TransactionTemplate

~~~java
@SpringBootTest
class AfterCompletionIntegrationTest {

    @Autowired PlatformTransactionManager txManager;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired TransactionPhaseProbe probe;

    @Test
    void afterCompletionRunsForCommit() {
        UUID id = UUID.randomUUID();
        TransactionTemplate tx = new TransactionTemplate(txManager);

        tx.executeWithoutResult(status ->
                publisher.publishEvent(new TxProbeEvent(id))
        );

        assertThat(probe.hasCompleted(id)).isTrue();
        assertThat(probe.hasCommitted(id)).isTrue();
        assertThat(probe.hasRolledBack(id)).isFalse();
    }

    @Test
    void afterCompletionRunsForRollback() {
        UUID id = UUID.randomUUID();
        TransactionTemplate tx = new TransactionTemplate(txManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(new TxProbeEvent(id));
            status.setRollbackOnly();
        });

        assertThat(probe.hasCompleted(id)).isTrue();
        assertThat(probe.hasCommitted(id)).isFalse();
        assertThat(probe.hasRolledBack(id)).isTrue();
    }

    @Test
    void listenerDoesNotRunWithoutTransactionByDefault() {
        UUID id = UUID.randomUUID();
        publisher.publishEvent(new TxProbeEvent(id));

        assertThat(probe.hasCompleted(id)).isFalse();
    }
}
~~~

The example assumes the project has Spring Boot Test, JUnit, AssertJ, a `PlatformTransactionManager`, and the probe bean; add imports/dependencies accordingly. The test **must not be wrapped** in an auto-rolling-back `@Transactional`, as that alters the commit boundary `TransactionTemplate` is meant to demonstrate.

Because this probe does not use `@Async`, assertions immediately after `executeWithoutResult` cleanly illustrate transaction completion. With async callbacks, await the final condition with a timeout and avoid fixed `Thread.sleep(...)`.

### 19.3. Other tests you should have

- With `fallbackExecution = true`, publish outside a transaction and verify the callback runs via fallback.
- With `TransactionSynchronization.afterCompletion(status)`, verify `COMMITTED` and `ROLLED_BACK`.
- Publish inside `REQUIRES_NEW`, then roll back the outer transaction; verify the event binds to the right transaction.
- Idempotent cleanup when logic is invoked repeatedly.
- Callback throwing an error without assuming the source transaction can roll back after completion.
- If writing to DB, verify the `REQUIRES_NEW` transaction actually commits, even on the source-transaction rollback branch.
- If survival across restarts is required, test crash/recovery using proper infrastructure, not just callback unit tests.

## 20. Production observability

Signals that must be **clearly distinguished**:

| Signal | What does it prove? |
| --- | --- |
| `AFTER_COMPLETION` callback invoked | Transaction reached the framework's completion milestone |
| `AFTER_COMMIT` callback invoked | Transaction committed according to the transaction manager |
| `AFTER_ROLLBACK` callback invoked | Transaction rolled back |
| `STATUS_UNKNOWN` from synchronization | Outcome cannot be determined with certainty |
| Publication recorded by registry | A tracking record exists for delivery, if configured |
| Listener completed | Listener finished per completion mechanism |
| External email/API succeeded | Separate side effect confirmed by the relevant source |

Sample log:

~~~text
event=OrderConfirmationAttempted attemptId=A1 listener=Cleanup phase=AFTER_COMPLETION
event=OrderConfirmationAttempted attemptId=A1 outcome=ROLLED_BACK observer=TxSynchronization
event=OrderConfirmed eventId=E1 listener=Notifications phase=AFTER_COMMIT
~~~

Monitor cleanup failures, commit/rollback counts, callback latency, lingering temporary resources, pending publications, and incomplete side effects. Event/attempt IDs belong in logs/traces, **not as unbounded-cardinality metric tags**.

Do not log full events containing sensitive data. `AFTER_COMPLETION` does not automatically turn a transaction event into an integration event; if cross-process distribution is needed, use an appropriate messaging/externalization mechanism.

## 21. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Treating AFTER_COMPLETION as after-commit | Sends emails/awards points on rollback | Use AFTER_COMMIT for business facts |
| Expecting method to accept completion status parameter | No outcome exists in listener signature | Use TransactionSynchronization |
| Putting a "committed" boolean in event before commit | Value may be wrong | Rely on actual outcome |
| Writing DB after completion without a new transaction | May not persist durably | REQUIRES_NEW via bean/proxy |
| Using after-completion as a durable queue | Callbacks can be lost on JVM crash | Proper durable audit/recovery |
| Enabling fallbackExecution unconditionally | Callback runs even without a transaction | Evaluate semantics and test |
| Putting heavy network I/O in sync callback | Increases request latency | Async/job and timeout |
| Writing failure audit inside a rolling-back transaction | Audit vanishes with the transaction | Persist outcome in an independent transaction |
| Treating child-transaction callback as parent outcome | Wrong conclusion | Identify real transaction boundaries |
| Assuming callbacks provide exactly-once | Duplicate or missed side effects can happen | Idempotency and reconciliation |
| Confusing @ApplicationModuleListener with AFTER_COMPLETION | Business listener runs under wrong condition | Understand the shortcut is post-commit only |
| Testing only commit | Fails to catch rollback bugs | Test commit, rollback, and no-tx |

## 22. Hands-on exercises

### Exercise 1 — Choose the phase

Choose the phase or synchronization for these requirements: (1) stop a timer after a transaction, (2) send a confirmation email, (3) count rollbacks, (4) record COMMITTED/ROLLED_BACK/UNKNOWN outcomes, (5) delete temporary data. Explain your selection criteria.

### Exercise 2 — Fix the anti-pattern

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void on(OrderPaid event) {
    loyalty.creditPoints(event.orderId(), 100);
}
~~~

Why can this code award points for a rolled-back transaction? Rewrite it using a post-commit listener and durable idempotency.

### Exercise 3 — Auditing on rollback

Design an audit mechanism that records the result of a payment attempt even when the business transaction rolls back. Distinguish between: the audit callback running in a live JVM versus guaranteeing the audit survives a JVM crash. Show how to use `REQUIRES_NEW` and reconciliation.

### Exercise 4 — REQUIRES_NEW inside T1

T1 calls T2 `REQUIRES_NEW`. T2 publishes an event and commits, but T1 rolls back. When does T2's `AFTER_COMPLETION` listener run? Does that outcome tell you T1 succeeded?

### Exercise 5 — Three-phase test

Use `TransactionTemplate` to publish an event in both commit and rollback branches and compare `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. Add a non-transactional case with default `fallbackExecution`.

## 23. Code review checklist

- [ ] AFTER_COMPLETION only serves work valid across **every outcome**.
- [ ] Business side effects valid only after commit are bound to AFTER_COMMIT.
- [ ] When exact status is required, synchronization or separate phases are used.
- [ ] Transaction outcome is never inferred from entity state or event timestamps.
- [ ] Callbacks writing to the DB open a new transaction when needed.
- [ ] REQUIRES_NEW is invoked through a Spring proxy.
- [ ] Failure modes when the callback throws an exception or the JVM crashes have been considered.
- [ ] No transactions, mutable JPA entities, or HTTP requests are passed into async events.
- [ ] If using async, executor, queue/rejection/shutdown policies, and tests are configured.
- [ ] If `fallbackExecution` is enabled, behavior without a transaction is well understood.
- [ ] Publication completion is not conflated with publisher commit.
- [ ] Idempotency and duplicate handling are enforced at the consumer on redelivery.
- [ ] Commit, rollback, rollback-only, no-tx, and nested transactions (if any) are tested.
- [ ] Metrics/logs/traces exist for cleanup and outcomes without exposing sensitive information.

## 24. Summary

**`TransactionPhase.AFTER_COMPLETION` represents "the transaction has ended," not "the business operation committed successfully."** The callback runs for both commit and rollback, making it suitable for cleanup, stopping timers, or outcome-agnostic observation. For business work that is meaningful only once source data is durably saved, use `AFTER_COMMIT` or Spring Modulith's `@ApplicationModuleListener`.

When exact completion status codes are needed, `TransactionSynchronization.afterCompletion(int status)` provides COMMITTED, ROLLED_BACK, or UNKNOWN. When writing data inside a callback, consider `REQUIRES_NEW` and durability design; the callback itself does not replace a registry/outbox or crash recovery mechanism.

Designing transaction phases properly helps a Spring Modulith architecture preserve clean business boundaries, execute post-commit handling accurately, and observe/recover events reliably.

### References

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — transaction phases and `fallbackExecution`.
- [Spring Framework — TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html) — `afterCompletion(int status)` callback.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — `@ApplicationModuleListener`, registry, and cross-module communication.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html) — `REQUIRED`, `REQUIRES_NEW`, `NESTED`.

> Illustrative code snippets omit imports and business beans to focus on transaction semantics; adapt them to your Spring version, transaction manager, and project infrastructure. In-depth Content QA belongs to a later step and is not performed in STEP 4.
