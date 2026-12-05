# What part of a Spring Boot application does Spring Modulith model?

This lesson belongs to the **Mental Model** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. The module aims to teach Spring Modulith's module model for defining business boundaries, public APIs, and dependencies between packages in a Spring Boot application. The central question is: what collection of parts does Spring Modulith view an application as, and how does that model help us control architecture?

## Core Answer

Spring Modulith models a Spring Boot application as **application modules with clear package boundaries and dependency relationships between them**.

Each module typically represents a business capability, such as orders, inventory, customers, or payments. The model captures:

- Which package a module resides in and which Java types it comprises.
- Which parts of a module are exposed for other modules to use.
- Which modules a module depends on.
- Which dependency rules are allowed or violated.

You can think of the model as a directed graph: each application module is a node, and one module using a type provided by another module creates a dependency relationship. Public boundaries determine whether that edge is valid.

This is a package-level architectural model within **a single application**. Spring Modulith does not automatically turn packages into independent processes, does not split the application into microservices, and does not decide business boundaries on behalf of the development team.

## 1. Starting Point: The Root Package of the Spring Boot Application

Spring Modulith uses the package containing the Spring Boot application configuration class as the starting point for discovering application modules. Typically, this is the package containing the class annotated with **@SpringBootApplication**.

For example, a sales application has the following structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── StockQuery.java
│   └── api
│       └── StockAvailability.java
├── customer
│   └── CustomerProfile.java
└── payment
    └── PaymentService.java
~~~

If **ShopApplication** resides in the **com.acme.shop** package, direct subpackages such as **order**, **inventory**, **customer**, and **payment** are application module candidates. Deeper subpackages belong to the internal structure of the corresponding module; they do not automatically become top-level sibling modules just by having their own directory.

You can instruct Spring Modulith to build the model from the application class:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

The argument is the application class serving as the discovery anchor. Therefore, choosing the right application class and organizing packages beneath it are important prerequisites. If part of the code sits outside the root package tree, do not assume it will be recognized as a module of the application.

Module names are inferred from the package structure. Consequently, packages are part of architectural design, not just a convenient place to put files.

## 2. An Application Module Represents a Business Boundary

An application module should group components that jointly serve a single area of business responsibility. For example:

- **order** manages the order lifecycle.
- **inventory** manages stock levels and reservation capability.
- **customer** manages customer profiles.
- **payment** handles payment business logic.

This boundary helps answer two key design questions:

1. Which components belong to the same area of responsibility?
2. What do components in other modules need to know in order to collaborate with that area?

A module is not synonymous with a Maven module or a Gradle subproject. Multiple application modules can coexist in a single build project and run together in a single Spring Boot process. Splitting packages into application modules creates source-level architectural boundaries; splitting them into separate projects or independently deployable services is a separate decision.

A module usually has internal components such as services, repositories, entities, adapters, and helper classes. Not every one of those classes should become part of the API for other modules.

## 3. Public API and Internal Parts of a Module

A module boundary is only useful when we define which parts the outside is permitted to use.

By default convention, a module's root package is the module's public API. For example, types placed in **com.acme.shop.order** can be referenced by other modules as the default interface. Subpackages such as **com.acme.shop.order.internal** belong to the internal implementation and should not be accessed directly by other modules.

If you need to expose an additional part located in a subpackage, Spring Modulith supports **named interfaces**. You mark that package with the **@NamedInterface** annotation in the **package-info.java** file.

For example, the inventory module wants to expose an interface named **api**:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
~~~

A type provided through this package can be used by the order module:

~~~java
package com.acme.shop.inventory.api;

public interface StockAvailability {

    boolean hasAvailableStock(String productId, int quantity);
}
~~~

The order module calls through the exposed interface:

~~~java
package com.acme.shop.order;

import com.acme.shop.inventory.api.StockAvailability;

public class OrderManagement {

    private final StockAvailability stockAvailability;

    public OrderManagement(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public boolean canPlaceOrder(String productId, int quantity) {
        return stockAvailability.hasAvailableStock(productId, quantity);
    }
}
~~~

The key point is that the order module depends on the contract exposed by the inventory module. It does not need to know which internal repository, entity, or algorithm the inventory module uses to calculate stock.

A named interface helps clearly describe the purpose of the exposed API surface. A module can expose multiple named interfaces if it has different groups of contracts intended for different consumers.

## 4. Dependency Relationships Between Modules

When a type in module A references a type belonging to module B, the model can record that module A depends on module B. This relationship is directed: if **order** uses the API of **inventory**, we have the dependency **order → inventory**; that does not automatically allow **inventory** to depend back on **order**.

An easy-to-understand dependency graph typically has the following characteristics:

- Dependencies flow in a clear direction of business responsibility.
- Modules use the exposed APIs of other modules.
- Modules do not form dependency cycles.
- Allowed dependencies can be declared explicitly so readers understand the architectural intent.

You can use **@ApplicationModule** in a module's **package-info.java** to declare allowed dependencies. For example, the order module is allowed to use the **api** named interface of inventory and the default API of customer:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::api", "customer"}
)
package com.acme.shop.order;
~~~

