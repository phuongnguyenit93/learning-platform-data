# Explicit named interfaces in open modules

In Spring Modulith, open modules allow other modules broad access to the types inside them. This openness is useful when bringing a legacy application under architectural management incrementally, though it also widens the API boundary. Named interfaces help give an explicit name to a package group that should be managed as a dedicated contract, such as an SPI that other modules are permitted to use.

The two declarations solve different problems. `@ApplicationModule(type = OPEN)` determines the openness policy of the entire module. `@NamedInterface("spi")` assigns a specific package to a named interface. In an open module, types in the base package and sub-packages are placed into the unnamed interface, except for types explicitly assigned to a named interface. As a result, a team can keep a module open for compatibility with legacy code while still describing a named contract and restricting dependencies of modules consuming that contract.

## 1. Open modules and named interfaces

In the standard closed module structure, the base package is the default API. Sub-packages such as `internal`, `persistence`, or `legacy` are considered internal. Other modules should only reference the base package or sub-packages explicitly exposed via a named interface.

In legacy codebases, that convention can be hard to apply immediately because many modules already reference types located in each other's sub-packages. Spring Modulith allows marking a module as open:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
~~~

When a module is open, access to internal types from other modules is generally allowed during verification. Types in the base package and sub-packages are included in the module's unnamed interface, except for types explicitly assigned to a named interface. That lets legacy code continue functioning while the team gradually defines stable contracts.

Named interfaces give a name to an exposed group of types. For example, the `inventory.spi` package can contain interfaces that the `order` module needs to integrate with stock reservation capabilities. By annotating the package with `@NamedInterface("spi")`, the team can declare a specific dependency on `inventory::spi`.

Distinguish clearly:

- An open module describes the openness policy of the entire module.
- A named interface assigns a group of types to a named contract.
- A named interface does not turn a package into a nested application module.
- A named interface does not automatically close a module or make other packages internal.
- `allowedDependencies` on the consuming module determines which interfaces that module is allowed to depend on.

## 2. Illustrative package structure

Suppose an e-commerce application has a long-standing `inventory` module. Several sub-packages are already used by other modules. The team wants to standardize an SPI so that the `order` module can request stock reservations without depending on internal repositories or services.

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java          // @ApplicationModule(type = OPEN)
│   ├── InventoryManagement.java
│   ├── spi
│   │   ├── package-info.java      // @NamedInterface("spi")
│   │   ├── StockReservation.java
│   │   ├── ReserveStockCommand.java
│   │   └── ReservationResult.java
│   ├── internal
│   │   ├── StockRepository.java
│   │   └── StockReservationService.java
│   └── legacy
│       └── LegacyStockFacade.java
└── order
    ├── package-info.java          // allowedDependencies = "inventory::spi"
    └── internal
        └── PlaceOrderService.java
~~~

In this example, `inventory` is an application module; `inventory.spi` is a named interface named `spi`; `inventory.internal` and `inventory.legacy` still belong to the `inventory` module; and `order` is the module consuming the SPI.

Because `inventory` is an open module, types in `internal` and `legacy` still belong to the unnamed interface, unless annotated as another named interface. The `spi` package is assigned separately to the `spi` named interface and therefore no longer resides in the unnamed interface.

## 3. Marking an open module

Place the annotation on `package-info.java` in the module's base package:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
~~~

This file resides in `com.acme.shop.inventory`, not the application root package `com.acme.shop` and not `inventory.spi`.

Open module semantics have three consequences to remember:

1. Access to internal types from other modules is generally allowed during verification.
2. Types in the base package and sub-packages are placed in the unnamed interface.
3. Packages or type groups annotated with `@NamedInterface` are separated into the corresponding named interface.

If only the `OPEN` annotation is present on the base package, `InventoryManagement`, `StockRepository`, and `LegacyStockFacade` all belong to the unnamed interface and can be referenced by other modules under the open policy.

Open modules primarily support legacy codebases during migration. In a fully modularized application, having to open an entire module often indicates unclear package or API boundaries. Open modules reduce verification effectiveness: internal types are no longer protected as in closed modules, and open modules are excluded from the dependency cycle detection algorithm. Therefore, you should have a plan to narrow the open scope.

## 4. Declaring an explicit named interface

