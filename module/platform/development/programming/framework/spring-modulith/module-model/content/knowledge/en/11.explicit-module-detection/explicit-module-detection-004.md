# Configuring `spring.modulith.detection-strategy`

Spring Modulith uses the `spring.modulith.detection-strategy` property to choose how application modules are located in the application's packages. If this property is not configured, the framework falls back to the default `direct-subpackages` strategy: each direct sub-package of the package containing the main Spring Boot class is treated as a module.

When the package structure requires a different convention, you can switch to `explicitly-annotated` to detect only packages with a module annotation, or register a custom class implementing `ApplicationModuleDetectionStrategy`. This property lets you choose the strategy at the application level without having to rearrange Java packages just to fit a fixed detection rule.

After this lesson, you will be able to:

- Configure `spring.modulith.detection-strategy` in `application.properties` or `application.yml`.
- Distinguish between `direct-subpackages` and `explicitly-annotated`.
- Register a custom `ApplicationModuleDetectionStrategy` by its fully qualified class name.
- Choose the appropriate configuration location when only running architectural verification versus using Modulith features at runtime.
- Verify the actual list of modules using `ApplicationModules`.

## 1. What is this property for?

`spring.modulith.detection-strategy` determines how Spring Modulith selects packages to serve as base packages for application modules. The strategy is invoked with the package of the main Spring Boot class and returns the packages to be treated as modules.

Common configuration options:

| Value | How it works |
|---|---|
| Property not declared | Uses the default fallback `direct-subpackages` |
| `direct-subpackages` | Detects direct sub-packages of the root package |
| `explicitly-annotated` | Detects only packages annotated with `@ApplicationModule` or jMolecules' `@Module` |
| Fully qualified class name | Uses a custom implementation of `ApplicationModuleDetectionStrategy` |

The value `direct-subpackages` is the exact configuration string. Keep the hyphens and lowercase spelling when placing it in configuration files.

## 2. Using the default `direct-subpackages` strategy

If your project structure has a root package and modules are direct sub-packages, you do not need to declare the property. For example:

```text
com.acme.shop                         <- package of ShopApplication
├── ShopApplication.java
├── catalog                           <- catalog module
├── order                             <- order module
└── customer                          <- customer module
```

Spring Modulith automatically detects `catalog`, `order`, and `customer`. You can explicitly state the default strategy in `src/main/resources/application.properties`:

```properties
spring.modulith.detection-strategy=direct-subpackages
```

Or use YAML:

```yaml
spring:
  modulith:
    detection-strategy: direct-subpackages
```

Declaring it explicitly tells anyone reading the configuration that the project relies on the direct sub-package convention. Without configuration, detection still uses this fallback.

## 3. Detecting only annotated packages with `explicitly-annotated`

If you want to control modules via metadata, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

With this strategy, Spring Modulith only selects packages annotated with one of the following annotations:

- `org.springframework.modulith.ApplicationModule`.
- jMolecules' `org.jmolecules.ddd.annotation.Module`.

In Java, the declaration typically places the annotation on the package via `package-info.java`. For example:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.catalog;
```

And the `order` module:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.order;
```

If the `com.acme.shop.customer` package does not have a matching annotation, it will not be detected simply because it sits directly under `com.acme.shop`.

Comparing the two strategies on the same package tree:

| Package | `direct-subpackages` | `explicitly-annotated` |
|---|---|---|
| `catalog` with `@ApplicationModule` | Detected | Detected |
| `order` with `@ApplicationModule` | Detected | Detected |
| `customer` without annotation | Detected | Not detected |
| `reporting` with jMolecules `@Module` | Detected | Detected |

```mermaid
flowchart TD
    root["Application root package"] --> strategy{"detection-strategy"}
    strategy -->|"direct-subpackages"| direct["Select direct sub-packages"]
    strategy -->|"explicitly-annotated"| annotated["Select packages with @ApplicationModule or jMolecules @Module"]
    strategy -->|"Custom class name"| custom["Invoke getModuleBasePackages(rootPackage)"]
    direct --> modules["Generated list of modules"]
    annotated --> modules
    custom --> modules
```

When switching to `explicitly-annotated`, review the existing module packages and add annotations to every module that needs to be detected. If you forget the annotation on a package, that module disappears from the model and architectural checks may no longer cover the corresponding code.

