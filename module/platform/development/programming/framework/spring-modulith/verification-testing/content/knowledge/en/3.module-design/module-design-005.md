# Placing Facade Classes at Module Boundaries

A business module can contain dozens of classes handling use cases, entities, repositories, and adapters. If other modules are allowed to call any of those services directly, a small implementation change ripples across the application. A **Facade** places an intentional point of interaction at the boundary: outsiders only see a **stable business contract**, while how internal components coordinate remains the module's own decision.

This lesson belongs to the **Module Design** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. Beyond placing facades in the right spot, we will verify boundaries with `ApplicationModules` and dependency rules, practice `@ApplicationModuleTest`, and design event, database, integration, and CI quality gate tests to catch invalid dependencies or regressions early.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Explain how a facade at an application module boundary differs from a controller, application service, domain service, or repository.
2. Choose where to place the facade, request/response types, and implementation within Spring Modulith's package structure.
3. Expose a sufficient synchronous API while avoiding leaking entities, ORMs, internal classes, or internal execution steps.
4. Define dependency directions using `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies`.
5. Identify responsibilities for transactions, invariants, errors, and events behind the facade.
6. Write architecture tests and choose the right module, database, event, and integration tests for public contracts.

## 2. What Is a Facade in Modular Architecture?

A **Facade** is a simple, consumer-oriented interface standing in front of a complex set of capabilities. At a module boundary, it lets module A **ask module B to perform a business capability** without knowing how module B structures its domain model, persistence, or workflow.

Consider an e-commerce application with three modules:

- `ordering`: receives and manages orders;
- `inventory`: protects available stock quantities and stock reservations;
- `billing`: tracks payments.

The `billing` module only needs a few operations like `findOrder(...)` or to listen for the `OrderPlaced` event. It should not call `ordering.internal.OrderRepository` to interpret order state on its own. Conversely, `ordering` needs to ask `inventory.reserve(...)` when placing an order, but must never edit `inventory.internal.StockEntity` directly.

```mermaid
flowchart LR
    B["billing<br/>consumer module"] -->|"findOrder(id)"| F["ordering<br/>OrderingFacade"]
    F --> U["ordering.internal<br/>OrderApplicationService"]
    U --> D["ordering.internal<br/>Domain and Repository"]
    U -->|"reserve(...)"| I["inventory::api<br/>InventoryReservations"]
```

Arrows here depict **call flow**. In terms of source-code dependencies, `billing` only imports `ordering`'s facade contract, `ordering` imports the required API from `inventory`, and `internal` classes are never depended upon across boundaries.

### 2.1. A Facade Is Not an Empty Middleman Added at All Costs

A facade is valuable only when it clarifies contracts, protects ownership, and reduces the number of types other modules must know. If a module already has a small, stable, well-scoped public service, that service can serve as the API; there is no need to mechanically wrap it just to add another class.

Conversely, if other modules are calling five services and three repositories inside `ordering`, a use-case-driven `OrderingFacade` contract can substantially reduce coupling between modules.

### 2.2. Comparing Component Types

| Component | Primary responsibility | Should external modules use it as an interface? |
| --- | --- | --- |
| **Module facade** | Exposes permitted business operations and stable results | **Yes**, when placed in the module API |
| **Application service / use-case handler** | Orchestrates steps, transactions, and collaborations inside a use case | Usually internal; the facade can delegate to it |
| **Domain service / aggregate** | Protects business rules and decisions | Usually internal to the rule-owning module |
| **Repository / adapter** | Reads/writes data or calls infrastructure | Internal; never turn persistence CRUD into module contracts |
| **REST controller** | Translates HTTP to commands and returns HTTP responses/statuses | External transport adapter; may call the facade |
| **Event listener** | Reacts to events that occurred | Usually internal; only needs to reference published event types |

A facade does not have to be an HTTP endpoint. The same facade can be called by controllers, scheduled jobs, or other modules **within the same application**. Its contract should not contain `HttpServletRequest`, `ResponseEntity`, or SQL details merely because one consumer uses HTTP or a database.

