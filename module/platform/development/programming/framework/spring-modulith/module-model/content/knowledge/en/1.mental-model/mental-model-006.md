# How Does the Module Model Support Verification, Documentation, and Testing?

In a Spring Boot modular monolith application, packages only help organize source code; splitting packages alone does not ensure that business areas are truly independent. One module may accidentally call directly into another module's internal implementation classes, dependencies may form cycles, or architecture documentation may quickly go stale compared to code.

Spring Modulith addresses this problem by building an **application module model** — a model describing business modules, the API each module exposes, and the dependency relationships between them. The model is inferred from package structure and architectural declarations in source code. That same model can be used to verify architectural rules (*verification*), generate documentation (*documentation*), and scope tests (*testing*).

For `SPRING_MODULITH_MODULE_MODEL`, this is a crucial part of the module-model mindset: business boundaries must become information that can be verified and used throughout the development lifecycle, rather than existing only in diagrams or word-of-mouth conventions.

## 1. From Package Structure to the Application Module Model

Suppose a sales application has the root package `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    ├── package-info.java
    ├── InventoryManagement.java
    └── internal
        └── StockRepository.java
```

Under the default module detection convention, direct subpackages of the application package are application modules. In this example, `order` and `inventory` are two modules. Nested packages inside a module normally belong to that module; they do not automatically become independent business modules.

The module model contains architecturally meaningful information:

- **Module identity and boundaries:** which modules exist and which packages belong to which module.
- **Public interface:** which types of this module other modules are allowed to use.
- **Dependencies:** which modules are using types or APIs of which modules.
- **Declared dependency rules:** which modules or named interfaces a module is permitted to depend on.

In Spring Modulith, the `ApplicationModules` class is the entry point for creating the model from the Spring Boot application class:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules` represents the module structure that Spring Modulith discovers. From this object, we can request architectural verification or pass the model to the documentation generator. Thus, verification and documentation are both based on a single architectural description derived from code.

## 2. Verification: Turning Architectural Rules into Checkable Conditions

If architecture is only described in documentation, developers can inadvertently break module boundaries during a refactor. Verification helps detect such changes early, usually right in the test suite or CI pipeline.

### Module Model Violations That Can Be Detected

**Circular dependencies between modules.** For example, `order` calls `inventory`, while `inventory` directly calls `order`. The two modules no longer have a clear dependency direction. Dependency cycles increase coupling and make changing or testing individual modules harder.

**Access to internal implementation.** A module might try to use another module's repository, entity, or internal service. This turns implementation details into an implicit dependency. When the owning module changes its persistence or code organization, consuming modules can be affected as well.

**Violating the list of allowed dependencies.** When a module explicitly declares the modules or named interfaces it is permitted to use, Spring Modulith can check whether actual dependencies comply with that declaration.

These rules help answer practical questions: do modules depend on each other in the designed direction, are public APIs respected, and has a change accidentally introduced coupling between business areas?

### Verifying with `ApplicationModules.verify()`

You can create a simple architectural test:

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

When the module structure is valid, the test finishes normally. When violations are detected, `verify()` fails the test and reports architectural issues for the development team to resolve. Because this is a dependency-structure check, it does not need to launch full business flows like an end-to-end test.

Placing this check in the test suite ensures every pull request is checked against the same set of rules. If a change introduces a dependency cycle or accesses an internal package, CI can catch it before the change is integrated.

### Declaring Public Boundaries with Named Interfaces

By convention, types located directly in a module's root package can form an *unnamed interface*. Subpackages are normally treated as internal. When a specific part located in a subpackage needs to be exposed, you can annotate that package with `@NamedInterface`.

For example, the `inventory` module exposes the `api` package:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The `order` module can declare that it is only allowed to depend on the `api` named interface of the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.order;
```

The `inventory::api` notation specifies both the target module and the permitted interface. When `order` calls a class in an internal package of `inventory`, or depends on a module not on the allowed list, verification can report a violation.

Named Interfaces are especially useful when a module has multiple functional groups yet only wants to expose certain contracts. For instance, the `inventory` module can provide an API for ordering workflows while keeping repositories and stock-adjustment algorithms internal.

## 3. Documentation: Generating Documentation from the Model Instead of Drawing by Hand

Architecture diagrams are useful for onboarding, design reviews, and change-impact analysis. However, manually updated diagrams can stop reflecting the code after a few refactors. When documentation is generated from the application module model, the structure shown in documentation can be regenerated from the current state of source code.

Spring Modulith provides `Documenter` to generate architectural documentation from `ApplicationModules`:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

new Documenter(modules).writeDocumentation();
```

Depending on project version and configuration, generated documentation can include module relationship diagrams and more detailed views for each module. Diagrams help readers recognize:

- Which business modules the application is divided into.
- Which modules depend on which modules.
- Which interfaces serve as communication points between modules.
- Which notable internal components and relationships a module contains.

For example, if a diagram shows that `order` depends on `inventory`, readers can begin analyzing from the inventory contract that `order` uses. If an unexpected dependency appears in the diagram, the team can review the design or check whether code is mistakenly accessing internals.

### Bringing Documentation into the Development Workflow

A useful workflow is generating documentation from the same application class used in verification, then storing or publishing the output in a way suited to the project. When package structure, named interfaces, or dependencies change, documentation can be regenerated to reflect the new state.

Auto-generated documentation answers **what module structure the current code has** well. It does not by itself fully explain the business reasons why the team chose those boundaries. Therefore, descriptions of module goals, domain terminology, and key design decisions still need to be written clearly in the project's guide documentation.

## 4. Testing: Testing Behavior Within a Module's Scope

Verification checks dependency structure; testing checks behavior when code executes. The two complement each other. A module can fully obey architectural rules and still have business bugs, such as miscalculating inventory quantities or processing orders in the wrong state.

Spring Modulith provides `@ApplicationModuleTest` to write Spring Boot tests focused on a single application module. Rather than bootstrapping the entire application for every test, a test can target the module under test and the scope of dependent modules to include in the context.

For example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {

    @Test
    void createsAnOrder() {
        // Test the behavior of the order module.
    }
}
```

