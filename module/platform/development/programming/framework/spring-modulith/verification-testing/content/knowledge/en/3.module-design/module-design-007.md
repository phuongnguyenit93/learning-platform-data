# Avoiding Modules That Are Merely Technical Folder Groups

A Spring Boot application may look very "modular" because it is split into many packages, yet those packages are not necessarily **business modules**. If the top-level layout consists of `controller`, `service`, `repository`, and `entity`, every feature still cuts across shared technical folders. When the team wants to change the ordering workflow, they must edit several folders simultaneously; when they want to test one part of the application, it is hard to tell what genuinely belongs to it.

In **Spring Modulith**, what matters is not how many folders exist, but **boundaries of responsibility, data, and dependencies**. This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: identify modules split along technical layers, redesign them around business capabilities, and then use `ApplicationModules`, `@ApplicationModuleTest`, event, database, and integration tests together with CI quality gates to protect the new architecture against invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **technical layering** (*layering*) from **application module decomposition** by business capability.
2. Recognize packages or modules "in name only with no ownership" through code-change patterns, data ownership, and dependency graphs.
3. Discover module boundaries from use cases, business vocabulary, invariants, transactions, and data lifecycles.
4. Organize controllers, application services, domain models, and repositories **inside** business modules rather than turning them into peer modules.
5. Incrementally migrate an application organized by technical layers into modules with clear public APIs and internals.
6. Verify dependencies with Spring Modulith while understanding the limits of architecture tests for business-design quality.

## 2. Why "Having Many Packages" Does Not Mean Modular

Consider an e-commerce application:

```text
com.example.shop/
├── ShopApplication.java
├── controller/
│   ├── OrderController.java
│   ├── StockController.java
│   └── PaymentController.java
├── service/
│   ├── OrderService.java
│   ├── StockService.java
│   └── PaymentService.java
├── repository/
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
├── entity/
│   ├── OrderEntity.java
│   ├── StockEntity.java
│   └── PaymentEntity.java
└── dto/
    ├── OrderDto.java
    └── PaymentDto.java
```

This is organized by **technical component kind**. When adding a "cancel order and return stock" feature, a developer may have to open `controller`, `service`, `repository`, `entity`, and `dto` to locate and edit related pieces. Worse, `OrderService` can call `StockRepository` directly, and `PaymentService` can modify `OrderEntity`, because all types sit on the same classpath.

Several problems only surface as the application grows:

- **Blurred ownership:** Who is responsible for ensuring available stock never goes negative? If both `OrderService` and `StockService` update `StockEntity`, no single place controls the rule.
- **Rippling changes:** Changing how inventory is stored can force edits in ordering code because ordering imports inventory's repository directly.
- **Hard-to-isolate tests:** Testing the ordering flow requires booting many services and repositories whose business ownership is unclear.
- **Architecture cannot express dependency rules:** "Controllers may call services" does not explain which module is allowed to decide refunds, stock reservations, or order cancellations.
- **Module names reflect technology rather than product:** A `repository` group does not represent a capability recognized by users or the business.

### 2.1. Technical Layering Is Still Useful

There is no need to discard `controller`, `application`, `domain`, or `persistence`. They help organize code **inside** a business module, especially when a module grows large. The mistake is using them as the **top-level axis for dividing application modules**, forcing every business change to traverse multiple "modules" that have no standalone meaning.

| Organization style | Top-level unit | Reasonable when |
| --- | --- | --- |
| **Packages by layer** | `controller`, `service`, `repository` | Small exercises, very simple apps, or internal structure inside one module |
| **Modules by business capability** | `ordering`, `inventory`, `billing` | Need dependency limits, separation of concerns, and per-capability testing |
| **Technical layers inside a business module** | `ordering.web`, `ordering.application`, `ordering.domain`, `ordering.persistence` | Large module needing role separation while keeping one single owner |

The point is not to declare every small layered app wrong. When you need a modular architecture verifiable by **Spring Modulith**, let **business capabilities** drive module boundaries; technical structure belongs inside.

## 3. What Must a "Business Module" Be Able to Answer?

A good application module can be described by one sentence: **"Which business decisions is it responsible for making and protecting?"**

For example:

