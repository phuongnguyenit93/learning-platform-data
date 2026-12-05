# Module Behavior Ownership in Spring Modulith Architecture

## 1. What module behavior ownership means

In a modular architecture, splitting source code into packages such as `order`, `inventory`, `payment`, or `notification` is only the first step. A module with clear boundaries must **own both the business decisions and the state-mutating operations within its scope**. Other modules may request an outcome or react to an event, but should not execute internal rules on behalf of the owning module.

For example, in an e-commerce system:

- `order` decides whether an order may be created, canceled, or transitioned in status;
- `inventory` decides whether a reservation request can be fulfilled and how stock quantities are updated;
- `notification` decides the content, channel, and timing for sending notifications;
- `payment` decides whether a payment transaction has been validly recorded.

If `order` directly modifies stock quantities using `inventory`'s repository, the stock-reservation behavior has effectively been moved out of the module responsible for protecting it. Whenever inventory rules change, multiple modules may have to be edited; maintaining consistency and testing also become harder.

This lesson belongs to the **Modular Architecture** chapter within **SPRING_MODULITH_APPLICATION_EVENTS**: organizing communication between Spring Modulith modules using **application events** to reduce coupling and protect business boundaries. The principle of behavior ownership explains why publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and event observability must be placed in the right responsibilities.

### After this lesson, you will be able to

1. Identify which module is responsible for executing a business behavior and protecting its invariants.
2. Distinguish behavior ownership from class placement, data ownership, and workflow orchestration.
3. Spot and fix designs where one module directly manipulates another module's internals.
4. Design communication via public APIs and application events without shifting business decision authority to event-receiving modules.
5. Connect behavior ownership with transactions, idempotency, error handling, and Spring Modulith testing.

## 2. What does business behavior include?

**Behavior** is not merely a method name. It is a meaningful operation in the business domain, typically involving precondition checks, state transitions, and enforcing constraints.

| Behavior | Owning module | Rules to protect | Results that can be exposed |
| --- | --- | --- | --- |
| Create order | `order` | Order has valid line items and proper initial status | Order ID; `OrderSubmitted` event |
| Cancel order | `order` | Cannot cancel shipped orders or violate cancellation policy | Canceled status; `OrderCancelled` event |
| Reserve stock | `inventory` | Never reserve beyond available stock; never double-reserve one request | Reservation outcome; result event if needed |
| Record payment | `payment` | Transaction ID cannot be recorded twice | Payment status; `PaymentCaptured` event |
| Send confirmation | `notification` | Choose template/channel; prevent duplicate sends per policy | Notification delivery status |

Three concepts typically go hand in hand:

- **Data ownership:** a module controls reading/writing and interpreting the data model of its domain. For instance, `inventory` manages the stock ledger and reservations; sharing a physical database does not transfer this ownership to `order`.
- **Behavior ownership:** a module decides how to validate and update state—for example, `inventory.reserve(...)` enforces reservable quantity and idempotency.
- **Communication contract ownership:** a module defines what information and request shapes external callers may use, such as a public API or the `OrderSubmitted` event.

These forms of ownership are closely related, yet not identical. A module can expose read data to another module via an API while keeping exclusive authority to mutate state. There are also behaviors that coordinate across multiple modules; in such cases, an orchestrating component is needed, while detailed rules and state updates remain inside their respective modules.

## 3. Why is splitting packages by technical layers not enough?

A common structure in monolithic applications looks like this:

```text
com.example.shop
├── controller/
├── service/
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── PaymentService.java
├── repository/
└── entity/
```

In this structure, classes from every business domain sit together in technical packages. Developers easily import repositories or entities from other domains and implement business rules in whichever service is convenient.

When splitting by business capability, each module encapsulates the application, domain, and persistence layers it owns:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderSubmitted.java          # Public event
│   ├── OrderOperations.java         # Public API (if needed)
│   └── internal/
│       ├── CheckoutService.java     # Orchestrates Order use case
│       ├── Order.java               # Order rules/state
│       └── OrderRepository.java     # Private persistence for Order
├── inventory/
│   └── internal/
│       ├── OrderSubmittedListener.java
│       ├── StockReservationService.java
│       ├── StockReservation.java
│       └── StockRepository.java
└── notification/
    └── internal/
        ├── OrderSubmittedListener.java
        └── NotificationService.java
