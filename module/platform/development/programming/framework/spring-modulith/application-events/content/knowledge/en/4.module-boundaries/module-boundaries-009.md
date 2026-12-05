# Boundary Violations in Spring Modulith: Identifying, Verifying, and Fixing Boundaries Properly

In a Spring Modulith system, splitting source code into multiple packages is only the first step. **Module boundaries** truly hold only when each module has a clear business responsibility, owns its data and rules, and interacts with other modules solely through intentionally designed public contracts.

A **boundary violation** happens when a module crosses this boundary: referencing internal structures of another module, forming a dependency cycle, calling a disallowed module, or sharing write access to data against ownership rules. Some violations are caught automatically by Spring Modulith; others only surface when examining transactions, events, data ownership, and runtime behavior.

This lesson belongs to the **Module boundaries** chapter, using an e-commerce application with `orders`, `inventory`, `billing`, and `notifications` modules as an example. The focus is on how to spot *where the violation is*, *why it is dangerous*, *what tooling can verify*, and *how to refactor while keeping business semantics intact*. Spring Modulith application events illustrate how to reduce coupling between modules, process post-commit, and coordinate reliably.

## 1. What do boundaries protect?

Suppose the project has this structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── Orders.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── DefaultOrders.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       ├── Stock.java
│       └── StockRepository.java
├── billing
│   └── internal
│       ├── InvoiceService.java
│       └── OrderPlacedListener.java
└── notifications
    └── internal
        └── OrderConfirmationListener.java
```

Under default configuration, Spring Modulith treats **direct packages under the application package** as application modules. Here `orders`, `inventory`, `billing`, and `notifications` are the modules. Each module's root package serves as its public API; sub-packages such as `orders.internal` are implementation parts unless explicitly exposed via a named interface.

Boundaries protect four kinds of responsibilities:

| Responsibility | Example | How to protect |
| --- | --- | --- |
| **Business rules** | `orders` decides whether an order may be cancelled | Behavior goes through application/domain services of `orders` |
| **Data** | `inventory` computes and mutates available stock | Other modules do not directly write to inventory's tables or repositories |
| **Source-code API** | `Orders.place(...)` and `OrderPlaced` are public contracts | Do not import types under `orders.internal` |
| **Dependency direction** | `notifications` knows `OrderPlaced`, `orders` does not know the email sender | Keep the dependency graph directed and acyclic |

A module can have a `public` Java class that is still **architecturally internal**. The `public` keyword only grants access to the Java compiler; it does not mean the class is exposed to other modules under Spring Modulith conventions.

## 2. Classifying boundary violations

Common defects fall into the following categories:

| Error group | Symptom | What tooling can catch |
| --- | --- | --- |
| Accessing internal implementation | `billing` imports `orders.internal.OrderRepository` | `ApplicationModules.verify()` with appropriate module structure |
| Cyclic dependency | `orders → inventory → orders` | `ApplicationModules.verify()` |
| Exceeding `allowedDependencies` | A module restricted to `orders` calls `inventory` | `ApplicationModules.verify()` when restrictions are declared |
| Public API abuse | Exporting entities or opening overly broad named interfaces | Requires design review; tooling cannot judge which API is too broad |
| Violating another module's data | Using `JdbcTemplate` from `orders` to update the invoices table directly | Primarily via review, business tests, DB policies |
| Wrong ownership via events | A `billing` listener updates order status, or an event has misleading semantics | Primarily via review and tests |
| Unintended transaction coupling | A secondary listener rolls back the order placement transaction | Tests and reviewing listener/transaction usage |
| Missing retry/idempotency guarantees | Processing an event twice creates two invoices | Tests and persistence controls, not structural verification |

**Very important:** Passing Spring Modulith verification means the dependency structure obeys the rules the tool knows about. It **does not prove** that all business rules, data update permissions, transactions, or event deliveries are correct.

## 3. Violation type 1: accessing another module's internal package

### 3.1. Invalid example

The `billing` module wants to fetch order details to generate an invoice. The developer takes the shortest path:

```java
// Inside com.example.shop.billing.internal
package com.example.shop.billing.internal;

import com.example.shop.orders.internal.OrderRepository; // Boundary violation
import org.springframework.stereotype.Service;

@Service
class InvoicePreparationService {

    private final OrderRepository orderRepository;