The name **inventory::api** denotes the **api** named interface of the **inventory** module. The name **customer** denotes the default API of the customer module. The specific declaration must match the actual module and named interface names in the application.

Declaring the list of allowed dependencies makes architectural intent explicit. When the order module starts using an internal package of inventory or depends on a module that has not been allowed, architectural verification can detect that deviation.

## 5. How Does Spring Modulith Verify the Model?

A model only has practical value when the development team can check it regularly. Spring Modulith provides **ApplicationModules.verify()** to verify the modeled module structure rules.

A JUnit test can be written as follows:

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

Placing this check in the test suite run in CI helps catch changes that break module boundaries during development. For example:

- A module directly references a type belonging to another module's internal package.
- A module introduces a dependency not allowed by configuration.
- Modules form a dependency cycle.

When verification fails, treat it as a signal to review the dependency direction or the public contract. You can move the needed type into an appropriate API, create an intentional named interface, change the collaboration direction between modules, or adjust the allowed rules if that dependency genuinely belongs to the design.

**verify()** checks the architectural rules represented by the Spring Modulith model. It does not prove that every business boundary is right, that the API is well-designed, or that the entire system is free of business bugs. The quality of the result still depends on how the team organizes packages and declares contracts.

## 6. What This Model Does Not Decide on Its Own

To avoid misplaced expectations, distinguish the application module model from several related concepts:

| Concept | What does Spring Modulith model? |
|---|---|
| Application module | A functional part of the application identified through package structure and module conventions. |
| Public API | Types in the root package and exposed named interfaces. |
| Module dependency | Usage relationships between modules, which can be checked against declared dependency rules. |
| Maven/Gradle module | A configuration and build unit of the build system; not identical to an application module. |
| Microservice | A unit with independent deployment and operational boundaries; an application module does not automatically become a microservice. |
| Right business boundaries | Design decisions requiring domain knowledge and team judgment; the tool cannot fully infer them on its own. |

A package can be named **payment** and still contain responsibilities that do not belong to payments. Conversely, multiple packages might be mixing different business capabilities together. Spring Modulith helps clarify and verify the structure the team has chosen; it cannot replace domain analysis.

Similarly, a class having the **public** modifier in Java does not mean every module should depend on that class. The architectural API is determined by Spring Modulith's package conventions and named interfaces. Therefore, keep internal parts in the appropriate packages and only expose the contracts that other modules actually need.

## 7. How to Use the Model When Designing an Application

You can apply the model following a short workflow:

1. **Identify business capabilities.** Divide the application into parts with easily explainable responsibilities, such as orders, inventory, and customers.
2. **Organize packages by module.** Place module packages directly beneath the application's root package.
3. **Choose the public API.** Place stable contracts in the root package or create named interfaces for groups of contracts that need to be exposed.
4. **Orient dependencies.** Have consuming modules depend on contracts of providing modules, avoiding references to implementation details.
5. **Declare rules and verify.** Use **@ApplicationModule** when you need to restrict dependencies and call **verify()** in architectural tests.
6. **Adjust as business needs evolve.** When a module accumulates too many responsibilities or multiple modules become tightly coupled, revisit boundaries and contracts.

For example, if **order** needs to check stock, it can depend on **StockAvailability** exposed by **inventory**. If **inventory** also needs to call **OrderManagement** directly to report stock changes, the dependency graph could form a cycle. In that case, the team should revisit the collaboration approach: identify the owner of the appropriate event or contract, then reorganize the dependency direction so modules do not need to know each other's internal details.

## Key Takeaways

Spring Modulith models **the internal modular structure of a Spring Boot application**: modules are identified from packages, public APIs define the communication surface, and inter-module references form the dependency graph. **ApplicationModules** enables discovering the model, while **verify()** helps verify the established architectural rules.

When reading a Spring Modulith application, ask in turn: which module is responsible for this business capability, which contracts does that module expose, and in which direction do other modules depend on it? Answering these three questions means you have grasped the core of what the Spring Modulith model represents.
