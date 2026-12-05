# Writing a Custom ApplicationModuleDetectionStrategy

## Practice Objectives

In this exercise, you will create a custom application module detection strategy tailored to a Spring Boot application's package conventions. After completing it, you will be able to:

- Explain when Spring Modulith's default rules are not a good fit.
- Write a class implementing ApplicationModuleDetectionStrategy.
- Select the right subpackages of the root package as modules.
- Register the strategy via spring.modulith.detection-strategy.
- Verify the list of detected modules and run ApplicationModules.verify().
- Distinguish configuration used only for tests/documentation from configuration required in production runtime.

This hands-on exercise uses an order fulfillment application with business packages orders, stock, and delivery, alongside technical packages configuration, bootstrap, and observability.

## Scenario and Initial Structure

Assume the Spring Boot application class sits at com.acme.fulfillment. Current package structure:

~~~text
com.acme.fulfillment
├── FulfillmentApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
├── stock
│   ├── StockManagement.java
│   └── internal
├── delivery
│   ├── DeliveryManagement.java
│   └── internal
├── configuration
│   └── PersistenceConfiguration.java
├── bootstrap
│   └── StartupDataLoader.java
└── observability
    └── FulfillmentMetrics.java
~~~

By default, Spring Modulith treats direct subpackages of the root package as application modules. With this layout, configuration, bootstrap, and observability could also be detected as modules, even though the team only wants to govern the business boundaries of orders, stock, and delivery.

We need a concrete rule:

- Only orders, stock, and delivery are business modules.
- Technical packages do not become standalone modules.
- Subpackages such as orders.internal still belong to orders and are not detected as separate top-level modules.

A custom ApplicationModuleDetectionStrategy lets you implement this rule.

## Step 1: Identifying the Root Package and Detection Convention

The root package is the package containing the class annotated with @SpringBootApplication. In this example, that is com.acme.fulfillment.

The strategy receives a JavaPackage representing the root package, iterates over its direct subpackages, and retains only those whose local name appears in the business module list.

| Direct subpackage | Local name | Result |
|---|---|---|
| com.acme.fulfillment.orders | orders | Detected as module |
| com.acme.fulfillment.stock | stock | Detected as module |
| com.acme.fulfillment.delivery | delivery | Detected as module |
| com.acme.fulfillment.configuration | configuration | Ignored |
| com.acme.fulfillment.bootstrap | bootstrap | Ignored |
| com.acme.fulfillment.observability | observability | Ignored |

Using the local name avoids concatenating or comparing full package names in multiple places. However, this rule assumes that business modules are always direct subpackages of the root package.

If a project places modules across multiple root packages or has nested modules, define the convention clearly before writing the strategy. A strategy selecting direct subpackages will not automatically discover modules nested deeper in the package tree.

## Step 2: Creating the Custom Strategy Class

Create BusinessModuleDetectionStrategy.java. If the strategy only serves architecture verification and documentation generation in tests, place the file in src/test/java. For example:

~~~text
src/test/java
└── com/acme/fulfillment/architecture
    └── BusinessModuleDetectionStrategy.java
~~~

Class contents:

~~~java
package com.acme.fulfillment.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_NAMES =
        Set.of("orders", "stock", "delivery");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(
            JavaPackage rootPackage) {

        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate ->
                MODULE_NAMES.contains(candidate.getLocalName())
            );
    }
}
~~~

There are three key parts:

1. MODULE_NAMES lists the packages permitted to become modules.
2. getDirectSubPackages() retrieves direct subpackages of the root package.
3. getLocalName() returns the trailing segment name of the package, such as orders or stock.

The method returns Stream<JavaPackage>, matching the contract of ApplicationModuleDetectionStrategy. Spring Modulith uses the returned packages as module base packages.

Do not return the root package, technical packages, or internal subpackages like orders.internal. Returning both orders and orders.internal can unintentionally create nested module structures.

## Step 3: Registering the Strategy via application.properties

