# Cyclic Dependencies Between Modules in Spring Modulith

## 1. What is a cyclic dependency?

In a **modular architecture**, each module is responsible for a business capability and only uses contracts that other modules explicitly expose. If module `A` must know about `B`, while `B` must also know about `A`, the two modules form a **cyclic dependency**. Cycles can also span multiple modules: `A → B → C → A`.

With Spring Modulith, cyclic dependencies need to be detected even when all Java code still compiles and the application starts up. A *modular monolith* may run in the same JVM and share the same database, yet business boundaries remain sustainable only when dependency direction is kept under control.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The goal of this learning module is organizing communication between Spring Modulith modules using **application events**, reducing coupling and protecting business boundaries. Understanding cyclic dependencies helps you design publishers and listeners in the right direction, avoid creating cycles via reverse events, and prepare for post-commit processing, the event publication registry, retries, testing, and reliable event observability.

**Learning objectives:**

1. Read a module dependency graph and identify direct and indirect cycles.
2. Distinguish architectural dependency cycles, Spring bean cycles, and runtime event cycles.
3. Detect violations using Spring Modulith's `ApplicationModules.verify()`.
4. Break cycles by clarifying business ownership and choosing public APIs, application events, or an orchestrator module.
5. Avoid reintroducing cycles when adding outcome events and retries.

## 2. Reading a directed dependency graph

Treat each **application module** as a vertex. An edge `A → B` exists when `A`'s source code depends on a type belonging to `B`—for instance via method parameters, return types, fields, interfaces, or calls detected by the Spring Modulith model.

**Direct cycle:**

```mermaid
flowchart LR
    O[Order] --> I[Inventory]
    I --> O
```

**Indirect cycle:**

```mermaid
flowchart LR
    O[Order] --> I[Inventory]
    I --> P[Payment]
    P --> O
```

In the second graph, no two modules necessarily import each other directly in both directions. Yet `Order → Inventory → Payment → Order` is still a cycle, making every module in the cycle hard to evolve independently.

> **Rule for reading arrows:** Arrows here represent **source-code dependency direction**, not necessarily data flow or business execution flow. Events can travel from `order` to `inventory` while `inventory` itself imports the event class exposed by `order`.

### Distinguishing commonly confused cycle types

| Phenomenon | Example | Meaning |
| --- | --- | --- |
| **Application module dependency cycle** | `order` imports `inventory`'s API, `inventory` imports `order`'s API | Violates the goal of independent modules that must be protected |
| **Spring bean initialization cycle** | Bean A constructor-injects Bean B and vice versa | Can prevent Spring from creating beans; a distinct issue even if both appear together |
| **Internal class/package cycle** | Two classes in the same application module reference each other | Requires reviewing internal design; not automatically a cycle between application modules |
| **Gradle/Maven module cycle** | Two build subprojects depend on each other | A build-graph issue; Spring Modulith does not require each business module to be a subproject |
| **Runtime event cycle** | Listener for A emits B, listener for B continuously emits A | A runtime cycle that can exist even with no Java import cycle |

Converting service calls into events **does not automatically** eliminate architectural cycles; you must verify which module holds the event types, interfaces, and data types.

## 3. Example: public APIs yet still cyclically dependent

Suppose an e-commerce application has the layout:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderOperations.java
│   └── internal/CheckoutService.java
└── inventory/
    ├── InventoryOperations.java
    └── internal/StockService.java
```

Under Spring Modulith's default detection model, direct sub-packages under the application package are typically application modules. Default public APIs usually sit directly in the module's root package; `internal` holds implementation details.

**The `order` module** calls inventory's API to reserve stock:

```java
// com.example.shop.order.internal.CheckoutService
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryOperations;

class CheckoutService {
    private final InventoryOperations inventory;

    CheckoutService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    void submitOrder(CheckoutCommand command) {
        // Order intake steps belonging to order.
        // inventory.reserveForOrder(command.orderId(), ...);
    }
}
```

**The `inventory` module** calls order's API when stock is insufficient:

```java
// com.example.shop.inventory.internal.StockService
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderOperations;

class StockService {
    private final OrderOperations orders;

    StockService(OrderOperations orders) {
        this.orders = orders;
    }