    InvoicePreparationService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    // ... queries internal Order entity to create an invoice
}
```

This snippet assumes `OrderRepository` is declared `public`, so the Java compiler allows the import. Even so, it is still a **dependency on the `orders` module's implementation**.

Consequences:

- `billing` depends on `orders`'s schema and `Order` entity.
- Persistence changes inside `orders` can break `billing` even when business contracts have not changed.
- Data-reading logic may bypass validation, security, or rules in services.
- If updates are allowed, the order-owning module loses control over its invariants.

### 3.2. How to fix: public query API or event snapshot

One option is exposing a small read API:

```java
// Inside com.example.shop.orders
package com.example.shop.orders;

import java.util.UUID;

public interface OrderQueries {
    OrderSummary findForBilling(UUID orderId);
}
```

```java
// Inside com.example.shop.orders
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummary(
    UUID orderId,
    BigDecimal payableAmount,
    String currency
) {}
```

Now `billing` depends on `OrderQueries` and `OrderSummary` in `orders`'s public API package. `orders.internal` is responsible for mapping entities into DTOs.

If `billing` needs **data as of the time of the event** rather than current live data, the `OrderPlaced` event can carry the required immutable snapshot. Choose based on business needs: querying current state and receiving a historical snapshot are two distinct contracts.

### 3.3. When is a sub-package accessible?

If a sub-package genuinely represents a shared contract between modules, Spring Modulith supports **named interfaces** for selective exposure. That must be an intentional decision, not a way to legalize every import under `internal`.

## 4. Violation type 2: cyclic dependencies between modules

Consider this chain:

- `orders` calls `inventory` to reserve stock.
- `inventory` calls back to `orders` to check order status.
- A small change on one side easily forces changes on the other.

```mermaid
flowchart LR
    O[orders] -->|reserveStock| I[inventory]
    I -->|getOrderStatus| O
```

This is a **module dependency cycle**. It makes testing, isolating changes, and defining orchestration ownership difficult.

### Fixing cyclic dependencies by decision authority

Several approaches exist depending on business needs:

**Option A — Pass required data alongside the command.** When requesting a stock reservation, `orders` supplies `orderId`, `sku`, and `quantity`. If `inventory` only needs those values, it should not call back to `orders` for unrelated information.

```java
// Public API of inventory
package com.example.shop.inventory;

import java.util.UUID;

public record ReserveStock(UUID orderId, String sku, int quantity) {}

public interface InventoryOperations {
    ReservationResult reserve(ReserveStock command);
}
```

`ReservationResult` is a business outcome DTO that should be defined in `inventory`'s public API; the implementation decides whether stock is sufficient.

**Option B — Place coordination flow into an explicit orchestrator module.** If multiple modules must execute interdependent steps in sequence, a workflow/application service in an appropriate module can coordinate via public APIs while keeping dependencies acyclic.

**Option C — Use domain events for facts that occurred.** If `inventory` only needs to be notified "the order was cancelled", it can register a listener for `OrderCancelled` published by `orders`; `orders` does not need to call `inventory`'s internal services directly.

Note: using events **does not automatically** eliminate every cycle. If `orders` also imports classes from `inventory` while `inventory` imports event classes from `orders`, the compile-time graph can still form a cycle. Re-establish dependency direction or use proper contracts/orchestration.

## 5. Violation type 3: depending on a disallowed module

Spring Modulith supports declaring the list of modules a module is permitted to depend on via `@ApplicationModule`.

For example, the team stipulates that the `billing` module may depend only on APIs belonging to `orders`:

```java
// com/example/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.billing;
```

When module structure and dependencies are properly detected, if `billing` imports an API from `inventory`, `ApplicationModules.verify()` can report a violation of that restriction. `allowedDependencies` expresses a **module-level constraint** established by the team, not the list of packages the Java compiler permits under language rules.

You can also restrict at finer granularity with named interfaces:

```java
// com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

```java
// com/example/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.billing;
```

This example fits a system placing shared events in `orders.events`. When applied, `billing`'s listener must import types from that exported package and use only the permitted interfaces. If events live in the root `orders` package, do not move every event into a sub-package just to add a named interface.

**Common mistake:** changing `allowedDependencies` to allow all modules just to make tests pass. Doing so defeats the purpose of the design rule. Ask whether the emerging dependency is a valid business need or a symptom of misplaced responsibility.