`@ApplicationModuleTest` limits the test context to module boundaries. This makes a test clearly express the business area it covers while reducing accidental reliance on the entire application.

### Choosing the Appropriate Bootstrap Scope

In module tests, the same Spring context scope is not always needed. Spring Modulith provides bootstrap modes to adjust the degree to which dependent modules are pulled into the test:

| Mode | Bootstrap Scope | When to Use |
|---|---|---|
| `STANDALONE` | Focused on the module under test | When testing a module with high isolation where external collaborators can be replaced or mocked |
| `DIRECT_DEPENDENCIES` | Includes the module's direct dependencies | When the behavior under test relies on modules that the current module calls directly |
| `ALL_DEPENDENCIES` | Includes dependencies reachable across multiple levels | When an integration scenario requires the full chain of dependent modules |

You can choose the mode directly on the annotation, for example:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderModuleIntegrationTests {
    // Integration tests for the order module.
}
```

Choose the smallest scope still sufficient for the behavior under test. The more focused a test is, the easier it usually is to understand failure causes and the less affected it is by unrelated changes. When multi-module interactions need to be tested, the bootstrap scope can be intentionally expanded.

### Testing Contracts and Interactions Between Modules

A helpful way to organize tests is to focus on the module's public API. For example, tests for `order` invoke the use cases the module provides and verify business outcomes. Tests should not need to directly access repositories or internal implementation classes of `inventory` to set up state.

For applications using domain events, Spring Modulith also provides support for testing event scenarios via `Scenario`. This approach helps simulate a triggering action, wait for events to be published or handled, and then verify results. It is useful when contracts between modules are expressed through events instead of synchronous calls.

The core point is that tests should go through the communication boundaries the architecture has exposed. If a consuming module's test has to know too much about the providing module's internal structure, that can be a sign that the API boundary is unclear or the test is tightly coupled to implementation details.

## 5. How Do the Three Capabilities Work Together?

Verification, documentation, and testing share the application module model yet answer three different sets of questions:

| Capability | Primary Question | Evidence Produced |
|---|---|---|
| Verification | Does the code structure comply with boundaries and dependency rules? | Check results, list of violations, or failed tests |
| Documentation | Which modules currently exist in the application and how do they relate? | Module structure diagrams and documentation generated from the model |
| Testing | Are the behavior of each module and interactions via APIs/events correct? | Results of module and integration tests |

You can picture the usage flow as follows:

```mermaid
flowchart TD
    A[Packages, classes, and architectural declarations] --> B[ApplicationModules]
    B --> C[Verification\nApplicationModules.verify]
    B --> D[Documentation\nDocumenter]
    B --> E[Module testing\nApplicationModuleTest]
    C --> F[Architectural violation feedback]
    D --> G[Module diagrams and documentation]
    E --> H[Behavior feedback]
```

When packages or dependency relationships change, the model can be rebuilt from code. Verification confirms whether changes preserve the rules; documentation shows the new structure; module tests check behavior after changes. The three outputs form different perspectives on the same architecture.

## 6. Organizing Checks in CI

A pipeline for a modular monolith can combine the following steps:

1. **Run unit tests:** check business rules at a small scope.
2. **Run module tests:** check each module's behavior and necessary interactions via APIs or events.
3. **Run architecture verification:** call `ApplicationModules.of(ShopApplication.class).verify()` to detect circular dependencies, internal access, and violations of declared rules.
4. **Generate architecture documentation:** run `Documenter` to regenerate diagrams from the current structure.
5. **Store outputs appropriately:** retain test logs and generated documentation as build artifacts or update the project's documentation repository.

The exact order can vary based on runtime and build organization. What matters is that verification is executed automatically and documentation has a clear regeneration process when the architecture changes.

## 7. Limitations to Understand Clearly

The application module model is a source-code-level model of structure and dependencies. It does not by itself prove that business workflows are correct, data is always consistent, performance meets requirements, or all runtime scenarios are safe. Those require unit tests, integration tests, performance tests, and other appropriate measures.

Similarly, auto-generated diagrams reflect what Spring Modulith identifies from code and configuration. Diagrams cannot replace explanations of business context or the team's architectural decisions. If module boundaries were placed poorly from the start, verification can still confirm that code complies with a suboptimal design.

Therefore, view the module model as a tool to clarify and uphold architectural decisions. The team must still choose boundaries around business capabilities, define meaningful APIs, write tests for critical behaviors, and examine reported violations rather than merely trying to make the pipeline green.

## Conclusion

Spring Modulith turns module structure into a model usable throughout development. `ApplicationModules.verify()` checks architectural rules; `Documenter` creates documentation and diagrams from actual structure; `@ApplicationModuleTest` helps test behavior within a module's scope and required dependencies. When these three capabilities are integrated into development workflows and CI, business boundaries become easier to verify, communicate, and maintain as the application scales.
