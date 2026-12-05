# Logical Boundaries Inferred from the Base Package

This lesson belongs to the **Module boundary** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application as application modules, each with its own business responsibility, public API, and dependency relationships. A foundational aspect of the model is that **default module boundaries are inferred from the package structure starting at the application's package**.

Therefore, packages are not just a way to group files for easy navigation. A class's position in the package tree helps determine which module it belongs to, which part of the module is exposed, and which dependencies need to be controlled.

## 1. The application base package is the starting point for discovery

Spring Modulith needs a root package to define the application scope. Typically, this is the package containing the main class annotated with \`@SpringBootApplication\`.

For example:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

In this example, **com.acme.shop** is the application base package. When building the model from the application class:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

Spring Modulith uses the package of \`ShopApplication\` as the starting point to discover application modules according to the default package convention.

The package tree beneath the root package carries architectural meaning. Direct sub-packages of the application base package are the top-level module boundaries discovered by default convention. Deeper nested packages belong to the internal structure of the corresponding module, unless explicitly exposed as a named interface.

## 2. Direct sub-packages define top-level modules

Suppose an e-commerce application is organized as follows:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderSummary.java
│   └── internal
│       ├── application
│       │   └── PlaceOrderHandler.java
│       ├── domain
│       │   └── Order.java
│       └── persistence
│           └── JpaOrderRepository.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       ├── domain
│       └── persistence
├── customer
│   └── CustomerProfile.java
└── payment
    └── PaymentUseCases.java
~~~

With **com.acme.shop** as the application base package, the packages **order**, **inventory**, **customer**, and **payment** are direct sub-packages. By default convention, they form the application modules:

| Module package | Example responsibility |
|---|---|
| \`com.acme.shop.order\` | Receives and manages the order lifecycle. |
| \`com.acme.shop.inventory\` | Checks and manages stock availability. |
| \`com.acme.shop.customer\` | Manages customer profiles. |
| \`com.acme.shop.payment\` | Orchestrates payment business logic. |

The package \`com.acme.shop.order.internal\` sits beneath the \`com.acme.shop.order\` module package. It belongs to the internal structure of the order module and does not become a top-level application module alongside order just because it is a separate package.

This is an important distinction between a **direct sub-package of the application base package** and a **nested package inside a module**. The level in the package tree determines a package's default role in the model.

## 3. Distinguishing the application base package and module base packages

These two concepts are related but have different scopes:

- **Application base package** is the root package of the application, usually containing the \`@SpringBootApplication\` class. It defines the starting scope for module discovery.
- **Module base package** is the root package of an application module, usually a direct sub-package of the application base package. It identifies the package belonging to that module and serves as the location for the module's default API.

For example:

~~~text
com.acme.shop                 <- application base package
├── ShopApplication.java
├── order                      <- module base package of order
│   ├── OrderManagement.java
│   └── internal
│       └── PlaceOrderHandler.java
└── inventory                  <- module base package of inventory
    ├── StockAvailability.java
    └── internal
        └── StockRepository.java
~~~

The default logical boundaries can be visualized as follows:

~~~text
Application: com.acme.shop
│
├── Module: order
│   ├── Default API: com.acme.shop.order
│   └── Internal:    com.acme.shop.order.*
│
└── Module: inventory
    ├── Default API: com.acme.shop.inventory
    └── Internal:    com.acme.shop.inventory.*
~~~

A module's root package serves as the reference point for classifying the packages beneath it. Therefore, when reading a fully qualified class name such as \`com.acme.shop.order.internal.persistence.JpaOrderRepository\`, we can determine that it belongs to the order module and resides in the internal sub-package persistence.

## 4. The base package also affects the default API

Identifying modules and defining the public API are two related but distinct aspects.

According to Spring Modulith's default convention, a module's root package is the unnamed interface that other modules can depend on. Sub-packages of the module are considered internal unless explicitly exposed via a named interface.

For example, the order module exposes its contract in the root package:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public interface OrderManagement {

    OrderSummary findById(UUID orderId);
}
~~~

The return type also belongs to the module's API:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public record OrderSummary(UUID id, String status) {
}
~~~

Meanwhile, the implementation class can reside in a sub-package:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.order.OrderManagement;
import com.acme.shop.order.OrderSummary;
import org.springframework.stereotype.Component;

import java.util.UUID;

@Component
class DefaultOrderManagement implements OrderManagement {

    @Override
    public OrderSummary findById(UUID orderId) {
        // Load and transform internal data of the order module.
        return null;
    }
}
~~~

The inventory or shipping module should use \`OrderManagement\` when it needs to look up an order. They should not depend directly on \`DefaultOrderManagement\` or internal repositories.

If a module needs to expose a group of contracts in a sub-package, it can declare a named interface using \`@NamedInterface\` in that package's \`package-info.java\`:

~~~java
@org.springframework.modulith.NamedInterface("integration")
package com.acme.shop.order.integration;
~~~

A named interface creates a named API surface. It allows a module to intentionally expose a sub-package without opening up its entire internal structure.

## 5. Package structure can create wrong boundaries if the wrong root is chosen

Because modules are inferred from direct sub-packages of the application base package, choosing an inappropriate root package can cause the module model to diverge from business intent.

For example, the following structure places technical layers directly beneath the root package:

~~~text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── order
│   │   └── OrderController.java
│   └── inventory
│       └── InventoryController.java
├── service
│   ├── order
│   │   └── OrderService.java
│   └── inventory
│       └── InventoryService.java
└── repository
    ├── order
    │   └── OrderRepository.java
    └── inventory
        └── InventoryRepository.java
~~~

Under the default package convention, the direct sub-packages are **controller**, **service**, and **repository**. Packages such as \`controller.order\` or \`service.order\` sit deeper inside those packages. As a result, the inferred model does not directly reflect the desired business modules order and inventory.

To make module boundaries reflect capabilities, organize packages by business domain directly under the application base package:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       ├── web
│       ├── application
│       ├── domain
│       └── persistence
└── inventory
    ├── StockAvailability.java
    └── internal
        ├── web
        ├── application
        ├── domain
        └── persistence
~~~

Then, the direct sub-packages are order and inventory; the technical layers reside inside the module that owns them. The package tree clearly shows which business capability owns a class.

## 6. Nested packages do not automatically create additional top-level modules

A common misconception is assuming that every package is a module. In the default model, that is not the case.

For example:

~~~text
com.acme.shop
└── order
    ├── internal
    │   ├── web
    │   ├── application
    │   ├── domain
    │   └── persistence
    └── integration
~~~

Here, \`order\` is the top-level module package. The packages \`internal.web\`, \`internal.application\`, \`internal.domain\`, and \`internal.persistence\` are internal parts of the order module. The \`integration\` package also belongs to the order module; if annotated with \`@NamedInterface\`, it can become an intentionally exposed part of the API.

This avoids fragmenting the model into dozens of tiny modules simply because the application has many sub-packages. Modules reflect logical boundaries and ownership; sub-packages typically only represent how a module organizes its internals.

It is also important to distinguish Java packages from physical directories. A directory named like a package does not create a module on its own if there is no corresponding Java package structure discovered by Spring Modulith.

## 7. Java package visibility and architectural boundaries are two different things

Boundaries inferred from packages are architectural rules of the application. They are not identical to the Java language's access mechanisms.

In Java:

- A class with the \`public\` modifier can be accessed from another package if other compilation conditions are met.
- A package-private member can only be accessed from within that same package.
- A sub-package such as \`com.acme.shop.order.internal\` is a different Java package from \`com.acme.shop.order\`; package-private access is not automatically shared between a parent package and a sub-package.

Spring Modulith adds an architectural perspective: a module's sub-packages are internal by convention, so other modules should not depend on them. Therefore, a \`public\` type in \`order.internal\` may be valid to the Java compiler yet still violate module boundaries when used by another module.

To control dependencies, a team needs both a clear package structure and an architectural verification step.

## 8. Verifying boundaries inferred from packages

You can ask Spring Modulith to build the model from the application class and verify the architectural rules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check helps detect issues such as a module referencing an internal package of another module or creating dependencies that conflict with declared rules.

You can add the \`@ApplicationModule\` annotation in the module package's \`package-info.java\` when you need to describe metadata or restrict allowed dependencies. For example:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory", "customer"}
)
package com.acme.shop.order;
~~~

The list above illustrates that the order module is allowed to depend on the default APIs of inventory and customer. Module names must match the modules discovered from the package structure.

Architectural verification should be run regularly in the test suite and in CI. When packages are moved or added, the verification helps detect whether a change distorts the defined module boundaries.

## 9. Process for designing the base package for clear logical boundaries

When starting an application or reorganizing existing packages, you can follow these steps:

1. **Choose the application base package.** Place the \`@SpringBootApplication\` class in the root package encompassing the application's source code.
2. **Identify business capabilities.** Determine areas of responsibility such as order, inventory, customer, and payment.
3. **Place capabilities as direct sub-packages.** Use those packages as module base packages for Spring Modulith discovery.
4. **Organize module internals.** Place web, application, domain, persistence, or integration into sub-packages as needed.
5. **Define the public API.** Keep default contracts in the module root package; use named interfaces for sub-groups of contracts that need to be exposed.
6. **Control dependencies.** Ensure other modules only use exposed APIs and comply with dependency rules.
7. **Verify automatically.** Use \`ApplicationModules.verify()\` in tests to detect violations when the structure changes.

If top-level packages are currently controller, service, or repository, review the root package and the placement of capabilities. Moving packages should be accompanied by checking imports, component scanning, configuration, and related tests so the application continues to function properly.

## Key Takeaways

Spring Modulith infers default application module boundaries from **direct sub-packages of the application base package**. Direct sub-packages become top-level modules; nested packages belong to the structure of that module. A module's root package also serves as its default API, while sub-packages are kept internal unless exposed via a named interface.

Therefore, place business capabilities such as order, inventory, customer, and payment directly under the application's root package. The package structure then both expresses logical boundaries and provides the foundation for Spring Modulith to discover modules, control APIs, and verify dependencies in a modular monolith.
