# The API Package Is the Default Entry Point

In Spring Modulith, the root package of an application module is where its default API is exposed. Other modules can depend on the public types in this package. Subpackages such as `internal`, `persistence`, or `web` are treated as internal implementation by default convention, even if the classes inside them are declared `public` according to Java rules.

This convention establishes an easily recognizable entry point: to use a module's capabilities, look for the API in its root package first. If a subpackage needs to be exposed separately, mark it with a named interface. As a result, the team can distinguish the contract that the module commits to providing from internal details that may change.

## 1. The Root Package Is the Module's Default API

Suppose the application has the root package `com.acme.shop`. According to the default module detection convention, each direct subpackage such as `inventory`, `order`, or `payment` is an application module.

The root package of the `inventory` module is:

~~~text
com.acme.shop.inventory
~~~

This is the module's **base package**. Spring Modulith considers types located directly in this package to be part of the module's default API, provided they have appropriate Java visibility, typically `public` types.

Example structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   ├── ReserveStockCommand.java
│   ├── ReservationResult.java
│   ├── internal
│   │   ├── InventoryManagementImpl.java
│   │   └── StockRepository.java
│   ├── persistence
│   │   └── JpaStockRepository.java
│   └── web
│       └── InventoryController.java
└── order
    └── internal
        └── PlaceOrderService.java
~~~

In this structure:

- `inventory` is a business module.
- `InventoryManagement`, `ReserveStockCommand`, and `ReservationResult` reside in the base package, forming the default API.
- `inventory.internal`, `inventory.persistence`, and `inventory.web` are internal subpackages by default.
- `order` uses the API of `inventory` through its root package.

There is no need to create an extra `api` folder inside the module just for Spring Modulith to recognize the default API. The base package itself already serves that role.

## 2. Architectural API and Java Accessibility

Java and Spring Modulith address two different layers of rules.

**Java visibility** determines whether source code can reference a type or member. A `public` class in a subpackage can be imported from another package if the class and the required members have appropriate visibility.

**Module API visibility** determines whether that type is considered part of the public contract between application modules. Under the default encapsulation convention, the root package is the API; subpackages remain internal, even when classes inside are declared `public`.

Example:

~~~java
package com.acme.shop.inventory.internal;

public class StockRepository {
    // Data access details of the inventory module.
}
~~~

At the Java level, another class can import `StockRepository`. However, if that class belongs to the `order` module, this dependency reaches into an internal package of `inventory` and violates the default architectural boundary.

Spring Modulith detects this kind of dependency when verifying the module structure. It does not alter the Java compiler and does not prevent the import statement from compiling in the first place. Therefore, you need to run architecture verification in the test suite to detect references crossing the boundary.

Another common point of confusion: a subpackage is not a "subpackage" in terms of Java visibility. `com.acme.shop.inventory` and `com.acme.shop.inventory.internal` are two distinct Java packages. Package-private members in the root package are not automatically accessible from the `internal` package, and vice versa.

## 3. Designing a Minimal API in the Base Package

Place in the base package only the types that other modules genuinely need in order to request a behavior or understand its outcome. For example, the `inventory` module exposes a stock reservation operation:

~~~java
package com.acme.shop.inventory;

public interface InventoryManagement {

    ReservationResult reserve(ReserveStockCommand command);
}
~~~

The command and result also belong to the public contract:

~~~java
package com.acme.shop.inventory;

public record ReserveStockCommand(String sku, int quantity) {
}
~~~

~~~java
package com.acme.shop.inventory;

public record ReservationResult(String reservationId, boolean accepted) {
}
~~~

The API expresses business intent: another module requests to reserve a quantity of a product and receives a result. It does not reveal whether the module uses JPA, JDBC, caching, or a specific storage mechanism.

The implementation can reside in the `internal` package:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryManagement;
import com.acme.shop.inventory.ReservationResult;
import com.acme.shop.inventory.ReserveStockCommand;
import org.springframework.stereotype.Service;

@Service
class InventoryManagementImpl implements InventoryManagement {

    private final StockRepository repository;

    InventoryManagementImpl(StockRepository repository) {
        this.repository = repository;
    }

    @Override
    public ReservationResult reserve(ReserveStockCommand command) {
        // Check stock availability and persist reservation details.
        return new ReservationResult("reservation-123", true);
    }
}
~~~

`InventoryManagementImpl` and `StockRepository` can change inside the module without forcing consuming modules to know those details. The API only needs to keep the behavior and data types that callers rely on stable.

## 4. How Do Other Modules Go Through the API Package?