Create or update src/test/resources/application.properties:

~~~properties
spring.modulith.detection-strategy=com.acme.fulfillment.architecture.BusinessModuleDetectionStrategy
~~~

The value must be the fully qualified class name, including package and class name. The strategy class must be on the test classpath when verification runs.

Spring Modulith recognizes built-in strategy values like direct-subpackages and explicitly-annotated. If the configured value is not a built-in strategy name, Spring Modulith interprets it as the class name of a custom implementation.

Do not specify a short class name like BusinessModuleDetectionStrategy when the class lives in the architecture package. The fully qualified name ensures Spring Modulith finds the right class during initialization.

## Step 4: Writing Tests to Verify Detection Results

Create a test in the root package so the model is built from the right application class:

~~~text
src/test/java
└── com/acme/fulfillment
    └── ModularityDetectionTests.java
~~~

Test contents:

~~~java
package com.acme.fulfillment;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityDetectionTests {

    @Test
    void detectsOnlyBusinessModules() {
        var modules = ApplicationModules.of(FulfillmentApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("stock")).isPresent();
        assertThat(modules.getModuleByName("delivery")).isPresent();

        assertThat(modules.getModuleByName("configuration")).isEmpty();
        assertThat(modules.getModuleByName("bootstrap")).isEmpty();
        assertThat(modules.getModuleByName("observability")).isEmpty();

        modules.verify();
    }
}
~~~

The assertions check both sides:

- Business modules must be detected.
- Technical packages must not appear as application modules.

Finally, verify() checks architectural rules against the constructed model. If the strategy selects the wrong packages, the test catches it immediately when verifying the module list.

You can also print the model to the console for further inspection:

~~~java
var modules = ApplicationModules.of(FulfillmentApplication.class);
modules.forEach(System.out::println);
~~~

The output should contain orders, stock, and delivery. Do not rely solely on module count; inspect module names and base packages to catch cases where an unintended package was picked instead of an expected one.

## Step 5: Extending the Rule When Adding a New Module

Suppose the team adds a returns module. If still using an explicit allowlist, update the strategy:

~~~java
private static final Set<String> MODULE_NAMES =
    Set.of("orders", "stock", "delivery", "returns");
~~~

Then update the test to confirm returns is detected.

Using an explicit list works well when the number of modules is small and the team wants strict control over which modules enter the model. The trade-off is having to update the strategy and test each time a module is added.

If the organization follows a stable package naming convention, you can use a naming rule instead. For example, all business modules live in direct subpackages whose names start with business:

~~~java
return rootPackage.getDirectSubPackages().stream()
    .filter(candidate ->
        candidate.getLocalName().startsWith("business")
    );
~~~

With this approach, the team can name packages like businessOrders or businessInventory. However, package naming must remain consistent across the project. An overly broad rule could accidentally pull technical packages into the model.

Do not adopt a naming convention just to save a few lines of configuration if the module list may evolve unpredictably. Pick a rule that is easy to explain, covered by tests, and aligned with how the codebase is organized.

## Step 6: Comparing with Built-in Strategies

Before maintaining a custom strategy, verify that the built-in strategies cannot meet your needs.

| Strategy | Module selection approach | When to use |
|---|---|---|
| direct-subpackages | Selects all direct subpackages | Root package contains only modules |
| explicitly-annotated | Selects only packages annotated with @ApplicationModule or jMolecules @Module | Team wants to declare modules directly on packages |
| Custom strategy | Selects packages via naming conventions or custom logic | Project structure requires bespoke rules |

If the root package contains only orders, stock, and delivery, the default strategy is usually sufficient. If the team prefers declaring modules with annotations, explicitly-annotated may fit better. Maintain a custom strategy only when you have specific rules that neither built-in option can express.

A custom strategy can also override detectNamedInterfaces() to customize how named interfaces are discovered inside each module. That is a separate responsibility from selecting module base packages. In this exercise, we implement only getModuleBasePackages() to keep the scope focused.

