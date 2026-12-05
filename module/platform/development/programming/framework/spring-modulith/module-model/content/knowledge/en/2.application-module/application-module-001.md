# Basic Structure of an Application Module

Spring Modulith helps organize a Spring Boot application into business modules with clear boundaries. Each module owns a portion of the application's responsibilities, exposes an API that other modules are allowed to use, and keeps its implementation internal. This model allows the application to still be deployed as a unified unit (modular monolith), while keeping the codebase structure easy to understand and control as the system grows.

In `SPRING_MODULITH_MODULE_MODEL`, reading the package structure is the first step to identifying business boundaries, public APIs, and dependencies between packages. This lesson focuses on how an application module is formed from packages, which parts are considered API, which parts are internal, and how that structure is represented in source code.

## 1. What is an application module?

An application module is a functional unit inside an application. That unit typically corresponds to a business capability such as order management, inventory, payment, or customer management. A module may contain controllers, services, repositories, entities, configuration, and other components required to fulfill its responsibilities.

The key point is that module boundaries are defined by business responsibility, not by technical layer. For example, `order` and `inventory` are two modules with business meaning. `controller`, `service`, and `repository` are typically technical packages placed inside each module.

By default, Spring Modulith detects modules based on the application's package structure:

- The application's root package is usually the package containing the startup class annotated with `@SpringBootApplication`.
- Each direct sub-package of the root package is treated as an application module.
- Sub-packages located inside a module continue to belong to that module.

For example, if the startup class is in `com.example.shop`, the packages `com.example.shop.order` and `com.example.shop.inventory` are two separate modules. Deeper packages such as `com.example.shop.order.internal` still belong to the `order` module and do not automatically become top-level modules.

Spring Modulith organizes these boundaries at the package level. You do not need to split each module into a separate Maven module, Gradle module, or separate process. Modules can still run within the same Spring Boot application and be packaged and deployed together.

## 2. Viewing module structure through the package tree

Suppose a retail application has two business capabilities: inventory management and order management. The package structure can be organized as follows:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   ├── StockItem.java
│   └── internal
│       ├── InventoryManagementImpl.java
│       └── InventoryRepository.java
└── order
    ├── OrderManagement.java
    └── internal
        ├── OrderManagementImpl.java
        └── OrderRepository.java
```

In the structure above:

| Package or Class | Role |
|---|---|
| `com.example.shop` | Application root package, where the startup class is placed |
| `com.example.shop.inventory` | Root package of the `inventory` module |
| `com.example.shop.inventory.internal` | Package containing the internal implementation of `inventory` |
| `com.example.shop.order` | Root package of the `order` module |
| `com.example.shop.order.internal` | Package containing the internal implementation of `order` |

Top-level package names should express business capabilities. When they do, simply looking at the package tree lets the reader recognize which functional areas the application is divided into.

### Application root package

The root package is the starting point for Spring Modulith to discover modules. The startup class is usually placed here:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Placing the startup class in the root package allows Spring Boot to scan components in the sub-packages. At the same time, Spring Modulith can use this application class as the reference point when building the module model, for example via `ApplicationModules.of(ShopApplication.class)`.

### Module root package

A module's root package contains the types and components that form the interface the module wants to expose. In the example, `InventoryManagement` is the API for other modules to request stock checks:

```java
package com.example.shop.inventory;

public interface InventoryManagement {

    boolean hasAvailableStock(String sku, int quantity);
}
```

A module can expose multiple classes or interfaces in its root package. These types form the module's API surface. You should keep the API small, expressing precisely what other modules need, so that the internal implementation can change with minimal impact on consumers.

### Sub-package containing the implementation

The implementation can be placed in a sub-package, such as `internal`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryManagementImpl implements InventoryManagement {

    private final InventoryRepository repository;

    InventoryManagementImpl(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean hasAvailableStock(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
```

`InventoryManagementImpl` and `InventoryRepository` serve to carry out the inventory business logic. The `order` module does not need to know which repository the `inventory` module uses, how it queries data, or how it implements stock checks. The `order` module only needs to call the `InventoryManagement` API.

## 3. Public API and internal parts

