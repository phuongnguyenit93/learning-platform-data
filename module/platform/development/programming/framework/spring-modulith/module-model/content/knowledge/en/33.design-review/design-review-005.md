# Choosing an Understandable and Reproducible Detection Strategy

Spring Modulith builds the application module model by analyzing the application's packages and applying a module detection strategy. The strategy decides which packages become application module base packages. If the chosen strategy is too broad, technical packages such as `config`, `common`, or `infrastructure` may be unintentionally detected as modules. If the strategy is too specific, new modules can be missed, or tests and runtime may discover two different module arrangements.

A good detection strategy should be easy to explain, stable when package structures change intentionally, and reproducible across local, CI, and runtime environments. Start with the simplest convention that fits the codebase; increase customization only when there is a specific architectural requirement that the current convention cannot express.

## 1. What Does a Detection Strategy Decide?

`ApplicationModules.of(ShopApplication.class)` builds an in-memory model of the application modules detected from the codebase. The module model is used for verification, architecture documentation, module integration tests, and runtime features.

The detection strategy determines which packages are module base packages. For example:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
├── inventory
│   └── InventoryManagement.java
├── shipping
│   └── ShippingService.java
└── configuration
    └── WebConfiguration.java
```

With the default strategy, direct sub-packages `order`, `inventory`, `shipping`, and `configuration` can all be detected as application modules. If `configuration` is only a technical configuration package and not a business capability, that result may not match the team's intent.

The detection strategy answers the question "which packages are modules?". It does not decide which packages a module may access, does not set `allowedDependencies`, does not expose Named Interfaces, and does not automatically turn a module `OPEN`. Those rules are described by module metadata and separate mechanisms.

## 2. Three Main Options

Spring Modulith provides two built-in strategies and one extension point for custom definitions:

| Strategy | How It Detects | Best Suited When |
| --- | --- | --- |
| Default `directSubPackage()` | Each direct sub-package of the application package is a module | Package structure is already organized by capability at a single level |
| `explicitly-annotated` | Only packages annotated with `@ApplicationModule` or jMolecules `@Module` are modules | Codebase has many technical packages or modules live at selective locations |
| Custom `ApplicationModuleDetectionStrategy` | Project code selects module base packages using custom rules | Package structure cannot be clearly described by the two built-in strategies |

No single strategy is always best for every application. The selection criterion is how closely package conventions match the module boundaries the team wants to maintain.

## 3. Use the Default Strategy When Packages Already Reflect Capabilities

By default, Spring Modulith treats every direct sub-package of the package containing the `@SpringBootApplication` class as an application module.

For example:

```text
com.acme.shop                       package containing ShopApplication
├── ShopApplication.java
├── order                            order module
├── inventory                        inventory module
├── shipping                         shipping module
└── customer                         customer module
```

No extra annotation or property is needed to enable this detection mode. It can be referenced explicitly in code when needed:

```java
ApplicationModuleDetectionStrategy strategy =
        ApplicationModuleDetectionStrategy.directSubPackage();
```

In most applications, leaving the default is easiest to understand. Each top-level package corresponds to a capability, new modules are created by adding a sibling package, and the module model does not depend on a hard-coded list of names.

### When Is the Default Strategy Unsuitable?

Avoid the default if the root package contains both business modules and non-module technical packages:

```text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
├── shipping
├── config
├── bootstrap
└── shared-kernel
```

With this structure, `config`, `bootstrap`, or `shared-kernel` would also be treated as modules. If those packages are only supporting parts of the application, the team needs to change detection or reorganize packages.

## 4. Use `explicitly-annotated` When Modules Must Be Chosen Intentionally

If only certain packages are modules, you can configure the `explicitly-annotated` strategy. This strategy treats only packages annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` as module base packages.

In `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Annotate module packages using `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.order;
```

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
```

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.shipping;
```

Packages `config`, `bootstrap`, or `shared-kernel` are not detected as modules merely because they are direct sub-packages. They only become modules if annotated according to the active strategy.

### Pros and Costs

This strategy makes module boundaries explicit in source code and fits systems with many non-capability packages. In return, each new module requires its corresponding annotation or marker. Forgetting to annotate a package may omit it from the module model without necessarily causing a compile error.

Therefore, write a test confirming the expected set of modules. Do not rely solely on packages having annotations to conclude all modules were detected.

## 5. Custom Strategy Only When Built-in Options Are Insufficient

If modules follow a custom convention, you can implement `ApplicationModuleDetectionStrategy`. This interface has a primary method:

```java
Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage);
```

Spring Modulith passes the application's root package into the method. The implementation returns a stream of packages to be treated as module base packages.

For example, a legacy codebase places modules under `com.acme.shop.modules`, while the application root package is `com.acme.shop`. The team wants to select packages of the form `modules.<capability>`:

```text
com.acme.shop
├── ShopApplication.java
├── modules
│   ├── order
│   ├── inventory
│   └── shipping
├── config
└── bootstrap
```

You can use `getSubPackagesMatching()` to select exactly the packages with two relative segments `modules.<name>`:

```java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class CapabilityModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getSubPackagesMatching(
                (candidate, trailingName) -> trailingName.matches("modules\\.[^.]+")
        );
    }
}
```

`trailingName` is the package name relative to the root package. The pattern `modules\\.[^.]+` in a Java string matches `modules.order`, `modules.inventory`, or `modules.shipping`, without selecting `modules.order.internal`.

Register the class via property:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.CapabilityModuleDetectionStrategy
```