```

In Spring Modulith's default layout, packages directly beneath the application's root package are typically identified as **application modules**. Types placed in a module's root package form its default API; subpackages such as `internal` hold internal implementations unless deliberately exposed via a **named interface**. That allows dependency verification to reflect the designed boundaries.

> A business module does not have to be a Gradle subproject, Maven module, or microservice. Spring Modulith modules can still run in the same JVM and the same Spring Boot application. Boundaries are enforced through API design, conventions, and architectural checks.

## 4. Signs a module is taking over another module's behavior

Suppose `order` accepts an order request and updates stock itself like this:

```java
// Anti-pattern illustration: a class in order knows inventory's internal repository.
@Service
class CheckoutService {
    private final OrderRepository orders;
    private final StockRepository stocks; // inventory.internal.StockRepository

    @Transactional
    public void checkout(CheckoutCommand command) {
        for (var line : command.lines()) {
            var stock = stocks.findBySkuId(line.skuId()).orElseThrow();
            stock.setAvailable(stock.getAvailable() - line.quantity());
        }
        orders.save(Order.from(command));
    }
}
```

The issue is not whether subtraction is simple or complex. The snippet makes `order` responsible for protecting `inventory`'s invariants, even though `inventory` is the module that knows what constitutes available stock, reserved stock, reservation limits, concurrency locking, and out-of-stock policies.

This design introduces at least four risks:

1. **Rule leakage:** inventory logic must be duplicated across ordering, cancellation, and exchange use cases.
2. **Data leakage:** `order` depends on `inventory`'s storage entities and schema.
3. **Concurrency hazards:** two services may update the same quantities using incompatible locking mechanisms.
4. **Hard to evolve:** when `inventory` switches to a reservation ledger, every caller writing directly to stock must be rewritten.

Cross-repository reads are also a warning sign worth reviewing, even without writes: a screen needing inventory details should call a public read API or use an appropriate read model rather than inferring another module's storage layout.

### Questions to identify the owner

For each operation, ask yourself:

- **Who has enough context to validate the rule?** That module should usually hold the rule.
- **Whose state changes?** The module owning that state must be accountable for the change.
- **If the policy changes, where should code change?** Ideally mostly inside the owning module.
- **Who has the authority to reject the request?** If `inventory` can reject stock reservation, `inventory` must execute the check.
- **Does another module only need to know the outcome?** If so, expose the outcome via an API or event rather than opening internals.

## 5. Keep behavior inside the module, expose intent or facts

Modules have two common communication styles, depending on business needs:

| Mechanism | Meaning | Suitable when |
| --- | --- | --- |
| Synchronous public API call | Caller sends a request and needs an immediate return value | Preconditions must be checked before completing the use case |
| Application event | Publisher announces a fact that occurred; listeners decide their reactions | Other modules can process after commit, independently of the publisher |

In both cases, the **receiving module still owns how the work is executed**. `order` can call `inventory.reserve(...)` through an exposed interface if reservation success must be confirmed immediately. Or `order` can publish `OrderSubmitted`, letting `inventory` reserve stock after commit when the order is allowed to enter a `PENDING_STOCK` state.

### 5.1. Example domain event with a stable payload

```java
// com/example/shop/order/OrderSubmitted.java
package com.example.shop.order;

import java.util.List;
import java.util.UUID;

public record OrderSubmitted(UUID orderId, List<Line> lines) {

    public OrderSubmitted {
        lines = List.copyOf(lines);
    }

    public record Line(UUID skuId, int quantity) {}
}
```

`OrderSubmitted` means **the order has been accepted for processing**; it does not assert that stock has been reserved. The event describes a business fact owned by `order` and carries only the required snapshot data. Never pass JPA entities or references to live in-memory services across module boundaries.

In this example, the record is exposed in `com.example.shop.order` so listeners in other modules can use it as a contract. Data must be validated when creating the order (SKU ID, positive quantity, non-empty line items). `List.copyOf` copies the list and prevents structural mutation, yet **does not replace business validation**.

### 5.2. `order` is responsible for accepting the order and publishing the event

```java
// com/example/shop/order/internal/CheckoutService.java
package com.example.shop.order.internal;

