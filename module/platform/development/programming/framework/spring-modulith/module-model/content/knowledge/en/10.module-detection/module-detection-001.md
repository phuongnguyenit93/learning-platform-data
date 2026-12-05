# Default Module Detection Strategy

This lesson belongs to the **Module detection** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application into application modules to clarify business boundaries, public APIs, and inter-package dependencies. Before verifying those boundaries, the framework needs to determine which packages constitute modules.

Under the default strategy, Spring Modulith treats **direct sub-packages of the application base package as application modules**. This rule makes the top-level package structure part of the architectural design: each capability package located directly beneath the application root package can become a module; deeper nested packages are typically internal parts of that module.

## 1. The Application Base Package as the Detection Anchor

The application base package is typically the package containing the main class annotated with `@SpringBootApplication`.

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

In this example, the application base package is `com.acme.shop`. When building the model:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

Spring Modulith uses the application class as the starting point to determine the root package and discover modules using the default detection strategy.

Choosing the right application class is important. If the root package is too narrow, some capabilities may fall outside the discovery scope. If the root package is placed too deep, the recognized module structure may not reflect the entire application as the team intends.

## 2. The Default Rule: Direct Sub-packages Are Modules

Suppose a sales application has the structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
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

With the application base package `com.acme.shop`, the direct sub-packages are:

- `com.acme.shop.order`
- `com.acme.shop.inventory`
- `com.acme.shop.customer`
- `com.acme.shop.payment`

Under the default strategy, these are the four discovered application modules. The package `com.acme.shop.order.internal` and deeper packages belong to the internal structure of the order module; they do not automatically become top-level modules alongside order.

The rule can be illustrated as follows:

~~~text
Application base package: com.acme.shop
│
├── order       -> application module
│   └── internal
│       ├── domain
│       └── persistence
│
├── inventory   -> application module
│   └── internal
│       └── persistence
│
├── customer    -> application module
│
└── payment     -> application module
~~~

The package level in the tree is the factor that determines its default role. A package named `internal`, `domain`, or `persistence` does not automatically create a new module if it sits deep inside an already recognized module.

## 3. Why Does the Default Strategy Use Direct Sub-packages?

This strategy establishes a simple and predictable convention:

- **Clear top-level boundaries:** each capability package directly under the root package is a module.
- **Flexible internal structure:** the team can divide a module into web, application, domain, persistence, or integration without turning each layer into a top-level module.
- **Easy discoverability:** readers can look at the package tree to identify the main parts of the application.
- **Supports a modular monolith:** capabilities can run together in one application while still having boundaries and dependencies verified.
- **Minimal initial configuration:** the team can start with a package convention without having to declare each module individually.

In return, the team needs to organize top-level packages intentionally. If direct sub-packages are structured by technical layer, the discovered model may reflect technical layers rather than business capabilities.

## 4. How Package Organization Changes Detection Results

Compare the following two structures.

Structure by technical layer:

~~~text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   └── InventoryController.java
├── service
│   ├── OrderService.java
│   └── InventoryService.java
└── repository
    ├── OrderRepository.java
    └── InventoryRepository.java
~~~

Under the default rule, the direct sub-packages are `controller`, `service`, and `repository`. These become the structurally recognized module boundaries, even though they do not necessarily represent the business capabilities the team wants to protect.

Structure by capability:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       ├── web
│       ├── application
│       └── persistence
└── inventory
    ├── StockAvailability.java
    └── internal
        ├── web
        ├── application
        └── persistence
~~~

Here, `order` and `inventory` are direct sub-packages, so they become modules. Technical layers reside inside each capability. This structure is usually better suited when the goal is modeling a business-aligned modular monolith.

Therefore, before applying architectural verification, review the top-level package tree. Module detection relies on convention; the quality of the boundaries depends on how the team organizes packages.

## 5. Distinguishing Discovered Modules and Internal Packages

When a package is detected as a module, that module's root package also serves as its default API. Sub-packages of the module belong to its internal part by convention, unless explicitly exposed via a named interface.

For example:

~~~text
com.acme.shop.order
├── OrderManagement.java
├── OrderSummary.java
├── internal
│   ├── application
│   ├── domain
│   └── persistence
└── shipping
    ├── package-info.java
    └── OrderShippingDetails.java
