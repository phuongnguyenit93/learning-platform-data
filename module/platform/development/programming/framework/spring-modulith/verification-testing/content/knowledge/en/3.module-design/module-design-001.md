# Defining Business Boundaries Before Naming Packages

In a Spring Boot application using **Spring Modulith**, each application module should represent a business capability with clear responsibilities. Creating packages like `order`, `payment`, and `repository` upfront and only then trying to split dependencies often leads to modules that exist in name only, while business rules and data remain intertwined. A more effective approach is to determine **who is responsible for what, who is allowed to request what, and which changes must be consistent** before writing the Java package structure.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design business boundaries, turn them into contracts between modules, and then use Spring Modulith's verification mechanism to detect invalid dependencies early. This lays the groundwork for `ApplicationModules`, `@ApplicationModuleTest`, event testing, data testing, and quality gates in CI.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish business boundaries from packages, technical layers, and database tables.
2. Identify modules based on use cases, *invariants*, data ownership, and transactional consistency needs.
3. Choose synchronous contracts or events so modules collaborate without accessing each other's internals.
4. Draw an acyclic dependency graph and map it to Spring Modulith's package conventions.
5. Create architecture tests that detect when code breaks the agreed boundaries.

## 2. What Is a Business Boundary?

A **business boundary** delineates the scope of responsibility and decision-making authority of a part of the application. For example, in an e-commerce system, the **Inventory** module decides how many items can be reserved, while the **Ordering** module decides how an order is created and transitions between states. Even though both know about `sku`, that does not mean they co-own the inventory table or can modify each other's data.

Three concepts to keep separate:

| Concept | Answers the question | Example |
| --- | --- | --- |
| **Business capability / module** | Which decisions is this part responsible for? | `ordering` receives and manages orders |
| **Public contract** | What are other parts allowed to call or know? | `InventoryOperations.reserve(...)`, event `OrderPlaced` |
| **Java package** | Where is source code placed to express and verify the design? | `com.example.shop.ordering`, `inventory.api` |

A good boundary typically has **high internal cohesion** (code related to the same business decision is placed close together) and **low external coupling** (other modules only know a few necessary behaviors or facts).

**Do not equate a module with a single entity or a single table.** `Order`, `OrderLine`, and order state-transition rules can belong together in `ordering`. Conversely, `Order` and `StockReservation` may appear together in the purchasing workflow yet have different business owners. You should also not treat every module in a monolith as a future microservice: a module is a logical boundary within **the same deployable application**; deciding to split out a service requires additional considerations around operations and distributed communication.

## 3. Starting from the Business: An Online Store Example

Suppose the system has the following requirements:

- Customers submit an order request containing product codes and quantities.
- The system accepts an order only when sufficient stock is reserved; two concurrent orders must not reserve more than the available quantity.
- Once the order is accepted, the system initiates the payment collection step.
- Warehouse staff can receive shipments and adjust inventory according to their own rules.
- Customer support staff look up order and payment status.

At this stage, the first question is **not** which package should hold `controller`, `service`, or `repository`. First, list the *business decisions* and who is responsible for them:

| Candidate module | Responsible for | Owned data / rules | Expected contract |
| --- | --- | --- | --- |
| `ordering` — Ordering | Creating, canceling, and managing the order lifecycle | Orders, line items, valid states, total amount locked at placement | `PlaceOrder`, event `OrderPlaced` |
| `inventory` — Inventory | Recording, allocating, and reserving stock quantities | Available stock, stock reservations, rule against over-reservation | `InventoryOperations.reserve(...)` |
| `billing` — Billing | Initiating and tracking payment collection | Payment transactions, collection status, handling duplicate notifications | Consumes `OrderPlaced`, exposes controlled payment information |

This is a **design hypothesis** that must be tested against real scenarios. If the business process dictates "payment succeeds first, then create the order", the communication sequence and orchestrator will differ. Do not choose boundaries merely because the table above looks balanced.

### 3.1. Asking Questions to Find the Right Owner

For each rule or data field, ask:

1. **Who has the authority to modify it?** For example, available stock quantity is calculated by `inventory`, not deducted directly by `ordering`.
2. **Which rule must always hold true?** For example, reserved quantity must not exceed sellable quantity.
3. **Which operations require immediate consistency?** If an order can only be confirmed once stock is reserved, the reservation result must be obtained before the confirmation decision.
4. **Who needs to know the outcome, without participating in the decision?** `billing` needs to know an order was placed to create a transaction; it does not need to directly modify the order.
5. **Which parts tend to change together for a single business reason?** Refund rules may evolve alongside payment processing, on a different cadence from stock reservation rules.

A *bounded context* in Domain-Driven Design (DDD) also helps clarify language and models, but **there is no mandatory rule that one bounded context must correspond one-to-one with a single Spring Modulith application module**. Module granularity depends on complexity, independence of responsibilities, and communication cost.

