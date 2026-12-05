# Closed Modules and Access Rules

In **Spring Modulith**, splitting an application into packages is not enough to protect its architecture. A `public` class in an internal package can still be imported by code in another module; the project keeps compiling and invalid dependencies gradually become a habit. **Closed modules** express a clearer commitment: other modules may only depend on **the published interface**, while internal implementation is treated as private to the module.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal is to understand the exact encapsulation scope of a closed module, design access rules, and use `ApplicationModules` to verify them—forming the foundation for `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **closed modules** from **open modules**, from Java's `public`/`private` modifiers, and from the Java Platform Module System (JPMS).
2. Identify which types belong to the public API, named interfaces, and internals of an application module.
3. Declare `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies` to specify valid dependency directions.
4. Detect unauthorized access to internal packages using `ApplicationModules.verify()`.
5. Choose controlled scenarios for using open modules and establish a roadmap to narrow them back to closed modules.
6. Distinguish architectural boundary verification from behavioral, event, database, and integration testing.

## 2. What Does a Closed Module Actually Close?

An application module is a logical architectural unit inside a Spring Boot application. Under standard module detection, Spring Modulith treats direct sub-packages under the application's root package as modules. **Closed** is the default model for an application module: code from other modules may only depend on what the module exposes through its API.

Example in an e-commerce application:

```text
com.example.shop
├── ShopApplication.java
├── ordering/                       ← application module: Ordering
│   ├── package-info.java
│   ├── OrderingOperations.java      ← API in root package
│   ├── OrderPlaced.java             ← public event
│   └── internal/
│       ├── OrderService.java        ← internal implementation
│       └── OrderRepository.java     ← internal persistence
├── inventory/                      ← application module: Inventory
│   ├── package-info.java
│   ├── api/
│   │   ├── package-info.java        ← named interface declaration
│   │   ├── InventoryOperations.java
│   │   └── ReservationRequest.java
│   └── internal/
│       ├── StockReservationService.java
│       └── StockRepository.java
└── billing/                        ← application module: Billing
    ├── package-info.java
    └── internal/
        └── OrderPlacedListener.java
```

With `inventory` as a closed module:

- `inventory.api.InventoryOperations` can be used by other modules **when** `api` is declared as a named interface and the dependency direction is allowed.
- `inventory.internal.StockRepository` is an implementation detail; having a `public` modifier **does not make it an architectural API**.
- `ordering` should not directly update inventory entities, call `StockRepository` directly, or fetch critical data by accessing `inventory`'s internal storage.

This boundary is enforced by **Spring Modulith's architectural model and tests**. It does not automatically block every import at Java compilation time: if both classes are `public` and on the classpath, Java can still compile that reference. Therefore, architectural verification must be run regularly.

### 2.1. Distinguishing Three Types of Access Boundaries

| Level | Mechanism | Example | Protection scope |
| --- | --- | --- | --- |
| **Java language** | `private`, package-private, `protected`, `public` | `StockRepository` is not declared `public` | Compiler checks access rights at type/member level |
| **Spring Modulith** | Closed module, public API, named interface, dependency rules | `ordering` fails verification when referencing `inventory.internal.StockRepository` | Verifies relationships between **application modules** |
| **JPMS (Java Platform Module System)** | `module-info.java`, `exports`, `requires` | Java module only `exports` one package | Enforced at the **Java module** level; not synonymous with Spring Modulith application modules |

The word `module` appears at all three levels, but they solve different problems. Closed modules in Spring Modulith **do not require** creating JPMS `module-info.java` files, nor do they isolate the application into separate OS processes.

## 3. The API Surface of a Closed Module

To apply access rules, you must first know **which types are exposed**. Spring Modulith distinguishes a module's root package from its sub-packages.

| Type location | Treated as closed module API by default? | Valid way to expose |
| --- | --- | --- |
| `inventory.SomePublicType` (root package) | Yes, part of the default public interface if the type is accessible outside the package | Place stable contracts in the root package |
| `inventory.api.InventoryOperations` (sub-package) | Not automatically | Annotate package `inventory.api` with `@NamedInterface` |
| `inventory.internal.StockRepository` (sub-package) | No | Do not expose; for `inventory` internal use only |
| `inventory.internal.jpa.StockEntity` (deeper sub-package) | No | Keep persistence details inside the module |

Thus, **`public` does not equate to "module public API"**. A `public` class required by Spring, a library, or proxies can still belong to the module's internals. Conversely, putting dozens of classes in the root package can unintentionally make the API surface overly broad.

### 3.1. API in the Root Package

The default API consists of validly accessible types in the module's root package, for example:

```java
// src/main/java/com/example/shop/ordering/OrderingOperations.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderingOperations {
    UUID placeOrder(PlaceOrderCommand command);
}
```

If `PlaceOrderCommand` appears in the public signature, that type must also be available through a contract that other modules are allowed to access. Avoid exposing APIs whose parameter or return types are JPA entities from `internal`: doing so makes the signature look public while forcing callers to know internal details.

### 3.2. Named Interface: Intentionally Exposing a Sub-Package

To expose inventory contracts while keeping repositories hidden, create `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

