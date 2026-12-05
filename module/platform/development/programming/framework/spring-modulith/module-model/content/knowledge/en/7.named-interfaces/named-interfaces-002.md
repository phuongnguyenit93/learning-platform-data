# `@NamedInterface` on `package-info.java`

In Spring Modulith, a module may need to expose part of its API located in a sub-package. For example, the `inventory` module has internal components for managing stock, while providing a stock reservation contract for the `order` module to use. Relying solely on package structure, this contract still resides inside the `inventory` module and is not yet marked as a named interface that other modules are allowed to depend on.

Spring Modulith provides the `@NamedInterface` annotation to declare that API surface. The standard package-level way to declare it is to place the annotation in a `package-info.java` file. This records the public boundary right in the package containing the exported data types and contracts.

After this lesson, you will be able to:

- Explain the role of named interfaces in the Spring Modulith module model.
- Place `@NamedInterface` on the right package using `package-info.java`.
- Declare that a consuming module is allowed to depend on a named interface.
- Use `ApplicationModules.verify()` to verify dependency rules.

## 1. Why is `@NamedInterface` needed?

Spring Modulith treats an application module as a bounded domain area. Modules should communicate through explicitly exposed API surfaces. In many applications, a module's API does not live solely in its root package. A module may organize its contracts into dedicated groups, such as `spi`, `events`, or `api`, while keeping the implementation in internal packages.

Suppose a sales application has the following structure:

```text
com.acme.shop
├── inventory
│   ├── internal
│   │   ├── StockRepository.java
│   │   └── DefaultStockReservation.java
│   └── spi
│       ├── StockReservation.java
│       └── ReservationResult.java
└── order
    └── OrderService.java
```

The `order` module needs to invoke the stock reservation functionality of the `inventory` module. The `StockReservation` contract and the `ReservationResult` result type are the parts that `inventory` wants to expose. The repository and concrete implementation classes remain internal to `inventory`.

`@NamedInterface` attaches a stable name to the package containing the exposed contract. In this example, the interface name is `spi`. Other modules can then declare a dependency on `inventory::spi`.

```mermaid
flowchart LR
    order["order module"] -->|"inventory::spi"| spi["Named interface spi"]
    subgraph inventory["inventory module"]
        spi
        internal["Internal packages"]
    end
```

A named interface describes a dependency boundary in the module model. It does not create an HTTP endpoint, register a network service, or alter Java access rules on its own. Types that other modules need to use must still have appropriate Java visibility, usually `public`.

## 2. Declaring a named interface in `package-info.java`

`package-info.java` is a special Java file used to declare package-level metadata and documentation. An annotation placed before the `package` statement in this file attaches metadata to the corresponding package.

Create the file at the exact path:

```text
src/main/java/com/acme/shop/inventory/spi/package-info.java
```

Contents:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

The `@NamedInterface("spi")` annotation marks the `com.acme.shop.inventory.spi` package as a named interface named `spi` of the `inventory` module.

Because package annotations must appear before the `package` statement, use the fully qualified name `org.springframework.modulith.NamedInterface` right at that position. Java `import` statements appear after the `package` statement, so you cannot use a regular import to shorten the annotation name at the top of `package-info.java`.

The contract types are exposed in that package, for example:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    ReservationResult reserve(String sku, int quantity);
}
```

```java
package com.acme.shop.inventory.spi;

public record ReservationResult(
        boolean accepted,
        String reservationId
) {}
```

The `order` module can import these types using standard Java package names. Spring Modulith reads the `@NamedInterface` metadata to understand that the `spi` package is an interface surface exposed by the `inventory` module.

### Details that must be exact when declaring

- The file must be named exactly `package-info.java` and reside in the directory corresponding to the declared package.
- The name in the `package` statement must match the actual package of the exposed types.
- The value `"spi"` is the logical name of the named interface; it is not the fully qualified Java package name.
- The annotation must be at the package level. Placing the annotation on a regular class does not replace the package-level declaration used here.
- Do not put implementation classes, repositories, or persistence details into the contract package if other modules do not need to depend on them.

If the package already has a `package-info.java` file for documentation or other annotations, add `@NamedInterface` to the existing file while preserving the package statement and valid metadata.

## 3. Declaring dependencies from the consuming module

After `inventory` exposes the `spi` named interface, the `order` module can restrict its dependency to that interface. Place the `@ApplicationModule` declaration in the `package-info.java` of the `order` module:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::spi"
)
package com.acme.shop.order;
```

The `inventory::spi` syntax has two parts:

