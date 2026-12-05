# Limitations of Events in Spring Modulith

## 1. Events Reduce Coupling, Not Guarantee Business Workflows by Themselves

In a Spring Modulith application, the `orders` module can publish an `OrderPlaced` event so `notifications`, `reporting`, or `search` react independently. `orders` does not need to call services in those other modules directly. As a result, **source-code coupling decreases** and each module can evolve its features relatively independently.

However, events **do not equate to asynchronous processing, durable delivery, or immediate consistency**. Spring application events are first and foremost an **in-process notification mechanism within an application**. Which thread a listener runs on, when it runs, whether a transaction exists, and whether it retries on failure all depend on the listener type and active configuration.

For example, when an order is created:

- Recording the order and checking credit limits may be **mandatory preconditions before returning a result**.
- Sending a confirmation email or updating a search index can happen **after the order commits**.
- Calling an out-of-process shipping system may require **durable delivery and reconciliation mechanisms**.

These three needs do not necessarily use the same communication style. This lesson's goal is to recognize the **effective boundaries** of application events in Spring Modulith so you can decide when to use events, when to make direct calls, and when to add reliability mechanisms.

## 2. Limitations Around Execution Timing and Transactions

### 2.1. `@EventListener` runs synchronously by default

Suppose the `orders` module exposes an immutable event:

```java
// Public API owned by the orders module
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

A service publishes the event while creating an order:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void place(Order order) {
        orders.save(order);
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.getId(), Instant.now()));
    }
}
```

A plain listener:

```java
@Component
class AuditListener {
    @EventListener
    void on(OrderPlaced event) {
        // If an unhandled RuntimeException is thrown, the publishEvent call may fail.
        auditService.record(event.orderId());
    }
}
```

With default configuration, `@EventListener` runs immediately on the thread calling `publishEvent(...)`; the publish call waits for the listener to finish. If the listener throws an unhandled exception, the exception can propagate back to the event-publishing service. When participating in the open transaction, that failure can cause the order-creation transaction to roll back.

Consequently, **decoupling modules in code does not automatically decouple response latency or failure boundaries**. A slow listener can lengthen requests; a failing listener can impact the event-publishing business operation.

> Note: The above describes default behavior. `ApplicationEventMulticaster` can be configured with a custom executor or error handler, so verify actual configuration before assuming every listener always shares the same thread or every error propagates back.

### 2.2. `@Async` does not solve the commit problem on its own

Merely moving a listener onto another thread with `@Async` lets the listener start **before the publisher's transaction commits**. It may fail to see the new data, read stale state, or cause side effects for an order that subsequently rolls back.

By contrast, `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` registers a listener to run after the transaction commits successfully:

```java
@Component
class OrderNotificationListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notificationService.prepare(event.orderId());
    }
}
```

Key distinctions:

| Mechanism | When the listener is invoked | Main limitation |
| --- | --- | --- |
| Default `@EventListener` | Immediately at publish time, typically in the same thread/transaction | Listener can slow down or break the publisher |
| Standalone `@Async` | On another thread, timing not guaranteed to be post-commit | May run before commit; failures do not auto-roll back publisher |
| `@TransactionalEventListener(AFTER_COMMIT)` | When the publisher's transaction commits successfully | Does not automatically provide async, retries, or durable delivery |
| Spring Modulith `@ApplicationModuleListener` | Async listener, triggered post-commit with its own processing transaction | Runs later, can fail; requires idempotency and an appropriate recovery mechanism |

By default, `@TransactionalEventListener` **does not process events published outside a transaction** unless `fallbackExecution = true` is configured. Conversely, enabling fallback only changes the invocation condition; it does not create a committed transaction.

Additionally, during the `AFTER_COMMIT` phase of a synchronous listener, resources from the just-committed transaction may still be bound to the thread until cleanup. If a listener needs to **write new data**, open a separate transaction—such as `@Transactional(propagation = Propagation.REQUIRES_NEW)`—rather than assuming writes will commit inside an already-finished transaction.

## 3. Events Do Not Guarantee a Shared Transaction Across Modules

Consider the order-creation flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant DB as Database
    participant N as notifications
    C->>O: Create order
    O->>DB: Save order in transaction
    O->>O: publish OrderPlaced
    O->>DB: COMMIT
    O-->>C: Order created
    O-->>N: Post-commit listener
    N->>N: Send email or other work
    Note over N: May succeed late or fail
