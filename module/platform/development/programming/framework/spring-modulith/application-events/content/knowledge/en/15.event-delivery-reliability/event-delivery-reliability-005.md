# Duplicate Events

> **Chapter:** Event Delivery Reliability  
> **Module:** `SPRING_MODULITH_APPLICATION_EVENTS` — building application event communication across Spring Modulith modules, reducing coupling and protecting business boundaries; practicing publishers, after-commit listeners, Event Publication Registry, retries, testing, and observing reliable event delivery.

## 1. Why Must Duplicate Events Be Designed For Upfront?

Suppose `Orders` publishes `OrderConfirmed` after an order is confirmed. `Billing` receives the event and creates an invoice. Under normal operation:

```mermaid
flowchart LR
    O["Orders\nconfirm"] --> E(("OrderConfirmed"))
    E --> B["Billing listener"]
    B --> I["Invoice created"]
```

However, the system may receive **that exact same event again** due to timeouts, retries, process crashes, or a resubmission. If `Billing` simply has logic “on event, create invoice”, it risks creating **two invoices** for one order.

```text
Attempt 1: OrderConfirmed(eventId=E-42, orderId=O-9)
        -> Billing creates invoice for O-9

Attempt 2: OrderConfirmed(eventId=E-42, orderId=O-9)
        -> Billing creates ANOTHER invoice for O-9   (WRONG)
```

In another failure mode, two concurrent requests may cause `Orders` to emit **two different event IDs** for the same state transition that should happen only once:

```text
Attempt 1: OrderConfirmed(eventId=E-42, orderId=O-9)
Attempt 2: OrderConfirmed(eventId=E-43, orderId=O-9)
```

If `Billing` deduplicates solely by `eventId`, the second case can still create two invoices. Therefore, **duplicate events** must be handled at both the **publishing source** and the **consuming side**.

**Core principle:** Design consumers so that **redelivering or reprocessing** the same event does not duplicate side effects, while using **business invariants** to block requests with the same business intent carrying different IDs.

## 2. Distinguishing Three Types of Duplicates

The phrase “duplicate event” often hides different root causes:

| Type | Symptom | Common causes | Primary defense |
|---|---|---|---|
| **Business duplicate at source** | Two events with different `eventId`s assert the same transition | Client retry, race condition, publisher skipping state checks | Invariants, locking, optimistic concurrency, idempotent commands |
| **Redelivery of the same event** | Same `eventId` received multiple times by a listener | Publication not marked completed, resubmission, broker redelivery | Consumer idempotency, processed-event key |
| **Duplicate side-effect processing** | Two invoices, double loyalty points, two emails | Non-atomic handling, retry after timeout, missing dedup keys | Unique constraints, atomic inbox, API idempotency |

An event can be **redelivered** without causing **duplicate side effects** if the consumer is idempotent. Conversely, a publisher may emit two differently identified events for the same business fact, requiring consumers to use business keys to protect invariants.

### 2.1. Do Not Confuse Two Valid Events with Duplicates

For example, an order is confirmed, then cancelled, then business rules allow re-confirmation:

```text
OrderConfirmed(order=O-9, transition=1, eventId=E-1)
OrderCancelled(order=O-9, transition=2, eventId=E-2)
OrderConfirmed(order=O-9, transition=3, eventId=E-3)
```

If the domain genuinely permits this cycle, `E-1` and `E-3` are **two valid events**, not duplicates just because they share `orderId` and event type. Deduplication keys must reflect the **real invariant**: e.g., one invoice per order, or one invoice per confirmation, depending on the business.

## 3. Where Do Duplicates Occur in the Application Event Path?

A Spring Modulith system typically has these points:

```mermaid
flowchart TD
    C["Client / Job"] --> O["Orders\nstate change"]
    O --> P["ApplicationEventPublisher"]
    P --> R["Event Publication Registry\nif configured appropriately"]
    R --> L["Billing listener"]
    L --> D["Billing database"]
    L --> K["Mark publication completed"]
    D -. "Committed but result lost" .-> L
    K -. "Completion not saved / crash" .-> R
    R -. "Recovery / resubmit" .-> L
```

Each point can produce duplicates:

1. **Client resends request:** the prior request succeeded, but the response was lost; `Orders` receives another command.
2. **Two concurrent requests:** both read the unconfirmed status simultaneously.
3. **Publisher emits twice:** code emits in two places or before checking state.
4. **Listener finishes, completion fails:** the publication appears incomplete and gets resubmitted.
5. **Acknowledgement failure:** the sender does not know if the receiver finished, so it retries.
6. **Manual replay or recovery:** an operator replays a publication to repair missing data.

Duplicates are not necessarily Spring bugs. They are a normal consequence of components **recovering from uncertain states**.

## 4. Why Retries Lead to “At Least Once”, Not “Exactly Once”

To understand duplicates, distinguish three delivery concepts:

| Model | Approximate meaning | Trade-off |
|---|---|---|
| **At-most-once** | One delivery or missed, no proactive redelivery | Reactions may be lost |
| **At-least-once** | Retry delivery until confirmed per policy | Can deliver and process repeatedly |
| **Exactly-once effect** | Business effect is recorded only once | Requires transaction/idempotency design per side effect; not implied by delivery |

In a model with a **persistent publication store** and resubmission, a listener can be called **more than once** for the same event. This resembles **at-least-once processing** when persistence, recovery, and operations assumptions hold; do not automatically assume the framework guarantees at-least-once in every configuration.

### 4.1. The Gap That Cannot Be Eliminated by Ack Alone

```mermaid
sequenceDiagram
    participant R as Publication Registry
    participant B as Billing listener
    participant DB as Billing DB
    R-->>B: Deliver E-42
    B->>DB: Save invoice for O-9
    DB-->>B: COMMIT succeeded
    Note over B,R: App crashes before completion
    R-->>B: Resubmit E-42
    B->>DB: Attempt invoice creation again
    DB-->>B: Must detect already processed
    B-->>R: Complete safely
```

Once the DB commits, the registry or broker may not have recorded the completion yet. After restart, it cannot be sure whether the consumer created the invoice, so **retrying** is sensible. But for retries to be safe, the consumer must be **idempotent**.

**There is no default end-to-end exactly-once guarantee** for external systems, DBs, emails, and payments solely from `@ApplicationModuleListener` or the Event Publication Registry.

## 5. Which Identifiers Help Detect Duplicates?

An event contract should carry IDs with clear semantics:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

| Field or key | Question answered | Suitable as a dedup key? |
|---|---|---|
| `eventId` | Is this the **same event instance**? | Yes, to block reprocessing one event |
| `orderId` | Is this the same **business entity**? | Yes when invariant is per-order; not always |
| `(orderId, transitionVersion)` | Is this the same **state transition**? | Yes if version accurately reflects transition |
| `correlationId` | Do steps share the origin workflow/request? | **Not by default**; one workflow can emit many events |
| Registry publication ID | Is this one publication to a specific listener? | Useful for infrastructure, **does not replace** event/business ID |
| Broker message ID/offset | Is this the same transport message? | Broker-dependent; does not guard all business duplicates |

**Crucial rule:** When retrying **the same event instance**, keep **`eventId` unchanged**. If each retry calls `UUID.randomUUID()`, an `eventId`-based deduplicating consumer treats it as a brand-new event.

### 5.1. Publication Identity Differs from Event Identity

In Spring Modulith, one event can go to **multiple transactional listeners**. The registry tracks those publications per listener/target, with IDs and statuses managed by infrastructure. Never assume the publication ID equals `OrderConfirmed`’s `eventId` field.

```text
Event: OrderConfirmed(eventId = E-42)
  ├── Publication to Billing       (infra ID P-1)
  ├── Publication to Notifications (infra ID P-2)
  └── Publication to Analytics     (infra ID P-3)
```

`P-1`, `P-2`, and `P-3` are merely symbolic labels. When `Billing` completes while `Notifications` fails, resubmitting `Notifications`’s publication does not mean `Orders` published **a new event**.

## 6. Preventing Duplicates at the Publisher: Emit Only for New Transitions

