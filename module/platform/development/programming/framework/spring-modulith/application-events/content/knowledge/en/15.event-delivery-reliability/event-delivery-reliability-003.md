# Exactly-once and the Limits of Event Delivery Guarantees in Spring Modulith

## 1. Why Understand Exactly-Once Before Designing a System?

In a Spring Boot application following **Spring Modulith** architecture, the `orders` module publishes an `OrderPlaced` event after creating an order. The `inventory` module receives the event to reserve stock, `billing` receives it to create a payment request, and `notifications` can send a confirmation email.

A realistic scenario:

1. `orders` commits the order successfully.
2. `inventory` receives `OrderPlaced` and commits the stock reservation.
3. The application fails or does not manage to record that the listener publication is completed.
4. During recovery, the same event is redelivered to the inventory listener.

If the inventory handler deducts stock every time it receives the event, a single order gets reserved twice. Yet if the system **never retries**, an event lost before the listener runs can leave the order unreserved forever. This is the core trade-off between **not losing work** and **not repeating work**.

In the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, this lesson explains the exact limits of an “exactly-once” promise: publishers, after-commit listeners, the Event Publication Registry, retries, testing, and observability can collaborate to raise reliability, but **one should not equate a single annotation or registry with end-to-end exactly-once**.

> **Practical principle:** Design the system to **tolerate event redelivery**, while using transactions and business keys so that **critical side effects are not invalidly executed twice**.

## 2. Three Levels Often Lumped Together as "Exactly-Once"

Before discussing event delivery guarantees, define **what is being counted**.

| Level | Question | Example |
| --- | --- | --- |
| **Delivery (event delivery)** | How many times can a listener **observe** an event? | `InventoryListener` is invoked twice with the same `eventId` |
| **Processing (handler execution)** | How many times is the event handling logic **run**? | Handler starts, fails, then runs again after restart |
| **Business effect (business side effect)** | How many times is a meaningful change **committed or emitted externally**? | Only one valid reservation exists for order `O1` |

An event may be **delivered twice**, the handler may be **executed twice**, yet both executions check state so they **create only one reservation**. This is an **idempotent/effectively-once business effect** guarantee within a clearly defined business scope.

Conversely, even if a framework guarantees a message record is transferred once at a specific layer, the consumer can still write data multiple times due to application-layer retries, logic bugs, or another business command. Always specify the **boundary, failure model, and participating systems** when using the term “exactly-once”.

### 2.1. Three Common Delivery Semantics

| Semantics | Desired property | Risk or limitation |
| --- | --- | --- |
| **At-most-once** | Does not intentionally redeliver the same message after error; at most one delivery per model | Can lose events/work if failure happens before completion |
| **At-least-once** | Keeps redelivering until valid acknowledgement is received, while infrastructure operates and policy applies | Can deliver duplicates; requires idempotency |
| **Exactly-once** | A task or outcome is counted exactly once within a **specified scope** | Very difficult/impossible to assert globally from event delivery alone; usually needs atomic transactions and coordination across parties |

These terms describe **design goals**, not default features of `ApplicationEventPublisher`. An at-least-once mechanism still cannot guarantee infinite progress if retries are disabled, malformed events go unhandled, or the system never recovers.

## 3. Why "Receive Once" and "Execute Once" Are Different

The most dangerous failure usually lies **after the side effect succeeds but before completion is recorded**.

```mermaid
sequenceDiagram
    participant O as Orders publisher
    participant R as Publication Registry
    participant I as Inventory listener
    participant D as Inventory database
    O->>R: Record publication for OrderPlaced(E1, O1)
    O-->>O: Commit order
    R-->>I: Deliver E1 (attempt 1)
    I->>D: Create reservation O1 and commit
    D-->>I: Commit succeeded
    Note over I,R: Crash before recording publication completion
    R-->>I: Recover and redeliver E1 (attempt 2)
    I->>D: Check processed key / reservation
    D-->>I: Already processed, do not create new reservation
    I-->>R: Record completion
```

The diagram assumes a durable registry and a configured reprocessing mechanism for outstanding publications. The `Event Publication Registry` does not automatically guarantee every retry across all versions or configurations.

