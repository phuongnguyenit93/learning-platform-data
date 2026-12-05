# From Code Organization to an In-Memory Module Model

In a Spring Boot application, we usually start organizing code with packages. Packages group related classes into the same area, making a project easier to search and maintain. However, a neat package tree does not automatically create a good modular architecture: one package can reach deep into another package's implementation, multiple packages can form circular dependencies, and business boundaries might exist only in the development team's minds.

Spring Modulith helps turn package organization into an architectural model that can be analyzed and verified. With the Spring Modulith module model, the goal is to identify business boundaries, define public APIs, make dependency relationships between packages visible, and establish rules to keep a modular monolith from losing its modularity as it grows.

The key transition is this: packages remain the physical structure in source code, while Spring Modulith reads that structure to build an in-memory module model. This model tells us which modules the application is divided into, which parts each module exposes, and which modules depend on which other modules.

## 1. A Package Is Code Organization; a Module Is an Architectural Boundary

A Java package is first and foremost a naming and class-organization mechanism. You can create `orders`, `catalog`, or `customers` packages, yet names alone do not stop code in `orders` from directly accessing an internal implementation class of `catalog`.

For example, a sales application has the following structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── CatalogQuery.java
│   └── internal
│       └── JpaCatalogRepository.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── customers
    ├── CustomerProfile.java
    └── internal
        └── CustomerRepository.java
~~~

Here, com.acme.shop is the application's root package, where the Spring Boot startup class resides. The direct subpackages catalog, orders, and customers are module candidates under Spring Modulith's default convention.

Each module represents a functional area of the application. For example:

- catalog is responsible for the product catalog.
- orders is responsible for orders.
- customers is responsible for customer profiles.

A module boundary carries architectural meaning: it helps us answer which parts belong to a module's responsibility, which parts other modules are permitted to use, and which dependencies must be controlled.

Spring Modulith does not infer business semantics solely from package names. The development team must still choose a sensible functional split. The framework uses package structure and additional declarations to recognize, represent, and then verify the boundaries the team has designed.

## 2. ApplicationModules Turns the Package Tree into an In-Memory Model

Spring Modulith provides the ApplicationModules class as the starting point for discovering an application's module model. We pass in the Spring Boot startup class:

~~~java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

This call instructs Spring Modulith to analyze the application starting from the package containing ShopApplication. By default convention, direct subpackages of the root package are recognized as application modules.

The result is an ApplicationModules object representing the set of modules in the application. Inside that model, each module is represented with corresponding information, such as module name, root package, exposed interfaces, and dependency relationships detected by the framework.

You can picture the process as follows:

~~~mermaid
flowchart TD
    A["Startup class ShopApplication"] --> B["Root package com.acme.shop"]
    B --> C["Discover direct subpackages"]
    C --> D["Module catalog"]
    C --> E["Module orders"]
    C --> F["Module customers"]
    D --> G["In-memory ApplicationModules model"]
    E --> G
    F --> G
~~~

This creates a shift from directory structure to architectural structure:

1. Packages tell us where classes reside.
2. Module detection conventions tell us which group of packages forms a module.
3. Module interface declarations tell us which parts are allowed to be used from the outside.
4. Dependency analysis tells us which modules reference which modules.

The in-memory model is the output of architectural analysis. It is not a dynamic module-loading mechanism, does not create a separate classloader per module, and does not turn each module into an independent process. The application can still run as a single unified Spring Boot application.

We can use this model in tests, architectural checks, or development-support tasks. As a result, module architecture becomes something that can be represented and verified in code rather than living only in design documents.

## 3. Each Module Has a Public Surface and an Internal Implementation

Identifying modules is only the first step. A useful boundary must also define where other modules are allowed to access.

By Spring Modulith's default convention, a module's root package forms the module's public API. Subpackages underneath are considered internal unless they are explicitly declared as a named interface.

For example:

~~~text
com.acme.shop
├── catalog
│   ├── CatalogQuery.java
│   ├── spi
│   │   └── CatalogLookup.java
│   └── internal
│       ├── JpaCatalogRepository.java
│       └── CatalogQueryImpl.java
└── orders
    └── PlaceOrder.java
~~~

In this structure:

- com.acme.shop.catalog is the root package of the catalog module.
- CatalogQuery sits directly in the root package, so it belongs to the module's default API.
- catalog.internal is an internal package, not intended for direct access by other modules.
- catalog.spi is a subpackage; if we want other modules to use it, we must intentionally expose this package.

Spring Modulith supports that via the @NamedInterface annotation. We can place the annotation in the package-info.java file of the package we want to expose:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.catalog.spi;
~~~

This declaration marks the catalog.spi package as a named interface named spi. When the module model is built, Spring Modulith recognizes this as an exposed part of the catalog module's API.

A named interface is useful when a module needs to expose multiple groups of contracts for different purposes. For example, a module might provide a main business API and an SPI interface for integration components. Naming helps readers recognize the purpose of each public surface.

Note the difference between these two cases:

~~~text
orders -> catalog.spi       Valid if catalog.spi is exposed
orders -> catalog.internal  Module boundary violation
~~~

