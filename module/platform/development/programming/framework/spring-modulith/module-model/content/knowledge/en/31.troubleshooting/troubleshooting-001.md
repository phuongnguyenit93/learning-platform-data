# Failing to Detect Expected Modules

When an application module does not appear in the module model, check the package scan starting point, package structure, and detection strategy first. By default, Spring Modulith uses the package containing the Spring Boot application class as the root and looks for modules in direct subpackages of that root. A module located outside the root, nested deeper than one level, or not matching the configured strategy may not be recognized.

Spring Modulith provides `ApplicationModules` to observe detection results, `@Modulithic(additionalPackages = ...)` to add root packages, the `explicitly-annotated` strategy to select only annotated modules, and `ApplicationModuleDetectionStrategy` to implement custom rules. Step-by-step diagnosis helps distinguish module detection errors from wrong-identifier lookup errors or API visibility errors.

After this lesson, you will be able to:

- Inspect the root package that Spring Modulith uses to detect modules.
- Explain the scope of `direct-subpackages` and `explicitly-annotated`.
- Add root packages using `@Modulithic(additionalPackages = ...)`.
- Mark module packages with `@ApplicationModule`.
- Configure a custom `ApplicationModuleDetectionStrategy`.
- Distinguish an undetected module from a detected module looked up with the wrong identifier.
- Establish a repeatable diagnostic workflow for both architecture tests and runtime.

## 1. Start with the actual module model

Do not assume a package is already a module just because it exists in the source tree. Create the module model from the right Spring Boot application class and print the modules that Spring Modulith actually recognizes:

```java
import com.acme.shop.ShopApplication;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
    }
}
```

The output displays the logical name, base package, and recognized Spring beans in each module. Compare this list with the packages you expect.

If `order` does not appear, the issue lies in the detection step or the classpath. If the `order` module appears but `getModuleByName("order")` does not find it, check the logical identifier being used. If the module appears but `verify()` reports an API access violation, that is a post-detection visibility/dependency issue, not a module detection failure.

## 2. Check the package of the Spring Boot application class

The default root package is the package containing the class passed to `ApplicationModules.of(...)`, usually the class annotated with `@SpringBootApplication`. With the default detection strategy, Spring Modulith searches for modules in direct subpackages of that root.

Example of a suitable structure:

```text
com.acme.shop                         <- package of ShopApplication
├── ShopApplication.java
├── order                             <- order module
├── inventory                         <- inventory module
└── catalog                           <- catalog module
```

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic
@SpringBootApplication
public class ShopApplication {
}
```

With this structure, `order`, `inventory`, and `catalog` are direct subpackages of `com.acme.shop`.

A common mistake is placing the application class too deep:

```text
com.acme.shop
├── order
├── inventory
└── bootstrap
    └── ShopApplication.java         <- actual root: com.acme.shop.bootstrap
```

If `ShopApplication.class` is passed, the root package is `com.acme.shop.bootstrap`. The packages `com.acme.shop.order` and `com.acme.shop.inventory` lie outside that root, so they are not detected by default.

There are two common ways to address this:

- Move the application class up to the common parent package `com.acme.shop` if that structure fits the application's Spring Boot component scanning.
- Keep the application class in its current location and declare additional root packages using `@Modulithic(additionalPackages = ...)`.

Also check the class passed to `ApplicationModules.of(...)`. If tests use a different application class than runtime, the two places can produce different module arrangements.

## 3. Check package depth with `direct-subpackages`

The default detection strategy `direct-subpackages` only selects direct subpackages of the root as module base packages. Deeper packages are normally internal subpackages inside an already selected module.

Example:

```text
com.acme.shop                         <- root
└── business
    ├── order
    ├── inventory
    └── catalog
```

With root `com.acme.shop`, the detected module is `business`, not the three modules `order`, `inventory`, and `catalog`, because only `business` is a direct subpackage. The packages `business.order`, `business.inventory`, and `business.catalog` sit deeper and therefore belong to the internal structure of the `business` module under the default strategy.

If the goal is three separate business modules, you can:

- Move `order`, `inventory`, and `catalog` to be direct subpackages of the root; or
- Use `explicitly-annotated` to mark the module packages; or
- Write a custom detection strategy that selects packages according to the current convention.

Do not mistake deeper subpackages for automatic nested modules. Simply existing as a directory in the source tree does not make it a separate application module.

## 4. Check the configured detection strategy

Spring Modulith supports two built-in strategies:

| Value | Detection rule |
|---|---|
| `direct-subpackages` | Selects all direct subpackages of the root package |
| `explicitly-annotated` | Selects only packages annotated with `@ApplicationModule` or jMolecules `@Module` |

If not configured, `direct-subpackages` is the default fallback. Check `application.properties` or `application.yml` to see if the project is overriding the strategy.

```properties
spring.modulith.detection-strategy=direct-subpackages
```

Or:

```yaml
spring:
  modulith:
    detection-strategy: direct-subpackages