import com.example.shop.order.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CheckoutService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    CheckoutService(OrderRepository orders, ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void submit(CheckoutCommand command) {
        // Order.submit() validates order preconditions and creates PENDING_STOCK.
        Order order = Order.submit(command);
        orders.save(order);

        var snapshot = order.lines().stream()
                .map(line -> new OrderSubmitted.Line(
                        line.skuId(), line.quantity()))
                .toList();

        publisher.publishEvent(new OrderSubmitted(order.id(), snapshot));
    }
}
```

`Order`, `OrderRepository`, and `CheckoutCommand` are illustrative types inside `order.internal`, assumed to be declared in the sample application. The snippet shows **where responsibility belongs**, not a standalone compilable project from excerpts alone.

Key point: `Order.submit(command)` enforces order-creation rules and sets the initial state. `CheckoutService` coordinates the use case, persists state owned by `order`, and publishes the event. It does not call `inventory.internal.StockRepository` and does not define how stock is reserved.

### 5.3. `inventory` decides and executes stock reservation itself

```java
// com/example/shop/inventory/internal/OrderSubmittedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {
    private final StockReservationService reservations;

    OrderSubmittedListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        var requestLines = event.lines().stream()
                .map(line -> new ReservationLine(
                        line.skuId(), line.quantity()))
                .toList();

        reservations.reserveOnce(event.orderId(), requestLines);
    }
}
```

`ReservationLine` and `StockReservationService` are internal types defined by `inventory`. The listener translates data from the event contract into `inventory`'s own model; stock checks, locking, writing reservations, and deduplication reside in `reserveOnce(...)`. This keeps the publishing module unaware of stock storage structures and reservation algorithms.

Under an appropriate Spring Modulith configuration, `@ApplicationModuleListener` processes events **asynchronously after the event-publishing transaction commits successfully**, typically in a separate transaction. This is why `order` needs an intermediate state like `PENDING_STOCK`: right after creating the order succeeds, `inventory` may not have finished yet.

Business flow example:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order module
    participant E as Application event
    participant I as Inventory module
    C->>O: submitOrder()
    O->>O: Validate, save PENDING_STOCK
    O->>E: publish OrderSubmitted
    O-->>C: Commit, return order ID
    Note over E,I: Post-commit
    E-->>I: OrderSubmitted
    I->>I: Check stock, write reservation
```

The diagram shows the event path and **does not imply modules have become microservices**. In this example, `inventory` depends on `order`'s public event type; `order` does not depend on `inventory`'s implementation. That is the static dependency direction to examine during architecture verification.

## 6. Distinguish business rules, application services, and cross-module orchestration

Assigning the right owner does not mean cramming all behavior into a single entity. Inside a module, responsibilities can be subdivided further:

| Component | Responsibility | Example in `inventory` |
| --- | --- | --- |
| Domain entity/aggregate | Protect state and invariants of a business object | A reservation does not transition to `RESERVED` if quantity is invalid |
| Domain service | Execute rules coordinating multiple domain objects | Compute reservable capacity from stock ledger and existing reservations |
| Application service | Coordinate use case, transactions, and internal components | Receive reservation request, verify permissions, invoke domain service, save outcome |
| Event listener/adapter | Translate external contracts into the module's use case | Receive `OrderSubmitted`, map to `ReservationLine` |
| Repository | Read/write persistence per the owning module's needs | `StockRepository`, `ReservationRepository` |

The core principle is that **the entire chain of responsibilities belongs to the appropriate business module**. One use case can use several internal classes while still keeping clean boundaries.

### 6.1. Example: enforcing invariants directly inside the owner

```java
// Illustrative domain behavior inside order.internal
void cancel() {
    if (status == OrderStatus.SHIPPED) {
        throw new IllegalStateException("Cannot cancel a shipped order");
    }
    if (status == OrderStatus.CANCELLED) {
        return; // Explicit policy: repeated cancellation causes no new change
    }
    status = OrderStatus.CANCELLED;
}
```

`Order` protects its own cancellation policy. Controllers, listeners, or other modules must never mutate `order.status` directly to bypass this logic. When rules multiply or span entities, `order` can move logic into an internal domain service as long as ownership and contracts remain clear.

### 6.2. Who owns a workflow spanning multiple modules?

An order journey may cover order intake, stock reservation, payment, and notification. No module automatically owns every rule just because it initiates the journey.

If business requirements demand coordinating multiple outcomes, you can create a **process manager / application orchestrator** for that workflow. This component owns sequencing, coordination state, timeouts, and compensation; it must never directly manipulate entities of other modules. For example, the orchestrator can ask `inventory` to reserve stock and `payment` to capture funds via public contracts.

