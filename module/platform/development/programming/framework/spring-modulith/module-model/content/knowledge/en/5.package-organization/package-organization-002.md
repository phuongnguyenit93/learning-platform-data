# Modules Reside in Direct Sub-packages by Default Convention

Spring Modulith uses the package structure to identify application modules. Under the default convention, each direct sub-package of the application base package is a module. Deeper nested packages continue to belong to the corresponding module and do not automatically become independent modules.

This rule directly affects how source code is organized. If you want business modules such as `order`, `inventory`, and `customer`, place them directly under the application's root package. Packages like `internal`, `persistence`, or `web` should live inside the module they serve.

## 1. Identifying the application base package

The application base package is the root package that Spring Modulith uses to discover modules. When building the model with `ApplicationModules.of(ShopApplication.class)`, the package containing `ShopApplication` is used as the starting point.

For example, the main application class resides in `com.acme.shop`:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, `com.acme.shop` is the application base package. Direct sub-packages such as `com.acme.shop.order` and `com.acme.shop.inventory` are module candidates under the default convention.

Place the main application class in the common root package of the modules. If you place this class in a sub-package such as `com.acme.shop.bootstrap`, discovery starts from that package; sibling packages such as `com.acme.shop.order` fall outside the scope of this root package.

## 2. Direct sub-packages form modules

Suppose the sales application has the following structure:

```text
com.acme.shop                       # application base package
├── ShopApplication.java
├── order                           # order module
│   ├── OrderManagement.java
│   ├── Order.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderValidator.java
├── inventory                       # inventory module
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── customer                        # customer module
    ├── CustomerManagement.java
    └── internal
        └── CustomerRepository.java
```

With the application base package `com.acme.shop`, Spring Modulith identifies the default modules as follows:

| Direct sub-package | Module name | Module base package |
|---|---|---|
| `order` | `order` | `com.acme.shop.order` |
| `inventory` | `inventory` | `com.acme.shop.inventory` |
| `customer` | `customer` | `com.acme.shop.customer` |

The default module name is derived from the direct sub-package. For example, `com.acme.shop.order` creates the `order` module. The root package `com.acme.shop` serves as the discovery point; it is not one of the three direct sub-packages above.

The rule to remember is that **the package level immediately below the application base package determines the default module boundaries**. Once a package is recognized as a module, its sub-packages are grouped into that module.

## 3. Nested packages still belong to the nearest module

In the example structure, `com.acme.shop.order.internal` is not a fourth module. It is a sub-package of the `order` module. Similarly, `com.acme.shop.inventory.internal` belongs to the `inventory` module.

```text
com.acme.shop
└── order                           # order module
    ├── OrderManagement.java        # type in module base package
    ├── internal                    # sub-package of order
    │   ├── OrderRepository.java
    │   └── OrderValidator.java
    ├── persistence                 # sub-package of order
    │   └── JpaOrderRepository.java
    └── web                         # sub-package of order
        └── OrderController.java
```

The `internal`, `persistence`, and `web` packages are all within the scope of the `order` module. They can separate implementation parts by technical responsibility without changing the number of default modules.

This avoids creating modules solely to split a large module into smaller packages. You can organize code by layer inside the module while the business boundary remains at `order`.

## 4. Comparing business-oriented structure vs. layered structure

For a modular monolith, organizing by business capability generally expresses module boundaries more clearly.

**Business-oriented structure:**

```text
com.acme.shop
├── order
│   ├── OrderManagement.java
│   ├── web
│   └── persistence
├── inventory
│   ├── InventoryManagement.java
│   └── persistence
└── customer
    ├── CustomerManagement.java
    └── persistence
```

Spring Modulith identifies `order`, `inventory`, and `customer` as three modules. Each module owns the web, business, and data persistence classes serving its respective capability.

**Layered structure directly under the root package:**

```text
com.acme.shop
├── controller
├── service
└── repository
```

Under the default convention, the second structure creates modules named `controller`, `service`, and `repository`. These modules reflect technical layers of the application rather than business boundaries. Classes for orders, inventory, and customers may become mixed together in the same module, making business dependency control difficult.

Therefore, place business packages directly below the application base package, and place technical packages deeper inside each module.

## 5. Root package and shared packages

Any direct sub-package is considered a module under the default convention, even if its name carries a technical meaning.