## 3. Where Should the Facade Live?

With Spring Modulith's default module detection, direct sub-packages of the application's root package are application modules. In a **`CLOSED`** module, accessible types in **the module's root package** belong to the default API; sub-packages are exposed only when declared as a **named interface**.

Suggested layout:

```text
com/example/shop/
├── ShopApplication.java
├── ordering/                           ← ordering module
│   ├── package-info.java
│   ├── OrderingFacade.java             ← public contract in root package
│   ├── PlaceOrderCommand.java          ← public input data
│   ├── OrderLineRequest.java
│   ├── PlaceOrderReceipt.java          ← public output data
│   ├── OrderSummary.java               ← public view
│   ├── events/
│   │   ├── package-info.java           ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── DefaultOrderingFacade.java  ← facade implementation
│       ├── PlaceOrderService.java      ← use-case orchestration
│       ├── Order.java                   ← domain aggregate
│       ├── OrderRepository.java        ← internal persistence contract
│       └── OrderStateMachine.java
├── inventory/
│   ├── package-info.java
│   ├── api/
│   │   ├── package-info.java           ← @NamedInterface("api")
│   │   ├── InventoryReservations.java
│   │   ├── ReserveItem.java
│   │   └── InsufficientStockException.java
│   └── internal/
│       ├── StockReservationService.java
│       └── StockRepository.java
└── billing/
    ├── package-info.java
    └── internal/
        └── BillingProcess.java
```

This model has two noteworthy layers:

1. **The contract** `OrderingFacade` and its DTOs sit in the root `ordering` package, which other modules are allowed to import under closed-module policy.
2. **The implementing bean** `DefaultOrderingFacade`, along with use-case handlers and repositories, sits under `ordering.internal`. Even if the implementing bean needs the Java `public` modifier for technical reasons, it remains an internal detail in the Spring Modulith model.

Putting the facade interface at the boundary and its implementation class inside ensures other modules depend only on **the interface type**, not constructors, framework annotations, or implementation collaborators.

### 3.1. When Using a Dedicated `api` Package

When the public API contains multiple independent groups, you can place the contract in `ordering.api` and declare:

```java
// ordering/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.ordering.api;
```

Callers then reference `ordering::api` in their dependency constraints. Classes inside `ordering.internal` are **not automatically** exposed. Pick **one** consistent placement style for contracts; there is no need to duplicate copies in both the root package and `api`.

## 4. Designing the Facade Contract Around Use Cases

A facade should speak in **business language**. For instance, `placeOrder`, `findOrder`, and `cancelOrder` express meaningful behaviors; `saveOrderEntity`, `getJpaRepository`, and `setStatusDirectly` typically leak implementation mechanics.

### 4.1. Public Interface

In `ordering/OrderingFacade.java`:

```java
package com.example.shop.ordering;

import java.util.Optional;
import java.util.UUID;

public interface OrderingFacade {

    PlaceOrderReceipt placeOrder(PlaceOrderCommand command);

    Optional<OrderSummary> findOrder(UUID orderId);
}
```

This is a **synchronous contract**. `placeOrder` returns a result once the use case reaches the state promised by the API; `findOrder` gives callers the information they need without returning the `Order` JPA entity.

### 4.2. Persistence-Independent DTOs

In the same `ordering` package:

```java
// ordering/OrderLineRequest.java
package com.example.shop.ordering;

public record OrderLineRequest(String sku, int quantity) {
    public OrderLineRequest {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

```java
// ordering/PlaceOrderCommand.java
package com.example.shop.ordering;

import java.util.List;
import java.util.Objects;

public record PlaceOrderCommand(String customerId, List<OrderLineRequest> lines) {
    public PlaceOrderCommand {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer ID is missing");
        }
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain at least one item");
        }
    }
}
```

```java
// ordering/PlaceOrderReceipt.java
package com.example.shop.ordering;

