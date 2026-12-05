# Dependency via API Package vs. Named Interface

In Spring Modulith, a module can expose contracts for other modules to use via its module base package or via a named interface. Both approaches create an API at the architectural level, but they differ in how the exposed API surface is grouped and scoped.

The module base package is the default public API. A named interface allows explicitly exposing an additional specific sub-package with a clear name. When combined with `@ApplicationModule(allowedDependencies = ...)`, you can declare which modules a consuming module is allowed to depend on, or even a specific named interface of a target module.

## 1. The module's default API package

Suppose an e-commerce application has two modules `order` and `inventory`:

```text
com.acme.shop
├── order
│   └── internal
│       └── OrderPlacementService.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockAvailabilityService.java
```

By default convention, `com.acme.shop.inventory` is the module base package and the default public API of the `inventory` module. Sub-packages such as `inventory.internal` belong to the same module but are treated as internal implementation.

Place the contract needed by other modules in the module base package:

```java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

The `inventory` module implements the contract in an internal package:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {

    @Override
    public boolean isAvailable(String sku, int quantity) {
        // Query inventory data and check quantity.
        return true;
    }
}
```

The `order` module can inject and use the contract:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockAvailability stockAvailability;

    public OrderPlacementService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public void placeOrder(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock in inventory");
        }
        // Continue creating the order.
    }
}
```

The `order` module only knows `StockAvailability`. It does not need to know which repository, database, or external service the implementation uses to check stock.

## 2. Declaring a dependency on an API package

If the `order` module is allowed to use the `inventory` module's API, you can declare `allowedDependencies` in `order`'s `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

This declaration states that the `order` module is allowed to depend on the `inventory` module. The consuming module should still reference types exposed in the module base package. `allowedDependencies` controls which target module may be depended upon; it does not turn internal packages into APIs.

With this approach, the default exposed API sits directly in `com.acme.shop.inventory`. This organization is suitable when a module has a small, unified API surface and does not need to be split into multiple separate contract groups.

## 3. Named interface exposes a sub-package

When a module has multiple distinct contract groups, you can place them in sub-packages and expose each group with `@NamedInterface`.

For example, the `inventory` module has an SPI contract group for modules that need to reserve stock:

```text
com.acme.shop.inventory
├── StockAvailability.java       # API in module base package
├── spi
│   ├── package-info.java        # named interface: spi
│   └── StockReservation.java
└── internal
    └── StockReservationService.java
```

Annotate the `spi` package in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

Place the contract in the exposed package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    void reserve(String sku, int quantity);
}
```

The implementation continues to reside in the internal package of the `inventory` module:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.spi.StockReservation;
import org.springframework.stereotype.Service;

@Service
public class StockReservationService implements StockReservation {

    @Override
    public void reserve(String sku, int quantity) {
        // Record stock reservation in inventory.
    }
}
```

The `spi` named interface exposes `com.acme.shop.inventory.spi` as a named API part of the `inventory` module. This package still belongs to the `inventory` module; it does not become an independent application module.

## 4. Restricting dependencies by named interface

The `order` module can declare a dependency solely on the `spi` named interface of the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory :: spi"
)
package com.acme.shop.order;
```

The syntax `inventory :: spi` consists of the target module name and the name of the exposed named interface. When using this declaration, the architectural intent is more specific: `order` requires the SPI contract of `inventory`.

The consuming module references the interface through the exposed package:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.spi.StockReservation;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockReservation stockReservation;

    public OrderPlacementService(StockReservation stockReservation) {
        this.stockReservation = stockReservation;
    }

    public void placeOrder(String sku, int quantity) {
        stockReservation.reserve(sku, quantity);
        // Continue processing the order.
    }
}
```

Declaring by named interface clearly expresses which API group the consuming module needs. It helps readers of module metadata understand the scope of contracts in use and helps Spring Modulith verify dependencies against the exact exposed boundaries.

## 5. Comparing API package and named interface

| Criterion | API in module base package | Named interface |
|---|---|---|
| Type location | Module root package, e.g. `inventory` | Annotated sub-package, e.g. `inventory.spi` |
| How exposed | Public by default per module convention | Explicitly declared with `@NamedInterface` |
| How dependency is declared | `allowedDependencies = "inventory"` | `allowedDependencies = "inventory :: spi"` |
| Purpose | Primary, unified API surface of the module | Distinct contract group or named integration point |
| Module boundary | Type belongs to `inventory` module | Still belongs to `inventory` module |

The diagram below shows two ways the `order` module can use contracts provided by `inventory`:

```mermaid
flowchart TD
    subgraph Inventory["inventory module"]
        Base["Module base package<br/>StockAvailability"]
        Named["Named interface spi<br/>StockReservation"]
        Impl["internal package<br/>Service / Repository"]
        Impl --> Base
        Impl --> Named
    end
    subgraph Order["order module"]
        Consumer["OrderPlacementService"]
    end
    Consumer -->|"Default API"| Base
    Consumer -->|"Named interface"| Named
```

Choose the API package when a module only needs to expose one main group of contracts. Choose a named interface when you need to split the API into named groups and want to declare dependencies on that exact group.

## 6. A named interface is not a new module

A common design mistake is treating an exposed package as a separate module. For example, `com.acme.shop.inventory.spi` still belongs to the `inventory` module because it is a sub-package of the module base package `com.acme.shop.inventory`.

Distinguish these three levels:

- **Application base package:** starting point for module discovery, e.g. `com.acme.shop`.
- **Module base package:** package directly beneath the application base package, e.g. `com.acme.shop.inventory`.
- **Named interface package:** exposed sub-package inside a module, e.g. `com.acme.shop.inventory.spi`.

`@NamedInterface` adds a named API port to the module. It does not create a new module, does not change business ownership, and does not create a separate Spring application context.

## 7. Accessing internal packages is still a violation

Classes in sub-packages can be `public` in Java and Spring can still create beans for them. However, that does not make them part of the public API under the Spring Modulith model.

For example, if the `order` module directly imports `StockReservationService` from `inventory.internal`, that dependency enters an internal package. Spring might still find the bean when component scanning aligns, but architectural verification can report a module boundary violation.

Keep dependencies pointing to exposed interfaces:

```java
// Depend on the public contract.
import com.acme.shop.inventory.spi.StockReservation;

// Do not reference internal implementation from another module.
// import com.acme.shop.inventory.internal.StockReservationService;
```

If a module needs a new contract, decide whether it should be a long-term API. Then place the contract in the module base package or create an appropriate named interface, and update dependency rules accordingly.

## 8. Verifying dependency rules

Spring Modulith provides `ApplicationModules.verify()` to check the module model and dependency rules:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Try both cases:

1. `order` depends on `StockAvailability` in the module base package and declares `allowedDependencies = "inventory"`.
2. `order` depends on `StockReservation` in the `spi` named interface and declares `allowedDependencies = "inventory :: spi"`.

Then try importing an implementation from `inventory.internal` or accessing an unpermitted named interface. When the test fails, inspect the source module, target module, and accessed package/type to determine which part of the contract needs adjustment.

`verify()` checks architectural structure and dependencies. It does not replace the Spring tests needed to confirm that beans are registered, injected, and executed properly in the application context.

## 9. How to choose between the two exposure forms

- Use the **default API package** when a module has a small, stable set of contracts that do not need to be split into multiple public groups.
- Use a **named interface** when a module provides multiple distinct contract groups, such as `spi`, `events`, or `reporting`, and consuming modules only need a specific group.
- Keep implementations, repositories, internal entities, and helpers in implementation packages; do not expose them just to make an existing dependency work.
- Name the named interface after the contract's role, not after the implementation class name.
- Use `allowedDependencies` to express the consuming module's dependency policy and run `verify()` in architectural tests.

## 10. Hands-on exercise

Build two modules `order` and `inventory` for the `com.acme.shop` application.

1. Create the `StockAvailability` interface in the `inventory` module base package.
2. Create the `StockAvailabilityService` implementation in `inventory.internal`.
3. Declare `allowedDependencies = "inventory"` for the `order` module and inject `StockAvailability`.
4. Create the `inventory.spi` package, annotate it with `@NamedInterface("spi")`, and place the `StockReservation` interface inside it.
5. Switch the `order` module to depend on `inventory :: spi` and inject `StockReservation`.
6. Try importing `StockReservationService` from `inventory.internal`; run `verify()` and observe the violation.
7. Compare the two dependency declarations and explain how a named interface restricts the contracts used.

After the exercise, answer for yourself: when is an API in the module base package sufficient, when should a named interface be created, and why does a named interface still belong to the parent module?

## 11. Key Takeaways

- The module base package is the module's default public API by Spring Modulith convention.
- `@NamedInterface` exposes a sub-package as a named API group.
- `allowedDependencies = "inventory"` declares an allowed dependency on the `inventory` module.
- `allowedDependencies = "inventory :: spi"` expresses a dependency on the `spi` named interface of the `inventory` module.
- A named interface does not create a new application module; it still belongs to the module owning the parent package.
- Internal packages remain implementation details even though Java types may be declared `public` or managed as Spring beans.
- Use `ApplicationModules.verify()` to verify API usage and dependency rules.

By choosing properly between an API package and a named interface, each module can expose just enough contracts, clearly express integration intent, and keep modular monolith dependencies within verifiable boundaries.