The `order` module needs to reserve stock when a customer places an order. It depends on `InventoryManagement` and the contract types in the base package:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import com.acme.shop.inventory.ReservationResult;
import com.acme.shop.inventory.ReserveStockCommand;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryManagement inventory;

    PlaceOrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        ReservationResult result = inventory.reserve(
                new ReserveStockCommand(sku, quantity)
        );

        if (!result.accepted()) {
            throw new IllegalStateException("Insufficient stock to place order");
        }
    }
}
~~~

The dependency has a clear direction:

~~~text
order.internal.PlaceOrderService
              |
              | calls public API
              v
inventory.InventoryManagement
              |
              | implemented by
              v
inventory.internal.InventoryManagementImpl
              |
              v
inventory.internal.StockRepository
~~~

The `order` module knows the `InventoryManagement` contract. The Spring container can inject the corresponding implementation when the application starts, while `order`'s code does not need to import the internal implementation or repository of `inventory`.

Using an interface is a sound design choice when you want to decouple the contract from the implementation. The default API does not require every type to be a Java interface; a `public` class or record in the base package can also be part of the API. What needs to be managed is the public contract and its level of stability.

## 5. What Should and Should Not Be Placed in the API Package?

The base package is the default entry point, so every type placed here needs a clear reason to become part of the cross-module contract.

| Worth considering for exposure | Keep internal |
| --- | --- |
| Interfaces describing business operations | Services implementing use cases |
| Commands and results used in the API | Repositories and persistence adapters |
| Event types published by the module | ORM entities and internal mappings |
| Value objects exchanged across boundaries | Helpers, mappers, or validators serving only the implementation |
| Query types the module commits to supporting | Controllers or HTTP orchestration classes if not a module API |

Not every DTO needs to be public. If a type is only used within an internal workflow, place it in an appropriate subpackage. Once a type is added to the API, you must consider compatibility when adding, removing, or renaming fields and when changing return types.

In particular, avoid letting API signatures directly reference internal implementation types. For example, `InventoryManagement` should not return `JpaStockEntity` or accept `StockRepository`. Doing so makes the public contract depend on details that the module needs the freedom to change independently.

## 6. Subpackages Are Internal by Default

Spring Modulith treats subpackages of the base package as internal unless they are explicitly exposed or modeled in another way.

Example:

~~~text
com.acme.shop.inventory
├── InventoryManagement.java       // default API
├── ReservationResult.java         // default API
├── internal
│   ├── InventoryManagementImpl.java
│   └── StockRepository.java        // internal
├── persistence
│   └── JpaStockRepository.java     // internal
└── web
    └── InventoryController.java   // internal at module boundary
~~~

A controller in `inventory.web` can still be registered by Spring MVC and serve HTTP requests normally. Being used by the framework does not automatically turn the `web` package into an API for other application modules. The application's HTTP API and the module's package API are two different contracts.

Similarly, a `public` class in `inventory.persistence` does not automatically become an API. Other modules should still go through the base package or an explicitly exposed interface.

## 7. When Should a Subpackage Be Exposed with a Named Interface?

There are cases where a module needs to expose a group of types located outside the base package. For example, `inventory` provides an SPI for adapters or integration modules. In that case, use `@NamedInterface` on the subpackage's `package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
~~~

The structure now looks like this:

~~~text
com.acme.shop.inventory
├── InventoryManagement.java
├── internal
│   └── StockRepository.java
└── spi
    ├── package-info.java           // @NamedInterface("spi")
    └── StockReservationProvider.java
~~~

The `inventory` module now has two exposed API regions:

- The base package `inventory`, which is the default unnamed API.
- The named interface `inventory::spi`, which is an additional interface named `spi`.

A consuming module can declare a dependency on a specific named interface. For example, in the root package of the `order` module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.acme.shop.order;
~~~

This declaration is appropriate if `order` only needs the `spi` named interface. If `order` needs both the default API in the base package and the SPI, allow both:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "inventory::spi" }
)
package com.acme.shop.order;
~~~

Choose the allowlist based on the types the module actually uses.

A named interface exposes only the annotated subpackage. Other subpackages such as `internal` or `persistence` remain internal by default.

## 8. Named Interface vs. Nested Module

A subpackage annotated with `@NamedInterface` still belongs to the parent module. It extends the set of exposed APIs of the module, without creating an independent application module.

A nested module is a different concept: the subpackage is declared as a separate module and can have its own boundaries, API, and dependencies. Choose based on intent:

| Need | How to represent |
| --- | --- |
| Expose a group of types in a subpackage | `@NamedInterface` |
| Split a business capability into a submodule with its own boundary | Nested application module |
| Keep a subpackage as an implementation detail | Do not expose; leave internal by default |

Do not create a nested module just to let another module import an interface. When you only need to expose an additional contract, a named interface is the more appropriate mechanism.

## 9. Open Modules Are an Exception to the Default Encapsulation Convention

A module can be marked open with `@ApplicationModule(type = ApplicationModule.Type.OPEN)`. In an open module, subpackages are also included in the unnamed interface and opened for access by other modules according to the open module policy.