import java.util.UUID;

public record PlaceOrderReceipt(UUID orderId, String status) {}
```

```java
// ordering/OrderSummary.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderSummary(UUID id, String customerId, String status) {}
```

**Note:** The example uses `String status` for brevity; in a real system, a public enum or value object with clear semantics and version compatibility management may be preferable. `List.copyOf` prevents callers from mutating the list after creating the command. Validating SKU and quantity shape is input validation; checking customer eligibility, pricing, and stock still belongs to business logic.

A facade **must not return** `OrderEntity`, `Page<OrderEntity>`, or `JpaRepository<OrderEntity, ...>`. Such types couple callers to persistence mechanisms and internal structure rather than business outcomes.

### 4.3. Defining Errors as Part of the Contract

Callers need to distinguish:

- Malformed commands: missing customer ID, invalid quantity.
- Business rejections: out of stock, ineligible customer, or order cannot be canceled.
- Infrastructure / transient failures: database or external system unavailable.

You can choose public business exceptions, `sealed interface` results, or stable error codes depending on project policy. Never return `DataIntegrityViolationException` or raw SQL errors directly to callers and force them to understand your schema. Clearly document **which errors are retryable** and whether repeated calls cause duplicate side effects.

## 5. Implementing the Facade: Delegating to Internal Services

The facade is the published entry point; it does not need to implement every algorithm itself. Put the implementation in `ordering.internal`:

```java
// ordering/internal/DefaultOrderingFacade.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderSummary;
import com.example.shop.ordering.OrderingFacade;
import com.example.shop.ordering.PlaceOrderCommand;
import com.example.shop.ordering.PlaceOrderReceipt;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class DefaultOrderingFacade implements OrderingFacade {

    private final PlaceOrderService orders;

    public DefaultOrderingFacade(PlaceOrderService orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderReceipt placeOrder(PlaceOrderCommand command) {
        return orders.placeOrder(command);
    }

    @Override
    public Optional<OrderSummary> findOrder(UUID id) {
        return orders.findSummary(id);
    }
}
```

`PlaceOrderService` is an **internal** class that orchestrates business logic; it can be replaced, split, or optimized without changing the facade interface. The `DefaultOrderingFacade` bean is how Spring supplies the implementation to callers injecting `OrderingFacade`.

The snippet below illustrates the **orchestration intent** of the internal service; `Order`, `OrderRepository`, mappers, and persistence methods must be implemented according to your project's actual model:

```java
// ordering/internal/PlaceOrderService.java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.api.InventoryReservations;
import com.example.shop.inventory.api.ReserveItem;
import com.example.shop.ordering.OrderSummary;
import com.example.shop.ordering.PlaceOrderCommand;
import com.example.shop.ordering.PlaceOrderReceipt;
import com.example.shop.ordering.events.OrderPlaced;
import java.util.Optional;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {

    private final InventoryReservations inventory;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public PlaceOrderService(
        InventoryReservations inventory,
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.inventory = inventory;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public PlaceOrderReceipt placeOrder(PlaceOrderCommand command) {
        var requested = command.lines().stream()
            .map(line -> new ReserveItem(line.sku(), line.quantity()))
            .toList();

        UUID reservationId = inventory.reserve(requested);
        Order order = Order.from(command, reservationId);
        orders.save(order);
        events.publishEvent(new OrderPlaced(order.id()));

        return new PlaceOrderReceipt(order.id(), "PLACED");
    }

    @Transactional(readOnly = true)
    public Optional<OrderSummary> findSummary(UUID orderId) {
        return orders.findById(orderId)
            .map(order -> new OrderSummary(
                order.id(), order.customerId(), order.status()
            ));
    }
}
```

These code snippets are **sketches for learning module boundaries**, not standalone runnable examples: `InventoryReservations`, `OrderRepository`, `Order`, and storage infrastructure require real implementations, fixtures, and test configuration. `Order.from(...)` is an illustrative aggregate factory method. `reserve(...)` must define error semantics and concurrency locking rather than assuming it always succeeds.

Key point: `PlaceOrderService` is allowed to work with entities and repositories of **the `ordering` module itself**, while only calling `InventoryReservations` from **the API published** by `inventory`.

### 5.1. Contract of the Called Module

The `inventory` module provides a small API in `inventory.api`:

```java
// inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

```java
// inventory/api/ReserveItem.java
package com.example.shop.inventory.api;

public record ReserveItem(String sku, int quantity) {}
```

```java
// inventory/api/InventoryReservations.java
package com.example.shop.inventory.api;

import java.util.List;
import java.util.UUID;

public interface InventoryReservations {
    UUID reserve(List<ReserveItem> items);
}
```

The implementation can reside in `inventory.internal.StockReservationService`, while inventory control logic and JPA repositories stay completely inside `inventory`. `ordering` does not need to know whether inventory uses optimistic locking, conditional SQL updates, or another mechanism.

## 6. Facade Boundaries Must Match Dependency Rules

A facade protects the design only if Spring Modulith **knows what is published and which dependency directions are allowed**.

### 6.1. `ordering` May Only Call `inventory::api`

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

Here, the facade in `ordering`'s root package is the default API of a closed (`CLOSED`) module; inside `ordering`, code may only reference the `inventory::api` named interface of `inventory` and any other permitted interfaces per actual configuration.

### 6.2. `billing` May Only Read Published Facade Contracts or Events

To let `billing` reference `OrderingFacade` in `ordering`'s **root package**, an example declaration is:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering"
)
package com.example.shop.billing;
```

If it only needs to handle events, you can place `OrderPlaced` in `ordering.events` and expose a named interface:

```java
// ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

```java
// ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

When `billing` only needs events, you can **narrow** `billing`'s `allowedDependencies` to `"ordering::events"`, provided `billing` code does not need types from `ordering`'s root API. Never let `billing` simultaneously call internal repositories and handle events merely because those classes carry the `public` modifier.

### 6.3. Example Dependency Matrix

| Caller | Type/bean to use | Valid across boundary? | Reason |
| --- | --- | --- | --- |
| `billing` | `ordering.OrderingFacade` | Yes, if declaration allows `ordering` | Interface in root API |
| `billing` | `ordering.internal.DefaultOrderingFacade` | No | Implementation sits in internal package |
| `billing` | `ordering.internal.OrderRepository` | No | Exposes another module's persistence |
| `ordering` | `inventory.api.InventoryReservations` | Yes | `inventory::api` is published and permitted |
| `ordering` | `inventory.internal.StockRepository` | No | Crosses closed module boundary and caller constraint |
| `billing` | `ordering.events.OrderPlaced` | Yes, if `ordering::events` is permitted | Published event contract |

One important note: `allowedDependencies` constrains **module relationships**, without creating beans or new endpoints; `@NamedInterface` exposes **a set of types**, without automatically enforcing user security permissions. Authentication, authorization, and data protection must be designed separately at appropriate enforcement points.

## 7. Transactions and Events: What Does a Facade Promise?

A facade's promise must match transaction boundaries and cross-module coordination. If `placeOrder(...)` returns `"PLACED"`, you must define **which conditions have already been satisfied** before returning.

### 7.1. Synchronous Calls When the Outcome Is a Decision Precondition

If `ordering` only accepts an order after `inventory.reserve(...)` confirms sufficient stock, a synchronous facade is an intuitive choice:

```mermaid
sequenceDiagram
    participant C as Caller
    participant F as OrderingFacade
    participant O as PlaceOrderService
    participant I as InventoryReservations
    participant E as Event Publisher
    C->>F: placeOrder(command)
    F->>O: placeOrder(command)
    O->>I: reserve(items)
    alt Insufficient stock
        I-->>O: InsufficientStock
        O-->>F: Business rejection
        F-->>C: Clear error result
    else Stock reserved successfully
        I-->>O: reservationId
        O->>O: Save order
        O->>E: publish OrderPlaced
        O-->>F: receipt
        F-->>C: receipt
    end
```

The diagram shows **responsibility flow**, not an assumption that every step is guaranteed inside a single physical transaction. If two modules share a datasource and transaction, consistent updates can be designed; if they cross network calls or two independent data stores, corresponding recovery/compensation is needed. A `@Transactional` annotation on an internal service **does not magically create atomicity** across two independent systems.

Therefore, before finalizing a facade, ask:

1. Does the returned result mean "the order is durably saved" or merely "the request was accepted"?
2. If stock reservation succeeds but saving the order fails, who releases the stock and when?
3. If the client retries after a timeout, where is the idempotency key managed?
4. If the transaction rolls back, are notifications or listeners prevented from running?

If the workflow executes asynchronously, the facade can return status `"ACCEPTED"` with a `requestId` and expose a progress query API. Do not return `"PLACED"` when the request has only entered a queue without meeting the promised condition.

### 7.2. Publishing Events After Changes and Controlling Side Effects

Once an order is accepted, `ordering` publishes `OrderPlaced` so `billing` initiates payment processing. A listener in `billing` references the **public event type**, without needing `ordering.internal.PlaceOrderService`.

How `ApplicationEventPublisher.publishEvent(...)` and listeners execute depends on configuration and annotations. For instance, with `@ApplicationModuleListener`, Spring Modulith supports transaction-bound and asynchronous listener execution. In practice, understand post-commit timing, retry behavior, handler failures, and event reprocessing; never promise **exactly-once** processing merely because the facade emitted an event.

A facade can help establish **when business events are published**, yet it does not replace the event publication registry, outbox pattern, or chosen delivery guarantees. `billing` still needs idempotency when receiving duplicate `OrderPlaced` events.

### 7.3. Where Should Transactions Live?

In the example, `@Transactional` sits on `PlaceOrderService.placeOrder(...)`—where the use case is orchestrated. Placing the transaction boundary directly on the facade can also fit another model, as long as the transaction wraps the right unit of work and calls pass **through a Spring-managed proxy bean** so AOP works. Avoid relying on internal `this.method()` calls expecting a transaction proxy to start a new transaction.

Distinguishing responsibilities:

| Boundary | What to decide |
| --- | --- |
| **Facade / API** | Permitted commands, results, errors, and sync/async commitments |
| **Use-case service** | Orchestration sequence, transactions, business precondition checks |
| **Domain and persistence** | Data invariants, locking/concurrency, valid state transitions |
| **Events / integration** | Publishing and consuming after changes, duplicate notifications, retries, compensation |

## 8. Avoiding Turning the Facade into a "God Object"

A facade is not a dumping ground for every module's logic in one giant class. An `ApplicationFacade` with hundreds of methods like `createOrder`, `updateCustomer`, `reserveStock`, and `refundPayment` fails to represent clean business boundaries because it owns too many decisions.

### Signs a Facade Has Wrong Responsibilities

| Sign | Why it is harmful | Direction to fix |
| --- | --- | --- |
| Facade accepts `OrderEntity` and returns `StockEntity` | Leaks persistence across modules | Use commands, DTOs, and business results |
| Facade accepts `EntityManager` / `JpaRepository` from callers | Callers dictate storage details | Keep repositories inside the data-owning module |
| Facade returns `Object` or `Map<String, Object>` for every use case | Vague contract, hard to verify | Define clearly named request and response types |
| Facade calls back into caller module's internal services | Creates cyclic dependencies and tight coupling | Use events/contracts assigning clear owners |
| One single facade holds every application operation | Unclear ownership, wide blast radius | Place facades per module or capability/use-case group |
| Facade checks stock itself by reading tables | Breaks `inventory`'s invariant | Call `InventoryReservations` |
| Facade returns HTTP statuses or `ResponseEntity` | Couples module contract to transport | Let controllers map business results to HTTP |
| Facade only exposes `create`, `update`, `delete` on entities | Lacks business semantics | Redesign behaviors like `placeOrder`, `cancelOrder`, `reserve` |

**Split when reasonable:** A module can expose multiple small facades, such as `OrderCommands` and `OrderQueries`, if the two use-case groups evolve at different rates or have distinct access rules. Each module does not have to have exactly one interface; the goal is **an understandable, stable API surface**.

### 8.1. Facades and Security Are Not the Same Layer

A facade is often a convenient place to enforce application access policies, yet it is not inherently aware of user principals or roles. When different callers (HTTP, batch jobs, events) share the same facade, define **who is authorized** to invoke a command, where authorization is checked, and how security context propagates consistently. Never protect only the REST controller if internal callers can use the facade to bypass critical checks.

### 8.2. Controlling Contract Changes

Swapping the implementing class from `PlaceOrderService` to `OrderWorkflow` generally does not affect callers as long as `OrderingFacade` stays intact. However, removing `placeOrder`, altering `PlaceOrderReceipt`, or changing error semantics can break consumers. Treat the facade as a **maintained contract**:

- Expose only the data types callers genuinely need.
- Plan backward compatibility when adding fields or new behaviors.
- Test consumer usage paths, especially failure cases.
- Separate internal refactors that preserve the contract from API changes requiring coordinated updates.

## 9. Verifying Boundaries with `ApplicationModules`

A facade design only holds over time when other modules cannot quietly bypass it. With Spring Modulith, you can write a test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void dependenciesRespectModuleFacades() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks the architectural rules enforced by Spring Modulith, typically including **cycles between modules**, **access to internal packages of closed modules**, and **dependencies violating `allowedDependencies`**.

Try a broken class in `billing`:

```java
package com.example.shop.billing.internal;

import com.example.shop.ordering.internal.PlaceOrderService;

class WrongBillingService {
    private final PlaceOrderService orders; // depends on internal implementation

    WrongBillingService(PlaceOrderService orders) {
        this.orders = orders;
    }
}
```

Even though `PlaceOrderService` is `public` in the example, **that does not make it a module API**. Java compiles this relationship, yet while `ordering` is a closed module, the architecture test must report that `billing` directly references an internal type. The fix is to inject `OrderingFacade` and use the published behavior, or re-evaluate `billing`'s actual need.

Do not fix it by switching all of `ordering` to `OPEN` or publishing `ordering.internal` as a named interface just to make the test pass. Doing so allows callers to keep depending on implementation details.

**Limitation:** `verify()` analyzes source/bytecode dependencies at the module level; it does not prove `OrderingFacade` applies transactions properly, succeeds at runtime, or uses the database safely. Architecture tests must be paired with behavioral test layers.

## 10. Testing the Facade with `@ApplicationModuleTest`

A facade is the natural entry point for testing a module **through the contract consumers see**. With `@ApplicationModuleTest`, you can bootstrap the tested module's slice of the application with the appropriate bootstrap mode.

Example test class placed in the `ordering` package:

```java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingFacadeTests {

    @Autowired OrderingFacade facade;

    @Test
    void unknownOrderDoesNotLeakInternalEntity() {
        UUID missingId = UUID.fromString(
            "00000000-0000-0000-0000-000000000042"
        );
        assertThat(facade.findOrder(missingId)).isEmpty();
    }
}
```

This example verifies part of the **unknown order lookup** contract. Because `ordering`'s use-case service directly depends on `inventory`, the test uses `DIRECT_DEPENDENCIES` to supply that module when bootstrapping the context. To run for real, the project still needs implementing beans, repositories, an appropriate datasource/test infrastructure, and test data without `missingId`. This is not yet the full facade suite.

### 10.1. Choosing Bootstrap Mode by Purpose

| Test scope | When to use | Points to watch |
| --- | --- | --- |
| `STANDALONE` | Test `ordering` with external collaborators replaced by test doubles | Must supply dependent beans such as `InventoryReservations` when the use case needs them |
| `DIRECT_DEPENDENCIES` | Test `ordering` together with its direct dependency `inventory` | Inventory infrastructure must be ready when testing for real |
| `ALL_DEPENDENCIES` | Test a module graph including transitive dependencies | Larger scope, slower tests, harder to isolate root causes |

Use `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` when you want to call the real facade and verify real collaboration with the inventory module. If the goal is solely ordering logic, the default mode with appropriate mocks/test doubles keeps tests more focused. Never alter production API packages just to dodge setting up a test environment.

### 10.2. What Should Be Tested Through the Facade?

A meaningful suite should cover both happy and failure paths:

1. **Successful order placement:** sufficient stock, `placeOrder` returns `orderId` and the promised status; repository saves the right data.
2. **Insufficient stock:** facade returns/throws the documented business error, does not save an invalid order, and does not emit a confirmation event.
3. **Invalid input:** command with blank SKU or quantity `<= 0` is rejected per policy.
4. **Nonexistent order:** `findOrder` returns `Optional.empty()`, without leaking JPA exceptions.
5. **Repeated calls:** if an idempotency key exists, resubmitting the same request does not create two unintended orders.
6. **Mid-workflow failure:** if saving the order fails after reserving stock, transaction/compensation leaves state consistent with commitments.

For real integration requirements, use appropriate test databases, concurrency tests, and event tests rather than asserting only return types.

### 10.3. Testing Events at the Boundary

If `ordering` emits `OrderPlaced`, tests should verify:

- The event carries the exact `orderId` of the newly accepted order.
- The event is not treated as business-committed if the corresponding transaction rolls back.
- The `billing` listener receives only public data and handles duplicate notifications safely.
- When the listener fails, retry/replay and publication registry mechanics meet integration requirements.

Spring Modulith provides utilities for building event-testing scenarios; pick APIs compatible with your project's dependency version. Never conclude "exactly-once" delivery merely because a single event publication test passes.

### 10.4. Database Tests Preserving Invariants

`inventory` must protect the invariant **never reserve over available stock**, even when multiple orders invoke the facade concurrently. For example, a test should seed stock `1`, issue two concurrent `reserve(1)` calls, and verify **at most one** succeeds and stock never goes negative.

This test belongs to the module owning the data, even when triggered via `ordering`'s facade. The facade must not deduct stock itself merely to make high-level tests easier to write.

## 11. CI Quality Gates and Change Control

For a change across module boundaries, the pipeline should check both **architecture** and **behavior**:

```text
Pull request
   |
   +-- Compile / JUnit
   |      |
   |      +-- ApplicationModules.verify()
   |               -> No imports of ordering.internal from billing
   |
   +-- @ApplicationModuleTest
   |      -> Facade handles use cases per contract
   |
   +-- Database / transaction / concurrency tests
   |      -> No over-reservation; rollbacks work properly
   |
   +-- Event / integration tests
          -> Accurate payloads, idempotency, error handling
   |
   +-- Merge condition: all mandatory gates pass
```

If using Maven, standard JUnit tests can run in a stage executing `./mvnw test`; with Gradle, use the corresponding test command. Splitting fast and slow tests depends on project needs. The key requirement is that **`ModularityTests` actually executes and can fail CI** when internal imports or cyclic dependencies appear.

### 11.1. Review Checklist for Facade Changes

| Review question | Red flag to fix |
| --- | --- |
| Do method names describe business behavior? | `saveEntity`, `executeSql` appearing on the facade |
| Are input/output types stable and persistence-independent? | Returning JPA entities or unnecessary framework types |
| Do other modules import only published APIs? | Importing `ordering.internal.*` |
| Are errors, retries, and idempotency documented? | Callers do not know whether a timed-out command is safe to retry |
| Do transaction/event emission points match commitments? | Receipt claims success even though workflow is only queued |
| Are there tests after the change? | Editing the interface without testing consumers |

## 12. When Should You Not Add a New Facade?

You do not need to automatically wrap every class in a facade. If a small module exposes a single stable interface `InventoryReservations`, that interface is already **the business entry point**. Adding an `InventoryFacade` that merely delegates to `InventoryReservations` without improving access policy, contract semantics, or evolvability is redundant indirection.

A facade is especially helpful when:

- A module has many internal services, yet outsiders should see only a few use cases.
- Implementations need to evolve without breaking callers.
- Documentation about contracts, errors, and command effects needs one central place.
- Migrating a legacy application that currently calls internals toward controlled boundaries.
- Multiple external adapters (HTTP, batch, events) must pass through the same business policies.

Conversely, if a facade starts holding business operations for the entire application, revisit module boundaries before adding another method.

## 13. Practice Exercise: Moving from Internal Service Calls to a Facade

Suppose `billing.internal.InvoiceService` currently imports `ordering.internal.OrderRepository` to check whether an order exists before issuing an invoice. The developer explains that the repository already exists and calling it directly is faster.

**Tasks:**

1. Explain why calling the repository from `billing` breaks the module boundary even though the Java code compiles.
2. Design a facade method for `billing` to look up order status by `orderId`.
3. Decide which DTO should be exposed and which details must stay in `ordering.internal`.
4. Declare the appropriate `allowedDependencies` for `billing`.
5. Propose one architecture test, two facade tests, and one related integration test.

### Reference Solution

`OrderRepository` is owned by `ordering`: only `ordering` understands how orders are stored and state transition rules. `billing` must not depend on another module's entities or database. Publish `OrderingFacade.findOrder(UUID orderId)` returning `Optional<OrderSummary>` in `ordering`'s root package, keeping the implementation and repository in `ordering.internal`.

Because the caller needs an API type in the root package, `billing/package-info.java` can use `allowedDependencies = "ordering"`. If the facade is later moved to a dedicated named interface `ordering::queries`, narrow the dependency to `ordering::queries` when `billing` code only needs that group.

Architecture test: `ApplicationModules.of(ShopApplication.class).verify()` must catch a field or call from `billing` to `ordering.internal.OrderRepository`. Facade tests: `findOrder` returns empty when the order is missing and returns the accurate summary when the order exists. Integration test: when order data is updated in `ordering`, `billing` observes the committed status accurately through the facade without directly accessing order tables or entities. If events are involved, add tests for duplicate notifications or listener failures per policy.

**Extended challenge:** The invoicing workflow needs the locked order amount. Should `OrderEntity` be added to `OrderSummary` so billing calculates the amount itself? No. Determine which module owns the finalized value and expose the right business fact or behavior; billing must not interpret internal entities merely for "convenience".

## 14. Checklist for Finalizing a Facade at a Module Boundary

- [ ] The facade represents clear use cases owned by a single module.
- [ ] Public interfaces and types reside in the root package or a declared named interface.
- [ ] Implementations, application services, domain entities, and repositories reside in appropriate internal packages.
- [ ] Requests, responses, and errors carry clear semantics without leaking JPA entities or unnecessary framework details.
- [ ] Callers depend only on the facade and other permitted APIs; `allowedDependencies` reflects the right direction.
- [ ] No cycles or requirements for the facade to call back into consumer modules' internal services.
- [ ] Sync/async result commitments, transactions, rollbacks, and idempotency are defined.
- [ ] Event types are exposed intentionally; listeners do not need to import internal services or repositories.
- [ ] `ApplicationModules.verify()` runs in CI to catch invalid dependencies.
- [ ] `@ApplicationModuleTest` and database, concurrency, event, and integration tests cover critical behaviors.
- [ ] API changes are reviewed for stability and consumer impact.

**Remember:** A facade is a **business promise at a module boundary**. By exposing only necessary operations and data, keeping all execution details behind the contract, and verifying boundaries with Spring Modulith, each module can evolve more independently while preserving sound collaboration across application capabilities.