| Module | Owned responsibilities | Invariants to protect | Contracts that can be exposed |
| --- | --- | --- | --- |
| `ordering` | Create, cancel, and track order state | Delivered orders cannot be canceled like new orders | `placeOrder`, `cancelOrder`, event `OrderPlaced` |
| `inventory` | Receive, issue, reserve, and release stock | Never reserve more than available quantity | `reserve`, `release`, controlled availability queries |
| `billing` | Request payment collection, record outcomes, and refund | Duplicate payment requests must not charge twice | `initiatePayment`, event `PaymentCompleted` |
| `shipping` | Coordinate packing and carrier handover | Never confirm shipment before order is eligible | `requestShipment`, event `ShipmentDelivered` |

These modules may collaborate, yet **each decision has one owner**. `ordering` does not adjust stock quantities itself; `shipping` does not flip payment status itself; `billing` does not query order tables just to generate an invoice.

### 3.1. Four Questions to Find Boundaries

1. **Where do the rules live?** Which part has authority to approve, reject, or transition a business state?
2. **Who owns the data?** Who writes to it and is responsible for keeping it valid, especially under concurrent transactions?
3. **Why do things change?** Do inventory rules and billing rules typically change together? If they evolve independently, they likely belong in separate modules.
4. **Via which contract do they collaborate?** Does the other module need to execute a command, get an immediate result, or simply react to an event that happened?

These questions matter more than package size or class count. A module can contain hundreds of classes and remain cohesive if they all serve one clearly defined capability. Conversely, a three-class module can still have broken boundaries if its classes manipulate another module's state.

### 3.2. "Using the Same Data" Does Not Mean "Same Module"

In an e-commerce workflow, `ordering`, `inventory`, and `billing` all know `orderId` or `sku`. Knowing the same identifier does not grant shared ownership over a database table. A module can save a **data snapshot** from another module to serve its own business logic: `ordering` saves the product price at order time, even though the product catalog may change its price later.

Conversely, two classes reading and writing the same entity do not prove they belong in the same module; that may be a **sign of overlapping responsibilities** needing repair. Distinguish between **reading information**, **requesting a behavior**, and **having write authority**.

## 4. Shifting from Layered Structure to Capability Structure

Instead of application-level `controller/service/repository`, a target layout can be:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── ordering/
│   ├── package-info.java
│   ├── OrderingOperations.java          # Public API
│   ├── PlaceOrderCommand.java          # Public DTO
│   ├── events/
│   │   ├── package-info.java          # @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── web/OrderController.java
│       ├── application/OrderService.java
│       ├── domain/Order.java
│       └── persistence/OrderRepository.java
├── inventory/
│   ├── package-info.java
│   ├── api/
│   │   ├── package-info.java          # @NamedInterface("api")
│   │   ├── InventoryReservations.java
│   │   └── ReserveStock.java
│   └── internal/
│       ├── application/InventoryService.java
│       ├── domain/Stock.java
│       └── persistence/StockRepository.java
├── billing/
│   ├── package-info.java
│   └── internal/
│       ├── application/PaymentService.java
│       ├── domain/Payment.java
│       └── persistence/PaymentRepository.java
└── shipping/
    ├── package-info.java
    └── internal/
        ├── application/ShipmentService.java
        └── persistence/ShipmentRepository.java
```

Here `ordering`, `inventory`, `billing`, and `shipping` are **direct** sub-packages under the application's root package—Spring Modulith's standard application module detection rule. Sub-packages `internal.application`, `internal.domain`, and `internal.persistence` **are not** peer application modules without extra detection configuration. They are internal code-organization layers **inside one module**.

```mermaid
flowchart TB
    subgraph Before["Before: modules by technical kind"]
        C["controller"] --> S["service"]
        S --> R["repository"]
        R --> E["entity"]
    end
    subgraph After["After: modules by capability"]
        O["ordering"]
        I["inventory"]
        B["billing"]
        H["shipping"]
    end
    O -->|"reserve: API"| I
    B -->|"consumes public event"| O
    H -->|"consumes public event"| O