Consider two recording orders:

- **Record "processed" before doing business work:** if the application crashes after recording the marker but before reserving stock, the next attempt sees the marker and skips → **side effect may be lost**.
- **Do business work first, record "processed" afterward:** if it crashes between the two steps, the next attempt does the business work again → **side effect may be duplicated**.

If both operations sit **in the same database transaction** and commit/roll back together, the gap between them **within that database** is eliminated. However, confirming the publication in the registry, sending an email, or calling a broker introduces a **separate commit boundary**, so guarantee scopes must still be checked.

## 4. Internal Spring Events Are Not a Durable Queue by Themselves

`ApplicationEventPublisher.publishEvent(...)` publishes an application event to Spring’s event mechanism inside the `ApplicationContext`. In typical setups, a synchronous `@EventListener` is invoked directly on the publisher’s path.

Example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = repository.save(Order.from(command));
    publisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(),
        order.getId(),
        clock.instant()
    ));
}
```

`Order`, `repository`, and `command` are illustrative application types. This snippet **does not prove** that the listener ran after commit, that the publication was durably saved, or that failed deliveries will be replayed.

Comparison of listener styles:

| Listener type | Typical timing | Automatically stores publication for recovery? |
| --- | --- | --- |
| Standard `@EventListener` | Usually synchronous on publish with default multicaster | Not by default |
| Standard `ApplicationListener<E>` | Follows multicaster dispatch, synchronous by default | Not by default |
| `@TransactionalEventListener(AFTER_COMMIT)` | After publisher transaction commits | Not via annotation alone; requires suitable registry/storage |
| `@ApplicationModuleListener` | After commit, asynchronous, separate transaction per Spring Modulith config | Can be tracked by Event Publication Registry **when properly integrated and configured** |

An after-commit listener avoids acting on rolled-back orders, but **does not solve all** post-commit failures. If the application stops before the listener runs, an in-memory-only event may have no basis for recovery.

## 5. Event Publication Registry Guarantees: Value and Limits

Spring Modulith provides the **Event Publication Registry** to track publications targeting eligible transactional event listeners. When backed by a durable storage implementation and configured properly, the registry can persist the publication inside the source business transaction, then mark it completed after the listener finishes.

This gives the application a foundation to detect outstanding work and reprocess it under a recovery policy.

```mermaid
flowchart TB
    A["Order + event created<br/>in publisher transaction"] --> B{"Publisher commits?"}
    B -->|"Rollback"| C["Do not process event under AFTER_COMMIT"]
    B -->|"Commit"| D["Publication exists<br/>if registry persisted in transaction"]
    D --> E["Listener processes in separate transaction"]
    E --> F{"Processing succeeded?"}
    F -->|"Yes"| G["Registry records completion"]
    F -->|"No"| H["Publication incomplete"]
    H --> I["Monitor, recover, or retry per config"]
    I --> E
