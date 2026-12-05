# Identifiers in Documentation and Diagrams

In Spring Modulith, an application module has a logical name for architectural components to reference it and a display name for human readers in documentation. These two values serve different purposes. `id` is the module's logical identifier; `displayName` is a human-readable label used for display and documentation.

Clearly distinguishing these two values helps the team keep architectural references stable when packages change, while producing diagrams with easy-to-understand business names. This lesson covers how to set identifiers with `@ApplicationModule`, how Spring Modulith generates default names, how to use identifiers in dependencies, and how to generate documentation and diagrams with `Documenter`.

## Objectives

After this lesson, you will be able to:

- Distinguish the logical identifier from the display name of an application module.
- Explain how Spring Modulith derives default module names from packages.
- Declare `id` and `displayName` in `@ApplicationModule`.
- Use identifiers in `allowedDependencies` and shared module configurations.
- Avoid name collisions when an application has multiple root packages.
- Generate component diagrams, PlantUML diagrams, and module canvases using `Documenter`.
- Maintain consistent module names across source code, configuration, and architectural documentation.

## Three Concepts to Distinguish

A module can be identified by package, referenced by identifier, and presented by display name.

| Concept | Meaning | Example |
|---|---|---|
| Base package | Root package defining the module's source code scope | `com.acme.orders` |
| Module identifier (`id`) | Logical name used to identify and reference the module | `order-management` |
| Display name | Reader-friendly name in documentation and visual displays | `Order Management` |

Relationship among the three concepts:

```mermaid
flowchart TD
    Package[Base package: com.acme.orders]
    Identifier[Logical identifier: order-management]
    Display[Display name: Order Management]
    Docs[Documentation and diagrams]
    Package --> Identifier
    Identifier --> Display
    Display --> Docs
```

The base package determines where the module resides in the codebase. The identifier helps Spring Modulith and architectural configurations reference the module logically. The display name helps readers understand the module's role without having to infer it from package names.

## How Are Default Identifiers Generated?

With the default package structure, Spring Modulith discovers modules from sub-packages of the application package. The default identifier is taken from the package name segment beneath Modulith's root package.

For example, if the root package is `com.acme`:

```text
com.acme
├── orders
├── inventory
└── customer
```

The corresponding default identifiers are `orders`, `inventory`, and `customer`.

If a module is nested deeper, the module name may consist of multiple segments. For example, when scanning from `com.acme`, a module at `com.acme.sales.orders` has the default name `sales.orders`.

When a separate logical name is not needed, using the default name reduces the metadata you have to maintain. However, the default name is tied to the package structure. If you rename the package or move the module to another namespace, the default identifier may change accordingly.

## Setting Identifiers and Display Names with `@ApplicationModule`

You can customize metadata in the module's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order-management",
    displayName = "Order Management"
)
package com.acme.orders;
```

In this example:

- `id = "order-management"` is the logical name used when referencing the module.
- `displayName = "Order Management"` is the friendly name for documentation and display.
- `com.acme.orders` remains the module's base package.

Setting an explicit `id` is useful when you want to keep the logical name stable across a package rename. Changing `com.acme.orders` to `com.acme.sales.order` does not force changing `order-management` if the team keeps the annotation and the module still represents the same capability.

`id` does not replace module detection rules and does not change the package containing the source code. It only identifies the already discovered module. `displayName` likewise does not alter dependency rules; it only changes how the module is described to readers.

## Using Identifiers in Dependency Configuration

Other modules can use the logical identifier in `allowedDependencies`. For example, the `shipping` module needs to use the API of `order-management`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order-management"
)
package com.acme.shipping;
```