### 3.2. Distinguishing Reference Data from Write Authority

A module may store a snapshot of information from another module to serve its own business logic. For instance, `ordering` stores the **unit price at the time of placement** even though current prices are managed elsewhere. This snapshot belongs to the order's data because a confirmed order must not change when today's catalog price changes.

However, `ordering` should not update `inventory.stock_quantity` directly, call `InventoryJpaRepository`, or depend directly on `inventory.internal.StockEntity`. Those approaches turn inventory's internal details into an implicit contract, causing schema or reservation-rule changes to break the ordering module.

## 4. Choosing Collaboration Style: Synchronous Call or Event Publishing?

Boundaries become clear once you decide **which module must wait for which module**.

| Situation | Appropriate collaboration style | Reason |
| --- | --- | --- |
| Must know whether enough stock exists before accepting the order | Synchronous contract call `inventory.reserve(...)` | The reservation result is a precondition for the immediate decision |
| Order is placed and billing needs to begin processing | Publish event `OrderPlaced` | Payment can start afterward without intruding on the order-creation decision |
| A screen needs to display both order and payment status | Aggregate via a dedicated API / read model | Read needs do not grant cross-module write authority |

Illustrative business flow diagram:

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant O as ordering
    participant I as inventory
    participant E as Application Events
    participant B as billing
    Customer->>O: Place order
    O->>I: reserve(sku, quantity)
    I-->>O: Succeeded / rejected
    alt Stock reserved successfully
        O->>O: Save accepted order
        O->>E: OrderPlaced
        E-->>B: Deliver event
        B->>B: Initialize payment transaction
    else Insufficient stock
        O-->>Customer: Reject order
    end
```

**Note on transactions:** This is a responsibility diagram; it does not assume every step shares one transaction or that event delivery is guaranteed to be processed. If `ordering` and `inventory` share the same database and transaction, stock reservation and order persistence can be designed to be consistent together. When they participate in separate transactions, you must design compensation or a saga workflow. With asynchronous event handling, you must account for duplicate events, handler failures, and replay capability. Spring Modulith's event publication registry helps track delivery to listeners; you still need to define clear semantics and test failure scenarios.

Events should carry **a business fact that has occurred** (`OrderPlaced`) rather than an implementation command (`RunBillingJpaInsert`). The payload should contain only necessary, stable facts; do not pass JPA entities from the publishing module to the receiving module.

## 5. Six-Step Process Before Creating Packages

### Step 1 — Sketch the use case flow and note business verbs

For example: *place order → reserve stock → accept order → request payment*. Also record the failure path: *insufficient stock → reject order*. Avoid starting with a list of classes, as that easily overlooks business behaviors and conditions.

### Step 2 — Group decisions that share rules and lifecycles

Group rules for "reserve, release, add stock" into `inventory`; group "create, cancel, transition order status" into `ordering`. If two groups must always change together whenever a business rule changes, reconsider the split. If they change independently, that is a sign of healthy boundaries.

### Step 3 — Assign a single owner to every critical invariant

Explicitly state who protects the invariant, not just who stores the data field:

- **Never reserve more than available stock** → `inventory`, even under concurrent requests.
- **A canceled order must not transition directly to delivered** → `ordering`.
- **A duplicate payment notification must not charge twice** → `billing`.

Invariants are protected by appropriate logic and techniques (locks, data constraints, concurrency control, idempotency, etc.). Simply creating packages or writing architecture tests **does not automatically enforce** these invariants.

### Step 4 — List the contracts that need to be exposed

For each interaction, write one sentence: "What does module A need to ask or request from module B?". Expose only the minimal behavior or DTO required for that answer. A stable `InventoryOperations.reserve(...)` is usually better than exposing all of `StockEntity`, `StockRepository`, `InventoryService`, and every CRUD method.

### Step 5 — Draw the source-code dependency graph

An arrow below means **the module on the left references types/APIs defined by the module on the right**, not necessarily the runtime direction of the request:

```text
billing ────────> ordering ────────> inventory::api
   uses type         calls contract
   OrderPlaced       InventoryOperations