    void rejectReservation(java.util.UUID orderId) {
        // orders.markAsRejected(orderId);
    }
}
```

`CheckoutCommand` and the commented methods are illustrative application-defined types/logic. `InventoryOperations` and `OrderOperations` can both be **validly exposed APIs**. Yet `order → inventory` and `inventory → order` still create a cycle.

**Merely changing references from `internal` classes to `public` interfaces does not remove a cyclic dependency.** Nor should adding `@Lazy` to constructor injection be treated as an architectural fix: it may alter bean creation timing, yet the module cycle remains.

### Why are cyclic dependencies harmful?

- **Unclear change boundaries:** Changing `order`'s contract impacts `inventory` and vice versa.
- **Blurred business ownership:** One module can decide or mutate state belonging to another module.
- **Hard-to-isolate tests:** Instantiating one module pulls in the other module's dependencies.
- **Hard transaction management:** Bidirectional callbacks increase the complexity of commits, rollbacks, and error handling.
- **Hard to refactor:** Replacing a persistence implementation or extracting a module can ripple in multiple directions.

## 4. Detecting cycles with Spring Modulith

Spring Modulith provides the `ApplicationModules` model to analyze application modules and verify boundaries. You can write a JUnit test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void shouldRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in root package `com.example.shop`. When module structure is detected properly, `verify()` enforces architectural rules, including **cyclic dependencies between application modules** and invalid references into another module's internals.

If both `order → inventory` and `inventory → order` edges exist, the test catches the structural violation before a specific use case fails. Run verification in CI so new features do not reintroduce cycles.

When reading an error, confirm that the root package properly covers the modules; inspect which classes/methods create each edge; check whether the reference targets a public API or `internal`; and determine whether the business requirement genuinely needs a synchronous call.

`ApplicationModules.verify()` is a structural check—it **does not prove** every business workflow is correct. For instance, `order` sending direct SQL updates to `inventory`'s tables can violate data ownership without creating an explicit Java import that verification can detect.

## 5. Breaking cycles through business responsibility

Before creating additional interfaces or a `common` package, clarify **who owns the rules and state**:

- `order` owns order intake, cancellation policies, and order status.
- `inventory` owns stock levels, reservation policies, and duplicate-reservation prevention.
- `order` can **request** stock reservation without directly updating the stock ledger.
- `inventory` can **return reservation outcomes** without directly mutating `order`'s internal entities.

If business rules allow recording an order first and reserving stock afterward, `order` can publish `OrderSubmitted` so `inventory` reacts independently. Then `order` does not need to import classes from `inventory`:

```mermaid
flowchart LR
    I[Inventory listener] --> O["Order: public OrderSubmitted event"]
```

This is a **static dependency** diagram: the `inventory` listener imports `OrderSubmitted` owned by `order`, so the direction is `inventory → order`. At **runtime**, `order` emits the event and `inventory` receives it. Distinguishing these two directions is crucial when reading Spring Modulith dependency diagrams.

This design requires a pending state such as `PENDING_STOCK`. If the business requires stock reservation to succeed before confirming the order, a post-commit event cannot return an immediate result; consider a synchronous API or an explicit orchestration workflow.

## 6. Which dependency direction does an application event remove?

An application event announces **a business fact that has occurred**. The event should belong to the module owning that fact and carry the required data snapshot, without passing JPA entities or mutable objects containing internal implementations.

### 6.1. Order's public event type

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

`OrderSubmitted` means **the order has been received**, not that stock has already been reserved. `List.copyOf` protects the list structure from mutation after event creation, though it does not replace business validation. The order-creation use case still must validate positive quantities, valid SKU IDs, and non-empty line items.

### 6.2. Publisher does not import listeners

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
    private final ApplicationEventPublisher events;

    CheckoutService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void submit(CheckoutCommand command) {
        Order order = orders.save(Order.submitPendingStock(command));

        var lines = order.lines().stream()
                .map(line -> new OrderSubmitted.Line(
                        line.skuId(), line.quantity()))
                .toList();

        events.publishEvent(new OrderSubmitted(order.id(), lines));
    }
}
```

`Order`, `OrderRepository`, and `CheckoutCommand` are illustrative types defined inside `order.internal`. The key point: the publisher only depends on Spring and code belonging to `order`. It does not need to know which listeners `inventory` has.