A pure event publish/subscribe design can also work when modules merely react independently and the workflow has clear states. Do not introduce an orchestrator when a workflow does not yet need complex coordination; equally, do not force events into a synchronous request/response mechanism when the caller needs the result right away.

## 7. Asynchronous outcomes still need an owner

Suppose `inventory` receives `OrderSubmitted` but lacks enough stock. `inventory` is the module that concludes *sufficient quantity cannot be reserved*. Meanwhile, `order` owns the decision of which status the order transitions to after receiving that conclusion.

`order` states can be designed like this:

```mermaid
stateDiagram-v2
    [*] --> PENDING_STOCK: submit
    PENDING_STOCK --> CONFIRMED: stock reserved
    PENDING_STOCK --> REJECTED: insufficient stock
    PENDING_STOCK --> EXPIRED: wait timeout expired
    CONFIRMED --> CANCELLED: valid cancellation
```

**Split of decisions:** `inventory` decides the stock reservation outcome; `order` decides how to transition order status based on that outcome. Having `inventory` execute `UPDATE orders SET status = ...` directly trespasses on `order`'s ownership even when both modules share one database.

If outcomes must flow back, design the contract carefully. For instance, `inventory` can emit an outcome event that a coordinating module receives to request an order update via a public API. **Do not blindly put a listener in `order` that imports an event from `inventory`** when `inventory` already imports `OrderSubmitted` from `order`: that can create a static dependency cycle. Structure event APIs, dependency directions, or coordinating components so the module dependency graph remains acyclic.

For a simple use case where stock reservation must complete before creating the order, a synchronous `inventory` API may be clearer to express. Business rules, transaction needs, and rollback requirements determine the choice; there is no rule that every cross-module interaction must use events.

## 8. Behavior ownership and application event reliability

Separating responsibilities only creates a sound design boundary. To make asynchronous execution safe, the receiving module must protect its behavior when events fail, are redelivered, or arrive late.

### 8.1. Idempotency belongs to the executing module

`inventory.reserveOnce(orderId, lines)` must mean: for the same valid request, **never reserve stock twice**. For example, the module can store `orderId` as the reservation idempotency key and enforce a database unique constraint to prevent concurrent executions from writing duplicates. Checking `existsByOrderId()` before inserting without transactional/unique guarantees remains vulnerable to race conditions.

A useful design criterion:

```text
Attempt 1: OrderSubmitted(42) -> reserve 3 items -> reservation(42) succeeds
Attempt 2: OrderSubmitted(42) -> finds reservation(42) -> does not deduct stock again
```

If the prior outcome and the new payload conflict, that is an anomaly to handle explicitly rather than silently overwriting data. `inventory` itself determines the right response.

### 8.2. Publisher commit differs from listener success

- `order`'s publisher must emit events in the right business context; if the source transaction rolls back, post-commit listeners must not behave as if the order was recorded.
- `inventory`'s listener can fail after `order` has committed. Therefore, receiving an order ID must never be assumed to mean stock has already been reserved.
- Listeners typically run in a separate transaction; their failure does not automatically roll back `order`'s committed transaction.
- If processing succeeds yet recording completion fails, the event may be reprocessed. Idempotency rules protect business outcomes in that case.

### 8.3. Event Publication Registry and retries

Spring Modulith provides the **Event Publication Registry** to track publications for transactional listeners when enabled with a compatible persistence component. The registry allows inspecting publications not yet marked completed and supports reprocessing according to the application's chosen strategy and configuration. Never treat a bare `publishEvent(...)` call as durable messaging guaranteeing exactly-once delivery.

Ownership remains intact during retries: the infrastructure may trigger reprocessing of `OrderSubmitted`, yet only `inventory` decides how to re-execute stock reservation, check already-processed status, and record business failures. Do not place a job inside `order` that directly patches `inventory` tables to "rescue" a failed listener.

### 8.4. Ownership-aligned observability

Signals worth monitoring include:

| Signal | Party responsible for investigating | Meaning |
| --- | --- | --- |
| Order stuck in `PENDING_STOCK` too long | Order/orchestration workflow | Missing reservation outcome or missing timeout handling |
| Incomplete publications | Event-flow operators and relevant listener owners | May require recovery or error handling |
| Duplicate reservation attempts by `orderId` | `inventory` | Check idempotency and concurrency handling |
| Abnormal email send counts | `notification` | Check deduplication and notification retries |

Including `eventId` or `orderId` in logs and traces correlates flows across modules. Distinguish **event delivery/receipt errors**, **retryable technical errors**, and **valid business rejections** such as insufficient stock: these three cases should not share the same recovery path.

