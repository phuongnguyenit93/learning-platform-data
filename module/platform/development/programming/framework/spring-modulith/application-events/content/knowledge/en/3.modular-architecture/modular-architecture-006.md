# Cross-Module Business Flows in Spring Modulith

## 1. The problem: a business process typically spans multiple modules

In a Spring Boot application structured with **Spring Modulith**, each application module is responsible for a single business capability, yet a user request rarely involves only one module. For example, placing an order may require recording the order, reserving stock quantity, confirming the order, sending an email, and updating business metrics.

If `ordering` calls the internal repositories of `inventory`, `notification`, and `analytics` directly, the codebase quickly becomes entangled with cross-module dependencies. Conversely, if everything is converted into application events without designing state, transactions, and error handling, the system risks saving an order without reserving stock, sending duplicate notifications, or dropping a business step.

A **cross-module business flow** is a sequence of steps coordinating multiple application modules to achieve a shared business outcome. Designing this flow requires clearly answering:

1. Which module owns the data and rules for each step?
2. When is a synchronous result required, and when can downstream reactions occur via events?
3. Which transaction has committed, and when does the next step begin?
4. If a step fails or is re-executed, how does the system recover?
5. Which events and APIs are exposed without leaking internal classes?

Within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**, this lesson focuses on coordinating modules using Spring application events and `@ApplicationModuleListener`, combined with post-commit handling, the Event Publication Registry, retries, testing, and observability to build a business flow with clear boundaries.

## 2. Distinguish module boundaries from transaction boundaries

An **application module** is an architectural boundary inside the application, typically corresponding to a business-oriented package group. It is not automatically a separate process, separate database, or separate transaction. Multiple Spring Modulith modules can run in the **same JVM** and the same deployable application.

A **transaction** is an atomic boundary for the resources participating in that transaction. Two modules calling each other synchronously can participate in the same Spring transaction if they share a transaction manager and use compatible propagation settings. By contrast, post-commit listeners typically start a separate transaction: data written in the first step persists even if a subsequent step fails.

| Boundary | Question answered | Example |
| --- | --- | --- |
| Module | Who owns the behavior and may expose which contracts? | `inventory` owns stock reservation rules |
| Public API | What may other modules call or listen to? | `InventoryAvailability`, `OrderSubmitted` |
| Transaction | Which changes commit or roll back together? | Writing `Order(PENDING_STOCK)` in transaction A |
| Event | What happened, and which modules want to react? | `OrderSubmitted`, `StockReserved` |
| Workflow | Which states and steps produce a business outcome? | `PENDING_STOCK → CONFIRMED/REJECTED` |

Crucially, **module boundaries are not synonymous with transaction boundaries**. When choosing post-commit events, the development team accepts that downstream steps may finish later and require error-handling mechanisms.

## 3. Three ways to coordinate between modules

### 3.1. Direct API calls when an immediate answer is needed

If `ordering` must check selling conditions before accepting an order, the module can call `inventory`'s public API:

```java
// API exposed by inventory; repository details remain in inventory.internal.
package com.example.shop.inventory;

import java.util.UUID;

public interface InventoryAvailability {
    boolean isAvailable(UUID productId, int quantity);
}
```

```java
// Illustrative excerpt inside ordering.internal
if (!inventoryAvailability.isAvailable(productId, quantity)) {
    throw new InsufficientStockException(productId);
}
```

The advantage is an immediate result and an easy-to-follow execution path. On the flip side, `ordering` depends on the `inventory` API, and this call does not by itself solve all concurrency issues: **checking stock availability is not equivalent to reserving stock**. If two customers order the same product simultaneously, reservation logic must still protect invariants with locks, versioning, or atomic updates.

### 3.2. Publish application events when other modules should react autonomously

After creating an order, `ordering` can publish an `OrderSubmitted` event. The `inventory` module listens, performs its reservation step, and publishes the outcome. `ordering` does not need to know the listener class or repositories inside `inventory`.

```java
events.publishEvent(new OrderSubmitted(
        UUID.randomUUID(), orderId, productId, quantity));
```

An event represents a **business fact that has occurred**, unlike a command invoking an operation on another module. `OrderSubmitted` can be observed by interested modules, provided processing policies and latency expectations are clearly designed.

### 3.3. Coordinate multi-step flows with a workflow

