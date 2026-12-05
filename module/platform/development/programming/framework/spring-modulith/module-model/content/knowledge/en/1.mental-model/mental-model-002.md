# Is an application module a functional boundary or just a directory?

When looking at a Spring Boot application, we often see directories or packages such as `order`, `customer`, and `inventory`. Organizing code this way makes a project easier to read, but it is not enough to conclude that the application has a modular architecture. A module boundary only matters when we define which parts are the API, which parts are internal implementation, and which modules are allowed to depend on which modules.

Spring Modulith turns package structure into a verifiable module model. Therefore, the answer is: **an application module is a functional boundary described by package structure and dependency rules; a directory is merely the file organization that usually accompanies that structure.**

## 1. Distinguishing a Directory, a Java Package, and an Application Module

These three concepts often overlap in how a project is organized, yet they do not serve the same role.

| Concept | What does it describe? | Example |
| --- | --- | --- |
| Directory | File storage location on the filesystem | `src/main/java/com/acme/shop/order/` |
| Java package | Namespace of Java classes, declared via the `package` statement | `com.acme.shop.order` |
| Application module | A functional unit with a defined API, internal implementation, and dependencies | The `order` module managing the order lifecycle |

Java packages help avoid naming collisions and provide partial access control via `public`, `protected`, and package-private. However, Java does not inherently understand that `order` is a business capability, nor does it prevent classes in other packages from directly calling into `order`'s implementation.

An application module adds an architectural perspective. It answers questions that a directory name cannot answer:

- Which business capability is the module responsible for?
- Which components are allowed to be used from the outside?
- Which packages serve only the internal implementation of the module?
- Which modules is this module allowed to depend on?
- How can we detect a change that accidentally breaks those boundaries?

If you only create an `order` directory and place all related classes inside it, you only have a way of arranging code. Once you define the API, encapsulate the internal parts, and verify dependencies, you have a maintainable module boundary.

## 2. An Application Module Represents a Business Capability

In Spring Modulith, an application module is a functional unit within a Spring Boot application. A module typically has three parts:

1. **Provided API:** the Spring beans or application events that the module allows other modules to use.
2. **Internal implementation:** repositories, adapters, processing rules, and supporting components not considered public API.
3. **Required API:** services, events, or configurations that the module needs to use from other modules.

For example, the `order` module is responsible for creating orders and tracking order status. It can provide `OrderManagement` as its business entry point, keep `OrderRepository` and total calculation policies internal, and use the API of the `inventory` module to check product availability.

This boundary helps readers understand the responsibility of each part. When you want to change how orders are stored, you can work inside `order` without forcing `customer` or `shipping` to know repository details. When another module needs to create an order, it calls the API that `order` exposes.

An application module is not inherently a microservice. Modules can still run in the same process, share a single Spring Boot application, and be deployed as a single unit. Spring Modulith gives a monolithic application a clear modular structure; splitting a module into an independent service is a separate deployment decision.

## 3. How Does Spring Modulith Discover Modules from Packages?

Spring Modulith builds the module model from Java packages located beneath the package containing the Spring Boot application class. With the default detection strategy:

- The package containing the `@SpringBootApplication` class is the application's root package.
- Each direct subpackage of the root package is treated as an application module.
- Deeper subpackages belong to that module and are considered internal by default.

Suppose the startup class resides in `com.acme.shop`:

```text
src/main/java
└── com/acme/shop
    ├── ShopApplication.java
    ├── order
    │   ├── OrderManagement.java
    │   ├── OrderId.java
    │   ├── internal
    │   │   ├── OrderRepository.java
    │   │   └── OrderPolicy.java
    │   └── events
    │       └── OrderPlaced.java
    ├── inventory
    │   ├── InventoryManagement.java
    │   └── internal
    │       └── StockRepository.java
    └── customer
        └── CustomerManagement.java
```

In this default structure, `order`, `inventory`, and `customer` are three application modules. `order.internal` and `order.events` still belong to the `order` module; creating subpackages does not automatically create a new module.

The point to remember is that Spring Modulith analyzes **Java packages**, not merely directory names on disk. In a standard Java project, directory paths mirror package names, but the decisive factor for the module model is the package declaration and its position in the package tree.

### A Module's Root Package Is Its Default API

For a default closed module, the module's root package is the API package. Subpackages such as `order.internal` are considered internal, and other modules must not directly reference types located inside them.

For example, `OrderManagement` resides in the root package:

```java
package com.acme.shop.order;

public class OrderManagement {

    public OrderId placeOrder(CreateOrder command) {
        // Orchestrates the order creation flow.
        // Persistence and policy details stay inside the module.
        return new OrderId("ORD-1001");
    }
}
```

Another module can depend on `OrderManagement` because it is a type belonging to the API package of `order`.

Conversely, `OrderRepository` resides in `com.acme.shop.order.internal`. Even though this class must be declared `public` so that classes in other subpackages of the `order` module itself can use it, external modules still should not access it.

This is an important distinction between Java accessibility and architectural boundaries. Java allows a `public` class in a subpackage to be imported from another package. Spring Modulith can detect another module crossing that boundary when running architectural verification.

## 4. Named Interface: Intentionally Exposing an Additional Part of the API

Sometimes a module's API does not reside solely in the root package. For example, `order` might want to provide event types in `order.events` for other modules to subscribe to and handle. If left in its default state, that package remains an internal package.

We can expose that package using `@NamedInterface` in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

After this declaration, `order.events` becomes a named interface named `events`. Other modules can reference the types exposed in that package. For instance, `shipping` can use `OrderPlaced` to start the delivery workflow when an order is created.

