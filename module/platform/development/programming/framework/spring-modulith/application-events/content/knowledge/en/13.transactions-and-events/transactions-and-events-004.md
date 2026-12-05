# Events Before Commit

## Lesson Objectives

In Spring Modulith, a module can change business state inside a transaction and call `ApplicationEventPublisher.publishEvent(...)` **before that transaction commits**. This is not wrong: an event can be created and published as part of business processing, while whether consumers are called **immediately**, **before commit**, or **after commit** depends on the listener type.

The common source of confusion is that the phrase **"events before commit"** has at least two interpretations:

1. **Publishing an event while the source transaction has not yet committed:** the producer calls `publishEvent` inside a `@Transactional` method; Spring may immediately invoke synchronous `@EventListener` methods.
2. **Receiving an event in the `BEFORE_COMMIT` phase:** the producer published the event earlier, yet `@TransactionalEventListener(phase = BEFORE_COMMIT)` is triggered only when Spring enters the transaction's pre-commit preparation phase.

These two moments are **not identical**. The `BEFORE_COMMIT` phase occurs later than the publish call and is still **not a successful commit**. If a final check, flush, or database operation fails, the transaction can still roll back even though the `BEFORE_COMMIT` callback has already run.

This lesson belongs to the **Transactions and Events** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** module. The overall goal is communicating between Spring Modulith modules via application events to reduce coupling and protect business boundaries; this section focuses on transactions, pre-commit listeners, exception consequences, choosing post-commit listeners, the Event Publication Registry, retries, testing, and observability.

After this lesson, you will be able to pinpoint every milestone of an `OrderPaid` event, explain why a listener running **before commit** can cause the source transaction to roll back, and design tests proving the difference between an **immediate listener**, a **`BEFORE_COMMIT` listener**, and an **`AFTER_COMMIT` listener**.

## 1. Why Must We Understand When Events Run?

Suppose an e-commerce system has four modules:

| Module | Responsibility | Reaction upon receiving `OrderPaid` |
| --- | --- | --- |
| `orders` | Owns orders and confirming transitions to `PAID` | Producer creates and publishes the event |
| `audit` | Persists state transition trails for internal auditing | May need to write audit records in the same transaction |
| `notifications` | Creates email delivery requests for customers | Should send only after the order has committed |
| `loyalty` | Awards reward points, manages idempotency | Can process after commit in its own transaction |

If a listener sends an "Order paid" email **before commit**, yet the database fails at commit time, the user receives an email for an order that never actually transitioned to `PAID`. Conversely, writing an audit record **in the same transaction** as the order may be desirable: both succeed together or roll back together.

Thus the right question is not "is sync or async event better?", but:

- **When is the business fact logically established?**
- **Has the corresponding data committed successfully yet?**
- **Can the listener's effects roll back together with the source transaction?**
- **Should a listener failure be allowed to fail the source transaction?**
- **If processed later, how must it be recorded and recovered?**

You cannot answer these questions from the event's name alone or from the mere fact that code called `publishEvent()`.

## 2. Timeline: Publish, Before Commit, and Commit

In Spring's standard imperative transaction model, an execution flow can look like:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / @Transactional
    participant Spring as Spring application events
    participant Immediate as @EventListener
    participant Before as @TransactionalEventListener BEFORE_COMMIT
    participant DB as Database
    participant After as AFTER_COMMIT listener

    Client->>Orders: recordVerifiedPayment(...)
    Orders->>DB: Modify order in T1
    Orders->>Spring: publishEvent(OrderPaid)
    Spring->>Immediate: Invoke synchronously on publish
    Immediate-->>Spring: Return
    Note over Spring,Before: Register callback for BEFORE_COMMIT phase
    Spring-->>Orders: publishEvent returns
    Orders-->>Orders: @Transactional method returns
    Orders->>Before: BEFORE_COMMIT callback
    Before-->>Orders: Return
    Orders->>DB: Flush/commit T1
    DB-->>Orders: Commit succeeds
    Orders->>After: AFTER_COMMIT callback
    After-->>Orders: Return
    Orders-->>Client: Return result
~~~

This is a **logical diagram for a successful transaction, synchronous listeners, and no custom executor**. Spring also runs other transaction synchronization steps; exact flush order depends on the transaction manager and JPA provider, and flushes can happen before the `BEFORE_COMMIT` phase. Do not infer from the diagram that the database always flushes once at a single fixed spot.

Key milestones:

| Milestone | What can happen? | Does it prove `PAID` data has committed? |
| --- | --- | --- |
| **T1 is open** | Producer reads/writes entities, checks invariants | No |
| **Publish `OrderPaid`** | `@EventListener` listeners usually run immediately | No |
| **`publishEvent` returns** | Producer code continues; transactional listeners have only registered by phase | No |
| **`BEFORE_COMMIT`** | `@TransactionalEventListener(BEFORE_COMMIT)` callback runs | No |
| **Physical commit succeeds** | Database confirms the transaction | Yes, for data committed in T1 |
| **`AFTER_COMMIT`** | Post-commit callback is triggered | Yes, though consumers may not have finished yet |
| **Separate consumer completes** | Points/notifications commit independently if designed that way | Proves only that specific effect, not all consumers |

