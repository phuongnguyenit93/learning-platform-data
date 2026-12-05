# Relationship between named interfaces and facades

In Spring Modulith, a **facade** (a front-facing class or interface) is an **API design pattern**: it provides a simplified entry point for a set of capabilities behind a module. A **named interface** is a **Spring Modulith architectural concept**: it defines a group of types that an application module exposes to other modules. The two concepts are commonly used together: place the **facade contract** in a package annotated with `@NamedInterface`, keep implementations/repositories internal, and verify that consuming modules depend solely on the exposed contract.

This lesson belongs to the **Named interfaces** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The overarching goal is verifying architectural boundaries with `ApplicationModules` and dependency rules, combined with `@ApplicationModuleTest`, event tests, database/integration tests, and CI quality gates to prevent invalid dependencies and regressions.

> **Brief distinction:** *Facade* answers **"which operation should other modules call, and through what entry point?"**; *named interface* answers **"which types are exposed as a module's API, and under what name?"**. A named interface can contain facades, DTOs, and events; it is not required to contain only a single Java `interface`.

## 1. Problem: another module needs a capability, not the internals

Suppose an e-commerce application has:

- `inventory`: manages stock, data, reservation rules, and transactions.
- `order`: creates orders and needs to ask `inventory` to reserve stock before confirming.

A tightly coupled design would let `order` call `StockRepository`, update `StockEntity`, or know `StockAllocationPolicy`. Then `order` would have to understand storage schemas, concurrency policies, technical exceptions, and `inventory`'s implementation details. Internal changes in `inventory` would ripple into `order`.

A facade reduces this problem by giving `order` a business-meaningful operation:

```java
ReservationResult reserve(String sku, int quantity);
```

Inside `inventory`, the facade can coordinate repositories, check quantity rules, manage transactions, and map results to a DTO. Externally, callers only need the `reserve` contract and `ReservationResult`.

**However, having a facade alone is not enough to protect the architecture.** If `order` is still free to import `public` types in `inventory.internal`, teammates could bypass the facade in a future edit. Spring Modulith lets you express boundaries and verify those dependencies.

## 2. How do facades and named interfaces differ?

| Perspective | Facade | Named interface |
| --- | --- | --- |
| Nature | Design pattern, entry point for one or more capabilities | Named group of API types in the application module model |
| Commonly expressed by | A Java `interface` plus implementation, or a public entry-point class | `@NamedInterface("...")` on the package containing API types |
| Purpose | Hide internal business orchestration and complexity | Declare the exposed surface to verify cross-module dependencies |
| Members | Methods defined by the facade | May contain one or more facades, commands, DTOs, records, enums, events |
| Determines dependency permissions? | Does not impose architectural policy by itself | Combines with `allowedDependencies` to specify what consuming modules may use |
| Executes behavior directly? | The facade implementation can execute real logic | The annotation only describes the API; it does not create beans or run logic |
| Must they always be used together? | No; a facade can reside in a module's default API | No; a named interface might contain only event types or DTOs |

In Java, `public` is a language-level accessibility condition. With a **closed application module**, Spring Modulith also distinguishes the root package's default API, named interfaces exposed in subpackages, and unexposed internal subpackages. Consequently, a `public` class in `inventory.internal` **can compile when referenced by another module**, yet still be flagged by architecture tests as an invalid dependency.

## 3. Design: facade as a contract inside a named interface

Suppose `ShopApplication` is the `@SpringBootApplication` class in `com.example.shop`. Under default module detection, `inventory` and `order` are two application modules:

```text
com.example.shop
├── ShopApplication.java
├── inventory/                         ← application module: inventory
│   ├── api/
│   │   └── reservations/
│   │       ├── package-info.java    ← @NamedInterface("reservations")
│   │       ├── InventoryReservationFacade.java
│   │       └── ReservationResult.java
│   └── internal/
│       ├── InventoryReservationService.java
│       ├── StockRepository.java
│       ├── StockEntity.java
│       └── StockAllocationPolicy.java
└── order/                             ← application module: order
    ├── package-info.java
    └── OrderPlacementService.java
```

The exposed interface is **`inventory::reservations`**. This name joins the application module name `inventory` and the named interface name `reservations` with `::`. It is **not** Java `import` syntax or a package path.

### Step 1: declare the API package

Create `src/main/java/com/example/shop/inventory/api/reservations/package-info.java`:

```java
/**
 * Inventory reservation contract for other application modules.
 *
 * <p>Consumers use InventoryReservationFacade and ReservationResult;
 * repositories, entities, and allocation algorithms always remain
 * internal implementation details of inventory.
 */
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.api.reservations;
```