Contracts and data-transfer types live in the same package:

```java
// inventory/api/ReservationRequest.java
package com.example.shop.inventory.api;

public record ReservationRequest(String sku, int quantity) { }
```

```java
// inventory/api/InventoryOperations.java
package com.example.shop.inventory.api;

import java.util.List;
import java.util.UUID;

public interface InventoryOperations {
    UUID reserve(List<ReservationRequest> requests);
}
```

This contract states the **business intent "reserve stock"**; the ordering module does not need to know the inventory locking algorithm or database type used. In a real system, you also need to define preconditions like `quantity > 0`, error reporting for insufficient stock, the meaning of the reservation `UUID`, and handling of repeated commands.

**A named interface is a public contract**, so name it by role (`api`, `spi`, `events`, etc.) and include only the types meant to be shared. Marking an entire internal package as a named interface solely to pass architecture tests is a sign to review the design.

## 4. `allowedDependencies`: Limiting Where a Module Can Reach

Two questions must be checked **simultaneously**:

1. **Allowed surface:** is the target module's type part of its public API or a valid named interface?
2. **Allowed dependency direction:** is the source module permitted to depend on that target module/interface?

For `ordering`, we only want to use the `inventory::api` contract:

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

The notation `inventory::api` consists of **module name** `inventory` and **named interface name** `api`. It is not the Java package name `com.example.shop.inventory.api`; it is a reference in Spring Modulith's module model.

For example, in `billing/package-info.java`, we can allow the billing module to reference the API in `ordering`'s root package, such as the `OrderPlaced` event:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering"
)
package com.example.shop.billing;
```

When designing, avoid confusing `allowedDependencies` with "publishing" a type. Declaring a dependency direction **does not turn** `inventory.internal.StockRepository` into an API. The reverse is also true: `@NamedInterface("api")` **does not grant** every module permission to use it if the source module restricts `allowedDependencies`.

### 4.1. Illustrative Access Matrix

Suppose the modules use the design and declarations above:

| Reference from module | Referenced target | Expected result | Explanation |
| --- | --- | --- | --- |
| `ordering` | `inventory.api.InventoryOperations` | **Valid** | Named interface `api` is published, and `ordering` allows `inventory::api` |
| `ordering` | `inventory.internal.StockRepository` | **Violation** | Accesses an internal type of a closed module |
| `ordering` | `billing.internal.OrderPlacedListener` | **Violation** | Not an API, and wrong dependency direction |
| `billing` | `ordering.OrderPlaced` | **Valid** | Type is in the root-package API, and `billing` allows `ordering` |
| `inventory` | `inventory`'s own internal types | **Valid** | Inside an application module, its implementation parts may collaborate |

This matrix states **architectural rules** checked via Spring Modulith; for Java code to compile and the application to run, appropriate Java access modifiers, bean configurations, and libraries are also required.

### 4.2. Avoiding Cyclic Dependencies

A design can use only public APIs and still form a dependency cycle. For example, `ordering → inventory → billing → ordering` makes modules hard to test and change independently. `ApplicationModules.verify()` checks for cyclic dependencies in the module model.

```mermaid
flowchart LR
    O[ordering] -->|inventory::api| I[inventory]
    B[billing] -->|OrderPlaced| O
