# Reading the Package Tree Before Declaring Annotations

Before adding `@ApplicationModule` or `@NamedInterface`, inspect the application's package structure. Spring Modulith relies on packages to identify application modules and determine the boundary between the public API and internal implementation. Without understanding the package tree, you can place annotations in the wrong location, expose the wrong package, or inadvertently split the application into unintended technical modules.

An easy-to-follow sequence is: identify the application root package, locate the direct subpackages, classify each package's responsibility, and only then declare annotations on the packages that need additional metadata.

## 1. Starting from the application root package

Suppose the Spring Boot launcher class resides in the `com.example.shop` package:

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

The package `com.example.shop` is the application root package. This is the starting point for Spring Modulith to discover the module structure when initializing:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Make sure to identify the exact package of the class passed in. If you pick a class inside a business subpackage such as `com.example.shop.orders`, the discovery scope starts from that package and may miss peer modules such as `catalog` or `inventory`.

## 2. Looking at direct subpackages to identify modules

Under the default discovery convention, direct subpackages of the application root package are application modules. For example:

```text
com.example.shop                  # Application root package
├── ShopApplication.java
├── catalog                        # Application module
│   ├── ProductCatalog.java
│   └── internal
├── orders                         # Application module
│   ├── OrderManagement.java
│   └── internal
└── inventory                      # Application module
    ├── StockAvailability.java
    └── internal
```

In this tree, `catalog`, `orders`, and `inventory` are peer modules. Deeper packages such as `catalog.internal` and `orders.internal` fall within the scope of their parent module; they do not automatically become new peer modules under default discovery.

This is why the package tree needs to reflect business capabilities. If an application is divided into `catalog`, `orders`, and `inventory`, each module can own its data, logic, and APIs. The package structure then reveals business boundaries even before reading any annotations.

## 3. Distinguishing business packages from technical packages

A structure like the following often causes confusion:

```text
com.example.shop
├── ShopApplication.java
├── controller
├── service
├── repository
└── entity
```

With the default convention, these direct subpackages can be identified by Spring Modulith as separate application modules. However, `controller`, `service`, `repository`, and `entity` are usually technical layers belonging to many different business capabilities, rather than four independent business modules.

Instead of splitting packages by class type at the root level, group them under the module that owns the business capability:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   ├── web
│   │   └── ProductController.java
│   └── internal
│       ├── ProductService.java
│       ├── ProductRepository.java
│       └── ProductEntity.java
├── orders
│   ├── OrderManagement.java
│   ├── web
│   │   └── OrderController.java
│   └── internal
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockService.java
```

In this structure, each controller, service, and repository resides in its corresponding business module. As a result, code related to one capability stays grouped together and the owning module can control its public API.

A shared technical package at the root level should be kept only when it genuinely is a module with its own responsibilities and contracts. Do not create a `common` or `shared` module simply to collect classes you do not yet know where to place; clearly determine the ownership and dependency direction of shared components.

## 4. Declaring @ApplicationModule only after identifying the module root

`@ApplicationModule` provides metadata and rules for an application module. This annotation is usually placed in `package-info.java` at the module's root package, not at the application root package of the entire application.

For example, after identifying `orders` as a business module, you can declare:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = {"catalog", "inventory::api"}
)
package com.example.shop.orders;
```

Reading the package tree first tells us the exact place to put the annotation: `com.example.shop.orders` is the module root, while `com.example.shop` is the application root. `allowedDependencies` must accurately reference existing module names and named interfaces in the model.

There is no need to mechanically add `@ApplicationModule` to every subpackage. First, let the package structure express the modules; add annotations only when explicit metadata or dependency restrictions are needed.

## 5. Declaring @NamedInterface only on subpackages you want to expose

After identifying the module root, find which subpackages need to become public APIs. By default, a module's subpackages are treated as internal. If a module needs to selectively expose an API group in a subpackage, use `@NamedInterface` in `package-info.java` of that exact subpackage.

For example, a package tree adding an API for other modules:

```text
com.example.shop
└── inventory
    ├── StockAvailability.java
    ├── api
    │   ├── package-info.java
    │   └── StockReservation.java
    └── internal
        ├── StockService.java
        └── StockRepository.java
```

Contents of `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

This declaration exposes the `inventory.api` package under a named interface named `api`. Another module can declare a dependency on `inventory::api`. The `inventory.internal` package remains internal because it is not marked as a named interface.

What matters is placing the annotation on the exact package it describes. Putting `@NamedInterface` on `com.example.shop.inventory` does not have the same meaning as putting it on `com.example.shop.inventory.api`.

## 6. Reading the package tree and annotations together

When inspecting a module, read from the outside in:

1. Identify the application root package from the launcher class or the class passed to `ApplicationModules.of(...)`.
2. List the direct subpackages and identify which packages represent business capabilities.
3. Open each module root to see which package is the default API and which packages are internal implementations.
4. Check `package-info.java` at the module root to see whether the module has `@ApplicationModule` and any dependency rules.
5. Check `package-info.java` in subpackages to see which packages are opened with `@NamedInterface`.

The following table summarizes the location and meaning of each kind:

| Location | Role | Common annotation |
|---|---|---|
| `com.example.shop` | Application root package | Usually no module annotation needed |
| `com.example.shop.orders` | Module root and default API | `@ApplicationModule` when metadata/rules are needed |
| `com.example.shop.orders.internal` | Internal implementation | Usually no named interface declared |
| `com.example.shop.inventory.api` | Selectively exposed subpackage | `@NamedInterface("api")` |

Reading from the root package down to subpackages prevents confusing module-level annotations with named-interface-level annotations. At the same time, you can catch technical packages misplaced at the root level or API packages exposed more broadly than intended.

## 7. Verifying the model after organizing packages

After arranging packages and adding necessary annotations, check the module model with `verify()`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check catches violations such as a module depending on another module's internal package, dependency cycles, or dependencies not in the allowed list. If there is an error, revisit the package tree and determine whether module boundaries, API placement, or dependency declarations accurately reflect the design.

Do not use annotations to mask an unreasonable package tree. Design the structure around business responsibilities first, then use annotations to express necessary exceptions and architectural rules. This approach lets Spring Modulith verify an understandable model rather than turning annotations into patches for package structure.
