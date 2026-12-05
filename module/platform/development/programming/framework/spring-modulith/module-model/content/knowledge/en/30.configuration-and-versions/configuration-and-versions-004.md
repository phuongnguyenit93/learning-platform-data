# `spring.modulith.detection-strategy`

Spring Modulith needs to determine which packages are application modules before it can verify dependencies, generate documentation, or run module integration tests. By default, it treats direct subpackages of the package containing the `@SpringBootApplication` class as modules. For codebases with a different structure, teams can customize detection using the `spring.modulith.detection-strategy` property.

This property supports three configuration approaches: keeping the default strategy, selecting only packages explicitly marked with an annotation, or specifying a custom class implementing `ApplicationModuleDetectionStrategy`. Choosing the right strategy helps Spring Modulith build a model that matches the code structure, avoiding missed modules or accidentally treating technical packages as business modules.

## Objectives

After this lesson, you will be able to:

- Explain the role of `spring.modulith.detection-strategy` in building the application module model.
- Understand the default strategy based on direct subpackages.
- Switch to `explicitly-annotated` to detect only packages with `@ApplicationModule` or jMolecules `@Module`.
- Register a custom `ApplicationModuleDetectionStrategy` using its fully qualified class name.
- Write a module detection strategy based on a naming convention or allowlist.
- Distinguish module detection from `additionalPackages`, nested modules, and named interface detection.
- Ensure the same strategy is used across model tests, documentation, and runtime.
- Diagnose missing modules, falsely detected modules, or strategies failing to load.

## Where Does Spring Modulith Detect Modules From?

Spring Modulith starts from the package containing the Spring Boot application class, usually the class annotated with `@SpringBootApplication`. For example:

```text
com.acme
├── Application.java
├── orders
│   ├── OrderManagement.java
│   └── internal
├── inventory
│   ├── InventoryManagement.java
│   └── persistence
└── shipping
    └── ShippingService.java
```

With the default strategy, the detected modules are:

- `com.acme.orders`
- `com.acme.inventory`
- `com.acme.shipping`

Deeper packages such as `orders.internal` or `inventory.persistence` belong to their parent module's scope. They do not automatically become separate application modules merely by being subpackages.

```mermaid
flowchart TD
    Root[com.acme<br/>Application.java]
    Orders[com.acme.orders<br/>Module orders]
    Inventory[com.acme.inventory<br/>Module inventory]
    Shipping[com.acme.shipping<br/>Module shipping]
    Internal[orders.internal<br/>Internal package]
    Persistence[inventory.persistence<br/>Internal package]
    Root --> Orders
    Root --> Inventory
    Root --> Shipping
    Orders --> Internal
    Inventory --> Persistence
```

If you want a package nested inside a module to become a nested application module, you must mark that package with `@ApplicationModule` according to nested module rules. Changing `detection-strategy` does not mean subpackages at every depth automatically become modules.

## What Is the Property's Default Value?

In Spring Modulith's configuration properties table, `spring.modulith.detection-strategy` defaults to unset (`none`). When no explicit strategy or legacy strategy is registered, Spring Modulith falls back to detecting direct subpackages of the application root.

Therefore, with a standard package-by-feature layout, you do not need to declare this property:

```properties
# No need to declare spring.modulith.detection-strategy.
# Spring Modulith detects direct subpackages by default.
```

Do not interpret `none` as a strategy meaning "detect no modules", and do not set `spring.modulith.detection-strategy=none`. The property's default state is simply having no configured value; the strategy resolver still falls back to direct subpackages.

## When Should You Change the Detection Strategy?

Keep the default if the application already organizes packages by business capability:

```text
com.acme
├── Application.java
├── orders
├── inventory
├── billing
└── customers
```

Change the strategy when the current structure does not fit that convention. For example:

- The application has many technical packages directly under the application root, and only a subset are business modules.
- The team wants to require every module to be declared explicitly via annotations.
- Modules are identified by a custom naming convention, such as packages prefixed with `feature`.
- A codebase is migrating incrementally and needs strict control over which packages are included in the model.

Do not change the strategy just to make `verify()` pass. The strategy defines the scope and boundaries being checked; excluding a package from the module model can also eliminate detection of invalid dependencies in that package.

## Configuring `explicitly-annotated`

`explicitly-annotated` selects only packages explicitly marked with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module`. This fits teams that want every module to have an explicit declaration rather than automatically treating all direct subpackages as modules.

In `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Or in `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

After enabling this strategy, mark each module. In Java, the annotation typically resides in `package-info.java` at the module's root package:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.orders;
```

