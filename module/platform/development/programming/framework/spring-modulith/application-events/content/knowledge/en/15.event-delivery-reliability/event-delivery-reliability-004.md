# Lost Events in Spring Modulith: Identifying Drop Points and Designing Reliable Event Delivery

## 1. What Is the "Lost Event" Problem?

In Spring Modulith, a module can publish an **application event** so other modules can react without calling each other’s services directly. For example, the `orders` module creates an order and publishes `OrderPlaced`, then `notifications` sends a confirmation email, `loyalty` adds points, and `analytics` updates statistics.

The critical reliability question is:

**If the order has committed, yet a listener never receives or finishes processing `OrderPlaced`, does the system know and can it recover?**

That is the central scenario of the **Lost Events** lesson in the **Event Delivery Reliability** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`.

~~~mermaid
flowchart LR
    O["orders<br/>Order committed"] --> E(("OrderPlaced"))
    E --> N["notifications<br/>Email"]
    E --> L["loyalty<br/>Points"]
    E --> A["analytics<br/>Reports"]
    E -. "If process stops / misconfigured" .-> X["Consumer incomplete"]
~~~

In practice, **lost events** can mean several distinct things that must be separated:

- **Event was never created or published**: the business state committed, but code did not invoke the publisher, or that code path was skipped.
- **Event existed only in memory and vanished**: the process stopped before the consumer could receive or process it, with no durable record for recovery.
- **Event was published, but the listener was not triggered**: missing bean, wrong event type, wrong transaction phase, or publisher had no transaction.
- **Listener was triggered, but processing failed**: the event was not truly lost, yet the business task remains incomplete.
- **Task completed, but completion marker was not recorded**: the event may be reprocessed, causing **duplicate side effects** rather than a lost event.
- **Publication exists, but cannot be replayed**: schema changed, consumer was removed, serializer failed, or the recovery process is not running.

A sound system distinguishes these states instead of assuming “`publishEvent` ran, so everything is safe”.

### Learning Objectives

After this lesson, you will be able to:

1. Point out the **failure windows** between business persistence, publish, commit, delivery, and completion.
2. Distinguish in-memory events from **durably stored publications**.
3. Understand the role and limits of `@TransactionalEventListener`, `@ApplicationModuleListener`, and the **Event Publication Registry**.
4. Design retries/recovery without causing duplicate processing.
5. Test rollback, listener failure, process termination, and schema change scenarios.
6. Build metrics and an investigation workflow for unprocessed events.

## 2. Never Equate Checkpoints in the Event Delivery Lifecycle

A typical lifecycle has multiple independent milestones:

~~~mermaid
flowchart TD
    A["Order creation business logic"] --> B["Create OrderPlaced"]
    B --> C["publishEvent"]
    C --> D{"orders transaction"}
    D -->|"Rollback"| R["No committed order"]
    D -->|"Commit"| E["Order established"]
    E --> F["After-commit listener triggered"]
    F --> G["Execute consumer task"]
    G --> H["Record publication completion if registry present"]
~~~

This diagram shows an **after-commit listener flow**, not mandatory behavior for all Spring listeners. A standard synchronous `@EventListener` can execute right inside the `publishEvent` call, before commit.

| Milestone | What has happened | What cannot be inferred yet |
| --- | --- | --- |
| Create `new OrderPlaced(...)` | Java object exists. | Event has been published or durably saved. |
| Call `publishEvent(event)` | Spring infrastructure received publish request. | All consumers succeeded; DB committed. |
| Order-creation transaction commits | Order data is established. | Email was sent or points were added. |
| Listener starts | One consumer received the work. | Side effect completed. |
| Listener finishes | Handler method returned cleanly. | An external system definitely received exactly one side effect in all cases. |
| Publication marked completed | Registry recorded listener success per configured mode. | There is a distributed transaction across DB and email/broker. |

**Observe core business progress separately from individual consumer progress.** When `orders` has committed and `notifications` is still failing, the true state is “order created, notification incomplete”, not “the entire order transaction failed”.

## 3. Why Can Plain Application Events Be Lost When the Application Stops?

Spring’s `ApplicationEventPublisher` publishes events **within the application’s `ApplicationContext`**. Calling publish by itself does not write to a message broker, outbox table, or durable log file.

Example without publication persistence:

~~~java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(Order.create(command));
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            clock.instant()
    ));
    return order.getId();
}
~~~

Suppose the listener is asynchronous and runs only after commit:

~~~text
T0 — Create and save order in transaction.
T1 — publishEvent(OrderPlaced) in application memory.
T2 — orders transaction COMMITS.
T3 — Process stops abruptly.
T4 — Listener scheduled for after-commit has not finished.
T5 — Application restarts.
~~~

Without durable data or a proper recovery mechanism, the new process **has no reason to know the old event needs to be redelivered**.

This is a **post-processing task loss window**. It does not mean using `@EventListener` or `@ApplicationModuleListener` always loses events; it means **you must not infer durability guarantees from annotations or Java objects**.

A synchronous event has its own weakness: a listener that sends emails or writes to external systems **before commit** can cause side effects even if the order transaction rolls back later. Solutions must consider **both commit timing and publication durability**.

## 4. Failure Window Map to Evaluate

Assume the core operation is creating an order, and the consumer sends notifications.

| Failure timing | Possible state | Core risk | Measures to consider |
| --- | --- | --- | --- |
| Before saving order | No order, no event. | Normal business failure. | Command error handling. |
| Event object created but not published | Event exists only as JVM data. | No record to deliver after restart. | Publish on the right business path and transaction. |
| Data saved but code skips publishing | Order can commit without emitting event. | **Logic-induced event loss**; registry cannot recover an unemitted event. | Publisher tests and business reconciliation. |
| Published before commit, T1 rolls back | A synchronous `@EventListener` may have run. | “Ghost” side effects for non-existent order. | After-commit listener for post-commit tasks. |
| T1 commits, before async listener finishes | Order exists; side task incomplete. | Task lost if event is only in memory. | Registry with suitable persistence or transactional outbox. |
| While consumer calls downstream | Success or failure may be unknown. | **Uncertain outcome**; retry can cause duplicates. | Timeouts, reconciliation, idempotency keys. |
| Side effect succeeded, completion not recorded | Incomplete publication may remain. | Replay produces duplicate side effects. | Consumer idempotency. |
| Publication exists, no compatible listener remains | Work exists but cannot be processed. | Persistent backlog. | Schema/listener compatibility and recovery policies. |
| Registry data lost or failed to save | No delivery evidence remains. | Loss of recoverability. | Proper persistence/transaction/backup design. |

Not every fault can be solved by a single option. Notably, **event loss risk** and **duplicate processing risk** often go hand in hand. To reduce lost events, a system may allow replays; therefore consumers must tolerate duplicate deliveries.

## 5. Distinguishing Three Listener Groups and Their Impact on Lost Events

| Mechanism | When does it run? | Reliability traits to note |
| --- | --- | --- |
| `@EventListener` | Usually synchronous upon publish with default multicaster. | May run before commit; errors can propagate to publisher. Does not create durability. |
| `@TransactionalEventListener` | Follows transaction phase, `AFTER_COMMIT` by default. | Avoids post-commit work when T1 rolls back, yet **does not durably persist events on its own**. |
| `@ApplicationModuleListener` | Spring Modulith after-commit, asynchronous, dedicated transaction. | Fits inter-module post-processing; still requires persistence/recovery and idempotency as needed. |

A Spring Framework example:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ConfirmationAfterCommit {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // React after the order creation transaction commits.
    }
}
~~~

### Trap: Publishing Outside a Transaction

By default, `@TransactionalEventListener` is not triggered if **there is no active transaction** at publish time. Depending on requirements, Spring offers `fallbackExecution = true`, though you must understand it alters the “wait for commit” semantics.

~~~java
// If the publisher actually runs outside a transaction, the default
// @TransactionalEventListener will not be invoked.
publisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(), orderId, Instant.now()
));
~~~

Thus, before concluding “the event was lost”, check **whether a transaction was actually open**. `@Transactional` on a method invoked internally within the same object may bypass the Spring AOP proxy, often behaving differently than expected.

## 6. Designing Event Contracts for Tracking and Redelivery

An order-creation event can use an immutable Java record:

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal payableTotal,
        String currencyCode,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(payableTotal, "payableTotal");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (payableTotal.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
    }
}
~~~

**Significance of fields for reliability:**

- `eventId` identifies **a single event occurrence**; when replaying **the same event**, keep the ID unchanged.
- `orderId` identifies the business entity; one order can generate multiple event types.
- `customerId` links consumers to the customer if needed and permitted.
- `payableTotal` and `currencyCode` snapshot finalized amounts for point calculations, avoiding reads of mutable historical tables.
- `occurredAt` is the business timestamp, **never replaced with retry time**.

There is no rule that every Spring application event must have these exact fields. They are chosen to support business logic, logging, and idempotency.

**Do not pass live JPA entities or Spring beans** inside events: events may be handled after commit, on another thread, or persisted/restored, where lazy proxies, mutable references, or unserializable fields can fail.

### Schema Compatibility Is Also a Lost-Event Defense

If the registry persists an older `OrderPlaced` version and the application renames the package/class or makes incompatible schema changes, outstanding publications may become unreadable. Test actual serializers and establish a transition/versioning policy before deploying breaking changes.

## 7. The Publisher Must Emit Within the Right Business Boundary

An application service in `orders`:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.create(command);
        Order saved = orders.save(order);

        var event = new OrderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getCustomerId(),
                saved.getPayableTotal(),
                saved.getCurrencyCode(),
                clock.instant()
        );

        events.publishEvent(event);
        return saved.getId();
    }
}
~~~

`OrderRepository`, `Order`, and `PlaceOrderCommand` are domain types to define in a real project. Ensure `Clock` is configured and `saved.getId()` is available when constructing the event.

Key takeaways:

1. **Only publish `OrderPlaced` when order creation satisfies business rules.**
2. Snapshot finalized values rather than putting mutable entities in the payload.
3. Publish inside transaction T1, before T1 commits, so transactional listeners and the registry can associate the publication with the transaction as configured.
4. Keep `OrderService` unaware of `NotificationService` or `LoyaltyService`.
5. Choose after-commit listeners for actions only valid once the order is committed.

**Important note:** publishing inside a transaction is a **necessary design condition**, yet **insufficient** to guarantee durability. Verify that the Event Publication Registry/persistence is enabled and publication writes share a compatible transaction with the business data.

## 8. Why Can “Manual Publish After Commit” Create a Gap?

An easy-to-imagine implementation is:

~~~text
Step A: save order + COMMIT
Step B: publish OrderPlaced
~~~

If the process stops **between A and B**, the order is committed while the event was never published. Listeners cannot recover something never recorded.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as OrderService
    participant DB as Database
    participant E as Event Publisher

    O->>DB: Save order
    O->>DB: COMMIT
    Note over O,E: Crash window
    O-xE: OrderPlaced not yet published
~~~

When the system needs durable publication guarantees, one option is to **persist the delivery record in the same transaction as the business change**, then dispatch after commit.

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners when configured properly. The **transactional outbox** pattern also solves writing business data and outgoing messages in the same transaction. Implementation details differ, but the shared principle is avoiding **non-atomic dual writes**: committing business data in one place and hoping a second write/emit always succeeds.

Do not misinterpret the in-transaction publisher example above as meaning events are lost *simply because* a listener runs after commit; what matters is **whether the publication is durably stored with the same commit boundary**.

## 9. How Does the Event Publication Registry Reduce Task-Loss Risk?

Spring Modulith provides the **Event Publication Registry** to track event delivery to **transactional event listeners**. With proper persistence integration, the registry records **incomplete** publications and marks them completed when listeners succeed.

Logically, one event delivered to multiple listeners maintains individual states:

~~~text
OrderPlaced(E-100), order COMMITTED
├── publication for notifications : INCOMPLETE
├── publication for loyalty       : COMPLETED
└── publication for analytics     : COMPLETED
~~~

If `notifications` fails or the app stops mid-processing, the incomplete state enables the app to **detect and recover work** when a recovery/republication mechanism is active.

~~~mermaid
flowchart TD
    A["orders creates OrderPlaced in T1"] --> B["Record publications for transactional listeners<br/>when registry/persistence is configured"]
    B --> C{"T1 commits?"}
    C -->|"No"| R["Roll back business state and records<br/>in the same transaction"]
    C -->|"Yes"| D["Listeners run after commit"]
    D --> E{"Processing succeeded?"}
    E -->|"Yes"| F["Mark publication completed"]
    E -->|"No"| G["Publication incomplete"]
    G --> H["Controlled recovery/republication"]
    H --> D
~~~

This is a **conceptual diagram**, not a mandatory description of internal callbacks across every Spring Modulith version.

### Conditions to Form a Real Guarantee

- Have a **persistence backend** for publications, not transient in-memory storage.
- Business data writes and publication writes must have a **proper transactional relationship** if you require zero gap between them.
- Only listeners matching mechanisms tracked by the registry benefit from publication tracking; do not assume every `@EventListener` gets a record.
- Have a configured and operational **recovery/republication** mechanism.
- Make consumers **idempotent** to handle replays or redeliveries.
- Have **monitoring** to spot stuck publications or recovery failures.

Using the same database and compatible transaction manager lets publication storage share a consistent commit boundary with business data. If publication storage and business data live in two different datasources, **never assume they commit atomically**.

### What Can the Registry NOT Do?

The registry cannot fix a publisher bug that **never published** an event. It is not a message broker, does not place email side effects inside the database transaction, and does not guarantee exactly-once. If an event was persisted under a schema that fails deserialization after an upgrade, registry records may remain yet still require compatibility handling to recover.

## 10. A Listener Can Receive an Event and the Task Can Still Be Lost

Example from the `notifications` module:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SendConfirmationOnOrderPlaced {

    private final ConfirmationService confirmations;

    SendConfirmationOnOrderPlaced(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.sendConfirmation(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`ConfirmationService` and `sendConfirmation` are illustrative APIs the application must implement.

Spring Modulith’s `@ApplicationModuleListener` is designed for **after-commit, asynchronous, separate-transaction processing**. It decouples timing and failures between `orders` and `notifications`, yet **does not automatically make the entire email-sending workflow an atomic transaction**.

If `sendConfirmation` throws an exception, the listener having started does not mean it finished. If the listener swallows the exception and returns normally, the infrastructure can treat it as succeeded even though no email was actually sent.

~~~java
// Anti-pattern: hiding errors prevents proper retries.
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.sendConfirmation(
                event.eventId(), event.orderId(), event.customerId()
        );
    } catch (RuntimeException ex) {
        logger.error("Email failed", ex);
        // Method returns as if processing finished cleanly.
    }
}
~~~

**Principle:** do not swallow errors and let publications be marked completed if the task is mandatory. Define a clear policy: which errors are retried, which require operator intervention, and when skipping is business-approved.

### External Side Effects Beyond the Database

If an email provider accepts a request but times out before returning a response, the application **cannot know for sure** whether the email was sent. Retrying may send a second email; not retrying may lose the first. You need reconciliation or downstream idempotency keys where supported.

## 11. Lost Events vs. Duplicate Event Delivery

Two failure categories must be handled together:

| Situation | Consequence | Required design |
| --- | --- | --- |
| No publication persisted, app stops before handling | Consumer may never receive the work. | Durable publication and recovery. |
| Incomplete publication replayed after side effect ran | Consumer may perform the task twice. | Idempotency and reconciliation. |

With an outstanding publication:

~~~text
1. OrderPlaced(eventId=E-100) is recorded.
2. Notifications sends email successfully.
3. Process stops before recording completion.
4. Application recovers publication E-100.
5. Notifications receives the same E-100 again.
~~~

If `E-100` is the same event, **do not assign a new `eventId`** just because this is the second delivery.

**At-least-once** (potentially processing more than once) is typically an achievable operational target when durable persistence and retries are properly set up. It is a **configuration-dependent design goal**, not a default guarantee for every Spring Modulith app. And at-least-once delivery **does not equal exactly-once side effects**.

A consumer must be designed so replaying the same `eventId` does not alter business outcomes more than once.

## 12. Database Idempotency: Never Award Points Twice

Suppose `loyalty` awards points on `OrderPlaced`. You can use a ledger table with a unique key:

~~~sql
CREATE TABLE loyalty_awards (
    event_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    awarded_points BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

A handling pattern:

~~~java
@Transactional
public void awardOnce(OrderPlaced event) {
    // Assumed API: insertIfAbsent performs atomic check/insert.
    boolean firstTime = awards.insertIfAbsent(
            event.eventId(),
            event.orderId(),
            event.customerId()
    );

    if (!firstTime) {
        return; // This event was already applied earlier.
    }

    balances.addPointsAtomically(
            event.customerId(),
            calculatePoints(event)
    );
}
~~~

`awards.insertIfAbsent`, `balances.addPointsAtomically`, and `calculatePoints` are project-implemented pseudo-APIs. Key rules to preserve:

- Writing the ledger row and updating the balance must share **the same transaction** if using the same database/transaction manager.
- Unique constraint / insert-if-absent must be **atomic**; do not run separate `exists` then `insert` calls.
- If the database throws a duplicate-key exception marking the transaction rollback-only, handle it appropriately rather than catching and continuing in an invalidated transaction.
- The `event_id` key prevents reprocessing the same event; one `orderId` may validly appear across different event types.

When multiple consumers share one deduplication store, use a **`(consumerName, eventId)`** key; otherwise `notifications` marking an event processed could cause `loyalty` to skip mistakenly. Alternatively, let each module own an independent ledger.

### Idempotency Alone Does Not Make Email Exactly-Once

Database updates and network email calls are not covered by a single local DB transaction. Marking “sent” **before** calling the email provider risks skipping retries if the call fails. Marking **after** a successful send risks double-sending if a crash happens in between.

Solutions depending on your system:

1. Use an **idempotency key** if supported by the downstream API.
2. Separate the send request from dispatch using a stateful **delivery workflow** with reconciliation and controlled retries.
3. Accept at-least-once and design UX/reconciliation to handle rare duplicate notifications.
4. For financially valuable or high-risk actions, use formal reconciliation instead of guessing “timeout means not executed”.

## 13. Recovering Incomplete Publications

The goal of **recovery/republication** is to process remaining work after process crashes, downstream outages, or new deployments.

An operational procedure should answer:

- **Data source:** where is the list of incomplete publications stored?
- **Reprocessing criteria:** which publications should be retried, and which must wait for data fixes?
- **Timing:** at startup, scheduled, manual, or another trigger?
- **Rate:** backoff, jitter, max attempts, and downstream load limits?
- **Ownership:** which listener handles the publication, and does it still exist and stay compatible?
- **Stopping futile loops:** what defines a permanent error, poison event, or invalid payload?
- **Reconciliation:** after recovery, is the consumer’s business state accurate?

~~~mermaid
flowchart TD
    A["Incomplete publication"] --> B{"Consumer and schema still compatible?"}
    B -->|"No"| M["Isolate; fix mapping/contract or handle manually"]
    B -->|"Yes"| C{"Retryable error?"}
    C -->|"No"| Q["Quarantine and investigate root cause"]
    C -->|"Yes"| D["Schedule bounded retry"]
    D --> E["Consumer checks idempotency"]
    E --> F{"Processing succeeded?"}
    F -->|"Yes"| G["Record completion"]
    F -->|"No"| H{"Retry budget left?"}
    H -->|"Yes"| D
    H -->|"No"| Q
~~~

This is a **recommended recovery workflow**, not the default retry policy across all Spring Modulith versions.

**Important:** knowing a publication exists does not mean the framework automatically retries on your exact desired schedule. Startup self-recovery, replay APIs, schedulers, completion modes, and backend support vary by version and configuration; verify actual mechanisms and test with simulated failures.

### Retries Must Be Bounded

A listener failing on bad data must not retry infinitely every few milliseconds. Unbounded retries can overwhelm executors, databases, and downstream APIs. Classify transient errors (timeouts, dropped connections) separately from fixable bugs (missing schema, invalid IDs, conflicting business rules).

Set alerts for overdue or retry-exhausted publications, and design a controlled manual handling path.

## 14. “Lost Events” Because the Listener Was Never Registered

An unprocessed publication is not always caused by a crash.

Example:

~~~java
// Class not managed by Spring -> annotations are not auto-registered.
class EmailHandler {
    @TransactionalEventListener
    void on(OrderPlaced event) {
        // ...
    }
}
~~~

If `EmailHandler` is not instantiated as a bean inside the `ApplicationContext`, its listener method is never registered.

Other configuration mistakes:

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| No listener receives the event. | Component scan missed the package, missing `@Component`/`@Bean`. | Verify Spring context and bean registration. |
| `@EventListener` receives it, transactional listener does not. | Publisher emitted outside a transaction. | Check transaction manager, AOP proxy, and self-invocation. |
| Only some events are missed. | Parameter type or `condition` mismatch. | Compare actual event class with handler signature. |
| Order committed, no publication exists. | Publisher missed `publishEvent` on this branch; registry misconfigured. | Inspect code path, tests, and registry config. |
| Publications stuck after deploy. | Event name/class/schema or listener identity changed. | Test deserialization and listener mapping against old data. |
| Async tasks rejected or failing. | Executor overloaded, app shutting down, untracked exceptions. | Check executor, logs, metrics, and registry. |
| Publication completed, no email observed. | Listener swallowed error or side effect hidden. | Check completion rules, delivery logs, and provider. |

Registering a listener today also **does not retroactively deliver events from yesterday**. Application event fan-out is not a durable topic with historical replay for new subscribers by default.

## 15. Code Changes: Event Not Lost, Yet Unreadable

An outstanding event may be stored while the app runs version V1. After deploying V2, the event record changed:

~~~java
// Initial version:
public record OrderPlaced(UUID eventId, UUID orderId) {}

// New version:
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String currencyCode,
        BigDecimal payableTotal
) {}
~~~

Java records change their canonical constructor. Persistence/serializers may not know values for new fields when old publications lack them. Even renaming a class or package can affect stored type identifiers.

To avoid “losing the ability to process old events”:

1. Inspect outstanding publications before deploying breaking changes.
2. Create payload fixtures serialized with your real serializer/backend.
3. Test whether V2 can read and recover V1 fixtures.
4. Consider parallel V1/V2 contracts, migrations, or managed adapters.
5. Never alter field semantics while keeping the same name, causing silent misprocessing.
6. Manage listener bean/method renames when incomplete publications exist.

Even adding an optional field is **not automatically backward-compatible**, especially with Java records and varying serializers. Prove it with tests.

## 16. How Do Event Publication Registry and Transactional Outbox Differ?

Both serve the goal of avoiding lost work after business changes commit, yet target different deployment needs.

| Criterion | Event Publication Registry (Spring Modulith) | Transactional Outbox |
| --- | --- | --- |
| Primary goal | Track application event publications to transactional listeners. | Durably record data to send outside the business transaction. |
| Tracked unit | Publication tied to a listener inside Modulith’s mechanism. | App-defined message/outbox record consumed by a dispatcher. |
| Common consumers | Modules/listeners inside the application. | Dispatchers, brokers, external services, or designated consumers. |
| Reliability condition | Persistence backend and transactions properly configured. | Business row and outbox row committed in the same transaction. |
| Recovery | Modulith recovery/republication mechanisms. | Dispatcher scans/polls/CDCs outbox and retries. |
| Remaining risks | Duplicate listener side effects; config, schema, listener identity. | Duplicate dispatcher sends; broker/consumer needs idempotency. |

Example custom outbox:

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES (:orderId, 'CREATED');

INSERT INTO outbox_events(
    event_id, event_type, payload, created_at
) VALUES (
    :eventId, 'OrderPlaced', :serializedPayload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

After commit, a dedicated dispatcher reads the outbox and forwards messages over the chosen transport. If the dispatcher stops after sending but before marking the record done, it may resend the same event: **outbox consumers also need idempotency**.

**Do not treat these two as mandatory to use together.** Choose based on in-process vs. out-of-process boundaries, data needing protection, available backends, and operational capability. If using both, clearly document how they relate to avoid emitting everything twice.

## 17. Multiple Databases, Replicas, and Real-World Durability Issues

Suppose `orders` saves to database A while publications are written to database B without a distributed transaction:

~~~text
Database A: orders COMMIT succeeds
Database B: publication write fails
=> Order exists, yet no publication may exist.
~~~

Putting `@Transactional` on an application service alone does not provide **atomicity across two data sources**. If high reliability is required, verify which transaction manager governs which write and apply an appropriate design pattern.

Other operational pitfalls:

- **Read replica lag:** listener runs after commit but reads from a replica that hasn’t caught up yet. This isn’t necessarily a lost event; the consumer might report “order not found” due to replication lag.
- **Purge/retention:** deleting incomplete publications before completion destroys recoverability.
- **Backup/restore:** restoring a database to an earlier point can desynchronize business data and publication states.
- **Storage outage:** an unavailable registry backend can prevent saving publications; inspect transaction behavior and error policies.
- **Schema migration:** migrations dropping publication tables, columns, or rows strip recovery of its inputs.
- **Test vs. production mismatch:** testing with an in-memory registry while production needs durable delivery creates a verification gap.

No single isolation level guarantees all of the above. Reliability emerges from **transaction design, persistence, event delivery, and operations**.

## 18. Testing: Inject Failures at the Exact Failure Windows

Unit tests checking `publisher.publishEvent(event)` are necessary, but insufficient to prove application events **are not lost when the app stops**.

### 18.1. Test That the Publisher Actually Emits the Event

Spring Modulith offers `@ApplicationModuleTest` and `PublishedEvents` to observe published events inside module tests:

~~~java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.orders.internal.OrderService;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventTest {

    @Autowired
    OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents published) {
        // Project-defined fixture.
        var command = TestOrders.validPlaceOrder();
        UUID orderId = orders.placeOrder(command);

        assertThat(published.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

This illustrative test requires the `TestOrders` fixture and Spring Modulith test dependencies configured. It only verifies **the event was published**; it does not prove consumers completed or the registry stored it durably.

### 18.2. Test Rollbacks

Create an order inside a transaction and intentionally throw an exception after publish to force rollback. Verify:

- The order is not committed.
- The `@ApplicationModuleListener` causes no side effects.
- The transaction-bound publication, if durably stored in the same transaction, leaves no falsely committed trace.

Note that `@Transactional` tests may auto-roll back at test end; waiting on an after-commit listener when the transaction never commits will not test listener failure paths properly.

### 18.3. Test Consumer Failures

Make `notifications` throw an exception before finishing. Verify:

- The committed order still exists.
- Other consumers can complete independently.
- Registry/persistence records `notifications`’s publication as incomplete per actual behavior.
- Alerts and the chosen recovery mechanism engage.

Do not swallow exceptions in tests causing listeners to “falsely succeed”.

### 18.4. Test Process Termination After Commit

This is a key durability test. Suggested procedure:

1. Start the app with a durable registry backend and real database.
2. Arrange a condition blocking the listener before completion.
3. Create an order and verify the publisher transaction commits.
4. Stop the process while the publication remains outstanding.
5. Restart the app pointing to **the same durable data**.
6. Trigger recovery per the configured mechanism.
7. Verify the target consumer finishes without duplicate sends/points.

Perform this in a controlled test environment; never kill production processes just to “test”. Use deliberate synchronization barriers or test hooks rather than arbitrary sleep intervals.

### 18.5. Test Duplicate Handling After Side Effects

Let the listener perform its side effect, then simulate a failure before completion is recorded. After recovery:

- `eventId` remains the original ID.
- The consumer receives the event again if the publication was incomplete.
- Idempotency keys prevent duplicate side effects.

### 18.6. Test Data and Listeners Across Upgrades

Save a V1 event fixture with the real serializer, deploy V2 logic, and verify it deserializes and routes to the proper listener. Otherwise, prepare a compatibility plan before deploying.

## 19. Observability: Is an Event Lost or Simply Delayed?

With asynchronous listeners, **not seeing an email immediately** is not enough to declare an event lost. You need telemetry keyed by `eventId` and `listenerName`.

| Signal | Question it helps answer |
| --- | --- |
| `eventId`, `orderId`, `eventType` | Which event and order are we investigating? |
| `publisherModule` | Which module emitted it? |
| `transactionOutcome` | Did the source business transaction commit or roll back? |
| `publicationStatus` per listener | Which consumer is incomplete? |
| `publishedAt`, `startedAt`, `completedAt` | Which stage is delaying the event? |
| `attempt`, `lastError` | Are there retries, transient errors, or permanent errors? |
| `incompletePublicationAge` | How old is the oldest incomplete publication? |
| `executorQueueDepth`, `rejectedTasks` | Is the async executor overloaded? |
| `downstreamDeliveryId` if any | Did the email/webhook provider accept the request? |
| `schemaVersion`, deserialization errors | Are outstanding events still readable? |

Example **application-designed** log lines:

~~~text
event=OrderPlaced eventId=E-100 orderId=O-100 stage=PUBLISHED
event=OrderPlaced eventId=E-100 listener=notifications attempt=1 status=FAILED reason=MAIL_TIMEOUT
event=OrderPlaced eventId=E-100 listener=loyalty attempt=1 status=COMPLETED
event=OrderPlaced eventId=E-100 listener=notifications attempt=2 status=COMPLETED
~~~

This is not an automatic default format generated by Spring Modulith. **A `PUBLISHED` log does not prove the transaction committed or that the publication has persistence.**

At minimum, monitor:

- Count of **incomplete** publications by event type and listener.
- Age of the oldest outstanding publication.
- Completion rate within the business’s acceptable time threshold.
- Retry/failure rates and error breakdown by category.
- Gap between committed business events needing processing and consumer tasks actually completed.

Example operational target: “99% of order confirmations complete within 5 minutes of order commit.” This is an **illustrative SLO set by the development team**, not a Spring Modulith guarantee or default.

## 20. Investigation Runbook: “Order Created, No Email Received”

When an incident arrives, do not immediately call `publishEvent` with a fresh event. Follow the evidence:

~~~mermaid
flowchart TD
    A["Order created but no email received"] --> B{"Did the order commit?"}
    B -->|"No"| C["Investigate failed transaction / request"]
    B -->|"Yes"| D{"Evidence event was published?"}
    D -->|"No"| E["Inspect publisher code path and reconcile"]
    D -->|"Yes"| F{"Outstanding publication for notifications?"}
    F -->|"Yes"| G["Check listener errors, schema, executor, and retries"]
    F -->|"No"| H{"Evidence listener completed?"}
    H -->|"Yes"| I["Reconcile with email provider / delivery status"]
    H -->|"No"| J["Check bean config, transaction, registry, retention"]
    G --> K["Recover with idempotency and monitoring"]
    J --> K
~~~

Concrete investigation steps:

1. **Verify source business state:** find the order and commit status; separate uncommitted orders from existing ones.
2. **Locate `eventId` of `OrderPlaced`:** via logs, tracing, or reconciliation tables.
3. **Check the publisher:** did the code path emit the event inside a real transaction?
4. **Check the subscriber:** is the `notifications` bean registered? Do event type, annotations, and transaction phase match?
5. **Check the registry:** is there an incomplete publication, recent error, or deserialization/consumer identity issue?
6. **Check downstream:** what did the email API return? Was a timeout an uncertain result?
7. **Decide on replay:** replay only when idempotency keys and side-effect tracking are in place.
8. **Fix root cause:** if caused by a missing publish branch, fix the publisher and add a regression test; the registry cannot recover an event never published.
9. **Reconcile post-recovery:** confirm emails/points/projections match target business state, publications complete, and no abnormal backlog remains.

## 21. Common Anti-Patterns That Lose or Corrupt Events

### 21.1. Saving Business Rows Then Publishing After Commit Without Durability

A crash between commit and publish creates an order with no event. When reliable delivery is needed, choose a publication/outbox pattern recorded in the proper transaction.

### 21.2. Treating `@Async` as a Durable Queue

`@Async` offloads work to an executor; **it does not persist jobs to durable storage**. When the process stops, tasks sitting in the in-memory queue can be lost.

### 21.3. Swallowing Listener Errors and Returning Normally

If mandatory work did not finish yet the listener returns success, the registry can falsely mark completion. Propagate errors and apply proper retry/recovery policies.

### 21.4. Retrying with a New Event Using `UUID.randomUUID()`

When redelivering **the same event**, minting a new ID prevents consumers from recognizing duplicates. Only create a new event for a genuinely new business fact.

### 21.5. Not Running Recovery Despite Persisting Publications

Stored rows do not re-execute themselves automatically. Know which recovery mechanism is enabled, when it runs, and who monitors it.

### 21.6. Purging “Old” Publications Without Checking Status

Deleting incomplete publications destroys recovery inputs. Retention policies must separate completed from incomplete records while considering personal data risks in payloads.

### 21.7. Changing Schemas/Listener Identities Without Checking Backlog

Older publications may fail deserialization or lose consumer bindings. Test backward-compatible reads and plan migrations.

### 21.8. Using Isolation Levels as a Substitute for Durability

`SERIALIZABLE` governs how database transactions interact; it does not write application events to storage or brokers. Isolation, persistence, and replay are three separate concerns.

### 21.9. Skipping Idempotency Because “Retries Only Run on Failure”

A consumer may complete its side effect and crash before recording completion. Retrying in that case is a **post-success replay**, so idempotency remains vital.

## 22. Pre-Deployment Reliability Checklist

| Question | What to confirm |
| --- | --- |
| Does the event capture the business fact at the right time? | `OrderPlaced` only arises from valid order-creation use cases. |
| Does the publisher truly run inside a transaction? | Verify Spring proxy and transaction boundaries with tests. |
| Is there a commit-before-publish gap? | When durability is required, avoid non-atomic dual writes. |
| Is the listener a Spring bean? | `@Component`/`@Bean` and proper component scanning. |
| Does the listener run in the right phase? | After commit for post-business side effects. |
| Are publications durably persisted? | Event Publication Registry/outbox backend configured and tested against a real DB. |
| Do business data and publications share a commit boundary? | Verify datasources, transaction managers, and real integration. |
| Is a recovery mechanism in place? | Know how it triggers, its limits, and how outcomes are observed. |
| Can duplicate events occur? | Consumers implement event and operation idempotency. |
| Can events still be read after deploys? | Compatibility tests for schemas/serializers against old publications. |
| Can downstream errors have ambiguous results? | Reconciliation or appropriate idempotency keys exist. |
| Are publications retained long enough? | Do not purge incomplete records before recovery. |
| Is the backlog monitored? | Incomplete count/age metrics and operational alerts. |
| Are crash/rollback/restart tested? | Integration tests backed by real persistent storage. |

## 23. Hands-On Exercise: Investigating and Recovering a Lost `OrderPlaced`

### Context

A Spring Modulith application has three modules:

- `orders` creates orders and publishes `OrderPlaced(eventId, orderId, customerId, occurredAt)`.
- `notifications` sends confirmation emails after commit.
- `loyalty` adds 20 points for qualifying orders.

Requirement: **Committed orders must never silently lose notification or point-crediting tasks**, and replaying the same event must not credit points twice or emit uncontrolled duplicate side effects.

### Implementation Steps

1. Define `OrderPlaced` as an immutable record with a stable `eventId`.
2. In `OrderService.placeOrder`, save the order and call `ApplicationEventPublisher.publishEvent` inside the transaction.
3. Register two `@ApplicationModuleListener`s in `notifications` and `loyalty`.
4. Configure the Event Publication Registry with a suitable persistence backend; verify in the database that publications are written and bound to the right consumers.
5. Test rollback after publish: the order does not commit, and after-commit listeners produce no side effects.
6. Intentionally make `notifications` fail; `loyalty` still completes, while `notifications`’s publication remains incomplete.
7. Stop/restart the test app while the publication is outstanding; execute recovery using the configured mechanism.
8. Confirm `notifications` receives the **same `eventId`**, handles idempotency, and the publication transitions to completed upon success.
9. Simulate `loyalty` crediting points without recording completion; replay and prove points are still added only once.
10. Test changing event schema or listener names between runs using a prior-version publication fixture.
11. Add metrics/logs to track `eventId`, per-listener status, and oldest incomplete publication age.
12. Reconcile committed orders against required created/completed tasks to detect events never published.

### Self-Check Questions

- Why does a successful `publishEvent` call not prove the event was durably saved?
- What distinguishes a lost event, a listener failure, and a replay causing duplicates?
- If the process stops **between business commit and publish**, can the registry recover an event never recorded?
- If an email was sent yet the app stopped before completion, what is needed before retrying?
- Why verify that the publisher and registry use compatible transactions and datasources?
- If `@TransactionalEventListener` does not receive an event, what does checking the transaction reveal?
- Should an outstanding publication that fails deserialization after deploy be treated as “safely handled”?

**Remember:** Preventing **lost events** in Spring Modulith takes more than adding an after-commit listener. You must design the full path **business logic → publish → commit → publication persistence → processing → completion → recovery**, map every failure window, and check real configuration limits. A properly persisted Event Publication Registry tracks incomplete work; idempotency enables safe replays; crash/restart testing and observability catch issues before they become silent business losses.