Create `package-info.java` inside the package to expose:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
~~~

The name `spi` is the logical name of the interface. Types in `com.acme.shop.inventory.spi` belong to this named interface.

For example, the stock reservation SPI can be declared as follows:

~~~java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    ReservationResult reserve(ReserveStockCommand command);
}
~~~

Types appearing in the API signature should also belong to an appropriate exposed scope. They can be placed in separate files:

~~~java
// ReserveStockCommand.java
package com.acme.shop.inventory.spi;

public record ReserveStockCommand(String sku, int quantity) {
}
~~~

~~~java
// ReservationResult.java
package com.acme.shop.inventory.spi;

public record ReservationResult(String reservationId, boolean accepted) {
}
~~~

This is the contract that the calling module needs to understand: requesting to reserve a quantity of stock and receiving a result to continue the workflow. The consuming module does not need to know whether inventory storage uses JPA, JDBC, or another mechanism.

Some common interface names:

| Name | Suitable contents |
| --- | --- |
| `spi` | Interfaces for other modules to integrate with or provide implementations for |
| `api` | Business operations exposed to consumers |
| `events` | Public event types that other modules need to reference |
| `reporting` | Query types or read models dedicated to reporting |

The name should express the purpose of the type group. Do not create a named interface for every sub-package just to add an annotation; each interface should represent a contract the team wants to manage independently.

## 5. Restricting dependencies to a named interface

Named interfaces are most valuable when consuming modules declare the exact part of the API they are permitted to depend on.

The `order` module only needs the stock reservation SPI. Declare `order`'s `package-info.java` as follows:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.acme.shop.order;
~~~

The `inventory::spi` syntax consists of the module name `inventory`, the `::` separator, and the named interface name `spi`. `@NamedInterface` sits on the providing module side; `allowedDependencies` sits on the consuming module side, on that module's base package.

Code inside `order` can reference the SPI types:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.spi.ReserveStockCommand;
import com.acme.shop.inventory.spi.StockReservation;

class PlaceOrderService {

    private final StockReservation stockReservation;

    PlaceOrderService(StockReservation stockReservation) {
        this.stockReservation = stockReservation;
    }

    void reserveFor(String sku, int quantity) {
        var command = new ReserveStockCommand(sku, quantity);
        var result = stockReservation.reserve(command);

        if (!result.accepted()) {
            throw new IllegalStateException("Cannot reserve stock for product " + sku);
        }
    }
}
~~~

When `order` declares `allowedDependencies = "inventory::spi"`, its dependency is restricted to `inventory`'s `spi` named interface. Directly importing `com.acme.shop.inventory.internal.StockRepository` does not belong to the allowed interface and will be caught by architecture verification.

If a consuming module does not declare explicit dependencies, it has no allowlist to constrain its dependencies. With an open module, the unnamed interface includes sub-packages not assigned to a named interface, so the access scope can be very broad. Therefore, new modules or modules undergoing standardization should declare specific dependencies.

## 6. Unnamed interface and named interfaces in an open module

Suppose the `inventory` module has the following packages:

| Package | Declaration | Spring Modulith interface |
| --- | --- | --- |
| `inventory` | Base package | Unnamed interface |
| `inventory.internal` | No `@NamedInterface` | Unnamed interface of open module |
| `inventory.legacy` | No `@NamedInterface` | Unnamed interface of open module |
| `inventory.spi` | `@NamedInterface("spi")` | Named interface `spi` |

In a closed module, the base package is the default API; sub-packages are not exposed automatically. In an open module, sub-packages are also placed into the unnamed interface unless explicitly assigned to a named interface.

~~~text
inventory (OPEN)
│
├── unnamed interface
│   ├── package inventory
│   ├── package inventory.internal
│   └── package inventory.legacy
│
└── named interface: spi
    └── package inventory.spi
~~~

Assigning `inventory.spi` to a named interface does not automatically close the remaining packages. It simply creates a named group that can be referenced independently in dependency declarations.

Spring Modulith supports two wildcard notations in `allowedDependencies`:

- `inventory::*` allows depending on all explicitly declared named interfaces of the `inventory` module, excluding the unnamed interface.
- `inventory::**` allows depending on the unnamed interface and all named interfaces of the `inventory` module. With open modules, the unnamed interface may contain many internal packages, so use this notation with caution.

