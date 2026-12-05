# Opening a package without making the entire module public

A Spring Modulith application needs business modules to collaborate while preserving architectural boundaries. When the `order` module needs to invoke `inventory`'s stock reservation capability, the right solution is to **expose a dedicated contract package with `@NamedInterface`**, rather than letting `order` use every class inside `inventory`.

This lesson belongs to the **Named interfaces** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal is to practice exposing a minimal API and verifying it with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event tests, database/integration tests, and CI quality gates to detect invalid dependencies or regressions.

> In this lesson, "opening a package" means **bringing a group of types into the public API at the architectural level of an application module**. It differs from Java's `public`, `opens`/`exports` in the Java Platform Module System, public REST endpoints, or runtime security configuration.

## 1. Scenario: sharing one capability without sharing the implementation

Suppose an e-commerce application has two modules:

- **`inventory`** owns stock quantities, repositories, and reservation policies.
- **`order`** needs to request reserving a quantity of items before confirming an order.

If `order` imports `inventory.internal.StockRepository` to deduct stock directly, `order` becomes aware of the storage schema and can bypass `inventory`'s business rules. Every change to entities, transactions, or allocation algorithms risks breaking both modules.

The design goal is for `order` to see only:

1. `InventoryReservations`: the contract to request stock reservation.
2. `ReservationDecision`: the result data, shaped appropriately for external modules to read.

`StockRepository`, `StockEntity`, and `DefaultInventoryReservations` remain managed **inside `inventory`**.

```mermaid
flowchart LR
    subgraph O["order module"]
        Order["OrderPlacementService"]
    end
    subgraph I["inventory module (closed)"]
        API["reservations: InventoryReservations, ReservationDecision"]
        Impl["internal: DefaultInventoryReservations"]
        Repo["internal: StockRepository / StockEntity"]
        Impl -->|"implements"| API
        Impl --> Repo
    end
    Order -->|"inventory::reservations"| API
    Order -.->|not allowed| Impl
    Order -.->|not allowed| Repo
```

The chosen API section has its own boundary, even though the whole application compiles and runs in the same JVM.

## 2. Understanding "open" accurately in Spring Modulith

With default module layout, direct subpackages of the package containing `@SpringBootApplication` are recognized as **application modules**. Spring Modulith treats a module as **closed** by default: code inside a module's **subpackages** does not automatically become API for other modules.

Example with startup class `com.acme.store.StoreApplication`:

```text
com.acme.store
├── StoreApplication.java
├── inventory/                         ← application module: inventory
│   ├── InventoryInformation.java      ← default API if public type
│   ├── reservations/
│   │   ├── package-info.java         ← @NamedInterface("reservations")
│   │   ├── InventoryReservations.java
│   │   └── ReservationDecision.java
│   └── internal/
│       ├── StockEntity.java
│       ├── StockRepository.java
│       └── DefaultInventoryReservations.java
└── order/                             ← application module: order
    ├── package-info.java
    └── OrderPlacementService.java
```

Distinguish three kinds of "public":

| Scope | Rule | Example |
| --- | --- | --- |
| **Java visibility** | `public` lets other Java packages see the type under language and classpath rules | `public class StockRepository` can still be imported in Java |
| **Module's default API** | Public types in the root package of a closed module are considered the default API (*unnamed interface*) | `inventory.InventoryInformation` |
| **Named interface** | Annotating a package with `@NamedInterface` exposes eligible types within that package | `inventory.reservations.InventoryReservations` |

A `public` type in `inventory.internal` may pass Java compilation yet still **violate architectural boundaries** when `order` depends on it. Conversely, `@NamedInterface` does not make package-private classes `public` in Java.

The solution is to **keep `inventory` as a closed module**, adding only one official touchpoint in `inventory.reservations`.

### Why not switch the entire module to open?

Spring Modulith also provides an **open module** mode, suited for certain stages of legacy system migration when all dependencies cannot yet be tightened. That mode relaxes access to internal parts of the module, so it does not fit the goal of *allowing other modules to use only the reservation API*.

| Option | What other modules can depend on | Best suited when |
| --- | --- | --- |
| Closed module + default API | Public types in the root package, subject to consumer restrictions | The API is small and sits in the root package |
| **Closed module + named interface** | One or more intentionally exposed contract packages | You need to partition the API surface while keeping everything else internal |
| Open module | Broader internal access compared to closed modules | Incrementally migrating a legacy app with many cross-dependencies |

