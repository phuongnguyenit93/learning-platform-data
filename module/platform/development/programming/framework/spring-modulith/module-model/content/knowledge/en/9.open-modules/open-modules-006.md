# How do open modules differ from well-encapsulated modules?

A well-designed application module needs to let other modules know which parts they are permitted to use. With Spring Modulith, the default model is the **closed module**: the module exposes its API via its base package and selected Named Interfaces; the remaining sub-packages are internal implementation details. An **open module** relaxes that boundary so other modules can also access types residing in sub-packages.

Open modules are useful when bringing a legacy system into Spring Modulith step by step. A codebase that already has many modules cross-depending on sub-packages may not be ready for immediate encapsulation. However, when an application is already clearly modularized, leaving a module in the open state often indicates that APIs and ownership have not been well defined.

## 1. Closed modules protect internal implementation

Under default detection, Spring Modulith treats each direct sub-package of the application package as an application module. Suppose the Spring Boot application class is in `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       ├── InventoryService.java
│       └── StockRepository.java
└── order
    └── OrderService.java
```

In this example, `inventory` is the root package of the `inventory` module. With the default closed module:

- Public types in `com.acme.shop.inventory` form the default API.
- `com.acme.shop.inventory.internal` is an internal package.
- The `order` module can reference `InventoryManagement`.
- The `order` module must not directly reference `InventoryService` or `StockRepository` in the internal package.

Example exposed API:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean hasAvailableStock(Sku sku, int quantity);
}
```

The `order` module uses that contract:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.InventoryManagement;

class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

If `order` imports `com.acme.shop.inventory.internal.StockRepository`, Java might still compile when that class is `public`. However, `ApplicationModules.verify()` detects that the module is accessing an internal package of a closed module and reports an architectural violation.

Encapsulation allows `inventory` to change its repository, stock calculation logic, or implementation structure without forcing `order` to know those details. The API becomes a stable contract between the two modules.

## 2. Open modules allow access to sub-packages as well

When a module is marked `OPEN`, Spring Modulith relaxes verification of access to internal types. Types in sub-packages are also treated as accessible from other modules. If a type has not been explicitly assigned to a Named Interface, it is placed into the module's unnamed interface.

To open the `inventory` module, create or edit `package-info.java` in the root package `com.acme.shop.inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

After this declaration, other modules can reference types in `inventory.internal` without being rejected by Spring Modulith's encapsulation rules. For example, a legacy module may currently call `StockRepository` or `InventoryService` directly; the open state helps bring the existing structure into the Modulith model before the team has time to redesign the API.

Open modules do not turn `private` or package-private classes into `public` under Java rules. They change how Spring Modulith evaluates boundaries at the architectural level. A class must still have appropriate Java visibility for code in another package to reference it.

## 3. Comparing Closed and Open

| Aspect | Closed module | Open module |
| --- | --- | --- |
| API scope | Base package and exposed Named Interfaces | Types in the base package and sub-packages are treated as accessible; types assigned to Named Interfaces retain that interface name |
| Accessing internal packages | Rejected when referenced by other modules | Allowed during architecture verification |
| Encapsulation | Keeps implementation details inside | Does not establish reliable internal boundaries between the module's packages |
| Implementation changes | Internals can change with minimal impact on consumers | Consumers can depend on implementation details, causing changes to ripple outward |
| Dependency cycle check | Participates in module cycle detection | Excluded from the cycle detection algorithm |
| Typical use case | Modules with clear APIs and ownership | Legacy modules gradually transitioning to a modular structure |

The most important difference lies in the contract the module exposes. Closed modules require consumers to use selected entry points. Open modules let consumers look deep into internal structure, making sub-packages prone to becoming implicit contracts.

## 4. How are open modules represented in the API model?

Spring Modulith builds the module model from packages and metadata. For an open module, types in sub-packages are added to the unnamed interface, except for types/packages explicitly assigned to a Named Interface.

You can visualize the structure as follows:

```text
inventory (OPEN)
├── InventoryManagement.java       -> unnamed interface
├── internal
│   ├── InventoryService.java      -> unnamed interface
│   └── StockRepository.java       -> unnamed interface
└── events
    ├── package-info.java          -> Named Interface: events
    └── StockReserved.java         -> Named Interface: events
```

`InventoryManagement`, `InventoryService`, and `StockRepository` all belong to the unnamed interface in this example. The `events` package is explicitly named and therefore still recognized as the `events` Named Interface.

This means open modules do not force you to delete Named Interfaces. However, if most sub-packages are already accessible, the benefit of separating public contracts from internals is significantly diminished.

## 5. Open does not mean abandoning all architectural rules

`OPEN` focuses on whether the module hides internal packages. It does not turn the application into a boundary-free collection and does not change Java access permissions.

Several points to distinguish:

- **Module detection still exists:** modules are still recognized by packages and Spring Modulith configuration.
- **Java visibility still applies:** package-private classes cannot be referenced from another package just because the module is open.
- **Dependencies still need design:** consuming modules can still declare `allowedDependencies` to restrict which modules they are permitted to use.
- **Cycle checking is reduced:** open modules are excluded from the dependency cycle detection algorithm. Therefore, you should not rely on cycle verification results to fully assess relationships passing through an open module.
- **Not a runtime security mechanism:** `OPEN` is not a network access, reflection, or process permission setting; it is metadata for architectural modeling and verification.

In particular, the exclusion of open modules from the cycle detection algorithm is another reason to use this state intentionally. If an open module sits between multiple dependency relationships, dependency cycles passing through it may go undetected compared to closed modules.

## 6. Why are Open modules often suited to legacy systems?

A long-standing system may have accumulated many direct accesses between packages:

```text
order ------> inventory.internal.StockRepository
shipping ---> inventory.internal.InventoryService
reporting --> inventory.internal.StockRepository
```

Consumers may already depend on many internal details inside `inventory`. If you immediately switch `inventory` to a closed module, architecture verification will detect many violations at once. The team may need a transitional period to identify consumers, gather required contracts, and replace direct references.

Marking a module open serves as a stepping stone to begin adopting Spring Modulith without having to refactor every consumer immediately. Afterwards, the team can encapsulate piece by piece:

1. List the modules accessing sub-packages of the open module.
2. Classify which references reflect genuine business needs and which are merely technical shortcuts.
3. Move the required contracts into the base package or a Named Interface.
4. Update consumers to call the exposed API or listen to published events.
5. Close the module and re-run `ApplicationModules.verify()`.

This is a step-by-step migration approach: you can start with an open module, then narrow the API as each consumer is updated.

## 7. Named Interfaces are often a better choice when only partial exposure is needed

If only one sub-package needs to be used by other modules, there is no need to open the entire module. Expose that exact package with `@NamedInterface`.

For example, if the `inventory` module wants to expose events in `inventory.events`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
```

The `shipping` module can depend specifically on the events contract:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: events"
)
package com.acme.shop.shipping;
```

When `inventory` is a closed module, `shipping` is allowed to reference types in `inventory.events` because the package is exposed, yet still cannot access `inventory.internal`. A clear exposure scope helps the team know which packages are contracts and which packages can change freely.

If you need to expose multiple sub-packages, consider whether they are genuinely public contracts or should be consolidated into a smaller API. Creating a Named Interface for every package can also make the API overly broad; each interface should have a specific purpose and consumers.

## 8. Verifying modules after encapsulation

Spring Modulith provides `ApplicationModules.verify()` to check module structure:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When `inventory` is a closed module, the test detects other modules referencing internal types in `inventory.internal`. After migrating references to `InventoryManagement` or an appropriate Named Interface, verification can succeed if no other violations remain.

If `inventory` is marked open, access to its internals is allowed during boundary checks. However, the team must remember that open modules do not participate in the cycle detection algorithm. Treat transitioning back to closed as part of the architectural completion goal, not merely an annotation change.

## 9. When should you use an Open module?

| Situation | Option to consider |
| --- | --- |
| New module with a clear API and separate internal implementation | Closed module, using base package and Named Interfaces |
| Legacy module with many consumers accessing sub-packages | Temporarily use Open during migration |
| Only need to expose an events or SPI package | Closed module and Named Interface |
| An already modularized module that still needs Open | Review package structure, ownership, and existing dependencies |
| Want full dependency cycle detection involving the module | Prefer Closed so the module participates in cycle detection |

Before opening a module, identify the concrete reasons: how many sub-packages are being accessed, how many consumers are affected, and the plan to narrow the API. Without a plan to close it again, the open state can become a long-term choice simply because refactoring keeps getting postponed.

## 10. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| An open module means every Java class automatically becomes `public`. | `OPEN` changes Spring Modulith's boundary checks; Java visibility still applies. |
| An open module has a clearer API than a closed module. | Open modules allow broad access to sub-packages, making API and implementation harder to distinguish. |
| Just opening a module eliminates all dependency violations. | Internal access rules are relaxed, but other dependencies and allowlists still need proper design. |
| Open modules are still checked for cycles like closed modules. | Open modules are excluded from the dependency cycle detection algorithm. |
| Named Interfaces are unnecessary when a module is open. | Named Interfaces can still categorize specific contracts, even though an open module makes other types accessible too. |
| Open modules are the best way to organize a modular monolith. | Spring Modulith documentation recommends treating Open primarily as a bridge for existing codebases undergoing migration. |

## 11. Key takeaways

Closed modules protect implementations by exposing only the base package and selected Named Interfaces. Open modules allow other modules to access types in sub-packages; types not assigned to a Named Interface are placed in the unnamed interface. Thus, Open helps integrate a legacy codebase gradually, yet reduces encapsulation and makes dependencies on internal details more likely.

`@ApplicationModule(type = Type.OPEN)` should be used as a transitional choice with clear justification and a plan to narrow down. For clearly organized modules, prefer closed modules, expose contracts via the base package or Named Interfaces, and verify with `ApplicationModules.verify()`. That keeps the API understandable, implementations easy to change, and the dependency graph better controlled.

## References

- [Spring Modulith Reference — Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModule.Type`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