For processes with intermediate states, multiple branches, or compensation needs, a dedicated component should be responsible for **tracking business progress**. This component could be a `fulfillment` module coordinating the outcome after stock reservation, or an application service calling the public APIs of involved modules.

Two common coordination styles:

- **Choreography:** each module listens for relevant events and publishes the next event; fewer central coordinators, but harder to trace as chains grow long.
- **Orchestration:** a coordinating module records state and requests other modules to perform steps via APIs or commands; easier to see the overall process, though care is needed not to turn it into a dumping ground for all business logic.

There is no rule forcing every flow to use only one style. In practice, an application can use direct calls to enforce business invariants, then use events for post-commit steps.

| Criterion | Direct API call | Application event | Coordinating module |
| --- | --- | --- | --- |
| Immediate result required | Suitable | Unsuitable with async listeners | Depends on the coordinated step |
| Target module awareness | Knows target public API | Publisher does not know listeners | Knows public APIs and outcome events |
| Failure handling | Errors propagate back to caller | Requires retries, registry, and monitoring | Requires state policies, timeouts, compensation |
| Multi-branch workflows | Easily turns into long call chains | Easily scattered and hard to trace | Clear place managing progress |
| Post-commit secondary steps | Can increase response latency | Very suitable | Can combine with events |

## 4. End-to-end example: order → stock reservation → confirmation → notification

Consider the following modules:

- **`ordering`**: creates an order in `PENDING_STOCK` state, publishes `OrderSubmitted`, exposes an API to confirm or reject the order; owns order status.
- **`inventory`**: receives `OrderSubmitted`, decides on stock reservation from its own data; publishes `StockReserved` or `StockRejected`.
- **`fulfillment`**: listens to outcomes from `inventory` and calls `ordering`'s **public API** to move the order to the appropriate terminal state.
- **`notification`**: receives `OrderConfirmed` or `OrderRejected` from `ordering` to send notifications once the order outcome has committed.

Happy-path flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant O as ordering
    participant DB as Database
    participant I as inventory
    participant F as fulfillment
    participant N as notification
    U->>O: submitOrder(productId, quantity)
    O->>DB: Save PENDING_STOCK (TX-A)
    O->>O: publish(OrderSubmitted)
    O->>DB: Commit TX-A
    O-->>U: orderId, PENDING_STOCK
    Note over O,I: Post-commit event processing
    O-->>I: OrderSubmitted
    I->>DB: Reserve stock (TX-B)
    I->>I: publish(StockReserved)
    I->>DB: Commit TX-B
    I-->>F: StockReserved
    F->>O: confirmIfPending(orderId)
    O->>DB: Transition to CONFIRMED (TX-C)
    O->>O: publish(OrderConfirmed)
    O->>DB: Commit TX-C
    O-->>N: OrderConfirmed
    N->>N: Send confirmation (TX-D / external I/O)
```

This is an **asynchronous flow across multiple transactions**, even though all modules run in the same application. The customer receives `PENDING_STOCK` first; only once stock reservation completes does the order move to `CONFIRMED` or `REJECTED`. If the business requires knowing the reservation outcome immediately, consider calling a synchronous public API within an appropriately designed transaction.

### 4.1. State model

```mermaid
stateDiagram-v2
    [*] --> PENDING_STOCK: Submit order
    PENDING_STOCK --> CONFIRMED: StockReserved
    PENDING_STOCK --> REJECTED: StockRejected
    CONFIRMED --> [*]
    REJECTED --> [*]