For example:

```text
com.acme.shop
├── order
├── inventory
├── customer
└── common
```

In this structure, `common` is also recognized as a module. If this package only contains general utility functions, putting everything into `common` can create a broad and hard-to-control dependency point. Consider the true responsibility of that package: if it has its own business concepts and API, you can keep it as a module; otherwise, consider where to place shared components so you do not inadvertently create a new root-level module.

Similarly, if you place `config`, `util`, or `shared` directly under the application base package, each of those packages also becomes a module under the default convention. The package name does not determine whether it is a module; its position in the package tree is the determining factor.

## 6. Distinguishing the module base package from internal sub-packages

The module base package is the package directly below the application base package, for example `com.acme.shop.order`. Under Spring Modulith's default convention, types in the module base package form the default public API. Sub-packages such as `order.internal` are internal implementation details.

For example, the `order` module can expose a contract:

```java
package com.acme.shop.order;

public interface OrderManagement {

    void placeOrder(String orderId);
}
```

The implementation resides in a sub-package:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderManagementService implements OrderManagement {

    @Override
    public void placeOrder(String orderId) {
        // Handle order placement business logic.
    }
}
```

Other modules should depend on `OrderManagement` instead of directly referencing `OrderManagementService` or a repository in the internal package. Note that in Java, a parent package and a child package are still two distinct packages with respect to language access rules; package-private does not automatically grant access between them.

If you need to expose a sub-package as an API, you can annotate that package with `@NamedInterface` in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

A named interface exposes a named portion of the `order` module's API. The `order.spi` package still belongs to the `order` module and does not become a peer module alongside `order`.

## 7. Declaring metadata for a module

You can place module metadata in `package-info.java` at the module base package. For example:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management"
)
package com.acme.shop.order;
```

`@ApplicationModule` adds information and rules for a recognized module. Declaring `displayName`, module type, or `allowedDependencies` helps express architectural intent more clearly. This annotation does not make a deeply nested package such as `order.internal` automatically become a default module.

Distinguish between two things:

- **Module identification:** the default package convention identifies modules from direct sub-packages of the application base package.
- **Module description:** metadata such as `@ApplicationModule` and `@NamedInterface` describes the module or its exposed APIs.

## 8. Inspecting the module model with ApplicationModules

You can use `ApplicationModules` to see which modules Spring Modulith has recognized and verify dependency rules:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(module ->
                System.out.println(module.getName() + " -> " + module.getBasePackage())
        );

        modules.verify();
    }
}
```

When running the test, the module list shows the module name and module base package discovered by Spring Modulith. `verify()` checks architectural rules, including invalid dependencies between modules.

If the output includes `controller`, `service`, or `repository` as separate modules, check the root package structure again. Technical packages might be placed at the direct sub-package level instead of inside business modules.

## 9. Practice exercise

Design the package structure for a sales application with three capabilities: orders, inventory, and customers.

1. Place `ShopApplication` in the `com.acme.shop` package.
2. Create three direct sub-packages: `order`, `inventory`, and `customer`.
3. Inside each module, create an `internal` sub-package to hold the implementation.
4. Create `persistence` and `web` packages inside `order`; identify which module they belong to.
5. Create a `common` package directly under `com.acme.shop`; predict how Spring Modulith will identify it.
6. Move a `controller` package from the root level into `order`; compare the module list before and after the change.
7. Run `ApplicationModules.of(ShopApplication.class).verify()` to check the model and dependencies.

After the exercise, explain why `order.internal` is not an independent module under the default convention, while `com.acme.shop.common` is identified as a module.

## 10. Takeaways

- The application base package is determined from the package of the application class used for module discovery.
- Each direct sub-package of the application base package forms an application module under the default convention.
- Deeper nested packages belong to the nearest recognized module; they do not automatically create new modules.
- Place business packages such as `order`, `inventory`, and `customer` directly beneath the root package.
- Place `internal`, `web`, `persistence`, and implementation packages inside their corresponding business module.
- `@ApplicationModule` describes module metadata; `@NamedInterface` exposes a sub-package as a named part of the API.
- Use `ApplicationModules.verify()` to verify the model and dependency rules.

When organizing packages by the direct sub-package convention, the package tree expresses business boundaries that Spring Modulith can automatically discover and verify in a modular monolith application.