```

If a project switches to `explicitly-annotated`, packages that were previously detected automatically but do not yet have the annotation will disappear from the module model. This is a frequent cause when modules used to appear and then stop appearing after a configuration change.

## 5. When using `explicitly-annotated`, annotate the module package

With the `explicitly-annotated` strategy, a module package must have `@ApplicationModule` or jMolecules `@Module`.

Example using `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.order;
```

Place the file at:

```text
src/main/java/com/acme/shop/order/package-info.java
```

Then configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

In Kotlin, you can place the `@ApplicationModule` annotation on a type in the module's root package instead of using `package-info.java`:

```kotlin
package com.acme.shop.order

import org.springframework.modulith.ApplicationModule

@ApplicationModule
class ModuleMetadata
```

If `explicitly-annotated` is selected but the annotation is missing, the package will not be selected as a module. Verify that the annotation is compiled into the right package, that `package-info.java` is not placed in a different directory, and that `@NamedInterface` is not confused with `@ApplicationModule`: `@NamedInterface` exposes an API subpackage and does not replace marking a module when using explicit detection.

## 6. Add root packages with `@Modulithic`

If modules live in a different namespace from the application class's package, use `additionalPackages` to tell Spring Modulith to run detection for additional roots.

Example:

```text
com.acme.shop                         <- root of ShopApplication
├── ShopApplication.java
├── order
└── inventory

com.acme.shared                       <- additional root
├── customer
└── reference
```

Declaration:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

Spring Modulith will detect modules under both `com.acme.shop` and `com.acme.shared`. The `customer` and `reference` packages may appear in the module model depending on the detection strategy in use.

If multiple roots have submodules with the same local name, such as both roots having a `catalog` package, enable `useFullyQualifiedModuleNames = true` to distinguish identifiers:

```java
@Modulithic(
        additionalPackages = "com.acme.shared",
        useFullyQualifiedModuleNames = true
)
@SpringBootApplication
public class ShopApplication {
}
```

The identifiers can then be `com.acme.shop.catalog` and `com.acme.shared.catalog` instead of both being `catalog`.

## 7. Check whether the module exists but is looked up with the wrong identifier

A module may already be detected, yet lookup still returns empty because the name used for lookup does not match its logical identifier.

For example, the application has fully qualified naming enabled:

```java
var modules = ApplicationModules.of(ShopApplication.class);

var catalog = modules.getModuleByName("com.acme.shared.catalog");
```

In that case, the following call may not find the module:

```java
modules.getModuleByName("catalog");
```

Print the identifier of each module before changing configuration:

```java
modules.forEach(module -> System.out.println(
        module.getIdentifier() + " -> " + module.getBasePackage()
));
```

`useFullyQualifiedModuleNames` changes how identifiers are named; it does not change which packages are selected as modules. If the module is completely absent from the list, go back to checking the root package and detection strategy.

## 8. Check a custom detection strategy

If a legacy application's package structure does not fit either built-in strategy, implement `ApplicationModuleDetectionStrategy`. This interface receives the root package and returns a stream of packages selected as module base packages.

For example, a legacy application places modules under a `features` namespace:

```text
com.acme.shop
├── ShopApplication.java
└── features
    ├── order
    ├── inventory
    └── catalog
```

A strategy can select the subpackages of `features`:

```java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class FeatureModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getSubPackagesMatching((candidate, trailingName) -> {
            String[] segments = trailingName.split("\\.");
            return segments.length == 2 && segments[0].equals("features");
        });
    }
}
```

`getSubPackagesMatching(...)` receives the candidate package and its relative name from the root. The condition keeps packages with exactly two segments, such as `features.order`, `features.inventory`, and `features.catalog`; deeper packages like `features.order.internal` do not become separate modules.

Register the strategy class via property:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.FeatureModuleDetectionStrategy
```

A custom strategy must return the exact packages intended to be modules. If the strategy returns the parent package `features` instead of `order`, `inventory`, and `catalog`, the module model will contain one larger module than expected.

If the strategy is used in architecture tests, placing the implementation and property in test configuration may suffice for testing purposes. If the application uses the runtime module model, runtime verification, `ApplicationModuleInitializer`, Actuator, or observability, ensure the custom strategy and its configuration are present on the production classpath. Tests and runtime need to use the same detection rules so they do not produce two different module arrangements.

## 9. Check additional root packages and module sources from libraries

`additionalPackages` works well when the additional roots are known in advance. If a library or another module needs to contribute application modules from packages outside the application's root, Spring Modulith also supports `ApplicationModuleSource` and `ApplicationModuleSourceFactory`.

A factory can be registered in `META-INF/spring.factories` under the key:

```properties
org.springframework.modulith.core.ApplicationModuleSourceFactory=com.acme.shared.SharedModuleSourceFactory
```

The factory returns root packages to scan or explicit module base packages. This is an advanced mechanism for multi-artifact architectures; you do not need it if `additionalPackages` already covers the application structure.

When a module from an external dependency does not appear, determine whether that package falls under a scanned root, has been added via `additionalPackages`, or is contributed via `ApplicationModuleSourceFactory`. Simply adding a dependency JAR to the build does not automatically make every package in that JAR an application module of the application.

## 10. Check exclusions and classpath