```

| Event / outcome | Owning party | Prior order status | New order status | Consequence |
| --- | --- | --- | --- | --- |
| Submission succeeds | `ordering` | None | `PENDING_STOCK` | Publishes `OrderSubmitted` |
| Stock reservation succeeds | `inventory` | `PENDING_STOCK` | Unchanged immediately | Publishes `StockReserved` |
| Confirmation after reservation | `ordering` via `fulfillment` | `PENDING_STOCK` | `CONFIRMED` | Publishes `OrderConfirmed` |
| Stock reservation fails | `inventory` | `PENDING_STOCK` | Unchanged immediately | Publishes `StockRejected` |
| Rejection after reservation failure | `ordering` via `fulfillment` | `PENDING_STOCK` | `REJECTED` | Publishes `OrderRejected` |

Keeping state and state transitions inside `ordering` prevents `inventory` or `notification` from directly updating the orders table. `fulfillment` coordinates only through public contracts and does not own order data.

## 5. Exposing event contracts on the module API

With Spring Modulith's default structure, direct subpackages under the application's base package are typically recognized as application modules. Types used by other modules go in the module's **public API**; implementation classes, listeners, and repositories stay in `internal`.

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderSubmitted.java             <-- Public API/event
│   ├── OrderConfirmed.java             <-- Public API/event
│   ├── OrderRejected.java
│   ├── OrderingWorkflow.java           <-- Order state transition API
│   └── internal
│       ├── OrderingService.java
│       └── OrderRepository.java
├── inventory
│   ├── StockReserved.java              <-- Public API/event
│   ├── StockRejected.java
│   └── internal
│       ├── StockReservationListener.java
│       └── ReservationRepository.java
├── fulfillment
│   └── internal
│       └── StockResultListener.java
└── notification
    └── internal
        └── OrderNotificationListener.java
```

Example `OrderSubmitted` contract:

```java
// ordering/OrderSubmitted.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        UUID productId,
        int quantity) {}
```

```java
// inventory/StockReserved.java
package com.example.shop.inventory;

import java.util.UUID;

public record StockReserved(UUID orderId) {}
```

```java
// inventory/StockRejected.java
package com.example.shop.inventory;

import java.util.UUID;

public record StockRejected(UUID orderId, String reason) {}
```

```java
// ordering/OrderConfirmed.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {}
```

These immutable `record`s hold the minimal data needed to express the business facts. `eventId` identifies a single event emission; `orderId` is the business key correlating steps. For systems needing multi-step tracing, you can add `correlationId`, emission timestamp, and contract version. Do not stuff JPA entities, Spring beans, or internal objects into event payloads.

When changing a contract that listeners already depend on, evaluate compatibility: adding required fields, renaming, or changing event semantics can break consumers. An event named `OrderSubmitted` must be emitted strictly with the meaning "the order was received," rather than quietly repurposed to mean "the order was confirmed."

## 6. Implementing publishers and listeners per module

The following code snippets illustrate responsibility placement. Persistence interfaces such as `OrderRepository` and `ReservationRepository`, the `ReservationOutcome` type, and email-sending logic are assumed to belong to their respective modules and must be implemented when building a runnable project.

### 6.1. `ordering`: save order then publish `OrderSubmitted`

```java
// ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderingService(OrderRepository orders,
                           ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID submitOrder(UUID productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        UUID orderId = orders.createPending(productId, quantity);
        events.publishEvent(new OrderSubmitted(
                UUID.randomUUID(), orderId, productId, quantity));
        return orderId;
    }
}
```

Creating an order in `PENDING_STOCK` status is `ordering`'s sole responsibility. `publishEvent(...)` runs inside a `@Transactional` method; transactional listeners handle it according to their configured phase. If the order-creation transaction rolls back, post-commit listeners are not triggered.

Note: `ApplicationEventPublisher` is an event-publishing mechanism **within the Spring application** and does not push data to Kafka/RabbitMQ by default. If events must reach external systems, you must design dedicated integration channels and delivery semantics.

### 6.2. `inventory`: process post-commit and publish outcome

```java
// inventory/internal/StockReservationListener.java
package com.example.shop.inventory.internal;

import com.example.shop.ordering.OrderSubmitted;
import com.example.shop.inventory.StockReserved;
import com.example.shop.inventory.StockRejected;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class StockReservationListener {

    private final ReservationRepository reservations;
    private final ApplicationEventPublisher events;

    public StockReservationListener(ReservationRepository reservations,
                                    ApplicationEventPublisher events) {
        this.reservations = reservations;
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderSubmitted event) {
        ReservationOutcome outcome = reservations.reserveOnce(
                event.orderId(), event.productId(), event.quantity());

        if (outcome.reserved()) {
            events.publishEvent(new StockReserved(event.orderId()));
        } else {
            events.publishEvent(new StockRejected(
                    event.orderId(), outcome.reason()));
        }
    }
}
```

Here, `reserveOnce(...)` is **designed** as an idempotent operation: if the same order is reprocessed, it returns the previously stored reservation outcome rather than deducting stock again. Implementation can use a unique constraint on `orderId` and concurrency-safe stock updates. This is a requirement on the illustrative repository class, not behavior automatically supplied by Spring Modulith.