In the `Orders` module, an event must correspond to an actual business occurrence:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderConfirmed;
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
    public void confirm(UUID orderId, UUID correlationId) {
        Order order = orders.findById(orderId).orElseThrow();

        // True only when the order validly just transitioned to CONFIRMED.
        if (!order.confirmIfAllowed()) {
            return;
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                clock.instant(),
                correlationId
        ));
    }
}
```

`confirmIfAllowed()` is an **illustrative domain API**. It must ensure no new transition happens for repeated requests when business rules forbid it. If an order can become `CONFIRMED` multiple times in its lifecycle, identifying “repetition” requires a transition/attempt ID rather than treating every `OrderConfirmed` for the same order as a duplicate.

### 6.1. Guarding Against Source Race Conditions

Checking `if (order.isConfirmed()) return;` alone is **insufficient** under two concurrent transactions:

```text
Transaction A: reads status = NEW
Transaction B: reads status = NEW
Transaction A: confirms, publishes E-1
Transaction B: confirms, publishes E-2
```

You need concurrency control:

- **Optimistic locking:** use a version field (such as JPA `@Version`) and handle conflicts so only one transaction commits a transition from the old version.
- **Pessimistic locking:** lock the row on the business resource when warranted.
- **Atomic conditional update:** update only while current status still qualifies; check affected row count.
- **Command idempotency key:** record the request key at the source if identical requests may be resent.

With optimistic locking, a transaction may publish an in-memory event **before commit and later roll back** on conflict. Therefore, important reactions must happen **after commit**, never in synchronous listeners sending emails or non-rollbackable side effects.

## 7. Handling Duplicates at the Consumer: What Does Idempotency Mean?

An operation is **idempotent with respect to a chosen key** if repeating the same operation does not cause unintended changes to business outcomes. The handler need not run strictly once; what must hold is that **meaningful effects** are not multiplied.

Example:

```text
issueInvoice(orderId = O-9)
Attempt 1: Invoice I-7 created
Attempt 2: Sees I-7 already exists -> does not create new invoice
Attempt 3: Sees I-7 already exists -> does not create new invoice
```

For a loyalty ledger, “add 100 points” is not idempotent:

```java
pointsBalance = pointsBalance + 100; // Repeated twice -> +200.
```

You can make it idempotent by storing a **ledger entry with a unique key** `(orderId, rewardType)` or `(consumerName, eventId)` depending on the invariant, and crediting points only inside the transaction that successfully records the event receipt.

### 7.1. Choosing Keys Matching the Right Invariant

| Handler | Business meaning | Key to consider |
|---|---|---|
| Billing | One invoice per order | `orderId` |
| Billing with multiple valid re-issuances | One invoice per issuance | `(orderId, issuanceAttemptId)` |
| Loyalty | One reward entry per valid purchase | `(orderId, rewardRuleId)` or business transition ID |
| Analytics | One event applied once to a projection | `(projectionId, eventId)` |
| Email | One notification per business purpose | `(orderId, notificationType, recipientVersion)` if applicable |
| Payment | One capture request with a defined idempotency key | Key per payment provider contract |

**Do not blindly use `orderId` as the key for every handler.** If one order can emit multiple valid events across updates, dropping everything after the first event loses data.

## 8. First Line of Defense: Business-Level Unique Constraints

For the “one invoice per order” example, `Billing` can place a unique constraint in the DB:

```sql
CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    source_event_id UUID NOT NULL,
    issued_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_invoices_order UNIQUE (order_id)
);
```

Listener:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        invoices.issueIfAbsent(event.orderId(), event.eventId());
    }
}
```

Illustrative service:

```java
package com.acme.shop.billing.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void issueIfAbsent(UUID orderId, UUID eventId) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }
        invoices.save(Invoice.forOrder(orderId, eventId));
    }
}
```

This is **illustrative logic**, not a design that fully resolves contention: two transactions can both pass `existsByOrderId`. **Database unique constraints** are the final line of defense. Under concurrency, one insert may hit a unique violation; handle the valid outcome with an appropriate transaction/SQL pattern.

**Do not simply catch `DataIntegrityViolationException` inside a failed JPA transaction and keep using that transaction**; depending on the provider, the transaction may already be marked rollback-only or unfit for further queries. Use DB-supported idempotent inserts, or verify the existing record in a fresh transaction/read path after rollback.

### 8.1. Why `existsBy...` Alone Is Not Enough

```mermaid
sequenceDiagram
    participant A as Handler A
    participant B as Handler B
    participant DB as Database
    A->>DB: existsByOrderId(O-9)?
    B->>DB: existsByOrderId(O-9)?
    DB-->>A: false
    DB-->>B: false
    A->>DB: INSERT invoice O-9
    B->>DB: INSERT invoice O-9
    Note over A,B: Only a UNIQUE constraint or\nappropriate locking/transaction\nprevents two records
```

With engines supporting `INSERT ... ON CONFLICT DO NOTHING`, inserts can be made idempotent while inspecting **rows actually inserted**. Exact syntax varies by database, so do not copy PostgreSQL SQL to MySQL/SQL Server without checking.

## 9. Second Line of Defense: Per-Consumer Inbox / Processed-Events

Some handlers lack a simple “one invoice per order” invariant. For example, `Analytics` needs to aggregate metrics **once per event**, while multiple distinct events for the same order are all valid.

The **inbox/processed-events** pattern records processed event instances:

```sql
-- PostgreSQL example.
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Including `consumer_name` in the key ensures **each consumer tracks its own progress**. `Billing` processing an event does not mean `Analytics` has processed it.

### 9.1. Deduplication and Side Effect in One Transaction

Using PostgreSQL + Spring JDBC, `Billing` can combine the marker and invoice insert in **the same DB transaction**:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingEventProcessor {

    private final NamedParameterJdbcTemplate jdbc;

    public BillingEventProcessor(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(OrderConfirmed event) {
        Map<String, ?> params = Map.of(
                "consumer", "billing-order-confirmed",
                "eventId", event.eventId(),
                "orderId", event.orderId(),
                "invoiceId", UUID.randomUUID()
        );

        int claimed = jdbc.update("""
                INSERT INTO processed_events (
                    consumer_name, event_id, processed_at
                )
                VALUES (:consumer, :eventId, CURRENT_TIMESTAMP)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """, params);

        if (claimed == 0) {
            return; // This consumer already processed this event ID.
        }

        jdbc.update("""
                INSERT INTO invoices (
                    invoice_id, order_id, source_event_id, issued_at
                )
                VALUES (:invoiceId, :orderId, :eventId, CURRENT_TIMESTAMP)
                ON CONFLICT (order_id) DO NOTHING
                """, params);
    }
}
```

