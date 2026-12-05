# Architectural Boundaries in Spring Modulith

## 1. Why Are Architectural Boundaries Needed?

In a monolithic Spring Boot application, components typically run in the same process, share a database, and can call each other through Java methods. This convenience easily leads to a system where any service can access any other business capability's repositories, entities, or implementations. When that happens, a small change can ripple across many unrelated parts.

An **architectural boundary** is a verifiable convention specifying **which data and behaviors a module owns**, **what it exposes**, and **which modules it is allowed to depend on**. Spring Modulith helps model and verify those boundaries right inside a Spring Boot application, without requiring the system to be split into separately deployed services.

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, architectural boundaries are the foundation for using **application events** for their intended purpose: the event-publishing module announces a business fact; receiving modules decide on their own how to react, so the publisher does not need to know the receiver's internal handler classes. This organization reduces coupling and protects business boundaries while paving the way for hands-on topics covering publishers, post-commit listeners, the event publication registry, retries, testing, and event observability.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish Java packages, application modules, and business boundaries.
- Choose public APIs, internal implementations, and dependency directions between modules.
- Explain when to call a synchronous API and when to publish an application event.
- Define dependency rules, verify them with Spring Modulith, and identify boundary violations.
- Recognize the impact of boundaries on transactions, consistency, and event listener reliability.

## 2. Business Modules as Units of Responsibility Ownership

Consider an e-commerce system with three capability groups:

| Module | Primary Responsibility | What Other Modules Must Not Do Directly |
| --- | --- | --- |
| `order` | Accepts orders and manages the order lifecycle | Write directly to the orders table or call internal repositories |
| `inventory` | Manages stock quantities and stock reservations | Modify inventory through a repository from `order` |
| `notification` | Sends emails and business notifications | Read `order`'s internal entities to infer sending state |

In Spring Modulith, the default model typically detects **direct subpackages under the application package** as application modules. For example, if `ShopApplication` is placed in `com.example.shop`, the packages `com.example.shop.order`, `com.example.shop.inventory`, and `com.example.shop.notification` can form three distinct modules.

```text
com.example.shop
├── ShopApplication.java
├── order/                       # Order Module
│   ├── OrderPlaced.java         # Exposed event type
│   ├── OrderOperations.java     # Exposed synchronous API
│   └── internal/                # Implementation and data store
│       ├── CheckoutService.java
│       ├── Order.java
│       └── OrderRepository.java
├── inventory/                   # Inventory Module
│   └── internal/
│       ├── StockReservationService.java
│       └── OrderPlacedListener.java
└── notification/                # Notification Module
    └── internal/
        └── OrderNotificationListener.java
```

A module here is **not** a Maven module, Gradle subproject, or microservice. Modules can share the same deployment artifact and the same JVM. Their boundaries are expressed through package structure, exposed APIs, and dependency rules verified by Spring Modulith.

> **Note:** Java's `public` does not mean an architecturally permitted API. A `public` class in `order.internal` remains an internal detail under the module model. The Java compiler may allow importing that class, yet Spring Modulith's architectural check can detect the violation.

## 3. Distinguishing Outside and Inside a Boundary

A good boundary answers three questions:

1. **Who owns the information?** `order` owns order state; `inventory` owns stock reservations.
2. **What is visible externally?** Only intentional contracts such as `OrderOperations` or `OrderPlaced`.
3. **What may external callers do?** Invoke business logic via public APIs or handle published events; never directly manipulate internal data or implementations.

### 3.1. Public API and Internal Implementation

Under the default organization, types placed **directly in the module's root package** typically belong to the exposed API; subpackages like `internal` are considered internal unless explicitly declared public.

For example, `order.OrderOperations` can expose `findOrderStatus(orderId)` for modules needing to look up status. Conversely, `order.internal.OrderRepository` exists solely to execute `order`'s business logic. If `notification` accesses `OrderRepository` to fetch a customer's email, it becomes coupled to both the data schema and persistence rules of `order`.