`package-info.java` must declare the **exact package** containing the API. `@NamedInterface("reservations")` exposes eligible types in this package as a named interface of the `inventory` module. Merely naming a folder `reservations` or declaring Java `public` is **not enough** for a closed module's subpackage to become a named interface.

### Step 2: define the facade and public DTO

```java
// InventoryReservationFacade.java
package com.example.shop.inventory.api.reservations;

/**
 * Entry point for requesting stock reservations for orders.
 *
 * <p>Implementations are responsible for validating rules and consistency.
 */
public interface InventoryReservationFacade {

    /**
     * Attempt to reserve quantity units of the SKU.
     *
     * @param sku item identifier, must not be blank
     * @param quantity positive quantity
     * @return acceptance outcome or rejection reason code
     */
    ReservationResult reserve(String sku, int quantity);
}
```

```java
// ReservationResult.java
package com.example.shop.inventory.api.reservations;

/** Result DTO independent of entities or repositories. */
public record ReservationResult(
        boolean accepted,
        String reasonCode
) {}
```

Here, the **facade** is `InventoryReservationFacade`: module consumers see a `reserve` operation with business semantics. The **named interface** is `inventory::reservations`: the set of exposed types comprising `InventoryReservationFacade` and `ReservationResult` in the marked package.

Do not place `StockEntity`, `StockRepository`, or `StockAllocationPolicy` inside `api.reservations`. If a new public type is added to an exposed package, it can inadvertently widen the API surface. Review both **package members** and **public signatures** of types in the package.

### Step 3: keep the implementation behind the facade

For example, `inventory` implements the facade itself:

```java
// InventoryReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.reservations.InventoryReservationFacade;
import com.example.shop.inventory.api.reservations.ReservationResult;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryReservationService implements InventoryReservationFacade {

    private final StockRepository stocks;

    InventoryReservationService(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    @Transactional
    public ReservationResult reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return new ReservationResult(false, "INVALID_REQUEST");
        }

        // The internal repository contract must update stock
        // safely under a transaction when contention occurs.
        boolean reserved = stocks.reserveIfAvailable(sku, quantity);

        return reserved
                ? new ReservationResult(true, "ACCEPTED")
                : new ReservationResult(false, "OUT_OF_STOCK");
    }
}
```

The internal repository used by the example has a minimal contract:

```java
// StockRepository.java
package com.example.shop.inventory.internal;

interface StockRepository {
    boolean reserveIfAvailable(String sku, int quantity);
}
```

These snippets illustrate **separation of responsibilities**, not a complete runnable application: a real system needs a bean implementing `StockRepository`, persistence, error handling, idempotency, and concurrency checks on stock. Ensure `reserveIfAvailable` uses proper conditional updates or locking; adding `@Transactional` alone does not prevent all race conditions.

Spring can manage `InventoryReservationService` as a `@Service` bean and inject it via the **public interface** `InventoryReservationFacade` into other modules. There is no need to move the implementation class up into the API package for Spring to see it.

```mermaid
flowchart LR
    subgraph O["order (consuming module)"]
        OrderService["OrderPlacementService"]
    end
    subgraph I["inventory (closed module)"]
        Facade["reservations: InventoryReservationFacade"]
        DTO["reservations: ReservationResult"]
        Impl["internal: InventoryReservationService"]
        Repo["internal: StockRepository / StockEntity"]
        Impl -->|"implements"| Facade
        Impl --> Repo
        Facade --- DTO
    end
    OrderService -->|"inventory::reservations"| Facade
    OrderService -.->|"not allowed"| Impl
    OrderService -.->|"not allowed"| Repo
```

## 4. Consuming modules depend only on the exposed facade

Define dependency permissions on `order`'s side in `src/main/java/com/example/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.order;
```

`allowedDependencies` narrows `order`'s relationships: it may only reference `inventory`'s `reservations` API group. If `inventory` later adds `inventory::events` or a default API in the root package, `order` is **not automatically allowed** to use those parts.

Example of a service in `order`:

```java
// OrderPlacementService.java
package com.example.shop.order;