This snippet assumes:

- The database is **PostgreSQL**, with both tables and unique constraints as shown above.
- `processed_events` and `invoices` share **the same datasource/transaction manager**; the method is invoked through a Spring bean/proxy.
- Business rules allow **at most one invoice per order**, so the second insert includes `ON CONFLICT (order_id) DO NOTHING`.
- The event is processed inside **Billing’s transaction**. If any SQL fails and the transaction rolls back, the marker is not committed, letting later retries try again.

In normal operation, first processing writes both marker and invoice; redelivery of the same `eventId` sees `claimed == 0` and returns. If a different event ID arrives with the same `orderId`, the `invoices.order_id` unique constraint still prevents a second invoice.

### 9.2. Limits of the Inbox

An inbox **only guarantees atomicity with side effects inside the same transaction that writes the marker**. It does not make sending an email, calling a payment API, or publishing to Kafka atomic with the database.

Be cautious about committing the marker **before** calling an external system:

```text
Write marker to DB -> commit -> call email API -> API fails
Retry sees marker already exists -> skips -> email lost
```

For reliable external tasks, manage sending state and a separate retry/outbox workflow, or use provider-side idempotency keys. Never use `processed_events` as a “done flag” before the side effect actually completes.

## 10. `@ApplicationModuleListener` and the Role of the Event Publication Registry

Spring Modulith’s `@ApplicationModuleListener` writes transactional listeners following the **after-commit, asynchronous, new-transaction** pattern. For example:

```java
@Component
class BillingListener {

    private final BillingEventProcessor processor;

    BillingListener(BillingEventProcessor processor) {
        this.processor = processor;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        processor.process(event);
    }
}
```

Key behaviors:

1. `Orders` emits `OrderConfirmed` in the source transaction.
2. The listener reacts only under **after-commit** semantics, so it never creates invoices for rolled-back `Orders` transactions.
3. `Billing` writes data and markers in its **own transaction**.
4. If the listener fails, the publication may remain incomplete and need reprocessing **when registry/store/recovery are configured**.
5. Because retries can occur, `Billing` still must be idempotent.

### 10.1. The Registry Is a Publication Tracker, Not a Business Deduplicator

Spring Modulith’s Event Publication Registry records publications destined for **eligible transactional event listeners** and tracks completion when paired with storage. With a suitable **persistent event publication store** integrated with the source transaction, publications can be saved atomically with the business transaction.

```mermaid
flowchart TD
    P["Orders: change state and publish"] --> R["Publication Registry\nsaves publications per listener"]
    R --> C{"Orders transaction commits?"}
    C -->|No| X["Roll back data and publications"]
    C -->|Yes| B["Billing listener after commit"]
    B --> S{"Processing succeeded?"}
    S -->|Yes| D["Publication completed"]
    S -->|No| U["Publication incomplete"]
    U --> Q["Resubmit per policy"]
    Q --> B
```

Limitations:

- Calling `ApplicationEventPublisher.publishEvent` alone **does not guarantee** events are persisted and replayed after crashes.
- Choose a **persistent publication store**, suitable configuration, and resubmission/recovery policy matching your actual Spring Modulith version.
- The registry manages the **publication lifecycle**; it does not enforce “one invoice per order”.
- Do not assume synchronous `@EventListener`s are tracked by the registry.
- **Recording completion** may occur outside the side-effect transaction, leaving a window where events are redelivered.
- Resubmission support does not imply an infinite or built-in automatic retry policy across all deployments.

Thus, in a reliable design, **registry + idempotent listener** are complementary pieces, not substitutes for each other.

### 10.2. Persisting Publications vs. Persisting Business State

In a running system:

```text
Orders database:  Order.status = CONFIRMED
Registry store:   Publication(OrderConfirmed E-42 -> Billing) = INCOMPLETE
Billing database: Invoice(orderId O-9) = PRESENT
```

This is **not a contradiction**: `Billing` committed, while the registry has not yet recorded completion. Resubmission is reasonable, and `Billing` must treat reprocessing as a no-op.

The registry **is not an event sourcing store**: a publication tracker supports delivery to listeners, whereas event sourcing uses domain event streams as the primary source of aggregate state. Do not use the registry to reconstruct full business history.

## 11. Synchronous `@EventListener` vs. After-Commit Delivery

If you use a default `@EventListener`:

```java
@EventListener
public void on(OrderConfirmed event) {
    // Usually invoked immediately inside publishEvent().
}
```

A synchronous listener can run **before the Orders transaction commits**. If it writes to an external system pre-commit, an `Orders` rollback cannot undo the side effect. If the listener throws an exception, the source publisher/transaction can be affected depending on configuration.

In comparison:

| Mechanism | When does it run? | Duplicate/failure concerns |
|---|---|---|
| Default `@EventListener` | Synchronously on publish | Can run before commit; no durable auto-retry |
| `@Async @EventListener` | Async, does not wait for commit | Can run before commit and lose tasks on crash |
| `@TransactionalEventListener` | Follows transaction phase, `AFTER_COMMIT` default | Not async automatically; needs a new transaction for post-commit DB writes |
| `@ApplicationModuleListener` | After commit, async, new transaction | Suits inter-module comms; still needs persistent store/recovery/idempotency |

