# Synchronous Processing

## Lesson Objectives

In Spring Modulith, multiple business modules coexist within a Spring Boot application and can collaborate through **application events**. Spring's default way of dispatching an event to a standard `@EventListener` is **synchronous**: the listener is invoked on the event publisher's execution thread during the call to `ApplicationEventPublisher.publishEvent(...)`.

This approach is simple, predictable, and can participate in the source transaction. However, it also causes **the listener's processing time, exceptions, and side effects to directly impact the producer**. If you do not distinguish between the publish time and the commit time, the application might send an email for an order that just rolled back or hold a database transaction open while calling a very slow external API.

This lesson belongs to the **Synchronous and Asynchronous** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** module: organizing inter-module communication via application events to reduce source-code dependencies, protect business boundaries, and understand how to coordinate publishers, listeners, transactions, post-commit processing, the Event Publication Registry, testing, and observability for reliable event delivery.

After this lesson, you should be able to:

1. Explain accurately **when a synchronous listener runs, on which thread**, and when `publishEvent(...)` returns.
2. Identify the consequences of **exceptions, rollbacks, fan-out, listener ordering, and latency**.
3. Distinguish the default `@EventListener` from `@TransactionalEventListener(AFTER_COMMIT)` **without `@Async`**, as well as from the asynchronous `@ApplicationModuleListener`.
4. Design an example with one producer and two consumers and test the difference between synchronous pre-commit execution and post-commit processing.
5. Decide when to use synchronous events, when to make a direct synchronous API call, and when to move the reaction to a post-commit listener with a recovery mechanism.

## 1. What is a synchronous application event?

**Synchronous** describes **how a listener invocation is executed**: the producer publishes an event and the call to a standard listener is handled immediately on that same thread, rather than being queued for another thread to process later. With Spring's default configuration, publishing an event behaves much like a synchronous method call through the event dispatch mechanism:

~~~text
orders.recordPayment(...)
    ├── update business data
    ├── publisher.publishEvent(OrderPaid)
    │     ├── audit.on(OrderPaid)       [runs synchronously]
    │     └── metrics.on(OrderPaid)     [runs synchronously]
    └── continue code after publishEvent(...)
~~~

For standard synchronous listeners:

- `publishEvent(...)` calls into the event dispatch infrastructure, which selects matching listeners and executes each invocation sequentially.
- The listener runs **before** the producer continues past the `publishEvent(...)` call site, provided all related invocations complete normally.
- The listener can see an open producer transaction if the event is published inside a transaction and the listener uses the same transaction resource.
- An exception thrown by a listener can propagate back to the producer unless the infrastructure configures a different error-handling strategy.
- A listener running synchronously **does not imply** that the event has been durably persisted, that all transactions have committed, or that external side effects can be rolled back.

One point must be clearly understood: `ApplicationEventPublisher` **does not guarantee in its API that every dispatch is synchronous**. The synchronous behavior here is the behavior of the **default `SimpleApplicationEventMulticaster` when no asynchronous executor is configured**, for standard listeners that do not opt into an async mechanism.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / Producer
    participant Events as Spring event multicaster
    participant Audit as audit / @EventListener
    participant Metrics as metrics / @EventListener
    Client->>Orders: recordVerifiedPayment(...)
    Orders->>Orders: Change state in T1
    Orders->>Events: publishEvent(OrderPaid)
    Events->>Audit: on(OrderPaid)
    Audit-->>Events: return
    Events->>Metrics: on(OrderPaid)
    Metrics-->>Events: return
    Events-->>Orders: publishEvent returns
    Orders->>Orders: Complete method
    Note over Orders: T1 typically commits when the @Transactional call finishes
    Orders-->>Client: Result
~~~

The diagram shows a **typical execution path**, not a guarantee that every system uses the exact `audit → metrics` order. Listener ordering is examined later and should not be relied upon as a business rule without a specific coordination mechanism.

## 2. Synchronous is a property of execution, not the event type name

`OrderPaid` is a **business event**: an order has had its payment recorded under valid conditions. The `OrderPaid` record itself is neither "synchronous" nor "asynchronous". It is **how consumers register and the execution infrastructure** that determine that characteristic.