If the orders module needs to look up products, it should depend on the contract exposed by the catalog module. It should not create a direct dependency on catalog's repository or data-persistence implementation classes. Consequently, the catalog module can change its persistence approach or internal organization without forcing orders to change alongside it.

A named interface does not automatically generate an API, does not make classes public in Java, and does not replace language-level access control. It provides architectural information so Spring Modulith understands which packages form the communication surface permitted between modules.

## 4. From Class References to the Module Dependency Graph

After identifying modules and public APIs, Spring Modulith can analyze references between classes to construct dependency relationships between modules.

Suppose:

- PlaceOrder in the orders module needs CatalogLookup exposed by the catalog module.
- A service in orders also needs CustomerProfile from the customers module.

The dependency model can be represented as follows:

~~~mermaid
flowchart LR
    Orders["orders"] --> Catalog["catalog"]
    Orders --> Customers["customers"]
~~~

The arrow goes from the consuming module to the module it depends on. Therefore, orders -> catalog means the orders module depends on the catalog module, not the reverse.

This graph helps the development team see the coupling structure across functional areas. As the number of modules grows, it can reveal problems that are hard to notice when reading individual packages alone:

- A module depending on too many other modules.
- Two modules depending on each other, forming a cycle.
- A module directly accessing another module's internal package.
- A change in an API potentially affecting many dependent modules.

Be clear about the scope of this analysis: dependency relationships reflect the references Spring Modulith detects in the code structure. It is not a trace of every function call at runtime, does not describe the execution sequence of a business flow, and does not automatically infer every hidden interaction via reflection, string-based class names, or external systems.

Therefore, the dependency graph is a very useful static architectural model, yet it still needs to be read alongside the business design and how the application actually operates.

## 5. Using the Model to Verify Architectural Rules

If the model only helps us observe without letting us check rules, the team still risks accidentally breaking boundaries in future changes. Spring Modulith lets you verify the model using the verify() method.

For example, we can write an architectural test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When the test runs, Spring Modulith analyzes the modules and checks default architectural rules, including issues such as:

- A module accessing another module's internal package.
- Modules forming a dependency cycle.

If a violation is detected, the verification step reports an error for the team to address. We can include this test in the build process so changes that break module boundaries are caught early.

For systems requiring tighter control, the team can declare allowed dependencies via module metadata, such as the allowedDependencies attribute in @ApplicationModule. Then the team can express a policy like: the orders module is only allowed to depend on explicitly permitted modules. Declaring policies helps constrain the dependency graph to the intended architecture, rather than only checking a few common structural errors.

Rules only have value when enforced regularly. Therefore, place architectural tests in the right spot in the project's test suite and ensure they run in CI.

## 6. Reading the Model in a Consistent Sequence

When approaching an unfamiliar application, we can read the Spring Modulith model in the following sequence:

1. **Find the root package.** Locate the @SpringBootApplication class and the package containing it.
2. **Identify modules.** List the direct subpackages and examine whether they reflect sensible business capability groupings.
3. **Determine public APIs.** Inspect classes in each module's root package and packages annotated with @NamedInterface.
4. **Examine dependencies.** Read relationships between modules, paying attention to arrow directions and unexpected dependencies.
5. **Verify rules.** Run ApplicationModules.of(...).verify() to detect boundary violations and dependency cycles.

This sequence also shows the role of each concept:

~~~mermaid
flowchart TD
    A["Package tree in source code"] --> B["Identify application modules"]
    B --> C["Define API and internal parts"]
    C --> D["Analyze dependencies"]
    D --> E["In-memory module model"]
    E --> F["Verify architecture"]
~~~

Each step adds a layer of information. Looking only at the package tree tells us how code is arranged. Having a module model tells us the functional boundaries. Having named interfaces tells us the exposed contracts. Having a dependency graph and verification lets us evaluate whether the current code adheres to the chosen architecture.

## 7. Things Not to Confuse

**A Spring Modulith module is not synonymous with a Maven or Gradle module.** An application can be divided into multiple Spring Modulith modules while still being compiled and deployed as a single unit. Splitting into separate build modules is a separate project-structure decision.

**A package with a business name is not necessarily a good boundary.** The framework recognizes modules from package structure, but the quality of boundaries depends on how the team splits responsibilities and designs contracts between functional areas.

**Java's public does not mean an exposed module API.** A Java class can be declared public while still residing in an internal package. Spring Modulith's module rules help verify how modules use those packages.

**A dependency graph is not a business workflow graph.** It shows which modules reference which modules based on code analysis. It does not fully describe the event chain, transactions, or call sequence in a use case.

**Having a model does not mean architecture protects itself.** The team must maintain rules, run tests, and resolve violations as code changes. Spring Modulith's value lies in turning architectural intent into something repeatedly verifiable.

## Conclusion

Spring Modulith starts from a Spring Boot application's package structure, identifies modules by convention, determines public API surfaces, analyzes dependency relationships, and captures that information in the in-memory ApplicationModules model. From this model, the team can verify module boundaries with verify() and add dependency rules aligned with the architecture.

Once you understand the transition from packages to the module model, you will see a modular monolith as a collection of functional areas with clear responsibilities, interfaces, and dependency relationships. That is the foundation for organizing code around business capabilities and keeping the architecture modular as the system grows.