**Do not configure a module as open just to fix a single violating import.** What you should do is identify the business capability to share and design an appropriate named interface.

## 3. Step 1: create a small, well-named contract package

Place the contract in a dedicated package:

```text
src/main/java/com/acme/store/inventory/reservations/
```

This package does **not** contain JPA entities, repositories, service implementations, or technical helpers. It contains only the types `order` actually needs to know.

Define the result data:

```java
// ReservationDecision.java
package com.acme.store.inventory.reservations;

/**
 * Outcome of a stock reservation request.
 *
 * @param accepted true if the reservation was accepted
 * @param reasonCode result code belonging to the public contract
 */
public record ReservationDecision(
        boolean accepted,
        String reasonCode
) {}
```

Define the business contract:

```java
// InventoryReservations.java
package com.acme.store.inventory.reservations;

/** Stock reservation request API permitted for other modules. */
public interface InventoryReservations {

    /**
     * Request reserving a quantity of stock by SKU.
     *
     * @param sku valid item SKU
     * @param quantity positive quantity
     * @return standardized decision for consumers
     */
    ReservationDecision reserve(String sku, int quantity);
}
```

This example intentionally limits types appearing in the signature to `String`, `int`, and `ReservationDecision`. Consumers do not have to know `StockEntity`, repository primary-key types, or internal technical exceptions.

**Business note:** real-world reservations also involve transactions, concurrency, idempotency, out-of-stock scenarios, and compensation policies. This lesson only defines the **contract shape**; those guarantees must be explicitly documented and tested separately in a real system.

## 4. Step 2: mark the exact package with `@NamedInterface`

Create **`src/main/java/com/acme/store/inventory/reservations/package-info.java`**:

```java
/**
 * Stock reservation contract for other application modules.
 *
 * <p>Exposes only InventoryReservations and ReservationDecision.
 * Stock data, repositories, and allocation strategies belong to
 * inventory's internal implementation.
 */
@org.springframework.modulith.NamedInterface("reservations")
package com.acme.store.inventory.reservations;
```

Role of each element:

| Element | Role |
| --- | --- |
| `package com.acme.store.inventory.reservations;` | Identifies the exact Java package to expose |
| `@NamedInterface("reservations")` | Assigns a logical name to a portion of the `inventory` module's API |
| `inventory::reservations` | Full syntax other modules use when declaring `allowedDependencies` |
| JavaDoc | Explains the contract's responsibilities and boundaries to humans |

After this declaration, **eligible types within the marked package itself** belong to the `reservations` named interface. Placing the annotation on `inventory.reservations` does not mean exposing all of `inventory.internal` or any other subpackage.

If additional public types live in `inventory.reservations`, they can also become part of the exposed API. Therefore, do not put `ReservationDebugHelper`, mappers, or adapters into the package merely for file organization convenience. Keep the API package small so the set of usable types remains crystal clear.

**The annotation value is the interface name, not the full Java path.** For example, `"reservations"` is referenced as `inventory::reservations`; do not write `"com.acme.store.inventory.reservations"` in the annotation.

## 5. Step 3: keep implementations and repositories inside the module

The implementation can reside in `inventory.internal`:

```java
// DefaultInventoryReservations.java
package com.acme.store.inventory.internal;

import com.acme.store.inventory.reservations.InventoryReservations;
import com.acme.store.inventory.reservations.ReservationDecision;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryReservations implements InventoryReservations {

    @Override
    public ReservationDecision reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return new ReservationDecision(false, "INVALID_REQUEST");
        }

        // Illustrates the contract; a real system must check stock,
        // transactions, and prevent concurrent update conflicts.
        return new ReservationDecision(true, "ACCEPTED");
    }
}
```

The class is **package-private** because it is not itself an API to expose. If a framework or real configuration requires a `public` implementation, placing it inside an internal subpackage still lets architecture tests protect the module boundary.

`@Service` tells Spring this is a bean. `@NamedInterface` tells Spring Modulith which group of types is the module API. **Two separate purposes**: there is no need to place the implementation in a public package just so Spring can manage or inject the bean.

Real implementations will use `StockRepository` and `StockEntity`. Those types remain in `inventory.internal`; all persistence operations happen inside the owning module.

## 6. Step 4: restrict the consuming module to use only `inventory::reservations`