```

The first diagram shows technical layers, whereas the second shows **business boundaries**. Arrows in the second diagram represent source-code dependencies pointing to public APIs, not necessarily the runtime direction of messages. For example, the listener in `billing` imports `OrderPlaced` exposed by `ordering`, so `billing`'s source code depends on `ordering`'s type.

### 4.1. Protecting Write Authority by Design

Place every repository inside the module that owns it:

- `ordering.internal.persistence.OrderRepository` serves only `ordering`'s rules and use cases.
- `inventory.internal.persistence.StockRepository` serves only `inventory`'s rules and use cases.
- `billing.internal.persistence.PaymentRepository` serves only `billing`'s rules and use cases.

When stock needs reserving, `ordering` calls `inventory`'s **public command**, without importing `StockRepository`. If both modules share a datasource and an appropriate transaction, coordination can achieve single-transaction consistency; if they use separate data stores or communicate over a network, recovery/compensation strategies are needed. Package organization by itself does not create transaction guarantees.

## 5. Designing a True Cross-Module Contract

A common issue in layered architecture is service A "borrowing" service B's repository because it is right there. Splitting by business requires shifting mindset: **the caller requests a behavior**, and the owning module **decides how to execute it**.

### 5.1. Invalid Dependency Example

```java
// ordering.internal.application.OrderService — the wrong approach
package com.example.shop.ordering.internal.application;

import com.example.shop.inventory.internal.persistence.StockRepository;

class OrderService {
    private final StockRepository stocks;

    OrderService(StockRepository stocks) {
        this.stocks = stocks;
    }

    // Loading/deducting/saving stock directly here exceeds ordering's ownership.
}
```

If `StockRepository` has Java `public` visibility, the code compiles. Yet in the **closed application module** model, the repository is an internal detail of `inventory`. `ordering` is reaching across the boundary instead of calling a published API.

### 5.2. Returning Reservation Rules to `inventory`

Define a named interface in `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

Define the contract with the required business data:

```java
// inventory/api/ReserveStock.java
package com.example.shop.inventory.api;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid stock reservation request");
        }
    }
}
```

```java
// inventory/api/InventoryReservations.java
package com.example.shop.inventory.api;

import java.util.UUID;

public interface InventoryReservations {
    UUID reserve(ReserveStock command);
}
```

The interface implementation lives in `inventory.internal.application`, while data updates live in `inventory.internal.persistence`. The role of the internal technical packages remains clear, yet **API consumers need to know nothing** about those classes.

In the ordering module:

```java
// ordering/internal/application/OrderService.java
package com.example.shop.ordering.internal.application;

import com.example.shop.inventory.api.InventoryReservations;
import com.example.shop.inventory.api.ReserveStock;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class OrderService {
    private final InventoryReservations inventory;

    OrderService(InventoryReservations inventory) {
        this.inventory = inventory;
    }

    UUID reserveForOrder(String sku, int quantity) {
        return inventory.reserve(new ReserveStock(sku, quantity));
    }
}
```

This snippet illustrates dependency direction, not the full order-placement use case. In a real application, `inventory` must enforce the no-over-reservation invariant, provide clear results/errors, and handle repeated calls; `ordering` must define the exact point at which an order is accepted.

### 5.3. Declaring Dependency Constraints

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

With this design, `ordering` is permitted to reference `inventory::api` but forbidden from accessing `inventory.internal.persistence.StockRepository`. `inventory::api` is **module name + named interface name**, distinct from a full Java package name.

One crucial detail: `@NamedInterface` publishes **which types may be seen**, whereas `allowedDependencies` specifies **what the calling module is allowed to depend on**. Both mechanisms cooperate without replacing one another. Never turn every sub-package into a named interface merely to pass architecture tests.

## 6. Recognizing a "Technical Module" via Observable Signs

Several signals should be evaluated together rather than deciding based on package names alone:

| Sign | Diagnostic question | Risk |
| --- | --- | --- |
| A `service` or `repository` module serves the entire app | Which specific business rules does it own? | No independent business responsibility |
| One business change always edits multiple technical modules | Are components changing together for one business reason or just because they sit in different layers? | Higher change and review cost |
| Multiple modules write to the same table | Which module protects invariants? | Corrupted state under concurrent requests |
| Every module imports `shared.internal.*` | What decisions does `shared` truly own? | Hidden coupling and leaked implementations |
| Public interfaces merely forward entity CRUD | Are callers driving business rules? | Fragmented business logic |
| Module tests require booting most of the application | Are there too many cross-module dependencies? | Cannot isolate failures |
| Dependency graph contains many cycles | Who is supposed to decide/orchestrate? | No clear direction of responsibility |
| Module contains only one wrapper class and always changes with another module | Is it over-fragmented? | Contract overhead outweighs boundary benefits |

### 6.1. Do Not Measure Boundary Quality by Class Count