```

**What must NOT be inferred automatically from the registry:**

1. Not every standard `@EventListener` gets persisted publications and recovery.
2. Adding a dependency or annotation does not automatically provide durable storage, tailored retry schedules, or restart recovery.
3. Publications can be tracked **per listener**: one listener succeeding does not mean other listeners succeeded.
4. The registry tracks **event delivery paths to listeners**, not whether an order’s reservation or payment is valid.
5. The registry does not turn two databases or a database plus broker/email into **an atomic distributed transaction**.
6. A listener that committed business changes before marking publication completion can still be re-invoked. **Listener idempotency is essential.**

**Support scope, table/schema initialization, scanning/recovery mechanics, and retry policies** must be verified against your specific Spring Modulith version and storage backend. Do not describe the registry as an unconditional exactly-once promise.

## 6. Immutable Events and Stable Identities Are the Foundation

Designing events as **immutable value contracts** lets retries reuse the exact same business data:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

Field roles:

- `eventId` identifies a **single business event emission**, useful for consumer-side deduplication. Retrying **the same event** must preserve this ID.
- `orderId` identifies **the order**; multiple event types can share the same `orderId`. Use it to enforce a business rule like “one order has at most one active reservation” if that fits the domain.
- `occurredAt` is the business timestamp set by the publisher, **not** the listener retry time and not necessarily the commit timestamp.

The application-defined `eventId` need not match the registry’s internal publication record ID. Nor should the event payload embed full mutable JPA entities; passing mutable entities in events can cause the same reference to expose different data across executions.

### 6.1. Publishing Events Across Module Boundaries

For instance, `OrderPlaced` lives in `orders.events`, declared as a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

And the `inventory` module may depend only on the event API:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Thus the consumer does not need access to `orders.internal.OrderRepository` or `OrderEntity`. **Dependency boundaries are an architectural guarantee**; they do not create at-least-once or exactly-once guarantees on their own.

## 7. Designing an Idempotent Consumer in a Single Transaction

A pragmatic pattern for achieving **single business side effects within the consumer’s database** includes:

1. The event carries a stable identifier key.
2. Each consumer records a processed marker with a **unique constraint**.
3. Recording the marker and applying the business change happen **in the same transaction**.
4. If the transaction rolls back, neither the marker nor the business change is saved.
5. On retry, the handler reads/writes data atomically and exits safely if the event was already processed.

Illustrative PostgreSQL example:

```sql
-- The inventory module owns these tables.
CREATE TABLE inventory_consumed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id UUID PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    reserved_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

The two keys serve distinct purposes:

- `(consumer_name, event_id)` prevents repeated handling of **the same event by the same consumer**.
- `order_id` in `inventory_reservations` enforces a domain rule in this example: **at most one reservation per order**. If an order can validly reserve stock across multiple attempts, extend the key with `reservationAttemptId` or another domain rule.

In PostgreSQL, one atomic way to claim event processing is:

```sql
INSERT INTO inventory_consumed_events
    (consumer_name, event_id, order_id, processed_at)
VALUES
    (:consumerName, :eventId, :orderId, CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

If the inserted row count is `1`, this transaction claimed the event; if `0`, the key already exists and the handler can treat **this event** as already processed. Crucially, the query leverages the database’s unique constraint, instead of:

```java
// Anti-pattern under multiple threads/instances:
if (!repository.existsByEventId(eventId)) {
    repository.save(new ProcessedEvent(eventId));
}
```

Two threads can both see `exists = false` and both proceed to process. A unique constraint and conflict handling provide real protection at the database boundary.

### 7.1. Listener and Service: Explicit Transaction Design

Spring Modulith provides `@ApplicationModuleListener` to receive events after commit, asynchronously, with a dedicated transaction when configured properly:

```java
// inventory/internal/OrderPlacedHandler.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedHandler {

    private final InventoryReservationService reservations;

    OrderPlacedHandler(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event.eventId(), event.orderId());
    }
}
```

The business service **joins the listener’s active transaction**:

```java
// inventory/internal/InventoryReservationService.java (sketch)
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryReservationService {

    private final ConsumedEventStore consumedEvents;
    private final ReservationStore reservationStore;

    InventoryReservationService(
            ConsumedEventStore consumedEvents,
            ReservationStore reservationStore) {
        this.consumedEvents = consumedEvents;
        this.reservationStore = reservationStore;
    }

    @Transactional // Default REQUIRED: joins the listener transaction.
    public void reserveOnce(UUID eventId, UUID orderId) {
        if (!consumedEvents.insertIfAbsent(
                "inventory-order-placed", eventId, orderId)) {
            return;  // Same event already processed for this consumer.
        }

        // Must use business constraints, uniqueness/locking, and atomic
        // inventory updates in the same transaction.
        reservationStore.reserveOrderIfAbsent(orderId);
    }
}
```

This is an **application sketch**: `ConsumedEventStore`, `ReservationStore`, and `insertIfAbsent` / `reserveOrderIfAbsent` are project-implemented types, not built-in Spring Modulith APIs. The example also assumes deduplication and reservation share the same database and a single transaction manager governs both writes.

If `reserveOrderIfAbsent` fails with an exception causing a rollback, the processed marker must **also roll back** so retries still have a chance to succeed. Do not catch the exception and commit the processed marker while the reservation failed, unless that represents an **intentional, explicitly persisted** business failure state.

If `reserveOrderIfAbsent` finds a valid reservation already exists, marking the event processed may be appropriate—provided you verify **that reservation matches the expected status, order, and attempt**. Never assume “any row with the same order ID” equals success.

### 7.2. Why Not Open Separate Transactions per Statement?

The following design creates a dangerous gap:

```text
Transaction A: write processed_event then COMMIT
Application crashes
Transaction B: did not create reservation yet
Retry sees processed_event already exists -> skips
```

Place the deduplication marker and business update **in the same transaction**. If you must write across **two different databases** or call an external HTTP service, a local transaction is no longer atomic across them; use solutions like an outbox, stateful workflow, or compensation.

### 7.3. Contention Across Multiple Workers

In multi-instance deployments, `synchronized` or a `ConcurrentHashMap` only protects memory inside a single JVM. Listeners on two nodes can still process the same event concurrently. Database unique constraints, isolation/locking, or atomic conditional updates protect shared state.

Some databases throw duplicate-key errors; others support `ON CONFLICT DO NOTHING` or `MERGE` under specific conditions. When choosing optimistic locking, retry the **entire transaction** on conflict; never emit non-database side effects before the transaction is confirmed committed.

## 8. Exactly-Once Is the Scope of One Transaction, Not a System-Wide Label

With the deduplication and reservation pattern above, we can state a **conditional** guarantee:

> *Within the scope of the inventory database transaction, with tested keys/constraints and business rules, reprocessing the same event does not create a second valid reservation.*

Do not turn that sentence into:

> *The entire system receives, executes, writes to databases, sends emails, pushes to Kafka, and updates all services exactly once.*

Those are different scopes with different commit points and acknowledgement mechanisms.

For example, the `billing` module may receive the same `OrderPlaced` and process it once against its own data. A flag `eventId=E1 processed` **in inventory** must not cause `billing` to skip its legitimate work. If using a shared dedup table, the key must distinguish **consumer/subscriber or side effect**.

Likewise, one event can legitimately trigger **two different side effects** inside the same module; the design must specify whether they commit together or track independent states. Never treat an in-memory `eventId` as a global lock coordinating all business workflows.

## 9. Failures Outside the Database: Email, HTTP, Brokers, and Dual-Write

Consider a listener that executes:

```java
@Transactional
public void on(OrderPlaced event) {
    reservations.reserveForOrder(event.orderId());
    emailSender.sendConfirmation(event.orderId());
}
```

If the email is sent and the database rolls back, the customer may receive confirmation for a non-existent reservation. Conversely, if the database commits and email sending fails, the reservation exists but the notification is missing.

**A SQL transaction cannot roll back an email, HTTP request, or broker message** merely because those operations were called inside a `@Transactional` method.

### 9.1. Outbox and Relay

One option for integration side effects is storing an outbox record in the same transaction as the business change:

```mermaid
flowchart LR
    H["Consumer processes OrderPlaced"] --> T["Single DB transaction"]
    T --> R[("Inventory reservation")]
    T --> D[("Processed-event marker")]
    T --> O[("Notification outbox")]
    O --> L["Relay runs after commit"]
    L --> M["Email provider / broker"]