| Action from Another Module | Assessment | Reason |
| --- | --- | --- |
| Import `order.OrderOperations` | Valid if the dependency is allowed | Goes through a public contract |
| Receive `order.OrderPlaced` | Valid if the event is part of the public API | Depends only on event information |
| Import `order.internal.OrderRepository` | Boundary violation | Depends on private implementation and data |
| Write directly to `order`'s `orders` table | Data ownership violation | Bypasses business rules even without Java imports |
| Use JPA entity `Order` as the payload sent to all listeners | Discouraged | Exposes persistence model and mutable state |

### 3.2. One-Way Dependencies

Boundaries do not mean modules know nothing about one another at all. What must be controlled is **dependency direction and scope**. If `inventory` receives `order.OrderPlaced`, then `inventory` depends on the event type exposed by `order`. Yet `order` does not need to reference `inventory.OrderPlacedListener` or `inventory.StockReservationService`.

```mermaid
flowchart LR
    O["Order: publishes OrderPlaced"] --> P["Application event"]
    P --> I["Inventory: listener"]
    P --> N["Notification: listener"]
```

The diagram depicts the **runtime event flow**. In terms of **Java type dependencies**, listeners in `inventory` and `notification` import `order`'s public event, while the publisher does not import the listeners. Distinguishing these two perspectives is essential when reading module dependency diagrams.

Spring Modulith checks dependency relationships observable in source code. Having modules share a database **does not automatically** prevent cross-table access; that also relies on the team's design discipline and data testing practices.

## 4. How Do Application Events Communicate Across Boundaries?

Suppose after placing an order, the system needs to reserve stock and send a notification. A tightly coupled design might look like this:

```java
// Illustration of tightly coupled design in the order module
@Transactional
public void placeOrder(PlaceOrder command) {
    // Save order...
    inventoryService.reserveForOrder(command);
    emailService.sendOrderConfirmation(command);
}
```

Here, `order` knows about two post-processing tasks, and adding a new task may force edits to `order`. If those services or dependencies reside in another module's internal packages, this relationship also crosses architectural boundaries.

An event-driven design lets `order` announce **a fact that just happened**: the order has been created. Other modules register corresponding reactions.

