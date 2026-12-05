# `@PackageInfo` Provides Explicit Metadata

In Java, `package-info.java` is where documentation and package-level annotations are placed. Spring Modulith uses package metadata to understand module structure, such as which package is a module, which package is a named interface, and which package is explicitly marked in the architectural model.

A package might not yet contain any regular Java classes, yet still need its own documentation or metadata. `@PackageInfo` is a Spring Modulith marker for `package-info.java` in that case. It ensures package metadata is retained and recognized as part of the model, rather than existing only as a documentation file without a corresponding type.

This lesson explains the role of `package-info.java`, how to use `@PackageInfo`, how to combine this marker with `@ApplicationModule` and `@NamedInterface`, and the limitations to keep in mind when designing package metadata.

## Objectives

After this lesson, you will be able to:

- Explain why Java has `package-info.java` and where package metadata is stored.
- Use `@PackageInfo` to mark a package that only contains metadata or documentation.
- Distinguish `@PackageInfo` from `@ApplicationModule` and `@NamedInterface`.
- Organize module metadata at the appropriate base package or subpackage.
- Write package documentation that helps readers understand the responsibility and scope of a package.
- Verify that package metadata is retained and accurately reflected in the Spring Modulith model.

## What Is `package-info.java` Used For?

Java allows declaring annotations and Javadoc at the package level through a file named `package-info.java`. This file lives in the directory corresponding to the package and contains the `package` declaration at the end of the Javadoc or after the annotations.

For example:

```java
/**
 * Public API for order management.
 *
 * <p>Clients use the interfaces in this package to create and query orders.
 */
package com.acme.orders;
```

The Javadoc here describes the purpose of the `com.acme.orders` package. If architectural metadata needs to be declared, you can add annotations before the `package` line:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.orders;
```

A package-level annotation is metadata attached to the package. It is not a business class and does not need to be instantiated as an object to be used. Tools that read bytecode or the package model can look up this metadata after the source code is compiled.

## Role of `@PackageInfo`

`@PackageInfo` is a marker annotation in Spring Modulith, placed in `package-info.java`:

```java
@org.springframework.modulith.PackageInfo
package com.acme.orders.integration;
```

Or using an explicit import:

```java
@PackageInfo
package com.acme.orders.integration;

import org.springframework.modulith.PackageInfo;
```

This marker is useful when a package has no regular Java classes yet, but the team still wants the package to exist explicitly in metadata. For example, a team might create an `integration` package ahead of time to document integration responsibilities or define a package area where adapters will be added later.

Upon compilation, package information is represented via `package-info.class`. `@PackageInfo` explicitly marks the package-info file to be retained as part of the package's metadata, even when the package has no regular business types yet. This allows analysis tools to recognize the package and its accompanying metadata.

`@PackageInfo` is not where you declare a module name, does not create a module on its own, does not expose a package as an API on its own, and does not replace Javadoc. It is a marker for the presence of package metadata. Specific architectural semantics still come from specialized annotations like `@ApplicationModule`, `@NamedInterface`, or the package documentation content.

## When Should You Use the Marker?

Use `@PackageInfo` when a package needs to be described or marked in the model even though it has no regular classes yet. Some scenarios:

- The package is created ahead of time to define the boundary for a group of adapters or integrations.
- The package contains important architectural documentation, while the implementation will be added later.
- The package is used as a location to declare package-level metadata.
- The team wants to preserve an intentional package in the source code structure and analysis tools.

If the package already has regular Java classes and there is no special need to preserve an empty package, you usually do not need to add the marker merely for decoration. Only add the annotation when there is a specific reason for readers to understand why the package metadata must exist.

## Combining `@PackageInfo` with Module Metadata

`@ApplicationModule` describes the metadata of an application module. This annotation is usually placed in `package-info.java` of the base package:

```java
@ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.orders;

import org.springframework.modulith.ApplicationModule;
```

Here, `@ApplicationModule` provides identifying metadata for the `orders` module. The base package is also the default location of the API exposed by the module.

If you want to describe an empty subpackage reserved for integration, you can create a separate file:

```java
/**
 * Integration adapters that connect the orders module to external systems.
 * Implementations remain internal to the orders module.
 */
@PackageInfo
package com.acme.orders.integration;

import org.springframework.modulith.PackageInfo;
```

In this example, the `integration` package is recorded as an intentional package. The marker does not turn it into an independent application module; it still belongs to the scope of the `orders` module according to the package structure.

If the package later contains adapters, those classes can be added without changing the meaning of the package metadata. If the package needs to become an additional API, mark it explicitly as a named interface.

## Combining with `@NamedInterface`

`@NamedInterface` exposes a subpackage as part of the API that other modules are allowed to use. For example, the `orders` module has an `events` package:

```java
@NamedInterface("events")
package com.acme.orders.events;

import org.springframework.modulith.NamedInterface;
```

This package can contain event types that other modules need to reference. When the package has actual types, the `@NamedInterface` annotation clearly describes the exposed contract.

In a package that only has metadata and no regular types yet, you can combine the `@PackageInfo` marker with the named interface annotation if the goal is to retain package metadata:

```java
/**
 * Public event contracts published by the orders module.
 */
@PackageInfo
@NamedInterface("events")
package com.acme.orders.events;

