# How Do Module Root Packages and Named Interfaces Differ?

In Spring Modulith, a module root package (also called a module base package) defines the root package of an application module and provides its default public API. A named interface is a sub-package explicitly exposed as a named API group. Both can contain contracts that other modules use, but they play different roles in the module model.

The module root package identifies the module and serves as the home for its default API. A named interface expands the API surface by intentionally exposing a sub-package, typically to split contracts into groups such as `spi`, `events`, or `reporting`. A named interface still belongs to the root module; it does not create a new application module.

## 1. What is a module root package?

Spring Modulith discovers application modules from the package structure. Suppose the main Spring Boot class resides in `com.acme.shop`. Direct sub-packages such as `order` and `inventory` are recognized as default modules:

```text
com.acme.shop                         # application base package
├── ShopApplication.java
├── order                             # module root package: order
└── inventory                         # module root package: inventory
```

For the `inventory` module, the `com.acme.shop.inventory` package is the module root package. It defines the module boundary, the default module name, and the location for the default public API.

You can place API types directly in the root package:

```java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

Other modules can depend on `StockAvailability` through `inventory`'s default API. Implementations, repositories, and helpers that only serve internal needs should be placed in a sub-package such as `inventory.internal`.

Module metadata can be declared in the root package's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
```

`@ApplicationModule` describes the module discovered at this package, such as its display name and dependency rules. The annotation is not the sole requirement for a package to become a module under default conventions.

## 2. What is a named interface?

A module may need to expose several different groups of contracts. Instead of putting every type into the root package, you can create sub-packages and mark each one with `@NamedInterface`.

For example, the `inventory` module exposes an additional SPI group:

```text
com.acme.shop.inventory                 # module root package
├── StockAvailability.java              # default API
├── spi                                 # named interface: spi
│   ├── package-info.java
│   └── StockReservation.java
└── internal                            # internal implementation
    └── StockReservationService.java
```

Mark the `spi` package in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

Place the exposed contract in that package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    void reserve(String sku, int quantity);
}
```

The `com.acme.shop.inventory.spi` package still resides inside the `inventory` module. `@NamedInterface("spi")` tells Spring Modulith that this is a named API slice for other modules to reference.

## 3. Direct comparison

| Criterion | Module root package | Named interface |
|---|---|---|
| Location | Root package of the module, e.g., `inventory` | Sub-package, e.g., `inventory.spi` |
| Role | Defines the module and provides the default API | Exposes an additional named API group |
| Declaration | Discovered by package convention; can be described with `@ApplicationModule` | Explicitly marked with `@NamedInterface` in `package-info.java` |
| Name | Module name is usually inferred from the root package | Interface name supplied by the annotation, e.g., `spi` |
| Ownership scope | Serves as the root of the module | Still belongs to the module owning the parent package |
| Dependency from other modules | References the module, e.g., `inventory` | Can reference specifically `inventory :: spi` |

Key takeaway: the root package is the module boundary and default API; a named interface is an additional named API slice exposed within that boundary.

## 4. Example: a module providing both a default API and a named interface

The `inventory` module provides stock checking in its root package:

```java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

At the same time, the module provides a stock reservation contract for integrating modules via an SPI:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    void reserve(String sku, int quantity);
}
```

The `inventory.spi` package is exposed using `@NamedInterface("spi")`. Implementations of both contracts can live in `inventory.internal`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.inventory.spi.StockReservation;
import org.springframework.stereotype.Service;

@Service
public class InventoryService implements StockAvailability, StockReservation {

    @Override
    public boolean isAvailable(String sku, int quantity) {
        // Check stock.
        return true;
    }

    @Override
    public void reserve(String sku, int quantity) {
        // Reserve stock quantity.
    }
}
```

Consuming modules only reference the interface they need. For instance, `order` can use `StockAvailability` to check stock and `StockReservation` to request a reservation. It does not need to reference `InventoryService` directly.

## 5. Declaring dependencies on the root package or a named interface

If the `order` module uses the default API of `inventory`, you can declare it in `order`'s `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