## 6. Violation type 4: overly broad public API leaking the domain model

Even without importing `*.internal`, boundaries remain weak if a module exposes entire entities and repositories in its API package.

Example that should not be exposed:

```java
// Orders API exposing an entire mutable entity
public interface Orders {
    OrderJpaEntity findOrder(long id);
    void save(OrderJpaEntity order);
}
```

Callers can manipulate persistence objects without going through controlled use cases. The code can pass structural verification while still suffering from **business contract leakage**.

A healthy API should express behaviors or read models:

```java
public interface Orders {
    OrderId place(PlaceOrder command);
    void cancel(CancelOrder command);
    OrderView findById(OrderId id);
}
```

The types `OrderId`, `PlaceOrder`, `CancelOrder`, and `OrderView` in the example are public business contracts that must be defined accordingly. A small project does not have to create every type; the goal is ensuring external modules cannot perform arbitrary mutations on internal entities.

Design criteria:

- Each write operation clearly states intent such as `cancel`, `reserve`, or `issue`.
- Return types do not let callers silently mutate internal state.
- The API is small enough that implementations can be replaced with minimal impact on other modules.
- Never expose repositories/JPA entities solely for reuse.

## 7. Violation type 5: another module mutating data it does not own

This is a very dangerous violation because sometimes **it does not appear as a Java dependency**.

For example, `billing` updates `orders`'s table on its own:

```java
// Inside billing - wrong ownership even without importing any orders class
jdbcTemplate.update(
    "UPDATE orders SET status = ? WHERE id = ?",
    "INVOICED",
    orderId
);
```

Spring Modulith checks the type/package graph and does not automatically know that the SQL statement above crosses data boundaries. Running only `ApplicationModules.verify()` can let this kind of defect slip through.

The proper design depends on requirements:

- `billing` manages invoices itself and emits `InvoiceIssued` when an invoice is genuinely created.
- `orders` can listen to `InvoiceIssued` and decide on its own whether to update order status.
- If an immediate, in-flow result is needed, `billing` calls an appropriate public API of `orders`, passing through the owning module's rules and transaction.
- If another integration reads data, expose only required queries/read models or events containing contract-defined data.

Do not use a generic event name like "OrderStatusChanged" to let another module command order status changes: **the owning module** must still decide which state transitions are permitted.

## 8. Boundary violations in application event design

Application events are a key tool for Spring Modulith to reduce inter-module coupling. Yet placing events, listeners, and transaction handling poorly still breaks boundaries.

### 8.1. Events placed in a private/internal package

For example, `orders` puts `OrderPlaced` under `orders.internal`, and `notifications` then has to import it:

```java
// Inside notifications - wrong because the event is in an internal package
import com.example.shop.orders.internal.OrderPlaced;
```

Fix it by placing public events in the `orders` API package or an intentionally exposed named interface. An event is a **contract**, not an implementation detail.

```java
// com.example.shop.orders.OrderPlaced
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
```

Do not emit entire `Order` entities, especially mutable/lazy-loaded JPA entities. Subscribers become coupled to internal representations and may fail to access lazy fields after the transaction closes.

### 8.2. Publisher knowing too many subscribers

For example, `orders` has imports like:

```java
import com.example.shop.billing.internal.InvoiceService;
import com.example.shop.notifications.internal.EmailSender;
```

Then every time an order is placed, `orders` calls `InvoiceService` and `EmailSender` directly. When adding a new module that reacts to orders, order-placement logic has to be modified even though `orders`'s rules have not changed.

If those two tasks are truly consequences after an order is placed, the solution is for the module owning the business fact to publish an event:

```java
// Inside orders's implementation, after establishing valid state
publisher.publishEvent(new OrderPlaced(
    eventId,
    order.id(),
    occurredAt
));
```

Listeners reside in each receiving module:

```java
// com.example.shop.billing.internal.OrderPlacedListener
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InvoiceService invoices;

    OrderPlacedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.createIfAbsent(event.orderId());
    }
}
```

In the example, `InvoiceService.createIfAbsent` is a hypothetical internal API of `billing`. Implement a unique business key, such as a unique constraint on `order_id`, to avoid creating duplicate invoices when events are redelivered.

The code dependency arrow in this case is **billing → orders's public event**, because `billing`'s listener imports `OrderPlaced`. `orders` does not have to import the `billing` module.