Another module:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.inventory;
```

In Kotlin or cases where `package-info.java` cannot be used, place the annotation on a metadata type in the root package:

```kotlin
package com.acme.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule
class ModuleMetadata
```

`@PackageInfo` marks a metadata type as an alternative to package-info; `@ApplicationModule` is the annotation that identifies the package as an application module.

### Example Before and After Enabling `explicitly-annotated`

Before enabling the strategy, an application might have:

```text
com.acme
├── Application.java
├── orders
├── inventory
├── configuration
├── shared
└── integration
```

Under the default strategy, all five direct subpackages could be detected as modules. If `configuration` only holds shared configuration, while `shared` and `integration` are not yet defined as modules, the team can switch to `explicitly-annotated` and mark only `orders`, `inventory`, and the packages that truly represent modules.

```text
com.acme
├── Application.java
├── orders                  # @ApplicationModule
├── inventory               # @ApplicationModule
├── configuration           # Not selected as a module
├── shared                  # Not selected as a module
└── integration             # Not selected as a module
```

Unselected packages can still remain in the codebase and be used by modules according to applicable rules, but they are not modeled as separate application modules. Confirm this aligns with architectural intent; never remove an annotation from a module merely to avoid a dependency violation.

## Registering a Custom `ApplicationModuleDetectionStrategy`

If the two built-in strategies do not fit, implement `ApplicationModuleDetectionStrategy`. This interface receives the root package as a `JavaPackage` and returns a `Stream<JavaPackage>` containing the packages selected as module base packages.

For example, suppose an application follows a convention where business modules start with `feature`:

```java
package com.acme.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class FeatureModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate -> candidate.getLocalName().startsWith("feature"));
    }
}
```

Given the structure:

```text
com.acme
├── Application.java
├── featureOrders
├── featureInventory
├── configuration
└── shared
```

The strategy above selects only `featureOrders` and `featureInventory`. `configuration` and `shared` are excluded because they do not match the naming convention.

Register the custom class using its fully qualified class name:

```properties
spring.modulith.detection-strategy=com.acme.architecture.FeatureModuleDetectionStrategy
```

Or in YAML:

```yaml
spring:
  modulith:
    detection-strategy: com.acme.architecture.FeatureModuleDetectionStrategy
```

When the value does not match a built-in strategy, Spring Modulith interprets it as the class name of an `ApplicationModuleDetectionStrategy` implementation. The class must be present on the classpath where the model is built and must be instantiable by the lookup mechanism of the version in use.

## Designing an Allowlist-Based Custom Strategy

Naming conventions work well when package naming is followed consistently. If the module list is small and changes in a controlled way, an allowlist can be easier to review:

```java
package com.acme.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class AllowlistedModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULES = Set.of(
        "orders",
        "inventory",
        "billing"
    );

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate -> MODULES.contains(candidate.getLocalName()));
    }
}
```

The advantage of an allowlist is that adding a new module requires an explicit change in the strategy. The downside is that every new module requires updating both the package structure and the list. If the list is not maintained, new modules may be omitted from verification.

Choose according to how the codebase is organized:

| Selection approach | Best suited when | Risk to manage |
|---|---|---|
| Default direct subpackages | Every direct subpackage is a business module | Direct technical packages may be misidentified |
| `explicitly-annotated` | The team wants explicit module declarations | Annotations may be forgotten on new modules |
| Custom naming convention | Package names consistently express module conventions | Renaming packages can alter the module model |
| Custom allowlist | Module count is small and the list is centrally managed | A stale allowlist may omit new modules |

## Distinguishing Detection Strategy from `@Modulithic(additionalPackages)`

`spring.modulith.detection-strategy` determines how modules are selected inside an already identified root package. It does not add other root packages to the scan scope.

If the application has modules outside the package of the `@SpringBootApplication` class, you can use `@Modulithic(additionalPackages = …)`:

```java
package com.acme;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(additionalPackages = "com.acme.sharedkernel")
class Application {}
```

Spring Modulith will apply module detection to that additional root package as well. Distinguish the two decisions:

- **Which root packages are scanned?** Use the application class package, `additionalPackages`, or an appropriate module contribution mechanism.
- **Which packages inside a root are considered modules?** Use `spring.modulith.detection-strategy`.

Since Spring Modulith 1.3, `ApplicationModuleSourceFactory` also allows libraries or other build units to contribute modules from additional root packages. The factory is registered via `META-INF/spring.factories` under the key `org.springframework.modulith.core.ApplicationModuleSourceFactory`. This is a module source extension mechanism, not a replacement value for the detection strategy property.

## Distinguishing Module Detection from Named Interface Detection

`ApplicationModuleDetectionStrategy` is responsible for selecting module base packages. It also provides a default method `detectNamedInterfaces(…)` to customize how additional API packages inside a module are selected.

These two responsibilities have different scopes:

- `getModuleBasePackages(…)` selects which packages become application modules.
- `detectNamedInterfaces(…)` selects which subpackages are exposed as named interfaces of an already selected module.

For example, a strategy might select `orders` and `inventory` as modules. A separate step can expose `api` or `events` packages inside each module as named interfaces. If you only want to change which packages are modules, you do not need to customize named interface detection.

The `detectNamedInterfaces(…)` customization API was introduced in Spring Modulith 1.4. If your project uses an older version, check the corresponding Javadoc before implementing this override.

## Should a Custom Strategy Live in Test or Production Sources?

Where the strategy source belongs depends on where the model is used:

| Need | Location of strategy and configuration |
|---|---|
| Only running model verification and generating docs in tests | Strategy and corresponding registration can live in test sources/resources |
| Runtime verification or `ApplicationModuleInitializer` | Strategy must be on the production runtime classpath |
| Actuator or observability using the module model at runtime | Place the strategy in production sources and ensure `spring-modulith-core` is a compile-time dependency |
| Both tests and runtime need the same model | Share the implementation and configuration to avoid two diverging strategy variants |

For example, if the strategy only serves model tests, you can place the property in `src/test/resources/application.properties`. If the application uses runtime support, place the strategy class in the production source set and configure production so runtime uses the exact same class.

The Spring Modulith Reference notes that custom strategies used for verification/documentation can reside in test sources. When using runtime components such as initializers or production features like Actuator and observability, `spring-modulith-core` must be declared at compile time and the custom strategy provided in production.

## Verifying the Model After Changing Strategy

After configuring, use `ApplicationModules` to inspect the list of modules Spring Modulith actually detects:

```java
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

