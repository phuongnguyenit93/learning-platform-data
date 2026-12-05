# AFTER_COMMIT Phase

## Lesson Objectives

When the `orders` module confirms that an order has been paid, the `loyalty`, `notifications`, and `reporting` modules may need to react to the `OrderPaid` event. However, they should only process a fact **that has already been committed**, not a transient state still susceptible to rollback inside `orders`'s transaction. In Spring, `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` is an essential mechanism for achieving this.

This lesson belongs to the **Transactional listener** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** module: communicating between Spring Modulith modules via application events, reducing source-code coupling, protecting business boundaries, and building reliable processing through publishers, listeners, the Event Publication Registry, retries, testing, and observability. The focus here is the **AFTER_COMMIT phase**: its trigger conditions, differences from other phases, impact on transactions, and durability limits.

After this lesson, you should be able to explain:

1. Why an event can be **published before commit** while the listener only **receives it after commit**.
2. Why `AFTER_COMMIT` **does not automatically mean asynchronous**, a new transaction, or durable event delivery.
3. How to use `@Transactional(propagation = REQUIRES_NEW)` properly when a post-commit listener needs to write data.
4. Why a post-commit listener failure **cannot roll back the already-succeeded source transaction**.
5. How to combine Spring Modulith's `@ApplicationModuleListener`, Event Publication Registry, idempotency, retries, and testing to close post-commit gaps.

## 1. Why is AFTER_COMMIT needed?

Suppose a customer just paid for order `O-100`. The `orders` module updates the status to `PAID` in transaction `T1`, then publishes `OrderPaid`. If the `notifications` module uses a listener that runs immediately at `publishEvent`, it could send a confirmation email before the database completes the transaction. If `T1` rolls back, that email has already gone out even though the order is not actually `PAID`.

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Orders as orders
    participant DB as Database
    participant Immediate as Listener at publish time
    participant After as AFTER_COMMIT listener

    Client->>Orders: Confirm valid payment
    Orders->>DB: Open T1, save PAID status
    Orders->>Orders: publishEvent(OrderPaid)
    Orders->>Immediate: @EventListener is invoked
    Note over Immediate: May produce premature side effects
    Orders->>DB: Commit T1
    DB-->>Orders: Commit succeeds
    Orders->>After: Trigger AFTER_COMMIT
    Note over After: Processes only after source commit
~~~

The `AFTER_COMMIT` phase expresses a very specific condition: **only trigger the callback after the associated transaction commits successfully**. When the source transaction rolls back, this callback is not invoked. That suits reactions such as creating a notification request, updating a revenue projection, awarding post-payment loyalty points, or initiating a post-processing step.

However, "source committed" **does not mean** consumers have finished. A post-commit listener can throw an exception, run slowly, or lose its invocation if the process stops. AFTER_COMMIT protects **the valid point in time to start reacting**, without automatically guaranteeing **the reaction will succeed**.

### Three facts that must be distinguished

| Fact | When can it be asserted? | Must not be inferred |
| --- | --- | --- |
| Event has been published | Producer called `publishEvent(event)` | Source has committed |
| Source transaction committed | Database/transaction manager completed commit | All listeners have processed |
| One listener completed | Business effect and listener completion state verified | All remaining consumers also completed |

A single `OrderPaid` may be received by three modules. `loyalty` finishing first, `reporting` still pending, and `notifications` failing is an entirely possible state after commit.

## 2. How do BEFORE_COMMIT, AFTER_COMMIT, and @EventListener differ?

Spring provides `@EventListener` for general application events and `@TransactionalEventListener` to select a transaction phase. With `@TransactionalEventListener`, **`AFTER_COMMIT` is the default phase** if the `phase` attribute is omitted.

| Registration | When is the listener called? | If the source rolls back? | Automatically async? |
| --- | --- | --- | --- |
| `@EventListener` with default multicaster | Immediately at publish, usually synchronously | May **already have run** | No |
| `@TransactionalEventListener(BEFORE_COMMIT)` | When transaction prepares to commit | Does not run if commit phase not reached; may still roll back after callback | No |
| `@TransactionalEventListener(AFTER_COMMIT)` | After source commit succeeds | **Does not run** | No |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | When transaction rolls back | Runs on the rollback branch | No |
| `@TransactionalEventListener(AFTER_COMPLETION)` | After transaction finishes, commit or rollback | May run | No |
| `@ApplicationModuleListener` | Modulith convenience for post-commit reaction | Does not run when source rolls back | **Yes**, with separate transaction |

A plain `@TransactionalEventListener` is not automatically dispatched to a background thread. Unless `@Async` or an equivalent mechanism is configured, the AFTER_COMMIT callback typically executes **synchronously on the thread completing the transaction**. Thus the original API call may still wait for the post-commit callback to finish before returning, even though the source data has committed.

This differs from `@ApplicationModuleListener`, Spring Modulith's annotation that combines post-commit semantics, asynchronous execution, and a new transaction. **Do not confuse "after commit" with "off-thread."**

### Crucial point about phase names