### 6.3. Listener preserves inventory's ownership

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
        var items = event.lines().stream()
                .map(line -> new ReservationItem(
                        line.skuId(), line.quantity()))
                .toList();

        reservations.reserveOnce(event.orderId(), items);
    }
}
```

`ReservationItem` and `StockReservationService` are internal types defined by `inventory`. `reserveOnce(...)` itself must check available stock, handle locking, persist the reservation, and prevent double reservations for the same `orderId`. `order` needs no knowledge of these details.

Spring Modulith's `@ApplicationModuleListener` supports listeners running **asynchronously after the event-publishing transaction commits**, with a dedicated transaction for the listener per annotation semantics. Consequently, order commit **does not mean** stock reservation is already finished; a pending state and subsequent outcome-handling policy are needed.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order module
    participant I as Inventory module
    C->>O: submitOrder()
    O->>O: Save order PENDING_STOCK
    O-->>C: Commit, return orderId
    Note over O,I: Post-commit listener
    O-->>I: OrderSubmitted
    I->>I: Check and persist reservation
```

**Runtime flow:** `order` publishes, `inventory` receives. **Java dependency:** `inventory` imports `order.OrderSubmitted`, whereas `order` imports no classes from `inventory`. As a result, module verification sees a unidirectional dependency instead of a bidirectional cycle.

## 7. Pitfall: response events can bring the cycle back

A common design mistake occurs when `order` publishes `OrderSubmitted`, `inventory` receives it and publishes `StockReserved`, and then `order` imports `inventory.StockReserved` to listen for it. Then:

1. `inventory → order` because inventory's listener imports `order.OrderSubmitted`.
2. `order → inventory` because order's listener imports `inventory.StockReserved`.

**The cyclic dependency still exists**, even though both modules communicate solely via events. Events do not eliminate data-type dependencies if the event type lives in the other module.

```mermaid
flowchart LR
    O[Order] -->|"imports StockReserved"| I[Inventory]
    I -->|"imports OrderSubmitted"| O
```

### 7.1. Adding an orchestrator module when the workflow needs feedback

If the workflow must feed the stock reservation outcome back into order state, you can introduce a `fulfillment` module responsible for **orchestration**. `order` and `inventory` keep their own business responsibilities; `fulfillment` depends on the public APIs of both.

```text
com.example.shop
├── order/
│   ├── OrderSubmitted.java
│   ├── OrderOperations.java
│   └── internal/...
├── inventory/
│   ├── InventoryOperations.java
│   ├── ReservationItem.java
│   ├── ReservationResult.java
│   └── internal/...
└── fulfillment/
    └── internal/OrderFulfillmentListener.java
```

```mermaid
flowchart TB
    F[Fulfillment orchestrator] --> O[Order public API and event]
    F --> I[Inventory public API]
```

`fulfillment → order` and `fulfillment → inventory`; `order` and `inventory` do not import each other. `fulfillment` owns **the sequence**, while `inventory` still owns stock reservation and `order` still owns state transitions.

```java
// Illustrative class in com.example.shop.fulfillment.internal
@Component
class OrderFulfillmentListener {
    private final InventoryOperations inventory;
    private final OrderOperations orders;

    OrderFulfillmentListener(InventoryOperations inventory,
                            OrderOperations orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        var items = event.lines().stream()
                .map(line -> new ReservationItem(
                        line.skuId(), line.quantity()))
                .toList();

        ReservationResult result =
                inventory.reserveForOrder(event.orderId(), items);

        if (result.isReserved()) {
            orders.confirmStock(event.orderId());
        } else {
            orders.rejectForInsufficientStock(event.orderId());
        }
    }
}
```

In the example, `OrderSubmitted` and `OrderOperations` belong to `order`'s API; `InventoryOperations`, `ReservationItem`, and `ReservationResult` belong to `inventory`'s API. The methods are illustrative application-defined APIs. **Note on DTO mapping:** `inventory`'s public API accepts `ReservationItem` owned by `inventory` itself, so `inventory` never needs to import `order`'s event.

When listeners run post-commit, the workflow must decide how to recover if stock reservation succeeds yet updating the order fails. Steps involving external systems also do not automatically fall inside a single atomic transaction. Orchestration must account for idempotency, timeouts, and appropriate intermediate states.

### 7.2. When is an orchestrator module unnecessary?

If `notification` simply sends an email upon receiving `OrderSubmitted`, it can listen directly without needing `fulfillment`. If `inventory` performs an independent task with no need to update `order` back, no orchestrator is needed either. Create a new module only when it genuinely owns a cross-module workflow.

## 8. Named interfaces and allowedDependencies keep boundaries explicit

When you want to place events inside `order.events` instead of the root `order` package, Spring Modulith lets you declare a **named interface**:

```java
// com/example/shop/order/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
```

In this approach, `OrderSubmitted` is **moved to** `com.example.shop.order.events.OrderSubmitted`, and listeners update their imports to the new path. This is an **alternative** to placing the event directly in `com.example.shop.order` as in Section 6; do not maintain two copies of the event class.