The output shows the logical name, base package, and Spring beans of each module. Compare the result against your expected package structure before running verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesDetectedModules() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Model tests detect invalid dependencies according to the constructed model. However, if the strategy accidentally skips a package, tests may still pass because that package is not in the set of modules being verified. Therefore, inspect the detected module list as well, not just the `verify()` result.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming the default property means detecting no modules | Misinterpreting the `none` value in the configuration table | Remember that the default fallback is still direct subpackages |
| Enabling `explicitly-annotated` but forgetting `@ApplicationModule` | Module does not appear in the model | Annotate each module package or use jMolecules `@Module` |
| Placing `@ApplicationModule` on an unintended subpackage | Creates an unexpected nested module or module boundary | Check the base package and `package-info` placement |
| Wrong custom class name or class missing from classpath | Strategy fails to load | Use the fully qualified class name and check source sets/runtime classpath |
| Custom strategy also returns technical packages | Those packages are treated as modules | Narrow the naming convention or allowlist |
| Custom strategy omits a new module | Verification does not check the skipped package | Add a test/assertion verifying the list of detected modules |
| Configuring only `additionalPackages` while expecting detection rules to change | Root package is added, but strategy does not change as intended | Separate root scan decisions from module detection |
| Tests use a different strategy than runtime | Model tests pass, but the runtime model differs | Share the strategy/configuration in the appropriate source set |
| Confusing module detection with named interface detection | Incorrect API exposure or wrong modules created | Separate `getModuleBasePackages` from `detectNamedInterfaces` |

## Process for Changing the Detection Strategy

When changing how Spring Modulith detects modules, follow this order:

1. Identify the application's root package and the expected list of business modules.
2. Check whether direct subpackages follow the default convention.
3. If only explicitly marked packages should be selected, enable `explicitly-annotated` and add annotations to each module.
4. If custom rules are needed, implement `ApplicationModuleDetectionStrategy` using a naming convention or allowlist.
5. Register the class by its fully qualified class name in `spring.modulith.detection-strategy`.
6. Place the implementation in the test or production source set depending on where the module model is needed.
7. Verify `additionalPackages` if the application has multiple root packages.
8. Print the `ApplicationModules` list and compare it with the expected module inventory.
9. Run `ApplicationModules.verify()` to check dependencies under the new model.
10. Keep the same strategy and configuration across tests, documentation, and runtime if those environments need the same module arrangement.

## Self-Assessment Exercise

An application has the root `com.acme`. Its direct subpackages are `orders`, `inventory`, `billing`, `configuration`, and `shared`. The team only wants the first three packages to be application modules. Later, the team plans to rename the modules to `featureOrders`, `featureInventory`, and `featureBilling` and wants to automatically detect packages with the `feature` prefix.

Answer the following:

1. If keeping the default, which packages will Spring Modulith detect?
2. Which configuration selects only explicitly annotated modules?
3. Which annotation must be placed on the root package for a package to be detected by `explicitly-annotated`?
4. Which method must a custom strategy implement, and what types does it take and return?
5. How is the property configured with a fully qualified class name?
6. If runtime verification also needs this strategy, which source set should the class live in?

One approach is to enable `explicitly-annotated` and annotate `orders`, `inventory`, and `billing`. To follow the `feature*` naming convention, implement a custom strategy that filters `rootPackage.getDirectSubPackages()` by `getLocalName().startsWith("feature")`, then register the class via `spring.modulith.detection-strategy`. If the strategy is needed at runtime, place the implementation in the production source set and keep runtime and test configurations synchronized.

## Conclusion

`spring.modulith.detection-strategy` determines how packages are selected as application modules. When unconfigured, Spring Modulith falls back to direct subpackages of the application root. `explicitly-annotated` requires packages to be marked with `@ApplicationModule` or jMolecules `@Module`; any other class name value is interpreted as a custom `ApplicationModuleDetectionStrategy`. Distinguish selecting modules from adding root packages or exposing named interfaces, and keep the strategy consistent between tests and runtime so all tools verify the same architecture.

## References

- [Spring Modulith Reference — Fundamentals and Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith API — `JavaPackage`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith API — `ApplicationModuleSourceFactory`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
