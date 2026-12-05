# Transaction Atomicity and Application Events in Spring Modulith

## 1. What Problem Does Atomicity Solve?

In **SPRING_MODULITH_APPLICATION_EVENTS**, Spring Modulith modules communicate using application events to reduce coupling and preserve business boundaries. For instance, the `orders` module creates an order and publishes `OrderPlaced`; `notifications` sends an email, `reporting` updates analytics, and `inventory` performs its own work upon receiving the event.

Suppose the database persisted the order, yet the JVM stops before `notifications` receives the event. The user sees "order placed successfully" yet never receives the email. Conversely, if the email is sent **before the order commits**, a rollback can send a confirmation email for a non-existent order.

That is why you must ask **which operations atomicity covers**.

Within a database transaction, atomicity means **every change managed by that transaction commits together, or rolls back together**. However, calling `ApplicationEventPublisher.publishEvent(...)` does not automatically extend a database transaction to asynchronous listeners, email servers, or message brokers.

> **Core principle:** Never say loosely that "an event is atomic." Specify whether *business data*, *publication records*, and *consumer side effects* share the same transactional resource, when they commit, and how recovery works on failure.

## 2. Four Levels of Atomicity to Distinguish

| Level | Operations expected to stay consistent | Scope that can be guaranteed | What must NOT be inferred |
| --- | --- | --- | --- |
| **Business atomicity** | Saving the order and updating `orders`'s business tables | An appropriate database transaction | That emails or message brokers roll back together |
| **Publication atomicity** | Saving the order and **persisting the intent to deliver the event** | The same transaction as business persistence, when the registry/outbox uses the same properly configured transaction resource | That listeners already ran or external consumers received it |
| **Consumer atomicity** | Updating a projection and recording the processed `eventId` | A separate consumer transaction over its related data | That external non-DB HTTP/email calls also roll back |
| **End-to-end business consistency** | Order, inventory, payment, and email across systems reach valid states | Coordinated via state, retries, idempotency, reconciliation, and sometimes Sagas | That one annotation creates a global transaction across all systems |

For example, `orders` can ensure both the order row **and** the publication for `reporting` commit together. Yet `reporting` might still update reports seconds later or after a retry. That is **eventual consistency** with recovery, not instantaneous atomicity across the two modules.

Within the same Java application, two modules do not automatically share a transaction when handling events via post-commit listeners. **Same JVM does not mean same transaction.**

## 3. Publisher Timeline: Emitting Before or After Commit?

A simple use case:

```java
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

The publisher sits inside the emitting module's internal package, exposing only the `OrderPlaced` type in the module API:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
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
                UUID.randomUUID(),
                saved.id(),
                Instant.now(clock)
        ));
        return saved.id();
    }
}
```

`OrderRepository`, `PlaceOrderCommand`, and the object returned from `create(...)` are illustrative abstractions; a real project must implement them and provide a `Clock` bean. Never let receiving modules access internal entities/repositories merely to process an event.

**Important note:** `publishEvent(...)` is called **inside an uncommitted transaction**. What that implies depends on the listener type:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant DB as Business DB
    participant E as Spring Events
    participant S as Sync listener
    participant A as After-commit listener
    C->>O: placeOrder
    O->>DB: Begin transaction / save order
    O->>E: publishEvent(OrderPlaced)
    E->>S: @EventListener (usually synchronous)
    S-->>E: Return
    O->>DB: Commit
    DB-->>O: Commit succeeds
    E-->>A: AFTER_COMMIT callback
    Note over E,A: With async listeners, runs on another thread when eligible
```

This diagram shows **logical ordering** without asserting that async callbacks finish before the HTTP response. If the transaction rolls back, standard `AFTER_COMMIT` listeners are not invoked; synchronous `@EventListener` listeners may have already executed earlier.

## 4. Synchronous `@EventListener`: Can Join the Transaction, Yet Not Enough

Under the default synchronous event multicaster, `@EventListener` executes on the thread calling `publishEvent(...)`. A listener can access active transaction resources when managed by the same transaction manager:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InternalOrderAuditHandler {
    private final OrderAuditRepository audit;

    InternalOrderAuditHandler(OrderAuditRepository audit) {
        this.audit = audit;
    }

    @EventListener
    public void on(OrderPlaced event) {
        audit.insert(event.eventId(), event.orderId());
    }
}
```