`@ApplicationModuleListener` in Spring Modulith combines transaction-based application event listening with asynchronous execution and a dedicated transaction for the listener. The fitting model here is that `OrderSubmitted` is processed only after the order-creation transaction commits successfully. The listener's stock-reservation transaction is independent of the original order transaction.

### 6.3. `fulfillment`: finalize state via public API

```java
// ordering/OrderingWorkflow.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderingWorkflow {
    void confirmIfPending(UUID orderId);
    void rejectIfPending(UUID orderId, String reason);
}
```

```java
// fulfillment/internal/StockResultListener.java
package com.example.shop.fulfillment.internal;

import com.example.shop.inventory.StockReserved;
import com.example.shop.inventory.StockRejected;
import com.example.shop.ordering.OrderingWorkflow;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class StockResultListener {

    private final OrderingWorkflow orders;

    public StockResultListener(OrderingWorkflow orders) {
        this.orders = orders;
    }

    @ApplicationModuleListener
    public void on(StockReserved event) {
        orders.confirmIfPending(event.orderId());
    }

    @ApplicationModuleListener
    public void on(StockRejected event) {
        orders.rejectIfPending(event.orderId(), event.reason());
    }
}
```

The implementation of `OrderingWorkflow` lives in `ordering.internal` and must perform **conditional** state transitions. For instance, `confirmIfPending()` transitions `PENDING_STOCK → CONFIRMED` only while the order is still pending; only when that transition succeeds should it publish `OrderConfirmed`. Receiving `StockReserved` again after the order is already `CONFIRMED` must not trigger infinite confirmations or duplicate events.

A common conditional update technique is:

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id
  AND status = 'PENDING_STOCK';
```

Only when the updated row count equals 1 should actions corresponding to the **first state transition**—such as publishing `OrderConfirmed`—be executed. Everything must run inside an appropriate transaction.

### 6.4. `notification`: react to the final outcome

```java
// notification/internal/OrderNotificationListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final NotificationSender sender;

    public OrderNotificationListener(NotificationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        sender.sendConfirmation(event.orderId());
    }
}
```

Notifications are sent only after the order is confirmed, not immediately after `OrderSubmitted`. A failure while sending email does not mean the confirmed order should be rolled back. For external I/O such as email or HTTP, handle duplicate invocations, timeouts, retries, and "sent but completion not yet recorded" outcomes.

## 7. Control dependency direction: avoid module cycles

A common architectural mistake is having `inventory` listen to `OrderSubmitted` in `ordering`, while `ordering` listens directly to `StockReserved` in `inventory`. At the Java type level, this creates a dependency cycle **`inventory → ordering → inventory`**, violating module boundaries.

In this example, `fulfillment` handles bridging the stock outcome back to the order via a public API. The **source-code** dependency direction looks like this:

```mermaid
flowchart LR
    I[inventory] -->|uses OrderSubmitted| O[ordering]
    F[fulfillment] -->|uses StockReserved / StockRejected| I
    F -->|calls OrderingWorkflow| O
    N[notification] -->|uses OrderConfirmed| O
```

`ordering` does not import events or internal classes from `inventory`; `inventory` does not call repositories in `ordering`. Dependencies point toward exposed APIs, and there are no cycles in this graph. This illustrates **source-code dependency direction**, which differs from the runtime order in which events travel.

If a problem genuinely requires two-way exchange, consider a dedicated contract module, a coordinating module, or redesigning business boundaries. Never introduce circular imports and assume application events have solved dependency management.

Spring Modulith can verify the module model:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {
    @Test
    void modulesRespectDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Adding this check to CI helps detect cyclic dependencies and improper dependencies on module internals. Separating an `internal` package is merely a structural convention; architectural verification is needed to catch violations during development.

## 8. Transactions and event processing timing

### 8.1. `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`

| Annotation | Timing / core semantics | Impact on the flow |
| --- | --- | --- |
| `@EventListener` | Standard Spring event listener; with the default multicaster, typically runs synchronously on publish | Listener errors can affect the publisher call and current transaction |
| `@TransactionalEventListener` | Ties the listener to a transaction phase; defaults to `AFTER_COMMIT` | Reacts only when the transaction reaches the chosen phase; does not run asynchronously by default |
| `@ApplicationModuleListener` | Spring Modulith shortcut for an asynchronous transactional event listener with its own transaction | Suitable for inter-module interactions after the publishing step commits |

Example using Spring Framework's `@TransactionalEventListener` when explicitly selecting a phase:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void afterOrderCommitted(OrderSubmitted event) {
    // Runs after the order-creation transaction commits.
}
```