```

The graph above is sound as long as `inventory` does not reference `ordering` or `billing` back. **Source-code dependency direction** must also be distinguished from **runtime data flow**: `billing` can subscribe to `OrderPlaced` published by `ordering`, meaning listener code references `ordering`'s event type, while the actual event flow goes from ordering to billing.

## 5. Sealing Implementation, Exposing the Right Behavior

For example, placing an order requires reserving stock. The inventory module provides a bean implementing the public contract, while the implementation class stays in `internal`:

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.InventoryOperations;
import com.example.shop.inventory.api.ReservationRequest;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class StockReservationService implements InventoryOperations {

    @Override
    public UUID reserve(List<ReservationRequest> requests) {
        // Real implementation: check stock, lock, and record reservation.
        throw new UnsupportedOperationException("Boundary illustration, not yet implemented");
    }
}
```

The ordering module only injects the interface:

```java
// ordering/internal/OrderService.java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.api.InventoryOperations;
import com.example.shop.inventory.api.ReservationRequest;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryOperations inventory;

    public OrderService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public UUID reserveForOrder(String sku, int quantity) {
        return inventory.reserve(List.of(new ReservationRequest(sku, quantity)));
    }
}
```

This illustrates a **compilation and dependency-injection boundary**, not a complete production use case: `reserve(...)` intentionally throws an exception so it does not create the impression that an anti-oversell algorithm is already in place. In real code, `inventory` must protect its reservation invariant, handle transactions/concurrency, and define business error messages.

If `inventory` later migrates from JPA to another storage system, `ordering` only depends on `InventoryOperations` and `ReservationRequest`, so it does not need edits for internal repository or entity names.

### 5.1. Events Must Follow Access Rules Too

To let `billing` process newly placed orders, expose the event type in `ordering`'s root package:

```java
// ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal amount) { }
```

The billing module references the **public event type**, not `ordering.internal.OrderService` or `OrderRepository`:

```java
// billing/internal/OrderPlacedListener.java
package com.example.shop.billing.internal;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;

class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Initialize payment transaction according to billing policy.
    }
}
```

The listener snippet illustrates **dependency on the event type**; to actually run, the listener must be a Spring-managed bean with a real payment-handling implementation. With `@ApplicationModuleListener`, understand transaction semantics, post-commit execution, asynchrony, and error handling/replay according to the Spring Modulith version in use. Protect **idempotency** because an event can be reprocessed. Closed modules only protect code access, not event delivery behavior.

## 6. What Are Open Modules For?

Spring Modulith supports **open modules** when internal encapsulation needs to be relaxed, which is often useful for legacy applications migrating gradually toward modular design. With an open module, internal packages are not restricted by the rule that access must go solely through the **closed module** API surface in the same way. This is an **intentional relaxation**, not the default choice for greenfield design.

Declaration example in `legacy/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.legacy;
```

Comparison:

| Criterion | `CLOSED` (default) | `OPEN` |
| --- | --- | --- |
| Scope accessible by other modules | Root-package API and published named interfaces | Relaxes access restrictions to packages inside the module |
| Best suited for | New designs or modules with well-defined contracts | Transitional phase for systems with many cross-cutting dependencies |
| Main risk | Requires contract design; may surface previously hidden dependencies | Implementation details may be used by other modules and become hard to untangle |
| Long-term goal | Small contracts, independent change | Narrow access points, moving toward closed when feasible |

**Open does not mean skipping all architectural verification.** Continue running `ApplicationModules.verify()` to check rules that still apply, such as cyclic dependencies or explicitly declared dependency constraints. Exactly which rules are checked depends on configuration and library version; do not assume `OPEN` makes every relationship valid.

### 6.1. A Roadmap from Open to Closed

Suppose the `legacy` module previously let `ordering` import `legacy.internal.CustomerEntity`:

1. **List existing cross-references:** use verification output and code search to identify which modules use `CustomerEntity`, internal repositories, or internal services.
2. **Classify by intent:** `ordering` only needs to check whether a customer is eligible to place an order, not all fields and persistence details of `CustomerEntity`.
3. **Create a small contract:** for example `CustomerEligibility` and `CustomerEligibilityResult` in `legacy`'s root package or named interface.
4. **Migrate callers one by one:** have `ordering` call the new contract, remove internal type imports, and add a narrow `allowedDependencies`.
5. **Switch to closed, run `verify()`:** do this only after all callers use the proper API. Keep the test in CI so old dependencies do not creep back in.

Keeping a module open long-term can be acceptable as a carefully evaluated architectural decision, but the rationale should be documented. Do not use `OPEN` as a quick fix whenever `verify()` flags an invalid import.

## 7. Verifying with `ApplicationModules.verify()`

Create a structural test in `src/test/java/com/example/shop/ModularityTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesFollowDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The test requires Spring Modulith's architecture/testing dependencies in the build configuration. `ApplicationModules.of(...)` constructs the application module model from the application; `verify()` checks the architectural rules supported by Spring Modulith, typically including **cyclic dependencies**, **access to internals** of closed modules, and **disallowed dependencies** per `allowedDependencies`.

Try intentionally adding the following import to `ordering`:

```java
// Architecturally invalid: StockRepository belongs to inventory's internals.
import com.example.shop.inventory.internal.StockRepository;
```

Even though `StockRepository` is `public` and the Java compiler accepts the import, the architecture test must flag that cross-boundary reference. The fix is to go through `InventoryOperations` or design an appropriate API behavior **owned by the inventory module**.

Do not resolve the failure by turning all of `inventory` into `OPEN` or turning `inventory.internal` into a named interface when the business need is merely "check/reserve stock". Doing so undermines architectural protection.

### 7.1. What Does `verify()` Not Check?

A green architecture test **does not prove** the following properties:

- No over-reservation occurs when two requests run concurrently.
- Transactions updating inventory and orders roll back properly on failure.
- The `OrderPlaced` event is reliably processed and causes no duplicate side effects upon replay.
- Bean wiring, security, serialization, and external system connections behave as expected.

Those belong to unit, module, integration, database, and event tests. Architectural protection is the first quality gate layer, not the entire quality strategy.

### 7.2. Connection to `@ApplicationModuleTest`

After verifying structure, test use cases **at the module scope**. For example, a test class placed in `ordering`'s package:

```java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingModuleTests {

    @Test
    void startsWithDirectDependencies() {
        // Add tests for order placement, stock reservation, and state verification.
    }
}
```

With `DIRECT_DEPENDENCIES`, the test context includes the tested module and its direct dependency modules. `STANDALONE` mode provides tighter isolation but requires test doubles for external collaborators when needed; `ALL_DEPENDENCIES` mode is broader and can bootstrap transitive dependencies. Mode selection should reflect **the test's objective** and infrastructure startup capability. The snippet above only illustrates bootstrap configuration; an empty `@Test` does not prove correct business behavior.

For event-driven workflows, combine with event publication/consumption tests; for inventory rules, run database and concurrency tests; for external infrastructure interactions, add real integration tests. Never widen a module API merely to avoid setting up a proper test double.

### 7.3. Quality Gate in CI

A minimal pipeline should run a test suite that includes `ModularityTests` before allowing merges. Expected flow:

```text
Source code change
      ↓
Compile and test
      ↓
ApplicationModules.verify() ── dependency violation ──> CI fails
      ↓ valid
@ApplicationModuleTest + behavioral/event/database tests
      ↓ passes
