# Verifying Boundaries with Valid and Invalid Examples

An application can be split into multiple packages and still lack clear module boundaries. Boundaries are only meaningful when the source code obeys rules regarding public APIs, internal packages, and dependency directions between modules. Spring Modulith turns those rules into automated checks so architectural errors are caught right during the build.

In this lesson, we use an e-commerce application with the modules `order`, `inventory`, and `customer`. The goal is to distinguish a valid dependency from cases of internal access, invalid dependency declarations, and dependency cycles between modules.

## 1. What needs to be verified

Spring Modulith identifies application modules from the package structure beneath the application's root package. Given the structure:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── Inventory.java
│   ├── spi
│   │   └── package-info.java
│   └── internal
│       └── StockRepository.java
└── customer
    ├── package-info.java
    └── Customer.java
```

`order`, `inventory`, and `customer` are three modules. Within a module, the root package is the default exposed API. Sub-packages such as `internal` belong to the internal implementation; other modules must not depend on them directly. When a module needs to intentionally expose a sub-package, it can annotate that package with `@NamedInterface`.

There are three rule groups to observe:

| Rule group | Question to answer | Violation example |
|---|---|---|
| Access control | Is the module using the public API or an internal package of another module? | `order` imports `inventory.internal.StockRepository` |
| Allowed dependencies | Has the module declared that this dependency is allowed? | `order` only allows `customer` yet uses `inventory` |
| Dependency graph | Do the modules form a cycle? | `order` depends on `inventory` and `inventory` depends back on `order` |

## 2. Creating an automated boundary check

Place an architectural test in the application's test source set:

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

`ApplicationModules.of(ShopApplication.class)` reads the module structure starting from the application class's package. The `verify()` call checks the architectural rules recognized by Spring Modulith, including module API access, declared dependencies, and dependency cycles. If violations are detected, the test fails and reports them so the development team can trace them back to the relevant packages or classes.

Include this check in the test suite run in CI. That way, a change that exposes an internal package or introduces a circular dependency is blocked before being merged into the main branch.

## 3. Valid example: depending through a public API

Suppose `order` needs to look up stock. The `inventory` module provides the `Inventory` class in its root package:

```java
package com.acme.shop.inventory;

public class Inventory {

    public boolean isAvailable(String productId, int quantity) {
        // Query inventory stock status.
        return true;
    }
}
```

The `order` module explicitly declares its dependency on `inventory` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

`OrderService` uses that public API:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.Inventory;

public class OrderService {

    private final Inventory inventory;

    public OrderService(Inventory inventory) {
        this.inventory = inventory;
    }

    public boolean canPlaceOrder(String productId, int quantity) {
        return inventory.isAvailable(productId, quantity);
    }
}
```

This dependency is valid because `order` uses the exposed root package of `inventory` and declares `inventory` in `allowedDependencies`. The dependency graph points from `order` to `inventory`:

```mermaid
flowchart LR
    order[order] --> inventory[inventory]
```

When running `ModularityTests`, Spring Modulith can confirm that this dependency path complies with the declared boundaries.

## 4. Valid example: exposing a Named Interface

Sometimes a module needs to provide a contract located in a sub-package, such as an SPI for another module to integrate with. You can expose that exact package with `@NamedInterface`.

In `inventory`, annotate the `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

Place the shared contract in this package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    boolean reserve(String productId, int quantity);
}
```

If `order` only needs to depend on this named interface, declare that exact interface name in `allowedDependencies`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.acme.shop.order;
```

Then `order` can reference `StockReservation`:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.spi.StockReservation;

public class OrderService {

    private final StockReservation reservation;

    public OrderService(StockReservation reservation) {
        this.reservation = reservation;
    }
}
```

The syntax `inventory::spi` specifies the target module and the permitted named interface. This keeps the integration API intentional while keeping other implementation packages of `inventory` internal. If a class in `order` accesses `inventory.internal`, exposing `inventory::spi` does not turn the `internal` package into an API.

## 5. Invalid example: accessing an internal package