Example:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
~~~

This option can be useful when bringing a legacy codebase under architectural control before all subpackages can be encapsulated right away. However, an open module widens the access surface and reduces the ability to detect certain dependency issues, including the fact that open modules do not participate in dependency cycle checks like closed modules do.

For new modules, start with the default closed convention: the base package is the API, and subpackages are internal. Only open a module when there is a clear migration reason and a plan to narrow that scope later.

## 10. Verifying the API Package with ApplicationModules

You can use `ApplicationModules.verify()` to check the actual dependencies between modules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Suppose `order` calls `inventory.InventoryManagement`; that dependency goes through the default API and is accepted. If `order` imports `inventory.internal.StockRepository`, Spring Modulith detects access to an internal package and reports a verification failure.

| Dependency from `order` | Result under default structure |
| --- | --- |
| `inventory.InventoryManagement` | Valid: type resides in the base package |
| `inventory.ReserveStockCommand` | Valid: type resides in the base package |
| `inventory.internal.StockRepository` | Violation: internal subpackage |
| `inventory.persistence.JpaStockRepository` | Violation: internal subpackage |
| `inventory.spi.StockReservationProvider` | Valid only if `spi` is exposed as a named interface and the dependency is allowed |

This test turns package conventions into a condition that can run automatically in CI. It does not replace API design review: a dependency can be technically valid while still creating an overly broad or unstable contract.

## 11. How to Organize Packages So the API Is Easy to Recognize

When creating a new module, you can follow this sequence:

1. Choose a root package named after the business capability, for example `com.acme.shop.inventory`.
2. Place the interfaces, commands, results, and event types to be exposed directly in the base package.
3. Put implementation services, repositories, adapters, and helpers into subpackages such as `internal`, `persistence`, or `integration`.
4. Inspect API signatures so they do not leak internal data types.
5. Only mark a named interface when a subpackage genuinely needs to become a contract for other modules.
6. Run `ApplicationModules.verify()` to catch dependencies reaching into internal packages.

Example of a complete structure:

~~~text
com.acme.shop
├── inventory
│   ├── InventoryManagement.java
│   ├── ReserveStockCommand.java
│   ├── ReservationResult.java
│   ├── internal
│   │   ├── InventoryManagementImpl.java
│   │   └── StockRepository.java
│   ├── persistence
│   │   └── JpaStockRepository.java
│   └── spi
│       ├── package-info.java
│       └── StockReservationProvider.java
└── order
    ├── package-info.java
    └── internal
        └── PlaceOrderService.java
~~~

Here, the default API of `inventory` resides in the base package. The SPI is exposed separately via a named interface. The remaining implementation packages stay internal.

## 12. Common Misconceptions

**Assuming every `public` class belongs to the module API.** Java `public` only means the type can be referenced from other packages. Spring Modulith still treats subpackages as internal under the default convention.

**Assuming the `internal` package is a special keyword.** The name `internal` is just a clear naming convention. It is the subpackage position and module model that make it internal, not the folder name alone.

**Assuming an `api` package is required.** The base package is already the default API. You can create an `api` subpackage and mark it as a named interface if there is a specific reason, but you do not need to create it just for Spring Modulith to recognize the API.

**Assuming a subpackage can access package-private members of the parent package.** Java treats the parent package and subpackage as two separate packages. Package-private visibility does not automatically extend down the directory tree.

**Assuming a public controller is a module API.** HTTP endpoints are interfaces for external clients. Module API boundaries are organizational and dependency rules within the codebase.

**Assuming `ApplicationModules.verify()` prevents imports at compile time.** This tool verifies architecture when tests run. The Java compiler can still compile references to `public` classes in subpackages.

## 13. API Package Design Checklist

- [ ] Identify the base package of the application module.
- [ ] Place the necessary public types into the base package.
- [ ] Keep implementations, persistence, and helpers in subpackages.
- [ ] Check that API signatures do not reference internal types.
- [ ] Distinguish Java visibility from Spring Modulith API visibility.
- [ ] Use `@NamedInterface` when you need to explicitly expose a subpackage.
- [ ] Use a nested module when you need an independent submodule boundary.
- [ ] Restrict open modules and have a plan to narrow them when used for legacy code.
- [ ] Run `ApplicationModules.verify()` in the architecture test suite.

## 14. Conclusion

The root package of an application module is the default entry point in Spring Modulith. Public types located there form the API that other modules can use. Subpackages are considered internal by default, even when classes inside them are declared `public` in Java.

Keep a small and stable business contract in the base package, place implementations in subpackages, and use named interfaces when an additional group of types truly needs to be exposed. Combine that structure with `ApplicationModules.verify()` to catch dependencies reaching into internals early during development.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)
