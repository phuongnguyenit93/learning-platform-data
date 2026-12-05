# Events in Transactions with Spring Modulith

## 1. Core Problem: Publishing an Event Does Not Mean Committing

When an order is placed successfully, the `order` module needs to persist the order and announce the `OrderPlaced` fact to interested modules. The `inventory` module can reserve stock, `notification` sends an acknowledgment email, and `analytics` records statistics. **Application events** prevent the publisher from depending directly on the implementations of its consumers.

However, calling `ApplicationEventPublisher.publishEvent(event)` and **committing a transaction** are two separate actions. If an event is published while a transaction is open, the publishing code can still throw an exception or be rolled back after that call. A listener that handles the event too early may execute side effects for an order that **was never committed**.

This lesson belongs to the **Transactions and Events** chapter, covering the topic **Events in Transactions**, within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**. The goal of this learning module is to organize communication between Spring Modulith modules using application events to reduce coupling and protect business boundaries; and to practice publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and observing reliable event delivery.

After this lesson, you will be able to:

1. Distinguish between an event **published inside a transaction** and an event **handled after commit**.
2. Explain how `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` interact with transactions.
3. Choose the right transaction phase for your business requirements and identify the impact of rollbacks.
4. Design listeners with their own transactions, retry capability, and idempotency when post-commit processing is needed.
5. Write tests for commits, rollbacks, asynchronous processing, and event publications.

### A Running Example

Suppose the business rules for an e-commerce system are:

- `order` accepts and saves the order in the `PENDING_STOCK` state.
- `order` publishes `OrderPlaced` inside the order-saving transaction.
- `inventory` begins reserving stock **only after the order transaction has committed**.
- `notification` may send an order-received notification after commit, but **must not** assume by default that stock has already been reserved.
- When a listener encounters a technical error, the original order is not "rolled back retroactively"; the consumer must have a recovery strategy.

## 2. What Does a Transaction in Spring Protect?

In a typical model using Spring Data JPA and a transaction manager, a `@Transactional` method opens or joins a transaction according to its propagation setting. Database changes inside the transaction are committed when the method completes successfully according to the configured rules; an appropriate exception can cause the transaction to roll back.

```java
@Service
class PlaceOrderService {

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);
        return order.id();
    }
}
```

This is an **illustrative code snippet**: `Order`, `PlaceOrderCommand`, and `orders` are hypothetical types/fields in the `order` module; in a real application, the class/service needs constructor injection and the corresponding imports.

Remember that a transaction covers only the resources coordinated by the transaction manager. Calling an email API, an external REST API, writing a file, or pushing a message to external infrastructure **does not automatically** become an atomic part of the database transaction.

| Action | Usually part of the database transaction? | Notes |
| --- | --- | --- |
| `orderRepository.save(order)` | Yes, when participating in the source transaction | Data may not yet be visible to other transactions before commit |
| Calling another repository method in the same transaction | Yes, if using the same transaction manager/resource | Actual propagation/isolation rules must be considered |
| `applicationEventPublisher.publishEvent(event)` | Not a commit command | Only publishes the event to the dispatch mechanism |
| Synchronous `@EventListener` listener | Runs in the publish call path, usually on the same thread | Can see the current transaction |
| Sending an email or calling an HTTP API | No | Side effects may not be undone when the database rolls back |
| Listener running after commit | Runs after the source transaction has committed | Cannot roll back an already committed source transaction |

**Proxy note:** `@Transactional` is typically applied by Spring through a proxy. An internal call to another `@Transactional` method using `this.method()` within the same bean can bypass interception; proxy-based transaction design must be tested along the actual call path.

## 3. Publishing Events Inside a Transaction

Example of a publisher in the `order` module:

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

```java
// Example class in com.example.shop.order.internal
@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PlaceOrderService(OrderRepository orders,
                      ApplicationEventPublisher publisher,
                      Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.placePendingStock(command);
        orders.save(order);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.id(), clock.instant()
        ));

        return order.id();
    }
}
```

In this snippet, the required imports are `org.springframework.context.ApplicationEventPublisher`, `java.time.Clock`, `java.util.UUID`, `org.springframework.stereotype.Service`, and `org.springframework.transaction.annotation.Transactional`; `OrderRepository`, `Order`, and `PlaceOrderCommand` are illustrative domain components. `OrderPlaced` resides in the public API of `order`, so JPA entities are not leaked outside the module.

Key point: the `publishEvent(...)` call occurs **before the `place(...)` method returns and before the source transaction completes**. If a database constraint is violated afterward, or an exception causes the transaction to roll back, the event was already published during execution even though the order was not committed.