Duplicates cannot be solved simply by swapping annotations. Annotations govern **timing and execution context**; deduplication is the responsibility of **event contracts and consumer data models**.

## 12. Side Effects Outside the Database: Email, Webhooks, Payments

Non-DB operations are harder than inserting an invoice because they sit outside the local transaction:

### 12.1. Email Sent Successfully, Acknowledgement Lost

```mermaid
sequenceDiagram
    participant R as Registry
    participant N as Notifications
    participant M as Email provider
    R-->>N: Deliver OrderConfirmed E-42
    N->>M: send mail (key K-42)
    M-->>N: Email accepted
    Note over N,R: Crash before recording completion
    R-->>N: Resubmit E-42
    N->>M: Resend with same key K-42
```

If the provider **supports an active idempotency key** and the app reuses the same key, resending may avoid a duplicate message under the provider’s contract. If unsupported or expired, you need delivery states/reconciliation, controlled retries, and acceptance of realistic guarantees.

### 12.2. Transactional Outbox for Outbound Tasks

One structure:

1. Within `Notifications`’s transaction, insert a `notification_outbox` record with a **unique business key** and status `PENDING`.
2. A worker reads records and sends via the provider using a stable idempotency key (if supported).
3. Upon strong confirmation, the worker marks `SENT`.
4. On timeout/uncertain outcome, the worker retries or reconciles per policy.

```text
OrderConfirmed E-42
   -> Notifications listener
      -> INSERT notification_outbox(PENDING, businessKey=K-42)
         [same transaction as internal processed marker if any]
   -> Worker sends email
      -> provider ack -> SENT
      -> timeout      -> RETRY/RECONCILE
```

An outbox resolves the separation between **intent to send** and **external network calls**; it does not prevent the provider from executing twice without idempotency or reconciliation.

### 12.3. Extra Caution with Payments

Never mint a fresh event ID for every retry calling a payment gateway when the provider expects a stable key. The key must represent **one logical capture/charge** and obey provider retention/semantics. Payment transactions cannot be undone via DB rollbacks; store state, reconcile, and issue compensations/refunds when business requires.

## 13. Late or Out-of-Order Events Are Not Just “Duplicates”

Suppose `Orders` publishes:

```text
E-1: OrderConfirmed(orderId=O-9, aggregateVersion=11)
E-2: OrderCancelled(orderId=O-9, aggregateVersion=12)
```

If a consumer already processed version 12 and later receives version 11, merely checking “`E-1` is not in the inbox yet” is **not enough** to allow reverting status back to `CONFIRMED`. This is a **stale/out-of-order event**.

Depending on the domain, consumers need:

- Source aggregate version/sequence generated and published properly.
- Rules ignoring versions **older** than already applied state.
- Handling for **gaps** when receiving version 13 before version 12.
- Definitions of commutative vs. strictly ordered events.
- State resynchronization mechanisms when events are missing.

**`eventId` identifies repeated instances; `aggregateVersion` tracks state ordering.** Never use the contract’s `schemaVersion` as a business mutation sequence.

## 14. Safe Retries: Do Not “Swallow” Errors or Retry Infinitely

A dangerous pattern:

```java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    try {
        processor.process(event);
    } catch (RuntimeException ex) {
        log.error("Billing failed", ex);
        // Wrong if infrastructure treats normal return as success.
    }
}
```

If the listener failed yet returns normally, the registry may treat the publication as **completed**. To enable retries, let the failure surface to the appropriate mechanism or manage error states explicitly through another design.

Conversely, uncontrolled retries can trigger storms:

| Error | Should retry? | Suggested policy |
|---|---|---|
| DB connection timeout | Usually yes | Backoff, attempt/time limits, monitoring |
| Broker/email provider temporarily unavailable | Usually yes | Backoff, rate limits, idempotency |
| Payload missing required fields | Do not loop infinitely | Isolate / route to data remediation |
| Schema-incompatible event | Do not retry blindly | Migration or compatible consumer |
| Source data violates invariant | Case-dependent | Classify business error and investigate |
| Verified duplicate | No need to re-run side effects | Intentionally return success (no-op) |

For a validly detected duplicate, **returning normally is right** because the desired outcome already exists. For genuine errors, **returning normally is dangerous** if it tricks infrastructure into marking completion.

### 14.1. Look Beyond the Exception Type

A `DataIntegrityViolationException` might be a **valid duplicate unique conflict**, or it might be a different constraint violation. Never catch all exceptions and assume “already processed”; verify the exact constraint/business key and inspect state in an appropriate transaction.

## 15. Observing Duplicate Events and Retry Paths

Operations must answer:

1. Which event was published? Producer, event type, event ID, and business ID?
2. Which listener received and processed it, and how many times?
3. Which attempts performed real work, and which were duplicate no-ops?
4. Which publications remain outstanding, for how long, and with what last error?
5. Which consumers finished, and which have not?

### 15.1. Suggested Structured Log

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "a3e67343-90ce-48e9-b0b9-775da23f59a2",
  "orderId": "7f492b76-a61d-4765-bd8f-7f5e98d4c617",
  "consumer": "BillingOrderConfirmedListener",
  "attempt": 3,
  "outcome": "DUPLICATE_NOOP",
  "dedupKeyType": "consumer+eventId",
  "correlationId": "72f4fd80-065f-4ea8-aee6-0fd4eb0b64e7"
}
```

This is an **application-defined log schema**, not a default format emitted by Spring Modulith. An `attempt` counter not supplied by infrastructure must be tracked/stored via your own policy rather than guessed from log line counts.

### 15.2. Metrics and Alerts

| Metric | Suitable labels | Goal |
|---|---|---|
| `event_delivery_attempts_total` | `eventType`, `consumer`, `outcome` | Know delivery attempt frequency |
| `event_duplicate_noop_total` | `eventType`, `consumer` | Measure blocked duplicates |
| `event_handler_failures_total` | `eventType`, `consumer`, `errorCategory` | Detect processing errors |
| Incomplete publications | Consumer/event type | Spot backlogs |
| Oldest publication age | Consumer | Spot stuck processing |
| Event-to-completion latency | Consumer/event type | Measure eventual consistency |
| Outbox pending / retry | Integration type | Monitor external side effects |

Never put `eventId`, `orderId`, or `correlationId` into **metric labels** due to high cardinality; keep them in **structured logs and trace attributes**. A spike in `DUPLICATE_NOOP` signals heavy retries, yet not every duplicate implies a bug: legitimate recovery waves happen.

## 16. Testing Duplicate Events: Prove by Data, Not Call Counts

A test checking that `publishEvent` ran once **does not prove** the listener is safe under redelivery. You must verify real persisted state after repeated executions.

### 16.1. Mandatory Scenarios

| Scenario | Expected outcome |
|---|---|
| `Orders` performs valid transition | One semantically valid event instance |
| Client retries same command when Order is already confirmed | No new state transition/event violating invariant |
| Two concurrent confirm commands | Never commit two conflicting transitions |
| Same `eventId` delivered to `Billing` twice sequentially | At most one invoice |
| Same `eventId` delivered to `Billing` twice **concurrently** | Unique constraint/atomic inbox still protects |
| Two different `eventId`s, same `orderId` | Per example invariant, still at most one invoice |
| Listener fails before `Billing` commits | No “processed” marker; retries can still execute |
| `Billing` commits, completion not saved | Resubmit is a no-op, publication completes |
| `Notifications` fails, `Billing` succeeds | Only `Notifications` needs recovery; `Billing` does not recreate invoice |
| Older event arrives after newer event | Consumer does not regress state out of order |
| Publisher rolls back | `AFTER_COMMIT` listener produces no side effects |
| Outstanding payload from older deployment | Clear deserialization/migration rules exist |

### 16.2. Testing the Publisher with Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to inspect emitted events:

```java
@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired
    OrderService orders;

    @Test
    void confirmPublishesEvent(PublishedEvents published) {
        UUID orderId = createConfirmableOrder();
        UUID correlationId = UUID.randomUUID();

        orders.confirm(orderId, correlationId);

        assertThat(published.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Write fixture matching your real application domain.
        throw new UnsupportedOperationException("Implement fixture");
    }
}
```

This is an **illustrative skeleton** requiring proper imports, fixtures, Spring Modulith test dependencies, and matching API versions. Add tests calling `confirm` a second time and concurrently to verify the publisher emits no unintended events.

### 16.3. Testing the Consumer Under Repeated Executions

Integration test idea:

```java
@Test
void duplicateDeliveryDoesNotCreateSecondInvoice() {
    OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            existingConfirmedOrderId(),
            Instant.parse("2026-01-01T00:00:00Z"),
            UUID.randomUUID()
    );

    processor.process(event);
    processor.process(event);

    assertThat(invoices.countByOrderId(event.orderId()))
            .isEqualTo(1L);
    assertThat(processedEvents.countFor(
            "billing-order-confirmed", event.eventId()
    )).isEqualTo(1L);
}
```

This illustrative test assumes project-implemented fixtures/repositories `invoices` and `processedEvents`, and that each `process` call opens a Spring proxy transaction. **Do not wrap the whole test in a default rollback transaction** when verifying real commits or two-connection concurrency.

### 16.4. Testing Retries After Commit and the Registry

For `@ApplicationModuleListener`, you need a **real source transaction commit**. If a test is wrapped in `@Transactional` that rolls back at the end, `AFTER_COMMIT` listeners may not fire.

To test the registry:

1. Configure a real persistent publication store.
2. Emit an event from a source transaction and commit.
3. Simulate a transient listener failure; verify the publication stays incomplete.
4. Fix the failure and trigger resubmission per supported mechanism.
5. Verify publication completion and that business side effects are not doubled.
6. Repeat the scenario where the listener committed without saving completion (by injecting failure at the right boundary).

For async handling, wait on conditions with timeouts (such as `Scenario` in Spring Modulith) instead of fixed `Thread.sleep(...)`. Mocking a registry or publisher method **does not prove** recovery across crashes/restarts.

### 16.5. Testing Module Boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architecture tests verify modules do not depend on each other’s internal implementations; they **do not replace** transaction, idempotency, and duplicate-data tests.

## 17. Module Boundaries and Deduplication Responsibilities

In Spring Modulith, `Orders` owns the truth **“order confirmed”**. `Billing` owns invoices, `Notifications` owns email delivery state, and `Loyalty` owns the point ledger.

```text
com.acme.shop
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       └── OrderService.java
├── billing
│   ├── package-info.java
│   └── internal
│       ├── OrderConfirmedListener.java
│       └── InvoiceService.java
└── notifications
    └── internal
        └── ConfirmationListener.java