Named interfaces provide two benefits:

- **Selective exposure:** a module can open a package for integration without exposing its entire internal implementation.
- **Naming the contract:** names like `events`, `spi`, or `api` express the purpose of the exposed API surface.

You should not mark every subpackage as a named interface just to make verification errors disappear. Every named interface should have clear consumers and a clear purpose. If another module needs access to an internal class, review the contract between the two modules before exposing that package.

## 5. Dependency Rules Make Boundaries Meaningful

A module can be neatly organized and still have tangled dependencies on other modules. In that case, splitting packages has not yet produced an easily changeable architecture.

Spring Modulith supports verifying dependency relationships. There are three fundamental rules to understand:

### Do Not Create Cycles Between Modules

Suppose `order` depends on `inventory`, `inventory` depends on `shipping`, and `shipping` calls back into `order`. We have a cycle. Changes in one module can ripple through many other modules and make testing or refactoring harder.

The goal is for the dependency graph between modules to be acyclic. If two parts need to exchange information, consider moving a small contract into an appropriate API or using application events to reduce direct coupling.

### Only Access Another Module's API

A module should only reference the root package or exposed named interfaces of another module. For example:

```java
// Valid with respect to boundaries: OrderManagement is in the API package.
import com.acme.shop.order.OrderManagement;

// Invalid with respect to boundaries: this is an internal implementation package.
import com.acme.shop.order.internal.OrderRepository;
```

The second example may still compile if the class is `public`, but it violates the architectural rules of a default closed module. Thus, successful compilation does not prove that modules depend on one another properly.

### Declare the List of Allowed Dependencies

If you want to more explicitly restrict which modules `order` is permitted to use, declare `allowedDependencies` on `order`'s package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

This declaration states that code in `order` is only allowed to depend on the `inventory` module among application modules. When you need to depend on a specific named interface, you can use the module name and interface name joined by `::`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: events"
)
package com.acme.shop.order;
```

Once an allowed list is declared, a dependency on a module not in the list will be treated as a violation. If `allowedDependencies` is not declared, the application can still be checked for cycles and internal package access; the allowed list is an additional layer of control.

## 6. Putting Architectural Verification into Tests

Module boundaries are only useful long-term when the development team can verify them after every change. `ApplicationModules` builds the model from the application class, while `verify()` enforces the architectural rules.

You can place a simple test in the test source set:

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

When run, Spring Modulith checks things such as:

- Whether modules form dependency cycles.
- Whether a module accesses an internal package of another module.
- Whether dependencies comply with declared `allowedDependencies`.

If a violation is detected, `verify()` throws an exception and the test fails. Placing this check in the CI pipeline helps the team catch boundary violations during development, rather than waiting until a large change becomes difficult to trace.

This check is a structural and dependency check based on compiled code; it does not turn modules into separate processes, nor is it a runtime security mechanism. The team still needs to design good APIs and keep architectural checks in the build process.

## 7. Some Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| Having an `order` directory means there is already an `order` module. | A directory is only where files are stored. Spring Modulith identifies modules from package structure and the module detection strategy. |
| Every subpackage of `order` is a separate module. | By default, subpackages belong to the `order` module and are internal. You can declare a nested application module when a nested boundary is genuinely needed. |
| A `public` class can be used by every module. | Java allows importing `public` classes, but Spring Modulith can still flag accessing an internal package as an architectural violation. |
| Named Interface is a way to give packages nice names. | A Named Interface is an API contract explicitly exposed to other modules. |
| Application module is synonymous with microservice. | A module is a logical boundary inside the application. It can still run in the same process and be deployed with the Spring Boot application. |
| Simply running the application successfully is enough. | An application can run even when modules depend on each other across improper boundaries. You need to run `ApplicationModules.verify()` to check the structure. |

Spring Modulith also supports advanced structures such as nested application modules, open modules, and custom module detection strategies. These are options for specific needs. For a new application, start with the default package model and only expand when there is a clear architectural reason. In particular, `OPEN` allows broader access to internal parts, so it is usually better suited for migrating legacy systems than for the strict encapsulation goal of a new design.

## 8. How to Decide Whether a Package Should Become a Module

Before creating another application module, ask yourself:

1. Does this package represent a business capability or a relatively independent responsibility?
2. Can you describe the API that the rest of the application needs to use?
3. Are there implementation parts that need to be kept hidden internally?
4. Which modules genuinely need to depend on it?
5. Can dependencies flow in one direction without creating cycles?

If a package merely groups a few shared technical classes without a clear business responsibility, turning it into a module can add unnecessary complexity to the architecture. Conversely, a capability such as `order`, `inventory`, or `customer` usually has good reason to become a module when it has its own API and rules of change.

Once a boundary is chosen, place API classes in the root package, keep implementation in subpackages, expose additional named interfaces when there are specific integration contracts, and declare allowed dependencies when tight control is needed. Finally, add `ApplicationModules.verify()` to tests so architectural decisions are enforced by automated checks.

## 9. Key Takeaways

An application module is not defined merely by a directory name. It is a functional unit with a **provided API, internal implementation, and rule-governed dependencies**. Spring Modulith uses package structure to identify that unit, uses the root package and `@NamedInterface` to define the API, and uses `ApplicationModules.verify()` to verify boundaries and dependency relationships.

When looking at a package like `com.acme.shop.order`, ask: “What business capability does this module own, what contracts does it expose, and what is it allowed to depend on?” Answering those three questions shows that you are designing an application module rather than just sorting files into a directory.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