### Distinguishing "Publishing" from "When It Is Received"

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order service
    participant T as Source transaction
    participant E as Event multicaster
    participant L as Listener
    C->>O: place(command)
    O->>T: Begin/Join transaction
    O->>O: Create and save Order
    O->>E: publishEvent(OrderPlaced)
    Note over E,L: Processing point depends on listener type
    E-->>L: Synchronous @EventListener: may run immediately
    O->>T: Commit or rollback
    Note over T,L: @TransactionalEventListener: runs at registered phase
```

The arrows depict the **in-application lifecycle**, not that the event has been sent over a message broker by default. Different annotations have different execution timings and failure impacts, even when receiving the same `OrderPlaced`.

## 4. `@EventListener`: Callback Typically Runs Immediately Inside the Source Transaction

With Spring's default configuration and without separate asynchronous dispatch enabled, an `@EventListener` listener is invoked **synchronously** during `publishEvent(...)`. If the caller is inside a transaction, the listener usually runs on the same thread and sees the current transaction.

```java
@Component
class ValidateOrderNotificationData {

    @EventListener
    public void on(OrderPlaced event) {
        // Illustrates synchronous execution; do not call an email provider here.
        if (event.orderId() == null) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}
```

Because the callback runs on the publisher's call stack, an unhandled unchecked exception from a synchronous listener can fail the publisher's call flow and trigger a rollback according to Spring's transaction rules. However, **you should not rely on an independent consumer's exception to decide the validity of the source module**: `order`'s validation responsibilities should be enforced before publishing the event.

Risks of using synchronous listeners for independent work:

1. **Rollback does not undo external side effects.** The listener calls the email API successfully, then `order` rolls back; the customer still receives an email about a non-existent order.
2. **Consumer slows down publisher.** A slow query in `analytics` prolongs `order`'s transaction.
3. **Failure coupling.** A minor notification error can cause order placement to fail.
4. **Illusion of independence.** Even though the classes live in different modules, synchronous execution still places the consumer's behavior on the publisher's business execution path.

### When Can a Synchronous Listener Be Appropriate?

When the work **is genuinely part of the source transaction**, needs an immediate result, and is designed under the same rollback policy, synchronous execution can have a valid reason. Still, consider whether it should be a direct public API call rather than an event: a mandatory business condition is often easier to read and test via a call with an explicit return value.

**Do not assume** `@EventListener` is always synchronous in every environment: if `@Async`, a custom `ApplicationEventMulticaster`, or an asynchronous executor configuration is used, behavior changes. In that case, the thread-local source transaction does not automatically follow onto the processing thread.

## 5. `@TransactionalEventListener` Binds Events to a Transaction Phase

`@TransactionalEventListener` is a Spring Framework facility that lets a listener register for **a phase of the transaction**. By default, the annotation uses `TransactionPhase.AFTER_COMMIT`.

```java
@Component
class OrderPlacedNotificationListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        // React only after the source transaction has committed.
    }
}
```

| `TransactionPhase` | Timing | Suitable for | Things to remember |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction is about to commit | Tasks tightly coupled to the source transaction, intentional checks or writes | **Not guaranteed to commit**; rollback can still occur after the callback |
| `AFTER_COMMIT` | After a successful commit | Tasks reacting to a committed fact, such as sending notifications or updating another module | Cannot roll back the already committed source transaction |
| `AFTER_ROLLBACK` | After transaction rollback | Cleanup/telemetry when a transaction is aborted | Do not treat the event as committed business state |
| `AFTER_COMPLETION` | When the transaction finishes, whether commit or rollback | Cleanup/metrics for final transaction outcome | Must know whether it committed or rolled back if logic depends on outcome |

### 5.1. Two Separate Flows for Commit and Rollback

```mermaid
flowchart TD
    A["publishEvent(OrderPlaced) in transaction"] --> B{"Source transaction outcome?"}
    B -->|Commit| C["AFTER_COMMIT listener"]
    B -->|Rollback| D["AFTER_ROLLBACK listener"]
    C --> E["AFTER_COMPLETION callback"]
    D --> E
```

The diagram illustrates only the **relevant phases**, without asserting the relative execution order of multiple listeners registered for the same phase. `AFTER_COMPLETION` runs when the transaction completes, which does not mean all other callbacks and asynchronous tasks have finished.

### 5.2. What If There Is No Active Transaction?

By default, a `@TransactionalEventListener` requires the event to be published within a transaction context so it can register phase callbacks. If no suitable transaction is active, the event **is not processed by this listener**. You can set `fallbackExecution = true` if you intentionally want the listener to execute when no transaction is present, but understand that **it no longer guarantees "running after commit"**:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true
)
void handle(OrderPlaced event) {
    // When a transaction exists: follows the phase.
    // When no transaction exists: executes fallback without waiting for a commit.
}
```

