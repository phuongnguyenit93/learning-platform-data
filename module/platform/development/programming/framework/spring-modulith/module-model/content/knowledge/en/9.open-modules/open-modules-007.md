# Risks of using open modules in new applications

Spring Modulith allows marking an application module as `OPEN` so that other modules can access even types located in internal implementation packages. This mechanism is useful when bringing a legacy codebase into a modular structure incrementally, because encapsulating every sub-package from the start may require too many changes. For a new application, using `OPEN` from the beginning typically creates an overly broad API surface and forfeits part of the value of modularization.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, the goal is to define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. Boundaries are only meaningful when the team knows which modules are allowed to use which contracts. Therefore, it is important to understand precisely how `OPEN` alters Spring Modulith's verification and accessibility modeling before choosing to use it.

## 1. What does an open module change?

By default, an application module is treated as closed (`CLOSED`). The module's base package forms the default API; sub-packages are internal implementation details unless exposed via `NamedInterface`.

For example, the `inventory` module has the structure:

```text
com.acme.shop.inventory
├── InventoryOperations.java       // Default API
├── api
│   ├── package-info.java           // Named Interface "api"
│   └── ReservationResult.java
└── internal
    ├── InventoryRepository.java
    ├── InventoryPolicy.java
    └── InventoryEntity.java
```

In the closed state, other modules can use the API in the base package and exposed named interfaces. Types in `internal` are kept for the `inventory` module's own use.

If the module is marked as open in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

Spring Modulith changes modeling and verification in two main ways:

- Access to the module's internal types from other modules is generally allowed.
- All types in the module, including types in sub-packages, are placed into the unnamed interface, except for types explicitly assigned to a dedicated named interface.

Consequently, `InventoryRepository`, `InventoryPolicy`, or `InventoryEntity` can become types that other modules reference. Consumers can depend on them even though the team originally intended them as implementation details.

## 2. First risk: internal packages become an unintended API

Suppose `InventoryRepository` is declared `public` so that Java allows code in other packages to reference it:

```java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Repository;

@Repository
public class InventoryRepository {
    // Data access details of inventory.
}
```

The `orders` module injects this repository directly:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.InventoryRepository;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryRepository inventoryRepository;

    public OrderPlacement(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }
}
```

With a closed module, a dependency on `inventory.internal` violates boundaries and can be caught by `ApplicationModules.verify()`. When `inventory` is an open module, this internal access is accepted in the architectural model.

That blurs the boundary between API and implementation. A repository, entity, mapper, or helper class written for internal use can quickly turn into an informal contract for multiple consumers. The team owning the module will struggle to tell which types can be changed safely and which are already used by external code.

## 3. Second risk: internal changes ripple across multiple modules

When consumers depend on implementations, a local refactoring can become a system-wide change.

For example, `inventory` switches from JPA to JDBC:

```text
Before:
inventory.internal.InventoryRepository
inventory.internal.InventoryEntity

After:
inventory.internal.JdbcInventoryRepository
inventory.internal.InventoryRow
```

If `orders`, `reports`, or `shipping` are referencing the old repository or entity, those modules must be modified too. Changing the storage technology of one module can therefore create significant work outside its scope of responsibility.

Similar costs appear when renaming packages, splitting services, swapping algorithms, or adjusting data models. Without a small, stable public contract, the team must check many consumers before changing a seemingly internal class.

## 4. Third risk: architecture verification loses part of its effectiveness

`ApplicationModules.verify()` is effective when modules have closed boundaries and intentionally exposed APIs. With an open module, accessing internal packages is no longer treated as a violation under that encapsulation rule. Additionally, open modules are excluded from Spring Modulith's dependency cycle detection algorithm.

This creates two blind spots:

- A module can depend on an internal repository or entity without boundary verification reporting an error.
- Dependency cycles involving an open module may go unreported by the cycle detection algorithm.

Therefore, a passing `verify()` result when open modules are present does not prove that consumers only use business APIs or that the dependency graph is completely cycle-free. The team must understand this limitation when interpreting verification results.

## 5. Fourth risk: difficulty determining ownership and change responsibility

A business module should own its rules and data while exposing the operations other modules need. When every sub-package can be referenced, consuming modules may begin to:

- Read or update data through internal repositories.
- Instantiate objects or call implementation services instead of using the business API.
- Rely on another module's entities and persistence structure.
- Reuse helpers designed only for a specific processing flow.

These dependencies obscure ownership. Consumers may accidentally bypass validation, authorization, auditing, transactions, or invariants that the owning module must uphold. `OPEN` does not create business bugs by itself, but it weakens the mechanism that prevents this kind of coupling.

## 6. Fifth risk: new structure forms around short-term convenience

In a new application, the team does not yet have legacy code requiring compatibility. If a module is marked open merely because one consumer needs an extra class, the team may skip the crucial question: is that class truly a business contract that should be exposed?

An initial convenience decision can turn into a habit. The next consumer continues importing another internal class because the module is already open. Over time, the `internal` package becomes just a name and no longer represents a defensible boundary.

As the number of consumers grows, closing the module becomes more expensive because every accumulated internal reference must be found and replaced. Refactoring cost typically scales with the number of consumers and the degree of coupling to implementation details.

## 7. Open modules are not a security mechanism or Java module openness

The name `OPEN` is easily confused with the reflection opening mechanism of the Java Platform Module System or Spring's component scanning configuration. In Spring Modulith, it is a property of the application module model used to define encapsulation level and dependency verification rules between modules.

`OPEN` does not automatically:

- Change `public`, `protected`, package-private, or `private` modifiers in Java.
- Grant database permissions or open network access.
- Create a Spring bean for a class not covered by component scanning or configuration.
- Create a deployment boundary or separate process.
- Replace authorization, security policies, or data access control.

A package-private class remains subject to Java access rules. Spring Modulith cannot make every class accessible at the language level; `OPEN` primarily relaxes the boundaries checked by the architectural model.

## 8. When can an open module make sense?

Spring Modulith primarily targets this feature at existing codebases being migrated gradually toward the recommended package structure. In a legacy system, many cross-package references may already exist, and closing all modules at once would trigger a massive refactoring effort.

In that scenario, `OPEN` can serve as a controlled transitional step:

1. Temporarily mark a legacy module as open to start modeling the application.
2. Inventory references from other modules into its sub-packages.
3. Classify which references represent genuine business needs and which merely use implementation details.
4. Create a default API or named interfaces for the contracts that must be kept.
5. Migrate consumers onto public contracts group by group.
6. Close the module again and run architecture verification.

If you must keep a module open for a period, document the reason, owner, current consumers, and exit criteria. Do not let a transitional state persist indefinitely.

## 9. A safer organization for new applications

For a new application, start with closed modules and only expose the contracts that are genuinely needed:

```text
com.acme.shop.inventory
├── InventoryOperations.java       // Default API if needed
├── api
│   ├── package-info.java           // Named Interface "api"
│   ├── ReservationResult.java
│   └── InventoryQuery.java
└── internal
    ├── InventoryOperationsImpl.java
    ├── InventoryRepository.java
    ├── InventoryEntity.java
    └── InventoryPolicy.java