A custom strategy should be concise, deterministic, and explainable by a concrete package rule. Avoid logic relying on the current filesystem, unstable traversal order, unmanaged environment variables, or state that varies at runtime.

## 6. Choose a Strategy Based on Actual Package Shape

Some common package layouts and suitable choices:

| Package Shape | Option to Consider | Reason |
| --- | --- | --- |
| `root.order`, `root.inventory`, `root.shipping` | Default direct sub-package | Capabilities sit at the same level with no sibling technical packages to exclude |
| `root.order`, `root.inventory`, `root.config`, `root.bootstrap` | Explicitly annotated | Only module packages are annotated; supporting packages do not automatically become modules |
| `root.modules.order`, `root.modules.inventory` | Custom strategy or move packages to direct sub-packages | Modules are nested under a shared namespace |
| Multiple independent root packages | `@Modulithic(additionalPackages = …)` or `ApplicationModuleSourceFactory` | Detection must run across multiple root packages |
| Some legacy modules in scattered packages | Explicitly annotated or `ApplicationModuleSourceFactory` | Boundaries are described explicitly instead of relying on complex naming rules |

Before writing a custom strategy, consider whether packages can be reorganized to use the default. A simple structural change is usually easier to understand and reproduce than a custom discovery algorithm.

## 7. Specify Additional Root Packages with `@Modulithic`

If an application has modules outside the Spring Boot application class's root package, `@Modulithic` can declare `additionalPackages`:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

Spring Modulith will enable module detection for that additional package. `additionalPackages` addresses supplying extra root packages; the detection strategy still determines how modules beneath each root are recognized.

Do not use `additionalPackages` to turn a single package into an arbitrary module without understanding the root arrangement. If you only need to add one specific module from an external package, consider `ApplicationModuleSourceFactory`.

## 8. Use `ApplicationModuleSourceFactory` for Modules from Other Packages

When an application receives modules from different root packages or from an externally contributed module source, Spring Modulith provides `ApplicationModuleSourceFactory`. A factory can return root packages to scan, the detection strategy applied to that root, and an explicit list of module base packages.

An implementation can be registered via `META-INF/spring.factories`:

```properties
org.springframework.modulith.core.ApplicationModuleSourceFactory=com.acme.shop.architecture.ShopModuleSourceFactory
```

A factory fits when a system has multiple bounded package roots or needs modules contributed from a separate codebase slice. This is an advanced mechanism; do not use it if all modules already reside cleanly under one application package and the default strategy suffices.

## 9. Named Interface Detection Is a Separate Customization

`ApplicationModuleDetectionStrategy` also provides a default method `detectNamedInterfaces(JavaPackage, ApplicationModuleInformation)`. This method allows customizing how Named Interfaces are discovered inside a module.

For example, if the project standardizes that every package named `api` under a module is a Named Interface, you can override this method using `NamedInterfaces.Builder`:

Place this method in the same `ApplicationModuleDetectionStrategy` implementation and import the following types:

```java
import org.springframework.modulith.core.ApplicationModuleInformation;
import org.springframework.modulith.core.JavaPackage;
import org.springframework.modulith.core.NamedInterfaces;
```

```java
@Override
public NamedInterfaces detectNamedInterfaces(
        JavaPackage basePackage,
        ApplicationModuleInformation information) {

    return NamedInterfaces.builder(basePackage)
            .recursive()
            .matching("api")
            .build();
}
```

The snippet above selects packages named `api` recursively within the module. The builder also supports including or excluding packages by predicate. The root package's unnamed interface is always retained because it is the module's required default API.

Only override `detectNamedInterfaces()` when the project has a clear convention and wants to enforce it consistently. If the team already uses `@NamedInterface` in `package-info.java`, default discovery is usually easier to read because the contract sits right at the exposed package.

## 10. Register the Strategy and Keep Configuration Consistent

The built-in explicitly annotated strategy can be configured with:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