### 4.1. Defining a Public Event

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, UUID customerId) {}
```

Event names are usually in the **past tense** (`OrderPlaced`, `PaymentCaptured`) to express a fact that already happened rather than an imperative command like `SendEmailNow`. The payload should carry only necessary data with stable identifiers suited for persistence and retrieval. Avoid stuffing JPA entities with lazy relationships, mutable objects, or unnecessary sensitive data into an event.

### 4.2. Publishing Events in the Owning Module

```java
// com/example/shop/order/internal/CheckoutService.java
package com.example.shop.order.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CheckoutService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    CheckoutService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void placeOrder(PlaceOrder command) {
        Order order = orders.save(Order.from(command));
        events.publishEvent(new OrderPlaced(order.getId(), order.getCustomerId()));
    }
}
```

`Order`, `OrderRepository`, and `PlaceOrder` in this snippet are illustrative domain types defined by the `order` module itself; this is an example of code organization, not built-in Spring Modulith APIs.

Point to notice: `CheckoutService` only knows Spring's `ApplicationEventPublisher` and its own module's `OrderPlaced` type. It does not need to import listeners from `inventory` or `notification`.

### 4.3. Listening to Events in Another Module

```java
// com/example/shop/inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {
    private final StockReservationService stock;

    OrderPlacedListener(StockReservationService stock) {
        this.stock = stock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        stock.reserveForOrder(event.orderId());
    }
}
```

In Spring Modulith, `@ApplicationModuleListener` helps listeners execute **asynchronously after the publishing transaction commits successfully**, with a dedicated transaction for the listener task. As a result, stock reservation does not make `order` directly dependent on `inventory`'s implementation.

However, **committing the order does not mean stock reservation has completed**. If `stock.reserveForOrder` fails, the order state and inventory state may temporarily diverge. The business workflow should define an intermediate status, such as `PENDING_RESERVATION`, along with a way to handle event failures or rejected stock reservations.

## 5. Choosing Between Synchronous Calls and Application Events

Not every interaction between modules should be turned into an event. The decision depends on the business contract and consistency requirements.

| Situation | Usually Appropriate Mechanism | Explanation |
| --- | --- | --- |
| Need an immediate answer to decide whether to accept a command | Call a synchronous public API | Caller must know the outcome before completing the operation |
| Order is created; multiple modules want to react independently | Publish an application event | Publisher does not need to know the list of downstream actions |
| Send emails or record activity after commit | Post-commit listener | Avoids sending notifications for rolled-back transactions |
| Reserving stock is a mandatory precondition before confirming an order | Synchronous API or multi-state workflow design | A post-commit event cannot return an immediate result inside the original transaction |
| Long-running business process needing coordination across multiple fallible steps | Stateful workflow/Saga with compensation | A single event does not solve the full consistency problem |

For example, if the system only confirms an order after ensuring stock is available, consider checking/reserving stock via an explicit API in a controlled workflow. If the system accepts an order in a pending state and reserves stock afterward, a post-commit event fits better. Architectural boundaries protect **business ownership**; choosing synchronous versus asynchronous protects the **timing and consistency semantics** of the workflow.

## 6. Declaring and Verifying Boundaries with Spring Modulith

### 6.1. Verifying Module Structure

Spring Modulith provides the `ApplicationModules` model to detect invalid dependencies between modules. A typical JUnit test looks like this:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifyArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Here, `ShopApplication` is the `@SpringBootApplication` class in the root package `com.example.shop`. Calling `verify()` detects violations such as dependency cycles and references to internal components of other modules according to Spring Modulith's rules. Run this test in CI so boundaries remain protected as code evolves.

For instance, if `notification.internal.EmailComposer` imports `order.internal.OrderRepository`, the architecture check flags the disallowed reference even though the Java compiler still compiles it.

### 6.2. Selective Exposure with Named Interfaces

When you want to group event types into a subpackage `order.events` instead of the `order` root package, you can explicitly expose that package using a **named interface**:

```java
// com/example/shop/order/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
```

Then `OrderPlaced` lives at `com.example.shop.order.events.OrderPlaced`, and listeners import it from that package. You can restrict `inventory` to depend only on this named interface:

```java
// com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "order::events" }
)
package com.example.shop.inventory;
```

`order::events` is the syntax denoting the `order` module and its `events` named interface. This declaration illustrates how to restrict allowed dependency relationships. If `inventory` also needs another synchronous API from `order`, design and declare the corresponding contract rather than arbitrarily importing `order.internal` to bypass the constraint.

**The two event placement approaches in section 4 and section 6.2 are alternative organizational options:** section 4 exposes events in the root package, whereas section 6.2 moves events into a subpackage and declares a named interface. Choose one consistent approach in actual source code.

### 6.3. Distinguishing Code Verification from Behavioral Verification

`ApplicationModules.verify()` checks module structure and declared dependencies in source code; it does not automatically validate the correctness of every business process. For example, this check does not prove that events are processed the right number of times, that emails are sent only after commit, or that inventory recovers after failures.

Therefore, combine:

- **Architecture checks:** no cross-imports into `internal`, valid dependencies, and no cycles.
- **Module tests:** verify that a module publishes the right event or reacts properly upon receiving an event.
- **Transactional integration tests:** verify post-commit listeners, rollbacks, retries, and idempotency per business requirements.
- **Operational observability:** monitor published events, failed listeners, and incomplete publications when appropriate tracking mechanisms are enabled.

## 7. Transactions and Reliability Do Not Stop at Code Boundaries

Spring's `ApplicationEventPublisher` is an in-application event publishing mechanism; **calling `publishEvent(...)` by itself does not turn an event into a durable message**. Safe operation depends on how listeners execute, when transactions commit, and which publication tracking mechanism is configured.

Key principles:

1. **After commit:** Listeners using `@ApplicationModuleListener` typically begin processing only after the event-publishing transaction commits. If the source transaction rolls back, post-commit tasks should not execute as though the order were confirmed.
2. **Recording publications:** Spring Modulith provides the **Event Publication Registry** to track publications for transactional listeners when using corresponding storage/configuration components. The registry supports identifying incomplete publications and resending them via configured mechanisms; verify your application's actual dependencies and configuration.
3. **Duplicate handling:** A listener may be re-executed after a failure or recovery. Design for idempotency—such as recording the `orderId` for which stock was reserved—so the same event does not reserve stock twice.
4. **Accepting asynchrony:** After `order` commits, `inventory` may not have finished processing yet. Clear business states and failure handling are needed; do not treat calling `publishEvent` as a guarantee that all tasks succeeded.
5. **No exactly-once promise:** A registry and retries improve recoverability but do not eliminate every redelivery scenario or failures occurring between an external side effect and marking completion. Business effects should tolerate duplicate processing.

Example stock reservation flow:

```mermaid
sequenceDiagram
    participant Client
    participant Order as Order module
    participant Registry as Publication registry (if configured)
    participant Inventory as Inventory listener
    Client->>Order: Place order
    Order->>Order: Save order and publish OrderPlaced
    Order-->>Client: Commit order / return order ID
    Note over Order,Inventory: Post-commit listener executes independently
    Order-->>Inventory: OrderPlaced
    Inventory->>Inventory: Reserve stock (idempotent)
    Inventory-->>Registry: Mark as processed if using registry