**Foundational conclusion:** `publishEvent`, `BEFORE_COMMIT`, and `AFTER_COMMIT` are three distinct milestones. Use precise terminology in logs, metric names, and design documents.

## 3. `@EventListener`: Received Immediately on Publish, Often Before Commit

With the default `SimpleApplicationEventMulticaster` and a standard non-async `@EventListener`, dispatch is **synchronous**. When the producer calls `publishEvent` inside a transaction, the listener is invoked **immediately upon publish**, before producer code resumes. The source transaction may still be active.

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class RecordOrderPaidAudit {

    private final AuditEntryRepository audit;

    RecordOrderPaidAudit(AuditEntryRepository audit) {
        this.audit = audit;
    }

    @EventListener
    void on(OrderPaid event) {
        audit.save(AuditEntry.forPayment(
                event.eventId(), event.orderId(), event.occurredAt()
        ));
    }
}
~~~

`AuditEntry` and `AuditEntryRepository` are **illustrative components implemented by the project**. If `audit` and `orders` share the same database/transaction manager, the repository joins T1, and the listener starts no independent transaction, the audit record can commit or roll back together with the order change.

However, **synchronous does not automatically mean sharing the same transaction**. If the listener calls an external API, writes to a separate database, uses `REQUIRES_NEW`, or triggers a side effect outside T1, rolling back the source transaction will not undo that effect.

### Synchronous Listeners Can Cause the Producer to Fail

If `RecordOrderPaidAudit.on(...)` throws a `RuntimeException`, with the default multicaster and no custom error handler configured, the exception can propagate back out of `publishEvent` to the `@Transactional` method. A runtime exception escaping a transactional method typically causes Spring to roll back under default rules.

~~~mermaid
flowchart TD
    A["orders opens T1"] --> B["Update to PAID"]
    B --> C["publishEvent(OrderPaid)"]
    C --> D["@EventListener runs immediately"]
    D --> E{"Listener succeeds?"}
    E -->|Yes| F["Producer continues"]
    F --> G{"Commit succeeds?"}
    G -->|Yes| H["T1 commits"]
    G -->|No| I["T1 rolls back"]
    E -->|"Unhandled RuntimeException"| I
~~~

In applications that customize `rollbackFor/noRollbackFor`, multicaster configuration, or exception handling, results may vary. Nevertheless, this default behavior reminds us that a synchronous listener in another module still creates **runtime coupling** with the producer even though the producer never imports the consumer's service implementation.

### Why Shouldn't You Use `@EventListener` to Send Emails?

~~~java
@EventListener
void on(OrderPaid event) {
    emailGateway.sendPaymentConfirmation(event.customerId());
}
~~~

This is **unsafe while the source transaction can still roll back**: a sent email cannot be rolled back by the database. Moreover, if the email provider takes several seconds, the synchronous call blocks the producer and can prolong an open transaction. For reactions like sending emails, you should normally use a listener invoked **after commit** and organize controlled retries.

## 4. What Is `@TransactionalEventListener(BEFORE_COMMIT)`?