- **`BEFORE_COMMIT`** is before the transaction commits; the handler can cause the commit to fail.
- **`AFTER_COMMIT`** is after the commit succeeds; the handler cannot reverse that commit.
- **`AFTER_COMPLETION`** is after the transaction finishes, covering both commit and rollback. Do not use it to send a "succeeded" notification without distinguishing the outcome.

The exact ordering among different callbacks and transaction synchronizations also depends on the transaction manager; the contractual meaning of AFTER_COMMIT is **the source commit succeeded**, not "all resources have been completely closed."

## 3. Post-commit event lifecycle model

A standard execution path for `OrderPaid` can be described in milestones:

~~~text
T1 begins
  1. orders verifies confirmed payment
  2. orders transitions status PENDING -> PAID
  3. orders creates OrderPaid(eventId, orderId, ...)
  4. orders calls ApplicationEventPublisher.publishEvent(event)
  5. Spring registers transactional listener for AFTER_COMMIT phase
  6. orders finishes processing inside T1
  7. Transaction manager commits T1 successfully
  8. Spring triggers AFTER_COMMIT callback
  9. Consumer performs its own reaction
 10. Consumer finishes; if a registry is present, completion is tracked

If T1 rolls back at step 6 or 7:
  -> do not invoke AFTER_COMMIT listener for T1
~~~

At step 4, the event has been **created and published**, yet the `PAID` state cannot yet be considered durable. The event is passed into Spring's mechanism so listeners are registered and wait for the right phase. If the database reports a constraint error at commit, the AFTER_COMMIT branch **does not run**.

The flow can be illustrated across the two outcomes:

~~~mermaid
flowchart TD
    A["Producer in transaction T1"] --> B["Change business state"]
    B --> C["publishEvent(OrderPaid)"]
    C --> D["Register AFTER_COMMIT listener"]
    D --> E{"How does T1 finish?"}
    E -->|"Rollback"| F["AFTER_COMMIT does not run"]
    E -->|"Commit"| G["Trigger post-commit listener"]
    G --> H{"Consumer succeeds?"}
    H -->|"Yes"| I["Consumer effect recorded"]
    H -->|"No"| J["Source already committed; recovery policy needed"]
~~~

**Note:** a callback receiving an event does not mean the payload is retained indefinitely. Without a suitable durable publication infrastructure, a process crash can lose the ability to reprocess after the source has committed.

## 4. Contract design and module boundaries

In Spring Modulith, `orders` is the owner of the `OrderPaid` fact. Other modules only depend on the **public event contract**, without needing to access internal repositories or JPA entities of `orders`.

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPaid.java
│   └── internal
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
├── loyalty
│   └── internal
│       └── AwardPointsOnOrderPaid.java
└── notifications
    └── internal
        └── NotifyOnOrderPaid.java
~~~

Contract:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

/**
 * Order accepted by orders to transition to PAID.
 * Cross-module effects should be processed after the source commit.
 */
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

To expose the `orders.events` subpackage as a module API, you can declare in `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The `loyalty` module can restrict dependency permissions in `loyalty/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.loyalty;
~~~

The `orders::events` notation assumes the module uses the default name `orders`. Module-boundary annotations verify **valid source-code dependencies**; they **do not change listener phases**, create queues, or make events durable.

### Why use an immutable record?

The payload should contain only IDs, timestamps, and a minimal snapshot. A post-commit listener runs when the producer's persistence context is no longer suitable for accessing lazy entities. Passing a managed `OrderEntity` or an entire object graph in the event increases coupling and leads to lazy loading errors, unintended mutations, or internal leakage.

`occurredAt` should have a clear meaning: when the source module created the event for a valid transition. It **may be earlier than commit** and is not `loyalty`'s `processedAt`. When receiving the same event again, keep the original `eventId` and `occurredAt`; retry/received timestamps belong to consumer processing metadata.

## 5. Producer publishes the event within the source transaction

To use `AFTER_COMMIT` properly, the producer should publish inside a Spring-managed transaction. Example:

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
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method; returns false if payment already recorded.
        if (!order.markPaidIfNew(paymentId)) {
            return;
        }

        orders.save(order);

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, and `markPaidIfNew` are hypothetical components that you must implement yourself. `paymentId` must correspond to a **verified** payment result from a trusted source, not a client-asserted claim of success.

If `markPaidIfNew` prevents duplicate transitions, re-delivering the same payment callback will not emit a new `OrderPaid`. Under concurrent callbacks, appropriate transaction isolation, optimistic locking, or data constraints are also required so two processes do not create events for the same payment.

**Reading the code accurately:** `events.publishEvent(...)` is invoked **inside T1**, before the transaction interceptor commits. `@TransactionalEventListener(AFTER_COMMIT)` does not run at that line yet. If another synchronous `@EventListener` also listens for `OrderPaid`, it may run right there; AFTER_COMMIT is a separate registration.

### Self-invocation can lose the transaction you think you have

Under Spring's standard proxy mechanism, one method in the same bean calling another `@Transactional` method on itself can **bypass the transaction proxy**. The event is then published **outside a transaction**, and `@TransactionalEventListener` will not run by default.

~~~java
@Service
class PaymentFacade {

    public void handle(UUID orderId, UUID paymentId) {
        // Self-invocation on the same instance: bypasses the transaction proxy.
        record(orderId, paymentId);
    }

