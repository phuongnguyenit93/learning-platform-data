# Registering a Strategy in Test Sources

When the application module detection rule is only meant for architecture verification and documentation generation, you can place both the **custom detection strategy** and its registration configuration in test sources. This organization lets Spring Modulith apply the custom rule when running tests while keeping the production application's configuration and classpath clean.

Spring Modulith lets you implement `ApplicationModuleDetectionStrategy` to choose which packages serve as module base packages. The strategy is registered via the `spring.modulith.detection-strategy` property, whose value is the fully qualified name of the implementation class. In a test-only setup, the class is placed in `src/test/java` and the property is placed in `src/test/resources/application.properties`.

## 1. Why register in test sources?

`ApplicationModules` is commonly used in architecture tests to detect modules, verify dependencies, and generate documentation. If the custom rule only serves those purposes, you do not need to include the strategy implementation in the production artifact.

For example, the source layout can be organized like this:

```text
shop/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/shop/
│   │           ├── ShopApplication.java
│   │           ├── modules/
│   │           │   ├── catalog/
│   │           │   ├── orders/
│   │           │   └── inventory/
│   │           └── shared/
│   └── test/
│       ├── java/
│       │   └── com/example/testarchitecture/
│       │       ├── TestModuleDetectionStrategy.java
│       │       └── ModuleStructureTests.java
│       └── resources/
│           └── application.properties
└── build.gradle
```

In this example, business modules reside under `com.example.shop.modules`, while `shared` sits outside that branch. The custom strategy will select only the direct subpackages of `modules`. Both the strategy class and the registration property exist only on the test classpath.

When tests run, Spring Modulith can load the strategy to construct the model for `ApplicationModules.verify()`. When packaging and running the production application, classes in `src/test/java` and resources in `src/test/resources` are excluded from the production artifact under standard build configurations.

## 2. Understanding the `ApplicationModuleDetectionStrategy` contract

`ApplicationModuleDetectionStrategy` resides in the `org.springframework.modulith.core` package. The interface requires implementing a single method:

```java
Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage);
```

Spring Modulith passes in the application's root package—the package containing the Spring Boot application class—and the strategy returns a `Stream<JavaPackage>` of packages to be treated as application module base packages.

Two key types:

- `JavaPackage` represents a package in Spring Modulith's analysis model.
- `Stream<JavaPackage>` is the sequence of packages the strategy selects as module base packages.

`JavaPackage.getDirectSubPackages()` returns direct subpackages; `getLocalName()` returns the last segment of the package name. You can combine them to apply a custom convention over the package tree.

## 3. Writing the strategy in `src/test/java`

Suppose the project wants to recognize business modules located under the `modules` package:

```text
com.example.shop
├── ShopApplication.java
├── modules
│   ├── catalog
│   ├── orders
│   └── inventory
└── shared
```

Create `TestModuleDetectionStrategy.java` in `src/test/java/com/example/testarchitecture`:

```java
package com.example.testarchitecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class TestModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(candidate -> candidate.getLocalName().equals("modules"))
                .flatMap(candidate -> candidate.getDirectSubPackages().stream());
    }
}
```

The method performs three steps:

1. Retrieves the direct subpackages of the application root package.
2. Keeps only the package whose local name is `modules`.
3. Returns the direct subpackages inside `modules`, namely `catalog`, `orders`, and `inventory`.

The strategy does not return `shared` because that package sits directly under the application root rather than inside the `modules` branch. Nor does it return the `modules` package itself as a module, because the actual business modules lie one level deeper.

This is just an illustrative rule. In a real project, you might select packages by suffix, prefix, custom annotation, or another package structure. What matters is that the strategy returns the exact packages representing business boundaries.

## 4. Registering the strategy in test `application.properties`

Create or update `src/test/resources/application.properties`:

```properties
spring.modulith.detection-strategy=com.example.testarchitecture.TestModuleDetectionStrategy
```

The property value is the fully qualified class name of the strategy. When building the module model in tests, Spring Modulith uses this class instead of the default detection strategy.

Make sure that:

- The package name in the property matches the `package` declaration of the strategy class exactly.
- The strategy class is present on the test classpath and can be instantiated.
- The `application.properties` file is in `src/test/resources`, not in `src/main/resources`, if the goal is test-only usage.

With standard Maven and Gradle layouts, `src/test/resources` is included on the test runtime classpath. There is no need to create an additional `META-INF/spring.factories` registration file for `ApplicationModuleDetectionStrategy` when using this property-based configuration.