```

Declare the `api` package as a named interface:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The consuming module declares the exact dependency needed:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

With this setup, `orders` can use `ReservationResult` or `InventoryQuery` through the `api` contract, but cannot directly depend on `InventoryRepository`, `InventoryEntity`, or `InventoryPolicy` in `internal`.

If the API is small and consists of only a few types, you can place them in the module's base package without creating a separate named interface. Choose the least complex structure that still clearly expresses the contract.

## 10. Process for transitioning an open module back to closed

When a module has been opened and the team wants to restore encapsulation, proceed step by step:

1. **List consumers.** Find all modules importing or referencing sub-packages of the open module.
2. **Classify used types.** Identify which types are business APIs that need exposure and which are implementation details.
3. **Design contracts.** Create facades, service contracts, DTOs, or named interfaces according to consumer needs.
4. **Move and hide implementations.** Place repositories, entities, mappers, and helpers in internal packages; avoid letting consumers use them directly.
5. **Update consumers.** Change imports and dependencies so they only use the base package or exposed named interfaces.
6. **Declare allowedDependencies.** Restrict the consuming module to the exact API it requires.
7. **Remove `type = Type.OPEN`.** Return the module to the closed state once internal references have been resolved.
8. **Run verification and tests.** Use `ApplicationModules.verify()` to detect any remaining internal accesses and re-check dependency cycles and business behavior.

Example verifying the model after closing:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Once packages are properly organized, you can omit the `@ApplicationModule` annotation if no other metadata needs to be declared, since closed is the default. If you need to keep the annotation for `allowedDependencies` or other metadata, simply remove the `type = Type.OPEN` attribute.

## 11. Decision table: OPEN or CLOSED?

| Situation | Appropriate choice | Reason |
|---|---|---|
| New application, packages designed around business capabilities | `CLOSED` | Protects a small API and keeps implementation details internal |
| Only need to expose an additional API package | `CLOSED` + `NamedInterface` | Opens only the exact contract consumers need |
| Legacy codebase with many cross-package references needing gradual migration | `OPEN` may be used temporarily | Avoids having to refactor everything in a single step |
| A module is marked open just so consumers can call a repository | Do not use `OPEN` | Expose business operations through an API instead |
| Already modularized system where many modules still must stay open | Review boundaries and packages | This is usually a sign of poor modeling |

## 12. Misconceptions to avoid

- **"Open only exposes one small extra API."** It places all types in the module into the unnamed interface, except types assigned to a dedicated named interface.
- **"Open makes architecture verification stricter."** It relaxes internal access checks and excludes the module from the dependency cycle detection algorithm.
- **"Naming a package internal is enough."** Package naming does not create a boundary if the module is declared `OPEN`.
- **"Open modules only affect compile-time."** It affects the architectural model and verification results; code can keep accumulating internal dependencies.
- **"Open modules turn package-private classes into public."** Java access modifiers remain independently enforced.
- **"New applications should open modules for flexibility."** Short-term flexibility can raise change and refactoring costs later on.

## Conclusion

`OPEN` is a tool to support migrating legacy codebases where immediate encapsulation is not feasible. It makes internal types accessible from other modules in the Spring Modulith model, places types in sub-packages into the unnamed interface, and excludes the module from the dependency cycle detection algorithm. For new applications, start with `CLOSED`, use the base package or `NamedInterface` to expose business contracts, and keep repositories, entities, and helpers in `internal`. If `OPEN` is needed during transition, set concrete closing targets and a roadmap.

## References

- [Spring Modulith — Fundamentals: Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith — ApplicationModule.Type API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