    @Transactional
    public void record(UUID orderId, UUID paymentId) {
        // T1 is not guaranteed when called from handle() above.
    }
}
~~~

Place the transaction boundary on a Spring bean called through its proxy, or choose an appropriate transaction mechanism; verify with integration tests rather than merely looking at annotations.

## 6. Writing a simple AFTER_COMMIT listener

A listener can use `@TransactionalEventListener` directly, specifying the phase explicitly so readers see the intent:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaymentNotificationListener {

    private final NotificationRecorder recorder;

    PaymentNotificationListener(NotificationRecorder recorder) {
        this.recorder = recorder;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPaid event) {
        recorder.recordObservedEvent(event);
    }
}
~~~

`NotificationRecorder` is an illustrative component. If `recordObservedEvent` only logs or records metrics through a mechanism not needing a database transaction, the example is sufficient to understand the invocation milestone. If it **writes to a database** or creates a delivery request in the database, you need to understand the transaction issue in the next section.

### Can the phase attribute be omitted?

Yes. With `@TransactionalEventListener`, `AFTER_COMMIT` is the default phase. These two declarations have the same phase semantics:

~~~java
@TransactionalEventListener
void on(OrderPaid event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPaid event) { /* ... */ }
~~~

Writing `phase = AFTER_COMMIT` is often helpful in educational documentation or in a codebase using multiple listener phases. It does not make the callback more asynchronous, faster, or more durable.

## 7. Major pitfall: AFTER_COMMIT still has lingering transaction resources

Many developers assume: "the transaction has committed, so if the listener writes to the database via a repository as usual, the data will surely commit." This is a **dangerous** assumption.

Under Spring's transaction synchronization behavior, when a post-commit callback runs, some resources from the old transaction (such as a connection or session) **may still be bound to the thread**. The source transaction has already committed and there will be **no new commit** for writes that inadvertently participate in that resource. Therefore, Spring recommends using **a new transaction** for data operations that truly need to be persisted after commit.

### Safe design: thin callback + REQUIRES_NEW service

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaymentNotificationListener {

    private final NotificationRequestWriter writer;

    PaymentNotificationListener(NotificationRequestWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPaid event) {
        writer.enqueue(event);
    }
}
~~~