Do not enable `fallbackExecution = true` just to "fix" tests that lack a transaction. Decide explicitly whether the event contract requires always publishing inside a transaction or also allows non-transactional sources, and test both cases separately.

### 5.3. `AFTER_COMMIT` Does Not Mean the Listener Runs Asynchronously

`@TransactionalEventListener(phase = AFTER_COMMIT)` does not create a separate thread by default. It is a **callback timing constraint**. Whether the listener runs asynchronously depends on `@Async` or the execution configuration. Therefore, distinguish two separate questions:

- **When?** `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION`.
- **Where and in which transaction does it run?** Synchronous/asynchronous, which thread, `REQUIRES_NEW`, or no new transaction.

These two dimensions are independent in design semantics; never infer one dimension merely from a class name like `AsyncOrderListener`.

## 6. Why Post-Commit Listeners Usually Need a New Transaction

A subtle point: when an `AFTER_COMMIT` callback runs, the source transaction **has already committed**, yet transaction resources (such as the connection or entity manager) may still remain bound to the thread briefly. Under Spring's semantics, data access operations inside `AFTER_COMMIT`/`AFTER_COMPLETION` callbacks may still see the old transaction's resources; **do not assume a new write will receive a subsequent commit**.

If a listener needs to write a reservation, notification delivery status, or audit record **after the order has committed**, open a **separate transaction**, such as with `Propagation.REQUIRES_NEW`:

```java
// Combining Spring annotations when intentionally processing after commit.
@Component
class ReserveStockAfterOrderPlaced {

    private final StockReservationService reservations;

    ReserveStockAfterOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void on(OrderPlaced event) {
        reservations.reserveOnce(event.orderId());
    }
}
```

Corresponding imports: `org.springframework.transaction.event.TransactionalEventListener`, `org.springframework.transaction.event.TransactionPhase`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.transaction.annotation.Propagation`. `StockReservationService` is an example domain service in `inventory`; the `reserveOnce` method is application-defined.

`REQUIRES_NEW` requests an independent transaction for consumer-side processing, rather than attempting to keep writing inside the already completed source transaction. Opening a transaction and interception are also affected by proxy and transaction manager configuration; test that the data is actually committed.

### A New Transaction Does Not Create a Distributed Transaction

Suppose:

1. `order` commits the order successfully.
2. `inventory`'s listener opens a new transaction to reserve stock.
3. The stock reservation transaction rolls back due to a database connection failure.

**Only `inventory`'s transaction rolls back.** The committed order in `order` still exists. This is not a bug in `REQUIRES_NEW`: it is the post-commit communication model, which requires pending states and a strategy for recovery/outcome handling.

Do not describe a post-commit event as extending the publisher's ACID transaction across receiving modules. Even when modules share the same database, creating a new transaction after commit separates the atomicity boundaries.

## 7. `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` to conveniently organize listeners that interact across application modules. In common usage, the annotation combines these characteristics:

- A transactional event listener bound to the **post-commit phase**.
- **Asynchronous** execution, avoiding forcing the publisher to wait for all consumer work.
- Running the consumer's work in its **own transaction**.

This fits modules with relatively independent responsibilities: `order` is responsible for creating the order, `inventory` independently reserves stock, and `notification` independently sends notifications.

```java
// com/example/shop/inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final StockReservationService reservations;

    OrderPlacedListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event.orderId());
    }
}
```

`StockReservationService` belongs to the `inventory` module. The listener receives the public event `order.OrderPlaced` without accessing `order.internal.OrderRepository`. Consequently, the source code dependency flows **from the consumer to the publisher's public contract**, rather than the publisher importing the consumer's implementation.

### 7.1. Timing Model to Understand

```mermaid
sequenceDiagram
    participant Client
    participant O as Order module
    participant DB as Database
    participant I as Inventory module
    Client->>O: placeOrder()
    O->>DB: Transaction A saves Order
    O->>O: publishEvent(OrderPlaced)
    DB-->>O: Commit Transaction A
    O-->>Client: Order accepted result
    Note over O,I: Post-commit @ApplicationModuleListener
    O-->>I: Delivery to async listener
    I->>DB: Transaction B reserves stock
    DB-->>I: Commit B or rollback B