```

When the transaction commits, the reservation, event marker, and outbox row are persisted together. A relay sends messages from the outbox, records results, or retries on errors. This closes the gap where “database committed but **no trace of what needed to be sent remains**”, provided the outbox shares the transaction.

However, this can still happen:

```text
Relay sends message.
Broker/email provider receives and processes it.
Relay loses connection before receiving/recording confirmation.
Relay tries sending again.
```

Broker consumers or external providers need a deduplication/idempotency strategy if duplicate side effects must be avoided. For email, some providers do not support reliable idempotency keys; in such cases **you cannot strictly guarantee sending only one email** across all network faults and crashes.

### 9.2. What Scope Does Broker "Exactly-Once" Cover?

Some brokers and stream-processing frameworks offer transactional produce, idempotent producers, or exactly-once processing for **a specific pipeline**. For instance, a transactional stream-processing setup can atomically tie writing output and updating consumer offsets **within the broker infrastructure**.

However, those guarantees **do not automatically span an external database**, a REST call to a bank, stock deduction in another service, or sent emails. Read the exact scope of the technology you use, verify configuration, and test failures at **boundaries outside the broker’s transaction system**.

Ask: *Which record commits atomically with which other record? Who is responsible for detecting retries? What happens if the receiver performed the action but failed to send back confirmation?*

## 10. Preserve Identity on Retries, Without Erasing New Business Events

For the same `OrderPlaced(E1, O1)`:

```text
Delivery #1: eventId=E1, orderId=O1
Delivery #2: eventId=E1, orderId=O1  // retry/replay of same event
Delivery #3: eventId=E1, orderId=O1  // still the original event
```

Do not generate a new `eventId` every time a listener retries. A new ID causes `eventId`-based deduplication to treat it as a fresh event, risking duplicate side effects.

However, if a **genuinely new business event** later occurs for the same order, it needs its own ID and must follow domain rules:

```text
OrderPlaced(E1, O1)       // order placed
PaymentAuthorized(E2, O1) // payment authorized
OrderCancelled(E3, O1)    // order cancelled
```

The same `orderId` does not mean these three events are duplicates. Separate **event-level deduplication** from **order-level business invariants**, especially when an order can undergo multiple payment attempts or multiple valid reservations over time.

## 11. Failure Matrix: What Happens and Where to Control It?

A reliability design must answer for **specific failure points**, not merely claim “the system has retries”.

| Failure point | Possible situation | Appropriate defense |
| --- | --- | --- |
| Publisher transaction rolls back before commit | Event published in JVM but business state did not commit | `AFTER_COMMIT` listener, avoid side effects on source rollback |
| Publisher commits, JVM stops before listener receives | Source business data saved; listener work undone | Durable registry and configured/tested replay mechanism |
| Listener receives event then crashes before writing data | Publication remains incomplete | Retries and separate transaction to try again |
| Listener writes dedup marker then crashes before reservation, **two separate transactions** | Processed marker exists, reservation missing | Put dedup marker and reservation in the same transaction |
| Listener commits reservation but completion marker fails to write | Publication may be redelivered | Idempotency by event/business key |
| Two instances process the same event concurrently | Contention on marker/business writes | Unique constraints, locking, and proper transaction retries |
| Different event type sharing `orderId` | May be the next valid business event | Distinguish event ID/type and business state machine |
| Broker accepts message but producer loses confirmation | Producer/relay may resend | Outbox, idempotent consumer, or provider-supported request keys |
| Old event schema replayed after upgrade | Serializer or handler cannot read payload | Compatibility tests, versioning/migration plan |
| Poison event always fails validation | Infinite retries make no progress | Error classification, limits, manual handling path, and alerts |

### 11.1. Distinguish Transient vs. Permanent Errors

Transient errors like database connection timeouts or deadlocks suit bounded retries with backoff. Errors from **broken contracts**, missing required fields, or business rule violations are rarely fixed by repeating the exact same invocation forever.

A retry policy should specify:

- **When to retry?** Recoverable infrastructure errors; concurrency conflicts needing full transaction retry.
- **How many times, at what intervals?** Counts and schedules matching load capacity, optionally with jitter to avoid thundering herds.
- **What when limits are exhausted?** Keep incomplete publication markers or route to an inspectable failure flow; do not silently drop critical events.
- **Who intervenes?** Operators, dashboards, and a replay procedure after fixing root causes.
- **Are duplicate side effects controlled?** Retries are safe only when consumers tolerate re-execution.

To prevent misunderstanding: the Event Publication Registry helps detect incomplete publications; **rescheduling and retry execution** depend on your Spring Modulith version and application configuration. Do not assume dead-letter queues or exponential backoff appear automatically just from using Spring Modulith.

## 12. Testing Guarantees: Beyond Observing One Listener Call

Proper testing must **intentionally inject failures** across transaction boundaries. Unit tests verify idempotency logic; integration tests verify databases/transactions; recovery tests verify durable publications; end-to-end tests verify external systems receive and handle contracts properly.

### 12.1. A Logic-Level Idempotency Test

The small example below uses a fake collection to illustrate “same event invoked again without adding extra results”. It **does not replace database unique constraints** across threads/instances:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class IdempotentEffectTest {

    static class FakeReservationHandler {
        private final Set<UUID> processed = new HashSet<>();
        private final Set<UUID> reservedOrders = new HashSet<>();

        void on(UUID eventId, UUID orderId) {
            if (processed.add(eventId)) {
                reservedOrders.add(orderId);
            }
        }

        int reservationCount() {
            return reservedOrders.size();
        }
    }

    @Test
    void duplicateDeliveryDoesNotDuplicateReservation() {
        var handler = new FakeReservationHandler();
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        handler.on(eventId, orderId);
        handler.on(eventId, orderId); // Redeliver the same event.

        assertEquals(1, handler.reservationCount());
    }
}
```