```mermaid
flowchart TD
    O[orders<br/>Publishes OrderPlaced]
    E[OrderPlaced<br/>Public API of orders]
    B[billing<br/>Listener & invoice handling]
    N[notifications<br/>Listener & notification delivery]
    O --> E
    B -.->|Imports event contract| E
    N -.->|Imports event contract| E
```

### 8.3. Using an event to disguise a command needing immediate results

Suppose the system rule is "an order is confirmed only when stock reservation succeeds". If `orders` publishes `ReserveStockRequested` and immediately returns "order placed", the caller can receive a success response even when stock is depleted.

This is a **violation of the business contract between modules**. It is not necessarily detected by `ApplicationModules.verify()`.

When an immediate decision is required, send a command via `inventory`'s public API:

```java
ReservationResult result = inventory.reserve(
    new ReserveStock(orderId, sku, quantity)
);

if (!result.successful()) {
    throw new OutOfStockException(sku);
}

// Continue confirming the order only when business conditions are met.
```

`ReservationResult`, `ReserveStock`, and `OutOfStockException` are illustrative types to declare appropriately in the application. Note that cross-module transactions still require deliberate design: reserving stock and saving the order in the same transaction vs. using compensation depends on required consistency guarantees; never infer atomicity from a command's name.

### 8.4. Same-transaction listeners propagating failures

With a default `@EventListener`, the listener typically runs synchronously at publish time. If a listener sends email slowly or throws an exception within the same transaction, order placement can slow down or roll back.

When secondary work is allowed to execute **after the order commits**, consider transactional listeners:

| Annotation | Typical execution point | Consequence |
| --- | --- | --- |
| `@EventListener` | Immediately on publish, same thread by default | Exceptions can affect the publisher/transaction |
| `@TransactionalEventListener` | After source transaction commit by default | Does not run asynchronously on its own; events outside a transaction are skipped by default unless fallback is enabled |
| `@ApplicationModuleListener` | After commit, asynchronously, in a new transaction | Helps isolate receiving module execution from the source transaction |

No listener mechanism automatically knows which tasks require synchronous consistency. Choosing phase, async execution, and transactions must be grounded in actual business contracts.

### 8.5. Using events while ignoring reliability and retries

If `orders` commits an order yet the process fails before the listener executes, side effects may not have occurred. Spring Modulith supports the **Event Publication Registry** to persist publication state for transactional listeners when an appropriate persistence implementation (such as JDBC/JPA/MongoDB) is configured.

Keep these distinct:

- **Structural boundary:** the listening module depends only on the public event.
- **Transaction boundary:** post-commit listeners are outside the already-completed order-placement transaction.
- **Operational boundary:** failed publications must be observable, validly resubmitted/retried, and safely deduplicated.

The registry supports tracking and recovery when properly configured. It does not make listeners automatically idempotent, does not guarantee exactly-once processing, and does not turn internal application events into a message broker. These are the operational preconditions for modules to have independent processing lifecycles.

## 9. Detecting violations with ApplicationModules.verify()

Spring Modulith provides the `ApplicationModules` API to recognize module structure and **verify boundaries**. In an application using appropriate Spring Modulith starters/dependencies, you can write a test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void modulesHaveValidBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The test snippet assumes the application has root class `ShopApplication` in `com.example.shop` and modules reside directly beneath the root package. Module detection can change if the application uses a different detection strategy configuration.

When run, `verify()` can report:

1. **Cyclic dependencies** between application modules.
2. **Accessing internal packages** of another module instead of exposed APIs.
3. **`allowedDependencies` violations** when a module declares that restriction.
4. Additional architectural checks corresponding to configured integrated libraries/rules (if any).

Errors usually include the module names and involved type/package relationships. Resolution should start from **the flagged dependency**, examining whether it represents a valid business need or an implementation leak.

### Before and after a typical violation

Before fixing:

```text
billing.internal.InvoiceService
    -> orders.internal.OrderRepository
    -> orders.internal.Order
```

After fixing:

```text
billing.internal.InvoiceService
    -> orders.OrderQueries
    -> orders.OrderSummary
```

Spring Modulith can allow the second relationship if `orders` is a permitted dependency. The team still needs to verify that the new API does not expose sensitive data or grant `billing` unauthorized update permissions.