An application module needs clear access boundaries. By Spring Modulith's default convention, types located directly in the module's root package are considered exposed components. Sub-packages are considered internal unless they are explicitly exposed via a named interface or the module is configured as open.

For the `inventory` module in the example:

- `com.example.shop.inventory.InventoryManagement` belongs to the public API.
- `com.example.shop.inventory.StockItem` is also in the root package and can be a public type if the API needs to use it.
- `com.example.shop.inventory.internal.InventoryManagementImpl` belongs to the internal part.
- `com.example.shop.inventory.internal.InventoryRepository` belongs to the internal part.

This distinction matters at the architectural level. Java may allow a `public` class to be imported from another package, but that does not mean the class should be used by other modules. Spring Modulith checks access according to the module model to detect dependencies reaching into internal packages.

For example, the `order` module can depend on the public API of `inventory`:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void checkStockBeforePlacingOrder(String sku, int quantity) {
        if (!inventory.hasAvailableStock(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
```

The `order` module calls through `InventoryManagement`. It does not import `InventoryManagementImpl` or `InventoryRepository`. As a result, the inventory module can change how it stores data or calculates available stock without forcing the order module to change along with it.

### Exposing a sub-package using a named interface

Sometimes a module's API needs to be divided into multiple groups. For example, the `inventory` module may have a standard API and a group of types meant for integration or extension. You can intentionally expose a sub-package using `@NamedInterface`.

Place `package-info.java` in the package to be exposed:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Types in `com.example.shop.inventory.spi` then belong to the named interface named `spi`. Other modules can depend on this exposed interface by name, instead of arbitrarily accessing every internal package of `inventory`.

Named interfaces are useful when a module has multiple consumer groups or multiple types of contracts. The interface name should reflect its intended purpose, such as `spi`, `api`, or a business-oriented name. Do not expose an internal package just to quickly work around an access error; first consider whether that type is truly a contract that needs to be shared.

### Opening the entire module

Spring Modulith also supports configuring an open module using `@ApplicationModule(type = ApplicationModule.Type.OPEN)`. When a module is opened, internal packages can be accessed more broadly according to the module type's rules. This approach suits certain special cases, but reduces API control. For typical business modules, start from the default closed structure and only expose what is genuinely needed.

## 4. Declaring module information and rules

You can place `@ApplicationModule` in `package-info.java` of the module's root package to declare metadata or restrict dependencies. For example, the `order` module specifies that the `inventory` module is an allowed dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

`allowedDependencies` helps express which modules the current module is allowed to depend on. When declaring this rule, module names must match the module package names recognized by Spring Modulith. If a module needs to use a named interface, declare the dependency using the syntax supported by your project's Spring Modulith version for that named interface.

Not every module needs `package-info.java`. If the package structure is already clear enough and no additional metadata is needed yet, the default package convention can still describe the module model. When access policies, display names, or module configuration are needed, `@ApplicationModule` is the appropriate place to declare them.

## 5. Dependencies between modules

When one module uses the API of another module, a dependency relationship is formed. For example:

```mermaid
flowchart LR
    Order["order module"] -->|InventoryManagement| Inventory["inventory module"]
```

The arrow direction indicates that the `order` module depends on the `inventory` module. In source code, this relationship appears when a class in `order` imports and uses a type exposed by `inventory`.

A good structure typically has the following characteristics:

1. **Dependencies go through the public API.** Modules use published contracts and do not access implementation classes or internal repositories of other modules.
2. **Business responsibilities stay in the right place.** Inventory management logic belongs to `inventory`; order processing logic belongs to `order`. Modules call each other through contracts when coordination is needed.
3. **Avoid circular dependencies.** If `order` depends on `inventory` and `inventory` also depends on `order`, the two modules are tightly coupled. Review business ownership, move shared contracts to the appropriate place, or consider communicating via events.
4. **Keep dependencies to the necessary minimum.** Every dependency relationship adds an extra constraint that the development team must understand and maintain.

In some business flows, having a module publish events and another module listen to them can reduce direct dependencies. For instance, after an order is created, `order` publishes an `OrderPlaced` event; other modules can react to that event. Event-based communication is a complementary design option. Whether using APIs or events, each module still needs clear responsibilities and package boundaries.

## 6. How to choose a package structure for an application

When starting to split modules, start from the business capabilities the application provides. For a retail system, the high-level structure could be:

```text
com.example.shop
├── ShopApplication.java
├── customer
├── inventory
├── order
├── payment
└── shipping
```

Then, each module can organize its own sub-packages as needed:

```text
com.example.shop.order
├── OrderManagement.java
├── OrderPlaced.java
├── web
│   └── OrderController.java
├── application
│   └── PlaceOrderService.java
├── domain
│   ├── Order.java
│   └── OrderLine.java
└── internal
    └── OrderRepository.java
```

This is an illustrative organization. You can choose different names and sub-package layouts, as long as the structure expresses responsibilities and preserves access boundaries. Packages such as `web`, `application`, `domain`, or `internal` here are all under `order`, so they still belong to the `order` module.

Avoid organizing the entire application by technical packages directly under the root package, for example:

```text
com.example.shop
├── controller
├── service
├── repository
└── entity
```

Under the default module detection convention, direct sub-packages like `controller`, `service`, `repository`, and `entity` may be recognized as separate modules. This layout also scatters a single business capability across multiple technical modules, making business boundaries hard to discern. Instead, place technical components inside their corresponding business module.

A package named `common` at the root level also requires careful thought. If every module puts shared utility or business types into it, this package can easily become a dependency magnet and make ownership unclear. Only create a shared module when there is a clear responsibility and a stable contract; if a type serves only one business capability, keep it inside the module that owns that capability.

## 7. Verifying the module model

After organizing the packages, you can use `ApplicationModules` to ask Spring Modulith to build the model and verify the architectural rules. A simple test can be written as follows:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Calling `verify()` checks the module model, including boundary violations and invalid dependencies that Spring Modulith can detect. When the test fails, read the message to identify which module is accessing an internal package, making an unallowed dependency, or forming a dependency cycle. Then, fix the contract or package structure in the module that owns the responsibility.

You can also inspect the model to observe the detected modules:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

Automated verification in code allows architectural rules to be enforced repeatedly during development and in CI. As a result, a package change or a new import can be caught early if it deviates from the designed boundaries.

## 8. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| A module must be a Maven or Gradle module | A Spring Modulith application module can simply be a group of packages within the same application. |
| A `service` package is always a module | Only direct sub-packages of the root package are recognized as modules by the default convention; technical packages should live under a business module. |
| Simply declaring a `public` class creates a module API | Java visibility and Spring Modulith's API exposure rules are two different concepts. |
| Another module can import any class as long as the application compiles | Code can compile yet still violate the architectural boundaries that Spring Modulith checks. |
| Putting all shared types into `common` always improves the design | Ownership and responsibility of shared parts must be clearly defined to avoid creating a dependency-concentrating module. |
| A named interface means opening the entire module | A named interface only exposes a named group of packages; the module can still keep other packages internal. |

## 9. Checklist for designing an application module

Before considering a package a complete module, check the following points:

- [ ] The application root package is clearly identified and the startup class is placed in the appropriate location.
- [ ] Each direct sub-package of the root package represents a business capability or responsibility.
- [ ] Module sub-packages are organized inside the exact module that owns them.
- [ ] The public API resides in the root package or in an intentionally exposed named interface.
- [ ] Implementation classes, repositories, and internal details are kept in internal packages.
- [ ] Other modules depend only on published contracts.
- [ ] Dependency relationships have clear directions and form no cycles.
- [ ] The `ApplicationModules.of(...).verify()` test is used to verify architectural rules.

## 10. Conclusion

The basic structure of an application module starts from the application root package and direct sub-packages representing business modules. Inside each module, the root package forms the API exposed by default, while sub-packages hold the internal implementation unless explicitly opened via a named interface or appropriate module configuration.

By organizing packages around business responsibilities, keeping APIs small, and controlling dependencies through Spring Modulith, a Spring Boot application can maintain unified deployment while still having architectural boundaries clear enough for long-term development and verification.