A `validation` package containing 20 validators across unrelated workflows **does not become a real module** just by having many classes. Conversely, a `fraud` module that initially contains only one risk-detection policy can still be a distinct capability if it owns a decision that other modules must request through a contract.

There is no threshold like "at least N classes" or "at most N lines of code" for a good boundary. Evaluate **reasons for change**, **data ownership**, **coupling level**, **dependency direction**, and testability.

### 6.2. The Problem with `common` or `shared` Modules

A shared package is not wrong if it holds genuinely foundational shared concepts such as a few stable value objects. Problems start when it holds `OrderHelper`, `StockManager`, `PaymentValidation`, `CustomerRepository`, and business rules nobody takes ownership of.

When a type needs sharing, ask which module **owns the semantics** of that type. For instance, `StockReservationId` can be exposed by `inventory` through its API; an order-status enum belongs to `ordering`. Not every type used by two modules belongs in `shared`.

If a type truly is a foundational concept across many modules, document its owner and usage limits. Avoid letting `shared` become a shortcut bypassing dependency rules.

## 7. Organizing Technical Layers *Inside* a Business Module

Switching the module axis to business capabilities **does not reject layered architecture**, ports-and-adapters, or hexagonal architecture. A business module can layer internally as follows:

```text
ordering/
├── OrderingOperations.java                # Public API
├── PlaceOrderCommand.java                 # Public contract
└── internal/
    ├── adapter/
    │   ├── web/OrderController.java
    │   └── persistence/JpaOrderRepository.java
    ├── application/
    │   └── PlaceOrderUseCase.java
    └── domain/
        ├── Order.java
        └── OrderPolicy.java
```

`OrderController` handles HTTP, `PlaceOrderUseCase` orchestrates the workflow, `Order` protects state, and `JpaOrderRepository` is the storage adapter. They live together in `ordering` because they all serve **the order lifecycle**. Even under hexagonal organization, internal ports/interfaces do not automatically become public APIs for other application modules.

### 7.1. Group by Capability First, Then by Technology

A helpful principle:

> **Technical layers explain how code executes; business modules explain why code exists and who is accountable for it.**

For example, `ordering.internal.persistence.OrderRepository` is the order repository. If there is a `GlobalRepository` with methods to save orders, deduct stock, and record payments, revisit responsibility boundaries. One repository can operate on multiple internal tables when they truly belong to one aggregate/module; the issue is **decision ownership**, not merely table count.

### 7.2. Avoid "Catch-All Bucket" Modules

Names like `utilities`, `helpers`, `services`, `management`, and `processor` rarely tell you who the owner is. Such a package might exist internally as code support, yet should not be promoted by default to an **application module**. Asking "If this module were deleted, which business capability would disappear?" quickly exposes modules that merely group technical artifacts.

## 8. Synchronous Dependencies and Events Must Follow Business Needs

Redesigning modules does not mean every interaction must use events. The rule for choosing communication style comes from when the result is needed:

| Need | Suitable communication | Why |
| --- | --- | --- |
| Order placement must confirm stock reservation before accepting | Synchronous call `InventoryReservations.reserve(...)` | Result directly determines the immediate decision |
| Order placed; billing needs to start processing | Event `OrderPlaced` | Consumer can react after the event is published |
| Order view screen needs payment status | Query API or aggregated read model | Read needs do not grant cross-module write authority |
| Canceling an order must release stock and possibly refund later | Synchronous command or state machine + events/compensation per commitment | Must define when cancellation is truly complete |

Events represent **business facts** that happened; avoid emitting events named `ExecutePaymentRepositorySave` or passing JPA entities from another module. Exposing events through a named interface is also a form of publishing an API and must be verified.

### 8.1. Public Event Example

In `ordering/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

In `ordering/events/OrderPlaced.java`:

```java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

