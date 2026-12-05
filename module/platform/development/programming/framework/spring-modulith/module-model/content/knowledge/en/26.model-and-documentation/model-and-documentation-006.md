# Diagrams Do Not Replace Access Contracts

Module diagrams help teams visualize application structure, modules, and the dependency relationships between them. Spring Modulith can generate these diagrams from the `ApplicationModules` model using `Documenter`. However, a diagram is documentation describing the structure discovered at generation time; it does not define which packages may be accessed or prevent source code from introducing new dependencies.

Access contracts must be expressed in package structure and module metadata, such as the default API package, `@NamedInterface`, and `@ApplicationModule(allowedDependencies = …)`. The `ApplicationModules.verify()` check is the step that verifies whether the source code obeys those rules. This lesson explains how to combine diagrams, access contracts, and architecture checks so documentation always remains meaningful to developers.

## 1. What Questions Do Module Diagrams Answer?

A modular monolith application can contain many business modules such as `order`, `inventory`, `billing`, and `notification`. As the number of modules grows, simply reading packages or tracing `import` statements becomes difficult. An overview diagram helps answer these questions:

- Which modules currently exist in the application?
- Which module depends on which module?
- Which modules does a specific module directly depend on?
- Which Spring components, aggregate roots, published or listened events, and configurations belong to that module?

Spring Modulith provides `Documenter` to generate documentation based on the `ApplicationModules` model. Depending on options, documentation can include:

- A C4-style component diagram for the entire application.
- Individual component diagrams for each module and the modules it directly depends on.
- A tabular Module Canvas summarizing notable module components such as exposed Spring beans, aggregate roots, published and listened events, and configuration properties.
- An aggregating AsciiDoc document linking the generated diagrams and canvases.

Diagrams help readers understand module-level relationships. The Module Canvas adds information about internal components. Both are useful for onboarding, architecture reviews, and discussing structural changes.

Note that the list of published events in the Module Canvas requires event types to be recognized via jMolecules conventions, such as annotating with `@DomainEvent` or implementing `DomainEvent`. The list of listened events is inferred from listeners recognized by Spring Modulith, such as methods annotated with `@EventListener`, `@TransactionalEventListener`, or beans implementing `ApplicationListener`. Thus, the Canvas is a summary based on metadata and structures recognized by the tool; it is no substitute for reading business logic code.

## 2. Generating Documentation with `Documenter`

To use `Documenter`, the project needs the corresponding Spring Modulith documentation dependency, typically `spring-modulith-docs`, with a version compatible with the Spring Modulith version in use. It can be invoked in a documentation test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules).writeDocumentation();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application's packages. Calling `verify()` checks architectural constraints before the team emits documentation. Then, `writeDocumentation()` generates the default documentation suite, including the overview diagram, per-module diagrams, and Module Canvases.

If you only need component diagrams, you can call the specific methods:

```java
new Documenter(modules)
        .writeModulesAsPlantUml()
        .writeIndividualModulesAsPlantUml();
```

If you want to generate Module Canvases separately:

```java
new Documenter(modules).writeModuleCanvases();
```

Under default settings, `Documenter` writes output into the `spring-modulith-docs` directory inside the project's build directory. Check your project's Spring Modulith version to choose the right API and dependency; documentation methods and options may be added across versions.

## 3. Customizing Diagram Style

Spring Modulith supports both C4 and UML styles for component diagrams. If the team prefers traditional UML, you can configure `DiagramOptions`:

```java
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

var options = DiagramOptions.defaults()
        .withStyle(DiagramStyle.UML);

new Documenter(modules)
        .writeModulesAsPlantUml(options)
        .writeIndividualModulesAsPlantUml(options);
```

Choose a presentation style suited to your readers and team documentation conventions. C4 can be more approachable when presenting module architecture at a high level; UML component diagrams fit teams accustomed to standard component and dependency notation. Changing the diagram style only changes how the model is presented.

## 4. Diagrams Show Dependencies, Not Access Permissions

Suppose a diagram shows `inventory` depending on `order`. The arrow indicates that the model detected a dependency relationship. It does not by itself fully answer these questions:

- Is `inventory` allowed to access every package of `order` or only part of its API?
- Is `inventory` also permitted to depend on `billing`?
- Did a code change accidentally import a type from `order.internal`?
- Does a new dependency violate the agreed dependency direction?

Those questions belong to the module's access contract. In Spring Modulith, a module's root package is the default API package. Subpackages are treated as internal to other modules unless explicitly exposed via a named interface or the module is declared open. Teams can restrict which modules a module may depend on using `allowedDependencies`.

Therefore, a diagram can help readers spot a notable relationship, but rules allowing or forbidding relationships must live in module metadata and be verified automatically.

## 5. Declaring Named Interfaces to Expose Part of an API

Suppose module `order` wants to expose an SPI in package `order.spi`, while keeping other implementation packages internal. Declare a named interface in that package's `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

Public types in `com.acme.shop.order.spi` become part of the named interface `spi` that other modules can reference. For example, `OrderLookup` is a contract belonging to the SPI:

```java
package com.acme.shop.order.spi;

import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {

    Optional<OrderSummary> findById(UUID orderId);
}
```