Suppose `order` bypasses `inventory`'s API and directly imports the internal repository:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.internal.StockRepository;

public class OrderService {

    private final StockRepository repository;

    public OrderService(StockRepository repository) {
        this.repository = repository;
    }
}
```

Even though `StockRepository` is declared `public`, the `inventory.internal` package remains an implementation part of the `inventory` module. Java-level access does not equal access under Spring Modulith boundaries. `verify()` will detect that the `order` module depends on an unexposed package.

To fix this, route the interaction through an API in the root package or through a clearly designed named interface. Do not expose internal repositories as APIs just to make the test pass, because doing so turns storage details into a contract that other modules depend on.

## 6. Invalid example: dependency outside the allow-list

`allowedDependencies` can restrict which modules a module is allowed to depend on. For example, if `order` is only permitted to use `customer`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customer"
)
package com.acme.shop.order;
```

Yet the source code imports `inventory`'s API:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.Inventory;

public class OrderService {

    private final Inventory inventory;

    public OrderService(Inventory inventory) {
        this.inventory = inventory;
    }
}
```

This is an unpermitted dependency according to the `order` module's declaration. The target package may be a public API, but that is not enough: the relationship between the two modules must still be in the allowed list. Boundary verification will fail until the team picks one of two design-aligned fixes: add `inventory` to the allowed list if that relationship is intentional, or adjust the business flow so `order` does not depend directly on `inventory`.

## 7. Invalid example: dependency cycle

An understandable module graph typically has unidirectional dependencies. If `order` calls `inventory` to check stock, while `inventory` calls back into `order` to fetch order info, the two modules form a cycle:

```mermaid
flowchart LR
    order[order] <--> inventory[inventory]
```

Cycles make both modules hard to evolve independently: changing one module's contract can force changes in the other. Spring Modulith checks the dependency graph and reports cycles as architectural violations.

Re-examine business responsibilities to eliminate the reverse dependency. For instance, `order` can publish a business event after an order is created; `inventory` listens to that event to update its workflow. When using events, place event contracts appropriately and ensure the remaining dependency direction does not form a cycle. Do not switch to events merely to make tests pass; the decision must fit business consistency and timing requirements.

## 8. Reading results and resolving violations

When the test fails, inspect the violation report in this order:

1. **Source module and target module:** identify which packages create the dependency relationship.
2. **Violation type:** distinguish between internal package access, dependency outside `allowedDependencies`, or a cycle.
3. **Class or package causing the violation:** trace imports, parameter types, return types, or calls introducing the dependency.
4. **Design intent:** determine whether the relationship is genuinely needed and which module should own the contract.
5. **Fix at the boundary:** use a public API, declare a named interface, adjust the allow-list, or refactor dependency direction.
6. **Re-run verification:** run the architectural test along with related tests to confirm the change introduces no new violations.

Do not handle every failure by widening APIs or adding every module to `allowedDependencies`. An overly broad declaration might make the test pass, but it renders boundaries ineffective. Every added dependency should have a business reason and a stable contract.

## 9. Self-check exercise

For the `com.acme.shop` application, evaluate each of the following changes and predict the result of `ApplicationModules.of(ShopApplication.class).verify()`:

| Change | Expected result | Reason |
|---|---|---|
| `order` uses `inventory.Inventory` and declares `allowedDependencies = "inventory"` | Valid | Uses root package API and dependency is allowed |
| `order` uses `inventory.internal.StockRepository` | Invalid | Accesses an internal package of another module |
| `order` uses `inventory.spi.StockReservation`, package annotated with `@NamedInterface("spi")`, and declares `inventory::spi` | Valid | Uses an exposed and allowed named interface |
| `order` only allows `customer` yet uses `inventory.Inventory` | Invalid | Dependency is not in the allow-list |
| `order` depends on `inventory` and `inventory` depends back on `order` | Invalid | Module graph contains a cycle |

Try each case one by one on a separate working branch. For each invalid case, note the details Spring Modulith reports and identify the package or relationship that needs fixing. Once finished, keep `ModularityTests` in CI so future changes continue to be verified automatically.