## 4. Registering a custom detection strategy

When neither built-in strategy fits, you can implement `ApplicationModuleDetectionStrategy` yourself. This interface provides the `getModuleBasePackages(JavaPackage rootPackage)` method. Spring Modulith passes in the package of the Spring Boot application class; the implementation returns a stream of packages to be treated as modules.

For example, suppose a project uses a convention where module names end with `Module`:

```java
package com.acme.shop;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class ShopModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> pkg.getLocalName().endsWith("Module"));
    }
}
```

With this convention, packages such as `com.acme.shop.catalogModule` and `com.acme.shop.orderModule` are selected as modules. The `com.acme.shop.configuration` package does not match the `Module` suffix and is therefore ignored.

Register the implementation by its fully qualified class name in `application.properties`:

```properties
spring.modulith.detection-strategy=com.acme.shop.ShopModuleDetectionStrategy
```

Or in `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: com.acme.shop.ShopModuleDetectionStrategy
```

The custom class must be present on the classpath where Spring Modulith builds the model. The class name in the property must include the package and match the exact class name. The method returns the `JavaPackage` instances under the root package selected as module base packages; do not return arbitrary sub-packages if they do not represent application module boundaries.

## 5. Placing configuration in test or runtime?

If the custom strategy is only used for architectural verification and generating module documentation, you can place the implementation and configuration in the test source set, for example:

```text
src/test/java/com/acme/shop/ShopModuleDetectionStrategy.java
src/test/resources/application.properties
```

This lets tests use the right module detection convention without including the implementation in the application artifact.

If the application needs the custom strategy at runtime, place the implementation in `src/main/java` and the configuration in `src/main/resources`. When the application uses Spring Modulith runtime components such as `ApplicationModuleInitializer`, or production-ready features like Actuator and observability, Spring Modulith documentation requires declaring `spring-modulith-core` as a compile-time dependency so the APIs and custom strategy are available on the runtime classpath.

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-core'
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-core</artifactId>
</dependency>
```

Use the same Spring Modulith version managed by your project's dependency management; do not pick a different version solely for `spring-modulith-core`.

## 6. Verifying that the strategy is applied

After configuring, build the model from the main Spring Boot class:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

The output shows the logical name, base package, and Spring beans belonging to each module. Compare this list against the convention the strategy is meant to enforce.

You can also lock down the behavior with a JUnit test:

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

`verify()` checks structural and dependency rules of the detected modules. If a module does not appear in the output, check the detection strategy and base packages before investigating dependency errors.

## 7. Common configuration errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Module disappears after changing strategy | Package lacks `@ApplicationModule` or jMolecules' `@Module` | Add the annotation or switch back to `direct-subpackages` |
| Property does not pick up custom strategy | Wrong class name, wrong package, or class missing from classpath | Use the fully qualified name and ensure the implementation is compiled into the appropriate source set |
| Custom strategy returns no modules | Package filter is too strict or checks the wrong package name | Print `rootPackage` and inspect each direct sub-package |
| More modules appear than expected | Custom filter selects configuration or utility packages as well | Narrow the package selection condition to match module conventions |
| Tests and runtime detect differently | Strategy or property is only present in the test source set | Decide clearly whether the strategy belongs to tests or runtime and place class/config on the right classpath |
| Changing `scanBasePackages` does not change Modulith modules | Component scanning and module detection are two separate mechanisms | Use `spring.modulith.detection-strategy` or `@Modulithic` for Modulith |

## 8. Takeaways

`spring.modulith.detection-strategy` selects how Spring Modulith discovers modules. Leaving the property undeclared falls back to `direct-subpackages`; `explicitly-annotated` only selects packages with `@ApplicationModule` or jMolecules' `@Module`; a fully qualified class name registers a custom `ApplicationModuleDetectionStrategy`. A custom strategy receives the Spring Boot class's root package and returns module base packages. If used only for architectural checks, the implementation and property can live in the test source set; if used with Modulith runtime components, ensure `spring-modulith-core` is on the compile-time/runtime classpath. Always inspect the model with `ApplicationModules` and run `verify()` after changing the strategy.

## References

- [Spring Modulith Fundamentals – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.detection)
- [Spring Modulith Appendix – Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