import org.springframework.modulith.NamedInterface;
import org.springframework.modulith.PackageInfo;
```

The two annotations have different responsibilities:

- `@PackageInfo` marks the presence of package metadata.
- `@NamedInterface("events")` names the exposed API package.

When event types are added, they live inside the already-exposed package. Consuming modules can restrict dependencies using `allowedDependencies = "orders :: events"` in their own package metadata.

Do not use `@PackageInfo` instead of `@NamedInterface`. If the goal is to expose an API, you must declare the proper named interface metadata. Conversely, do not create a named interface for a package used solely to group internal implementations.

## Example of Organizing Package Metadata

An `orders` module might be organized as follows:

```text
com.acme.orders
├── package-info.java          # @ApplicationModule
├── OrderManagement.java       # Public API
├── events
│   ├── package-info.java       # @NamedInterface("events")
│   └── OrderSubmitted.java
├── integration
│   └── package-info.java       # @PackageInfo + package documentation
└── internal
    ├── DefaultOrderManagement.java
    └── JpaOrderRepository.java
```

Illustrative metadata files:

**`com.acme.orders/package-info.java`**

```java
@ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.orders;

import org.springframework.modulith.ApplicationModule;
```

**`com.acme.orders.events/package-info.java`**

```java
@NamedInterface("events")
package com.acme.orders.events;

import org.springframework.modulith.NamedInterface;
```

**`com.acme.orders.integration/package-info.java`**

```java
/**
 * Adapters for external order-related systems.
 */
@PackageInfo
package com.acme.orders.integration;

import org.springframework.modulith.PackageInfo;
```

Here, the module root, named interface, and integration package each have distinct roles. The `internal` package contains unexposed implementations. The `integration` package is recorded to describe the structure without becoming an API on its own.

## Package Documentation Helps Reduce Architectural Ambiguity

Javadoc in `package-info.java` should answer questions that the package name cannot convey:

- Which part of the module is this package responsible for?
- What types are allowed to be placed here?
- Is the package a public API or does it contain only implementations?
- If the package contains adapters, which external systems does it connect to and who owns the configuration?
- What dependencies are allowed to appear in the package?

For example, the documentation for `com.acme.orders.integration` might state that the package contains adapters connecting to external shipping systems, is owned by the `orders` module, and is not an API for other modules. This helps new team members understand the package's role before adding classes.

Documentation should describe current conventions, not promise unimplemented capabilities. When a package's responsibilities change, update the Javadoc along with the code changes.

## Verifying Package Metadata

After creating or modifying `package-info.java`, verify three layers of information:

1. **Source:** the file is in the right package directory, declares the right package name, and imports the right annotations.
2. **Bytecode:** compilation produces `package-info.class` for the package whose metadata needs to be retained.
3. **Architectural model:** Spring Modulith recognizes the modules, named interfaces, and packages as intended.

You can verify the module model with a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`verify()` focuses on module and dependency rules. It does not replace reviewing Javadoc content or ensuring that every empty package is documented as intended. For critical package metadata, also inspect the compilation output and the module arrangement detected by Spring Modulith.

If a package does not appear as expected, verify that package-info was compiled, that annotations have the right target, and that the package falls within the application's scan scope. Check the exact module detection configuration being used.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Creating `package-info.java` with an incorrect package declaration | Metadata attaches to a different package or source fails to compile | Place the file in the right directory and verify the package declaration |
| Thinking `@PackageInfo` creates an application module on its own | Confusing the marker with the module detection mechanism | Use `@ApplicationModule` or a detection strategy for modules |
| Using `@PackageInfo` to expose an API | The package is still not defined as a named interface | Use `@NamedInterface` for API packages |
| Mechanically adding the marker to every package | Redundant metadata, obscuring intent | Only use when a package needs to be kept explicit despite having no regular types |
| Not checking `package-info.class` after building | Package metadata might not be present as expected | Confirm compilation output and the module model |
| Javadoc describing outdated responsibilities | Developers misunderstand the package scope | Update documentation alongside structural changes |

## Process for Creating Package Metadata

When you need to create a new package containing only metadata, follow these steps:

1. Identify which module the package belongs to and its responsibility.
2. Create the exact `package-info.java` path.
3. Write Javadoc explaining the purpose and scope of the package.
4. Add `@PackageInfo` if the package needs to be retained even without regular Java classes.
5. Add specialized annotations such as `@ApplicationModule` or `@NamedInterface` if the package actually needs those semantics.
6. Compile and confirm `package-info.class` is generated.
7. Inspect the module arrangement and run `ApplicationModules.verify()`.
8. Review whether the metadata accurately describes the package's responsibility and exposure level.

## Self-Assessment Exercise

A team creates the `com.acme.billing.spi` package to prepare for billing policy extension points. Currently, the package only contains `package-info.java` and no interfaces yet. The team wants to document the package, preserve it in metadata, and expose it as the `spi` named interface once contracts are agreed upon.

Answer the following:

1. Why is `package-info.java` useful when a package does not yet have regular classes?
2. What problem does `@PackageInfo` solve in this scenario?
3. Which annotation indicates that the package is the `spi` named interface?
4. Why does `@PackageInfo` not expose the package as an API on its own?
5. What will you check after compilation and when running `ApplicationModules.verify()`?

A suitable declaration for the preparation phase is:

```java
/**
 * Extension contracts for billing policies.
 */
@PackageInfo
@NamedInterface("spi")
package com.acme.billing.spi;

import org.springframework.modulith.NamedInterface;
import org.springframework.modulith.PackageInfo;
```

`@PackageInfo` retains the package metadata; `@NamedInterface("spi")` defines the exposed package contract. When interfaces are added, they belong to this named interface and can be referenced by other modules according to dependency rules.

## Conclusion

`package-info.java` is where package-level descriptions and metadata are declared. `@PackageInfo` is a marker that ensures package metadata is explicitly retained when a package does not yet contain regular Java classes. This marker does not replace `@ApplicationModule` for defining modules or `@NamedInterface` for exposing APIs. Combining the right specialized annotations with clear Javadoc keeps the package model easy to understand, verify, and maintain alongside module boundaries.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `PackageInfo`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Java Language Specification — Package Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html#jls-7.4)
