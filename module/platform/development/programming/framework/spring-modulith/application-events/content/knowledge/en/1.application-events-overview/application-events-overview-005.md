# Events and Commands in Spring Modulith

In an application split into multiple modules, the critical question is not only **which module calls which module**, but also **whether a module is requesting an action or announcing a fact that has occurred**. These two meanings correspond to a **command** (an instruction/request to act) and an **event**. Distinguishing them properly helps design clear business boundaries, reduce coupling between modules, and pick the right transaction timing.

This lesson uses an online store example with `orders`, `inventory`, `invoicing`, and `notifications` modules. The Java examples are based on Spring Framework and how Spring Modulith integrates modules via application events.

## 1. A Command Is a Request; an Event Is a Fact

### Command: "Please do this"

A **Command** expresses **intent to change the system**. It is sent to a component responsible for handling business logic, validating preconditions, and deciding whether to accept or reject the request.

Examples:

- `PlaceOrder`: please create an order.
- `ReserveStock`: please reserve a quantity of inventory.
- `CancelOrder`: please cancel this order if still allowed.
- `IssueInvoice`: please issue an invoice for the order.

Commands are usually named with imperative verbs. **Sending a command does not mean the operation succeeded**: `ReserveStock` can be rejected when out of stock; `CancelOrder` can fail if the order has already shipped.

A command usually has a **single clear responsible target**, and may return a result, error, or confirmation. In Spring Modulith, commands do not have to pass through a "command bus"; calling a public method on an application service is also a way to convey a command.

### Event: "This has happened"

An **Event** records **a business fact that has occurred** after the owning component performs a state transition.

Examples:

- `OrderPlaced`: the order has been placed.
- `StockReserved`: inventory has been successfully reserved.
- `OrderCancelled`: the order has been cancelled.
- `InvoiceIssued`: the invoice has been issued.

Events are usually named in the **past tense**. A module publishing an event **does not specify** which modules must listen and does not require listeners to return results to confirm the initial action. There may be zero listeners, or many independent listeners.

For example, after `orders` finishes placing an order and publishes `OrderPlaced`, both `invoicing` and `notifications` can care about that event. When a new listener is added, `orders` code does not need to change.

> **Naming rule of thumb:** "Please place an order" is the command `PlaceOrder`; "An order has been placed" is the event `OrderPlaced`. Naming must reflect the actual business timing and meaning.

## 2. Comparing Events and Commands

| Criterion | Command | Event |
| --- | --- | --- |
| Meaning | Intent or request to perform work | Fact that has already happened |
| Naming | Imperative verb: `PlaceOrder`, `ReserveStock` | Past tense: `OrderPlaced`, `StockReserved` |
| Who is responsible? | Typically a specific handler or application service | Publishing module owns the fact; imposes no receivers |
| Expected outcome | May return a result, confirmation, or error | Publisher does not wait for business outcomes from all subscribers |
| Number of receivers | Usually one primary executor | 0, 1, or many listeners |
| When created? | Before the action, proposing execution | After business logic produces the occurrence |
| On failure | Request may be rejected; caller needs to know | A listener can fail after the event has already occurred |
| Coupling level | Caller knows the executor's API | Publisher only knows the event type it publishes |

These two concepts **do not by themselves decide synchronous vs. asynchronous execution**. A command can be queued, and an event in Spring is dispatched synchronously by default. To know when and in which transaction handling runs, inspect the dispatch mechanism and listener type.

### Quick decision examples

| Scenario | Recommended | Reason |
| --- | --- | --- |
| User clicks "Place Order" | `PlaceOrder` (command) | System must validate, create the order, and return a result |
| Order has been validly persisted | `OrderPlaced` (event) | Other modules can perform follow-up work |
| Must reserve inventory **before** confirming order success | `ReserveStock` (command) | Main flow needs to know whether reservation succeeded |
| Send a thank-you email after an order is placed | Listen to `OrderPlaced` (event) | Email failure must not undo the placed order |
| User requests order cancellation | `CancelOrder` (command) | Subject to business rules and may be rejected |
| Order was cancelled successfully | `OrderCancelled` (event) | Inventory, accounting, and notifications can react independently |

## 3. Business Flow: Commands Create Change, Events Announce Change

Consider the order placement flow:

1. The API receives an HTTP request and maps data into `PlaceOrder`.
2. `orders` validates input, enforces business rules, and saves the order.
3. `orders` publishes `OrderPlaced` once the "placed" state is established in the business flow.
4. After the order-placement transaction commits successfully, `invoicing`'s listener can create an invoice and `notifications`'s listener can send a notification.

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant Orders as Module orders
    participant DB as Order DB
    participant Events as ApplicationEventPublisher
    participant Invoice as Module invoicing

    Customer->>Orders: PlaceOrder (command)
    Orders->>Orders: Validate rules
    Orders->>DB: Save order
    Orders->>Events: publishEvent(OrderPlaced)
    Orders-->>Customer: Return orderId
    Note over Orders,Events: Order transaction commits successfully
    Events-->>Invoice: OrderPlaced (post-commit listener)
    Invoice->>Invoice: Create invoice if absent
```

The diagram illustrates a listener running **post-commit**; this behavior requires an appropriate listener configuration, such as `@ApplicationModuleListener`. With a plain synchronous `@EventListener`, the listener is invoked right upon publishing, before the publisher's transaction finishes.

**Key insight:** "The event was published" in code **does not mean** the transaction committed. An event published inside a transaction can still belong to a transaction that ultimately rolls back. Listeners should only assume the business action committed when using an appropriate post-commit mechanism.

## 4. Java Example: Command to Place an Order

### 4.1. Representing a command with a `record`

```java
// com.example.shop.orders.PlaceOrder.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(UUID customerId, String sku, int quantity) {
    public PlaceOrder {
        if (customerId == null) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

`PlaceOrder` carries data to perform an action without promising that the order has already been created. Using a `record` keeps the structure simple, and record fields cannot be reassigned after construction.

### 4.2. Application service handles the command and publishes the event

```java
// com.example.shop.orders.OrderApplicationService.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID handle(PlaceOrder command) {
        // Order and OrderRepository belong to the module's domain/persistence layer.
        Order order = Order.place(
                command.customerId(),
                command.sku(),
                command.quantity()
        );

        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now()
        ));

        return order.id();
    }
}
```

In this example, `Order` and `OrderRepository` are domain/persistence components implemented separately; the code focuses on showing the boundary command → processing → event.

- `handle(PlaceOrder)` is the execution entry point for the **command**.
- `@Transactional` places saving the order and publishing the event within the business transaction context.
- `publishEvent(...)` announces the **event** to Spring's application event system.
- `OrderApplicationService` does not need to inject `InvoiceService` or `NotificationService` just to trigger downstream tasks.

### 4.3. Events are stable, minimal messages

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The event contains an event ID for tracking and deduplication, the order ID so listeners can look up data within their permissions, and the occurrence timestamp. In a real system, a schema version or other required data may be added according to the module's public contract.

Prefer **immutable** events; avoid passing a mutable/lazy-loaded JPA entity to another module. For `invoicing` to listen to `OrderPlaced`, the event type must reside in the `orders` module's public API (such as an exported root package), avoiding having listeners access internal classes of the publishing module.

## 5. Listeners Receiving Events in Spring Modulith

A listener in the `invoicing` module can handle `OrderPlaced` without `orders` knowing about `invoicing`:

```java
// com.example.shop.invoicing.InvoiceOnOrderPlaced.java
package com.example.shop.invoicing;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceOnOrderPlaced {

    private final InvoiceService invoices;

    InvoiceOnOrderPlaced(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.createIfAbsent(event.orderId());
    }
}
```

`InvoiceService.createIfAbsent(...)` is an illustrative invoicing operation: processing the same `orderId` multiple times still results in only one invoice. Uniqueness must be enforced at the data layer—for instance, a unique constraint on `order_id`—because a simple "does it exist yet?" check is vulnerable to race conditions.

Spring Modulith's `@ApplicationModuleListener` combines the concepts of:

- `@TransactionalEventListener`: executes when the event-publishing transaction commits successfully (`AFTER_COMMIT` phase by default).
- `@Async`: runs the listener asynchronously, decoupled from the main business call.
- `@Transactional(propagation = REQUIRES_NEW)`: runs the listener in its own transaction.

Because of this, an invoicing error occurring **after commit** does not automatically roll back the saved order. This fits tasks that can complete later and accept **eventual consistency**.

### Notes on the annotations

| Listener type | Typical timing | Impact on source transaction |
| --- | --- | --- |
| `@EventListener` (default) | Runs immediately when `publishEvent` is called, usually on the same thread | Exceptions can propagate back to the publisher and trigger rollback |
| `@TransactionalEventListener` | After successful commit by default; not async on its own | Source transaction already committed; manage a new transaction when writing data |
| `@ApplicationModuleListener` | Post-commit, asynchronous, and uses a new transaction | Well suited for decoupling processing across modules |

`@TransactionalEventListener` requires an active transaction by default to receive events; events published outside a transaction are normally not delivered unless `fallbackExecution` is explicitly configured. Conversely, a plain `@EventListener` does not require a transaction.

**Do not use events to dodge returning a result:** if placing an order strictly requires reserving stock before reporting success, the `orders` flow needs a synchronous command call to `inventory`'s API or a stateful orchestration workflow. Having an async listener reserve stock while immediately returning "order placed successfully" violates the contract if the system promises stock is already secured.

## 6. When Should You Call Another Module's Command API?

Suppose the `inventory` module provides a contract:

```java
// com.example.shop.inventory.ReserveStock.java
package com.example.shop.inventory;

import java.util.UUID;

public record ReserveStock(UUID orderId, String sku, int quantity) {}

// com.example.shop.inventory.InventoryOperations.java
package com.example.shop.inventory;

public interface InventoryOperations {
    ReservationResult reserve(ReserveStock command);
}
```

`ReservationResult` is a business result defined in `inventory`'s API (for example: stock reserved successfully or rejected due to insufficient stock).

If `orders` must **know the outcome immediately** to decide whether to create or reject the order, calling `inventoryOperations.reserve(command)` makes sense. This is an intentional dependency on a module's **public API**. If this dependency creates a dependency cycle, revisit the call direction or introduce an orchestrating module.

Conversely, if `orders` only wants to announce "an order was placed" so other modules can handle auxiliary work on their own, the `OrderPlaced` event is more appropriate.

A single business flow can use both:

```text
HTTP request
   -> PlaceOrder (command to orders)
       -> ReserveStock (command to inventory, result required)
       -> Order saved successfully
       -> OrderPlaced (event)
           -> invoicing creates invoice
           -> notifications sends notification
```

**Commands and events are not opposites.** Commands initiate and direct actions with an accountable handler; events express resulting facts and allow multiple modules to react as needed.

## 7. Transactions, Errors, and Reliability

Events and commands describe **semantics**; how they are dispatched and received determines technical characteristics.

### 7.1. Synchronous events do not automatically reduce runtime coupling

When using a synchronous `@EventListener`, the publisher does not import the listener, yet it can still **suffer the listener's errors and runtime latency**. If a listener throws an exception inside the same transaction, the originating business operation can roll back. Therefore, "using events" does not automatically mean transactionally independent communication.

### 7.2. Post-commit listeners create a separate failure boundary

With `@ApplicationModuleListener`, an order can already be committed while invoice creation is still pending or failing. APIs and user interfaces should reflect reality: "order placed" does not automatically imply "invoice issued."

If the process shuts down right after commit, an async event **risks not reaching the listener** when relying solely on in-memory callbacks.

### 7.3. Event Publication Registry and retry mechanisms

Spring Modulith provides the **Event Publication Registry** to persist records of events to be delivered to each transactional listener when an appropriate storage starter (JDBC, JPA, or MongoDB) is used. When a listener completes successfully, the publication is marked complete per configuration. On failure, the publication is retained/tracked so it can be resubmitted according to application policy. Configure the storage backend, monitoring, and recovery appropriately; merely adding `@ApplicationModuleListener` does not mean durable storage is enabled.

Practical implications:

- If a listener fails or the application crashes, incomplete or failed publications may need to be **replayed**.
- Listeners must be **idempotent** because the same event can be processed multiple times via retries, crash recovery, or concurrency.
- The registry supports tracking and recovering event delivery within the application; it **does not automatically turn internal events into Kafka/RabbitMQ messages**. Sending events to a broker is a separate externalization concern.
- Do not assume events across multiple listeners are processed in a global order, nor assume exactly-once delivery.

For example, `InvoiceOnOrderPlaced` should create an invoice using the business key `orderId` with a unique constraint, rather than "always inserting a new invoice whenever the event arrives."

## 8. Designing Clean Contracts Between Modules

### 8.1. Who owns an event?

The module that produces the business fact should own its event type. `orders` publishes `OrderPlaced` because `orders` has the authority to confirm an order was placed; `invoicing` must not emit `OrderPlaced` just because it created an invoice.

Public events should be stable, carry minimal useful information, and have clear names. When a contract changes, assess the impact on all subscribers; reducing compile-time dependencies does not mean event schemas need no governance.

### 8.2. Distinguish business facts from technical intent

Consider two statements:

- "The order has been paid" → `OrderPaid` is an **event**, useful to accounting, shipping, and customer support.
- "Send payment email to customer" → `SendPaymentEmail` is a **command**, targeting a specific job owned by the notification service.

Naming an event `SendPaymentEmailEvent` just to trigger a handler often disguises a command as an event. Still, an event like `PaymentEmailRequested` can be valid if "an email request was recorded" is genuinely a **domain business fact**. Decide by meaning, not by an `Event` suffix.

### 8.3. Avoid publishing events prematurely

Incorrect semantics:

```java
// Do not publish OrderPlaced before confirming order placement succeeds.
events.publishEvent(new OrderPlaced(eventId, orderId, occurredAt));
validatePaymentAndPlaceOrder();
```

It is much sounder to validate preconditions, establish valid business state, persist data, and then publish the event within the same transaction; post-commit listeners only run when the transaction commits successfully. If the business genuinely needs to announce that *a request was received*, create an accurately named event like `OrderPlacementRequested` with its own state contract.

### 8.4. Do not share internal domain objects

Do not pass an entire `Order` entity with JPA relationships and internal behavior in an event for every subscriber to access directly. Receiving modules become coupled to `orders`'s internal structure, risk post-commit lazy-loading failures, and make schema upgrades harder.

Publish small, immutable data (IDs, timestamps, contract-critical values) and expose explicit public APIs only when extra lookups are needed.

## 9. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using a `ReserveStockRequested` event to mimic a command needing an immediate answer | Caller reports success before knowing whether stock is available | Use a command via an explicit API or design a stateful workflow |
| Using synchronous `@EventListener` for slow auxiliary tasks | Extends transaction duration; auxiliary failure breaks main flow | Consider post-commit, asynchronous listeners |
| Using `@ApplicationModuleListener` and assuming every event is always recovered | Tasks lost on crash if durable registry and recovery are unconfigured | Configure the Event Publication Registry and resubmission policy |
| Listener unconditionally inserts another invoice every time it receives the event | Duplicate data on retries | Use idempotency keys and unique constraints |
| Publishing an event before validating state | Subscribers see "already happened" when the fact is not yet true | Publish events at valid state-transition points |
| Event carries a JPA entity or private model | Leaks module boundaries, couples to persistence | Create public, immutable event DTOs/records |
| Vague `DoSomethingEvent` | Contract and ownership become unclear | Name after meaningful business facts |
| Assuming application events equal a message broker | Wrong assumptions about infrastructure and durability | Distinguish in-process application events from broker externalization |

## 10. Practice: Distinguishing Commands and Events

Classify the following statements as commands or events before checking the answers:

1. "Cancel order #42 if the customer is still allowed to cancel."
2. "Order #42 has been cancelled."
3. "Refund transaction #7."
4. "Inventory has reserved 3 items."
5. "Generate a PDF invoice for order #42."
6. "Invoice #99 has been issued."

<details>
<summary>Answers and rationale</summary>

1. **Command** `CancelOrder`: a request that can fail based on business rules.
2. **Event** `OrderCancelled`: a fact that has occurred.
3. **Command** `RefundPayment`: instructs the payment system to execute and report the outcome.
4. **Event** `StockReserved`: the stock-reservation outcome has occurred.
5. **Command** `GenerateInvoicePdf`: requests a specific piece of work.
6. **Event** `InvoiceIssued`: announces a completed outcome.

</details>

**Implementation exercise:** In a Spring Modulith application with `orders`, `invoicing`, and `notifications`, create `PlaceOrder` and `OrderPlaced`; publish the event after saving the order successfully; write two separate listeners for `OrderPlaced`. Verify three scenarios yourself: when the order rolls back, post-commit listeners do not run; when sending an email fails, the order still exists; when replaying the same event, no duplicate invoice is created. These are strong criteria for validating command/event choices and transaction boundaries.

## Key Takeaways

- A **Command** requests an action: "Do X", has an accountable handler, and may return an error or result.
- An **Event** states a fact: "X happened", and can be observed independently by multiple modules.
- In Spring Modulith, `ApplicationEventPublisher` publishes events; `@ApplicationModuleListener` supports post-commit, asynchronous execution in a separate transaction.
- When events require reliable delivery, account for the Event Publication Registry, retry policies, and listener idempotency.
- Choose a command when the main flow **needs the result to decide success or failure**; choose an event to announce business state transitions to interested parties.

**Official references:**

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith – ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