The `order` module should only have permission to depend on the reservation API exposed by `inventory`. Create `src/main/java/com/acme/store/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.acme.store.order;
```

With this configuration, the service in `order` can use the contract:

```java
// OrderPlacementService.java
package com.acme.store.order;

import com.acme.store.inventory.reservations.InventoryReservations;
import com.acme.store.inventory.reservations.ReservationDecision;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final InventoryReservations inventory;

    public OrderPlacementService(InventoryReservations inventory) {
        this.inventory = inventory;
    }

    public boolean tryReserveForOrder(String sku, int quantity) {
        ReservationDecision decision = inventory.reserve(sku, quantity);
        return decision.accepted();
    }
}
```

The name `tryReserveForOrder` reflects that calling `reserve` can mutate state. In real business flows, there must be compensation or reservation-release logic if the order fails to create; this is **behavioral** logic requiring integration tests once architectural boundaries are clear.

Comparing dependencies:

| Reference from `order` | Which part of `inventory`? | Valid when only `inventory::reservations` is permitted? |
| --- | --- | --- |
| `inventory.reservations.InventoryReservations` | Named interface `reservations` | **Yes** |
| `inventory.reservations.ReservationDecision` | Named interface `reservations` | **Yes** |
| `inventory.internal.StockRepository` | Closed module internal | **No** |
| `inventory.internal.DefaultInventoryReservations` | Internal implementation | **No** |
| `inventory.InventoryInformation` | Default API in root package | **No** with the current allowlist |
| `inventory.events.StockChanged` if in named interface `events` | Another named interface | **No** with the current allowlist |

Key point: **a type belonging to an exposed API does not mean every module can use it**. `@NamedInterface` specifies *what the providing module exposes*; `allowedDependencies` specifies *what the consuming module accepts depending on*.

If `allowedDependencies` is omitted on `order`, other APIs exposed by `inventory` may also become valid dependency targets, though internal types of a closed module are still not automatically permitted. For strict scoping, declare `inventory::reservations` explicitly.

## 7. Do not accidentally open the default API

Even after creating a named interface, **public types in the root package `inventory` remain the default API** of a closed module. This is another way developers easily widen the API surface unintentionally.

Do not do the following just so other modules can import a repository:

```text
inventory/
├── StockRepository.java  ← public, in root package: accidentally part of the default API
└── reservations/
    └── ...
```

Keep `StockRepository` in `inventory.internal`. Any type that must be `public` in the root package should be reviewed as part of the **exposed contract**, even without `@NamedInterface`.

If `order` is only permitted to depend on `inventory::reservations`, it still cannot use a root-API type like `inventory.InventoryInformation` because that type belongs to the default interface, **distinct from the `reservations` named interface**.

Dependency options to understand accurately:

| Value on consuming module | Scope to note |
| --- | --- |
| `"inventory::reservations"` | Only the `reservations` named interface |
| `"inventory"` | `inventory`'s default API, not all named interfaces |
| `"inventory::*"` | Explicitly declared named interfaces, excluding the default API |
| `"inventory::**"` | All exposed APIs of `inventory`: default API plus named interfaces |
| No `allowedDependencies` | No allowlist restriction on the consuming module; closed-module API boundaries still apply |

Do not use wildcards merely to clear an architecture test failure. If a new valid need arises, determine which named interface to add and keep the allowlist sufficiently narrow.

## 8. Verifying boundaries with `ApplicationModules.verify()`

This step turns design declarations into **automated checks**.

Suppose `StoreApplication` is the `@SpringBootApplication` class in `com.acme.store`. Write a JUnit test:

```java
// src/test/java/com/acme/store/ModulithArchitectureTest.java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void exposesOnlyAllowedModuleApis() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

The test analyzes the module model recognized by Spring Modulith from the application. Among its core rules, `verify()` detects invalid cross-module dependencies, references exceeding `allowedDependencies`, and module dependency cycles. This test **does not need to query a database or boot the entire Spring ApplicationContext** just to check structural boundaries.

### Verification scenario set

To learn how to distinguish causes, make **one change** at a time and re-run `ModulithArchitectureTest`:

| Scenario | Change | Expected result |
| --- | --- | --- |
| **A — Valid** | `order` uses only `InventoryReservations` and `ReservationDecision` | PASS if no violations exist in other modules |
| **B — Touching internal** | `order` references a public type in `inventory.internal` | FAIL: type is not exposed by `inventory` |
| **C — Using default API** | `order` references `inventory.InventoryInformation` | FAIL: `order` may only use `inventory::reservations` |
| **D — Using another interface** | `order` references `inventory::events`, if such an API exists | FAIL: outside the `allowedDependencies` list |
| **E — Removing package marker** | Temporarily remove `@NamedInterface("reservations")` while keeping usage in `order` | FAIL: subpackage is no longer an exposed API |
| **F — Back to valid** | Restore annotation and dependency permission, remove all internal imports | PASS if the entire architecture is valid |

To separate Java errors from architectural errors in scenario B, use a `public` internal type so the code compiles and **actually reference** it (in a field/constructor/method). Adding an unused `import` line alone may not create a dependency clear enough for architectural analysis to detect.

Example of a **wrong** reference:

```java
// Counterexample; do not include in production code.
package com.acme.store.order;

import com.acme.store.inventory.internal.StockRepository;

class BadOrderImplementation {

    // Illustrated only when StockRepository is a public type.
    private final StockRepository repository;

    BadOrderImplementation(StockRepository repository) {
        this.repository = repository;
    }
}
```

If `StockRepository` is package-private, a Java compilation error occurs before JUnit runs. In practice exercises, you can use a simulated `public` type inside the `internal` package to clearly observe the failure from `ApplicationModules.verify()`.

The results in the table are **verification expectations**, not a test run report from a specific application.

### Why not "fix" it by switching the module to open?

When verification reports `order -> inventory.internal.StockRepository` as invalid, making `inventory` open or moving the repository to the root package may relax the constraint, yet it also couples other modules to data structures that `inventory` must own. The proper fix is having `order` call a semantically meaningful `InventoryReservations` contract while `inventory` accesses the repository itself.

## 9. Additional behavioral testing for exposed boundaries

Separate **structural validity** from **functional correctness**:

| Test kind | What does it check? | Example |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do inter-module dependencies go through valid APIs without cycles? | `order` does not reference `inventory.internal` |
| `@ApplicationModuleTest` | Does the module bootstrap and run properly within the chosen scope? | `InventoryReservations` bean is ready when testing `inventory` |
| Database/integration tests | Is stock reservation consistent across repository/transaction updates? | Two concurrent requests do not over-reserve stock |
| Event tests | Are exposed events published and handled properly? | `StockReserved` event carries only required contract data |
| Cross-module integration tests | Does order creation call inventory properly through the contract? | `order` handles `inventory`'s `ReservationDecision` |

You can test the `inventory` module with `@ApplicationModuleTest` and inject the public contract:

```java
// src/test/java/com/acme/store/inventory/InventoryModuleTest.java
package com.acme.store.inventory;

