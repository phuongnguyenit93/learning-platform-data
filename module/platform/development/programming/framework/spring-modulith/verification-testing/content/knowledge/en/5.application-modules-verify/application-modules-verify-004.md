# Detecting Dependencies Through Implementation Details in Spring Modulith

## 1. The Problem: One Module Knows Too Much About How Another Is Implemented

When splitting an application into **application modules**, each module should tell other modules **what capability it provides**, while how it implements that capability is an internal responsibility. For example, `inventory` may expose an operation to check stock availability, while deciding on its own whether to store data with Spring Data JPA, which entities are used, and which queries are executed.

Consider a scenario where the `ordering` module directly injects `inventory.internal.StockJpaRepository` to check stock. Java can still compile if the repository is `public` and the bean is available; even integration tests might pass. However, `ordering` is depending on an **implementation detail** of `inventory`. If `inventory` replaces JPA with an external service, changes its schema, or refactors the repository, `ordering` would have to be modified too.

**`ApplicationModules.verify()` helps detect this boundary-crossing dependency** by analyzing static references between application modules and checking whether the target type belongs to an API published by the target module.

This lesson supports the `SPRING_MODULITH_VERIFICATION_TESTING` goal: building skills in verifying architectural boundaries with `ApplicationModules`, while understanding why `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates are still needed to prevent regressions.

After this lesson, you will be able to:

- Recognize types that are typically **implementation details**: repositories, persistence entities, adapters, helpers, and internal configuration.
- Distinguish accessing a **public API** from referencing an **internal package** across module boundaries.
- Write an `ApplicationModules.verify()` test to detect invalid relationships.
- Fix violations using a **public contract**, keeping the implementation inside the owning module.
- Understand what static architecture checking detects and which kinds of leaks require additional review/testing.

## 2. Module Boundaries and How Implementation Details Are Identified

Suppose Spring Boot places the application class at `com.acme.store.StoreApplication`. With the default detection strategy, direct subpackages under `com.acme.store` are recognized as application modules:

```text
com.acme.store
├── StoreApplication.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       ├── JpaStockAvailability.java
│       ├── StockJpaRepository.java
│       └── StockRecord.java
├── ordering
│   ├── CheckoutService.java
│   └── internal
│       └── OrderJpaRepository.java
└── payment
    ├── PaymentService.java
    └── internal
        └── PaymentEntity.java
```

The three application modules in this example are `inventory`, `ordering`, and `payment`.

Under Spring Modulith's default conventions:

| Type location | Meaning for other modules |
| --- | --- |
| `inventory.StockAvailability` in the root package of `inventory` | Belongs to the **default API** that other modules may use, if dependency rules permit. |
| `inventory.internal.StockJpaRepository` | **Internal detail** of `inventory`; other modules must not depend on it arbitrarily. |
| `inventory.internal.StockRecord` | **Storage detail**; not an inter-module contract by default. |
| `inventory.internal.JpaStockAvailability` | **Implementation** of the public API; should not be a type that `ordering` directly knows about. |
| `ordering.internal.OrderJpaRepository` | Internal to `ordering`; using it from `ordering` itself does not create an inter-module dependency edge. |

The key point: Java's `public` keyword only governs **accessibility at the Java language level**. It does not automatically turn a type inside a module's subpackage into an **application module API**.

> The `internal` package name in the example helps readers recognize the intent. The core rule is based on **package boundaries and published APIs**, not solely on whether the package contains the word "internal". Module detection configuration and named interfaces can change the effective API set.

## 3. Invalid Example: Directly Accessing Another Module's Repository

In `inventory`, the repository is an internal persistence tool:

```java
// com/acme/store/inventory/internal/StockJpaRepository.java
package com.acme.store.inventory.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockJpaRepository
        extends JpaRepository<StockRecord, UUID> {
}
```

Even though this interface is `public` to satisfy Java/Spring Data usage requirements in the project, it still resides in a subpackage of `inventory`.

Suppose `ordering` uses it directly:

```java
// com/acme/store/ordering/CheckoutService.java
package com.acme.store.ordering;

import com.acme.store.inventory.internal.StockJpaRepository;
import java.util.UUID;

public class CheckoutService {

    private final StockJpaRepository stockRepository;