If the `order` module needs to depend on the `spi` named interface, declare it specifically:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory :: spi"
)
package com.acme.shop.order;
```

The two declarations express different levels of specificity:

- `inventory` permits depending on the default API of the `inventory` module.
- `inventory :: spi` identifies the `spi` named interface of the `inventory` module as the contract the consuming module needs to use.

`allowedDependencies` expresses the dependency policy between modules. It does not turn an internal package into a public API, nor does it replace referencing the proper exposed types.

## 6. A named interface is not a submodule

Do not confuse an exposed sub-package with a nested module. Consider this structure:

```text
com.acme.shop
└── inventory                         # inventory module
    ├── StockAvailability.java
    ├── spi                            # spi named interface
    │   ├── package-info.java
    │   └── StockReservation.java
    └── internal                       # internal package
        └── InventoryService.java
```

In the default model:

- `com.acme.shop.inventory` is the module root package and defines the `inventory` module.
- `com.acme.shop.inventory.spi` is a sub-package exposed as the `spi` named interface.
- `com.acme.shop.inventory.internal` is an internal implementation sub-package.

Both `spi` and `internal` belong to the `inventory` module. Marking `spi` with `@NamedInterface` changes whether other modules may use it under the architectural model; it does not change which module owns the package.

Java still treats the root package and sub-packages as separate packages. Java's package-private visibility does not automatically extend from a parent package to a sub-package. Spring Modulith adds architectural rules at the module level; those rules operate independently of Java's access modifiers.

## 7. When should you use each?

Use the API in the module root package when a module has a primary, relatively small set of contracts suitable for consuming modules. For example, `StockAvailability` is a core capability that other modules need to use.

Use named interfaces when a module has API groups with different purposes or different consumer groups. For example:

- `inventory.spi`: extension contracts or integration points for other modules.
- `inventory.events`: published domain event types.
- `inventory.reporting`: query contracts for reporting.

There is no need to create a named interface just to tidy up folders. A sub-package only becomes a named interface when explicitly exposed with an annotation. Packages like `internal`, `persistence`, or `web` should remain internal implementation details if the module does not intend to provide them as an API.

## 8. Verifying boundaries with ApplicationModules

You can verify the module model and dependencies using `ApplicationModules.verify()`:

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

Try the following scenarios:

1. The `order` module imports `StockAvailability` from the `inventory` module root package.
2. The `order` module imports `StockReservation` from the `inventory.spi` named interface and declares `allowedDependencies = "inventory :: spi"`.
3. The `order` module directly imports a service from `inventory.internal`.

`verify()` can detect access to internal packages or dependencies that do not match declared metadata. If the test fails, identify the source module, target module, and referenced type/package, then adjust the contract or dependency rule.

Architecture tests confirm that code structure adheres to declared boundaries. They do not replace Spring tests for verifying bean creation and injection, nor do they judge on their own whether a contract makes sense from a business perspective.

## 9. Hands-on exercise

With the `com.acme.shop` application, build an `inventory` module that has a default API and a named interface:

1. Place `StockAvailability` in `com.acme.shop.inventory`.
2. Create the `com.acme.shop.inventory.spi` package and declare `@NamedInterface("spi")` in `package-info.java`.
3. Place the `StockReservation` interface in the `spi` package.
4. Place the implementations of both interfaces in `com.acme.shop.inventory.internal`.
5. Declare that the `order` module depends only on `inventory` and inject `StockAvailability`.
6. Switch one use case to `StockReservation` and declare `allowedDependencies = "inventory :: spi"`.
7. Try importing an implementation from `inventory.internal`, then run `ApplicationModules.verify()` to observe the violation.
8. Write a short report explaining which package defines the module, which package is the default API, and which package is the named interface.

After the exercise, ask yourself: if you remove the `@NamedInterface("spi")` annotation, what changes in the exposed model? Does the `spi` package become a new module? Why does the module root package remain important even when a module already has multiple named interfaces?

## 10. Key takeaways

- A module root package (module base package) defines the application module and provides the default public API.
- `@NamedInterface` exposes a sub-package as a named API group.
- A named interface still belongs to the module root package that owns it; it does not create a new application module.
- `allowedDependencies = "inventory"` references the default API of the `inventory` module.
- `allowedDependencies = "inventory :: spi"` references the `spi` named interface of the `inventory` module.
- An internal package does not become an API just because its Java types are `public` or managed by Spring as beans.
- Use `ApplicationModules.verify()` to verify API usage and dependency rules between modules.

Understanding the difference between a module root package and a named interface helps you establish clear ownership boundaries, publish intentional contract groups, and maintain clean dependencies in a modular monolith.