Module `inventory` can restrict its dependency strictly to this named interface via `@ApplicationModule` on its root package:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order::spi"
)
package com.acme.shop.inventory;
```

The `order::spi` notation means module `inventory` is permitted to reference the `spi` named interface of module `order`. If `inventory` also needs the API in `order`'s root package, declare both dependencies explicitly according to project rules. Do not broaden access permissions just because a diagram already shows a relationship between the two modules.

A named interface is a real package-level contract. Diagrams can help explain relationships, while `@NamedInterface` and `allowedDependencies` declarations define the exposed API surface and permitted dependency directions.

## 6. Restricting a Module's Dependencies

If module `inventory` is only allowed to depend on `order` and `catalog`, the team can declare:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"order", "catalog"}
)
package com.acme.shop.inventory;
```

When a module declares `allowedDependencies`, dependencies on other modules outside the allowed list are rejected during verification. If `allowedDependencies` is not declared, Spring Modulith still checks API package access and default structural constraints; omitting the list does not turn internal packages into public API.

To keep contracts stable, limit the list according to genuine business needs. When a new dependency appears, the team should evaluate whether it is a necessary relationship or a sign that the module knows too much about another module.

## 7. Using `verify()` to Turn Contracts into Automated Checks

Diagrams and annotations are only useful when code changes are checked against declared rules. Spring Modulith provides `ApplicationModules.verify()` to validate at least the following constraint groups:

- The dependency graph between application modules has no cycles.
- Modules only reference types belonging to permitted API packages; references to internal packages of other modules are rejected, unless the module is declared open.
- If a module declares `allowedDependencies`, dependencies must fall within the allowed list.

Create an architecture test and run it in CI:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleAccessShouldRespectTheDeclaredContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If a class in `inventory` imports `com.acme.shop.order.internal.OrderRepository`, the test can report a violation because the module is accessing an internal package. If `inventory` references a module not listed in `allowedDependencies`, the test also reports a violation. In that case, the team must fix the dependency or adjust the module contract after reviewing the architectural decision.

`verify()` throws an exception when violations are found, failing the test so CI can block the change. This is enforcement at the architecture-test level; the diagram itself cannot block an `import` statement at compile time.

## 8. Reading Diagrams Alongside Access Contracts

When reviewing a change, read diagrams and metadata in order:

1. Identify the source and target modules of each dependency on the diagram.
2. Check whether the source module declares `allowedDependencies`.
3. Determine whether the referenced type belongs to the root package, a named interface, or an internal package.
4. Run `ApplicationModules.verify()` to check whether actual dependencies comply with the rules.
5. Regenerate documentation after structural changes and update diagrams in the project's developer docs.

For example, the diagram shows `inventory → order`. If `inventory` is only allowed to access `order::spi`, an import of `order.spi.OrderLookup` is compliant. An import of `order.internal.OrderRepository` violates the contract even though the overview diagram still displays the same `inventory → order` arrow.

```mermaid
flowchart TD
    A[Read dependency on diagram] --> B[Check allowedDependencies]
    B --> C[Check referenced package or named interface]
    C --> D[Run ApplicationModules.verify()]
    D --> E{Contract respected?}
    E -->|Yes| F[Update diagram documentation]
    E -->|No| G[Fix code or review contract]
    G --> D
```

## 9. Keeping Documentation Synchronized with Code

Diagrams are generated from the module model at the time `Documenter` runs. If the team renames packages, adds modules, declares named interfaces, or adds dependencies, older diagrams may no longer reflect the current structure.

A suitable documentation workflow can include:

- Running architecture tests to verify access contracts.
- Regenerating component diagrams and Module Canvases when module structures change.
- Reviewing PlantUML or AsciiDoc diffs alongside source code changes.
- Storing generated documentation in an agreed location where developers can easily find it.
- Adding documentation generation to the build or CI documentation pipeline when the project requires continuously up-to-date docs.

Do not treat an unchanged diagram as proof that access contracts have not changed. Switching an import from one package to another within the same module dependency can violate a contract while the overview diagram looks identical. Always run architecture checks after source code changes.

## 10. Common Misconceptions

| Misconception | Consequence | Accurate understanding |
|---|---|---|
| An arrow on the diagram means the module can access any type in the target module | Can lead to importing internal packages | Check API packages, named interfaces, and `allowedDependencies`. |
| No arrow on the diagram means the code definitely has no dependency | Can misread or rely on stale documentation | Regenerate diagrams from `ApplicationModules` and run `verify()`. |
| Generating documentation alone verifies the architecture | Invalid dependencies can still appear in the documented model | Call `verify()` in tests to fail the build on violations. |
| Java `public` equals module public API | Public types in subpackages may still be internal | Use the root package or `@NamedInterface` to define module APIs. |
| `allowedDependencies` exposes every package of the target module | Callers may reference excessive internal details | Use `module::namedInterface` syntax when only one named interface is needed. |
| Documentation generated once remains valid indefinitely | Diagrams quickly become outdated | Regenerate and review diffs when structure changes. |

## 11. Takeaways When Designing Architecture Documentation

`Documenter` helps produce readable visuals of existing modules and dependencies. Access contracts are defined via package boundaries, named interfaces, and `allowedDependencies`. `ApplicationModules.verify()` checks whether the code complies with those contracts.

Use all three in the same workflow: diagrams for communication, metadata for declaring access permissions, and architecture tests for catching violations. That way, documentation explains the structure while contracts stay enforced as code evolves.

## References

- [Spring Modulith – Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith – Fundamentals: Application Modules, Named Interfaces and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc – Documenter](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith Javadoc – ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