```

After commit, the order already exists even if sending the email fails. You cannot ask to roll back the order-creation transaction just because a post-commit listener threw an error. Conversely, if the email is sent inside the transaction before commit, the already-sent email **cannot be rolled back** if the database transaction fails.

This is a fundamental limitation: **database transactions do not cover external side effects** such as email, HTTP APIs, message brokers, or payment services merely by publishing an application event.

For business operations requiring immediate results and a unified invariant—such as "never accept an order unless stock can be reserved"—consider a synchronous call or an explicit coordination mechanism within the same transaction boundary. For work allowed to converge eventually, post-commit events are a sound choice.

If an entire workflow spans multiple systems with independent transactions, design explicit states, compensation, and reconciliation (such as a Saga); plain application events do not turn them into a distributed transaction.

## 4. Events Do Not Provide Durability or Exactly-Once Delivery on Their Own

### 4.1. Lost events and incomplete processing

A successful `publishEvent(...)` call only confirms the publisher invoked the application's event dispatch mechanism. When listeners run post-commit or asynchronously, the application can crash in the gap where **the database has committed but listeners have not finished processing**.

Spring Modulith provides the **Event Publication Registry** to track event publications to supported transactional listeners once an appropriate publication storage backend is integrated and configured. Incomplete records can be reprocessed according to the configured/operational recovery mechanism. However:

- The registry **does not automatically protect arbitrary `@EventListener` methods**; verify whether your listener type is tracked.
- Durability depends on your actual **publication store, transactions, and configuration**. Do not assume recovery exists merely because you added the Spring Modulith library.
- Republishing incomplete records requires **policies, schedules, or trigger configuration** suited to your version; never assume the system retries infinitely on its own.
- The registry tracks **publication processing status**, not proof that external side effects occurred strictly once.

For example, a listener might call an email API successfully and crash **before marking the publication complete**. On replay, the same email may be sent a second time.

### 4.2. Listeners must be designed to be idempotent

**Idempotency** means processing the same event multiple times yields the same business outcome as processing it once. Events should carry a stable identifier such as `eventId`, and listeners must keep that identifier unchanged across retries.

An update like "set order status to `CONFIRMED`" is inherently more idempotent than "increment confirmation counter by 1." For database writes, use a unique key on `event_id` or combine a business key with an upsert/insert-if-absent operation.

```sql
-- PostgreSQL example: each event is recorded at most once here.
CREATE TABLE processed_order_event (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO processed_order_event(event_id)
VALUES (:event_id)
ON CONFLICT (event_id) DO NOTHING;
```

This SQL pattern only prevents duplicate recording **within that database**, and must share the same transaction as the business state change. If the listener also sends email, charges payments, or calls HTTP APIs, add **provider-supported idempotency keys**, task state tracking, or reconciliation workflows. You cannot achieve "exactly once" for every external side effect with just a processed-events table.

Design under the assumption that **events may be redelivered** rather than expecting every event to run strictly once.

## 5. Events Do Not Guarantee Ordering, Timing, or Progress

In a synchronous flow, listener invocation order can sometimes be tuned with `@Order`. However, that provides no ordering guarantee across asynchronous listeners, multiple transactions, multiple instances, or retries.

Consider two events for the same order:

1. `OrderPlaced(orderId)`.
2. `OrderCancelled(orderId)`.

If a search-index-updating listener runs concurrently, the cancellation event might be processed before the creation event; a late retry of `OrderPlaced` could revert the index back to a stale state.

Common safeguards:

- Attach a **monotonically increasing per-aggregate version** or latest state to the event; only apply events newer than the already-processed state.
- During processing, **re-read current state from the authoritative source** when source data allows.
- For action sequences requiring strict order, use **a coordinator or a queue enforcing ordering per business key**.

Async events also have no fixed completion deadline. Executors can fill up, threads can block, databases can lock, or a listener depending on an external system can stall. Therefore, configure resource bounds, timeouts, retry/backoff policies, and backlog alerts. **`@Async` only moves work to another execution mechanism; it does not create infinite processing capacity.**

## 6. Events Remain a Dependency Contract Between Modules

Publishers do not know specific listeners, yet **all listeners still depend on the event's meaning and structure**. Renaming fields, dropping fields, or changing the meaning of `OrderPlaced` can break multiple modules simultaneously. The independence gained is reduced direct coupling to implementations, not zero dependency.

Treat events as **public integration contracts**:

- Name them after **business facts that occurred**, such as `OrderPlaced` or `PaymentCaptured`; avoid imperative names like `SendEmailNow` when announcing an event.
- Pass small, immutable data such as `eventId`, `orderId`, publish timestamp, and essential business fields. Avoid passing raw JPA entities, transaction-managed objects, or lazy-loaded references.
- Specify clearly **when the event is published**, what "placed" exactly means, when it counts as committed, whether it can repeat, and how late it may be processed.
- When persisting and replaying events, account for **payload version compatibility**, serializers, and older records still sitting in the registry.
- Limit sensitive information in payloads and logs; events may later be persisted or exported to external systems.

For instance, a `notifications` module that only needs `orderId` should not depend on `orders`'s entire internal `Order` object. When extra data is genuinely needed, choose intentionally between carrying a sufficient snapshot in the event and querying a deliberate public API.

## 7. Multiple Listeners Do Not Form an Atomic Workflow

Suppose three independent listeners subscribe to `OrderPlaced`:

| Listener | Possible outcome |
| --- | --- |
| `notifications` | Email sent successfully |
| `search` | Index update failed |
| `analytics` | Report updated successfully, though slowly |

This is a valid state in a post-commit system: **some side effects succeed while others are pending or failing**. Events do not force all listeners to succeed or roll back together.

When a step depends on the previous step's result—for example, creating a shipment only **after** payment succeeds—never expect two listeners on the same event to enforce that ordering implicitly. Model intermediate events like `PaymentCaptured`, or move the workflow into an explicit orchestrator/state machine with clear state and error handling.

Spring Modulith helps maintain clean module boundaries, yet workflow consistency remains a business design responsibility.

## 8. Deciding Which Communication Approach to Use

| Requirement | Usually suitable approach | What to control |
| --- | --- | --- |
| Need immediate result to accept/reject transaction | Synchronous call via an explicit module API | Transactions and runtime coupling |
| In-process notification, acceptable inside transaction | Default `@EventListener` | Slow or failing listener impacts publisher |
| Post-commit secondary work inside a Modulith app | `@ApplicationModuleListener` or suitable transactional listener | Event Publication Registry, idempotency, retries, monitoring |
| Cross-application/instance communication needing durability and independent scaling | Message broker and/or transactional outbox with separate consumers | Delivery semantics, duplicates, schemas, ordering, operations |
| Long-running workflow across transactions/systems | Orchestration/Saga with state and compensation | Progress, timeouts, retries, partial failures |

Note: an event published in one application instance does not automatically appear in all other instances. If multiple instances must coordinate work distribution, design appropriate distribution, ownership, and concurrency controls. `ApplicationEventPublisher` **is not an inter-process message broker**.

## 9. Example of Controlled `@ApplicationModuleListener` Usage

For updating a search index after order placement, the `search` module can receive `OrderPlaced` via its own listener:

```java
@Component
class OrderSearchListener {
    private final OrderSearchIndex index;

    OrderSearchListener(OrderSearchIndex index) {
        this.index = index;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // upsert by orderId: re-running the same event creates no duplicate records.
        index.upsert(event.orderId());
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's convenience annotation combining post-commit handling, async execution, and a separate transaction for the listener. This snippet assumes `index.upsert(...)` is already designed to be idempotent, while publication storage, retry configuration, and recovery depend on the actual system setup.

You should be able to answer these operational questions before shipping a listener to production:

1. **If the publisher rolls back:** is the listener skipped?
2. **If the listener fails post-commit:** what detects the incomplete publication, and who/what triggers reprocessing and when?
3. **If processed twice:** do internal data and external systems preserve valid state?
4. **If multiple events arrive out of order:** are there version/state checks preventing stale data from overwriting newer data?
5. **If backlogs grow:** are there queue/backlog metrics, executor bounds, timeouts, and alerts?
6. **If the application restarts:** is recovery enabled and verified against a real storage backend?

## 10. High-Value Tests to Write

A test verifying only that `publishEvent(...)` was called **does not prove** a reliable event path. In Spring Modulith practice, prioritize integration scenarios such as:

| Scenario | What to verify |
| --- | --- |
| Order creation transaction rolls back | `AFTER_COMMIT` listener produces no side effects |
| Order creation commits, post-commit listener fails | Order stays persisted; error is observed/recorded for handling |
| Same event delivered twice | No unintended duplicate business outcomes |
| Listener is slow or executor saturates | System does not exhaust resources; latency/backlog is measurable |
| Restart while publications remain incomplete | Detected and recovered per actual configuration |
| `OrderCancelled` processed before `OrderPlaced` | Final state is not wrongly overwritten |
| Publisher emits outside a transaction | Transactional listener behavior matches design without silent drops |

Use Spring Modulith module tests combined with integration tests against a real database or production-like environment to verify transactions and the registry. Monitor incomplete publication counts, retry counts, age of oldest event, listener latency, and errors by `eventId`/`orderId`; isolated logs alone cannot replace backlog monitoring.

## 11. Applied Scenario

An e-commerce system wants to do three things when a customer places an order: **reserve inventory**, **send an email**, and **sync search data**.

- If "successful inventory reservation" is a precondition for accepting the order, handle that requirement via a synchronous contract or an explicit stateful reservation workflow. Never just emit `OrderPlaced` and return success before knowing the reservation outcome.
- After the order commits, publish `OrderPlaced` so `notifications` and `search` react independently. Both listeners can use `@ApplicationModuleListener` with an appropriately configured Event Publication Registry.
- Both listeners must tolerate **duplicate delivery, latency, out-of-order arrival, or failures**. External email/APIs specifically require idempotency keys or reconciliation based on the receiving system's capabilities.
- If a few seconds of delay in updating the search index is acceptable, that is intentional **eventual consistency**. UIs/APIs must represent state accurately instead of implicitly assuming all projections are immediately synced upon returning HTTP 200.

The key takeaway is that **events decouple inter-module communication, whereas processing reliability must be explicitly designed and verified**. Choosing the right transaction boundaries, listeners, recovery mechanisms, and consistency guarantees lets you benefit from Spring Modulith without introducing subtle production failures.