import com.acme.store.inventory.reservations.InventoryReservations;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTest {

    @Autowired
    InventoryReservations reservations;

    @Test
    void exposesReservationsBean() {
        assertThat(reservations).isNotNull();
    }
}
```

This test illustrates module bean loading; it is **not a replacement for `verify()`**. In a real application, if the adapter uses JPA/a database, configure an appropriate test datasource; continue adding cases for out-of-stock, invalid quantities, concurrency conflicts, and rollbacks.

If a module publishes events to other modules, expose the **event type** through the default API or a dedicated named interface such as `inventory::events`, then verify publishing/receiving with event tests. Any consuming module with `allowedDependencies` must declare the exact event interface it needs rather than taking all of `inventory` as a dependency.

## 10. Integrating verification into CI to lock boundaries

Put `ModulithArchitectureTest` in the project's test suite and run it with related tests on every pull request. For example:

```bash
./gradlew test
```

With Maven:

```bash
mvn test
```

When configured in a pipeline, a boundary violation causes the JUnit test to fail and the **quality gate must block merging the change**. The project should run both architecture tests and module, event, database, and integration tests matching the change scope.

During code review, pay close attention to:

1. Were any public types added to `inventory.reservations` that external modules do not truly need?
2. Were any new public types placed in `inventory`'s root package, accidentally becoming default API?
3. Does any API return `StockEntity`, internal exceptions, or generics containing persistence types?
4. Did any consuming module widen `allowedDependencies` or use wildcards just to make a test pass?
5. Was a reverse reference `inventory -> order` added that creates a dependency cycle?
6. Do behavioral tests protect the truly exposed contract, especially transactions and failure paths?

`@NamedInterface` itself does not prevent reflection or dynamic dependencies built from class names in strings; `verify()` primarily inspects static structure. Interactions not visible in source/bytecode should be covered through review and appropriate integration tests.

## 11. Common design mistakes

**1. "Once it's `public`, the package is open."** Incorrect. Java modifiers permit language-level access; Spring Modulith closed modules also require types to belong to an exposed API and satisfy consuming module restrictions.

**2. "Just put `@NamedInterface` on the `internal` package—it's faster."** That reverses the goal: the `internal` package name signals implementation details, whereas the annotation turns that package into a contract usable by other modules. It is better to design a dedicated `reservations` package.

**3. "`@NamedInterface` automatically exposes the module's entire package tree."** Do not assume that. Identify the exact package containing types to share, mark each API intended for exposure, and verify the module model; other technical subpackages remain internal unless configured accordingly.

**4. "Put the implementation in the named interface package so Spring finds the bean."** Spring component scanning and exposing module APIs are two separate concerns. Keep implementations in `internal` and inject via the exposed interface.

**5. "`inventory::reservations` also lets you use `inventory`'s root API."** No. That grants permission only to the named interface specified. The root API is a separate exposed surface and must be allowed explicitly if the consuming module restricts dependencies with `allowedDependencies`.

**6. "Using `inventory::**` is safer because tests stop failing."** Wildcards broaden dependency permissions across multiple exposed APIs, diminishing the value of narrow contracts. Add only the specific new named interface when a valid need arises.

**7. "A passing `verify()` test means reservations will never exceed stock."** No. Architecture tests verify the dependency model; concurrency, data integrity, and transaction logic must be verified in behavioral and integration tests.

## 12. Self-verification exercise

### Prompt

The `order` module needs to reserve stock through the `inventory` module. You must allow strictly the `InventoryReservations.reserve(...)` capability while protecting `StockRepository`, `StockEntity`, and adapters.

### Steps

1. **Design the contract:** create `inventory.reservations.InventoryReservations` and `ReservationDecision` following the example. Clearly document accepted/rejected outcomes and returned data scope.
2. **Expose one package:** add `inventory/reservations/package-info.java` with `@NamedInterface("reservations")` and JavaDoc explaining the API's purpose.
3. **Keep the rest closed:** place repositories, entities, and implementations in `inventory.internal`; keep `inventory` in closed mode.
4. **Restrict the consumer:** in `order/package-info.java`, set `allowedDependencies = "inventory::reservations"`; create a service calling `InventoryReservations` via constructor injection.
5. **Build the architectural quality gate:** create a JUnit test with `ApplicationModules.of(StoreApplication.class).verify()` and run the baseline.
6. **Create controlled violations:** reference a simulated public type in `inventory.internal` from `order`; observe the architecture failure, then remove the invalid code.
7. **Test API expansion:** try having `order` use a public type in `inventory`'s root package or another named interface; explain why the current configuration rejects it.
8. **Restore and test behavior:** re-run `verify()`, `@ApplicationModuleTest`, and appropriate database/integration tests for stock reservation. Ensure CI fails when a mandatory test fails.

### Guiding answers

- **Why is `InventoryReservations` valid?** Because it sits in a package exposed by `inventory`, and `order` explicitly permits `inventory::reservations`.
- **Why is `StockRepository` rejected?** Because it resides in the internal part of a closed module; Java's `public` does not substitute for architectural API declarations.
- **Why can a default API type of `inventory` still be rejected?** Because `order` only allows the `reservations` named interface, not the root API.
- **How should you handle `order` needing more data?** Add a semantically clear operation or DTO to the exposed contract (or create a dedicated named interface if responsibilities differ), then update tests and `allowedDependencies` accordingly.
- **How do `verify()` and `@ApplicationModuleTest` differ?** `verify()` checks dependency structure; `@ApplicationModuleTest` verifies module bootstrapping and behavior within test scope.

## 13. Takeaways

To **open a package without making the entire module public**, keep the application module in **closed** mode, create a small contract package, expose strictly that package with **`@NamedInterface`**, and restrict consuming modules with **`allowedDependencies = "module::interface"`**. Implementation and persistence types remain in internal subpackages. Combine **`ApplicationModules.verify()`** in CI with module, event, database, and integration tests both to protect boundaries and verify behavior.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