```

In this diagram, `Transaction A` and `Transaction B` are independent. If `Transaction A` rolls back, post-commit listeners do not process the event as a completed order. If `Transaction B` fails, it cannot cancel the already committed `Transaction A`.

**Important:** The delay between commit A and the start of B is not guaranteed to be a fixed duration. The executor may be busy, the application may restart, or the listener may need to retry. An HTTP API returning an order ID does not prove that the reservation has finished; the `PENDING_STOCK` status and the mechanism for reading the outcome must be explicitly designed.

### 7.2. Do Not Over-Infer the Meaning of an Event

`OrderPlaced` means the order was accepted under `order`'s contract; **it does not mean stock has been reserved**. If `inventory` rejects the reservation due to insufficient quantity, that can be a valid business outcome. The `order` module needs to receive the result through a properly designed contract or orchestration flow, rather than letting `inventory` directly mutate `order`'s internal entities.

If `order` has to import `StockReserved` from `inventory` while `inventory` already imports `OrderPlaced` from `order`, a **static cyclic dependency** can arise. Consider an orchestration module or a unidirectional contract structure; application events do not automatically eliminate every dependency cycle.

## 8. Which Transaction Phase Fits Which Use Case?

Not every situation should use `AFTER_COMMIT`. Choosing a phase is a **business and data-consistency decision**, not merely a performance optimization.

| Use case | Mechanism to consider | Reason |
| --- | --- | --- |
| Validating that order creation input is valid | `order`'s domain/application service before commit | Source validation belongs in the owning module; do not depend on an independent consumer |
| Writing multiple entities that must commit together | Synchronous calls in the same transaction | True shared atomicity is required |
| Intentionally extending pre-commit logic | `@TransactionalEventListener(BEFORE_COMMIT)` when justified | Can participate in work before commit; must understand failure/rollback behavior |
| Sending an acknowledgment notification after order commit | `AFTER_COMMIT` or `@ApplicationModuleListener` | Prevents sending emails for rolled-back orders |
| Another consumer writing data after order commit | `@ApplicationModuleListener` or post-commit listener with `REQUIRES_NEW` | Consumer has its own transaction and does not prolong the source transaction |
| Tracking aborted transactions | `AFTER_ROLLBACK` | Observes failure without assuming committed business state |
| Cleanup or metrics after transaction finishes | `AFTER_COMPLETION` | Cares that the transaction ended regardless of outcome |
| Needing the stock reservation result **before** confirming the order | Synchronous API with clear transaction rules | Async post-commit events cannot return an immediate result |

### Anti-Pattern: Sending Email in `BEFORE_COMMIT`

```java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void sendEmail(OrderPlaced event) {
    emailGateway.sendOrderReceived(event.orderId());
}
```

This design can send the email successfully, and then the source transaction rolls back due to a database write error occurring after the callback. The sent email cannot be unsent automatically. Therefore, **external non-database actions that cannot be rolled back** typically need to occur after commit or through a reliable outbox mechanism.

### Anti-Pattern: Relying on `AFTER_COMMIT` to Validate Input

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void validateOrderBusinessRules(OrderPlaced event) {
    // Too late to roll back the source transaction based on this rule!
}
```

The order has already committed before this callback runs. If validation is a mandatory prerequisite for the order to exist, it must happen before commit inside the owning module. Post-commit listeners should handle only downstream workflows and explicitly modeled outcomes.

## 9. Practical Failure and Rollback Model

A sound understanding of transactions must answer: **If an error occurs at each milestone, what remains persisted?**

| Scenario | `order` transaction | Consumer listener/transaction | Appropriate response |
| --- | --- | --- | --- |
| Validation throws before publishing | Can roll back | Post-commit listener does not run for failed transaction | Fix input data or business rules |
| `publishEvent` is called, source transaction later rolls back | Rolled back | `AFTER_COMMIT` transactional listener does not handle it as committed | No post-commit consequences occur |
| Synchronous `@EventListener` throws an unchecked exception | May cause source transaction to roll back | Listener is on the publish call path | Consider whether consumer errors should be coupled to the source |
| Source transaction commits, listener has not started yet | Committed | Reservation not yet written | Pending state and publication monitoring |
| Post-commit listener throws a technical error | **Committed** | Consumer transaction may roll back | Recover/retry consumer |
| Listener reserves stock successfully but fails to record completion | Committed | Reservation may already be committed | Replay must be idempotent |
| Listener encounters `OUT_OF_STOCK` result | Committed | Can record business rejection | Transition workflow state; do not retry infinitely |
| Listener publishes a new event, its own transaction rolls back | Committed | Depends on consumer transaction | Downstream post-commit listeners must not treat it as successful if consumer transaction rolls back |