| Part | Meaning |
|---|---|
| `inventory` | Name of the module being depended on |
| `spi` | Name of the named interface exposed by that module |

These are the module name and interface name in the Spring Modulith model, not the full package name `com.acme.shop.inventory.spi`.

A class in the `order` module can use the contract as follows:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.spi.ReservationResult;
import com.acme.shop.inventory.spi.StockReservation;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final StockReservation stockReservation;

    OrderService(StockReservation stockReservation) {
        this.stockReservation = stockReservation;
    }

    ReservationResult reserveStock(String sku, int quantity) {
        return stockReservation.reserve(sku, quantity);
    }
}
```

`OrderService` depends on the `StockReservation` contract. It does not need to know which repository the `inventory` module uses to store data or how stock reservation is implemented. This organization gives the owning module the freedom to change its internals without forcing consuming modules to change as well.

If a module needs to use multiple named interfaces or other modules, declare the corresponding values in `allowedDependencies`, for example:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "inventory::spi",
                "customer"
        }
)
package com.acme.shop.order;
```

Only add the dependencies that the business flow actually requires. This declaration makes the module's dependency intent explicit and automatically verifiable.

## 4. Verifying module boundaries

After declaring named interfaces and dependencies, use `ApplicationModules.verify()` to check the module structure. Example with JUnit:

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

`ShopApplication` is the Spring Boot application class located in the root package of the application. When the test runs, Spring Modulith analyzes packages, modules, named interfaces, and the dependencies between them. If a module accesses an unexposed package or violates declared dependency rules, the verification step reports an error for you to fix.

When an error occurs, check in order:

1. Whether the package containing the contract has a `package-info.java` with `@NamedInterface`.
2. Whether the interface name in `@NamedInterface` matches the part after `::`.
3. Whether the module name in `allowedDependencies` matches the module name recognized by Spring Modulith.
4. Whether the consuming module is importing another internal package outside the allowed named interface.
5. Whether the contract types have suitable Java visibility for other modules to use.

## 5. Common mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Annotation not recognized | File placed in the wrong directory or `package` statement mismatch | Place `package-info.java` in the right package directory and verify the package name |
| Named interface not found | Name in `allowedDependencies` differs from `@NamedInterface` value | Align the names, e.g., use `spi` in both places |
| Declaring `com.acme.shop.inventory.spi` after `::` | Confusing Java package name with module and named interface identifiers | Use the `inventory::spi` form |
| Module still accesses internal class | Consuming code imports another package inside the target module | Move the shared contract into a named interface and restrict dependencies to that contract |
| Cannot use type from another module | Java type has unsuitable visibility, such as a package-private top-level class | Make the required contract types `public` |
| Named interface contains too many details | Exposed package mixes contracts with implementations | Keep only types and operations needed by consuming modules; move implementation details to internal packages |

A common misconception is that `@NamedInterface` automatically turns every class in a module into a public API. The annotation marks a package in the Spring Modulith model; Java language access rules still apply. Similarly, marking a package does not mean every module should depend on it. Consuming modules still need to declare dependencies that fit the application's design.

## 6. Hands-on exercise

You have a `payment` module with the package `com.acme.shop.payment.contract`. The `checkout` module needs to use `PaymentProcessor` and `PaymentResult`, while the payment implementation resides in `payment.internal`.

Complete the following steps:

1. Create `package-info.java` in the `com.acme.shop.payment.contract` package and declare a named interface named `contract`.
2. Ensure `PaymentProcessor` and `PaymentResult` are public types that `checkout` needs to use.
3. Declare that the `checkout` module depends only on `payment::contract` for the payment contract.
4. Run the `ApplicationModules.of(ShopApplication.class).verify()` test.
5. Try importing a type from `payment.internal` in `checkout` and observe the verification output to understand how boundaries are enforced.

The package-level declaration in the first step looks like:

```java
@org.springframework.modulith.NamedInterface("contract")
package com.acme.shop.payment.contract;
```

And the `checkout` module declares the dependency:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payment::contract"
)
package com.acme.shop.checkout;
```

When completed, `checkout` only needs to know about the payment contract. The `payment` module can change its repository or internal implementation classes without exposing those details through the named interface.

## 7. Key takeaways

Placing `@NamedInterface` in `package-info.java` helps Spring Modulith recognize a sub-package as a named interface exposed by the owning module. Consuming modules reference this name via the `moduleName::interfaceName` syntax in `allowedDependencies`. Combining explicit declarations with `ApplicationModules.verify()`, you can keep business contracts stable, restrict dependencies to the required API, and catch early when one module accesses another module's internals.