```

`Orders` exposes events via a **named interface**:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

`Billing` depends only on the public contract:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

This preserves dependency boundaries. `Billing` must not import `orders.internal.OrderRepository` to “double-check against duplicates”; it must rely on **the event contract, Billing’s own state/invariants**, and public APIs if supplementary data is genuinely needed.

### 17.1. Who Owns Which Duplicate Failure?

| Place | Responsibility |
|---|---|
| `Orders` / publisher | Emit only on new business facts; block duplicate logical events from requests/races |
| Event Publication Registry | Track delivery/completion for eligible publications, help detect incomplete work |
| `Billing` / consumer | Prevent repeated processing and guard invoice invariants via unique constraints/transactions |
| `Notifications` | Avoid out-of-policy resends; manage email/provider side effects |
| Observability / operations | Spot abnormal retries, backlogs, stuck publications, and reconcile results |

Improving reliability must not mean “letting the publisher know and directly re-calling each consumer”. That defeats module decoupling. Each side must own its proper share of responsibility.

## 18. Common Mistakes When Dealing with Duplicate Events

| Mistake | Why it is dangerous | How to handle |
|---|---|---|
| Minting a new `eventId` on every retry | Breaks ID-based deduplication | Preserve original identity for the same event |
| Using `orderId` as event ID across all event types | Drops other valid events on the same order | Separate event ID and business ID |
| Assuming the registry delivers exactly-once | Crash can occur before completion | Idempotent consumer |
| Thinking `@ApplicationModuleListener` alone prevents duplicates | Annotations do not enforce DB invariants | Unique constraints / atomic inbox |
| `if (!exists) insert` without a unique constraint | Race condition creates two records | Enforce at the database |
| Committing `processed_events` before the side effect | Failure after marker skips incomplete work | Put marker and DB side effect in one transaction, or use outbox/reconciliation |
| Catching any unique violation and treating as success | May mask other constraint errors | Classify the exact constraint and verify state |
| Catching exceptions, just logging and returning | Registry can mark listener completed despite failure | Propagate or manage failures explicitly |
| Blocking every event sharing `orderId` | Drops subsequent valid state transitions | Key by invariant/transition |
| Using timestamps to reliably distinguish duplicates | Clock skew, resolution, and retries | Stable `eventId` and business sequence |
| Only testing a single handler invocation | Misses retries, crashes, concurrency | Test repeated runs and actual side effects |
| Sending emails believing DB rollback revokes them | External side effects cannot roll back | Provider idempotency / outbox |
| Using publication ID as default business key | Infrastructure ID does not equal event instance | Stable business/event IDs |
| Putting every `eventId` into metric labels | Exploding cardinality | Keep IDs in logs/traces, low-cardinality labels in metrics |

## 19. Anti-Duplicate Design Checklist for a New Event

Before implementing a new listener, answer sequentially:

1. **What is the event?** Event type, owner, emit conditions, business meaning.
2. **Does each emission have its own ID?** Stable `eventId` across retries; which correlation/version fields are needed?
3. **Can clients/producers send duplicate requests?** How does the source control concurrency?
4. **What invariant does the consumer hold?** One invoice/order or one invoice/transition? One email/notification type?
5. **Which idempotency key reflects the invariant?** Event ID, order ID, composite key, or provider key?
6. **Where is the key enforced?** Unique constraint, atomic insert, proper transaction and isolation.
7. **Is the side effect in the same DB transaction?** If not, use an outbox/provider idempotency/reconciliation.
8. **On retry, what counts as success?** Valid duplicates are no-ops; real errors must be surfaced.
9. **How are publications persisted/recovered?** Actual registry/store configuration and resubmission workflow.
10. **What if events arrive late or out of order?** Are aggregate versions and gap handling needed?
11. **Is it observable?** Duplicate, retry, backlog, latency, and error metrics per consumer.
12. **Which tests prove the guarantee?** Sequential duplicates, concurrency, crash after commit, source rollback, and provider timeouts.

You do not need to deploy both an inbox and extra unique constraints on every consumer. **Choose the simplest protection layer that accurately enforces the invariant and required delivery guarantees**, then prove it with tests.

## 20. Hands-On Exercise: Replaying `OrderConfirmed` Without Creating Two Invoices

**Context:** A Spring Boot application using Spring Modulith with `Orders`, `Billing`, and `Notifications`. `OrderService.confirm` publishes `OrderConfirmed`; `Billing` issues an invoice after commit; `Notifications` sends a confirmation. It must tolerate duplicates from both **request retries** and **publication resubmissions**.

### 20.1. Steps

1. Define an immutable `OrderConfirmed(eventId, orderId, occurredAt, correlationId)` in `Orders`’s API/named interface.
2. Emit the event only when `Orders` validly transitions to `CONFIRMED`; control concurrency via versioning/locking.
3. Write the `Billing` `@ApplicationModuleListener` invoking an idempotent invoice service.
4. Create the `invoices` table with a unique constraint on `order_id` per the exercise invariant.
5. If per-consumer-event deduplication is needed, create `processed_events` with unique `(consumer_name, event_id)`.
6. Write the marker and invoice **in a single transaction** using an idempotent SQL insert or tested equivalent.
7. Write two tests: (a) same `eventId` processed twice; (b) two different `eventId`s with the same `orderId`. Both must yield only one invoice.
8. Add a concurrency test with two threads/transactions proving the unique constraint holds even when both start simultaneously.
9. Configure a persistent Event Publication Registry with recovery/resubmission for your actual Spring Modulith version.
10. Simulate failure before completion after `Billing` commits, then resubmit: no second invoice may be created.
11. Make `Notifications` fail while `Billing` completes: publication/consumer states must remain independent.
12. For the email provider, design an outbox and idempotency key if supported; simulate a timeout after the provider accepted the request.
13. Record `DUPLICATE_NOOP`, retry, and backlog metrics per consumer; log `eventId`/`orderId` for investigations.
14. Write `ApplicationModules.verify()` ensuring `Billing` depends only on `Orders`’s public contract.

### 20.2. Acceptance Criteria

| Criterion | Verification method |
|---|---|
| No extra logical events created when `confirm` is retried | State transition and `PublishedEvents` tests |
| Two concurrent requests do not cause bad source changes | Concurrency, version/conditional update tests |
| Processing the same `eventId` multiple times creates no duplicate invoice | Integration test calling processor repeatedly |
| Two different `eventId`s for the same order create no second invoice | `invoices.order_id` unique constraint |
| Marker is not committed when business operation fails | Processing transaction rollback test |
| Resubmission after crash/uncertain completion does not double side effects | Persistent registry/recovery test |
| `Billing` and `Notifications` complete independently | Fail one listener, verify the other’s outcome |
| Email retries stay within provider guarantees | Idempotency/outbox/mock provider tests |
| Stale events do not revert newer state | `aggregateVersion`/ordering tests if domain needs them |
| Repeatedly retried events are traceable | Logs, metrics, and pending publication alerts |

### Self-Check Questions

1. What is the difference between **business duplicates at the publisher** and **redelivering the same event to a consumer**?
2. Why can `Billing` receive the same `eventId` twice even though `Orders` only published once?
3. How do `eventId`, `orderId`, and publication ID solve different problems?
4. Under what circumstances must two events sharing `orderId` NOT be treated as duplicates?
5. Why is `existsByOrderId` insufficient to guard invariants when two listeners run concurrently?
6. Why must writing the inbox marker and DB side effects sit inside a single transaction?
7. What happens when the email provider already sent the email yet the listener did not record completion?
8. Does the Event Publication Registry replace consumer-side idempotency?
9. Why must genuine errors never be swallowed and returned as “success”?
10. Why can `aggregateVersion` and `eventId` not substitute for each other when handling late events?

## 21. Key Takeaways

**Duplicate events** arise either because the publisher emitted **redundant logical events**, or because the system **redelivered the same event** after timeouts, crashes, retries, or resubmissions. Increasing delivery reliability usually means the system must **tolerate duplicate deliveries**.

In Spring Modulith, combine **publishers emitting only on valid state transitions**, **stable event IDs**, **after-commit listeners**, **Event Publication Registry with persistence/recovery when needed**, and **per-consumer idempotency**. Unique constraints, atomic processed-events/inboxes, and provider idempotency/outboxes address distinct layers of side effects.

**Do not aim for “the listener runs only once”; aim for “business outcomes remain correct even if the listener runs again.”** Prove it by testing sequential duplicates, concurrent executions, failures between commit and completion, source rollbacks, and external side effects.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, and publication/resubmission mechanics.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries and named interfaces for event contracts.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction-phase listeners and `AFTER_COMMIT`.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher`, `@EventListener`, and event dispatch mechanics.