**Important caveat:** An exception from a synchronously executed post-commit callback can propagate back to the code calling the transaction and surface an error to the caller, yet **it cannot undo a commit that has already occurred**. Thus, you cannot infer from an HTTP 500 response that the source transaction definitely rolled back; verify actual database state.

### Transactional Listeners and Swallowed Exceptions

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event.orderId());
    } catch (RuntimeException error) {
        log.error("Failed to reserve stock", error);
        // Swallows exception and returns as if handled successfully.
    }
}
```

This is an **illustrative design flaw**; `reservations` and `log` are hypothetical fields. If the system tracks listener processing state, returning normally from a callback can cause the publication to be marked complete even though stock reservation failed. Technical errors requiring recovery should be propagated/recorded as failures; valid business outcomes such as insufficient stock should have explicitly modeled states.

## 10. What Gap Does the Event Publication Registry Fill?

If you rely solely on in-memory events with post-commit listeners, there is still a **time window** between when the publisher's transaction commits and when the listener finishes. During this window, the application might crash, the listener might fail, or the executor might be overloaded. Without a mechanism to persist publications, in-memory events risk never being reprocessed.

Spring Modulith provides the **Event Publication Registry** to track delivery of publications to eligible transactional listeners when enabled with an appropriate persistence implementation. The registry identifies publications not yet marked complete and serves as the foundation for recovery according to the application's strategy and configuration.

Conceptually, the flow is:

```mermaid
flowchart TD
    A["Order transaction"] --> B["Publish OrderPlaced"]
    B --> C["Registry records publication for listener"]
    C --> D{"Source transaction?"}
    D -->|Rollback| E["No confirmed post-commit work"]
    D -->|Commit| F["Listener processes after commit"]
    F --> G{"Processing succeeded?"}
    G -->|Yes| H["Registry marks publication complete"]
    G -->|No| I["Incomplete publication, needs monitoring/recovery"]
```

This diagram is a logical model. Where and how publication records are written to the transactional resource, when listeners are discovered, and the policy for retaining or deleting completed publications depend on the **Spring Modulith version**, the chosen store, and configuration. Do not treat it as a specific SQL schema or ACK protocol across all implementations.

### 10.1. Registry Does Not Mean Exactly-Once

Suppose `inventory` has committed a reservation, but the application terminates before the publication is marked complete. A subsequent recovery pass can re-invoke the same event. The registry ensures **uncompleted work is not forgotten**, but it cannot by itself guarantee that every external side effect happens strictly once.

```text
OrderPlaced(eventId=E1, orderId=O42)
  Attempt 1: Listener creates Reservation(O42) successfully.
  Incident: Fails before recording publication completion.
  Attempt 2: Recovers E1 -> reserveOnce(O42) is called again.
  Expectation: Do not create a second reservation or deduct stock twice.
```

`eventId` helps identify the same event; `orderId` (potentially combined with reservation purpose) is the **business key** used to prevent duplicate stock reservation. The two concepts are not interchangeable: one order may emit multiple distinct events.

### 10.2. Operational Conditions to Verify

- Has the application actually enabled a persistent registry implementation?
- Which publications are tracked and which listeners are targets?
- Is automatic or scheduled recovery for incomplete publications configured?
- Which errors are retried, how many times, at what intervals, and with what limits?
- When a side effect succeeded before completion was recorded, is the idempotency logic safe?
- By what policy are completed publications retained, marked, or deleted?

Never assume that merely adding `@ApplicationModuleListener` makes every processing path resilient against every failure. **Test the configured infrastructure** and operational recovery plan.

## 11. Idempotency and Data Consistency When Listeners Retry

With post-commit processing, **retries are a design possibility you must anticipate**, not merely a temporary workaround when the system breaks. The event-receiving module must protect invariants in the data it owns.

### 11.1. Avoiding Double Reservation

One design approach is to give each initial stock reservation request for an order a unique business key `(orderId, purpose)`. `inventory` checks already recorded data and returns the previous result if an event is replayed.

```java
// Business pseudocode in inventory.internal
@Service
class StockReservationService {

    private final ReservationRepository reservations;
    private final StockAllocator allocator;

    StockReservationService(
            ReservationRepository reservations,
            StockAllocator allocator) {
        this.reservations = reservations;
        this.allocator = allocator;
    }