    public CheckoutService(StockJpaRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    public boolean knowsProduct(UUID productId) {
        return stockRepository.existsById(productId);
    }
}
```

There are two layers of coupling to distinguish:

1. **Direct type dependency:** `ordering`'s `CheckoutService` declares a field and constructor parameter of type `StockJpaRepository` from `inventory.internal`.
2. **Design dependency:** `ordering` has become aware that `inventory` uses a Spring Data repository and picks a persistence operation as business logic.

At the module graph level, an edge `ordering → inventory` is created. Pointing to an allowed target module is **not enough** to be valid: the used type must also belong to `inventory`'s **published API**.

```mermaid
flowchart LR
    O["ordering.CheckoutService"] -.->|"Invalid dependency: direct access"| R["inventory.internal.StockJpaRepository"]
    R --> DB[("inventory database")]
```

In the diagram, the dashed arrow represents the dependency through an implementation detail that needs fixing. The fact that `StockJpaRepository` is a bean that can be injected successfully does not change the architectural rule.

## 4. How Does `ApplicationModules.verify()` Detect Violations?

Spring Modulith builds an application module model from the application's structure and analyzes static dependency relationships between Java types (using an architecture analysis engine such as ArchUnit). When a type in one module references a type in another module, the tool can evaluate that relationship against declared API boundaries.

For the example above, the reasoning can be described as follows:

1. **Find the source type:** `com.acme.store.ordering.CheckoutService`.
2. **Find the target type:** `com.acme.store.inventory.internal.StockJpaRepository`.
3. **Determine owning modules:** `CheckoutService` belongs to `ordering`, and the repository belongs to `inventory`.
4. **Evaluate the target API:** the repository lies in the `inventory.internal` subpackage and does not belong to a published named interface.
5. **Evaluate architectural rules:** a reference from `ordering` into the internal part of `inventory` violates module encapsulation; `verify()` reports a violation.

```mermaid
flowchart TD
    S["Type reference from ordering"] --> T["Identify target type and package"]
    T --> M{"Target type in another module?"}
    M -->|No| A["Not an inter-module dependency"]
    M -->|Yes| P{"Target type in published API?"}
    P -->|No| F["Module boundary violation"]
    P -->|Yes| D["Continue checking allowedDependencies and cycles"]
    D --> R{"Satisfies remaining rules?"}
    R -->|Yes| OK["Relationship valid under architecture check"]
    R -->|No| F
```

The diagram is a **mental model** to help trace errors, not a claim about Spring Modulith's internal algorithmic order.

### Reference Locations to Inspect

Calling a method on a repository is not the only thing that creates a dependency. When analyzing compiled code, the following static type references can reveal boundary crossings:

| Reference form from `ordering` | Example | Why it matters |
| --- | --- | --- |
| Field or constructor parameter | `private final StockJpaRepository stock;` | The source module directly depends on the repository type. |
| Method parameter | `void checkout(StockRecord stock)` | The method contract contains a persistence type from another module. |
| Method return type | `StockRecord load(UUID id)` | The source module must know an internal type. |
| Instantiating or calling APIs on a type | `new InternalInventoryHelper()` | The code uses a concrete implementation of the target module. |
| `extends` / `implements` | `implements InternalStockPort` | Inheritance couples two modules via an internal type. |
| Annotations / generic signatures when analyzed | `List<StockRecord>` | An internal type can appear in an analyzed signature. |

**Do not infer a dependency solely from an unused `import`.** An `import` only assists with writing Java names in source code. There must be an actual type reference recognized by the analyzer. Conversely, using a fully qualified type name instead of an `import` does not bypass verification.

## 5. Writing a Module Boundary Verification Test

Add a JUnit test in `src/test/java/com/acme/store/ModuleArchitectureTests.java`:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRespectEncapsulation() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.verify();
    }
}
```

In this test:

- `ApplicationModules.of(StoreApplication.class)` determines the module model of the application.
- `verify()` checks architectural rules, including no dependency cycles between application modules, no access to internal APIs of other modules, and compliance with `allowedDependencies` if specified.
- When a relationship like `CheckoutService → StockJpaRepository` is detected, the test fails and JUnit reports the error for developers to trace.

This architecture check **typically does not require starting the Spring application context or connecting to a database**, because the target is static relationships between types and modules. If the test suite includes other `@ApplicationModuleTest` or integration tests, those may require their own context or runtime infrastructure.

> Specific error message wording, paths, and dependency formatting depend on the library version. Read the information about the source type, target type, and violated rule rather than relying on a fixed message template.

## 6. The Proper Fix: Publish a Contract, Hide the Implementation

So that `ordering` can check stock without knowing the repository, `inventory` defines a public interface in its root package:

```java
// com/acme/store/inventory/StockAvailability.java
package com.acme.store.inventory;

import java.util.UUID;

public interface StockAvailability {
    boolean isAvailable(UUID productId, int quantity);
}
```

Move the repository query responsibility into the implementation inside `inventory`:

```java
// com/acme/store/inventory/internal/JpaStockAvailability.java
package com.acme.store.inventory.internal;

import com.acme.store.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class JpaStockAvailability implements StockAvailability {

    private final StockJpaRepository stockRepository;

    JpaStockAvailability(StockJpaRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    @Override
    public boolean isAvailable(UUID productId, int quantity) {
        return stockRepository.findById(productId)
                .map(record -> record.getAvailableUnits() >= quantity)
                .orElse(false);
    }
}
```

Here, `StockRecord` is assumed to be an internal entity with a `getAvailableUnits()` method. This snippet focuses on dependency direction; stock constraints and concurrency handling must be tested separately according to business rules.

Now `ordering` uses only the contract:

```java
// com/acme/store/ordering/CheckoutService.java
package com.acme.store.ordering;

import com.acme.store.inventory.StockAvailability;
import java.util.UUID;

public class CheckoutService {

    private final StockAvailability stock;

    public CheckoutService(StockAvailability stock) {
        this.stock = stock;
    }

    public boolean canCheckout(UUID productId, int quantity) {
        return stock.isAvailable(productId, quantity);
    }
}
```

```mermaid
flowchart LR
    O["ordering.CheckoutService"] -->|"Public API"| A["inventory.StockAvailability"]
    A -->|"Internal implementation"| J["inventory.internal.JpaStockAvailability"]
    J --> R["inventory.internal.StockJpaRepository"]
    R --> DB[("Database")]
```

Now `ordering` still has a direct dependency on `inventory`, but only depends on the **module's contract**. `inventory` can replace `JpaStockAvailability` with a different adapter without forcing `ordering` to know about the change.

**Do not fix violations by moving all repositories or entities to the root package** just to make `verify()` pass. Doing so may turn the check green, but it widens the public API and weakens module boundaries.

## 7. Leaking Implementation Details Through API Signatures

There is a subtler form of coupling: the owning module defines a public interface yet **returns an internal persistence type**:

```java
// Poor API design example: com/acme/store/inventory/InventoryQueries.java
package com.acme.store.inventory;

import com.acme.store.inventory.internal.StockRecord;
import java.util.UUID;

public interface InventoryQueries {
    StockRecord findStock(UUID productId);
}
```

Even though `InventoryQueries` is in the `inventory` root package, its signature exposes `StockRecord`. If `ordering` directly declares a variable, calls members, or uses the `StockRecord` type, it can create a static reference to an internal part and be flagged by `verify()`.

**A distinction to note:** code *inside* `inventory` itself mentioning `StockRecord` in a signature does not by itself constitute an inter-module violation. Whether the check detects an invalid dependency also depends on how **another module actually references** that type and which relationships the analyzer collects. Still, such a signature is already a sign of an unstable API that needs review.

Expose minimal business data instead, such as a value object or DTO belonging to the module's API:

```java
// com/acme/store/inventory/StockSnapshot.java
package com.acme.store.inventory;

import java.util.UUID;

public record StockSnapshot(UUID productId, int availableUnits) {
}
```

```java
// com/acme/store/inventory/InventoryQueries.java
package com.acme.store.inventory;

import java.util.UUID;

public interface InventoryQueries {
    StockSnapshot findStock(UUID productId);
}
```

The new API does not force callers to know persistence entities or schemas; `inventory` maps data from `StockRecord` to `StockSnapshot` itself. Verify that this DTO does not silently carry other internal types in its fields or signatures.

### Implementation Details Are Not Only Persistence

A module can also inadvertently expose:

- Third-party client adapters, such as `inventory.internal.SupplierApiClient`.
- Internal processing components, such as `inventory.internal.StockCalculationEngine`.
- Technical configurations or factories, such as `inventory.internal.JpaInventoryConfiguration`.
- Technology-specific models, such as JPA entities, MongoDB documents, or HTTP client DTOs.

When the public API depends deeply on these types, technology changes easily spill over into consuming modules. `verify()` helps detect **cross-references to unpublished packages**; it does not automatically judge whether a type in a public package is truly a good business contract. API design quality still requires review.

## 8. Named Interfaces: Selective Exposure Instead of Opening the Whole Module

Not every type in a subpackage is an implementation detail. Some intentional groups of contracts are placed in a subpackage and published via `@NamedInterface`.

Suppose `inventory` has an `inventory.api` package containing inter-module contracts. In `inventory/api/package-info.java`:

```java
@NamedInterface("api")
package com.acme.store.inventory.api;

import org.springframework.modulith.NamedInterface;
```

Types in the marked API region can be used by other modules according to Spring Modulith's interface publication rules. If `ordering` needs to depend specifically on this part, it can restrict itself in `ordering/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory::api")
package com.acme.store.ordering;

import org.springframework.modulith.ApplicationModule;
```

The meaning of `inventory::api` is the **named interface `api` of the `inventory` application module**. The `::` delimiter separates module name and interface name; it is not Java package syntax.

Avoid two misconceptions:

1. `@NamedInterface` publishes an **intentional contract** in a package; it does not mean all subpackages such as `inventory.internal` become accessible.
2. `allowedDependencies` restricts **which modules/named interfaces may be used**; it does not turn an internal repository into a valid API just because the target module is named in the list.

If a contract genuinely needs to be public, give it a clear name, scope, and responsibility. Do not attach `@NamedInterface` to an entire repository/entity package just to bypass an architectural error.

## 9. Checking Violations with Practical Scenarios

Suppose `ordering` has:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.acme.store.ordering;

import org.springframework.modulith.ApplicationModule;
```

The `inventory` module has default API `StockAvailability`, while `StockJpaRepository` and `StockRecord` live in `inventory.internal`. Evaluate each change in `ordering`:

| Change | Classification | Assessment with `verify()` |
| --- | --- | --- |
| Inject `inventory.StockAvailability` | Uses public API of an allowed module | Valid under boundaries and dependency list, if no other violation occurs. |
| Inject `inventory.internal.StockJpaRepository` | Direct use of internal repository | Violates module encapsulation. |
| Declare parameter `inventory.internal.StockRecord` | Puts internal entity into signature | Violation because another module references an unpublished type. |
| Inject `payment.PaymentService` | Uses public API, but disallowed module | Violates `ordering`'s `allowedDependencies`. |
| Only add an unused `import` for `StockJpaRepository` without using it | No actual type reference from the `import` line | Do not conclude a dependency solely from an unused `import`. |
| `inventory.internal.JpaStockAvailability` calls `inventory.internal.StockJpaRepository` | Internal dependency within the same module | Not a boundary-crossing error **between** `ordering` and `inventory`. |

These scenarios show there are **three separate questions**:

1. Do the source class and target class belong to two different application modules?
2. If in different modules, has the target type been published via the default API or a named interface?
3. Does this relationship comply with `allowedDependencies` and avoid contributing to a dependency cycle between modules?

Do not look solely at "target module is allowed" and overlook "whether the target type is an implementation detail".

## 10. When `verify()` Fails, Fix from the Root Cause

A workflow you can apply during code review or when CI turns red:

1. **Read the error report to find the relationship:** identify the source type, target type, and crossed package boundary.
2. **Locate the static reference:** field, constructor, method signature, generic, annotation, inheritance, or specific call.
3. **Check business ownership:** is that type a contract the consuming module genuinely needs, or just an adapter/repository/entity?
4. **Redesign the interaction point:** place a business interface/DTO into the published API; keep the technical implementation in the owning module.
5. **Re-run `verify()`** to confirm architectural boundaries.
6. **Run appropriate behavioral tests** to ensure switching to the new API did not break data or transactions.

For example, changing `CheckoutService`'s constructor from `StockJpaRepository` to `StockAvailability` only fixes the **architectural dependency**. There must be tests confirming that `StockAvailability` actually returns the right stock result and that checkout logic handles out-of-stock cases properly.

Avoid fixing errors by carelessly adding `allowedDependencies`, moving implementations to the root package, or publishing an entire internal package. These workarounds can neutralize the protection of boundaries.

## 11. Combining Architecture Verification with Module, Event, and Data Tests

`ApplicationModules.verify()` detects static dependencies that the system can analyze. It does not directly verify that business logic works correctly in every environment.

| Testing layer | Which question does it check? | Tools / approach |
| --- | --- | --- |
| Module architecture | Does another module access implementation details, create cycles, or exceed dependency rules? | `ApplicationModules.of(...).verify()` |
| Module behavior | Do beans, business conditions, and interactions within module scope work properly? | `@ApplicationModuleTest` and unit tests |
| Events | Are events published and handled properly in business scenarios? | Spring Modulith event/scenario testing |
| Database | Are JPA mappings, repositories, transactions, and data constraints correct? | Integration tests with an appropriate database |
| Integration | Do HTTP clients, brokers, and external services coordinate properly? | Contract/integration tests; Testcontainers when appropriate |

Some forms of coupling do not necessarily appear as Java type relationships from a source module to a target module:

- Calling via HTTP URLs or topic names stored in configuration strings.
- Reflection to load classes by string name.
- Two modules directly querying or updating the same database table.
- Asynchronous communication via a broker sharing only a message format outside Java code.

For these forms, **resource ownership conventions, design reviews, and integration tests** are needed in addition to `verify()`.

## 12. Using `verify()` as a Quality Gate in CI

Place `ModuleArchitectureTests` in test sources and run it through the standard build tool:

```bash
# Maven project with wrapper
./mvnw test

# Or Gradle project with wrapper
./gradlew test
```

On CI, ensure this test job runs on pull requests and is configured as a **required check** before merging into a protected branch:

```mermaid
flowchart LR
    PR["Pull request"] --> CI["CI runs tests"]
    CI --> V["ModuleArchitectureTests: verify()"]
    V -->|"Fail: depends on internal"| BLOCK["Block merge"]
    V -->|"Pass"| TESTS["Module / event / DB / integration tests"]
    TESTS -->|"Pass"| READY["Eligible to merge"]
    TESTS -->|"Fail"| BLOCK
```

A new change injecting `StockJpaRepository` from `ordering` will make the architecture check fail. As a result, tight coupling to implementation details is caught right on the pull request, before spreading into the main branch.

Not needing to boot a full database to check structure makes `verify()` well-suited for fast feedback loops. However, CI only blocks **behavioral** regressions when corresponding behavioral/integration tests are also executed and required to pass.

## 13. Self-Check

**Question 1.** Why can a `public interface StockJpaRepository` still be an implementation detail?

Because `public` is Java access visibility; `StockJpaRepository` belongs to an unpublished subpackage of the `inventory` application module. Spring Modulith enforces module encapsulation independently of Java visibility.

**Question 2.** If `ordering` has `allowedDependencies = "inventory"`, may it inject `inventory.internal.StockJpaRepository`?

No. The allowed dependencies list controls **target modules**; types in unpublished internal packages remain blocked.

**Question 3.** If the `InventoryQueries` interface in the root package returns `inventory.internal.StockRecord`, will `verify()` always fail as soon as the interface is created?

That cannot be assumed outright. An internal reference *within the same module* does not by itself constitute an inter-module violation. When another module actually uses the internal type and forms a detected static dependency, a violation may be flagged. Even before an error occurs, exposing an entity in a public contract is a design smell that should be fixed.

**Question 4.** Is changing the constructor from `StockJpaRepository` to `StockAvailability` enough to prove checkout is correct in all cases?

Not yet. `verify()` only confirms architectural boundaries; unit/module tests and data/integration tests are still needed for inventory logic, transactions, and related business flows.

**Takeaway:** To detect dependencies through implementation details, trace from **source type → target type → owning package/module → published API**. `ApplicationModules.verify()` catches these boundary-violating references, while `@ApplicationModuleTest`, event testing, database testing, and integration testing verify behavior after the fix. Put both layers of verification into CI to protect the design and prevent regressions.