## 7. Verifying boundaries with ApplicationModules

Add structural verification to your tests so Spring Modulith analyzes actual dependencies:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

With the example configuration, the expected results are:

| Reference from `order` | Result |
| --- | --- |
| `inventory.spi.StockReservation` | Allowed |
| `inventory.spi.ReserveStockCommand` | Allowed |
| `inventory.internal.StockRepository` | Violates allowlist restricted to `inventory::spi` |
| `inventory.legacy.LegacyStockFacade` | Violates allowlist restricted to `inventory::spi` |

If `allowedDependencies` is omitted on `order`, the open module may allow referencing types in the unnamed interface, including `internal` and `legacy`. That is why explicit dependencies should be declared on new modules or modules that have begun standardization.

`ApplicationModules.verify()` checks architectural rules based on the package model and detected dependencies. It does not replace business logic tests, behavioral testing of the SPI, or runtime access control. Java types must still have appropriate modifiers for source code to reference them.

## 8. Migrating legacy modules step by step

You can use an open module as a transitional state:

1. **Maintain compatibility:** mark the legacy module as `OPEN` and document which modules reference its sub-packages.
2. **Identify contracts:** choose the business operations other modules genuinely need; place interfaces, commands, results, or events into a dedicated API package.
3. **Annotate the interface:** add `@NamedInterface` to `package-info.java` of the contract package and choose a name reflecting its purpose, such as `spi` or `events`.
4. **Restrict consumers:** declare `allowedDependencies` to the required named interface, such as `inventory::spi`; migrate internal imports to the exposed contract.
5. **Close the module:** once consuming modules no longer access internal packages, consider removing `type = OPEN` to return to closed module rules.

Not all modules need to be migrated at once. You can keep a legacy module in the `OPEN` state while new modules are already closed and declare specific dependencies. Track progress so the open state does not become a permanent configuration.

## 9. Common design mistakes

**Annotating a named interface without restricting dependencies.** Consuming modules can still depend on the broad part of an open module if `allowedDependencies` is absent. Add an allowlist on the consuming module when the goal is to use only the SPI.

**Assuming a named interface automatically closes remaining packages.** This annotation only groups the annotated package. In an open module, other packages remain in the unnamed interface and stay open according to the module's policy.

**Placing repositories or entities in the SPI.** This couples the contract to storage details and causes persistence changes to affect consuming modules. Expose business operations along with stable data types.

**Using open modules for every new module.** This reduces boundary verification effectiveness and can mask dependency cycles. Prefer closed modules for new parts designed with clear boundaries.

**Confusing named interfaces with nested modules.** A named interface is simply an exposed group of types within a module. A nested module has its own module boundary and can have its own API, dependencies, and internal rules.

**Treating architecture checks as a security mechanism.** Spring Modulith verifies source code structure during development and build time. It does not replace Java access control, application security, or data access control.

## 10. Checklist

- [ ] Identify why the module needs to be in the OPEN state and the extent of legacy code depending on it.
- [ ] Place `@ApplicationModule(type = ApplicationModule.Type.OPEN)` on the module's base package.
- [ ] Choose a package containing stable contracts, free of implementations or persistence details.
- [ ] Annotate the contract package with `@NamedInterface("<name>")`.
- [ ] Set `allowedDependencies = "<module>::<name>"` on consuming modules if you want to restrict dependencies to that specific interface.
- [ ] Verify that consuming modules no longer import internal packages outside the allowed contract.
- [ ] Run `ApplicationModules.of(ShopApplication.class).verify()` in the architecture test suite.
- [ ] Have a plan to transition the module from OPEN to CLOSED once legacy dependencies have been addressed.

## 11. Conclusion

Explicit named interfaces in open modules help teams name a specific contract even while the module remains open to preserve compatibility with legacy code. Types annotated with `@NamedInterface` are separated from the unnamed interface; the remaining packages continue to belong to the open module's unnamed interface.

To actually restrict dependencies, combine named interfaces on the providing module with `allowedDependencies` on the consuming module, such as `inventory::spi`. Then use `ApplicationModules.verify()` to check actual references. When the migration is complete, close the module so API boundaries and internal parts are clearly protected.

## References

- [Spring Modulith — Fundamentals: Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