import com.example.shop.inventory.api.reservations.InventoryReservationFacade;
import com.example.shop.inventory.api.reservations.ReservationResult;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final InventoryReservationFacade inventory;

    public OrderPlacementService(InventoryReservationFacade inventory) {
        this.inventory = inventory;
    }

    public boolean tryReserveForOrder(String sku, int quantity) {
        ReservationResult result = inventory.reserve(sku, quantity);
        return result.accepted();
    }
}
```

The name `tryReserveForOrder` reflects an operation that **can change stock state**, unlike a read-only availability check. In real order-creation flows, when stock reservation succeeds but order creation fails, there must be reservation release or compensating logic; do not treat this short snippet as a complete cross-module transaction solution.

| Reference from `order` | Which part of `inventory`? | With `allowedDependencies = "inventory::reservations"` |
| --- | --- | --- |
| `api.reservations.InventoryReservationFacade` | Named interface `reservations` | **Valid** |
| `api.reservations.ReservationResult` | Named interface `reservations` | **Valid** |
| `internal.InventoryReservationService` | Internal implementation | **Violation** if `order` depends directly |
| `internal.StockRepository` | Internal repository | **Violation** if `order` depends directly |
| Public type in root package `inventory` | Default API (*unnamed interface*) | **Violation** because it is outside the `reservations` permission |
| Type in `inventory::events` (if present) | Another named interface | **Violation** because it is not permitted |

If an internal implementation is package-private, Java blocks references from `order` at compilation time. If the implementation is `public` for framework or internal architectural reasons, Spring Modulith still verifies cross-module dependencies at the architectural level.

**Two questions to ask during code review:** (1) does the used type belong to an API exposed by `inventory`; (2) is `order` permitted to use that exact API part? A `public` class or an available bean alone does not guarantee both conditions.

## 5. Valid variations of facades and named interfaces

### Variation A: facade in the root package, using the default API

Spring Modulith treats public types in the **root package** of a closed module as the default API. If an application has `com.example.shop.inventory.InventoryFacade`, consuming modules can be permitted to call it via `allowedDependencies = "inventory"`. In that case, `@NamedInterface` is not strictly needed just to expose this class.

```java
// src/main/java/com/example/shop/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This fits a module with **very few public entry points**, all belonging to a carefully designed root API. However, if the root package contains several other public types, the name `inventory` grants dependency permission to the **default API** as a whole, not just one specific facade.

### Variation B: facade in a named interface

This is the main example: `InventoryReservationFacade` lives in `inventory.api.reservations` and is exposed with `@NamedInterface("reservations")`. Consumers restrict themselves via `inventory::reservations`. This suits modules with multiple communication styles or needing per-capability permissions.

### Variation C: one named interface with multiple contracts

A named interface can contain multiple facades/ports and DTOs if they serve the same capability—for instance, `InventoryReservationFacade` and `ReservationQueries` in `reservations`. However, each added type also expands the consumable API. If read and write capabilities have different users or permissions, split them into `inventory::reservations` and `inventory::queries`.

### Variation D: a named interface without a facade

For example, `inventory::events` contains only `StockReserved` or `StockDepleted` as event records. Other modules may reference **event types** without calling a synchronous facade. That proves a named interface is a group of API types, not synonymous with the facade pattern.

| Design | Facade? | Named interface? | When does it make sense? |
| --- | --- | --- | --- |
| `inventory.InventoryFacade` in root package | Yes | Optional | A small, stable default API |
| `inventory.api.reservations.InventoryReservationFacade` | Yes | Yes, `reservations` | Need to scope a specific capability |
| `inventory.events.StockReserved` | No | Yes, `events` | Communication via exposed events |
| `inventory.internal.InventoryReservationService` | Can orchestrate behind facade | Not exposed | Implementation detail disallowed across modules |

> **Do not conflate annotations with design patterns:** adding `@NamedInterface` does not generate a facade; creating a `*Facade` class does not automatically expose a subpackage in the Spring Modulith model.

## 6. Facades must guard DTO and transaction boundaries

A well-designed facade hides implementation details while **not leaking internal types through signatures**.

The following example leaks the contract:

```java
// DO NOT DESIGN IT THIS WAY
package com.example.shop.inventory.api.reservations;

import com.example.shop.inventory.internal.StockEntity;

public interface InventoryReservationFacade {
    StockEntity reserve(String sku, int quantity);
}
```

Even though the interface sits in a valid named interface, consuming modules are pulled into `StockEntity` from the `internal` package. Schema changes or lazy loading can break consumer code. Return `ReservationResult` or a stable public DTO/event containing only the required data.

Key points when designing a facade:

1. **Business-oriented operation names:** `reserve(...)`, `release(...)`, `confirm(...)`; avoid turning raw CRUD repositories into cross-module APIs.
2. **Minimal inputs/outputs:** use identifiers, value types, and exposed DTOs; avoid accepting/returning JPA entities, repositories, or persistence-specific exceptions.
3. **Side-effect semantics:** document whether operations are read or write, transaction boundaries, idempotency, rejection reporting, and error handling.
4. **Responsibility boundaries:** `inventory`'s facade owns reserving stock; `order` orchestrates order placement and failure recovery.
5. **Controlled evolution:** changing internal code does not require changing the API; adding methods or public types is a contract change needing review and tests.