```

This diagram is a conceptual model: **how the registry records publications and marks completion depends on the specific storage module and configuration**; do not infer an external transport protocol from the diagram. In-process application events are not implicitly Kafka, RabbitMQ, or an inter-service messaging system.

## 8. Signs That Boundaries Are Breaking Down

When reviewing code, look out for these situations:

- `order` imports `inventory.internal.*` to reserve stock instead of going through a public API or publishing an appropriate event.
- A `notification` listener pulls an entity from `order.internal` and calls deep getters to build an email.
- Two modules write to the same table or share a repository without defining an owning module.
- An event carries an entire JPA entity or a large object graph, coupling the receiving module to the publisher's persistence model.
- Every time a listener is added, developers must modify publisher code to call a new service.
- A dependency cycle `order → inventory → order` exists, usually indicating misplaced responsibilities or APIs.
- Events are used for operations requiring an immediate answer, yet business states fail to account for delayed success or failure.

When encountering these signs, re-examine business ownership before patching with annotations. `@NamedInterface` and `allowedDependencies` are useful for **expressing a chosen architecture**, not for legitimizing arbitrary cross-references.

## 9. Self-Check Practice Exercise

**Context:** `order` publishes `OrderPlaced(orderId)` after saving an order. `inventory` must reserve stock; `notification` must send an email. The system is allowed to confirm orders in a `PENDING_RESERVATION` state before stock reservation completes.

**Design requirements:**

1. Propose three module packages and identify which module owns each repository.
2. Place `OrderPlaced` in an exposed package; ensure the publisher does not import the listeners.
3. Register `inventory`'s listener to run after commit and deduplicate by `orderId`.
4. Explain what the system needs to do if stock reservation fails after the order has already committed.
5. Add `ApplicationModules.of(ShopApplication.class).verify()` and intentionally try importing `order.internal.OrderRepository` from `notification` to observe the violation.

**Evaluation criteria:** Modules only use each other's public contracts; there are no dependency cycles; data ownership is clear; handling for asynchrony, failures, and duplicate events is described; and the architecture test catches the cross-boundary import.

## 10. Key Takeaways

Architectural boundaries in Spring Modulith clearly separate **business responsibilities**, **exposed APIs**, and **internal implementation details**, even when all modules run inside the same Spring Boot application. Application events allow a module to publish an event without knowing which modules will react. To make this design reliable, verify dependencies, choose synchronous vs. asynchronous communication appropriately, and add transaction management, a publication registry, retries, and idempotency as needed. Clean boundaries keep changes in one module from leaking into others and make event flows easier to test and observe.