With a transactional listener, events published outside a transaction are **not invoked by default** (unless `fallbackExecution` is configured). Therefore, verify the actual transaction boundary where the publisher emits events rather than assuming `publishEvent()` always fires the listener.

### 8.2. Why does "after commit" produce eventual consistency?

Consider three transactions:

- **TX-A**: `ordering` saves the `PENDING_STOCK` order, publishes `OrderSubmitted`, and commits.
- **TX-B**: `inventory` receives the event, reserves stock, publishes `StockReserved`, and commits.
- **TX-C**: `fulfillment` receives the outcome, calls `ordering` to confirm the order, and commits.

If TX-B fails, **an already committed TX-A does not roll back automatically**. During the window before B and C complete, a customer may read the order as `PENDING_STOCK`. This trade-off must be accepted and represented explicitly through states, timeouts, retries, or recovery actions.

A multi-transaction workflow lacks end-to-end atomicity like a single SQL transaction. If the business cannot tolerate intermediate states, choose a synchronous design or change where the business confirmation point is established.

## 9. Event Publication Registry, retries, and idempotency

### 9.1. What does the Event Publication Registry solve?

When a publisher commits successfully but a listener fails to finish processing, the system needs to know **which events were dispatched to transactional listeners and have not yet been marked complete**. Spring Modulith provides the **Event Publication Registry** to track publications for reliable event delivery. When backed by a persistent storage implementation and corresponding configuration (such as JDBC or JPA), the registry can retain incomplete publications across process crashes.

Conceptual flow:

```mermaid
flowchart TD
    A[Publisher emits domain event in transaction] --> B[Registry records publication for listener]
    B --> C[Publisher transaction commits]
    C --> D[Post-commit listener executes]
    D --> E{Processing succeeded?}
    E -->|Yes| F[Mark publication complete]
    E -->|No| G[Publication remains incomplete]
    G --> H[Monitor / retry / resubmit per policy]
    H --> D
```

This is a conceptual diagram of the publication lifecycle; exact behavior depends on registry configuration and the reprocessing mechanism in use. **Adding `@ApplicationModuleListener` alone does not mean durable storage or infinite automatic retries.** You must select a storage implementation and configure retry/resubmission policies matching your project's Spring Modulith version.

### 9.2. Why must listeners be idempotent?

In a system with retries, the same event or business effect may be processed multiple times. If each receipt of `OrderSubmitted` deducts inventory again, a single transient failure could cause stock to be deducted twice.

You need an idempotency key matched to the operation:

| Operation | Suggested key | Principle |
| --- | --- | --- |
| Reserve stock for an order | `orderId` | Each order has at most one valid reservation outcome under system policy |
| Confirm an order | `orderId` + current status | Transition from `PENDING_STOCK` at most once |
| Apply an individual event | `(consumerName, eventId)` | Mark as processed in the same transaction as the data update |
| Send notification | `(orderId, notificationType)` | Prevent duplicate notifications; pass an idempotency key if supported by the provider |

A minimal data model could look like:

```sql
CREATE TABLE stock_reservation (
    order_id UUID PRIMARY KEY,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL,
    result VARCHAR(20) NOT NULL
);
```

A unique constraint on `order_id` is only **part** of the solution: you must handle concurrency when updating stock quantities and return the stored outcome upon duplicate processing. For different consumers or multiple attempts on the same order, choose appropriate business keys and versioning/re-submission policies.

### 9.3. Retries must be bounded and observable

Failures fall into distinct categories:

- **Transient:** database timeouts, email provider returning 503; can be retried with backoff.
- **Data or business rules:** out of stock; typically return a `StockRejected` outcome rather than retrying endlessly like a technical error.
- **Programming or contract bugs:** event missing required data, consumer unable to parse schema; alert and fix the root cause.
- **Partially completed steps:** stock was reserved, yet updating order status failed; retry the right step or trigger compensation.

Never treat "the listener method did not throw an exception" as success if it silently swallowed a business error. Conversely, do not throw exceptions for expected business outcomes like insufficient stock; emit an explicit outcome event.