If the dependency is only allowed through a named interface, append the interface name after the `::` delimiter:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order-management :: events"
)
package com.acme.shipping;
```

In this case, `order-management` is the module identifier; `events` is the named interface name exposed by the module. The `::` delimiter separates the module name and the named interface name. Therefore, the value of `@ApplicationModule(id = ...)` must not contain the `::` sequence.

The identifier is also used in the `sharedModules` configuration of `@Modulithic` or `@Modulith` to declare modules that are always included during bootstrap. When changing an identifier, find and update the corresponding logical references, such as `allowedDependencies` and `sharedModules`.

Do not use `displayName` in `allowedDependencies`. A display name may contain spaces, uppercase letters, or be translated into another language; it is not a module reference key.

## Rules for Maintainable Identifiers

An identifier should be short, stable, and meaningful within the architectural scope. Some practical rules:

- Prefer lowercase letters and hyphens or a consistent project naming convention, such as `order-management`, `inventory`.
- Avoid putting team names, personal names, versions, or implementation technologies into identifiers if they are not part of the business identity.
- Do not include `::`, as this symbol is reserved for named interface reference syntax.
- Ensure identifiers do not collide within the same Modulith model.
- Only change an identifier when the module's logical meaning truly changes or the team deliberately performs a controlled rename.

For example, `order-management` is usually more stable than `order-service-v2` if the module remains responsible for the order lifecycle. A name like `jpa-orders` ties the module identifier to a persistence choice that may change.

The identifier does not have to match the package name. However, if the package name and identifier diverge significantly, document the convention so new team members can look it up easily.

## When There Are Multiple Root Packages

An application can use `@Modulithic(additionalPackages = …)` to discover modules from multiple root packages. In that case, two different roots might both have sub-packages named `common`, `api`, or `orders`. Default local module names can collide.

You can instruct Spring Modulith to use fully qualified module names with `useFullyQualifiedModuleNames = true`:

```java
@SpringBootApplication
@org.springframework.modulith.Modulithic(
    additionalPackages = "com.acme.integration",
    useFullyQualifiedModuleNames = true
)
class Application {}
```

With this setting, default names use the full package instead of only the local name segment beneath each root. This approach is helpful when additional root packages contain modules with colliding local names.

If you want short, stable logical names, you can set an explicit `id` for each module, provided the identifiers do not collide. Standardize one strategy across the entire application; avoid letting some modules use fully qualified package names, some use local names, and some use business names without a convention.

## Distinguishing `id` and `displayName` in Source Code

Spring Modulith provides `ApplicationModule.getIdentifier()` to get the logical identifier and `ApplicationModule.getDisplayName()` to get the display name. You can inspect both values alongside the base package when iterating over the model:

```java
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(Application.class);

modules.forEach(module -> System.out.printf(
    "id=%s, displayName=%s, package=%s%n",
    module.getIdentifier(),
    module.getDisplayName(),
    module.getBasePackage().getName()
));
```

`ApplicationModuleIdentifier` is the value type representing a logical identifier. The `ApplicationModule.getIdentifier()` API has existed since Spring Modulith 1.3. When integrating with older versions, check the API of that specific version instead of assuming all current methods are available.

## Generating Documentation and Diagrams with `Documenter`

Spring Modulith provides `Documenter` to generate documentation from the `ApplicationModules` model. `writeDocumentation()` generates:

- An overview component diagram for all application modules.
- Individual component diagrams for each module, showing related modules according to the default configuration.
- A Module Canvas for each module.

Example:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentation {

    void generate() {
        var modules = ApplicationModules.of(Application.class);

        new Documenter(modules).writeDocumentation();
    }
}
```

`Documenter` belongs to the `spring-modulith-docs` artifact, typically declared in test scope since documentation generation is part of the build or architecture check process. The default constructor writes output to the `spring-modulith-docs` directory.

To generate only the overview PlantUML diagram:

```java
new Documenter(ApplicationModules.of(Application.class))
    .writeModulesAsPlantUml();
```

To generate individual diagrams for each module:

```java
new Documenter(ApplicationModules.of(Application.class))
    .writeIndividualModulesAsPlantUml();
```

The display name is configured via `@ApplicationModule(displayName = …)` to make documentation more readable. If a display name is not declared, `Documenter.DiagramOptions` also lets you customize the default display name for diagrams:

```java
var options = Documenter.DiagramOptions.defaults()
    .withDefaultDisplayName(module -> module.getIdentifier().toString());

new Documenter(ApplicationModules.of(Application.class))
    .writeModulesAsPlantUml(options);
```

`withDefaultDisplayName(…)` provides a way to set the default label for a module when generating diagrams. If a module already has a `displayName`, that metadata is the right place to maintain a consistent business name across documentation types.

## Example: Synchronizing Names Across Packages, Identifiers, and Documentation

Suppose an e-commerce application has the following structure:

```text
com.acme
├── Application.java
├── orders
│   ├── package-info.java
│   └── internal
├── inventory
│   ├── package-info.java
│   └── internal
└── shipping
    ├── package-info.java
    └── internal
```

Metadata of `orders`:

```java
@ApplicationModule(
    id = "order-management",
    displayName = "Order Management"
)
package com.acme.orders;
```

Metadata of `inventory`:

```java
@ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.acme.inventory;
```

Metadata of `shipping`:

```java
@ApplicationModule(
    id = "shipping",
    displayName = "Shipping"
)
package com.acme.shipping;
```

`shipping` declares dependencies using identifiers:

```java
@ApplicationModule(
    id = "shipping",
    displayName = "Shipping",
    allowedDependencies = { "order-management", "inventory" }
)
package com.acme.shipping;
```

In this configuration, `order-management` is the logical key to reference the orders module; `Order Management` is the label appearing in documentation. If the `com.acme.orders` package is moved to `com.acme.sales.orders` while keeping the identifier unchanged, consuming modules do not have to change their dependencies just because of the package refactoring. The team still needs to run architecture verification to confirm modules are discovered properly.

When generating component diagrams, readers can see the business labels `Order Management`, `Inventory Management`, and `Shipping`, while source code and configuration continue using stable identifiers.

## Checking Consistency of Identifiers and Documentation

Before merging metadata to the main branch, review:

1. Each module has a unique identifier in the application model.
2. Identifiers do not contain `::` and do not change solely because of a display name rename.
3. `allowedDependencies` and `sharedModules` reference the exact identifier, not the display name.
4. `displayName` is short, business-meaningful, and consistent across modules.
5. If there are multiple root packages, the strategy for local names, fully qualified names, or explicit identifiers is standardized.
6. Documentation and diagrams are generated from the same `ApplicationModules` configuration used by architecture tests.
7. When changing an identifier, the team updates all references and checks related module configurations.

Regenerate documentation after changing `id`, `displayName`, base packages, or dependencies. If diagrams are committed to the repository, update them alongside the architectural change so documentation does not describe an outdated model.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `displayName` in `allowedDependencies` | Spring Modulith does not find a module by that display label | Use the logical identifier |
| Changing `id` arbitrarily | Dependency references and shared module configurations may break | Treat the identifier as a stable architectural key |
| Putting `::` in `id` | Conflicts with named interface reference syntax | Use an identifier without this delimiter |
| Using full packages in some places and local names in others | Configuration is hard to read and prone to wrong references | Standardize `useFullyQualifiedModuleNames` or set explicit ids |
| Naming display names after technology like `JPA Orders` | Documentation quickly becomes outdated when implementation changes | Name after business capability |
| Not regenerating diagrams after changing metadata | Diagrams and source code describe two different states | Include the documentation generation step in the appropriate build workflow |

## Self-Assessment Exercise

An application has two root packages: `com.acme.sales` and `com.acme.support`. Both have a child module named `common`. The team wants the module names in documentation to be `Sales Shared` and `Support Shared`, while other modules need to reference them with short, stable logical names.

Propose:

1. Identifiers and display names for the two `common` modules.
2. How to avoid default name collisions between the two root packages.
3. How to declare a dependency from another module to one of the two modules.
4. Why shouldn't a display name (such as a spaced or localized label) be used in `allowedDependencies`?
5. How to regenerate component diagrams and module canvases after changing metadata.

One design approach is to set two distinct identifiers, such as `sales-common` and `support-common`, with the corresponding display names. If you want to keep fully qualified package-based default names, you can enable `useFullyQualifiedModuleNames = true`. Consuming modules reference the agreed-upon logical identifiers; `Documenter` uses the display names to produce readable documentation.

## Conclusion

The identifier is the logical name for referencing an application module; the display name is a label for human readers. Set stable identifiers using `@ApplicationModule(id = …)`, describe modules with `displayName`, standardize naming when multiple root packages exist, and generate documentation from the same `ApplicationModules` model. As a result, dependency configurations remain clear and architectural diagrams accurately reflect the system's business language.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModuleIdentifier`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [Spring Modulith API — `ApplicationModuleSource`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSource.html)
- [Spring Modulith API — `Documenter`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith API — `Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