### Example of `allowedDependencies` restriction

```java
// com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.notifications;
```

With that constraint in place, importing `billing.internal.InvoiceRepository` inside `notifications` violates **both** rules: accessing an internal implementation and depending on a disallowed module.

Do not fix errors by deleting the test, disabling verify, or adding every module name to the allowlist. Remove the unnecessary dependency or expose an intentional contract instead.

## 10. Defects that structural checks alone cannot catch

`ApplicationModules.verify()` is highly useful, yet does not replace code reviews, domain modeling, or integration tests.

| Behavior | Why dependency checks struggle to catch it | Additional verification |
| --- | --- | --- |
| Writing SQL into another module's tables | Need not have any dependency on Java classes | Query review, DB policies, integration tests |
| Using reflection/string-based APIs to invoke another module's internals | References do not appear directly in the type graph | Specialized static analysis, integration tests |
| Listener sends notifications twice due to retries | Module structure remains valid | Idempotency tests, unique constraints, failure/recovery tests |
| Publishing `OrderPlaced` when the actual transaction rolls back | Requires evaluating transaction lifecycle | Commit/rollback and listener-phase tests |
| Another module misinterprets event semantics | Names/types can still be valid | Contract tests, domain review, event consumption tests |
| Shared `common` holds all business logic | Can still form a valid dependency DAG | Ownership assessment, package modeling, cohesion checks |
| Slow listener causes timeouts | Runtime and resource issue | Tracing, metrics, load tests, and transaction timing tests |

When establishing boundary protection, combine **structural tests** (compile-time dependencies), **behavioral tests** (business use cases), and **operational observability** (event processing/retries/errors).

## 11. Real-world scenario analysis: orders and invoices

### Initial state: tight coupling

In a legacy codebase, upon receiving `PlaceOrder`, `orders` executes sequentially:

```text
OrderService.place()
    -> OrderRepository.save(order)
    -> InventoryRepository.decreaseStock()
    -> InvoiceRepository.save(invoice)
    -> EmailSender.send(order)
```

Problems:

- `orders` mutates `inventory` and `billing` data without going through public contracts.
- Business rules from multiple modules are tangled into one hard-to-manage transaction.
- If sending email fails, the main flow may be affected even after saving the order.
- Invoicing changes force edits to `OrderService`, preventing modules from being independent.

### Redesigning by ownership

Assume the business requires **successful stock reservation** before confirming the order, whereas invoicing and email are allowed to run afterward:

```mermaid
sequenceDiagram
    actor C as Customer
    participant O as orders
    participant I as inventory
    participant E as Application Events
    participant B as billing
    participant N as notifications

    C->>O: PlaceOrder
    O->>I: ReserveStock (public command API)
    I-->>O: ReservationResult
    alt Insufficient stock
        O-->>C: Reject order
    else Sufficient stock
        O->>O: Persist order and publish OrderPlaced
        O-->>C: Order placed successfully (after commit)
        Note over O,E: Events dispatched per transaction lifecycle
        E-->>B: OrderPlaced
        E-->>N: OrderPlaced
        B->>B: Create invoice idempotently
        N->>N: Send notification
    end
```

Note that the diagram describes the business flow conceptually. If reserving stock and saving the order happen in two uncoordinated transactions, stock reservation can succeed while saving the order fails. Compensation strategies, timeouts, and failure tests are needed when contracts demand strong consistency.

Expected valid dependency directions:

- `orders → inventory` via a public command API because a result is needed before completing.
- `billing → orders` via the public `OrderPlaced` event.
- `notifications → orders` via the public `OrderPlaced` event.
- No direct imports of `billing.internal` or `notifications.internal` from `orders`.

**Watch out:** if `inventory` also imports events/APIs from `orders`, you risk `orders ↔ inventory`. Inspect the type dependency graph globally; events reduce coupling only when placed properly, without making you immune to cycles.

## 12. Workflow for fixing a boundary violation

When architectural tests report an error, follow these steps in order:

1. **Locate the invalid link:** pinpoint the module introducing the dependency, the imported package/type, and which internal boundary or `allowedDependencies` rule was violated.
2. **Identify the business need:** does the caller need read data, a command returning a result, or merely to know an event happened?
3. **Lock down ownership:** which module has authority to decide and mutate state? Never shift ownership just to silence an import error.
4. **Choose the right contract:** public API/DTO, selective named interface, event carrying a business fact, or an orchestrator module.
5. **Refactor dependencies:** replace implementation imports with the contract; remove old direct calls and direct data updates.
6. **Evaluate transactions:** identify which flows need immediate outcomes, which tasks use post-commit listeners, and how to handle rollbacks, retries, and idempotency.
7. **Verify:** run `ApplicationModules.verify()`, business tests, transaction failure tests, and check incomplete publications if using the registry.

### Quick decision table

| Question | Direction to take |
| --- | --- |
| "I need to call another module's internal repository to fetch data." | Create an appropriate query API/read DTO or event snapshot |
| "Two modules call each other's implementations." | Clarify orchestration direction and ownership, eliminating the dependency cycle |
| "I only want to react when another business operation finishes." | Use a public application event with a listener in the receiving module |
| "I must know the result before returning success." | Call a public command API or design a stateful workflow |
| "I want to open an entire internal subpackage just to pass tests." | Expose only a narrow named interface if it is genuinely a contract |
| "Verify passes, yet data still duplicates after retries." | Check listener idempotency, unique constraints, and recovery |
| "Verify passes, yet another module updates my table directly." | Strengthen data reviews, write access controls, and integration tests |

## 13. Hands-on exercise: finding and fixing a boundary violation

Consider the following hypothetical class inside `notifications.internal`:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.orders.internal.Order;
import org.springframework.stereotype.Component;

@Component
class OrderEmailJob {

    private final OrderRepository orders;

    OrderEmailJob(OrderRepository orders) {
        this.orders = orders;
    }

    void send(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        // Fetch email address and send notification...
    }
}
```

Assume `java.util.UUID` is imported and internal types are declared `public` so the Java snippet compiles. Answer:

1. Which specific boundary does this class violate?
2. How can email-sending information be provided without letting `notifications` know about `OrderRepository` and the `Order` entity?
3. If email sending can fail after an order has been created, how should execution be structured?
4. If the same `OrderPlaced` event arrives twice, how must it be handled?
5. Which test detects the internal import violation? Which test detects duplicate email delivery?

<details>
<summary>Suggested solution</summary>

1. `notifications` imports `orders.internal`, violating Spring Modulith's default API boundary.
2. Provide a public query API returning a read DTO, or include a stable, access-appropriate snapshot in the `OrderPlaced` event.
3. Place an `@ApplicationModuleListener` listener inside `notifications` to run asynchronously after commit; use the Event Publication Registry if incomplete events need durable management.
4. Use a notification/idempotency key, persist delivery status, and account for email provider behavior; avoid treating every event delivery as a brand-new email to send.
5. `ApplicationModules.of(ShopApplication.class).verify()` checks internal access. An integration test delivering the same `eventId`/`orderId` twice checks idempotency; failure/retry tests verify recovery mechanisms.

</details>

### Extension exercise: dependency graph

What is wrong with the following graph?

```text
orders        -> inventory
inventory     -> orders
billing       -> orders
notifications -> orders
```

The `orders ↔ inventory` pair forms a cycle. Try passing the stock data needed from `orders` into a `ReserveStock` command so `inventory` does not need to call back into `orders`, or build an appropriate orchestrator module. After refactoring, verify removal of the reverse import with `ApplicationModules.verify()` and verify the stock-reservation use case remains correct when stock is insufficient.

## 14. Conclusion and key takeaways

- A **boundary violation** is a dependency or behavior exceeding a module's defined contracts and ownership.
- **Internal implementation imports**, **cyclic dependencies**, and **`allowedDependencies` violations** can be detected automatically by Spring Modulith via `ApplicationModules.verify()` when the module model and rules are configured properly.
- Not every business defect is a dependency violation. Raw SQL, overly broad public APIs, misleading event semantics, duplicate retries, or misconfigured transactions must be guarded through reviews, tests, and monitoring.
- **Public APIs, named interfaces, and application events** are contract design tools. Which one to choose depends on whether the receiving module needs to **issue a command and get a result** or **react to a fact that occurred**.
- For post-commit listeners, also think through the **Event Publication Registry, retries, idempotency, and publication observability** so module independence holds up in practice.
- When fixing violations, always start from **business ownership**, then adjust code and run tests.

**Official reference documentation:**

- [Spring Modulith — Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