You can constrain `inventory` to reference only the event surface:

```java
// com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = { "order::events" }
)
package com.example.shop.inventory;
```

`order::events` references the `events` named interface exposed by `order`. Similarly, the `fulfillment` module can declare the two modules it is permitted to use:

```java
// com/example/shop/fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = { "order", "inventory" }
)
package com.example.shop.fulfillment;
```

`allowedDependencies` and `@NamedInterface` help control **the allowed dependency surface** and catch invalid imports when running architectural checks. However, these two annotations **do not automatically eliminate cycles** if modules still cross-import through exposed APIs. Fix the actual dependency graph first, then use these constraints to prevent cycles from returning.

## 9. Comparing resolution strategies

| Strategy | When to use | What to avoid |
| --- | --- | --- |
| **Reassign business responsibilities** | One module is executing rules belonging to another module | Only renaming classes while still reading/writing repositories cross-module |
| **Unidirectional synchronous public API** | Caller strictly needs a result before completing the operation | Target module invoking callbacks back into the caller and forming a cycle |
| **Application event** | Modules react independently to a fact that occurred | Publisher importing event classes placed in the receiving module |
| **Orchestrator module** | Cross-module workflow must track sequence, outcomes, timeouts, compensation | Moving all business rules and internal entities into the orchestrator |
| **Stable shared contract** | A genuinely neutral shared concept needed by multiple modules | Turning `common` into a dumping ground for all entities, repositories, and services |
| **Adjust module boundaries** | Two pieces have no independent responsibility and always change together | Forcing package splits that do not reflect the domain |

Extracting interfaces into a neutral contract module can reshape the dependency graph, yet only fits when the contract has a stable scope and carries no implementation details. If every business change requires editing `shared`, coupling has merely moved elsewhere.

Likewise, using names like `Port`, `Adapter`, `Facade`, or `Event` is not enough to prove an architecture is sound. Inspect the **actual import graph** after refactoring and re-run module verification.

## 10. Runtime event loops are a separate problem

Suppose `ApplicationModules.verify()` PASSES, yet a chain of listeners can still create a processing loop:

```text
OrderSubmitted
   → Inventory reserves stock, emits StockReserved
   → Handler updates Order, emits OrderUpdated
   → Another listener emits a stock reservation request again
   → ... keeps looping
```

This is a **runtime loop**. It can arise even when event contracts are arranged to avoid any Java import cycle.

To prevent runtime loops or duplicate effects:

1. **Emit events only after a meaningful state transition.** Once a state is already terminal, receiving the same request again must not re-emit the same chain of events.
2. **Design clear terminal states**, such as `PENDING_STOCK → CONFIRMED` or `REJECTED`, without unconditional backward transitions.
3. **Use an idempotency key** such as `orderId` or `reservationId`, paired with database unique constraints/transactions to prevent two concurrent listeners from writing duplicates.
4. **Distinguish commands from events.** `ReserveStock` is a request to act, whereas `StockReserved` is an accomplished fact; names and payloads should reflect semantics.
5. **Measure processing flows.** Include `eventId`, `correlationId`, and `orderId` in logs/tracing and monitor listener errors to detect abnormal loops.

Do not retry indefinitely on a deterministic business failure such as `INSUFFICIENT_STOCK`. Transient infrastructure errors can be retried; business rejections should be recorded in appropriate state or outcome events.

### Post-commit processing, Event Publication Registry, and retries

`@ApplicationModuleListener` suits post-commit processing when the receiver can execute independently. Spring Modulith also provides the **Event Publication Registry** to record publications for transactional listeners when the application configures appropriate persistence components, making incomplete publications observable and supporting recovery under your chosen strategy.

However, `ApplicationEventPublisher.publishEvent(...)` alone **does not guarantee durable messaging or exactly-once processing**. Listeners may be re-executed when handling failures or recovering publications. In particular, the business operation may have succeeded while marking the publication complete failed, so the module owning the behavior must enforce idempotency.

For example, `inventory.reserveOnce(orderId, lines)` must ensure receiving the same `OrderSubmitted` twice does not deduct stock twice:

```text
Attempt 1: OrderSubmitted(42) → create Reservation(orderId=42) → reserve stock
Attempt 2: OrderSubmitted(42) → Reservation(42) already exists → do not reserve again
```

Simply checking `existsByOrderId` and then saving is insufficient under concurrency: two transactions can both observe it does not exist yet. A unique constraint or appropriate locking mechanism must enforce the invariant at the data layer. If payloads for the same `orderId` differ, the module should detect the conflict instead of silently treating it as a valid duplicate event.