## 9. Verifying boundaries with Spring Modulith

A module that "claims" behavior ownership while still allowing arbitrary imports of its internals is hard to sustain long-term. Spring Modulith provides the `ApplicationModules` model to verify module structure:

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

In this example, `ShopApplication` belongs to the root package `com.example.shop`. `verify()` detects boundary violations such as a module referencing internals of another module and invalid dependency cycles under the Spring Modulith model.

When you want to permit dependencies on only a specific interface surface, expose a **named interface**. For example, extract `order`'s events into `order.events`:

```java
// com/example/shop/order/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
```

```java
// com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = { "order::events" }
)
package com.example.shop.inventory;
```

In this approach, `OrderSubmitted` should be **moved to** `com.example.shop.order.events`, and listeners import the new path. This is an alternative layout to placing events in the root package in Section 5, not two versions of the class existing simultaneously. If `inventory` also needs another public contract from `order`, declare allowed dependencies explicitly.

Architecture checks still do not prove all invariants and asynchronous workflows behave correctly. Test where each responsibility is owned:

1. **`order` unit tests:** canceling a shipped order is rejected, orders without line items are invalid; events contain only publishable data.
2. **`inventory` unit tests:** cannot reserve beyond available stock; replaying the same `orderId` does not create a second reservation; concurrent requests do not exceed available stock.
3. **Module/integration tests:** `order` emits the expected `OrderSubmitted`; `inventory` receives it via its post-commit listener and processes it in an appropriate transaction.
4. **Failure tests:** simulate a listener error followed by reprocessing; confirm business state is not duplicated and a clear recovery path exists.
5. **Architecture tests:** intentionally import `inventory.internal.StockRepository` inside `order` and observe boundary verification catching the violation.

Spring Modulith also supports application-module-scoped testing and event testing; isolation levels and dependency wiring depend on your actual application structure. Never substitute `ApplicationModules.verify()` alone for behavioral tests.

## 10. Hands-on exercise: assigning ownership for a returns feature

**Context:** The system adds a customer return-request feature. The order must be in a valid state, inventory receives returned goods back, payment issues a refund, and the user receives a notification.

**Tasks:**

1. Identify the modules owning `requestReturn`, `receiveReturnedGoods`, `refundPayment`, and `sendRefundNotification`.
2. Sketch package boundaries. Each module puts its repository, domain rules, and application service inside `internal`.
3. Propose at least one past-tense event, such as `ReturnRequested` or `RefundCompleted`, whose payload contains no JPA entities.
4. Indicate which steps need synchronous results and which can happen post-commit; introduce waiting states for asynchronous steps.
5. Describe scenarios where the return event is received twice, refund fails, and the user submits duplicate requests. Who has the authority to protect each invariant?
6. Write an `ApplicationModules.of(ShopApplication.class).verify()` test and a business test for duplicate-processing prevention.

A reasonable split of authority is `order` owning return policy and order status; `inventory` confirming receipt and adjusting stock; `payment` protecting once-only refunds per business key; and `notification` sending messages. A coordinating component, if needed, manages sequencing and return-journey status without directly manipulating entities of the four modules.

**Self-check:** If the refund policy changes, do most changes stay inside `payment`? If the inventory model changes, does `order` have to import a new repository? If push notifications are added, must `order`'s publisher change? The fewer cross-boundary edits required, the clearer your behavior ownership.

## 11. Principles to remember

- A module owns **decisions, invariants, and state mutations** for the business domain it oversees; it can organize those responsibilities across entities, domain services, and application services.
- Expose only **necessary contracts**. Code in other modules should not read/write another module's repositories, entities, or internal implementations directly.
- Application events describe **facts that occurred**; consumers decide appropriate behaviors on their own. Publishers do not need to know listeners.
- Asynchronous post-commit processing introduces windows where state is temporarily unsynchronized. Workflows need explicit pending states, failure outcomes, timeouts, and reprocessing rules.
- The Publication Registry, retries, and observability support reliable event operations, while the behavior-owning module must enforce **idempotency** and its own invariants.
- Architecture verification with Spring Modulith keeps communication surfaces clean; business and transaction tests are what prove rules work properly.

When these ownership boundaries are clear, the system can add or modify listeners with minimal impact on publishing modules, preserve each module's business accountability, and grow into a more maintainable modular monolith.