    @Transactional
    public void reserveOnce(UUID orderId) {
        var purpose = ReservationPurpose.INITIAL_HOLD;
        if (reservations.existsByOrderIdAndPurpose(orderId, purpose)) {
            return;
        }

        StockReservation reserved = allocator.reserve(orderId, purpose);
        reservations.save(reserved);
    }
}
```

The repository, allocator, and reservation types are illustrative components; no concrete implementation is included in this snippet. **You cannot rely solely on `exists...` followed by `save` to guarantee idempotency under concurrent execution.** Two transactions can both see no existing record at the same time. Combine a **unique constraint**, appropriate locking or optimistic concurrency, and transactional control over inventory quantity updates.

If a retry encounters a unique conflict, re-read the record and verify that it matches the same purpose and details; do not swallow every database error as "already processed."

### 11.2. Do Not Conflate Retries with Business Rejections

| Listener outcome | Example | Strategy |
| --- | --- | --- |
| Business success | Reservation committed | Complete callback, allowing the registry to record completion |
| Already processed previously | Receiving the same `OrderPlaced` again | Return the recorded result without deducting stock again |
| Valid business rejection | Out of stock or reservation limit exceeded | Record rejection state, coordinate outcome, do not retry endlessly |
| Transient technical error | DB timeout, dropped connection | Let the failure be recognized, retry/recover after addressing the root cause |
| Invalid event data | Missing required fields, contract mismatch | Investigate and handle anomaly; do not mutate the original payload and retry blindly |

An event arriving from `order` does not grant `inventory` permission to modify order tables directly. If stock reservation fails, the module owning the order state or an orchestration module decides the next step through a valid public contract.

## 12. External Side Effects and the Outbox Pattern

Database transactions do not automatically cover external systems. This easily causes bugs when a listener both updates a database and sends an email or calls a payment gateway.

```text
Source transaction commits successfully.
  → Notification listener calls email provider.
  → Provider accepts the send request.
  → Application fails before saving "sent" status.
  → Listener is re-executed.
  → Email may be sent a second time.
```

Putting `@Transactional` on a listener **does not turn sending an email into an ACID operation**. When you need to reliably record a send request and track its outcome over time, you can use a **transactional outbox**:

1. The consumer receives `OrderPlaced`.
2. Inside a database transaction, the consumer writes an outbox record with an idempotency key and `PENDING` status.
3. The transaction commits; the listener can be considered to have **durably recorded the delivery request**.
4. A separate worker sends the email and updates the outbox status, applying retries/deduplication.

```mermaid
flowchart LR
    E["OrderPlaced after commit"] --> L["Notification listener"]
    L --> O["Outbox record in transaction"]
    O --> W["Sender worker"]
    W --> M["Email provider"]
    W --> S["Track delivery status and retry"]
```

**Important regarding completion semantics:** If the listener only writes to the outbox and returns, the listener's publication is considered complete with respect to **its responsibility to record the outbox entry**, which does not mean the email has reached the customer's inbox. These are two distinct lifecycles requiring two distinct sets of metrics and observable states.

If the system uses event externalization or a message broker, you must also consider the transport layer's transactions/acknowledgements. Do not assume the internal Event Publication Registry guarantees that external consumers have completed as well.

## 13. Testing Which Transaction an Event Actually Runs In

Calling `listener.on(event)` directly only tests the method's logic; **it does not verify** which phase Spring invokes the listener in or whether a transaction committed. Tests are needed at multiple levels.

### 13.1. Verifying an Event Is Processed Only After Commit

With `@TransactionalEventListener`, you can use `TransactionTemplate` in an integration test to explicitly establish transaction boundaries:

```java
// Illustrative JUnit/Spring integration test snippet.
@Autowired TransactionTemplate transactionTemplate;
@Autowired ApplicationEventPublisher publisher;
@Autowired AfterCommitProbe probe;