`@TransactionalEventListener` binds a listener invocation to **a phase of an active transaction**. When specifying `phase = TransactionPhase.BEFORE_COMMIT`, Spring does not invoke the method at publish time; instead, it registers it to run **when the transaction enters the pre-commit preparation phase**.

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AuditBeforeCommitListener {

    private final AuditEntryRepository audit;

    AuditBeforeCommitListener(AuditEntryRepository audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    void on(OrderPaid event) {
        audit.save(AuditEntry.forPayment(
                event.eventId(), event.orderId(), event.occurredAt()
        ));
    }
}
~~~

Here, `OrderPaid` is published by the producer **earlier** in T1; `on(...)` is invoked only if T1 reaches the `BEFORE_COMMIT` phase. If the transaction has already been marked for rollback and never enters the commit phase, the `BEFORE_COMMIT` callback does not run.

With the default imperative transaction manager, the `BEFORE_COMMIT` callback is invoked while the transaction is still active, so database writes **can participate in T1**. However, it is **not a "new transaction"**, and the callback finishing does not guarantee the final commit will succeed.

### Why Have the `BEFORE_COMMIT` Phase If `@EventListener` Exists?

The two listener styles differ significantly in **timing within the business flow**:

~~~text
Inside @Transactional method:
    update order state
    publishEvent(OrderPaid)
        -> @EventListener runs immediately
        -> BEFORE_COMMIT listener is registered
    perform additional business operations
    return from method
Inside transaction machinery:
    -> @TransactionalEventListener(BEFORE_COMMIT) now runs
    -> commit if no errors
~~~

If code after `publishEvent` continues modifying data inside the same transaction, `@EventListener` can run before those changes **have happened**, whereas `BEFORE_COMMIT` typically observes a more complete state of T1 right before commit.

Still, do not treat `BEFORE_COMMIT` as a mechanism that "guarantees reading every final change" in all scenarios: ordering among transaction synchronizations, changes from other callbacks, flushes, and isolation levels can affect results. Core invariants should still be enforced by the domain model/service and database constraints.

### What `BEFORE_COMMIT` Does Not Guarantee

- Does not guarantee the source transaction has committed.
- Does not create another transaction on its own.
- Is not automatically asynchronous and does not spawn another thread.
- Does not make non-database side effects rollbackable.
- Does not persist publications durably for crash recovery.
- Does not guarantee the callback runs if the event is published **outside a transaction**, unless fallback is deliberately configured.
- Does not replace business invariant checks in the producer and database.

## 5. Comparing Listener Phases

Spring supports multiple phases for transactional event listeners. Pick a phase based on **the semantics of the work**, not based on wanting to "see the listener run quickly" in a test.

| Mechanism | When does it run? | If T1 rolls back before commit? | Can it write data in T1? | External side effects |
| --- | --- | --- | --- | --- |
| Default synchronous `@EventListener` | At `publishEvent` | May **have already run** before rollback | Yes, if sharing the resource/transaction | Dangerous if non-rollbackable |
| `@TransactionalEventListener(BEFORE_COMMIT)` | When preparing to commit | Skipped if phase not reached; if already run, still rolls back afterward | Can participate in T1 | Still dangerous |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit | Does not run | T1 committed; new writes need an appropriate separate transaction | Avoids side effects on source rollback, though failure risks remain |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | When transaction rolls back | Intended for the rollback branch | Do not assume T1 can recommit | Used for observation/cleanup per design |
| `@TransactionalEventListener(AFTER_COMPLETION)` | After transaction ends | Invoked on both commit and rollback | T1 has ended | Must know transaction outcome before taking effect |
| `@ApplicationModuleListener` | After commit, async, and in a new transaction | Skipped if T1 rolls back | Consumer uses its own transaction | Suited to independent reactions, requires idempotency |

**`AFTER_COMMIT` is the default phase of `@TransactionalEventListener`** when `phase` is omitted. Meanwhile, `@ApplicationModuleListener` is Spring Modulith's convenience annotation for asynchronous post-commit processing in a new transaction (`REQUIRES_NEW`).

### `BEFORE_COMMIT` Differs from `BEFORE_FLUSH`

Do not interpret `BEFORE_COMMIT` as "guaranteed to run before every JPA flush." The transaction manager and JPA provider can flush data at several points, such as during query execution or prior to commit. A constraint might fail only at the end of the transaction, after the `BEFORE_COMMIT` callback has finished.

If logic requires the database to have already validated a constraint before a subsequent step executes, explicitly control the flush/check or design the workflow accordingly rather than trusting the phase name alone.

## 6. Complete Example: Emitting `OrderPaid` Before Commit

### Contract Between Modules

In a modular monolith, `orders` owns the `OrderPaid` fact; `audit` and `loyalty` should not import internal entities or repositories from `orders`. A public event contract can be:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

If `OrderPaid` lives in the `orders.events` subpackage, expose the module interface with `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

With the default module name `orders`, a receiving module can restrict its dependencies via:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.audit;
~~~

These two annotations protect **source-code dependency boundaries**; they do not decide transaction phases or provide retries. `OrderPaid` is a fact stating that payment was accepted by business rules, not a command instructing `audit` or `loyalty` to execute a specific method.

### Producer Emitting the Event in T1

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method: returns true only if a new transition occurred.
        if (!order.markPaidIfNew(paymentId)) {
            return;
        }

        orders.save(order);

        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, and `markPaidIfNew` are domain components you must implement; the example assumes `paymentId` comes from a **verified** payment result. To guard against duplicate callbacks, the producer must ensure the same payment reference never triggers a second state transition and event emission, even under concurrent requests.

Key point: `recordVerifiedPayment` emits the event **while T1 is open**. `@EventListener` may run immediately; `@TransactionalEventListener(BEFORE_COMMIT)` registers to wait for the commit phase; `@ApplicationModuleListener` processes after commit. **The producer does not emit a second event just because commit time arrives**.

### Why Is `occurredAt` Not `committedAt`?

`occurredAt = clock.instant()` is when the producer created the event for the accepted transition. It can be earlier than commit, and the transaction can still roll back afterward. If you need the actual commit milestone, use an appropriate observability source or database history; do not guess commit time with `Instant.now()` mid-method.

When an event is redelivered, `occurredAt` must stay unchanged; a retry attempt gets a new `receivedAt` or `attemptedAt`, without creating a new `OrderPaid` fact.

## 7. What Is `BEFORE_COMMIT` Appropriate For?

Some tasks **must live inside the source transaction**, yet architecturally are placed in another module. `BEFORE_COMMIT` can help with transactional preparation or metadata steps when the team clearly understands the failure implications.

| Task | Is `BEFORE_COMMIT` appropriate? | Reason |
| --- | --- | --- |
| Writing a small audit record in T1 | **Possibly** | Audit and source changes commit/roll back together when sharing one resource/transaction |
| Computing an internal DB projection needed atomically with T1 | **Possibly** | Must verify the projection genuinely joins the same transaction |
| Checking a core business rule | **Consider direct API/domain validation first** | Do not hide success conditions inside a hard-to-trace callback |
| Sending a payment confirmation email | **No** | Emails cannot roll back if T1 fails |
| Making an HTTP call to another service | **No** | Timeouts prolong T1; external effects are outside the transaction |
| Awarding reward points allowing eventual consistency | **Usually unnecessary** | Better handled after commit, fault-isolated, with retries/idempotency |
| Sending an integration message to a broker | **Unsafe if sent directly** | DB may roll back after send, or DB commits while send fails |

If auditing must strictly succeed before payment is accepted, sometimes an **explicit synchronous service call with a clear contract** is better than a listener: the producer sees it as a mandatory precondition, making code reviews and tests clearer. Events should represent business facts, not hide critical commands.

### A `BEFORE_COMMIT` Listener Is Not "Event Delivered Successfully"

Even after `on(OrderPaid)` writes the audit record and returns, the transaction can still roll back due to:

- Another transaction synchronization throwing an exception.
- A database constraint violation at flush/commit.
- A deadlock or connection drop during commit.
- The producer or transaction manager deciding to roll back due to rollback-only status.

Thus a log saying `BEFORE_COMMIT listener completed` proves only that the callback finished, **not that the audit or order committed**.

## 8. Rollbacks and Exceptions in the `BEFORE_COMMIT` Phase

The `BEFORE_COMMIT` callback runs **before the transaction completes**. An unhandled runtime exception inside the callback normally causes the commit process to fail and the transaction to roll back via the transaction manager.

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AuditPolicyBeforeCommit {

    private final AuditPolicy policy;

    AuditPolicyBeforeCommit(AuditPolicy policy) {
        this.policy = policy;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    void on(OrderPaid event) {
        // Technical propagation example; not recommended for hiding
        // core payment invariants inside a listener.
        policy.assertAllowed(event);
    }
}
~~~

`AuditPolicy` is an illustrative service. If `assertAllowed` throws a runtime exception and it is not swallowed, commit fails along the normal path.

### Cases to Distinguish

| Scenario | `@EventListener` at publish time | `BEFORE_COMMIT` | `AFTER_COMMIT` |
| --- | --- | --- | --- |
| Producer rolls back **before commit phase** | May have already run | Does not run | Does not run |
| `BEFORE_COMMIT` throws runtime exception | Already ran earlier | Callback fails; T1 normally rolls back | Does not run |
| `BEFORE_COMMIT` succeeds but DB commit fails | May have already run | Already ran | Does not run |
| T1 commits successfully | May have already run | Already ran | Triggered |
| Event published outside a transaction | Usually still runs | Skipped by default | Skipped by default |

Note: whether an `@EventListener` failure causes a rollback also depends on whether the exception escapes the `@Transactional` method and on rollback rules. The table illustrates **typical behavior**, not a replacement for specific transaction configuration.

### Why Is Catching and Ignoring Exceptions Dangerous?

~~~java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void on(OrderPaid event) {
    try {
        audit.save(...);
    } catch (Exception ex) {
        log.warn("Audit failed: {}", event.eventId(), ex);
        // Ignores the error even though audit is considered mandatory.
    }
}
~~~

If auditing is mandatory, this code allows source data **to potentially** commit without an audit record. Additionally, if a JPA component already marked the transaction rollback-only, swallowing the exception does not necessarily rescue the commit; `UnexpectedRollbackException` can still occur.

Decide explicitly **whether a listener error is allowed to roll back the source transaction**, document it in the contract, and prove it with tests. Do not "fix errors" by swallowing exceptions just so the API returns success.

## 9. Publishing Outside a Transaction, Proxies, and Async Configuration

A `BEFORE_COMMIT` listener must bind to an **actual Spring-managed transaction**. This is easily overlooked in the following situations.

### Publishing Events Outside a Transaction

~~~java
public void publishOutsideTransaction(OrderPaid event) {
    publisher.publishEvent(event);
}
~~~

When no transaction exists, a regular `@EventListener` can still be invoked synchronously; `@TransactionalEventListener(BEFORE_COMMIT)` **does not execute** by default. `@TransactionalEventListener` has a `fallbackExecution` attribute to allow execution without a transaction, yet enabling it means that branch **no longer has pre-source-commit semantics**.

### `@Transactional` Skipped Due to Self-Invocation

~~~java
@Service
class PaymentFacade {

    public void handle(UUID orderId) {
        recordWithinTransaction(orderId); // Internal call on the same bean.
    }

    @Transactional
    public void recordWithinTransaction(UUID orderId) {
        // Transaction proxy may be bypassed on same-bean self-invocation.
    }
}
~~~

Under standard Spring proxy mode, self-invocation bypasses the transaction interceptor. As a result, T1 may not exist as expected, and `BEFORE_COMMIT` listeners do not run. Place the transactional boundary on a method invoked **through a Spring proxy**, or adopt an appropriate transaction structure, and verify with integration tests.

### Do Not Use `BEFORE_COMMIT` to Sneak Into Async

Spring imperative transactions are typically bound to the executing thread. If you dispatch a listener to a separate executor, the async thread **does not automatically inherit the producer's transaction**. Combining `@Async` with work that "must join T1 before commit" is therefore contradictory by design. If the work can complete later, move it to **post-commit with a separate transaction**, rather than expecting an async listener to write atomically with T1.

Spring Modulith's `@ApplicationModuleListener` is designed for post-commit, asynchronous, new-transaction reactions; do not treat it as an async version of `BEFORE_COMMIT`.

## 10. What Advantages and Risks Does Pre-Commit Have for Module Boundaries?

Spring Modulith encourages modules to communicate via public event contracts to reduce source-code coupling. However, if a `BEFORE_COMMIT` listener in `audit` can decide the success or failure of `orders`'s transaction, the two modules remain **coupled at runtime**.

~~~mermaid
flowchart LR
    Orders["orders<br/>T1 open"] --> Event(("OrderPaid"))
    Event --> Audit["audit<br/>BEFORE_COMMIT"]
    Event --> Notify["notifications<br/>AFTER_COMMIT"]
    Audit --> SameTx["Write audit in T1"]
    SameTx --> Result{"T1 commits?"}
    Result -->|Yes| Notify
    Result -->|No| Stop["Do not send email"]
~~~

This diagram highlights the difference in responsibility: auditing may be a **mandatory part of T1**, whereas notifications are a post-commit reaction. Still, if recording the audit is an unbreakable core invariant, evaluate whether an explicit service call or keeping it in the same module fits better than an event listener.

### Static Dependencies vs. Runtime Dependencies

| Dependency type | Example | What to protect |
| --- | --- | --- |
| **Static/code dependency** | `audit` imports `orders.events.OrderPaid` | Expose named interface; verify module boundaries |
| **Runtime/transaction coupling** | Pre-commit audit error fails T1 | Define failure ownership and transaction rules |
| **Data coupling** | `audit` imports internal `OrderRepository` | Never import internals; rely only on contracts |
| **Operational coupling** | Slow pre-commit listener prolongs T1 | Enforce latency budgets, metrics, and tests |

Include **IDs, small snapshots, and required timestamps** in events—not managed JPA entities, `EntityManager`, sessions, or Spring services. When consumers rely on immutable contracts, they can inspect events without depending on `orders`'s persistence context lifecycle.

## 11. `BEFORE_COMMIT` Differs from Post-Commit Durability

This lesson focuses on events **before commit**, yet you must not use pre-commit listeners to solve **reliable post-commit event delivery**. They are two different problems:

- **Consistency within T1:** use a transaction and same-resource/same-transaction operations when work must commit/roll back atomically with the producer.
- **Guaranteed reactions after T1 when consumers can fail:** use post-commit transactional listeners, the Event Publication Registry, and recovery mechanisms where appropriate, combined with idempotency.
- **Delivering messages outside the JVM:** use integration events, an outbox, or appropriate externalization; `publishEvent` does not automatically publish to a broker.

### Why Doesn't the Registry Replace Transaction Semantics?

Spring Modulith provides an **Event Publication Registry** to track publications destined for supported transactional event listeners. When configured with a durable publication repository and events published within a matching source transaction, the registry can record delivery intent for listeners, track completion, and find incomplete publications for resubmission.

However, never infer that **every `@EventListener` running before commit** is protected by the registry or automatically retried after a restart. In particular, `BEFORE_COMMIT` must not be equated with recoverable post-commit work: a callback may run and yet the source transaction **later rolls back**. A "callback succeeded" log cannot be treated as a committed fact.

| Question | Mechanism to evaluate |
| --- | --- |
| Must an audit record roll back together with the order? | Same T1 and same transactional resource |
| Should points be awarded only if the order genuinely commits? | `AFTER_COMMIT`/`@ApplicationModuleListener` |
| What if the JVM stops after source commit but before loyalty finishes? | Persistent registry and appropriate recovery/resubmission |
| Will loyalty double-award points if it reprocesses the event? | Idempotency, unique constraints, consumer transaction |
| Will a message sent to a broker reach another service? | Outbox/externalization, broker acknowledgements, and channel retries |

**The registry does not automatically create exactly-once side effects.** A consumer can commit its effect and crash before the registry marks completion, so redeliveries must be handled idempotently. Registry APIs, repositories, and resubmission setups can vary by Spring Modulith version; verify your actual dependencies during implementation.

### Why Is Sending Messages Before Commit Error-Prone?

~~~java
@Transactional
void confirmPayment(...) {
    orders.save(order);
    brokerClient.send(orderPaidMessage); // Risk: sent while T1 rolls back.
}
~~~

A local database transaction does not automatically roll back network sends. When integration messages must correspond strictly to committed changes, you normally persist the **intent to send** inside T1 and dispatch after commit via a recoverable outbox/externalization mechanism. On retries, receivers still need deduplication.

## 12. Testing the Difference Between Immediate and `BEFORE_COMMIT`

A test using only a mocked `ApplicationEventPublisher` cannot prove a `BEFORE_COMMIT` callback runs in the right phase. You need a Spring context with a real transaction manager and **explicit transaction commits or rollbacks**.

### Illustrative Test Using `TransactionTemplate`

The following test uses a small `ProbeEvent` to confirm relative order: `@EventListener` runs immediately on publish, while `BEFORE_COMMIT` runs only when `TransactionTemplate` proceeds to commit.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class EventBeforeCommitTests {

    record ProbeEvent() {}

    @Component
    static class PhaseProbe {

        private final List<String> calls = new ArrayList<>();

        @EventListener
        void immediately(ProbeEvent event) {
            calls.add("immediate");
        }

        @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
        void beforeCommit(ProbeEvent event) {
            calls.add("before-commit");
        }

        void clear() {
            calls.clear();
        }

        List<String> calls() {
            return List.copyOf(calls);
        }
    }

    @Autowired ApplicationEventPublisher publisher;
    @Autowired TransactionTemplate transactions;
    @Autowired PhaseProbe probe;

    @BeforeEach
    void reset() {
        probe.clear();
    }

    @Test
    void immediateRunsDuringPublishAndBeforeCommitRunsLater() {
        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent());
            assertThat(probe.calls()).containsExactly("immediate");
        });

        assertThat(probe.calls())
                .containsExactly("immediate", "before-commit");
    }

    @Test
    void beforeCommitDoesNotRunWhenTransactionRollsBack() {
        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent());
            status.setRollbackOnly();
        });

        assertThat(probe.calls()).containsExactly("immediate");
    }
}
~~~

**Test assumptions:** the Spring Boot context has a configured `PlatformTransactionManager` and `TransactionTemplate` bean; `PhaseProbe` is a scanned or registered Spring bean in the test; no custom async multicaster/executor is active; no outer auto-rolling-back test transaction wraps the test. `ProbeEvent` and `PhaseProbe` serve only to verify Spring mechanics, not production business events.

This test proves **callback ordering**, not that database writes rolled back properly, because no real repository is involved. To verify data persistence impact, write additional integration tests against the project's database.

### Complete Transaction Test Matrix

| Test | Setup | Expected |
| --- | --- | --- |
| **Publish in T1** | Publish then continue code in transaction | Synchronous `@EventListener` runs immediately; `BEFORE_COMMIT` has not run on the line after publish |
| **T1 commits** | Let transaction finish normally | `BEFORE_COMMIT` is invoked before commit |
| **Explicit T1 rollback** | Call `setRollbackOnly()` before commit phase | `BEFORE_COMMIT` is not triggered; immediate listener may have already run |
| **`BEFORE_COMMIT` throws error** | Handler throws runtime exception | T1 rolls back per transaction rules; no committed source data |
| **DB error at commit** | Trigger constraint/flush error at end of T1 | `BEFORE_COMMIT` callback succeeding does not count as a committed transaction |
| **Audit in T1** | Immediate/`BEFORE_COMMIT` listener writes same DB | Audit and order commit/roll back together |
| **External side effect** | Pre-commit listener calls fake email gateway | Fake email is still called even if T1 rolls back afterward |
| **`AFTER_COMMIT`** | Another listener uses `AFTER_COMMIT` phase | Not invoked on rollback; invoked when T1 commits |
| **Publish without T1** | Emit from plain non-transactional method | Sync listener can run; transactional listener skipped by default |
| **Self-invocation** | `@Transactional` method called directly within same bean | Detects missing transaction as expected |
| **Post-commit error** | Post-commit consumer throws exception | T1 already committed; does not roll back due to consumer |
| **Retry/recovery** | Registry with persistent repository | Incomplete publications are detected/recovered without duplicate effects |

Integration tests using Spring Modulith can supplement this with `ApplicationModules.verify()` for module boundaries, and `@ApplicationModuleTest`, `PublishedEvents`, or `Scenario` for interactions and post-commit handling. Those utilities do not replace the transaction tests above.

**Common trap:** if a test method is annotated with `@Transactional` and Spring Test rolls back by default at the end, `AFTER_COMMIT` callbacks will not run; `BEFORE_COMMIT` may also be skipped if the transaction never enters the commit phase. Use `TransactionTemplate` or configure the test for **a real commit** when observing commit phases.

## 13. Observing Pre-Commit Events in Production

Investigating "event received in logs yet order was not saved" requires signals covering **both phase and transaction outcome**, not just listener logs.

| Signal | Question answered |
| --- | --- |
| `eventId`, `eventType`, `orderId` | Which event occurrence are we tracing? |
| `occurredAt` | When did the producer create the event per contract? |
| `listenerName`, `listenerPhase` | Did the listener run at publish, `BEFORE_COMMIT`, or `AFTER_COMMIT`? |
| `threadName`, `transactionActive` | Was the listener genuinely inside an imperative transaction on this thread? |
| `transactionOutcome` | Did T1 commit or roll back after the listener ran? |
| `handlerDuration` | Did the pre-commit listener abnormally prolong T1? |
| `exceptionType`, `rollbackReason` | Did a listener or commit error cause a rollback? |
| `publicationPending` | With a durable registry, which post-commit listeners are still pending? |
| `retryAttempt`, `duplicateSuppressed` | Which redelivery was safely deduplicated? |

Diagnostic logging example in a listener:

~~~java
import org.springframework.transaction.support.TransactionSynchronizationManager;

log.info(
        "eventId={}, phase=BEFORE_COMMIT, txActive={}",
        event.eventId(),
        TransactionSynchronizationManager.isActualTransactionActive()
);
~~~

`txActive=true` only means a transaction is active on the current thread; **it does not prove commit**. Likewise, logging `beforeCommit completed` should never be presented to business teams as "payment completed."

Measure listener duration using a monotonic clock or metric timer; avoid having synchronous listeners call slow observability APIs. Track time spent waiting on synchronous consumers inside T1 separately from post-commit processing duration. Avoid putting personal data or payment details into logs; use `eventId` and access-controlled identifiers for lookup.

## 14. Common Misconceptions

**Misconception 1 — "Published means committed."** False. A producer can call `publishEvent` while a transaction is open and the commit can fail later.

**Misconception 2 — "`@EventListener` is a `BEFORE_COMMIT` listener."** Inaccurate. Standard synchronous listeners run **at publish time**; `BEFORE_COMMIT` is a separate callback phase when the transaction prepares to commit.

**Misconception 3 — "`BEFORE_COMMIT` ran means the data is safe."** False. A flush, constraint, deadlock, or other exception can still force a rollback.

**Misconception 4 — "Moving email sending to `BEFORE_COMMIT` prevents bad emails."** False. Emails are still sent before physical commit and cannot be rolled back.

**Misconception 5 — "`@TransactionalEventListener` is always async."** False. `@TransactionalEventListener` only selects a phase; for async, choose a mechanism with appropriate transaction semantics.

**Misconception 6 — "A listener in another module cannot roll back the source module."** False. If a synchronous or `BEFORE_COMMIT` listener fails before T1 commits, the exception can roll back the source transaction.

**Misconception 7 — "Using `@Order` is enough for inter-module workflows."** False. Callback ordering does not guarantee external side effects or commit ordering across independent transactions.

**Misconception 8 — "The Event Publication Registry automatically retries every pre-commit listener."** False. Publication durability depends on supported listener types, storage, and recovery policies; `BEFORE_COMMIT` is not the default mechanism for resilient post-commit reactions.

**Misconception 9 — "Calling `save()` inside a listener means data is durable in the DB."** False. Inside a JPA transaction, `save` may only update the persistence context; flush/commit happens later and can still fail.

**Misconception 10 — "Everything shares a transaction because it's in the same Spring Boot app."** False. It depends on resources, transaction managers, propagation, and threads. HTTP calls or writes to another DB do not automatically join T1.

## 15. Hands-On Exercise: Controlling Pre-Commit Behavior in a Ticket Booking System

### Context

The application has three modules (plus an optional fourth):

- **`reservations`** owns booking state, confirms payments, and emits `ReservationPaid`.
- **`audit`** needs an audit row atomically aligned with confirmed bookings.
- **`notifications`** creates email delivery requests once payment commits.
- Optionally **`loyalty`** awards points after commit with retries and deduplication.

The assignment requires proving three paths: **success**, **rollback before `BEFORE_COMMIT`**, and **error during `BEFORE_COMMIT`**.

### Implementation Requirements

1. Define `ReservationPaid(eventId, reservationId, paymentId, customerId, occurredAt)` in the public API of `reservations`.
2. Write a `@Transactional` producer that emits the event only when a verified payment reference triggers a new transition.
3. Write a synchronous `@EventListener` to **log** the moment it is invoked immediately at publish time.
4. Write a `@TransactionalEventListener(BEFORE_COMMIT)` listener in `audit` that stores a small audit record **in the same database and source transaction**.
5. Trigger an exception in the producer **after publishing but before the method returns**; verify that the immediate listener ran, `BEFORE_COMMIT` did not run, and neither the reservation nor the audit record committed.
6. Remove the producer error and let the transaction commit; verify that audit and reservation are saved together.
7. Intentionally make the `BEFORE_COMMIT` listener throw a runtime exception; demonstrate that T1 rolls back according to transaction configuration.
8. Add a `@TransactionalEventListener(AFTER_COMMIT)` listener for `notifications`. If writing new database state, invoke a `REQUIRES_NEW` service via a proxy; prove no email request exists when T1 rolls back.
9. Add `@ApplicationModuleListener` for `loyalty` if async work is desired; simulate failures, durable registry tracking, resubmission, and idempotency.
10. Log `eventId`, `phase`, `txActive`, and `outcome`; compare actual audit creation time, commit time, and notification receipt time.

### Acceptance Criteria

| Criterion | Required evidence |
| --- | --- |
| **Correct contract** | Event represents an accepted payment, not a payment request |
| **Module boundaries** | Consumers do not import producer internal repositories/entities |
| **Immediate listener** | Test observes execution before `publishEvent` returns |
| **`BEFORE_COMMIT`** | Runs as T1 prepares to commit; skipped if T1 rolls back prior to commit phase |
| **Atomicity** | Audit in T1 commits/rolls back together with reservation |
| **Exceptions** | `BEFORE_COMMIT` throwing errors produces the expected transaction outcome |
| **`AFTER_COMMIT`** | Creates delivery request only after commit; no side effect on source rollback |
| **Reliability** | Post-commit work has tracking/recovery if required by business rules |
| **Idempotency** | Redelivering the same event produces no duplicate points or notifications |
| **Observability** | Can tell which phase a listener ran in and the final transaction outcome |

### Self-Assessment Questions

**Question 1. Does an event published halfway through a `@Transactional` method mean the database has committed?**

No. `@EventListener` may handle it right away, but the source transaction usually enters commit only after the transactional method returns and the transaction interceptor completes.

**Question 2. What is the difference between `@EventListener` and `@TransactionalEventListener(BEFORE_COMMIT)`?**

A normal synchronous listener runs at publish time. A `BEFORE_COMMIT` listener is registered to run during the transaction's pre-commit phase, after normal business code, provided the transaction actually reaches that phase.

**Question 3. If the `BEFORE_COMMIT` callback succeeded yet commit fails, should an email be sent?**

No. Callback success does not guarantee the transaction committed; emails are non-database side effects that cannot automatically roll back.

**Question 4. Can a `BEFORE_COMMIT` listener cause the source transaction to roll back?**

Yes. An unhandled runtime exception inside a before-commit callback normally fails the commit process and rolls back the transaction via the transaction manager.

**Question 5. Why does moving a task to `@ApplicationModuleListener` mean it no longer runs inside T1?**

Because that annotation is intended for post-commit, asynchronous execution in a **separate transaction**. It suits independent consumers but does not preserve atomicity with T1.

**Question 6. Should `BEFORE_COMMIT` be used to prevent losing events if the JVM crashes after commit?**

No. That is a publication durability and recovery problem requiring a registry/outbox/storage sharing the source transaction and idempotent post-commit handling—not merely switching listener phases.

## 16. Application Checklist

- [ ] Distinguish **publishing before commit** from **callbacks in the `BEFORE_COMMIT` phase**.
- [ ] Define clear business facts before creating events.
- [ ] Producer publishes only on valid new transitions; guard against duplicate payment callbacks.
- [ ] Understand that standard synchronous `@EventListener` runs immediately at publish.
- [ ] Understand that `@TransactionalEventListener(BEFORE_COMMIT)` runs only when the transaction prepares to commit.
- [ ] Never infer that `BEFORE_COMMIT` success equals commit success.
- [ ] Use pre-commit listeners only for operations that can participate in the transaction and roll back properly.
- [ ] Do not call email, HTTP, or external brokers inside T1 assuming atomic rollback.
- [ ] Explicitly specify whether listener exceptions are allowed to fail the source transaction.
- [ ] Do not swallow mandatory errors or treat "event received" logs as committed outcomes.
- [ ] Verify real transactions, `@Transactional` proxies, and non-transactional publishing cases.
- [ ] Distinguish `AFTER_COMMIT` from async; write post-commit data in a separate transaction when needed.
- [ ] Do not assume the registry automatically retries every pre-commit `@EventListener`.
- [ ] Implement idempotency for consumers that may receive events again after crashes/retries.
- [ ] Test commits, rollbacks, `BEFORE_COMMIT` exceptions, and final commit failures.
- [ ] Log/emit metrics with `eventId`, listener phase, processing duration, and transaction outcome.
- [ ] Protect module boundaries with public event contracts and Spring Modulith verification tests.

## Key Takeaways

**Events before commit** represent a critical point in the lifecycle of Spring Modulith application events. When a producer calls `publishEvent` **inside an open transaction**, the default synchronous `@EventListener` may run immediately before commit, whereas `@TransactionalEventListener(BEFORE_COMMIT)` is invoked during the commit-preparation phase rather than on the publish line. Both can execute while source data is **not yet durably committed**, and exceptions or commit errors can still trigger a rollback.

Use same-transaction processing only when an operation genuinely needs to commit and roll back atomically with the source and its cost and failure modes are controlled. For independent reactions such as sending notifications, awarding points, or syncing reports, design **post-commit** listeners with appropriate consumer transactions, the Event Publication Registry when tracking incomplete work, controlled retries, idempotency, and observability. Distinguishing transaction milestones and module ownership is what lets event-driven communication reduce coupling while preserving business correctness.
