# What problem does `ApplicationModuleDetectionStrategy` solve?

This lesson belongs to the **Custom detection** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application as application modules to clarify business boundaries, public APIs, and dependency relationships between packages. To build that model, the framework must know which packages are the starting points of each module.

The default strategy fits well when modules are direct subpackages of the application base package. However, legacy applications or codebases with specific package conventions may organize modules elsewhere. **`ApplicationModuleDetectionStrategy` lets you customize how Spring Modulith selects module base packages**, so the detected model matches the actual structure of the application.

## 1. The problem: current packages do not match the default strategy

Under the default strategy, Spring Modulith treats direct subpackages of the application base package as application modules.

For example, if the `@SpringBootApplication` class resides in `com.acme.shop`:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
└── shipping
~~~

The `order`, `inventory`, and `shipping` packages are top-level modules under the default convention.

However, a legacy application might be organized like this:

~~~text
com.acme.shop
├── ShopApplication.java
├── features
│   ├── order
│   ├── inventory
│   └── shipping
├── integrations
│   ├── payment
│   └── tax
└── shared
~~~

With this structure, the direct subpackages of `com.acme.shop` are `features`, `integrations`, and `shared`. Yet the capabilities the team wants to model sit deeper, such as `features.order` or `integrations.payment`.

If you keep the default strategy, the module model may not align with the logical boundaries the team expects. The team can either reorganize packages to bring capabilities to the direct subpackage level, or define a detection strategy that matches the existing convention.

## 2. What does `ApplicationModuleDetectionStrategy` do?

`ApplicationModuleDetectionStrategy` is an SPI (Service Provider Interface) that determines **which packages are selected as module base packages** underneath the application base package.

It focuses on answering a single question:

> Given this root application package, which packages should be considered the starting points of application modules?

This strategy does not design capabilities on its own, does not decide which APIs are public, and does not declare allowed dependencies. It only determines how to locate the root package of each module.

Once modules are detected, the remaining Spring Modulith rules continue to apply: a module's root package is its default API, subpackages are typically internal, named interfaces define additional exposed APIs, and dependency rules control dependency direction.

## 3. When is the default strategy enough?

If the application already organizes packages by capability directly under the application base package, the default strategy is usually the simplest choice:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
├── customer
└── payment
~~~

There is no need to write a custom strategy just to repeat the direct-subpackage rule. Using the default keeps the structure predictable and reduces custom configuration.

Spring Modulith also provides a detection strategy based on the `@ApplicationModule` annotation or jMolecules module annotations. This strategy fits when the team wants to explicitly mark module packages rather than rely solely on package location.

You should only create a custom strategy when neither the default rule nor the built-in explicit annotation strategy can reasonably describe the application's module structure.

## 4. Situations where a custom strategy is useful

A custom strategy can be a good fit in the following cases:

- **Legacy codebases with an intermediate package:** modules sit under `features/*`, `domains/*`, or a similar grouping package.
- **Multiple package groups with different conventions:** some modules sit under `features`, while others sit under `integrations`.
- **Codebases following an internal convention:** the team already has a stable rule for identifying module base packages and wants Spring Modulith to enforce that exact rule.
- **Phased migration:** the team needs to preserve the current structure while incrementally moving modules toward a more standard package layout.
- **Selecting only a specific subset of packages:** not every direct subpackage represents a capability that should be verified.

For example, if the team wants to treat the subpackages of `features` as modules, a custom strategy can select those subpackages instead of selecting `features` itself.

## 5. How to write a custom strategy

`ApplicationModuleDetectionStrategy` provides the `getModuleBasePackages(` method to receive the application root package and return a stream of packages selected as module base packages.

For example, selecting direct subpackages underneath the `features` package:

~~~java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class FeaturesModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage basePackage) {

        return basePackage.getSubpackages()
                .filter(it -> it.getName().endsWith(".features"))
                .flatMap(JavaPackage::getSubpackages);
    }
}
~~~

Explanation:

1. `basePackage` is the application root package that Spring Modulith is exploring.
2. `getSubpackages()` retrieves the direct subpackages of that package.
3. `filter(...)` selects the intermediate package whose name ends with `.features`.
4. `flatMap(JavaPackage::getSubpackages)` retrieves the subpackages of `features`, such as `features.order` and `features.inventory`.

For the example package tree, the strategy returns the module base packages corresponding to order, inventory, and shipping under features.

This is an example for one specific convention. If the application has multiple intermediate packages or multiple levels of nesting, write clear selection criteria so you do not accidentally turn utility, configuration, or technical packages into modules.

## 6. Registering a custom strategy

After implementing the strategy class, register it through the Spring factories mechanism.

Create the file:

`src/main/resources/META-INF/spring.factories`

with the following content:

~~~properties
org.springframework.modulith.core.ApplicationModuleDetectionStrategy=\
com.acme.shop.architecture.FeaturesModuleDetectionStrategy
~~~