This unit test only proves **a property of a single-threaded fake**. It does not test transaction rollbacks, crashes, database concurrency, or lost publication markers. Production code must use durable persistence and safe transactions as in section 7.

### 12.2. Integration / Failure-Injection Test Matrix

| Test scenario | Evidence to verify |
| --- | --- |
| Order commits and listener succeeds | Exactly one valid reservation exists and publication is marked completed |
| Publisher rolls back after publishing | `AFTER_COMMIT` listener does not reserve stock; publication inside source transaction is not committed |
| Simulated crash after publisher commit, before handler | Publication persists and can be recovered per config |
| Simulated crash after consumer commit, before completion | On replay, reservation count does not increase |
| Same event redelivered 2–10 times | No extra business side effects despite multiple handler invocations |
| Two workers receive `E1` simultaneously | Only one creates a valid reservation; conflicts are handled deliberately |
| Two different events for the same order | Matches state machine and business invariants, not just duplicate IDs |
| Listener encounters transient error then recovers | Publication is detected, reprocessed, and completed |
| Listener encounters permanent error | No mindless infinite retry; alerts and intervention workflow exist |
| Event/serializer upgrade while old publications remain | Old data recovers cleanly or has tested migrations |
| Lost broker confirmation after broker accepted | Producer/relay can resend; consumer does not double side effects |

In `@TransactionalEventListener(AFTER_COMMIT)` tests, the source transaction **must actually commit** to verify the listener runs. A Spring test annotated with `@Transactional` that auto-rolls back at the end usually **will not trigger** `AFTER_COMMIT` listeners. Use non-transactional tests or explicitly commit via `TransactionTemplate`, `TestTransaction`, or explicit transaction boundaries.

For asynchronous `@ApplicationModuleListener`, tests must await observable conditions/testing utilities rather than using a fixed `Thread.sleep(...)` as proof that all listeners finished.

### 12.3. Test Module Boundaries Separately

Spring Modulith can verify module dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void onlyUsePublishedInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architecture tests catch improper module API imports, but **do not verify exactly-once**, transactions, or crash recovery. Both test groups complement each other.

## 13. Observability: What to Measure to Know Retries Work

A system cannot be called reliable if work gets stuck silently. Metrics and logs should align with **publications, consumers, and side effects**.

| Data to observe | Question answered |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `consumerName` | Which event, entity, and consumer is processing? |
| Incomplete publication count | How much work still needs recovery? |
| Oldest incomplete publication age | Is any event stuck beyond acceptable thresholds? |
| Retry count and error categories | Are retries resolving errors or looping endlessly? |
| Suppressed duplicate rate | Frequency of redeliveries and idempotency effectiveness? |
| Unique conflict / deadlock counts | Is there contention or concurrency tuning needed? |
| Latency from publisher commit to consumer commit | Degree of eventual consistency lag? |
| Overdue business states | Are any orders still missing reservations/payments? |
| Outbox backlog and unsent duration | Are external side effects stalled or congested? |

Use structured logging, tracing, and Micrometer metrics where appropriate. Do not log full JPA entities, tokens, or sensitive payloads merely to track retries. A business `correlationId` should stay stable across the workflow; an infrastructure trace ID may change across re-executions.