The `billing` module only needs to know the **public type** `OrderPlaced` when handling this event; it does not need to reference `ordering`'s internal services or repositories. You can declare in `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.billing;
```

**Watch dependency direction:** Runtime events flow from `ordering` to `billing`, while importing `OrderPlaced` in the listener creates a source-code dependency `billing → ordering`. Do not add a reverse dependency `ordering → billing` merely because `billing` consumes the event.

With asynchronous handling, verify idempotency and reprocessing cases. Events and `@NamedInterface` do not automatically guarantee exactly-once delivery or atomicity across separate data stores.

## 9. Roadmap to Refactor a Layer-Structured Application

Migrating a live system to business modules should proceed **in vertical slices by use case**, keeping execution paths and data verifiable.

### Step 1 — Map Use Cases and Frequent Co-Changes

List workflows such as "place order", "cancel order", "reserve stock", "receive shipment", "collect payment", and "refund". Inspect change history to identify classes that repeatedly change together for **a single business request**.

Do not start with a list of package names. Write down which decisions happen, who owns which data, and which invariants must always hold.

### Step 2 — Name Modules by Capability and Record Ownership Commitments

Initial design table example:

| Module | Owned data | What outsiders may request | What outsiders must not do |
| --- | --- | --- | --- |
| `ordering` | `Order`, status, locked prices | Create / cancel / query orders | Mutate `OrderRepository` directly |
| `inventory` | `Stock`, `Reservation` | Reserve / release / query availability | Deduct `available` via entities |
| `billing` | `Payment`, `Refund` | Request payment collection / refund | Modify payments via SQL from other modules |

If you cannot write one sentence stating the **single responsibility** of a module, re-examine boundaries before moving files.

### Step 3 — Migrate One Use Case Vertically

Pick a relatively independent flow, such as "reserve stock". Move related components like `StockService`, `StockRepository`, and `StockEntity` into `inventory`. Create `InventoryReservations` with public DTOs, and update callers to use the API instead of importing the repository.

During migration, avoid modifying too many flows simultaneously without a trustworthy test suite. Refactoring code into the right packages while altering inventory semantics can cause severe regressions.

### Step 4 — Replace Legacy Dependencies with New Contracts

At each caller:

1. Identify the **required behavior** instead of copying repository CRUD methods.
2. Define minimal interfaces, DTOs, and business errors.
3. Keep implementations and databases inside the owning module.
4. Replace old imports and add explicit `allowedDependencies`.
5. Run both architectural and behavioral tests.

If a legacy module must temporarily remain `OPEN` for phased migration, record remaining dependencies and exit criteria explicitly. Never use `OPEN` or expose `internal` merely to silence architectural errors without fixing ownership.

### Step 5 — Block Old Dependency Paths in CI

Once a module has clear boundaries, enforce verification so future edits cannot re-import internal repositories or entities. For changes touching events and databases, add appropriate integration tests rather than relying on compilation alone.

### Step 6 — Re-Evaluate After Several Change Cycles

Watch for practical signals:

- Does a routine business request force changes across multiple modules unnecessarily?
- Do modules gain new cycles or abnormally expanding cross-boundary APIs?
- Is any module impossible to boot in `@ApplicationModuleTest` due to unwieldy dependencies?
- Are two modules writing to the same state supposedly "shared"?

This is an ongoing design evaluation; a package layout that looked clean on day one may still need adjustment as the business evolves.

## 10. Verifying Boundaries with `ApplicationModules`

Spring Modulith builds an application module model and verifies dependency relationships. Create a JUnit 5 test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In a closed-module design, `verify()` detects typical violations:

- **Cyclic dependencies** between application modules;
- **Access to internals** of another module instead of published APIs;
- **Dependencies outside `allowedDependencies`** when a module declares constraints.

For example, if `ordering` has a field of type `inventory.internal.persistence.StockRepository`: when those classes have sufficient Java visibility, the code compiles, yet the architecture test must flag it as crossing the boundary. Fix it by depending on `InventoryReservations` in `inventory::api` and letting `inventory` operate on its repository itself.

### 10.1. Does Architecture Verification Catch "Meaningless Modules"?

**Not completely.** A technical structure like `controller/service/repository` can pass automated checks if there are no cycles or forbidden references. `ApplicationModules.verify()` cannot know on its own that `service` is **not** a business capability, or that order-cancellation rules were split awkwardly between two groups.

Therefore, pair it with **business boundary reviews**:

| Review question | Evidence to look for |
| --- | --- |
| Why does each application module exist? | One sentence describing its capability, use cases, and owned decisions |
| Who protects each key invariant? | One owning module with tests covering the critical rule |
| Which data types are visible to other modules? | Intentional APIs/DTOs/events, not entities or repositories |
| Are dependency paths necessary? | Callers reference only modules required for their use cases |
| Do internal refactors affect consumers? | Consumer tests and module tests remain valid when adapters/persistence change |

A strong quality gate combines **machine-checkable rules** with **human design reviews**.

## 11. Testing Behavior and Module Interactions

### 11.1. `@ApplicationModuleTest` Verifies Use Cases Inside a Module

After grouping by capability, you can test one module in isolation inside an appropriate Spring context scope:

```java
// src/test/java/com/example/shop/inventory/InventoryModuleTests.java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.api.InventoryReservations;
import com.example.shop.inventory.api.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired InventoryReservations reservations;

    @Test
    void reserveReturnsReservationIdWhenStockIsAvailable() {
        // Arrange: fixture/database must have available stock for SKU-42.
        UUID id = reservations.reserve(new ReserveStock("SKU-42", 1));
        assertThat(id).isNotNull();
    }
}
```

This is an **illustrative test skeleton**, requiring service/repository implementations and real test fixtures before running. To be valuable, the suite must add tests for out-of-stock, negative quantities, rollbacks, and concurrency; merely asserting a non-null `UUID` does not prove no overselling occurs.

`@ApplicationModuleTest` lets you choose bootstrap scopes such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` depending on your goal and Spring Modulith version. When testing an `ordering` use case that calls `inventory`, you can choose `DIRECT_DEPENDENCIES` or supply a test double for the public interface in isolated mode.