The class name on the right-hand side must be the fully qualified name of the actual implementation. When Spring Modulith loads the strategy, the registered implementation will be used to determine the module base packages.

Keep the strategy class in a dedicated architecture configuration package, give it a clear name, and document the convention it enforces. If the project has multiple independently built modules or multiple metadata files, ensure the registration resides in an artifact that is on the classpath when the model is built.

## 7. Comparing module detection options

| Option | How module base packages are selected | When appropriate |
|---|---|---|
| Default strategy | Selects direct subpackages of the application base package. | Packages are already organized by capability. |
| Explicit detection | Selects packages annotated with `@ApplicationModule` or `@Module`. | The team wants to explicitly mark modules in code. |
| Custom strategy | Selects packages according to a rule implemented by the team. | Legacy structures or custom conventions do not match the two options above. |

A custom strategy provides flexibility, but it also introduces a custom rule that the team must maintain. If you can achieve the same goal by reorganizing packages or using the explicit detection strategy, consider those approaches first.

## 8. Designing a controlled custom strategy

A good custom strategy should have the following characteristics:

- **Clearly defined input:** understand the root package that Spring Modulith passes in.
- **Returns true module base packages:** each element in the result must genuinely be the root of an application module.
- **Deterministic:** the same package structure must produce the same set of modules, independent of file ordering or runtime state.
- **Avoids overly broad packages:** do not return packages containing multiple unrelated capabilities just because they sit in a matching branch.
- **Does not miss modules:** every capability that needs verification must be detected.
- **Explainable:** team members can understand why a package was selected as a module.

Avoid rules that rely heavily on class names, technical suffixes, or frequently changing conditions. For example, selecting every package ending in `.service` can cause modules to be detected by technical layer rather than by business domain.

If the strategy selects packages from multiple branches, express each branch clearly in code and document its meaning. When the convention changes, update the strategy and architecture tests together.

## 9. Limitations to keep in mind

`ApplicationModuleDetectionStrategy` only determines how modules are detected. It does not replace other architectural decisions.

| Concern | Related mechanism |
|---|---|
| Which packages are modules? | `ApplicationModuleDetectionStrategy`. |
| Which package is the default API? | Application module package convention. |
| Which subpackages are exposed? | `@NamedInterface`. |
| What is a module allowed to depend on? | `@ApplicationModule(allowedDependencies = ...)`. |
| Does a module have dependency violations? | `ApplicationModules.verify()`. |
| Are capabilities split cleanly along business lines? | Domain analysis and team decisions. |

A strategy can help the framework recognize `features.order` as a module. However, the strategy does not determine which contracts `order` should expose, whether it should depend on `inventory`, or which data `order` owns. Those questions still need to be addressed in module design.

## 10. Verifying the detection result

After registering the strategy, build the application model and run architecture verification:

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

This check helps uncover issues in the constructed module model, such as dependencies on internal packages, disallowed dependencies, or dependency cycles.

When the result is not what you expect, check in order:

1. Is the application class's package actually the expected application base package?
2. Does the custom strategy filter the right intermediate package?
3. Does the strategy return the root package of each capability?
4. Are any packages mistakenly included or omitted?
5. Are internal packages and public APIs structured properly once modules are detected?
6. Do the dependency rules accurately reflect the agreed dependency directions?

Include architecture verification in your test suite and CI so package or strategy changes are caught early. For a custom strategy, add focused unit tests for the package-selection rule if the filtering logic has multiple branches or conditions.

## 11. Decision workflow for whether a custom strategy is needed

1. **Identify the application base package.** Locate the package containing the Spring Boot application class.
2. **Inspect the current structure.** List direct subpackages and nested packages underneath.
3. **Compare against desired capabilities.** Check whether the default result matches business module boundaries.
4. **Try built-in strategies.** If you want to mark modules explicitly, consider the explicitly annotated strategy.
5. **Write a custom strategy only when needed.** Express the module base package selection rule in readable, deterministic code.
6. **Register the strategy.** Add the implementation to Spring factories metadata following Spring Modulith's mechanism.
7. **Verify the model.** Run `ApplicationModules.verify()` and review the detected set of modules.
8. **Maintain the convention.** When the package layout changes, update the strategy and architecture tests accordingly.

Do not create a custom strategy merely to avoid fixing a poorly structured package layout. A dedicated strategy should support a deliberate, stable convention that the team clearly understands.

## Key Takeaways

`ApplicationModuleDetectionStrategy` solves the problem of **selecting module base packages according to the application's actual structure**. It is useful when a legacy package layout or custom convention does not fit the default direct-subpackage strategy or the explicit annotation strategy.

Use a custom strategy to express a clear, deterministic, and maintainable detection rule. Once modules are identified, continue governing APIs, named interfaces, and dependencies using the corresponding Spring Modulith mechanisms, and verify the entire model with `ApplicationModules.verify()`.
