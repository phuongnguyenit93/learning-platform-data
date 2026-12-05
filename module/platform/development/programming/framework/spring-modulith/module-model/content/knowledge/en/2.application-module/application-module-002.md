# Base Package and Module Sub-packages

In Spring Modulith, package structure is the foundation for identifying application modules. Spring Modulith relies on the application's root package and the packages directly beneath it to determine module boundaries. Deeper packages continue to belong to the module already identified at the upper level.

Understanding this rule helps you organize a Spring Boot application into business areas such as orders, inventory, and customers. Each area can hold its internal implementation in sub-packages while intentionally exposing an API for other modules to use.

## 1. Distinguishing the application base package and module base packages

There are two package levels to distinguish:

- **Application base package** is the root package of the application. When using `ApplicationModules.of(ShopApplication.class)`, Spring Modulith takes the package containing `ShopApplication` as the starting point for discovering modules.
- **Module base package** is a direct sub-package of the application base package. Under the default convention, each package at this level forms an application module.

For example, the startup class resides in `com.acme.shop`:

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

With the following package structure, `com.acme.shop` is the application base package:

```text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
└── customer
```

Spring Modulith identifies three default modules:

| Module | Module base package |
|---|---|
| Order | `com.acme.shop.order` |
| Inventory | `com.acme.shop.inventory` |
| Customer | `com.acme.shop.customer` |

Therefore, the location of the main application class directly affects the module discovery scope. Placing this class in the root package you intend to manage keeps boundaries clear and consistent.

## 2. Sub-packages belong to the parent module

A module consists of the module base package and its sub-packages at all levels. For example:

```text
com.acme.shop
├── ShopApplication.java
├── order                         # module order
│   ├── OrderManagement.java
│   ├── Order.java
│   ├── internal
│   │   ├── OrderRepository.java
│   │   └── OrderValidator.java
│   └── persistence
│       └── JpaOrderRepository.java
├── inventory                     # module inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── customer                      # module customer
    ├── CustomerManagement.java
    └── internal
        └── CustomerRepository.java
```

In this example:

- `com.acme.shop.order` is the module base package of the `order` module.
- `com.acme.shop.order.internal` and `com.acme.shop.order.persistence` are sub-packages belonging to the `order` module.
- `com.acme.shop.inventory.internal` belongs to the `inventory` module; it does not create a standalone module named `internal`.
- `com.acme.shop.customer.internal` belongs to the `customer` module.

A package only becomes a default module when it sits **directly under the application base package**. More deeply nested packages are grouped into the nearest module identified at that direct level. Consequently, `order.internal` is not a peer module alongside `order` and `inventory`.

## 3. Module boundaries and accessibility

It is important to distinguish how Java handles packages from how Spring Modulith groups packages into modules:

- In Java, `com.acme.shop.order` and `com.acme.shop.order.internal` are two separate packages. Java's default (package-private) visibility does not automatically extend from a parent package to a sub-package.
- In Spring Modulith's model, both of the packages above belong to the same `order` module.
- Under Spring Modulith's default convention, types in the module base package are the exposed API. Sub-packages are treated as internal implementation unless you explicitly expose them through a named interface.

For example, the `order` module can place its business orchestration class in the root package:

```java
package com.acme.shop.order;

public interface OrderManagement {

    void placeOrder(String orderId);
}
```

Supporting classes such as repositories or validators can reside in `order.internal`. Other modules should depend on the exposed API of `order` rather than calling internal implementation classes directly. This organization allows changing how orders are stored or validated with minimal impact on consuming modules.

If you need to expose a sub-package, you can mark that package as a named interface using `@NamedInterface` in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

In that case, `order.spi` still belongs to the `order` module, but is recognized as a named interface so other modules can declare intentional dependencies on it. Named interfaces are useful when a module needs to provide multiple distinct integration points without exposing the entire implementation.

## 4. Choosing an appropriate package structure

When designing packages for a modular monolith, start from business capabilities rather than application-wide technical layers.

**Structure by business module:**

```text
com.acme.shop
├── order
│   ├── OrderManagement.java
│   ├── Order.java
│   └── internal
├── inventory
│   ├── InventoryManagement.java
│   └── internal
└── customer
    ├── CustomerManagement.java
    └── internal
```

Each module holds the components related to one business area. Sub-packages can be divided by technical purpose such as `internal`, `persistence`, or `web`, as long as they continue to serve the same module.

Pay attention to the following cases:

1. **Placing the main application class too deep.** If `ShopApplication` is in `com.acme.shop.bootstrap`, the root package inferred from this class will be `com.acme.shop.bootstrap`. Then the `order` and `inventory` packages lie outside the package tree starting from that point. Place the main application class in the intended root package, such as `com.acme.shop`.
2. **Creating a shared package directly under the root package.** Under the default rule, `com.acme.shop.shared` will also be recognized as a module. If this package only contains technical utilities used by many modules, consider whether it is genuinely a business module with its own API and responsibility. Avoid turning it into a dumping ground for every shared class.
3. **Allowing other modules to access internal packages.** Just because a class can be imported at the Java level does not mean it is an architecturally valid dependency. Move the contract that needs to be shared into the module base package or a published named interface.
4. **Organizing by layers at the root level.** A structure like `controller`, `service`, `repository` directly under the application base package will cause each of those packages to become a default module. With the goal of modeling business boundaries, prefer `order`, `inventory`, `customer`, and place the technical layers inside each module.

## 5. Verifying the structure with ApplicationModules

Spring Modulith provides `ApplicationModules` to discover modules from the application class and verify architectural rules. You can add a test to catch invalid dependencies early:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` uses the package of `ShopApplication` as the root for discovering modules. Calling `verify()` checks the module model and the dependency rules that Spring Modulith enforces, such as accessing internal parts of another module or creating disallowed dependency cycles.

When the test fails, read the violation message to identify the source package and target package. Then review the structure: do the two packages actually belong to the same module, has the required API been exposed, and should the calling module depend on the target module?

## 6. Hands-on exercise

Suppose the retail application has three business areas: orders, inventory, and customers.

1. Place `ShopApplication` in the `com.acme.shop` package.
2. Create three direct sub-packages underneath: `order`, `inventory`, and `customer`.
3. In each module, create an `internal` sub-package to hold internal implementation classes.
4. Place an API class in the module base package, such as `OrderManagement` in `com.acme.shop.order`.
5. Run the test `ApplicationModules.of(ShopApplication.class).verify()`.
6. Try creating a dependency from another module to `com.acme.shop.order.internal`, observe the architectural violation, and then switch the call to the exposed API.
7. If a sub-package needs to be used by other modules as a separate contract, mark it with `@NamedInterface` and configure the dependency using that named interface.

After the exercise, ask yourself: which package is the application base package, which packages are module base packages, and which packages are simply internal parts of a module?

## 7. Key takeaways

- The application base package is determined from the package of the application class used to discover modules.
- Each direct sub-package of the application base package is a default module.
- Deeper sub-packages belong to the nearest module at the direct level; they do not automatically create new modules.
- The module base package is where the default public API is placed. Sub-packages are typically for internal implementation; use a named interface when you need to expose a sub-package.
- Use `ApplicationModules.of(ShopApplication.class).verify()` to verify the model and dependency rules during development.

When you place the root package properly and group sub-packages by business capability, the source code structure will express module boundaries. This is the first step toward letting Spring Modulith verify a modular monolith architecture automatically.