### 11.2. Database and Transactions Must Be Tested in the Owning Module

One benefit of business boundaries is having a clear home for testing each invariant:

| Invariant | Owning module | Test scenario |
| --- | --- | --- |
| Never reserve over available stock | `inventory` | Stock `1`, two concurrent `reserve(1)` requests: at most one succeeds |
| Canceled orders must not be shipped | `ordering` / `shipping` per agreed workflow | Cancellation event arrives before/after shipment request; state stays consistent |
| Duplicate payment does not charge twice | `billing` | Same message/request ID sent twice; only one side effect recorded |
| Rollback when saving reservation fails | `inventory` | Decrementing stock and saving the reservation receipt stay transactionally consistent |

Do not expect package layout or `ApplicationModules.verify()` to solve race conditions on their own. Use realistic databases and concurrency conditions matching production mechanics when testing these invariants.

### 11.3. Event and Integration Testing

If `ordering` emits `OrderPlaced`, verify that:

1. The event describes a genuinely accepted order and carries required public data.
2. The listener in `billing` handles what happened accurately without importing `ordering`'s internal services or repositories.
3. Reprocessing the event does not create duplicate payments.
4. Transaction, post-commit publishing, retry, and error-recovery mechanics satisfy application requirements.

An application may use Spring Modulith's event publication mechanism; configuration and semantics must be verified against the chosen dependency version. **Named interfaces and module layout do not guarantee exactly-once event delivery.**

### 11.4. CI Quality Gate Matrix

| Protection layer | Question | Regression to block |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do dependencies cross boundaries or form cycles? | `ordering` imports `inventory.internal.StockRepository` |
| Module responsibility review | Does the module have a clear capability, data, and invariant? | Creating a `services` module merely to organize files |
| `@ApplicationModuleTest` | Do use cases run properly through the API? | Reservation returns wrong result |
| Database / concurrency tests | Does data preserve invariants under concurrency/rollback? | Two concurrent orders reserve beyond available stock |
| Event / integration tests | Are payloads, handlers, retries, and idempotency correct? | Duplicate event charges twice |
| CI | Must every change pass mandatory checks? | Pull request merges despite an invalid dependency |

For example, CI for a Maven project can run `./mvnw test` and configured integration test stages; Gradle uses the corresponding test commands. Ensure `ModularityTests` is actually discovered by the test runner and that a `verify()` failure fails the job. Structuring multiple stages depends on project speed, databases, and workflow.

## 12. Common Mistakes When Transitioning to Business Modules

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Simply renaming `service` to `business` | Structure is still split by technical kind | Start from capabilities and ownership |
| Creating one module per entity | Entities sharing one invariant get split apart | Group by lifecycle, use cases, and responsibility |
| `shared` module owns all cross-cutting logic | Blurred accountability and rising coupling | Return rules to owning modules; expose targeted APIs |
| Every module accesses each other's repositories | Bypasses validation and invariants | Keep repositories internal; use public commands/queries |
| Pushing all communication to events | Hard to know when actions are confirmed | Use synchronous calls when outcomes determine immediate decisions |
| Module exposes raw JPA entities as DTOs | Consumers couple to persistence | Use stable DTOs / value objects |
| Setting `OPEN` on every module | Loses internal boundary protection | Keep `CLOSED` by default; open only with a migration roadmap |
| Splitting into many tiny wrapper-only modules | Many contracts with no real independence | Merge areas sharing the same rules and change cadence |
| Checking only the dependency graph | Misses flawed business rules and data races | Combine business reviews with behavioral tests |