| Factor | What does it determine? | What does it not determine? |
| --- | --- | --- |
| `OrderPaid` record | Meaning, identifier, and payload of the event | Thread, transaction, and listener invocation schedule |
| `ApplicationEventPublisher` | Point where the event is published into the application mechanism | Does not by itself prove that all listeners have committed |
| `@EventListener` | Which method is interested in an event | Does not force execution after commit |
| `SimpleApplicationEventMulticaster` | Dispatch mechanism, including whether an executor is used | Does not turn a listener into a message broker |
| `@TransactionalEventListener` | Transaction phase in which the listener is triggered | Does not automatically enable `@Async` or start a new transaction |
| `@ApplicationModuleListener` | Modulith convenience annotation for post-commit, asynchronous execution, and a new transaction | Does not eliminate the need for idempotency and durability configuration |

**Key takeaway:** the same `OrderPaid` event can have one `@EventListener` running synchronously at publish time and one `@ApplicationModuleListener` running asynchronously after commit. The producer does not necessarily know or control each listener's delivery style.

## 3. Example: a producer publishing an event across modules

An e-commerce application consists of `orders`, `audit`, `notifications`, and `loyalty`.

- **orders** owns order state, validates the payment state transition, and publishes `OrderPaid`.
- **audit** writes internal audit records to the database.
- **notifications** creates email-sending requests after the source transaction commits.
- **loyalty** updates reward points with a deduplication mechanism.

To focus on synchronous processing, let's first have `audit` use a synchronous listener. External or potentially slow reactions will be compared afterward.

### Public event contract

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