## 5. Using the strategy in architecture tests

After registration, a test can build the model from the main Spring Boot application class and call `verify()`:

```java
package com.example.testarchitecture;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesTheCustomModuleArrangement() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);

        Set<String> moduleNames = StreamSupport.stream(modules.spliterator(), false)
                .map(ApplicationModule::getName)
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog", "orders", "inventory"), moduleNames);
        modules.verify();
    }
}
```

When the test runs, Spring Modulith constructs the model using the registered strategy. The test both prints the modules for inspection and compares the set of module names against the expected list to catch cases where the strategy picks the wrong packages. Then `verify()` checks architectural rules on that model, such as inter-module dependencies, dependency cycles, and access to internal packages.

Note: `ApplicationModules.of(...)` builds the architectural model; it does not need to start the entire Spring `ApplicationContext`. Therefore, a typical architecture test can be a plain JUnit test, as long as the classes to analyze and the test configuration are on the classpath.

## 6. Required dependency on the test classpath

A custom strategy implements an interface from `spring-modulith-core`. Consequently, the test compile classpath must see this artifact. If the dependency is already provided by the test starter you are using, you do not need to declare it twice. If not, you can add a test-scoped dependency.

Gradle:

```kotlin
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-core")
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-core</artifactId>
    <scope>test</scope>
</dependency>
```

Let Spring Boot dependency management or the Spring Modulith BOM manage compatible versions instead of manually picking a version that may be out of sync with the rest of the project.

## 7. Distinguishing test-only strategies from runtime strategies

Registering in test sources is suitable when custom detection is only used for verification and documentation. If the application uses Spring Modulith components at runtime—for example `ApplicationModuleInitializer`—or production features like actuator and observability based on the module arrangement, a test-only configuration will not suffice.

| Need | Strategy location | Registration location | Core dependency |
|---|---|---|---|
| Architecture verification and documentation in tests only | `src/test/java` | `src/test/resources/application.properties` | Present on test compile/runtime classpath |
| Module arrangement used by runtime components | `src/main/java` | `src/main/resources/application.properties` | Compile-time dependency, e.g., Gradle `implementation` |

When runtime support is required, move both the strategy implementation and registration configuration into production sources. Also declare `spring-modulith-core` as a compile-time dependency so production code can load and use the strategy.

Gradle for the runtime case:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-core")
}
```

Never let a runtime feature depend on a strategy that only exists on the test classpath. When running from the production artifact, test classes and resources are absent, so the strategy will fail to load.

## 8. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Simply placing the strategy class in `src/test/java` is enough | You must register the fully qualified class name via `spring.modulith.detection-strategy` in test configuration |
| Placing the property in `src/main/resources` even when intended only for tests | The configuration will enter the production artifact; use `src/test/resources` for test-only setups |
| Using `spring.factories` to register this strategy | Current configuration uses `spring.modulith.detection-strategy`; `ApplicationModuleSourceFactory` is a different SPI with its own `spring.factories` mechanism |
| The strategy can return arbitrary packages and Spring will infer intent | Every element in the stream is treated as a module base package; you must select the exact boundaries |
| A test-only strategy automatically takes effect when running the production app | Test classes and test resources are not packaged into the production artifact |
| Using a test-only strategy for runtime initializers or actuator | Runtime support requires customization in production sources and `spring-modulith-core` at compile time |

## 9. Adoption workflow

When custom module detection is only needed for testing, follow this sequence:

1. Inspect the package tree and define the rule for selecting module base packages.
2. Write the `ApplicationModuleDetectionStrategy` implementation in `src/test/java`.
3. Register the fully qualified class name in `src/test/resources/application.properties` via `spring.modulith.detection-strategy`.
4. Build `ApplicationModules.of(ShopApplication.class)` in a test and inspect the detected modules.
5. Call `verify()` to verify dependencies and module boundaries.
6. If you later need the module arrangement at runtime, move the strategy and configuration to production sources and add the appropriate compile-time dependency.

With this setup, the team can experiment with custom package rules and enforce architecture in CI without shipping test-only detection logic in the production artifact. Once the rule stabilizes or runtime needs arise, the team can intentionally promote the customization to production sources.

References: [Spring Modulith – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.customizing-detection), [ApplicationModuleDetectionStrategy Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html), [JavaPackage Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html).