**Two distinct yet related goals:** Eliminating cyclic dependencies keeps architectural changes safe; the publication registry, retries, idempotency, and observability make event flows operate reliably.

## 11. Workflow for fixing a cyclic dependency error

Suppose Spring Modulith tests report a cycle `order → inventory → payment → order`. Instead of randomly moving classes into another package, proceed step by step:

1. **Draw the actual module graph:** note exactly which classes, interfaces, fields, or methods create each edge.
2. **Read the business use cases:** does each edge serve a query, a synchronous result request, or a reaction after an event?
3. **Identify behavioral ownership:** which module has sufficient context to protect invariants and mutate state?
4. **Choose dependency direction:** adjust to a unidirectional synchronous API, publish events from the fact-owning module, or extract workflow orchestration.
5. **Check transaction consequences:** does replacing a synchronous call with an event change when business confirmation happens? Are pending, failure, and timeout states needed?
6. **Re-run `ApplicationModules.verify()`**, then test behavior, after-commit execution, rollbacks, retries, and idempotency across affected modules.
7. **Keep the check in CI** so future changes do not accidentally restore the cyclic dependency.

### Example: choosing communication based on real requirements

Requirement: A customer places an order; the system must reserve stock; only when stock is available is the order confirmed, and only after confirmation is an email sent.

**Option A — Immediate confirmation required:** `order` can call `inventory`'s public API unidirectionally and receive the reservation result. `inventory` does not call back into `order`; `order` decides confirmation/cancellation itself. At the same time, design transactions and compensation according to where data is stored.

**Option B — Pending state accepted:** `order` persists `PENDING_STOCK` and publishes `OrderSubmitted`; an orchestrator module listens to the event, asks `inventory` to reserve stock, and calls `order`'s API to finalize the state. `notification` sends the confirmation email only when the order genuinely transitions to `CONFIRMED`.

These two options carry **different business semantics**. Do not choose an event just to get a pretty diagram while ignoring a requirement for immediate synchronous results.

## 12. Self-check exercises

**Exercise 1 — Find the cycle in the graph:**

```text
catalog      → pricing
pricing      → order
order        → inventory
inventory    → catalog
notification → order
```

List the vertices belonging to the cycle. Explain why `notification` is not part of the cycle given these edges. Hint: from `catalog`, there is a path `pricing → order → inventory → catalog`; there is no path from `order` back to `notification` in this graph.

**Exercise 2 — Bidirectional events:** `order` exposes `OrderSubmitted`, `inventory` imports the event to reserve stock, and then `inventory` exposes `StockReserved` and `order` imports that event. Draw the static type dependency graph. Propose an approach without bidirectional imports and identify which module is responsible for updating order status.

One approach is creating `fulfillment` depending on `order` and `inventory`, listening to `OrderSubmitted`, calling `inventory`'s API, and then calling `order`'s API to update status. `inventory` still owns reservation behavior, and `order` still owns order state.

**Exercise 3 — Testing:** Write a JUnit test using `ApplicationModules.of(ShopApplication.class).verify()`. Intentionally make `order.internal.CheckoutService` import a class in `inventory.internal` and observe the error. Then remove the reference and re-verify. Add a test that processes `OrderSubmitted` twice to prove reservations are not duplicated.

### Self-assessment questions

- Does a `public` interface guarantee there is no module cycle? **No**, because two modules can still reference each other's public APIs.
- Does turning two service calls into two opposite-direction events guarantee the cycle disappears? **No**, because each listener still imports the event type in the other module.
- Does `verify()` PASSING prove there are no runtime event loops? **No**, you must test states and processing chains.
- When should an orchestrator module be added? **When** a cross-module workflow needs one place to own sequence, outcomes, timeouts, and compensation, while each module still owns its own rules.

## 13. Takeaways

A **cyclic dependency** is a cycle in the application module graph, which can arise even when every reference uses public APIs. Spring Modulith helps detect them with `ApplicationModules.verify()`. The sustainable fix is re-establishing business ownership and dependency direction, then picking the right communication mechanism.

Application events spare publishers from knowing listeners, yet event types must stay in the module owning the business fact and reverse imports must be avoided when handling outcomes. When workflows coordinate multiple modules, use APIs or an orchestrator module with matching synchronous/asynchronous semantics. Once cycles are broken, continue safeguarding transactions, idempotency, retries, and observability so event flows stay reliable.