For example, alert when an incomplete publication exceeds a business-defined age threshold or when retries fail to drain the incomplete publication backlog. The **"published" metric** alone does not prove consumers committed side effects.

## 14. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| “Spring Modulith guarantees exactly-once for all events.” | No such global guarantee exists from the framework alone; define boundaries and configuration |
| “Using `@ApplicationModuleListener` means never receiving duplicates.” | After-commit execution and separate transactions do not eliminate all failure windows or replays |
| “The registry persisting an event means the listener finished.” | The publication may still be incomplete; the registry tracks delivery state per listener |
| “Retries can be enabled without designing the consumer.” | Retries can double side effects if the handler is not idempotent |
| “Storing `eventId` in a `Set` is enough across nodes.” | An in-heap `Set` is lost on restart and does not protect multiple instances |
| “Saving the processed marker first prevents duplicates.” | If the marker commits before business logic, crashing in between loses work |
| “Writing business data first, processed marker second is safe.” | If the two steps are in separate transactions, crashing in between causes duplicates |
| “One consumer processing the event means others don’t need to.” | Each listener has its own side effects and publication state |
| “Sending to Kafka inside `@Transactional` makes DB and broker atomic.” | SQL transactions do not span brokers; use outbox/integration design |
| “Broker exactly-once applies to email and HTTP.” | Broker guarantees are usually confined to broker/stream transactions |
| “Assign a new `eventId` on retry for easier debugging.” | Breaks recognition of the same event; preserve the original ID |
| “One reservation record is enough without checking status.” | Business/attempt rules and valid state transitions are still required |

## 15. Checklist for Choosing the Right Guarantee

1. **State the goal clearly:** do you need zero lost publications, zero duplicate deliveries, or zero duplicate *side effects*?
2. **Define transaction boundaries:** which changes commit together and which sit in separate transactions?
3. **Choose the listener with the right semantics:** synchronous, after-commit, or `@ApplicationModuleListener` depending on business invariants.
4. **Configure publication tracking:** use durable storage for the Event Publication Registry when restart recovery is required; verify integration conditions and real retry behavior.
5. **Design immutable events:** `eventId`, business IDs, and business timestamps stay stable across redeliveries.
6. **Protect the consumer:** deduplicate atomically with a unique constraint, update business state in the same transaction, and key per consumer.
7. **Handle multiple instances:** test unique conflicts, locking, timeouts, deadlocks, and full-transaction retries.
8. **Control external integrations:** outbox/externalization, ack mechanisms, receiver idempotency, and error handling paths.
9. **Manage event lifecycle:** event schemas/versions, outstanding publications, and post-deploy replayability.
10. **Observe and inject faults:** backlog, latency, retry, and duplicate metrics; rehearse crashes before and after every commit boundary.

### Case Study Exercise

The system emits `OrderPlaced(E1, O1)` inside the `orders` transaction. `inventory` uses `@ApplicationModuleListener` and the Event Publication Registry persists publications durably. After the inventory database commits the reservation, the application is stopped before the registry marks completion.

Analyze:

1. Upon restart, how many times might `E1` be delivered, and why is this not a violation when replay is enabled?
2. Which unique keys should the dedup and reservation tables use so retries remain correct?
3. Why is writing the processed event and writing the reservation in two separate transactions dangerous?
4. If a confirmation email must be sent after reserving stock, why does the inventory transaction alone not guarantee the email is sent once?
5. For an integration event relayed to a broker, sketch the failure sequence “broker received, relay did not record ack” and describe how the external consumer prevents duplicates.

**Remember:** In application-event systems, **deliver once, process once, and produce one business side effect** are distinct promises. Spring Modulith helps decouple modules and track publications when properly configured; it does not eliminate failure windows across multiple transactions. A reliable design typically chooses **recoverable at-least-once delivery**, combined with immutable events, **atomic consumer idempotency**, an outbox for external systems, fault testing, and backlog observability. That is how you achieve “once” semantics for **defined business invariants**, instead of promising unconditional end-to-end exactly-once.