Even when the registry tracks listener publications, an HTTP request or email may succeed right before connectivity drops while recording completion, causing a redelivery. Thus, the registry and idempotency are complementary responsibilities; there is no blanket **exactly-once** guarantee for all external side effects.

## 10. When a step fails: handling and compensation

Suppose `inventory` successfully reserves stock, but `fulfillment` fails to call `ordering.confirmIfPending()`. The system may end up in this state:

```text
ordering:    PENDING_STOCK
inventory:   RESERVED
fulfillment: incomplete publication / error handling
```

The first reasonable recovery step is to **retry the order-completion step** after verifying it can be re-executed safely. If the business deadline expires and confirmation cannot proceed, an intentional compensation process is required to release the reserved stock; you cannot expect an automatic SQL rollback to undo TX-B.

Operational guidelines:

1. Every intermediate state must have a deadline or handling rule if it lingers too long.
2. Every event must be correlatable to an `orderId` and specific business flow.
3. Operations to complete, reject, or release stock must enforce valid state-transition conditions.
4. Compensation is a new business action (such as `StockReleased`), not "erasing history" of an already committed step.
5. Retries must recognize whether a step already succeeded and remain safe when results arrive late or duplicated.

Merely adding `StockReserved` and `OrderConfirmed` events does not automatically build a full saga mechanism. For long-running multi-step workflows, the team must explicitly define timeouts, cancellation criteria, compensation, and the source of truth for terminal state.

## 11. Testing cross-module flows

Tests should assert **observable behavior**, rather than only verifying that a method was called. Organize tests in layers:

| Test level | Focus | Illustrative scenario |
| --- | --- | --- |
| Architecture | Modules have no dependency cycles and do not access each other's `internal` types | `ApplicationModules.verify()` |
| Module unit | Business rules and state transitions | `reserveOnce()` does not deduct stock twice |
| Module integration | Publisher emits expected events and listener persists expected data | `PENDING_STOCK` order emits `OrderSubmitted` |
| Workflow integration | Multiple modules collaborate after commit | `OrderSubmitted → StockReserved → OrderConfirmed` |
| Failure/retry | Failures at each step preserve valid state | Listener fails once; retry creates no duplicate orders |