A custom strategy is registered by its fully-qualified class name:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.CapabilityModuleDetectionStrategy
```

If the property is not declared, Spring Modulith uses the default direct-sub-package strategy. Place the property in configuration visible to both tests and runtime if both need the same module arrangement.

For a custom strategy used only for verification and documentation in tests, implementation and registration can live in test sources. If the application uses runtime components such as `ApplicationModuleInitializer`, Actuator, or observability support, the strategy must be available on production sources/runtime classpath; Spring Modulith also requires `spring-modulith-core` as a compile-time dependency in that case.

Do not leave a custom strategy solely in `src/test/java` if the runtime needs it. Otherwise, architecture tests might detect modules under one rule while runtime features lack the same strategy.

## 11. Verify That the Module Arrangement Is Reproducible

After choosing a strategy, write a test confirming the exact expected set of modules:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void detectsExpectedApplicationModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        Set<String> identifiers = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertThat(identifiers).containsExactlyInAnyOrder(
                "order",
                "inventory",
                "shipping"
        );

        modules.verify();
    }
}
```

Asserting the identifier set catches two issues that `verify()` alone might not surface according to team intent: a module omitted from detection and a technical package accidentally becoming a module. After confirming the module set, `verify()` checks dependencies and package boundaries.

If a module has an explicit `id` or enables fully-qualified module names, the assertion must use the corresponding actual identifier. Do not hard-code local package names when the module model is configured with a different identifier.

## 12. Keep Detection Consistent Across Local, CI, and Runtime

A module arrangement can shift if strategy, root package, or classpath differs across environments. To keep results reproducible:

1. Store the detection strategy in source/configuration managed by version control.
2. Use the same Spring Modulith version via BOM for tests and runtime.
3. Ensure custom strategies are present on every classpath that needs them.
4. Do not select modules based on filesystem state or undeclared runtime environment state.
5. Verify the expected module set with tests.
6. If using runtime verification, run the same strategy and module metadata in the production artifact.
7. When moving packages or adding modules, update the expected module set in architecture tests.

If there are multiple application root packages, check the list of root packages as well. Do not assert only a subset of modules while overlooking another root not yet included in the model.

## 13. Signs the Strategy Is Overly Complex

Revisit your choice if:

- A new developer cannot predict which modules are detected just by looking at packages and annotations.
- Adding a new package sometimes creates a module and sometimes does not, depending on file names or environment.
- The custom strategy has many per-package exceptions with no general rule.
- Tests have to mock or alter the environment for the module model to be built.
- Tests and runtime have two different detection strategy implementations.
- The team lacks a test asserting the expected set of modules.

In these cases, simplify the package layout, switch to explicitly annotated, or narrow the custom strategy down to a single package naming rule.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| The default strategy scans sub-packages at all depths as modules | It treats direct sub-packages of the application root as module base packages |
| `explicitly-annotated` detects any package with any Spring annotation | It looks for packages annotated with `@ApplicationModule` or jMolecules `@Module` |
| `spring.modulith.detection-strategy` defines a module's API | The property selects module base packages; Named Interfaces and API boundaries are separate mechanisms |
| Custom strategies only ever need to override `getModuleBasePackages()` | You can also override `detectNamedInterfaces()` if customizing Named Interface discovery |
| `additionalPackages` replaces the detection strategy | It adds root packages; the strategy still decides modules under each root |
| `ApplicationModuleSourceFactory` is required for every multi-module app | This mechanism is for modules from other roots/package sources; a standard single root does not need it |
| Passing architecture tests guarantees runtime uses the same module model | True only when strategy, metadata, and required classpath are consistent between tests and runtime |
| `verify()` guarantees all expected modules were detected | An assertion on the expected module set is needed to catch missed modules or misdetected packages |

## 15. Key Takeaways

By default, Spring Modulith detects direct sub-packages of the package containing `@SpringBootApplication` as application modules. This is the easiest choice to understand when each capability lives in a sibling package. If only certain packages should be treated as modules, use `spring.modulith.detection-strategy=explicitly-annotated` and mark modules with `@ApplicationModule` or jMolecules `@Module`.

Write a custom `ApplicationModuleDetectionStrategy` only when the package structure cannot be expressed with the two options above. Keep `getModuleBasePackages()` deterministic, register the strategy via property, and place the code in the exact source set needed by tests/runtime. Use `@Modulithic(additionalPackages = …)` or `ApplicationModuleSourceFactory` when adding root packages or modules from other package sources.

Finally, verify the module model by asserting expected module identifiers and then running `ApplicationModules.verify()`. An understandable and reproducible strategy is one where developers can predict modules from packages/metadata, CI and runtime produce the same arrangement, and any module changes are caught by tests.

## References

- [Spring Modulith 2.2 — Fundamentals: Customizing the Application Modules Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith API — `JavaPackage`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith API — `NamedInterfaces`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html)
- [Spring Modulith API — `ApplicationModuleSourceFactory`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