Spring Modulith can verify **static dependency paths between application modules**, but cannot by itself prove a reservation operation is atomic or that cross-module transactions have compensation logic. That requires database and integration tests.

## 7. Verifying boundaries with `ApplicationModules.verify()`

Create a JUnit architecture test in the package containing the application class:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleConsumersUsePublishedFacades() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the **entire application module model** discovered from `ShopApplication`, not just the `order` module despite the test method's name. Core checks include dependency cycles, access to unexposed APIs of closed modules, and `allowedDependencies` constraints.

Try each change sequentially, adding only **one temporary dependency** at a time:

| Experiment | Scenario | Expectation |
| --- | --- | --- |
| **A — Valid** | `order` references only `InventoryReservationFacade` and `ReservationResult` | PASS if remaining modules are valid |
| **B — Bypassing facade** | `order` directly references a `public` type in `inventory.internal` | FAIL due to accessing unexposed internal types |
| **C — Wrong named interface** | `order` references an exposed but unpermitted `inventory.api.events.StockReserved` | FAIL due to exceeding `allowedDependencies` |
| **D — Mistaking root API** | `order` uses public `inventory.InventoryAdministration` in the root package | FAIL when permission is only `inventory::reservations` |
| **E — Removing annotation** | Temporarily delete `@NamedInterface("reservations")`, keep `order` code | FAIL because the subpackage is no longer exposed |
| **F — Proper fix** | Restore annotation, keep `inventory::reservations`, remove invalid imports | PASS if the whole architecture is valid |

To test scenario B and observe a **Spring Modulith violation** rather than a Java compilation error, use a simulated `public` type in the `internal` package and actually reference it in a field, constructor, or method in `order`. An unused `import` statement might not produce a bytecode dependency strong enough for verification to report. Remove the intentional violation after the experiment.

**Do not fix errors by moving repositories into API packages or switching the module to open** just to pass tests. That weakens business boundaries. Fix it properly with a suitable facade operation, keeping implementations on the owning module's side.

The PASS/FAIL results above are **design-based expectations**, not test execution output from a learner's repository.

## 8. How does `@ApplicationModuleTest` verify facade behavior?

Architecture tests only confirm **code respects dependency boundaries**; they do not prove Spring creates beans or that reservation behavior is right. `@ApplicationModuleTest` helps bootstrap and test an application module in the proper context.

Example checking that the facade bean is present when booting `inventory`:

```java
// src/test/java/com/example/shop/inventory/InventoryModuleTest.java
package com.example.shop.inventory;

import com.example.shop.inventory.api.reservations.InventoryReservationFacade;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTest {

    @Autowired
    InventoryReservationFacade reservations;

    @Test
    void exposesReservationFacadeBean() {
        assertThat(reservations).isNotNull();
    }
}
```

This illustrative test requires module test setup, repository beans/datasources, or suitable test doubles so the application context can load. It proves **the facade entry point is provided at runtime**, not that every reservation case behaves properly.

To verify the `reserve` contract, add scenarios with controlled data:

| Case | Behavioral expectation | Test category |
| --- | --- | --- |
| Valid SKU with sufficient stock | `ReservationResult.accepted() == true`; reservation data persisted properly | Module + database/integration |
| Missing SKU or insufficient stock | Stable rejection outcome; stock is not deducted | Module + database |
| Zero or negative quantity | `INVALID_REQUEST`; repository is not invoked | Unit/module |
| Two concurrent requests exceeding real stock | Must not over-reserve stock | Integration/concurrency |
| Order creation fails after reserving stock | Undo/compensation runs as designed | Cross-module integration |
| Stock update emits event | Appropriate event published and handled properly, including duplicates | Event/integration |

If `inventory` publishes events via `inventory::events`, event consumers must be permitted to use that interface and have separate publish/receive tests. **Events are a different communication contract from synchronous facades**; choosing between them depends on coupling and timing/transaction requirements of the business flow.

## 9. CI quality gate: verifying both boundaries and behavior

Include `ModulithArchitectureTest` in the project's regular test suite alongside appropriate facade and database/integration tests.

Example with Gradle:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

A minimal CI quality gate should verify:

1. **Clean compilation:** public API types are usable by consumers under Java rules.
2. **Valid architecture:** `ApplicationModules.verify()` PASSES; `order` does not use `inventory.internal` or unpermitted named interfaces.
3. **Correct wiring:** `@ApplicationModuleTest` confirms the facade bean exists and the module initializes in the appropriate test scope.
4. **Correct behavior:** repository, transaction, event, and integration tests confirm the facade fulfills business commitments.
5. **Contract review:** changes to `@NamedInterface`, `allowedDependencies`, or public DTOs/facades have clear justification and consumer impact assessment.

When a mandatory test fails, the CI job must fail to block regressions. The `verify()` test should run on every code change, because a direct import to an implementation can appear in a tiny commit without breaking existing behavioral tests.

## 10. Common misconceptions

**"A named interface is a facade."** No. A named interface is an **exposed group of types**; a facade is an **entry-point design pattern for behavior**. A named interface can hold multiple facades/DTOs or only events.

**"Just create an `InventoryFacade` class and `order` can use it validly."** Insufficient. If the class sits in an unexposed subpackage of a closed module, `verify()` may still reject that dependency. Place the facade in the default API or an appropriate `@NamedInterface` package.

**"`@NamedInterface` automatically registers the facade bean."** No. Spring creates beans via separate dependency injection, component scanning, or configuration mechanisms. An API interface must have a real implementation if consuming modules need to inject it.

**"Using a facade means exposing the implementation too."** No. You can expose the facade interface and DTOs while keeping the implementing `@Service` class and repositories in `internal`.

**"Adding `inventory::reservations` grants access to all types in `inventory`."** No. That grants permission only to a specific named interface. Default APIs, other named interfaces, and internals are distinct surfaces.

**"If `ApplicationModules.verify()` PASSES, the business logic is guaranteed."** No. Architecture tests check inter-module relationships; databases, transactions, concurrency, and event publishing/handling require dedicated tests.

**"The more methods a facade has, the better."** An overly broad facade becomes a hard-to-stabilize catch-all API; every consumer sees excessive capabilities. Group operations by business capability and consider multiple named interfaces when responsibilities and consumers differ.

## 11. Practice exercise: routing a repository dependency back to a facade

### Context

Initially, `order` directly called `inventory.internal.StockRepository` to reserve stock. During refactoring, keep `inventory` as a **closed module** and expose only the stock reservation capability.

### Tasks

1. **Define boundaries:** state explicitly that `inventory` owns repositories, entities, reservation rules, and transactions; `order` only requests reservation outcomes.
2. **Design the contract:** create `InventoryReservationFacade.reserve(...)` and `ReservationResult` in `inventory.api.reservations`, without returning internal entities or repositories.
3. **Expose the package:** declare `@NamedInterface("reservations")` in the matching `package-info.java`.
4. **Move implementation:** use `InventoryReservationService` in `inventory.internal` to implement the facade and interact with the repository behind it.
5. **Restrict the consuming module:** set `allowedDependencies = "inventory::reservations"` on `order` and replace repository imports with the facade.
6. **Write the architecture test:** create the `ApplicationModules.of(ShopApplication.class).verify()` JUnit test; run the baseline, introduce invalid dependencies, and restore.
7. **Write behavioral tests:** test reservation success/failure, invalid requests, transactions, and concurrency; add `@ApplicationModuleTest` to confirm facade wiring.
8. **Lock against regression:** run tests in CI; review every change adding public types to named interfaces or widening `allowedDependencies`.

### Self-check

- **What does a facade do that a named interface does not?** A facade defines a behavioral entry point backed by an implementation; a named interface identifies a group of public types for architectural verification.
- **Why is `ReservationResult` in the named interface alongside the facade?** Because it is the return type in the public signature that consuming modules must reference.
- **Must a named interface contain only one facade?** No. It can contain multiple contract types, though scope must be controlled to avoid over-exposing.
- **Why shouldn't `order` inject `InventoryReservationService` directly?** Because that is an implementation in `inventory.internal`; dependencies must target the exposed `InventoryReservationFacade`.
- **What does `verify()` catch, and what is still missing?** It catches invalid architectural dependencies; module, database, event, and integration tests are needed to confirm behavior.

## 12. Takeaways

A **facade** creates a business-meaningful behavioral entry point that hides internal details. A **named interface** names the part of a module's API exposed to others, which may include facades along with required DTOs and events. Placing the facade in a **`@NamedInterface`** package, keeping implementations/repositories in `internal`, and restricting consumers with **`allowedDependencies = "module::interface"`** gives the application a clear, verifiable contract. **`ApplicationModules.verify()`** protects dependency relationships in CI, while **`@ApplicationModuleTest`** and event, database, and integration tests protect real functionality.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