Spring Modulith supports **`@ApplicationModuleTest`** to test a module within its defined boundaries, alongside event-scenario testing APIs such as `Scenario` in supported versions. Example annotation on a module test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingModuleTests {
    @Test
    void placeholderForOrderSubmittedScenario() {
        // Set up business preconditions, submit an order,
        // and verify OrderSubmitted was published.
    }
}
```

This is a **structural skeleton**, not a complete test. When implementing, inject the relevant services and test components, use real fixtures, and assert outcomes. Avoid fixed `Thread.sleep()` calls to wait for asynchronous listeners; await conditions/events via Spring Modulith testing support or an await helper with an explicit timeout.

Minimum scenarios for the ordering example:

1. **Happy path:** create order, reserve sufficient stock, confirm order, publish `OrderConfirmed`, deliver exactly one logical notification.
2. **Out of stock:** reservation rejects, order transitions to `REJECTED`, `OrderConfirmed` is not published.
3. **Duplicate delivery:** redeliver `OrderSubmitted` or `StockReserved`; reserved quantity and terminal status are not duplicated.
4. **Listener failure:** intentionally fail a post-commit step; verify intermediate state and incomplete publication when using a persistent registry.
5. **Replay:** reprocess after fixing the error; workflow reaches a valid terminal state.
6. **Concurrent orders:** multiple orders compete for the last stock item; inventory never goes negative.
7. **Boundary check:** intentionally import `ordering.internal.OrderRepository` from another module to confirm architectural verification flags the violation.

## 12. Observing live flows in practice

With asynchronous processing, "API returned 200 OK" only proves the initial request was accepted; it does not prove the entire workflow finished. Monitor these simultaneously:

- **Business state:** count of `PENDING_STOCK` orders over time, counts transitioning to `CONFIRMED`/`REJECTED`, and orders stuck too long.
- **Event health:** incomplete publication count, age of the oldest incomplete publication, retry counts, and last error per listener.
- **Latency:** time from `OrderSubmitted` to `StockReserved` and from `StockReserved` to `OrderConfirmed`.
- **Correctness:** operations skipped due to idempotency, orders needing compensation or manual intervention.

A log entry can include fields such as:

```json
{
  "eventType": "StockReserved",
  "eventId": "49dba047-70b7-4c5f-a8ac-261b1d77096c",
  "correlationId": "ae1d267d-0d4e-4d98-b824-971d3e43a25f",
  "orderId": "c7e33e9d-6919-4c5f-bb38-7f26dc611bf1",
  "module": "inventory",
  "result": "RESERVED"
}
```

`correlationId` links logs across modules belonging to the same business request. If using Micrometer Tracing, Actuator, or other observability tools, combine traces/spans with these business keys. Do not log payment details, personal data, or sensitive event payloads without genuine need and appropriate safeguards.

A good operational dashboard should answer **which flows are waiting, why, and what can be done next**. Counting emitted events without monitoring incomplete publications and order states makes stuck business workflows hard to spot.

## 13. Common mistakes when designing cross-module flows

| Mistake | Consequence | Better design |
| --- | --- | --- |
| Letting another module call an `internal` repository directly | Leaks implementation details and creates cross-coupling | Use public APIs or events |
| Using async events for checks needing immediate answers | API reports success while core conditions remain unknown | Use synchronous calls for invariants requiring immediate decisions |
| Treating publishing an event as listener completion | Returns final status too early | Model `PENDING_*` states and progress |
| Ignoring dependency cycles when listening across modules | Cyclic architecture | Analyze the dependency graph; consider a coordinating module |
| Retrying listeners without idempotency | Deducts inventory or sends notifications repeatedly | Add idempotency keys and conditional state transitions |
| Swallowing listener exceptions to avoid errors | Registry thinks processing succeeded; loses recovery chance | Separate business outcomes from technical failures |
| Expecting publisher's TX to roll back previously committed steps | Inconsistent state that is hard to repair | Design independent transactions, retries, and compensation |
| Testing only the happy path | Misses bugs under duplicates, timeouts, concurrency | Test retries, failures, compensation, and architecture rules |
| Missing correlation IDs and pending-publication monitoring | Hard to trace stuck flows | Add tracing and metrics by business state |

## 14. Hands-on exercise

**Context:** A store builds a Spring Boot application with application modules `ordering`, `inventory`, `fulfillment`, and `notification`. When a customer places a single-product order, the system creates a `PENDING_STOCK` order, reserves stock, confirms or rejects the order, and sends a notification about the final result.

**Tasks:**

1. Create packages for the four modules and separate public APIs from `internal`.
2. Define `OrderSubmitted`, `StockReserved`, `StockRejected`, and `OrderConfirmed` as `record`s.
3. Write the publisher in `ordering` with `@Transactional` and the listener in `inventory` with `@ApplicationModuleListener`.
4. Write `OrderingWorkflow` allowing only `PENDING_STOCK → CONFIRMED/REJECTED`; have `fulfillment` invoke this interface based on event outcomes.
5. Add a listener in `notification` that sends only after `OrderConfirmed`.
6. Run `ApplicationModules.of(ShopApplication.class).verify()` to verify boundaries and dependency directions.
7. Configure an appropriate persistent Event Publication Registry, simulate a listener failure, and execute replay using your version's mechanism.
8. Redeliver the same event and submit concurrent orders to prove stock reservation, order state, and notifications are never duplicated logically.
9. Add logging by `orderId`/`eventId` and query `PENDING_STOCK` orders exceeding the expected deadline.

**Self-check questions:** If `inventory` deducted stock yet `ordering` remains `PENDING_STOCK`, which step would you retry, what evidence tells you the reservation already succeeded, and when should reserved stock be released? If a listener sends an email successfully right before the process stops before marking completion, how do you limit duplicate emails on retry?

## 15. Key takeaways

Designing cross-module flows in Spring Modulith starts with **business responsibilities and public contracts**. Direct calls fit when synchronous outcomes are needed; application events let modules react after a change has occurred. Post-commit listeners separate processing timing and transactions, requiring explicit modeling of intermediate states, retries, idempotency, compensation, and observability. The Event Publication Registry helps track incomplete events, yet does not replace sound business logic or guarantee exactly-once delivery to external systems. A well-designed flow has both a valid module dependency graph and testable state and recovery behavior.