~~~

In this example:

- `com.acme.shop.order` is the module base package and provides the default API.
- `com.acme.shop.order.internal` is an internal package.
- `com.acme.shop.order.shipping` remains inside the order module; if annotated with `@NamedInterface`, this package can become part of a named exposed API.

Module detection should not be confused with exposing all sub-packages. Detection defines module boundaries; the public API defines what other modules are allowed to use.

## 6. Choosing the Application Base Package Properly

Several practical principles help avoid unintended detection results:

**Place the application class in a root package encompassing the capabilities.** If the main modules are order, inventory, and payment, a package like `com.acme.shop` is usually appropriate to hold `ShopApplication`.

**Place capabilities as direct sub-packages.** Avoid placing controller, service, or repository as top-level sub-packages if the goal is business-aligned module detection.

**Keep shared packages clearly owned.** If there is a package such as `sharedkernel` or `catalog` designed as its own module, place it at the right package level for the default strategy to recognize it.

**Do not move the application class arbitrarily.** In Spring Boot, the location of `@SpringBootApplication` also affects the default component scanning scope. Changing the root package can affect both module detection and bean discovery; check both aspects when refactoring.

**Do not treat folders as the sole evidence.** Spring Modulith works with the package structure and discovered Java types. Directory names on the file system do not create an application module on their own if they do not correspond to packages in the source code.

## 7. When Is Another Detection Strategy Needed?

The direct sub-package rule fits many capability-organized applications. However, some legacy codebases have a different package structure, or a team may want to use a custom detection convention.

Spring Modulith provides a module detection strategy mechanism to customize how modules are identified. When you need to change the default rule, check the API and configuration matching the Spring Modulith version the application uses, and document the convention so the whole team understands it.

Before customizing, ask yourself:

- Can the current package structure be adjusted to fit the default rule?
- Does a custom rule truly reflect a consistent way of organizing modules?
- Can newcomers to the project predict which modules are detected just from the package structure?
- Are architectural tests using the same strategy as the application?

If the package tree can be clarified by capability, the default convention usually keeps the architecture easier to read and less surprising. If a custom strategy is needed, treat it as an architectural decision that must be configured and verified consistently.

## 8. Verifying Discovered Modules

You can create an architectural test to instruct Spring Modulith to build and verify the model:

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

This test helps catch violations in the module model, such as dependencies on internal packages or dependency relationships that do not match declared rules.

When the test fails, check:

1. Is `ShopApplication` in the expected root package?
2. Are capabilities placed as direct sub-packages?
3. Did any technical layer package accidentally become a top-level module?
4. Are sub-packages inside a module being accessed directly by consumers?
5. Do the APIs and named interfaces reflect the contracts the module intends to expose?

`verify()` checks the architectural rules represented by the model. It does not evaluate whether the capability split itself is business-correct; the team still needs to review the responsibilities and ownership of each module.

## 9. Workflow for Applying the Default Strategy

You can follow this sequence:

1. **Identify the application class.** Locate the class with `@SpringBootApplication` and confirm its package.
2. **Determine the application base package.** Use the package containing the application class as the starting point.
3. **List direct sub-packages.** These are the module candidates under the default strategy.
4. **Cross-check against capabilities.** Ensure top-level packages represent the intended business responsibilities.
5. **Organize internals.** Place technical layers and implementation details inside the module package.
6. **Define public APIs.** Use the root package or named interfaces for contracts that need to be shared.
7. **Verify dependencies.** Run `ApplicationModules.verify()` and address cross-boundary accesses.

As the application evolves, revisit the package structure whenever adding capabilities or moving packages. A location change can alter which module a type belongs to, thereby affecting APIs and dependencies.

## Key Takeaways

Spring Modulith's default module detection strategy relies on **direct sub-packages of the application base package**. If the application root package is `com.acme.shop`, the packages `order`, `inventory`, `customer`, and `payment` are top-level modules; deeper nested packages belong to the structure of their respective modules.

Place the application base package so that it encompasses the application and organize direct sub-packages by business capability. Doing so makes the module model predictable, APIs easy to define, and dependency rules straightforward to verify with Spring Modulith.