@Test
void invokesListenerAfterSourceCommit() {
    UUID orderId = UUID.randomUUID();
    OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(), orderId,
            Instant.parse("2026-11-25T08:00:00Z")
    );

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        assertThat(probe.hasReceived(orderId)).isFalse();
    });

    assertThat(probe.hasReceived(orderId)).isTrue();
}
```

In this example, `AfterCommitProbe` is a **test fixture** containing a synchronous `@TransactionalEventListener(phase = AFTER_COMMIT)` listener that records `orderId`; `probe.hasReceived(...)` reads the fixture's state. It illustrates phase verification **within the same thread/process**; do not assert immediately after `TransactionTemplate` for an asynchronous `@ApplicationModuleListener`.

A similar test for rollback can look like:

```java
@Test
void doesNotInvokeAfterCommitListenerWhenTransactionRollsBack() {
    UUID orderId = UUID.randomUUID();
    OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(), orderId,
            Instant.parse("2026-11-25T08:00:00Z")
    );

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        status.setRollbackOnly();
    });

    assertThat(probe.hasReceived(orderId)).isFalse();
}
```

Both tests use `TransactionTemplate` to actually **commit/roll back** at a deterministic point, instead of relying on a `@Transactional` test method that defaults to rolling back at the end. Imports and test bean configuration are omitted to emphasize transaction semantics.

### 13.2. Testing Asynchronous `@ApplicationModuleListener`

For asynchronous listeners, tests should:

1. Create a source transaction and **actually commit it**.
2. Wait for the consumer's business outcome using a condition-polling mechanism with an explicit timeout (for example, Awaitility if the project uses that library).
3. Verify that consumer data committed, not just that a callback was invoked.
4. Inject a controlled technical failure and verify how the system records incomplete publications according to the configured registry.
5. Recover and replay **that same publication**, verifying that no duplicate side effects are created.

Example condition-waiting idea:

```java
// Assumes the order creation transaction committed and Awaitility is available in tests.
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(reservations.countByOrderId(orderId))
                        .isEqualTo(1)
        );