## 13. System Redesign Practice Exercise

A ticket-booking project currently looks like:

```text
com.example.booking/
├── controller/
│   ├── BookingController.java
│   ├── SeatController.java
│   └── RefundController.java
├── service/
│   ├── BookingService.java
│   ├── SeatService.java
│   └── RefundService.java
├── repository/
│   ├── BookingRepository.java
│   ├── SeatRepository.java
│   └── RefundRepository.java
└── entity/
    ├── BookingEntity.java
    ├── SeatEntity.java
    └── RefundEntity.java
```

Business requirements: users select a seat and create a booking; the system must never sell one seat to two people; when a booking is validly canceled, the seat returns to available status; refund requests may take time and must be safe to reprocess.

Complete the following:

1. Propose **at least three business modules** and describe the decisions, data, and invariants each module owns.
2. Move controllers/services/repositories/entities into the new package structure while organizing technical layers **inside** each module.
3. Explain why `BookingService` should not directly update `SeatEntity` to hold a seat.
4. Propose a synchronous API between booking and seat reservation; propose an appropriate event for the refund process.
5. Write `package-info.java` files using `@NamedInterface`/`allowedDependencies` to constrain valid dependencies.
6. Propose necessary architecture, database/concurrency, event, and CI tests.

### Reference Hints

A reasonable split is `booking` (booking lifecycle), `seating` (seat inventory and seat holds), and `refunds` (refund responsibility). These are not the only valid answers; if refund rules belong to a broader payment capability, they could live in `billing`. What matters is that **every invariant has one owner**.

`booking` calls a contract such as `SeatReservations.reserve(seatId, requestId)` exposed by `seating`, instead of editing `SeatEntity` directly. `seating` ensures one seat cannot be held/sold twice under concurrent requests. When a booking is validly canceled, a command or semantically clear event triggers seat release and the refund workflow; if operations span separate systems, intermediate states and compensation handling are required.

In packages, `booking`, `seating`, and `refunds` live under the application root; each module has `internal.application`, `internal.domain`, and `internal.persistence` for technical details. `seating.api` can be exposed via `@NamedInterface("api")`, and `booking` restricts `allowedDependencies = "seating::api"`. If `refunds` consumes `BookingCancelled`, expose `booking.events` via a named interface and allow `refunds` to depend on `booking::events`.

Run `ApplicationModules.of(BookingApplication.class).verify()` to catch boundary-crossing imports or cycles. Test a seat with stock `1` against two concurrent requests to prove no double-selling; test ticket cancellation, transactions, and duplicate refund handling. Put critical tests into CI and review whether each module has genuine responsibility rather than merely being a folder group.

## 14. Checklist Before Calling a Package an Application Module

- [ ] The module can be described by a business capability and a clear set of decisions.
- [ ] Every key invariant and critical data-write authority has one single owner.
- [ ] `controller`, `application`, `domain`, and `persistence` layers sit **inside** the module as needed.
- [ ] No top-level module merely gathers classes of the same technical kind across unrelated capabilities.
- [ ] Other modules interact through public commands, queries, DTOs, or events with business semantics.
- [ ] No internal entities/repositories of another module are imported, even when those classes are Java `public`.
- [ ] `@NamedInterface` and `allowedDependencies` accurately reflect API surfaces and dependency directions.
- [ ] The inter-module dependency graph is acyclic and every edge has a business justification.
- [ ] `ApplicationModules.verify()` executes in the CI quality gate.
- [ ] `@ApplicationModuleTest` verifies use cases and critical contracts.
- [ ] Database, transaction, concurrency, event, and integration tests protect invariants and side effects.
- [ ] Architecture reviews evaluate **business ownership** that automated dependency checks cannot judge alone.

**Remember:** Do not mistake folder count for module quality. In Spring Modulith, **a module is the boundary of a capability and the decisions that capability owns**; controllers, services, and repositories are tools for doing the work inside. Start from the business, constrain contracts and dependencies, and pair architectural verification with behavioral testing to keep boundaries reliable across every change.
