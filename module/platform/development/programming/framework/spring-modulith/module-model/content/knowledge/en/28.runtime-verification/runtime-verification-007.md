# Custom Detection in Production Sources

## Why must custom detection reside in production sources?

Spring Modulith builds the application module model from the root package of the Spring Boot application class. By default, direct subpackages are treated as modules. When a project structure does not follow that convention, you can provide an ApplicationModuleDetectionStrategy to select packages as module base packages according to custom rules.

A custom strategy may suffice during architecture testing and documentation generation. When the application uses Spring Modulith features at runtime—such as ApplicationModuleInitializer, runtime verification, actuator, or observability—the module detection strategy must also exist in production source code.

The reason lies in compilation scope and the classpath:

- src/test/java and src/test/resources exist only in the test environment.
- Applications packaged and run from the production artifact do not carry test-only classes and configuration.
- If the strategy or its registration configuration exists only in test sources, the runtime may fail to find the custom class or may construct a module model different from the one tests verified.

Therefore, when the runtime needs to use the same module detection rules, place the strategy class in src/main/java and its registration configuration in src/main/resources.

## When is custom detection needed?

By default, Spring Modulith treats direct subpackages of the package containing the Spring Boot application class as application modules. For example:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
├── catalog
└── configuration
~~~

In this structure, direct subpackages can be detected as modules. If the team wants to select only orders, inventory, and catalog while keeping configuration out of the list of business modules, a custom strategy can be used.

Before writing a custom strategy, review the built-in options:

- direct-subpackages: uses the default rule, selecting direct subpackages.
- explicitly-annotated: selects only packages marked with @ApplicationModule or jMolecules' @Module annotation.
- Custom class name: used when detection rules depend on naming conventions or project-specific logic.

If explicitly-annotated already expresses the structure accurately, there is no need to create an additional strategy class. Custom detection fits when project rules cannot be expressed concisely with the built-in options.

## How does ApplicationModuleDetectionStrategy work?

ApplicationModuleDetectionStrategy is an SPI for customizing the selection of module base packages. Spring Modulith calls getModuleBasePackages with the application's root package. The method returns a Stream<JavaPackage> containing the packages to be treated as modules.

The processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Package of ShopApplication"] --> B["ApplicationModuleDetectionStrategy"]
    B --> C["Select packages by convention"]
    C --> D["orders"]
    C --> E["inventory"]
    C --> F["catalog"]
    D --> G["ApplicationModules"]
    E --> G
    F --> G
    G --> H["Verification and runtime features"]
~~~

The strategy only decides which packages become module base packages. Rules regarding exposed APIs, named interfaces, allowed dependencies, and internal implementation are still modeled according to module metadata and package structure.

## Custom strategy example

Suppose the root package is com.acme.shop. The team defines three business modules: orders, inventory, and catalog. Other packages such as configuration or shared are not selected as standalone business modules.

Create the strategy class in the production source set:

~~~java
package com.acme.shop.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class DomainModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_NAMES =
        Set.of("orders", "inventory", "catalog");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(
            JavaPackage rootPackage) {

        String prefix = rootPackage.getName() + ".";

        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate -> {
                String packageName = candidate.getName();

                if (!packageName.startsWith(prefix)) {
                    return false;
                }

                String relativeName = packageName.substring(prefix.length());
                return MODULE_NAMES.contains(relativeName);
            });
    }
}
~~~

The method receives the root package, iterates over its direct subpackages, and returns only packages whose names belong to MODULE_NAMES. An explicit set of names makes the rule easy to read and review.

With this example structure, the result is three modules:

- com.acme.shop.orders
- com.acme.shop.inventory
- com.acme.shop.catalog

When adding a billing module, the team needs to update the detection rule so billing is included in the model. To have new modules detected automatically, you can replace the fixed name set with a consistent naming convention, such as a package prefix dedicated to business modules.

This is an example for a structure where modules sit in direct subpackages. If modules sit deeper in the package tree, choose the appropriate subpackage traversal API for your Spring Modulith version and write explicit depth-checking rules. Avoid returning both a parent package and a child package unless the project intentionally uses nested application modules.

## Registering the strategy in production configuration

Place the configuration in src/main/resources/application.properties:

~~~properties
spring.modulith.detection-strategy=com.acme.shop.architecture.DomainModuleDetectionStrategy
~~~

The property value is the fully qualified class name of the ApplicationModuleDetectionStrategy implementation. The class must be on the production classpath so Spring Modulith can instantiate the strategy when the application runs.

The file layout should look like:

~~~text
src
├── main
│   ├── java
│   │   └── com/acme/shop
│   │       ├── ShopApplication.java
│   │       └── architecture
│   │           └── DomainModuleDetectionStrategy.java
│   └── resources
│       └── application.properties
└── test
    └── java
        └── com/acme/shop
            └── ModularityTests.java
~~~

If the project uses dedicated application profiles, ensure the detection strategy configuration is loaded in the profiles that run in production. Avoid placing the property only in application-test.properties or src/test/resources if the runtime also needs to use it.

## Declaring dependencies for runtime support

If ApplicationModules is only used to verify architecture in tests or generate documentation, the required dependencies may reside solely in test scope.

When using Spring Modulith runtime components, you need to declare spring-modulith-core at compile time because the production strategy class implements this API. At the same time, add spring-modulith-runtime to activate runtime auto-configuration.

Gradle example:

~~~groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-core")
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
~~~

Maven example:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-core</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Let the Spring Modulith BOM manage artifact versions if the project already uses the BOM. Keep artifacts on the same compatible version line.

spring-modulith-runtime registers runtime components such as ApplicationModulesRuntime, SpringBootApplicationRuntime, and RuntimeApplicationModuleVerifier. The runtime verifier checks module structure only when the verification toggle property is set to true.

Example enabling verification on application startup:

~~~properties
spring.modulith.runtime.verification-enabled=true
~~~

When architectural violations are detected, the runtime verifier can fail the startup process. This brings module rules into the application's running lifecycle, helping detect invalid structures right at deployment or startup.

If you only need ApplicationModuleInitializer or other runtime features without automatic startup verification, do not enable the verification-enabled property. These two options serve separate purposes.

## Checking the module model in tests

After moving the strategy and configuration into production sources, architecture tests can use the same rules as the application:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesProductionModuleArrangement() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Tests should run with the appropriate application configuration to detect the same strategy registered in production. When you need to inspect the module list, you can print the model to logs or the console during development:

~~~java
var modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
~~~

Cross-check the output against the project's package conventions. Confirm that expected business modules are detected, infrastructure packages are not unintentionally included, and nested modules are modeled correctly.

Structural verification tests should continue running in CI. Runtime verification is an additional check layer at application startup; it does not replace running architecture tests in the development pipeline.

## Distinguishing test-only customization from production customization

| Need | Location of strategy and registration | Reason |
|---|---|---|
| Architecture verification in tests only | src/test/java and src/test/resources may suffice | Only tests need custom rules |
| Documentation generation in tests only | Test sources may suffice | Documenter runs during the test/documentation process |
| Runtime verification | src/main/java and src/main/resources | Runtime needs to load the same strategy |
| ApplicationModuleInitializer | src/main/java and src/main/resources if using custom detection | Initializer order relies on the module model at runtime |
| Module-based Actuator or observability | Production sources | Production features need to see the exact module arrangement |

Do not duplicate two nearly identical copies of a strategy across test and production. The two copies can gradually diverge, causing tests to verify one model while the application runs with another. Keep a single shared strategy in production sources whenever both environments need it.

## Common mistakes

**Placing the strategy class only in src/test/java.** Tests pass, but the production artifact does not contain that class. When the runtime attempts to load the configured class name, the application may fail to instantiate the strategy or fall back to different default rules.

**Placing the property only in src/test/resources.** Tests can read the configuration, but the runtime lacks the registration property. Put the configuration in production application.properties when the runtime requires it.

**Forgetting spring-modulith-core at compile time.** The strategy class in src/main/java cannot compile if the interface and JavaPackage are missing from the compile classpath.

**Assuming spring-modulith-runtime enables verification automatically.** This artifact provides runtime auto-configuration, but startup verification is controlled by spring.modulith.runtime.verification-enabled. The default value is false.

**Selecting packages too broadly.** If the strategy returns shared packages, configuration, or technical packages, the module model may no longer reflect business boundaries. Write clear rules and inspect the resulting module list.

**Letting tests and production use two different strategies.** Test results then no longer accurately represent the model used at runtime. Share the same strategy class and configuration if both environments require custom detection.

**Confusing custom module detection with custom named interface detection.** getModuleBasePackages selects which packages become modules. If your goal is to automatically select API packages inside each module, consider overriding detectNamedInterfaces instead of changing the list of module base packages.

## Implementation process

When moving custom detection to production, follow this sequence:

1. Define the package conventions and the list of modules the application genuinely needs.
2. Check whether direct-subpackages or explicitly-annotated already suffices.
3. If custom logic is needed, implement ApplicationModuleDetectionStrategy in src/main/java.
4. Register the class name via spring.modulith.detection-strategy in src/main/resources/application.properties.
5. Declare spring-modulith-core at compile time and spring-modulith-runtime at runtime if using runtime support.
6. Run the ApplicationModules.verify() test with the production strategy configuration.
7. If you want immediate verification at application startup, enable spring.modulith.runtime.verification-enabled.
8. Inspect logs or model output to ensure the module list matches the design.

## Practice exercise

An application has root package com.acme.fulfillment. Business modules live in orders, stock, and delivery. The configuration and shared packages contain only configuration and shared components. The team wrote CustomModuleDetectionStrategy in src/test/java, so architecture tests pass. However, the application also uses ApplicationModuleInitializer and wants to enable runtime verification.

Resolve the scenario:

1. Move the strategy class into src/main/java/com/acme/fulfillment/architecture.
2. Configure spring.modulith.detection-strategy in src/main/resources/application.properties.
3. Add spring-modulith-core at compile time and spring-modulith-runtime at runtime.
4. Keep the ApplicationModules.verify() test to verify the detected model.
5. Enable spring.modulith.runtime.verification-enabled if the application should verify structure on startup.
6. Confirm orders, stock, and delivery are detected; configuration and shared are handled according to design intent.

Expected outcome: tests and runtime use the same module detection strategy. Runtime components can read a consistent module model, and startup verification executes when the team enables the corresponding configuration.

## Completion criteria

You have mastered this topic when you can explain why runtime features need custom detection in production sources, implement ApplicationModuleDetectionStrategy, register the strategy in production application.properties, declare dependencies with the proper scopes, and distinguish architectural verification in tests from automatic verification on application startup.

References:

- [Spring Modulith — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