If the record resides in the `orders.events` subpackage, the `orders` module can expose that package using `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

A consumer that wants to restrict its dependency to the event set can declare `@ApplicationModule(allowedDependencies = "orders::events")` in its own root package. Declaring a `public record` in Java **does not automatically make every subpackage a valid module API** under Spring Modulith's architectural verification rules.

### Producer using `ApplicationEventPublisher`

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

        // Illustrative domain method; returns true only on a new transition.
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

The types `Order`, `OrderRepository`, and the `markPaidIfNew` method belong to the **illustrative** domain and must be implemented in the `orders` module. The method above assumes payment details were already verified in an earlier step and does not allow trusting an arbitrary `paymentId` from the client.

The intended sequence is **validate business transition → persist in transaction → publish event in transaction**. At the moment `publishEvent` is called, the `@Transactional` transaction may still be open; the database has not necessarily committed yet.

### Synchronous consumer in another module

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class RecordOrderPaidAudit {

    private final AuditEntryRepository auditEntries;

    RecordOrderPaidAudit(AuditEntryRepository auditEntries) {
        this.auditEntries = auditEntries;
    }

    @EventListener
    void on(OrderPaid event) {
        auditEntries.save(AuditEntry.paymentRecorded(
                event.eventId(), event.orderId(), event.occurredAt()
        ));
    }
}
~~~

`AuditEntry` and `AuditEntryRepository` are example components in `audit`. This code only means **sharing the transaction with the producer** when both modules use the same transaction manager/database resource, the listener is invoked on the same thread, and the repository operation joins the source transaction. Synchronous execution **does not automatically create a distributed transaction** if each module uses a different database or resource manager.

If the audit operation joins **the same transaction T1**, then when T1 rolls back, the audit record rolls back as well. If persisting the audit fails and lets an exception propagate, T1 can also roll back according to Spring transaction rules. This may be the desired behavior for data that *must be written together*, but it creates strong **runtime coupling** between modules.

## 4. Exact behavior of a synchronous `@EventListener`

Suppose `orders.recordVerifiedPayment(...)` is called from outside the Spring proxy so that `@Transactional` actually takes effect. With the default multicaster:

1. Spring opens transaction T1 around the business method.
2. The producer checks the `PENDING → PAID` state transition.
3. The producer updates the entity and calls `publishEvent(OrderPaid)`.
4. The infrastructure identifies the synchronous `@EventListener` methods listening for `OrderPaid`.
5. Those listeners run during the `publishEvent` call, typically on the **same thread** as the producer.
6. If all return normally, the producer resumes executing the code after `publishEvent`.
7. Transaction T1 commits when the transactional method finishes; the commit can still fail due to constraints or database errors.

Therefore, **the fact that a synchronous listener has executed does not prove the transaction ultimately committed successfully**.

### Observing the same thread and transaction

Example listener using logging to inspect state at invocation time:

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Component
class OrderPaidDiagnostics {

    private static final Logger log =
            LoggerFactory.getLogger(OrderPaidDiagnostics.class);

    @EventListener
    void on(OrderPaid event) {
        log.info(
                "eventId={}, thread={}, txActive={}",
                event.eventId(),
                Thread.currentThread().getName(),
                TransactionSynchronizationManager.isActualTransactionActive()
        );
    }
}
~~~

When the producer publishes inside a transaction and the listener executes synchronously via the default multicaster, the log can show the **same thread name** and `txActive=true`. This result is evidence of the **active runtime configuration**, not a claim that every application events configuration in Spring shares the same thread.

Do not rely on `txActive=true` alone to conclude that a record has committed: an **active** transaction means it has not finished yet, not that it has succeeded.

## 5. An exception in a listener can cause the producer to fail

This is the most notable consequence of a synchronous listener. With the default multicaster and no special error handler attached, an exception from a synchronous listener usually propagates back through `publishEvent`.

~~~java
@Component
class RejectOnMissingAuditPolicy {

    @EventListener
    void on(OrderPaid event) {
        if (violatesLocalAuditPolicy(event)) {
            throw new IllegalStateException("Audit policy rejected");
        }
    }

    private boolean violatesLocalAuditPolicy(OrderPaid event) {
        // Illustrative example; replace with a business-grounded rule.
        return false;
    }
}
~~~

If a runtime exception escapes the listener, passes through `publishEvent`, and then escapes the `@Transactional` method, Spring marks the transaction for rollback by default for `RuntimeException` (and `Error`). In that case, the order write is also rolled back if it is in the same T1.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / @Transactional
    participant Events as Event multicaster
    participant Audit as audit / @EventListener
    participant DB as Database
    Client->>Orders: recordVerifiedPayment(...)
    Orders->>DB: Update order in T1
    Orders->>Events: publishEvent(OrderPaid)
    Events->>Audit: on(OrderPaid)
    Audit--xEvents: RuntimeException
    Events--xOrders: Exception propagates to producer
    Orders->>DB: Rollback T1
    Orders--xClient: Error
~~~

This is the **scenario under the default configuration**. Actual behavior can differ if the producer catches and handles the exception, specifies custom rollback rules, configures the multicaster with an error handler, or runs the listener asynchronously. You should not state that "every error from every listener always rolls back the producer."

### When an error is caught and swallowed

~~~java
@EventListener
void on(OrderPaid event) {
    try {
        auditEntries.save(...);
    } catch (Exception failure) {
        log.warn("Cannot persist audit for {}", event.eventId(), failure);
        // Error swallowed. Producer may continue and commit T1.
    }
}
~~~

This snippet is an **anti-pattern** for mandatory audit requirements: the transaction may complete while the audit record was never written. If the repository already marked the current transaction as rollback-only, the producer can also encounter `UnexpectedRollbackException` on commit even though the exception was caught. Therefore, you must not infer that swallowing an exception means safe recovery.

If the audit is truly an invariant that must be saved alongside the payment, model the constraint explicitly, test rollback behavior, and consider a direct synchronous API instead of hiding a core success condition inside a listener.

### Does one failing listener affect other listeners?

With synchronous dispatch, if the first listener throws an exception and there is no mechanism to continue after errors, dispatch may stop before subsequent listeners are called. Thus **fan-out is not a guarantee that every listener will always be invoked** in failure cases.

If the application applies `@Order` or configures listener ordering, that order can affect the execution order of **synchronous listeners**. However, `@Order` does not create a dependency between modules, does not guarantee external side effects can be rolled back, and does not replace an orchestrated business workflow.

## 6. How does synchronous execution relate to transactions?

We must distinguish three scenarios often lumped together as "synchronous":

| Scenario | When does the listener start? | Which thread does it run on? | Source transaction state |
| --- | --- | --- | --- |
| `@EventListener` with default multicaster | Immediately inside `publishEvent` | Usually the same thread as the producer | May still be **open** |
| `@TransactionalEventListener(AFTER_COMMIT)` without async | When the producer transaction commits successfully | Usually the same thread performing the commit | Committed; callback does not get a new write transaction by default |
| `@ApplicationModuleListener` | After commit, processed asynchronously | Usually an executor thread | Source transaction committed; consumer opens its own transaction |

Thus **synchronous** does not necessarily mean **pre-commit**. There is also a **post-commit callback invoked synchronously on the committing thread**. This is especially important when you want to avoid reacting to rolled-back transactions without yet adopting async processing.

### `@TransactionalEventListener`: choosing a transaction phase

Spring supports `@TransactionalEventListener` with phases such as:

- **`BEFORE_COMMIT`**: the listener runs before commit and can still trigger a rollback afterward.
- **`AFTER_COMMIT`**: the listener runs after a successful commit (this annotation's default).
- **`AFTER_ROLLBACK`**: the listener reacts when the transaction rolls back.
- **`AFTER_COMPLETION`**: the listener reacts after the transaction completes, whether by commit or rollback.

None of these phases automatically means "runs on another thread." Pure Spring `@TransactionalEventListener` **does not implicitly enable `@Async`**. With a non-async post-commit listener, the producer may **have to wait for the listener to finish before returning the result**, even though the source data has already committed.

### Example: synchronous post-commit callback

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class WriteAuditAfterCommit {

    private final AuditWriter writer;

    WriteAuditAfterCommit(AuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPaid event) {
        writer.recordCommittedPayment(event);
    }
}
~~~

If a post-commit callback needs to write new data to the database, use a separate transaction through a properly proxied Spring bean:

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditWriter {

    private final AuditEntryRepository repository;

    public AuditWriter(AuditEntryRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordCommittedPayment(OrderPaid event) {
        repository.save(AuditEntry.paymentCommitted(
                event.eventId(), event.orderId()
        ));
    }
}
~~~

The repository and entity types are **illustrative and need to be implemented**. Extracting `AuditWriter` into a separate bean ensures the `recordCommittedPayment` call goes through the Spring transaction proxy. Do not call `this.recordCommittedPayment(...)` within the same bean and assume `@Transactional(REQUIRES_NEW)` will definitely be applied.

**Why does `REQUIRES_NEW` matter after commit?** When Spring invokes a post-commit callback, some transaction resources from the old transaction may still be bound to the thread, yet the source transaction has already completed and **there will be no new commit for writes that inadvertently join the old resource**. If a genuinely new write operation is needed, a new independent transaction must be started.

If a post-commit listener throws an exception, that exception may affect the observable outcome of the committing call, but **cannot roll back the source transaction that already committed**. You must therefore avoid telling the client "payment did not occur" merely because a post-commit reaction failed.

### Publishing outside a transaction

By default, `@TransactionalEventListener` **does not execute** when an event is published outside a transaction, unless `fallbackExecution = true` is explicitly configured. If fallback is enabled, you must clearly define what processing means when there is **no source commit**.

A method annotated with `@Transactional` but invoked via **self-invocation** (an internal call within the same bean, bypassing the transaction proxy) may also lack an active transaction despite what the author expects. When diagnosing a post-commit listener that does not run, verify whether a transaction **actually exists at runtime**, not just whether the annotation appears in source code.

## 7. `@EventListener` is not guaranteed to be synchronous in every configuration

Three variants must be distinguished:

**Variant A — Default synchronous.** `SimpleApplicationEventMulticaster` has no asynchronous `TaskExecutor`: a standard `@EventListener` is called on the publisher's thread.

**Variant B — Listener annotated with `@Async`.** With async infrastructure enabled and proxying working properly, an `@EventListener` method can execute on an executor. Exceptions and transactions no longer behave like the synchronous variant.

**Variant C — Multicaster with a custom executor.** The infrastructure can dispatch certain listeners via an executor depending on each listener's async support. Listeners bound to transaction phases have their own rules, and you cannot assume all of them are offloaded to the executor simply because the multicaster is configured.

Therefore the accurate statement is:

> **With the default Spring multicaster and a standard non-async `@EventListener`, execution is synchronous.**

You should not conclude from the `@EventListener` annotation alone that execution is forced onto the same thread in every Spring Boot application.

## 8. Synchronous fan-out, ordering, and multi-module transactions

A producer can have multiple synchronous consumers receiving `OrderPaid`:

~~~text
orders -- OrderPaid --> audit
                    --> metrics
                    --> policy-check
~~~

Each matching listener can be invoked when the event is published. However:

1. **There is no automatic atomicity across multiple resources.** If both `orders` and `audit` participate in the same database transaction, their changes can roll back together. If a listener sends HTTP requests, emails, or writes to an independent database, the `orders` transaction does not automatically control those side effects.
2. **Processing times accumulate.** A slow first listener delays the remaining steps and the producer itself.
3. **Exceptions can short-circuit fan-out.** Subsequent listeners may never run.
4. **Ordering is not a workflow.** `@Order` can order listeners during synchronous dispatch, but it does not enforce cross-module business conditions when side effects exist outside the transaction.
5. **A listener may be invoked multiple times** if the publisher emits the event multiple times for the same business occurrence; synchronous execution is not an *exactly-once* guarantee.

~~~mermaid
flowchart TD
    A["Producer publishes OrderPaid in T1"] --> B["Synchronous audit listener"]
    B --> C{"Audit succeeds?"}
    C -->|Yes| D["Synchronous metrics listener"]
    C -->|No| E["Exception may propagate to producer"]
    D --> F["publishEvent returns to producer"]
    F --> G{"Does T1 commit?"}
    G -->|Yes| H["Source state is committed"]
    G -->|No| I["State in T1 rolls back"]
    E --> I
~~~

This diagram illustrates the **default execution path when exceptions are unhandled**; an application with a custom error handler or different rollback rules can produce a different outcome.

### What can `@Order` be used for?

~~~java
@Component
class LocalDiagnostics {

    @Order(10)
    @EventListener
    void inspect(OrderPaid event) {
        // Synchronous diagnostic reaction.
    }

    @Order(20)
    @EventListener
    void record(OrderPaid event) {
        // Another reaction to the same event.
    }
}
~~~

The imports for `@Order`, `@EventListener`, and `@Component` are omitted for brevity. `@Order` is a scoped invocation-ordering tool, **not a durable event delivery guarantee**. For a sequence like "must record an invoice before shipping," use an explicit service/workflow with clear state rather than relying solely on listener priority.

## 9. Latency and resources: synchronous execution has real cost

On a synchronous call path, the producer's total duration absorbs the latency of its listeners. When listeners execute sequentially, an approximate model is:

\[
T_{request} \approx T_{business} + \sum_{i=1}^{n} T_{listener_i} + T_{commit}
\]

This formula is an **architectural approximation** for a sequential call path; actual duration also includes overhead from Spring, the database, scheduling, connection pools, and other factors. Do not treat it as an absolute SLA formula.

Illustrative example:

| Work item | Assumed latency |
| --- | ---: |
| Order business processing | 25 ms |
| Audit listener database write | 15 ms |
| Listener calling external email service | 800 ms |
| Transaction commit and overhead | 20 ms |
| **Approximate total with sequential execution** | **860 ms** |

A slow external API can become the single largest driver of response time; if called while T1 is still open, the transaction holds connections, locks, or other resources longer than necessary.

### Choosing suitable workloads

**Better suited for synchronous execution:**

- Local checks or constraints that must run before the transaction completes, when the team decides to express them via events and accepts the coupling.
- Small database writes that can participate in the source transaction and must roll back together.
- Cheap in-memory calculations or updates with clear semantics and no external side effects.
- Lightweight diagnostics or internal metrics designed not to disrupt core functionality.

**Usually unsuitable for a synchronous `@EventListener` inside a transaction:**

- Calling email/SMS providers, payment gateways, shipping services, or external HTTP endpoints that can time out.
- CPU-heavy tasks, report exports, bulk sends, or batch jobs.
- Reactions that may take seconds to complete and require independent retries.
- Side effects that cannot be rolled back when the producer transaction fails.

**Synchronous does not automatically mean bad.** It is a sound choice when sharing the thread and transaction genuinely serves a business invariant, processing time is predictable, and failures should propagate back to the producer. When those conditions do not hold, consider post-commit listeners, async execution, or a separate business workflow.

## 10. Synchronous event or direct service call?

Events reduce direct source-code dependencies from producer to consumer, but **do not eliminate runtime coupling** when a synchronous listener sits on the producer's success path.

| Question | Direct synchronous service call | Synchronous event |
| --- | --- | --- |
| Does the producer know who handles it? | Yes, calls a specific API | Does not need to know the list of listeners |
| Need a return value for business decisions? | Natural and explicit | Awkward; events should generally not be used as request-response |
| Can a consumer error affect the producer? | Yes | Yes, under default sync configuration |
| Can consumers be added without editing the producer? | Usually requires updating the orchestrator | New listeners can register independently |
| Can it join the source transaction? | Yes, if sharing the resource/transaction manager | Yes, with a sync listener in the same transaction |
| Automatic durable retry infrastructure? | No | No; a plain sync `@EventListener` is not backed by the registry either |

A helpful design rule:

- **Invariant requiring an immediate result:** prefer a synchronous API/command with an explicit contract; a sync event may be used if you understand and accept the runtime dependency.
- **A committed fact with multiple independent reactions:** prefer post-commit events, choosing sync-after-commit or async based on latency and reliability needs.
- **Long-running, failure-prone, or recoverable work:** prefer post-commit processing with a separate transaction, the Event Publication Registry when appropriate, and idempotency.

An event should not just be a disguised command. `OrderPaid` states that an order's payment was recorded; `SendEmailNow` instructs a consumer to take action. When the producer needs to know "did the email send successfully?", a synchronous event is rarely the clearest API contract.

## 11. Synchronous events and the Event Publication Registry

Spring Modulith supports the **Event Publication Registry** to track the publishing and completion of event publications for **supported transactional event listeners**. When a durable repository (such as a version-appropriate JDBC or JPA backend) is configured and the publication is created inside the source transaction, the registry can persist the delivery intent in the same transaction as the source data.

**What to distinguish:**

- **A plain synchronous `@EventListener`** does not automatically become a durable publication with resend capability just because Spring Modulith is present. If the listener runs before commit, all side-effect risks must still be evaluated like a synchronous call.
- **A post-commit `@TransactionalEventListener`**, even when the callback is invoked synchronously, can participate in Spring Modulith's supported publication tracking model when the registry/integration is properly configured.
- **`@ApplicationModuleListener`** is the convenient choice for **asynchronous, separate-transaction** post-commit reactions, isolating failures from the source transaction while still requiring a configured registry and idempotent consumers.

~~~mermaid
flowchart TD
    P["Producer publishes OrderPaid in T1"] --> S{"Choose listener registration"}
    S --> A["@EventListener sync"]
    S --> B["@TransactionalEventListener AFTER_COMMIT sync"]
    S --> C["@ApplicationModuleListener async"]
    A --> AT["Runs on publish thread, possibly pre-commit"]
    B --> BT["Runs in post-commit phase, can use registry"]
    C --> CT["Runs after commit via executor and new transaction"]
    BT --> R["Publication tracking if appropriate persistence is configured"]
    CT --> R
    R --> F{"Consumer completes?"}
    F -->|Yes| D["Mark publication complete"]
    F -->|No| E["Incomplete publication remains, requires recovery"]
~~~

Do not infer that the registry **retries infinitely on its own**, guarantees "exactly-once" effects, or turns internal events into Kafka/RabbitMQ messages. You must check storage configuration, incomplete publication states, resubmission on restart, and error-handling mechanisms for your chosen version.

### Differences between rollback and post-commit failure

| Situation | Sync `@EventListener` in T1 | Sync `AFTER_COMMIT` listener |
| --- | --- | --- |
| T1 rolls back after publish | Listener may already have run; DB changes in T1 roll back, external side effects may still have occurred | Not invoked for rolled-back transactions |
| T1 commits successfully | Listener already ran before commit | Triggered after commit |
| Listener throws an exception | Can cause T1 to roll back | T1 already committed and cannot be rolled back |
| Listener writes new DB data | Can join T1 if using the same resource | Needs an appropriate new transaction to commit new writes |
| Crash recovery needed | Not provided automatically by `@EventListener` | Requires a durable registry and resubmission, not just the annotation |

## 12. Testing synchronous events

A good test does not only verify that `publishEvent(...)` was called; it verifies **relative ordering, transactions, exceptions, and side effects**.

### Test matrix

| Scenario | Expected outcome to verify |
| --- | --- |
| Producer publishes `OrderPaid` for the first time | Matching sync listener runs before producer continues past publish |
| No new transition | Producer does not publish a duplicate business event |
| Sync listener throws `RuntimeException` | Exception propagates under default config; source transaction can roll back |
| Producer explicitly rolls back after publish | Listener writes in the same T1 roll back; external side effects do not roll back automatically |
| Listener uses a different database/resource | Do not assume atomic rollback across both operations |
| `@TransactionalEventListener(AFTER_COMMIT)` | Does not run when T1 rolls back; runs when T1 actually commits |
| `AFTER_COMMIT` callback needs DB writes | Uses an independent `REQUIRES_NEW` transaction; verify record is committed |
| Multiple listeners with `@Order` | Observed order matches sync configuration in the test |
| Non-default async configuration | Do not infer same-thread execution from the annotation alone |
| Post-commit listener fails then recovers | Publication remains incomplete if durable registry is configured; retry does not duplicate side effects |

### Unit test with plain Spring publisher and listener

To demonstrate default synchronous behavior, you can use a small test Spring application context:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.event.EventListener;

class SynchronousEventTest {

    record OrderPaid(UUID orderId) {}

    static final class Recorder {
        final List<String> calls = new ArrayList<>();
    }

    @Configuration
    static class TestConfig {

        @Bean
        Recorder recorder() {
            return new Recorder();
        }

        @Bean
        TestListener testListener(Recorder recorder) {
            return new TestListener(recorder);
        }
    }

    static final class TestListener {

        private final Recorder recorder;

        TestListener(Recorder recorder) {
            this.recorder = recorder;
        }

        @EventListener
        public void on(OrderPaid event) {
            recorder.calls.add("listener");
        }
    }

    @Test
    void listenerRunsBeforePublishReturns() {
        try (var context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {

            Recorder recorder = context.getBean(Recorder.class);
            recorder.calls.add("before");

            context.publishEvent(new OrderPaid(UUID.randomUUID()));

            recorder.calls.add("after");

            assertThat(recorder.calls)
                    .containsExactly("before", "listener", "after");
        }
    }
}
~~~

This test intentionally **does not use transactions, async execution, or the Event Publication Registry**; it only proves the basic synchronous behavior of a standard application context. It does not prove rollback behavior, crash recovery, or that every `@EventListener` bean in every application is always synchronous.

### Transactional integration testing

In the sample Spring Boot application, write separate tests to observe:

1. **Same T1:** producer updates the order and publishes the event; sync listener writes audit to the same database; source transaction commits → both records exist.
2. **Rollback T1:** producer throws an exception after publish → neither the order nor the audit in T1 exists after rollback.
3. **Listener error:** audit throws an uncaught runtime exception → producer/transaction reacts according to the expected rollback rules.
4. **AFTER_COMMIT:** register a non-async `@TransactionalEventListener`; producer rollback produces no reaction, commit produces the reaction.
5. **`REQUIRES_NEW`:** after commit, the listener calls a service through a proxy to persist an independent audit record; verify the record is actually committed.
6. **Publication Registry:** if the exercise configures the registry, induce a post-commit failure and inspect incomplete publications/recovery instead of merely mocking the publisher.

**Important pitfall:** tests annotated with `@Transactional` typically roll back automatically at the end; an `AFTER_COMMIT` listener will **not be triggered** if the test transaction does not commit. Structure tests so the transaction actually ends with a commit when testing that phase.

## 13. Observing performance and errors of synchronous listeners

Because synchronous listeners sit on the producer's call path, **listener latency and exceptions must be monitored alongside source business latency**. If a payment request is unusually slow, you need to know whether time was spent in the database, in a specific listener, or in an external resource.

| Signal | Purpose |
| --- | --- |
| `eventType`, `eventId`, `orderId` | Correlate an event publication with a business transaction |
| `listenerName`, `handlerMethod` | Identify which synchronous reaction was invoked |
| `threadName`, `txActive` during diagnostics | Verify the sync/transaction behavior of the configuration |
| `handlerDuration`, `publishDuration` | Spot listeners slowing down the producer |
| Errors and exception types per listener | Distinguish validation, database, and external API errors |
| `transactionOutcome` | Know whether the source committed or rolled back, avoiding confusion with listener execution |
| `publicationStatus` for transactional listeners | Detect unfinished post-commit work when the registry is used |
| `duplicateSuppressed` in consumers | Track events reprocessed without causing duplicate effects |

Do not log the entire event if it contains personal data or sensitive payment details. `eventId` can be included in structured logs/tracing; **do not use `eventId` as a metric label**, as it creates excessive series cardinality.

One practical way to measure duration is:

~~~java
long started = System.nanoTime();
try {
    // Execute synchronous listener logic.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    // Record duration metric by eventType and listener.
}
~~~

`System.nanoTime()` is suitable for measuring **relative elapsed durations within a single process**, not absolute wall-clock timestamps. When you need the date and time an event occurred, use `Instant` and define the business timestamp clearly in the contract.

## 14. Hands-on exercise: synchronous, rollback, and after commit

### Problem statement

A ticketing system has `reservations`, `audit`, `notifications`, and `loyalty` modules. When `reservations` confirms payment, it publishes `ReservationPaid`.

- `audit` must save a transaction trail in the **same database transaction** as the reservation.
- `notifications` must create an email-sending request **only after** the reservation commits successfully.
- `loyalty` adds points idempotently and can tolerate delayed completion.

### Implementation steps

1. Define `ReservationPaid(eventId, reservationId, paymentId, customerId, occurredAt)` in the public API of `reservations`.
2. Write a `@Transactional` producer that only publishes the event when a new payment reference actually changes the reservation state.
3. Write a synchronous `@EventListener` in `audit` that persists an audit entry in the same database/transaction T1.
4. Trigger a rollback of T1 after publish; verify that both the reservation and the audit entry roll back.
5. Have the `audit` listener throw a runtime exception; verify that the exception affects the producer under the default configuration and T1 rolls back.
6. Write a synchronous `@TransactionalEventListener(phase = AFTER_COMMIT)` listener for `notifications`. If the listener writes to the DB, call a `@Transactional(REQUIRES_NEW)` service through a Spring proxy.
7. Trigger a rollback of T1 again; verify that no email request is created by the post-commit listener.
8. Switch `loyalty` to `@ApplicationModuleListener` for post-commit, asynchronous, separate-transaction processing. Make it fail once and reprocess if a durable registry is configured.
9. Add a unique constraint on `eventId` or an appropriate business key, and verify that retries do not award duplicate points.
10. Measure request duration with a fast `audit` listener versus an intentionally slow `audit` listener, and explain why synchronous listeners increase latency and transaction hold times.

### Self-check questions

**1. Does `publishEvent(...)` returning mean the database has already committed?** No. When the producer runs inside a transaction, a synchronous listener can finish **before the source transaction commits**.

**2. Does a synchronous listener throwing an error roll back the producer?** Possibly. Under the default synchronous configuration, when a runtime exception escapes a `@Transactional` method, Spring typically rolls back according to its default rules. However, catching the exception, custom rollback rules, or an error handler can change the outcome.

**3. Is `@TransactionalEventListener(AFTER_COMMIT)` always asynchronous?** No. Unless paired with an explicit async mechanism, the callback can run synchronously on the thread completing the transaction. It differs from a synchronous `@EventListener` that runs immediately at publish time.

**4. Is `@ApplicationModuleListener` synchronous?** Not under its standard annotation configuration: it is a Spring Modulith convenience annotation for post-commit, asynchronous, and separate-transaction execution.

**5. Should you call an email provider directly inside a synchronous listener of a payment transaction?** Usually no. External side effects do not roll back automatically, can time out, and prolong the transaction. Instead, create a send request after commit or use an appropriate outbox/retry design.

**6. With the Event Publication Registry, is a synchronous `@EventListener` automatically retried after a restart?** No. The registry tracks publications for supported transactional listeners when properly configured, not as a blanket guarantee for every synchronous listener.

## 15. Checklist when choosing synchronous events

- [ ] Distinguish the business fact of an event from how a listener executes.
- [ ] Know that a standard `@EventListener` runs synchronously **with the default multicaster**, without assuming that applies to every configuration.
- [ ] Identify whether the listener runs inside the source transaction.
- [ ] Do not confuse `publishEvent` returning with a successful commit.
- [ ] Understand that exceptions from a synchronous listener can propagate back to the producer.
- [ ] Do not swallow errors for mandatory operations without a consistency policy.
- [ ] Share T1 only when operations genuinely share the same transaction resource.
- [ ] Avoid slow or non-rollbackable HTTP/email/SMS calls inside T1 unless the business requires it.
- [ ] Do not rely on `@Order` as a substitute for a business workflow or invariant.
- [ ] Distinguish sync `@EventListener` from sync `@TransactionalEventListener(AFTER_COMMIT)`.
- [ ] When a post-commit callback writes to the DB, use an appropriate new transaction through a proxy.
- [ ] Know that standard `@ApplicationModuleListener` is post-commit, asynchronous, and uses its own transaction.
- [ ] Do not assume sync `@EventListener` is guaranteed durable retries by the registry.
- [ ] Write tests covering ordering, rollback, exceptions, and latency.
- [ ] Include logs/metrics tagged with `eventId` and listener info to diagnose inter-module communication.

## Key Takeaways

**Synchronous processing** in Spring Modulith usually means an `@EventListener` invoked immediately during `publishEvent(...)` by the default synchronous multicaster. This model is easy to work with, can share a transaction with the producer, and lets exceptions propagate back, but it increases latency and couples the producer's runtime success more tightly to consumers.

Do not confuse **synchronous** with **"runs after commit"**: `@TransactionalEventListener(AFTER_COMMIT)` can run synchronously *after* the source data has committed, whereas `@ApplicationModuleListener` supports **asynchronous** post-commit execution in a separate transaction. The right choice depends on business invariants, latency budgets, required reliability, and how you operate retries, idempotency, the Event Publication Registry, and observability. Public event contracts and clear module boundaries reduce source-code coupling; proper transaction design preserves consistency when consumers react.