Eligible to pass quality gate
```

If a change makes `ordering` import `inventory.internal.StockRepository`, CI must fail even if placing orders "works" in local development. Actual commands (`./mvnw test`, `./gradlew test`, etc.), test grouping, and merge protection rules depend on project setup; what matters is that **the architecture test actually executes**.

## 8. Common Mistakes

| Mistake | Consequence | Direction to address |
| --- | --- | --- |
| Treating any `public` class as module API | Callers depend on internal repositories/entities | Use root-package API or named interfaces |
| Putting every class in the module root package | Accidentally exposes too many types | Keep root package small; move implementations to `internal` |
| Putting `@NamedInterface` on `internal` just to pass tests | Expands contracts for the wrong reason | Create an API expressing the actual business behavior needed |
| Configuring overly broad `allowedDependencies` | Hard to control which module may call which | Allow only necessary dependency directions and named interfaces |
| Switching to `OPEN` when violations appear | Internal dependencies keep accumulating | Fix dependency direction first; use `OPEN` only with a migration plan |
| Letting another module call a JPA repository directly | Leaks storage decisions and invariants | Move the operation to the owning module and expose a command/API |
| Treating `verify()` as an integration test | Misses transaction, event, and concurrency bugs | Add appropriate behavioral test layers |

### Food for thought: does every module need a public API?

Not every module needs to provide synchronous commands. A module that only reacts to events may have no business interface for other modules to call. However, if its listener depends on an event type belonging to another module, the **source-code** dependency must still be valid. Conversely, having the publishing module avoid referencing the listener helps prevent reverse dependencies.

## 9. Exercise: Detecting and Fixing a Broken Boundary

Suppose the application has three modules `ordering`, `inventory`, and `billing`, all closed. A developer adds the following lines inside `ordering`:

```java
import com.example.shop.inventory.internal.StockEntity;
import com.example.shop.inventory.internal.StockRepository;

// Goal: deduct stock immediately inside the order placement use case.
```

Answer the following:

1. Why can this code satisfy the Java compiler yet violate a closed module?
2. Does `@NamedInterface("api")` on `inventory.api` make the two imports above valid?
3. Which behavior should be added to the `InventoryOperations` contract so `ordering` does not modify stock directly?
4. Where should `ordering`'s `allowedDependencies` point?
5. Which test suite should run to protect both **architecture** and the "never reserve over stock" invariant?

**Reference hints:**

- The two imports into `inventory.internal` bypass the closed module's API surface; `public` only addresses Java-language visibility.
- `@NamedInterface("api")` only exposes package `inventory.api`; it does not grant access to `inventory.internal`.
- `inventory` retains stock validation and recording rules, e.g., via `reserve(List<ReservationRequest>)`, along with error and concurrency handling inside that same module.
- `ordering` declares `allowedDependencies = "inventory::api"` and imports only the needed types from that interface.
- Run `ApplicationModules.verify()` to check boundaries, `@ApplicationModuleTest` for use cases, transaction/database/concurrency tests for invariants, and event/integration tests where relevant dependencies exist.

**Extended experiment:** Temporarily switch `inventory` to `OPEN` and observe the difference in boundary verification results on the exact same invalid import, then revert to `CLOSED`, replace it with a proper API, and re-run. This clearly shows how `OPEN` alters architectural policy without turning a repository dependency into a good design choice.

## 10. Checklist Before Closing a Module

- [ ] Decisions, invariants, and data owned by the module are identified.
- [ ] Root package holds only needed public contracts; implementation types live in appropriate sub-packages.
- [ ] Sub-packages meant to be published have `@NamedInterface` with clear names and sensible scope.
- [ ] No API signatures leak internal entities or repositories.
- [ ] `allowedDependencies` accurately reflects approved **directions and scope** of dependencies.
- [ ] No cyclic dependencies exist between application modules.
- [ ] `ApplicationModules.verify()` catches unauthorized imports into internals.
- [ ] `@ApplicationModuleTest` and database, event, and integration tests cover critical behavior.
- [ ] CI runs tests protecting architecture and business rules before merging.
- [ ] Any `OPEN` module has a documented rationale and dependency-management plan.

A good **closed module** is not the module with the fewest `public` files, but the module that exposes **only the contracts the business allows others to use**. Defining the API surface, restricting dependency directions, and verifying them automatically with Spring Modulith keeps the design clear even as features and contributors grow.