## Step 7: Moving the Strategy to Production When Needed at Runtime

If the custom strategy only serves ApplicationModules.verify() and Documenter in tests, keeping the class and configuration in test sources is enough.

If the application uses Spring Modulith runtime components—such as ApplicationModuleInitializer, actuator endpoints, or observability—the runtime needs to load the same strategy. In that case:

- Move BusinessModuleDetectionStrategy.java to src/main/java.
- Move the spring.modulith.detection-strategy property to src/main/resources/application.properties.
- Ensure spring-modulith-core is on the compile classpath.
- If using runtime auto-configuration, declare spring-modulith-runtime according to the appropriate runtime setup.

Structure after moving:

~~~text
src
├── main
│   ├── java
│   │   └── com/acme/fulfillment
│   │       ├── FulfillmentApplication.java
│   │       └── architecture
│   │           └── BusinessModuleDetectionStrategy.java
│   └── resources
│       └── application.properties
└── test
    └── java
        └── com/acme/fulfillment
            └── ModularityDetectionTests.java
~~~

Do not maintain two separate strategy implementations for test and production. If the two environments select modules by different rules, tests may verify one architecture while the application runs with another.

## Step 8: Troubleshooting Common Issues

**Strategy class not found.** Check the fully qualified name in spring.modulith.detection-strategy, the package declaration in the Java file, and which source set contains the class. If configuration is in test resources, the class must be in the test source set.

**No modules detected.** Check the root package of FulfillmentApplication, package local names, and MODULE_NAMES. Ensure the application class sits in the parent package of orders, stock, and delivery.

**Technical packages detected as modules.** Check the filter predicate. If the strategy returns all direct subpackages or uses too broad a prefix, configuration and bootstrap may slip into the list.

**New module does not appear.** With an explicit allowlist of names, add the module name to MODULE_NAMES and update assertions. With a naming convention, confirm the new package actually follows the convention.

**Subpackages turned into separate modules.** Return only direct subpackages of rootPackage. Do not traverse the package tree recursively unless you explicitly intend to create nested application modules.

**Tests pass but runtime uses a different list.** Check the location of the strategy class and application.properties. If runtime components need the strategy, both must live in production sources.

**Verification reports dependency errors after modules are detected.** This may be a genuine architectural violation rather than a detection issue. Inspect the source module, target module, and referenced package; fix the dependency or expose the API properly.

## Complete Hands-On Exercise

Walk through these steps on a sample Spring Boot application:

1. Create root package com.acme.fulfillment and class FulfillmentApplication.
2. Create three business packages: orders, stock, and delivery.
3. Create technical packages: configuration, bootstrap, and observability.
4. Write BusinessModuleDetectionStrategy selecting only the three business packages.
5. Register the strategy via spring.modulith.detection-strategy in test resources.
6. Write ModularityDetectionTests confirming the three modules are detected and the three technical packages are ignored.
7. Call ApplicationModules.verify() to check the structure.
8. Add a returns module and update the strategy and assertions.
9. If the application uses runtime components, move the strategy and configuration to production sources.
10. Print the module list to inspect the final result.

Expected outcome:

| Module name | Base package |
|---|---|
| orders | com.acme.fulfillment.orders |
| stock | com.acme.fulfillment.stock |
| delivery | com.acme.fulfillment.delivery |
| returns | com.acme.fulfillment.returns |

The packages configuration, bootstrap, and observability do not appear in the module list. Subpackages like orders.internal remain part of orders.

## Completion Criteria

The exercise is complete when you can:

- Implement ApplicationModuleDetectionStrategy with the getModuleBasePackages() method.
- Use JavaPackage to traverse subpackages and select modules according to clear rules.
- Register the strategy via spring.modulith.detection-strategy.
- Write tests verifying selected modules and excluded packages.
- Run ApplicationModules.verify() on the resulting model.
- Explain when the strategy belongs in test sources versus when it must move to production sources.

References:

- [Spring Modulith — Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