```

`ordering` publishes an event to the system; `billing` subscribes to `OrderPlaced`, so `billing` code may depend on the **public event type** defined by `ordering`. Event flow runs from `ordering` to `billing`, while source-code dependency points in the opposite direction. These two perspectives must be kept distinct when evaluating cycles.

Do not design patterns like `ordering → billing → ordering`, because cyclic dependencies make both modules hard to change and Spring Modulith can report an error during architecture verification. If a cycle arises, revisit who should orchestrate the workflow, where each contract belongs, and which business facts belong to each module; do not fix it by opening every package into a public API.

### Step 6 — Finalize the boundary commitment table

Before writing Java, each module should have a brief summary:

| Item | Sample answer for `inventory` |
| --- | --- |
| Purpose | Manage stock levels and reserve stock to fulfill sales |
| Owns | `Stock`, `Reservation`, available-stock validation rules |
| Allowed public API | `reserve(...)`, `release(...)` via `inventory::api` |
| Internal only | JPA entities, repositories, locking and allocation algorithms |
| Published events (if needed) | `StockReservationExpired` or `InventoryAdjusted` |
| Allowed dependencies | Listed precisely after checking use cases |
| Required tests | Over-reservation is rejected; concurrent requests do not cause overselling |

This is a concise design document that can be checked during code reviews. If you cannot clearly state **what decisions a module owns**, that boundary is probably not mature enough to split out.

## 6. Mapping the Design to Spring Modulith

Under Spring Modulith's standard module detection convention, **direct** sub-packages of the package containing the Spring Boot application class become candidate application modules. A suggested layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── ordering/
│   ├── package-info.java
│   ├── PlaceOrder.java             # public contract
│   ├── OrderPlaced.java            # public event
│   └── internal/
│       ├── OrderingService.java
│       ├── Order.java
│       └── OrderRepository.java
├── inventory/
│   ├── package-info.java
│   ├── api/
│   │   ├── package-info.java
│   │   ├── InventoryOperations.java
│   │   └── ReservationRequest.java
│   └── internal/
│       ├── InventoryReservationService.java
│       └── StockRepository.java
└── billing/
    ├── package-info.java
    └── internal/
        └── OrderPlacedListener.java
```

`ordering`, `inventory`, and `billing` are application modules; `inventory.api` and `ordering.internal` are **packages inside** their respective modules. Having an `internal` package only expresses intent; actual encapsulation also depends on Java access modifiers and Spring Modulith verification.

### 6.1. Declaring Allowed Dependencies

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

In `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

`inventory::api` is the syntax referencing the **named interface** `api` of the `inventory` module. The `ordering` module is permitted to use this contract; that permission does not allow it to directly import `inventory.internal.StockRepository`. Contract example:

```java
package com.example.shop.inventory.api;

import java.util.List;
import java.util.UUID;

public interface InventoryOperations {
    UUID reserve(List<ReservationRequest> items);
}
```

```java
package com.example.shop.inventory.api;

public record ReservationRequest(String sku, int quantity) { }
```

In a real application, clearly define the meaning of the returned `UUID`, business exceptions (e.g., `InsufficientStock`), and behavior on repeated calls; this example only illustrates **the direction of the contract**. `InventoryReservationService` can implement the interface in the `internal` package, without needing to expose entities or repositories for other modules to reserve stock.

For `billing` to use the public event in the root package of `ordering`, you can declare in `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering"
)
package com.example.shop.billing;
```

And the event is defined in `ordering/OrderPlaced.java`:

```java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal totalAmount) { }
```

This is a **value transferred between modules**, not a persistence-managed entity. For example, a listener in `billing` can subscribe to the event using `@ApplicationModuleListener` when asynchronous post-commit processing is needed; the payment implementation must still include duplicate handling, error handling, and appropriate tests.

### 6.2. When to Use the Root Package vs. a Named Interface?

By default, public types in a module's root package form the interface that other modules may reference; types in sub-packages do not automatically become part of the module's public API. A named interface allows exporting a **designated group of types in a sub-package**. Create a named interface only when there is a clear design reason, such as separating the stock reservation contract from `inventory`'s internal components.

Do not turn every sub-package into a named interface just to make tests pass. If you need to expose a slew of internal components merely so another module can work, revisit the contract and business ownership.

## 7. Verifying Boundaries with `ApplicationModules`

Spring Modulith provides an architecture model to check discovered modules and the dependency rules between them. Add a JUnit 5 test to the project with the required Spring Modulith dependencies:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Calling `verify()` detects violations such as **cyclic dependencies**, access to types inside another module's internals, or dependencies not listed in `allowedDependencies`. For example:

```java
// Invalid: ordering depends on internal details of inventory.
import com.example.shop.inventory.internal.StockRepository;