If `audit.insert(...)` uses the publisher's **same database transaction**, the audit row and order can commit or roll back together. Yet do not treat this as an implicit guarantee:

- If the listener writes to a **different database** or opens a separate transaction, shared atomicity may not exist.
- If the multicaster is configured with an async executor, the listener generally no longer runs on the publisher's thread/transaction.
- If the listener calls email, HTTP APIs, or a message broker, those side effects do not become part of the JPA transaction.
- If the listener throws an exception that propagates back to the publisher, the transaction may be marked rollback per Spring rules; if the listener swallows the error, the publisher may still commit.

Synchronous handling fits when an operation is a **mandatory component of the same transaction** with explicit transaction coordination. However, if you need an immediate business answer to decide whether to accept the order, **calling a synchronous business API** usually expresses the dependency more clearly than an event listener.

## 5. `@TransactionalEventListener(AFTER_COMMIT)`: Timing Consistency, Not a Shared Transaction

When a side effect is valid **only after the business transaction commits**, use a transactional event listener:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ConfirmationListener {
    private final ConfirmationSender sender;

    ConfirmationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        sender.sendConfirmation(event.orderId());
    }
}
```

Meaning:

1. The listener is registered when the event is published **inside an active transaction**.
2. Only when the publisher **commits successfully** does the `AFTER_COMMIT` callback trigger.
3. If the transaction **rolls back**, the `AFTER_COMMIT` callback is not called.
4. If no transaction exists at publish time, transactional listeners do **not run** by default (unless `fallbackExecution = true` is configured).
5. `AFTER_COMMIT` is **not async by default**; the callback may execute on the current thread.
6. `AFTER_COMMIT` **does not durably persist events by default**; crashing after commit and before the callback can still lose work without a registry or outbox.

`ConfirmationSender` is an illustrative API; its send method must handle external side effects per contract. Never treat `sendConfirmation(...)` as rollbackable once the callback runs.

### 5.1. Transaction Trap When Writing to the Database Inside a Post-Commit Callback

At the moment an `AFTER_COMMIT` callback runs, the transaction **has already committed**, yet transaction resources may remain bound to the thread during cleanup. Starting a database write with default `REQUIRED` propagation can join the finished transaction's resources and receive **no new commit** for that change.

When you need to write data **in a new transaction**, use `REQUIRES_NEW` via an appropriate Spring proxy call:

```java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionWriter {
    private final OrderProjectionRepository projections;

    OrderProjectionWriter(OrderProjectionRepository projections) {
        this.projections = projections;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void store(OrderPlaced event) {
        projections.upsertByOrderId(event.orderId(), event.eventId());
    }
}
```

A synchronous post-commit listener calling the `OrderProjectionWriter` bean opens its own transaction:

```java
@Component
class OrderProjectionListener {
    private final OrderProjectionWriter writer;

    OrderProjectionListener(OrderProjectionWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        writer.store(event);
    }
}
```

`OrderProjectionRepository.upsertByOrderId(...)` is an illustrative abstraction that must be idempotent. `REQUIRES_NEW` must be applied by Spring AOP across a bean/proxy boundary; calling `this.store(...)` internally on the same instance may fail to start a new transaction under standard proxy mode.

**Conclusion:** opening a new transaction lets the consumer commit independently; it **does not** make the consumer's operation atomic with the previously committed business transaction.

## 6. `@ApplicationModuleListener` and the Receiving Module's Transaction

Spring Modulith provides `@ApplicationModuleListener` for inter-module event communication. This annotation combines the semantics of **a post-commit transactional event listener, asynchronous execution, and a separate transaction** for listener handling:

```java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderReportListener {
    private final ReportProjectionService reporting;

    OrderReportListener(ReportProjectionService reporting) {
        this.reporting = reporting;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        reporting.applyOnce(event.eventId(), event.orderId());
    }
}
```

`ReportProjectionService.applyOnce(...)` is an illustrative API that must genuinely guard against duplicate processing. Logical delivery path:

```text
orders transaction:
    INSERT order + publish OrderPlaced
    → COMMIT

reporting handler (after commit, async):
    BEGIN new transaction
    → process event / update projection
    → COMMIT independently
```

When `reporting`'s transaction fails, the order-creation transaction in `orders` **is not rolled back retroactively**. That independence is intentional and leads to eventual consistency. If reporting is a **mandatory precondition for order placement success**, do not rely solely on an async listener finishing immediately.

Note: `@ApplicationModuleListener` does not by itself prove an event **was durably persisted before the publisher committed**. To guarantee publication recovery, verify the **Event Publication Registry, storage backend, participating transaction, and replay mechanism**.

## 7. The "Dual Write" Problem: Persisting Business Data and Sending Events in Two Places

When a service both writes to a database and sends messages to an external system, **dual write** bugs arise easily:

```java
// Anti-pattern when committed orders must always produce an integration event.
public UUID place(PlaceOrderCommand command) {
    UUID orderId = orderWriter.saveAndCommit(command);
    broker.send(new OrderPlacedMessage(orderId));
    return orderId;
}
```

If the JVM crashes **after `saveAndCommit` but before `broker.send`**, the order exists without a message. Reversing the order fails too: sending the message first and rolling back the DB leaves the consumer seeing an order that never committed.

```mermaid
flowchart TD
    A["Business DB COMMIT"] --> B{"Crash before send?"}
    B -->|"Yes"| C["External notification lost"]
    B -->|"No"| D["Send to broker"]
    D --> E{"Broker accepts yet ACK lost?"}
    E -->|"Yes"| F["Retry may send duplicate"]
    E -->|"No"| G["Delivered to consumer"]
```

A single database's local transaction **does not** span arbitrary HTTP services, email servers, or brokers. Distributed/XA transactions exist in specific environments, yet they require true resource coordination and are not default Spring application event behavior.

Practically, you must separate **atomically recording the intent to deliver an event** from **retryable delivery and processing**.

## 8. Event Publication Registry: Atomicity of Publication Records

Spring Modulith provides the **Event Publication Registry** to track publications to supported transactional listeners. With a suitable storage implementation configured to participate **in the same business transaction**, each relevant publication can be recorded atomically with the business change.

Conceptual model:

```mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant REG as Publication Registry
    participant L as Transactional listener
    O->>DB: BEGIN
    O->>DB: INSERT order
    O->>REG: publish OrderPlaced
    REG->>DB: INSERT publication(s) in same transaction
    O->>DB: COMMIT
    DB-->>O: Business data + publication commit together
    REG-->>L: Dispatch after commit
    L->>L: Process in consumer transaction
    L-->>REG: Mark completed when processing succeeds
    Note over REG,L: Failure may leave incomplete publication for recovery
```

Two key states:

- **Publisher rollback:** if publication records share the transaction, both the order and event record roll back together.
- **Publisher commit:** the order and publication record persist together. If a listener has not run or failed, the system **has durable evidence requiring reprocessing** instead of losing an in-RAM event.

This is **publication atomicity**. It does **not** mean the consumer completed in the same transaction as `orders`, nor does it yield end-to-end exactly-once semantics.

### 8.1. Mandatory Prerequisites Before Trusting the Guarantee

1. **Publication persistence backend:** the application actually includes and configures the corresponding repository/storage (JDBC, JPA, or another supported stack option). Merely adding a listener annotation does not prove persistence.
2. **Shared transaction:** business data and publication records must use compatible transaction resources; writing to another database without transaction coordination is not atomic.
3. **Registry-supported listeners:** standard `@EventListener` is not tracked like a transactional event listener by default.
4. **Publication exists at emit time:** the registry tracks known registered listeners; it is not an arbitrary event store for replaying to listeners added later.
5. **Recovery mechanism:** configure/trigger resubmission of incomplete publications via your Spring Modulith version's actual APIs; do not assume infinite automatic retries.
6. **Readable payload:** serialization and class versions must remain compatible with unprocessed events.
7. **Monitoring:** detect backlogs, overdue publications, failures, and retry counts.

Table names, resubmission APIs, storage statuses, and recovery schedules **vary by version and backend**; never build operational logic around unverified internal names.

### 8.2. Publication Completion Differs from Side-Effect Completion

Suppose an email listener calls an email gateway that replies "accepted," yet the process crashes **before the registry marks the publication completed**. On recovery, the event may be reprocessed and the email sent again.

Conversely, if the listener **swallows an exception** from a failed email send and returns normally, the framework may mark the listener successful; the publication stops awaiting retries even though the email was never sent.

Thus a reliable system must design **safe replay handling** and **truthful error reporting** alongside publication persistence.

## 9. Transactional Outbox When Publishing External Integration Events

When consumers live in a separate CRM application or behind a message broker, in-JVM application events **do not cross process boundaries automatically**. A widespread pattern is the **transactional outbox**:

1. The business transaction creates the order.
2. **Inside the same database transaction**, write an outbox record capturing the intent to emit an integration event.
3. Commit: order and outbox coexist, or roll back together.
4. A relay reads unsent records and forwards them to the broker.
5. The relay records sent/acknowledged status; on errors or crashes, it can retry.
6. Consumers use idempotency keys to avoid applying side effects twice.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE integration_outbox (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(120) NOT NULL,
    aggregate_id UUID NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dispatched_at TIMESTAMPTZ NULL
);
```

An application-defined outbox API:

```java
@Service
class PlaceOrderWithOutbox {
    private final OrderRepository orders;
    private final IntegrationOutbox outbox;

    PlaceOrderWithOutbox(OrderRepository orders, IntegrationOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        var saved = orders.create(command);
        outbox.insertOrderPlaced(saved.id()); // Same DB transaction
        return saved.id();
    }
}
```

`IntegrationOutbox.insertOrderPlaced(...)` is an **illustrative abstraction**, not a built-in Spring Modulith API. Ensure it writes inside the exact same database transaction; making HTTP calls or broker sends inside this method **is not an atomic outbox write**.

**An outbox closes the loss window between business commit and message send**, yet it does not guarantee the relay will never send duplicates. If the broker accepts a message and the relay crashes before updating `dispatched_at`, the relay may resend. Stable event IDs, proper acknowledgements, backoff retries, retention, and idempotent consumers remain necessary.

### 9.1. Registry and Outbox: Related Yet Not Identical

| Component | Tracked unit | Primary scope |
| --- | --- | --- |
| Event Publication Registry | Publication per supported listener | Records/recovers deliveries to transactional listeners within Spring Modulith integrations |
| Transactional outbox | Outbound integration message intent record | Reliably crosses database → broker/external system boundaries |
| Message broker | Messages/offsets/acks and transport consumption state | Stores, routes, and delivers messages per configuration |

In a given stack, Spring Modulith Event Externalization can cooperate with the registry and messaging adapters. Yet **do not claim every registry configuration is a full outbox, or that every broker automatically joins application transactions**. Evaluate the specific adapters, publication persistence, and transport in use.

## 10. Consumer Atomicity: Handling Duplicates Is Its Own Problem

Suppose `reporting` increments an order counter upon receiving `OrderPlaced`. If the consumer retries the same event, naive `count = count + 1` logic can increment twice even though the publisher committed only one order.

Maintain a **stable event identity**. `eventId` identifies *the event occurrence*; `orderId` identifies *the order*. They are not interchangeable.

Illustrative PostgreSQL table:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer processing flow:

```text
BEGIN reporting transaction
  INSERT processed_event("reporting", eventId)
  → if primary key conflict, skip metric update
  → if inserted newly, update business metrics
COMMIT
```

For this atomicity to hold:

- **Recording the marker** and **updating the metrics** must happen **in the same consumer transaction**.
- If updating metrics fails, the transaction rolls back the processed marker too so retries can still apply the update.
- If the event is redelivered after commit, the unique key blocks a second increment.
- If multiple valid events occur for the same `orderId`, never use `orderId` alone as a global deduplication key.
- If consumers apply snapshots that may arrive out of order, consider `aggregateVersion` or reading current state to prevent stale overwrites.

SQL or repository code must handle **unique constraint conflicts** cleanly (e.g., `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL) rather than catching a duplicate-key exception and continuing inside a transaction marked aborted.

**Critical boundary:** sending an email or calling a payment API **is not inside that PostgreSQL transaction**. Even after `processed_event` is written, email sending can still fail. Design explicit sequencing, separate delivery states, external idempotency keys, or a consumer-side outbox when side effects need high reliability.

## 11. Failure Windows Table: When Does Rollback Happen vs. Recovery?

| Failure point | Business transaction | Publication / side effect | Proper handling |
| --- | --- | --- | --- |
| Exception before calling `publishEvent` | May roll back | No event yet | Ensure every valid business creation path emits events properly |
| Synchronous `@EventListener` throws | May roll back per propagation/rules | Other listeners may have caused non-DB side effects | Avoid non-DB side effects before commit when synchronous rollback is required |
| Publisher rolls back after `publishEvent` | Rolled back | `AFTER_COMMIT` does not run; shared-TX registry row rolls back | Expected behavior, not a lost event |
| Publisher commits, crash before `AFTER_COMMIT` callback | Committed | In-RAM listener may not have run | Durable registry/outbox in same transaction + recovery |
| Post-commit listener reads DB in separate TX | Committed | Can observe committed data | Design query APIs, isolation, and eventual consistency |
| `@ApplicationModuleListener` fails | Order stays committed | Publication stays incomplete if tracked by registry | Preserve error, retry/resubmit, idempotency |
| Non-DB side effect succeeds then crash | Order stays committed | Publication may not be marked completed | Redelivery possible; use idempotency keys / reconciliation |
| Listener swallows error and returns | Committed | May be falsely marked complete | Never swallow errors without recoverable business state |
| Broker send succeeds yet ACK lost | Committed | May be resent | Use message/event IDs and consumer deduplication |
| Consumer writes marker and projection in two separate TXs | Unrelated | Only one of the two may commit | Put both inside the consumer's transaction |
| New deployment cannot read old payload | Committed earlier | Publication stuck | Test deserialization/migrations before deployment |

Atomicity **does not mean everything completes at the exact same instant**. A practical reliable outcome usually consists of business changes and publication intent committing together; afterward consumers process **at least once under appropriate recovery configuration**, with each side effect made idempotent or reconciled.

## 12. Three Common Misconceptions About Atomicity

### 12.1. "Having `@Transactional` on the publisher guarantees the event exists"

`@Transactional` protects the resources it manages; it does not automatically guarantee events were durably registered. If `publishEvent` is called while listeners exist only in RAM, a crash window after commit still remains.

### 12.2. "With `@TransactionalEventListener(AFTER_COMMIT)`, every change in the listener commits"

`AFTER_COMMIT` defines **only when the callback triggers**. Writing new data inside a synchronous callback requires an appropriate new transaction, such as invoking a `@Transactional(REQUIRES_NEW)` bean. For HTTP/email calls, never expect a database rollback to undo those side effects.

### 12.3. "The registry or outbox gives end-to-end exactly-once"

Publication records can be atomic with the business commit, yet downstream processing still has a window where "the side effect finished before completion was marked." Retries recover from failures yet can redeliver. Achieve the desired outcome via **idempotency, versioning, state management, and testing**—not an "exactly-once" slogan.

## 13. Testing Atomicity in Your Application

A unit test asserting `publishEvent(...)` was called **is not enough**. Test rollbacks, commits, crashes, and reprocessing with real transaction infrastructure or a production-like test environment.

| Test | Outcome to prove |
| --- | --- |
| Valid order placement then commit | Business data exists; publication recorded when registry is properly configured |
| Throw exception after `publishEvent` but before commit | Neither order data nor shared-TX publication commits |
| Synchronous `@EventListener` writing to same DB | Shares transaction and rolls back when publisher rolls back |
| `@TransactionalEventListener(AFTER_COMMIT)` | Callback runs only on commit, never on rollback |
| Publish event without a transaction | Default transactional listener does not run unless fallback is enabled |
| Crash right after business commit | Publication persists for recovery when atomic persistence is configured |
| Listener writes data in a new transaction | Consumer data commits independently and handles errors cleanly |
| Listener throws an exception | Incomplete publication is visible when tracked by the registry |
| Deliver the same event twice | Does not create a duplicate business side effect |
| Consumer crashes after side effect before marking complete | Can redeliver yet final outcome stays accurate |
| Broker unavailable or ACK timeout | Capable of retrying without losing send intent |
| Upgrade code while old publications remain | Legacy payloads still deserialize and replay |

### 13.1. Using `TransactionTemplate` to Explicitly Commit and Roll Back in Integration Tests

One testing strategy is running the service inside a test-controlled transaction and **letting that transaction actually terminate** before asserting. Skeleton example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class OrderTransactionIntegrationTest {
    @Autowired TransactionTemplate transactions;
    @Autowired OrderTestGateway orders;

    @Test
    void rollbackDoesNotPersistOrder() {
        assertThrows(RuntimeException.class, () ->
                transactions.executeWithoutResult(status -> {
                    orders.placeOrderForTest();
                    throw new RuntimeException("Force rollback");
                }));

        assertTrue(orders.noNewOrderWasCommitted());
        // Separately verify: transactional listeners produced no side effects;
        // with a shared-transaction registry, no publication committed.
    }
}
```

`OrderTestGateway` is an application-provided test abstraction. **Note:** if the service uses `REQUIRES_NEW`, it can commit independently regardless of the outer transaction rolling back; design tests to match actual transaction propagation. For async listeners, assert outcomes with bounded waiting and avoid assuming immediate completion.

Additionally, if the test method itself is annotated with `@Transactional` and rolls back at the end, an `AFTER_COMMIT` callback may **not run in the test** even though production works properly. Use a truly completing transaction (e.g., `TransactionTemplate`) or Spring's transaction test utilities to verify post-commit behavior.

### 13.2. Testing Crashes at the Exact Failure Window

To verify recovery, create events and publications with a real backend, **terminate the process at a controlled point**, then start another process. Verify business data survived, incomplete publications are detected, listeners process correctly, and no duplicate side effects occur.

This is a fundamentally different test from throwing an exception inside the same JVM. It requires an isolated test environment, test data, and controlled restart mechanics—never kill processes or delete data in production.

## 14. Choosing a Mechanism Based on Required Atomicity Boundaries

```mermaid
flowchart TD
    A["Business change and auxiliary task"] --> B{"Must auxiliary task commit atomically with primary data?"}
    B -->|"Yes, same database"| C["Single transaction with explicit synchronous call"]
    B -->|"No"| D{"Where is the consumer?"}
    D -->|"Another module in same app"| E["Post-commit event + registry when durability needed"]
    D -->|"External app / system"| F["Durable outbox / externalization + transport"]
    E --> G["Separate consumer TX + idempotency + recovery"]
    F --> G
```

If an auxiliary step is a **mandatory business invariant** (for instance, stock must be reserved before accepting an order), simply firing an event and returning "order placed" may violate requirements. You may need a synchronous call or an explicit stateful workflow/Saga. For side effects such as emails or reporting, embracing eventual consistency reduces coupling and avoids holding business transactions open too long.

## 15. Practical Atomicity Checklist

1. **Identify transactions:** which changes must commit/roll back together, and do they share one transaction manager/resource?
2. **Where events are emitted:** does `publishEvent(...)` run before or after business commit? Can any write path forget to emit?
3. **Listener type:** synchronous, `AFTER_COMMIT`, or `@ApplicationModuleListener`? Are each type's transaction/thread semantics clear?
4. **Publication durability:** if events must survive crashes, is the registry or outbox written **atomically with business data**?
5. **Inter-module communication:** do event contracts live in public APIs/named interfaces without consumers depending on internal repositories/entities?
6. **Consumer transactions:** do post-commit writes open a suitable new transaction instead of accidentally joining the finished one?
7. **Retries:** who detects and resubmits incomplete publications, with what backoff, and what alerts fire on prolonged failures?
8. **Idempotency:** are there stable event IDs, business keys, and deduplication strategies for both DBs and external systems?
9. **Compatibility:** can pending publications deserialize after schema/class changes?
10. **Observability:** do you track backlog metrics, publication age, retry counts, and end-to-end event-to-consumer tracing?
11. **Testing:** have you verified rollbacks, commits, crashes after commit, retries, duplicates, and upgrades with legacy pending data?

**Remember:** With Spring Modulith application events, **the atomicity of a business transaction does not automatically extend to delivering and processing events**. `@TransactionalEventListener` controls post-commit timing; `@ApplicationModuleListener` isolates consumer transactions; and **the Event Publication Registry or a transactional outbox** can record pending work atomically with business changes when configured properly. After commit, **retries, idempotency, crash testing, and observability** remain indispensable for modules to maintain eventual consistency.