`ApplicationModules.of(applicationClass, ignored)` accepts a predicate to exclude certain Java types from module inspection. If the predicate accidentally matches types in the expected module package, the resulting module model may be incomplete or differ from expectations.

Example:

```java
import com.tngtech.archunit.core.domain.JavaClass;

var modules = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.acme.shop.inventory..")
);
```

The predicate above excludes all types in `inventory` from inspection; this is an example illustrating an overly broad exclusion. If the `inventory` module does not appear, review the predicate passed to `ApplicationModules.of(...)`.

In addition, check:

- Whether the package has compiled source files on the test or runtime classpath.
- Whether the `package` declaration in Java/Kotlin matches the expected package path.
- Whether tests are running against the module/classpath containing the target module.
- Whether a multi-module build includes the artifact containing the target package on the test/runtime classpath.
- Not mistaking an empty directory for a Java package with compiled types.

The module model can only analyze types that the classpath and package scan provide to it. An uncompiled source directory or one without recognized types will not become a module on its own.

## 11. Distinguish module detection from named interface detection

Sometimes the module already appears, but an API subpackage is not recognized as intended. That is a named interface detection issue, not a module detection issue.

Example:

```text
com.acme.shop.order                  <- order module already detected
├── OrderManagement.java
├── spi
│   ├── package-info.java             <- @NamedInterface("spi")
│   └── OrderEvents.java
└── internal
    └── OrderRepository.java
```

If `order` appears in `ApplicationModules` but `order::spi` does not, check `@NamedInterface` in the `spi` package or custom named interface detection. Do not change `spring.modulith.detection-strategy` just to fix a missing named interface.

Similarly, `allowedDependencies` only controls which modules are allowed to depend on other modules or named interfaces. It does not turn an undetected package into a module.

## 12. Step-by-step diagnostic workflow

When an expected module does not appear, follow these steps in order:

1. Create `ApplicationModules` from the right Spring Boot application class.
2. Print all modules and note each base package and logical identifier.
3. Determine the actual root package from the application class's package declaration.
4. Check whether the module is a direct subpackage of the root.
5. Read `spring.modulith.detection-strategy` in properties, YAML, and test configuration.
6. If using `explicitly-annotated`, confirm `@ApplicationModule` or jMolecules `@Module` is on the right package.
7. If the module lies outside the root, add `additionalPackages` or use an appropriate module source mechanism.
8. If using a custom strategy, verify the implementation returns the right packages and is on the required classpath.
9. Check exclusions, source sets, and dependency classpath.
10. If the module already exists, compare `getIdentifier()` with the name passed to `getModuleByName()`.
11. If only an API subpackage is missing, check named interface metadata instead of module detection.
12. Re-run architecture tests and check `verify()` once the module model is accurate.

## 13. Example verifying the result in JUnit

After fixing the configuration, write a test to lock in expectations for the module model:

```java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleDetectionTests {

    @Test
    void detectsExpectedModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("order")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();

        modules.verify();
    }
}
```

If fully qualified module names are enabled, replace the names in the assertions with full identifiers. The test both confirms that the modules are detected and verifies the module model's architectural rules.

## 14. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| No modules or many modules missing | Wrong application class passed or root package is too deep | Use the right `@SpringBootApplication` class and check the root package |
| Only `business` module seen, not `business.order` | `order` is not a direct subpackage of the root | Adjust packages or use explicit/custom detection |
| Module disappears after changing config | Strategy switched to `explicitly-annotated` without annotating the package | Add `@ApplicationModule` or jMolecules `@Module` |
| Package outside root does not appear | `additionalPackages` or module source not declared | Add root package or `ApplicationModuleSourceFactory` |
| Module appears, but lookup returns empty | Using local name while fully qualified naming is enabled | Print `getIdentifier()` and look up by the actual identifier |
| Module missing at runtime but present in tests | Custom strategy only in test sources or configurations differ | Put the required strategy on the production classpath and align properties |
| Module disappears when passing a predicate | Exclusion predicate matches module types | Narrow or remove the inappropriate exclusion |
| Module exists, but `::spi` is missing | Confusing module detection with named interface detection | Check `@NamedInterface` and named interface strategy |
| `@ApplicationModule` has no effect | Default strategy is active and annotation is expected to create a module anywhere | Use explicit/custom strategy or adjust package structure |
| Module in source directory is not seen | Package not compiled or not part of classpath scan | Check source sets, package declarations, and build classpath |

## 15. Summary

When an expected module is not detected, inspect the application class's root package, package depth, and detection strategy first. `direct-subpackages` selects only direct subpackages; `explicitly-annotated` requires `@ApplicationModule` or jMolecules `@Module`. Use `additionalPackages` for roots outside the application package and `ApplicationModuleDetectionStrategy` when custom rules are needed. Then check classpath, exclusions, and identifiers. If the module already appears but a named interface does not, address API metadata separately. Always print the actual module model and lock expectations in an architecture test so detection issues do not regress.

## References

- [Spring Modulith Fundamentals – ApplicationModules and Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Appendix – `spring.modulith.detection-strategy`](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API – `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith API – `Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith API – `ApplicationModuleSourceFactory`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