// Valid: ordering calls the contract exposed through a named interface.
import com.example.shop.inventory.api.InventoryOperations;
```

Based on the verification results, fix the actual broken boundary: move the needed behavior into an API owned by the right module, replace entity dependencies with DTOs, or reconsider orchestration direction. Do **not** widen `allowedDependencies` into a broad list just to turn the test green without a defensible business rationale.

`verify()` verifies **dependency structure**; it does not verify that the reservation algorithm prevents race conditions, that events are processed exactly once, or that data remains consistent in every scenario. Those goals require behavioral and integration tests.

### Connection to `@ApplicationModuleTest` and CI

Once boundaries are clear, use `@ApplicationModuleTest` to bootstrap a module at the appropriate scope. Depending on the situation, you can choose to test a module standalone, with its direct dependencies, or with all transitive dependencies using Spring Modulith's bootstrap modes. For example, testing `ordering` requires deciding how to provide the `InventoryOperations` contract (a mock for isolated testing or the real implementation when testing collaboration).

Divide verification responsibilities into layers:

| Test type | Question to answer |
| --- | --- |
| `ApplicationModules.of(...).verify()` | Are there any cycles or disallowed cross-boundary references? |
| `@ApplicationModuleTest` | Does the module execute its use cases properly with the chosen dependencies? |
| Database / concurrency tests | Can two concurrent reservation requests break the inventory invariant? Do transactions roll back properly? |
| Event / integration tests | Do listeners receive the right facts, handle duplicates, handle errors, and update state correctly? |
| CI quality gate | Does every code change run the appropriate tests before merging? |

Include at least the `ModularityTests` test in your CI pipeline. When a developer accidentally imports `inventory.internal.StockRepository` from `ordering`, the pipeline catches the invalid dependency before the change is merged. Behavioral, database, and event tests continue to catch regressions that architectural verification cannot observe.

## 8. Signs a Boundary Needs Review

| Sign | Potential problem | Direction to address |
| --- | --- | --- |
| A `common` module holds most business logic | Unclear who owns the rules | Move rules back to the module responsible for the decision; share only when genuinely needed |
| Packages split by `controller/service/repository` at application level | Every use case cuts across the same technical layers | Group code by business capability, then organize layers inside each module |
| Two modules update the same table and both enforce rules | Overlapping write responsibility | Assign one owner, create an API or an integration workflow |
| Cyclic dependencies appear when adding a new flow | Two modules know too much about each other | Redraw the decision flow, orchestrator, and public contracts |
| Every interaction uses events | Flows requiring immediate results become hard to manage | Use synchronous calls when a decision depends on an immediate result |
| Module A must read internal JPA entities of module B | Contracts leak storage structure | Use a dedicated read API, DTO, or appropriate read model |
| A module has only one thin class and always changes with another module | Possible over-fragmentation | Consider merging responsibilities until a clear business distinction emerges |

**Counter-example:** If you split `order-validation`, `order-pricing`, and `order-status` into three modules even though all three maintain one order lifecycle and always change together, you may have created three artificial boundaries. The goal of modules is not to maximize the number of packages, but to clarify responsibilities and control dependencies.

## 9. Design Exercise Before Coding

A team wants to add a "cancel placed order" feature. Requirements include: an order cannot be canceled after delivery; reserved stock must be released; if already paid, a refund must be initiated; cancel requests from users may be submitted repeatedly.

Answer these four questions yourself before looking at the hint:

1. Which module decides whether **an order can be canceled**?
2. Which module decides **how stock is released** and ensures it is not released twice?
3. Should the refund decision live in `ordering` or `billing`?
4. Which dependency paths must be verified to avoid cycles and `internal` access?

**One reasonable approach:** `ordering` checks the order state and decides to cancel; `inventory` owns the behavior for releasing reservations; `billing` owns payment collection status and refund processing. If order cancellation can only be confirmed after stock is released successfully, design a synchronous contract and clarify the transaction or failure-recovery mechanism. If refunds can be processed after the order transitions to a "cancellation pending" state, use a business event and store an appropriate intermediate state; the listener must be idempotent. In source code, the stock-release API must be exposed cleanly by `inventory`; `ordering` must not call inventory's repository, and `billing` listening to events from `ordering` must not force `ordering` to import implementation classes from `billing`.

There is no single answer for transaction ordering: the right choice depends on business commitments regarding cancellation timing, refunds, consistency level, and failure recovery. What must be protected is that **every decision has one clear owner and the contracts between parties accurately express those commitments**.

## 10. Checklist Before Finalizing Packages

- [ ] Each module can be described in one sentence stating the capability and decisions it owns.
- [ ] Every critical invariant has one owner and one place where it is enforced.
- [ ] Requests needing immediate results are distinguished from reactions that can be handled via events.
- [ ] Every cross-module interaction has a public API or event with minimal data.
- [ ] There is no need to import another module's entities, repositories, or `internal` services.
- [ ] The source-code dependency graph has no cycles; dependency directions are justified by the business.
- [ ] Package structure, `@ApplicationModule`, and `@NamedInterface` match the responsibility table.
- [ ] `ApplicationModules.verify()` is in CI along with a plan for behavioral, database, and event tests.

**Key takeaway:** Packages are the final expression of an architectural decision. Lock down responsibilities, data, invariants, and communication first; then use Spring Modulith's conventions and architecture tests to guard the designed boundaries throughout development.