Service writing in a new transaction:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationRequestWriter {

    private final NotificationRequestRepository requests;

    public NotificationRequestWriter(NotificationRequestRepository requests) {
        this.requests = requests;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void enqueue(OrderPaid event) {
        requests.insertOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`NotificationRequestRepository.insertOnce` is an **illustrative application-defined API** that must guarantee idempotent writes, for example via a unique constraint on `source_event_id`. The snippet assumes the transaction manager supports independent transactions and is properly configured with the repository.

Because `PaymentNotificationListener` calls **another Spring bean**, the call goes through Spring's transaction proxy so `REQUIRES_NEW` takes effect. Do not put `@Transactional(REQUIRES_NEW)` on a method in the same bean, call it via `this.enqueue(...)`, and expect Spring to intercept self-invocation.

### Do not do this

~~~java
@Component
class UnsafeNotificationListener {

    private final NotificationRequestRepository requests;

    UnsafeNotificationListener(NotificationRequestRepository requests) {
        this.requests = requests;
    }

    @TransactionalEventListener
    void on(OrderPaid event) {
        // Risks reusing the just-committed transaction's resource,
        // without a new commit for this write operation.
        requests.save(...);
    }
}
~~~

This is a **warning** example, not a claim that every post-commit `save()` always fails. The outcome depends on the transaction manager, propagation, repository, and resources. Test that the record actually exists after the callback finishes, rather than only checking that `save` was called.

## 8. Is AFTER_COMMIT synchronous?

**By default, `@TransactionalEventListener(AFTER_COMMIT)` is not asynchronous.** The listener can be invoked on the thread handling the producer's transaction commit. This has two consequences:

- The callback runs **after T1's data has committed**, yet the original API call may **not have returned a response yet** because it is waiting for the callback to finish.
- A time-consuming post-commit task such as slow HTTP/email can still slow down the caller's execution path, even though it no longer holds transaction T1 open as before commit.

~~~mermaid
sequenceDiagram
    participant API as HTTP request thread
    participant DB as Database
    participant L as AFTER_COMMIT listener
    API->>DB: Commit T1
    DB-->>API: Commit OK
    API->>L: Invoke post-commit listener
    L->>L: Process synchronously
    L-->>API: Return
    API-->>API: Complete and return response
~~~

The diagram depicts a **typical synchronous callback case**, not a guarantee about the ordering of all middleware, response wrappers, or custom executors.

If the business domain accepts eventual consistency and you want to reduce request latency, an appropriate asynchronous mechanism can be used, but you must understand that **running on another thread does not automatically grant a separate transaction or persistence for crash recovery**.

### Comparison with @ApplicationModuleListener

In Spring Modulith, `@ApplicationModuleListener` is a convenient annotation for cross-module reactions: it typically combines post-commit `@TransactionalEventListener`, `@Async`, and `@Transactional(propagation = REQUIRES_NEW)`.

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPaid {

    private final LoyaltyLedger ledger;

    AwardPointsOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.awardOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`LoyaltyLedger.awardOnce` is an illustrative business method. Deduplication against duplicate point awards must be implemented in the database. The listener may run **after** the payment request has already returned a response; a commit in `orders` does not mean `loyalty`'s ledger is updated immediately.

| Property | `@TransactionalEventListener(AFTER_COMMIT)` | `@ApplicationModuleListener` |
| --- | --- | --- |
| After source commit | Yes | Yes |
| Asynchronous by default | No | Yes |
| Default new transaction for handler | No | Yes per standard annotation configuration |
| Impact on request latency | Potentially direct | Usually more isolated |
| Guarantees exactly-once on its own | No | No |
| Needs registry/storage for crash recovery | Yes | Yes |
| Consumer needs idempotency on redelivery | Yes | Yes |

Do not pick `@ApplicationModuleListener` for an invariant requiring a synchronous result before returning success. In that case, design a workflow or a synchronous service API with clearer semantics.

## 9. When there is no transaction, does an AFTER_COMMIT listener receive the event?

By default, **no**. `@TransactionalEventListener` must be able to associate the event with a compatible transaction. If `publishEvent` is called outside a transaction, there is no source commit phase to trigger the callback, so the listener is skipped.

~~~java
@Component
class SomePublisher {

    private final ApplicationEventPublisher publisher;

    SomePublisher(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    void publishWithoutTransaction(OrderPaid event) {
        publisher.publishEvent(event);
    }
}
~~~

A regular `@EventListener` can still receive that event, whereas `@TransactionalEventListener(AFTER_COMMIT)` will not by default.

### fallbackExecution

Spring allows setting:

~~~java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true
)
void on(OrderPaid event) {
    // May be invoked immediately when there is no transaction to wait for commit.
}
~~~

**Think carefully before enabling this.** When no transaction exists, the fallback branch lacks a source commit as a safety guard. If consumer logic strictly depends on "the order has committed," fallback can undermine the very purpose of AFTER_COMMIT. Enable it only when business requirements explicitly define handling both cases and tests cover it.

### Nested transactions and REQUIRES_NEW

If a producer publishes inside a `REQUIRES_NEW` transaction **nested within** an outer workflow holding another transaction, the AFTER_COMMIT callback binds to **the transaction where the event was published**. It can run right when the inner transaction commits, **even if the outer transaction subsequently rolls back**. Never infer "AFTER_COMMIT means the whole request/workflow succeeded"; it speaks only of **the associated transaction**.

In environments using reactive transactions, transaction context does not propagate like thread-bound imperative transactions. Spring versions supporting transactional events in reactive flows require an appropriate transaction-context propagation mechanism (such as `TransactionalEventPublisher` and context metadata). Do not blindly apply this article's thread-local assumptions to reactive pipelines without checking your version and actual publishing setup.

## 10. Post-commit exceptions: consumer failure cannot roll back T1

A typical scenario:

1. `orders` commits the `PAID` status successfully.
2. Spring triggers the `AFTER_COMMIT` callback in `notifications`.
3. `NotificationRequestWriter.enqueue(...)` hits a database error or an external API timeout.
4. The consumer fails to finish, yet **the order is already in `PAID` status**.

~~~mermaid
flowchart TD
    A["orders's T1 commits successfully"] --> B["AFTER_COMMIT listener receives OrderPaid"]
    B --> C{"Consumer processing succeeds?"}
    C -->|"Yes"| D["Consumer effect recorded"]
    C -->|"No"| E["Exception / incomplete publication"]
    E --> F["T1 cannot be rolled back retroactively"]
    F --> G["Needs retry, recovery, or manual intervention"]
~~~

This differs in error semantics from a synchronous `@EventListener` running inside T1. When an error occurs before commit and the exception goes unhandled, T1 can usually roll back. With a **post-commit** error, there is no mechanism to "revert to unpaid" merely because a listener failed to send an email.

**Be careful with API responses:** a synchronous post-commit callback can cause errors to surface on the transaction-completion path depending on infrastructure and exception handling. Thus an HTTP request might throw an exception even though T1 already committed. Do not automatically instruct customers to "pay again" when the API path errors without checking database state; request retries must be idempotent.

### Do not swallow errors blindly

~~~java
@TransactionalEventListener
void on(OrderPaid event) {
    try {
        writer.enqueue(event);
    } catch (RuntimeException failure) {
        log.error("Cannot enqueue notification {}", event.eventId(), failure);
        // If the error is simply swallowed, tracking may consider the handler successful.
    }
}
~~~

If the side effect is required and the system uses the Event Publication Registry to track completion, catching and ignoring the exception can make the infrastructure treat the listener as completed, preventing proper retries. Log the error and let the exception follow the designed failure-handling path, or persist a separate durable job record and define clear completion criteria.

Not every failure should be retried indefinitely. Transient errors like database timeouts differ from permanent errors caused by bad contracts or invalid data. Categorize errors, apply backoff, set up alerts, and provide manual remediation paths.

## 11. The gap between source commit and consumer completion

AFTER_COMMIT prevents consumers from reacting to **rolled-back transactions**, but does not close the gap on its own:

~~~text
T1 commits successfully
   |
   +-- process may stop before the listener is invoked
   |
   +-- listener may fail or time out
   |
   +-- consumer may commit its effect but process
       stops before marking listener completed
~~~

If events exist only in memory, a JVM crash can leave post-commit work unrecoverable. To increase reliability, Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional event listeners, once the application configures durable storage and recovery mechanisms.

### What does the Event Publication Registry solve?

In a setup with a **durable** publication repository, the producer publishes inside T1 and the registry can record publication entries for each matching listener **within the same source transaction**. When T1 commits, both the source data and the publications exist. Listeners run after commit; upon success, publications are marked completed. Incomplete publications can be queried and resubmitted per operational policy.

~~~mermaid
sequenceDiagram
    participant O as orders / T1
    participant DB as Database
    participant R as Event Publication Registry
    participant L as loyalty / Listener

    O->>DB: Transition Order to PAID
    O->>R: publishEvent(OrderPaid)
    R->>DB: Persist listener publication in T1
    O->>DB: Commit T1
    DB-->>O: T1 succeeds
    R-->>L: Trigger post-commit listener
    L->>DB: Award points in a new transaction
    L-->>R: Processing succeeds
    R->>DB: Record publication completion
~~~

One event can have **multiple publications** corresponding to listeners, such as `loyalty` and `notifications`. One publication completing does not prove all other publications have completed.

**Conditions to verify in a real project:**

- Are the version-appropriate Spring Modulith dependencies added, including JDBC/JPA integration or another publication storage implementation?
- Does the publication repository use **durable persistence**, an appropriate schema/database, and participate in the source transaction when events are published?
- Is the listener being used among the transactional listener types tracked by the registry in that version?
- Is there a configured mechanism to find **incomplete** publications and resubmit them on restart or on an operational schedule?
- Are there retry limits, logs/metrics/alerts, and handling for permanent failures?
- Is the consumer idempotent to recover from a crash between business commit and publication completion?

Never claim "having `@TransactionalEventListener` means events are automatically persisted and retried forever." The annotation itself only specifies **the phase**. The registry/storage and operational policies are separate components you must configure.

## 12. At-least-once, idempotency, and two distinct completions

Suppose `loyalty` processes `OrderPaid(eventId = E1)`:

| Timestamp | State |
| --- | --- |
| 10:00:00 | `orders` publishes E1 in T1 |
| 10:00:01 | T1 commits, loyalty's publication exists |
| 10:00:02 | `loyalty` receives E1 |
| 10:00:03 | `loyalty` records points and commits T2 |
| 10:00:03 | JVM stops before registry records completion |
| 10:01:00 | After restart, E1 is resubmitted |
| 10:01:01 | `loyalty` detects E1 already processed, does not award again |
| 10:01:01 | Publication is marked completed per configured mechanism |

This is why **a single business effect cannot be guaranteed merely by calling a listener once**. With recovery, an event can be delivered multiple times; consumers must operate safely under **at-least-once delivery with idempotency**.

### Deduplicated points ledger

~~~sql
CREATE TABLE loyalty_awards (
    id BIGINT PRIMARY KEY,
    source_event_id VARCHAR(36) NOT NULL,
    order_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    points INTEGER NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_loyalty_awards_source_event UNIQUE (source_event_id)
);
~~~

Illustrative logic:

~~~text
on(OrderPaid E1):
    BEGIN new transaction
    attempt insert loyalty_awards(source_event_id = E1.eventId)
    if record already exists:
        finish safely, do not add points again
    if new insert succeeds:
        update reward points in the same transaction
    COMMIT
    return success to listener
~~~

**Recording idempotency and recording points must occur in the same transaction** to prevent partial success and partial failure. A unique constraint or equivalent database mechanism is needed to prevent concurrent duplicate processing; simply checking `SELECT exists` followed by `INSERT` without a unique constraint still leaves a race condition.

You must also guard against **business duplication at the producer**: if a duplicate payment webhook emits `OrderPaid(E1)` and `OrderPaid(E2)` with two different eventIds for the same `paymentId`, consumer deduplication by `eventId` alone is not enough. The producer must avoid emitting a new transition for an already-processed payment, combined with a business key at the consumer if needed.

### Email and non-database side effects

If a listener calls an email provider, a "sent" row in the database does not make the network call an atomic transaction. The provider may have accepted the email before the application crashes prior to saving the result. Choose a strategy: provider idempotency keys (if supported), durable delivery requests in `notifications`, retries with status checks, and a clearly defined tolerance for rare duplicates.

If the listener only **persists an email send request**, the "listener completed" status should only mean that request was durably stored, **not** that the user has received the email.

## 13. Testing AFTER_COMMIT with real transactions

Mocking `ApplicationEventPublisher` only proves the producer called a method. It does not prove `@TransactionalEventListener` runs in the right phase, that the source transaction truly commits, or that the consumer persists data safely. You must test with a **Spring application context that has a transaction manager**.

### Small test using TransactionTemplate

The following example uses a test event and a recorder to verify **relative ordering**. The project needs Spring Boot Test, JUnit, AssertJ, and **a configured `PlatformTransactionManager` in the context** (for example via datasource/JPA or test configuration).

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(AfterCommitPhaseTests.ProbeConfig.class)
class AfterCommitPhaseTests {

    record ProbeEvent() {}

    static class ProbeRecorder {
        private final List<String> calls = new ArrayList<>();

        void add(String value) {
            calls.add(value);
        }

        void clear() {
            calls.clear();
        }

        List<String> snapshot() {
            return List.copyOf(calls);
        }
    }

    static class ProbeListener {
        private final ProbeRecorder recorder;

        ProbeListener(ProbeRecorder recorder) {
            this.recorder = recorder;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void on(ProbeEvent event) {
            recorder.add("after-commit");
        }
    }

    @TestConfiguration
    static class ProbeConfig {

        @Bean
        ProbeRecorder recorder() {
            return new ProbeRecorder();
        }

        @Bean
        ProbeListener probeListener(ProbeRecorder recorder) {
            return new ProbeListener(recorder);
        }

        @Bean
        TransactionTemplate transactionTemplate(
                PlatformTransactionManager manager
        ) {
            return new TransactionTemplate(manager);
        }
    }

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    TransactionTemplate transactions;

    @Autowired
    ProbeRecorder recorder;

    @BeforeEach
    void resetRecorder() {
        recorder.clear();
    }

    @Test
    void listenerRunsOnlyAfterCommit() {
        transactions.executeWithoutResult(status -> {
            recorder.add("inside-tx");
            publisher.publishEvent(new ProbeEvent());
            recorder.add("after-publish");
            assertThat(recorder.snapshot())
                    .containsExactly("inside-tx", "after-publish");
        });

        assertThat(recorder.snapshot()).containsExactly(
                "inside-tx",
                "after-publish",
                "after-commit"
        );
    }

    @Test
    void listenerDoesNotRunOnRollback() {
        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent());
            status.setRollbackOnly();
        });

        assertThat(recorder.snapshot()).isEmpty();
    }
}
~~~

This is an **imperative transaction** test, assuming the listener is **not async**. It verifies the callback is invoked after commit, but **does not yet prove** that post-commit database writes have a new transaction or a durable registry.

If multiple `PlatformTransactionManager` beans exist, choose the right manager for `TransactionTemplate`. Do not wrap these tests in an outer test transaction that rolls back at the end; a nested transaction alters the actual commit point you intend to observe.

### Test matrix needed in a project

| Scenario | How to execute | Expectation |
| --- | --- | --- |
| **Published in T1, not yet committed** | Publish then assert immediately inside `TransactionTemplate` | AFTER_COMMIT has not run |
| **T1 commits successfully** | Finish transaction normally | AFTER_COMMIT is triggered |
| **T1 rolls back** | `status.setRollbackOnly()` or exception | AFTER_COMMIT does not run |
| **DB commit fails** | Trigger constraint error at commit | No post-commit effect created |
| **Published outside transaction** | Call publisher from non-transactional method | Transactional listener does not run by default |
| **fallbackExecution** | Enable then publish outside transaction | Listener runs via fallback branch; semantics must be explained |
| **AFTER_COMMIT writes DB** | Listener invokes `REQUIRES_NEW` writer through proxy | Consumer record commits independently and actually exists |
| **Self-invocation** | Call `@Transactional` from method in same bean | Diagnose missing-transaction case |
| **Post-commit listener throws error** | Simulate consumer database timeout | Source data remains committed |
| **Multiple consumers** | One listener succeeds, one listener fails | Independent completion status per publication when registry is present |
| **Restart/recovery** | Commit source then induce consumer crash/error | Publication persists and can be resubmitted if storage is configured |
| **Retry same eventId** | Redeliver E1 | Only one business effect |

Spring Modulith provides testing utilities such as `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and `ApplicationModules.verify()`. Pick the right tool to verify **published events**, **module interactions**, **dependency boundaries**, and **post-commit side effects**; do not treat a structural verification test as proof that listeners recover after a crash.

### The @Transactional trap in tests

A test wrapped by Spring Test's `@Transactional` typically rolls back automatically at the end. In that case **there is no source commit**, so `AFTER_COMMIT` will not run. If a test merely does:

~~~java
@Transactional
@Test
void publishesOrderPaid() {
    paymentService.recordVerifiedPayment(...);
    // Do not expect AFTER_COMMIT to run at the end if the test rolls back.
}
~~~

then failing to observe the listener may stem from **how the test is structured**, not production code. Use a transaction manager/template to create real commits or configure the test intentionally.

### The async trap in tests

With asynchronous `@ApplicationModuleListener`, **do not assert immediately after the producer method** assuming the consumer is finished. Wait on an **observable business condition with a timeout** (such as the ledger entry appearing), instead of a fixed `Thread.sleep`.

## 14. Observing AFTER_COMMIT in production

A well-operated system must distinguish **source committed**, **listener triggered**, **consumer created side effect**, and **publication completed**. A log line saying "Event received" only proves the listener started, not the final outcome.

| Field/signal | Meaning |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `paymentId` | Trace the emission and source transaction |
| `occurredAt` | When the producer created the event per contract |
| `sourceCommitOutcome` | Whether source commit succeeded or rolled back |
| `listenerName`, `listenerPhase=AFTER_COMMIT` | Which consumer is executing in which phase |
| `receivedAt`, `processedAt`, `attempt` | Distinguish receipt time from completion and retries |
| `consumerTransactionOutcome` | Whether consumer's T2 committed |
| `publicationPending`, `publicationAge` | Unfinished work and backlog age |
| `exceptionCategory`, `retryCount` | Classify transient vs non-recoverable errors |
| `duplicateSuppressed` | Number of times consumer skipped an already-processed event |

Do not use `occurredAt` to claim a publication has completed. Latency `processedAt - occurredAt` is a useful metric when clocks are sufficiently synchronized, though clock skew and the gap between event creation and commit must be noted.

### Incident handling workflow

Suppose a customer reports they paid but have not received loyalty points:

1. Look up `orders` by `paymentId` and confirm the source **committed** the `PAID` status.
2. Retrieve the `eventId` generated in the transition and identify the listener in `loyalty`.
3. Inspect the listener's publication in the registry **if the registry is configured**; determine whether it is pending or completed.
4. Reconcile against loyalty's ledger, because the consumer may have committed the points before publication completion was recorded.
5. Classify the error, fix the root cause, then resubmit **in a controlled manner**; idempotency must block duplicate point awards.
6. Verify publication completion status and ledger state after recovery.

**Never manually flip a publication status to "completed" just to clear alerts** without verifying the business effect. Do not log personal data or sensitive payment details beyond investigation needs; track using appropriate identifiers and access controls.

## 15. Common misconceptions

**Misconception 1 — `publishEvent` runs after commit.** No. The producer usually publishes the event **inside T1**. The AFTER_COMMIT listener is what waits for a successful commit before starting.

**Misconception 2 — AFTER_COMMIT means async.** No. Pure Spring `@TransactionalEventListener` is **not async** by default. `@ApplicationModuleListener` is the Modulith convenience that includes async and a separate transaction.

**Misconception 3 — AFTER_COMMIT automatically opens a new transaction.** No. The callback may still see T1's resources even though T1 already committed. To write new data safely, use `REQUIRES_NEW` via a proper Spring proxy.

**Misconception 4 — AFTER_COMMIT never fails.** False. Consumers can still encounter database errors, timeouts, logic bugs, or JVM shutdowns. Post-commit failures do not automatically roll back the source.

**Misconception 5 — Source committed means all listeners are done.** False. Each consumer has its own transaction and completion state.

**Misconception 6 — The registry exists automatically just by adding the annotation.** False. Persistence/integration and mechanisms to locate and reprocess incomplete publications must be configured.

**Misconception 7 — Having a registry means exactly-once.** No. An event can be resubmitted after a crash before completion is marked. Consumers need idempotency.

**Misconception 8 — When published outside a transaction, the AFTER_COMMIT callback still runs afterward.** Not by default. If `fallbackExecution` is enabled, the listener can run **without a source commit**; that carries different semantics that must be explicitly designed.

**Misconception 9 — `@Transactional` applies to every call.** No. Self-invocation under standard proxying can bypass the transaction interceptor.

**Misconception 10 — Retrying payment HTTP requests is safe when a post-commit callback errors.** Not automatically. The source may already have committed despite the API path returning an error; reconcile state and guard against duplicate payments.

**Misconception 11 — An event having `occurredAt` gives the exact commit timestamp.** No. That timestamp is a producer-defined milestone that may precede commit; it cannot replace commit/processed times.

**Misconception 12 — Transactions across all modules in the same JVM form one global transaction.** No. Transaction boundaries depend on managers, resources, threads, and propagation. AFTER_COMMIT does not create a distributed transaction across email or brokers.

## 16. Hands-on exercise: order commit and post-commit points award

### Scenario

A ticketing application has three modules:

- `payments`: verifies payment and publishes `PaymentCompleted`.
- `tickets`: issues tickets once payment commits.
- `notifications`: creates an email send request once payment commits; actual sending is handled separately.

Requirements: if the source transaction rolls back, **issue no tickets and send no email**; if one consumer fails after commit, the payment stays intact; the system can detect incomplete publications and recover without issuing duplicate tickets.

### Implementation steps

1. **Define the contract:** create `PaymentCompleted(eventId, paymentId, reservationId, occurredAt)` in `payments`'s public API. Document that the event is emitted only after a valid payment transition is confirmed.
2. **Create the producer:** write a `@Transactional` service, transition payment status, and publish the event **inside T1**. Guard against duplicate webhooks by `paymentId` or a business key.
3. **Create a pure Spring AFTER_COMMIT listener:** in `notifications`, use `@TransactionalEventListener(AFTER_COMMIT)` calling a `REQUIRES_NEW` writer service to store the send request.
4. **Create a Spring Modulith listener:** in `tickets`, use `@ApplicationModuleListener` to issue tickets asynchronously in its own transaction.
5. **Prove rollback:** intentionally throw an exception before T1 commits; verify no tickets or notification requests are created by post-commit listeners.
6. **Prove commit:** allow T1 to commit; verify the send request and ticket are persisted once consumers finish. For async listeners, wait on the business condition with a timeout.
7. **Configure Event Publication Registry:** use a durable repository suited to your version, verify publications commit alongside source data and complete per listener.
8. **Induce consumer failure:** make `tickets` throw an exception when saving a ticket after commit, and observe the incomplete publication in the registry.
9. **Recover:** fix the fault, resubmit the publication with the same `eventId`; verify deduplication constraints on `paymentId` or `eventId`.
10. **Simulate crash after business commit:** simulate the consumer having saved the ticket while completion was not yet recorded, then resubmit and verify **no second ticket is created**.
11. **Verify observability:** log `eventId`, `listenerName`, `receivedAt`, `processedAt`, T1/T2 outcomes, and incomplete publication age.

### Acceptance criteria

| Criterion | Required evidence |
| --- | --- |
| Business-accurate event | Never emit `PaymentCompleted` from an unverified request |
| Module boundaries | Consumers only import the public event contract |
| Publish inside T1 | Event is created before commit; callback waits for commit |
| Rollback | No AFTER_COMMIT reactions when T1 rolls back |
| Commit | Listener receives event only after T1 commits |
| New transaction | Writes from post-commit listener actually commit in T2 |
| Modulith async | `tickets` can finish later than the source response |
| Registry | Pending publications are recorded and resubmitted properly |
| Idempotency | Redelivering the same event does not issue duplicate tickets |
| Observability | Can trace event, listener, errors, retries, and final state |

### Self-assessment questions

**Question 1. Does `@TransactionalEventListener` require specifying `phase = AFTER_COMMIT` to run post-commit?**

No. `AFTER_COMMIT` is the annotation's default phase. Specifying it explicitly aids readability when multiple listeners use different phases.

**Question 2. Why shouldn't you write to the database directly inside an AFTER_COMMIT listener without considering propagation?**

Because the source transaction has already committed, yet resources may still be bound to the thread. If a write joins the old resource, there is no new commit for that data. Use a new `REQUIRES_NEW` transaction through a Spring proxy for work that needs independent persistence.

**Question 3. If `notifications` throws an exception after commit, does the payment get rolled back?**

An already-succeeded source transaction cannot be rolled back retroactively just because a post-commit listener failed. You need separate tracking and retry mechanisms for the side effect.

**Question 4. If the publisher runs without a transaction, how does AFTER_COMMIT behave?**

By default, the listener is not invoked. `fallbackExecution = true` allows execution in the no-transaction case, but it no longer guarantees a source commit as a precondition.

**Question 5. Does delivering the same `OrderPaid(E1)` twice violate the registry's design?**

No. A publication can be resubmitted when the consumer finished its work before completion was persisted. Idempotency ensures the business effect is not duplicated.

**Question 6. Why isn't AFTER_COMMIT necessarily faster than `@EventListener`?**

Because pure Spring AFTER_COMMIT can execute **synchronously on the commit thread**. A slow reaction still delays the API path; choose an appropriate async mechanism if you want to isolate latency.

## 17. Project adoption checklist

- [ ] Events describe a business fact confirmed by the producer, not a pending command.
- [ ] Producer publishes inside a Spring transaction **that is actually active**, not a decorative annotation.
- [ ] Understand `AFTER_COMMIT` means **listener runs after source commit**, not that the event is created after commit.
- [ ] Know `AFTER_COMMIT` is the default phase of `@TransactionalEventListener`.
- [ ] Do not confuse AFTER_COMMIT with async or a new transaction.
- [ ] For post-commit database writes, use a `REQUIRES_NEW` writer through a proper bean proxy.
- [ ] Do not create side effects for rolled-back source transactions.
- [ ] Do not blindly retry payments when HTTP errors stem from a post-commit listener.
- [ ] Do not enable `fallbackExecution` without understanding non-transactional publish paths.
- [ ] Do not pass producer JPA entities/lazy objects in post-commit event contracts.
- [ ] Expose event contracts via module APIs and verify module boundaries.
- [ ] When crash recovery is needed, configure a durable publication repository and resubmission policy.
- [ ] Consumers have idempotency with unique constraints/transactions.
- [ ] Distinguish in-JVM post-commit handling from integration events over external brokers.
- [ ] Test real commits, rollbacks, listener failures, self-invocation, retries, and missing-completion cases.
- [ ] Observe each publication and consumer using eventId, listener, status, age, and errors.
- [ ] Do not treat authoring/checking off this lesson as a substitute for dedicated QA and project-version testing.

## Takeaways

**The `AFTER_COMMIT` phase** of `@TransactionalEventListener` guarantees a callback is triggered only after **the associated transaction has committed successfully**. The producer still publishes the event **inside the source transaction**, and the listener can run synchronously on the transaction-completion path. When new data needs to be written, an appropriate separate transaction is required; when asynchronous cross-module processing is needed, `@ApplicationModuleListener` is Spring Modulith's convenient option.

However, **AFTER_COMMIT does not by itself guarantee durable delivery or exactly-once side effects**. If a consumer fails or the process crashes, recovery requires the Event Publication Registry with configured storage and retry/resubmit policies, alongside consumer idempotency. Combining public contracts, module boundaries, commit/rollback tests, and per-event/per-listener observability builds reliable application communication while keeping business ownership clear.