```

`await()` here is an Awaitility API, not a built-in Spring Modulith API. This is an example of **how to await outcomes**, not a self-contained compilable test. Avoid fixed `Thread.sleep(...)` calls as reliable proof that an asynchronous listener has finished.

### 13.3. Recommended Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Publisher in committed transaction | Transactional after-commit listener processes the event |
| Publisher in rolled-back transaction | After-commit listener does not execute committed business logic |
| Publisher with no transaction | Default phase-bound listener does not run; evaluate `fallbackExecution` separately |
| Synchronous listener throws error | Impacts source transaction according to rollback rules and configuration |
| Post-commit listener throws error | Source transaction already committed; consumer fails independently |
| Listener opens `REQUIRES_NEW` | Consumer data write commits in its own transaction |
| Registry stores publication, listener fails | Incomplete publication can be identified |
| Publication is retried | Same event does not create duplicate reservations/emails |
| `BEFORE_COMMIT` listener runs but transaction ultimately rolls back | Business event must not be treated as successfully committed |
| Two different listeners for the same event | Outcomes and completion states of each consumer can differ |

### 13.4. Testing Spring Modulith Boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical `@SpringBootApplication` class in the root package. `verify()` checks for invalid dependencies and module cycles; it **does not prove** that transaction phases or the publication registry behave correctly. Both architecture tests and integration tests are required.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `publishEvent()` as committed | Consumer infers business completion too early | Define explicit transaction phases |
| Sending emails in a synchronous `@EventListener` | Email is still sent even if source transaction rolls back | Run after commit or use a tracked outbox |
| Assuming `@TransactionalEventListener` is async by default | Callback may still run synchronously | Configure phase and executor separately |
| Writing to DB in `AFTER_COMMIT` without a proper new transaction | Data writes may not commit as expected | Use a separate transaction/`REQUIRES_NEW` and integration tests |
| Enabling `fallbackExecution` to silence failing tests | Events outside transactions also execute, altering the contract | Explicitly design semantics when no transaction exists |
| Listener swallows exceptions | Infrastructure may falsely mark publication complete | Propagate or record technical errors properly |
| Using `REQUIRES_NEW` and thinking it still rolls back atomically with publisher | Consumer commits/rolls back independently | Model eventual consistency and compensating actions |
| Keeping post-commit events only in memory | Work can be lost on crash | Enable appropriate publication persistence when reliability is needed |
| Assuming the registry guarantees exactly-once execution | Retries can cause duplicate side effects | Enforce idempotency in the owning module |
| Relying on `Thread.sleep` for async tests | Flaky tests that may falsely pass | Poll conditions with timeouts and check persisted state |
| Using events for mandatory validation handled after commit | Order is already committed before validation failure is detected | Place validation in the source domain/use case |

## 15. Hands-On Exercise: Order Transaction and Stock Reservation Listener

**Context:** The application has `order`, `inventory`, and `notification` modules. When a customer places an order, `order` saves it with status `PENDING_STOCK` and publishes `OrderPlaced`, `inventory` reserves stock after commit, and `notification` sends an acknowledgment notification. Occasionally the inventory database fails or a listener receives the same event twice.

**Tasks:**

1. Define `OrderPlaced(eventId, orderId, occurredAt)` as a public Java record of the `order` module.
2. Create a publisher using `ApplicationEventPublisher` inside a `@Transactional` method. Explain why `publishEvent` does not mean the transaction has committed.
3. Implement three experimental listeners for **three independent variants**: synchronous `@EventListener`, `@TransactionalEventListener(AFTER_COMMIT)`, and `@ApplicationModuleListener`. Do not let all three variants execute side effects on the same event in a real business setup.
4. Test both committing and rolling back the source transaction; record which listener ran, when it ran, and why.
5. Make a post-commit listener write data in a new transaction and confirm the data committed by querying from another transaction.
6. Make the inventory listener throw a technical error; verify the order remains in the database after the source transaction commits, while the inventory task may require recovery.
7. Enable an Event Publication Registry implementation appropriate for your project; produce an incomplete publication and inspect the target listener and status via the tools/APIs of your version.
8. Implement `reserveOnce(orderId)` with a business key and unique constraint, and test processing the same event twice; if possible, test two concurrent runs as well.
9. Send email through a test adapter capable of failing after provider acceptance; design an outbox or deduplication mechanism to prevent duplicate sends.
10. Add tests using `TransactionTemplate` to prove `AFTER_COMMIT` does not run on rollback; use condition polling when testing asynchronous listeners.
11. Run `ApplicationModules.of(ShopApplication.class).verify()` to verify `inventory` does not access `order.internal`.

### Thought Questions

**Question 1.** A `@TransactionalEventListener(AFTER_COMMIT)` catches exceptions inside the listener and returns normally. Will the registry always know the business operation failed?

**Hint:** You cannot assume so. The callback may be treated as successful if it does not report an error, and completion may be recorded erroneously. Design the success/failure contract and appropriate business-state recording.

**Question 2.** An `AFTER_COMMIT` callback encounters an exception and the HTTP request returns an error. Can you conclude the order definitely rolled back?

**Hint:** No. The source transaction may have already committed before the callback threw; verify the persisted state and design appropriate API responses.

**Question 3.** With an Event Publication Registry in place, can you omit idempotency in `inventory`?

**Hint:** No. A publication can be reprocessed when completion was not yet recorded, even though the previous attempt's business side effect already succeeded.

**Question 4.** When is `BEFORE_COMMIT` needed instead of `AFTER_COMMIT`?

**Hint:** When work intentionally participates in the pre-commit phase of the source transaction. Do not use `BEFORE_COMMIT` for non-database external side effects that cannot be rolled back without a compensation strategy.

## 16. Design Checklist for Events in Transactions

Before merging a publisher or listener, answer:

- At **which business milestone** is the event created and in which transaction is it published?
- Does the listener need outcomes **before commit**, **after commit**, or also on rollback?
- Is there an **active transaction** when publishing the event? Is `fallbackExecution` needed?
- Is `@EventListener` synchronous, or does an executor/`@Async` alter its semantics?
- Does the consumer write data inside the source transaction or in an **independent transaction**?
- If the publisher commits but the consumer fails, which business states represent pending and failed outcomes?
- Can side effects be safely re-executed? What are the idempotency keys and constraints?
- Does the system have a registry persisting incomplete publications and a configured, tested recovery mechanism?
- Are retryable technical errors distinguished from valid business rejections?
- Do tests prove commit, rollback, and completion using persisted data rather than merely checking that a callback was invoked?
- Do inter-module dependencies go through public APIs/events and pass `ApplicationModules.verify()`?

## 17. Key Takeaways

**Events in transactions** are not merely about calling `publishEvent()` between two repository operations. You must determine **when the event is published, in which phase the listener runs, and which transaction protects each module's work**.

- `@EventListener` typically processes synchronously in the publisher's call path; it can participate in the source transaction and introduce failure coupling.
- `@TransactionalEventListener` ties processing to a transaction phase, defaulting to `AFTER_COMMIT`; it does not automatically imply async execution or a new transaction.
- Spring Modulith's `@ApplicationModuleListener` is convenient for asynchronous post-commit processing with the listener's own transaction.
- Once the source transaction has committed, a failing consumer **does not roll back** source data retroactively. Workflows need explicit pending states, recovery mechanisms, and business outcomes.
- The Event Publication Registry tracks publications and enables configured retries, **without replacing idempotency or guaranteeing exactly-once side effects**.
- Tests must cover real transactions, rollbacks, post-commit listeners, retries, consumer data, and module boundaries.

Properly designing the relationship between transactions and application events enables Spring Modulith modules to communicate independently while accurately interpreting business facts, detecting failures, and recovering safely.
