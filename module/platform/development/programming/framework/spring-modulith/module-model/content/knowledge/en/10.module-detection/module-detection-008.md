# Packages Misidentified as Modules

Spring Modulith infers Application Modules from the application's package structure. Under the default strategy, **every direct sub-package of the package containing the @SpringBootApplication class is treated as the base package of a module**. This rule is straightforward to use when the application is organized by business capability, yet it can create unintended modules if the root package contains technical folders such as **config**, **common**, **web**, **persistence**, or **utils**.

For example, if **com.acme.shop.config** only contains Spring configuration shared across the whole application, Spring Modulith recognizing it as a **config** module can cause the dependency graph not to reflect true business boundaries. This lesson guides you through recognizing that situation, reorganizing packages, and choosing an appropriate module detection strategy.

## 1. The Default Detection Rule

Spring Modulith takes the package of the Spring Boot application class as the application root package. That class is typically annotated with **@SpringBootApplication** and contains the **main(…)** method.

For example:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

With the application root package **com.acme.shop**, the default strategy treats the following direct sub-packages as modules:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
├── customers
├── config
├── common
├── web
└── persistence
~~~

Spring Modulith does not automatically infer that **orders**, **inventory**, and **customers** are business domains while **config**, **common**, **web**, and **persistence** are technical layers. All of them sit at the same package level, so all of them can be recognized as Application Modules.

The default rule inspects only **direct sub-packages** of the application root. Packages nested inside a module, such as **com.acme.shop.orders.internal.persistence**, belong by default to the **orders** module; they do not automatically become separate modules.

## 2. Why Are Technical Packages Easily Misidentified?

The problem typically arises when an application is organized by technical layer at the top level:

~~~text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   └── CustomerController.java
├── service
│   ├── OrderService.java
│   └── CustomerService.java
├── repository
│   ├── OrderRepository.java
│   └── CustomerRepository.java
└── config
    └── PersistenceConfiguration.java
~~~

Under the default rule, **controller**, **service**, **repository**, and **config** can be recognized as four separate modules. In that case, classes belonging to the same business flow, such as order placement, end up scattered across multiple technical modules.

The consequences are visible in the dependency graph:

- **controller** depends on **service**.
- **service** depends on **repository**.
- The **orders** and **customers** business areas are no longer represented as modules with clear ownership.
- Dependency rules are checked along technical boundaries instead of business boundaries.

Spring Modulith can accurately verify the graph inferred from packages, yet it cannot tell on its own whether that package grouping properly represents the application's business capabilities. Therefore, accurate module detection requires combining framework rules with the team's design decisions.

## 3. Distinguishing Real Modules from Technical Packages

Not every package named **common**, **shared**, or **config** is wrong. You must examine the actual responsibility of the package.

| Indicator | Likely an Application Module | Usually Just a Technical Package |
|---|---|---|
| Responsibility | Owns a clear business capability or domain | Groups classes by framework or technical layer |
| API | Has a contract that other modules intentionally use | Mainly holds shared helpers, configuration, or adapters |
| Internals | Has logic and implementation details managed by the module itself | Lacks an independent business boundary |
| Dependencies | Can be described by inter-module relationships | Cross-cuts multiple business domains simply because they share a layer |
| Change | Can evolve a business capability relatively independently | Changing one business flow often requires editing multiple technical packages |

For example, **shared** can be a valid module if it owns a stable shared capability with a clear API intentionally consumed by other modules. But if **shared** is just a dumping ground for classes with no clear home, it does not establish a good boundary.

Similarly, **config** can be a meaningful module if it manages an independent configuration capability that is intentionally exposed. If it merely contains Spring Boot configuration, datasource setup, and application-wide bean wiring, it usually should not be treated as a business module.

## 4. Organizing Packages by Business Module

Instead of placing packages by technical layer at the application root level, move classes into the modules that own the business capability:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       ├── OrderService.java
│       ├── OrderController.java
│       ├── persistence
│       │   └── JpaOrderRepository.java
│       └── config
│           └── OrderConfiguration.java
├── customers
│   ├── CustomerDirectory.java
│   └── internal
│       ├── CustomerService.java
│       ├── CustomerController.java
│       └── persistence
│           └── JpaCustomerRepository.java
└── inventory
    ├── InventoryManagement.java
    └── internal
        ├── InventoryService.java
        └── persistence
            └── JpaInventoryRepository.java
~~~

In this structure:

- **orders**, **customers**, and **inventory** are the business modules.
- Controllers, service implementations, repositories, and module-specific configurations are placed inside their owning modules.
- The **internal** package and its sub-packages belong by default to the parent module and do not automatically become separate modules.
- Other modules should only use the API package or Named Interfaces exposed by the owning module.

If there is genuinely application-wide configuration, you can place configuration classes in the application root package or a configuration location suited to the startup mechanism. Avoid creating top-level technical packages solely to collect classes from multiple business domains.

## 5. Checking Which Modules Spring Modulith Actually Recognizes

Do not just look at the folder structure in the IDE. Inspect the model built from the application class itself:

~~~java
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionInspection {

    public static void main(String[] args) {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.stream()
            .map(module -> module.getBasePackage().getName())
            .sorted()
            .forEach(System.out::println);
    }
}
~~~

This snippet prints the base package of each module Spring Modulith recognizes. If the output includes packages such as **com.acme.shop.config**, **com.acme.shop.web**, or **com.acme.shop.persistence**, check whether they are truly intended module boundaries or merely technical packages.

You can check which module owns a specific package:

~~~java
var owner = modules.getModuleForPackage("com.acme.shop.config");

owner.ifPresent(module ->
    System.out.println(module.getBasePackage().getName())
);
~~~

**getModuleForPackage(…)** helps answer which module in the model a given package belongs to. This is a useful way to investigate a class or package that has been classified unexpectedly.

## 6. Choosing the explicitly-annotated Strategy

If the application root contains many technical packages and you only want explicitly marked packages to become modules, you can switch to the **explicitly-annotated** strategy.

In **application.properties**:

~~~properties
spring.modulith.detection-strategy=explicitly-annotated
~~~

Then annotate the root package of each module with **@ApplicationModule** in **package-info.java**:

~~~java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
~~~

Do the same for the remaining modules:

~~~java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.customers;
~~~

~~~java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
~~~

This strategy treats only packages annotated with Spring Modulith's **@ApplicationModule** or jMolecules' **@Module** as module base packages. Unannotated technical packages such as **config**, **web**, and **persistence** will not automatically become modules simply because they sit directly beneath the application root.

Keep in mind that every module intended to participate in the model must be annotated. If you forget the annotation, that package will not be detected as a module under this strategy.

**@NamedInterface** does not replace **@ApplicationModule**. A Named Interface exposes additional APIs inside an already recognized module; it does not mark a package as a new module.

## 7. Using a Custom ApplicationModuleDetectionStrategy When Custom Rules Are Needed

If the module list can be determined by a stable convention, yet you do not want to add annotations to every package, you can write an **ApplicationModuleDetectionStrategy**.

For example, the application only considers **orders**, **customers**, and **inventory** as modules:

~~~java
package com.acme.shop.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_PACKAGES =
        Set.of("orders", "customers", "inventory");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate ->
                MODULE_PACKAGES.contains(candidate.getLocalName()));
    }
}
~~~

Register the strategy in **application.properties** using the fully qualified class name:

~~~properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
~~~

Spring Modulith calls **getModuleBasePackages(…)** with the application root package. The strategy returns the **JavaPackage** instances chosen as module base packages. In this example, **config**, **web**, **common**, or **persistence** packages are excluded from the list because they are not in the defined module set.

A custom strategy is useful when detection rules rely on naming conventions, multi-group structures, or custom metadata. However, keep detection logic simple and easy to test. An explicitly declared list of modules is often easier to maintain than a complex inference algorithm.

If the strategy is used only for verification and documentation generation in tests, place the implementation and corresponding configuration in test sources. If Spring Modulith runtime components also need to use that strategy, ensure the implementation and **spring-modulith-core** are present on the runtime classpath as described in the official guide.

## 8. Distinguishing additionalPackages from the Module Detection Strategy

**@Modulithic(additionalPackages = …)** lets you declare extra root packages for Spring Modulith to start detecting modules outside the application class's package. It addresses cases where an application has multiple root packages.

For example:

~~~java
@org.springframework.modulith.Modulithic(
    additionalPackages = "com.acme.shared"
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {
}
~~~

This is not a filter for excluding technical packages within the application root. For each configured root package, the module detection strategy is still applied. If the issue is that **config** or **web** is being misidentified, adjust the package structure or detection strategy instead of using **additionalPackages**.

## 9. Verifying After Fixing Module Detection

After reorganizing packages or changing the detection strategy, write an architectural test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.stream()
            .map(module -> module.getBasePackage().getName())
            .forEach(System.out::println);

        modules.verify();
    }
}
~~~

When reading the results:

1. Confirm that the list of base packages matches the intended business capabilities.
2. Verify that technical packages no longer appear as unintended standalone modules.
3. Verify that nested packages inside each module still belong to their owning module.
4. Run **verify()** to catch dependency cycles, internal package accesses, and dependencies outside the allowed list.

**verify()** checks the structure and dependency rules of the detected model. It does not determine on its own whether **common** or **config** is a sensible business boundary. Therefore, inspect the module list rather than relying solely on the PASS/FAIL result of verification.

## 10. Common Mistakes When Fixing Module Detection

**Merely renaming technical packages.** Renaming **service** to **services** or **common** to **shared** does not solve the issue if the package still sits directly under the application root. The default strategy still recognizes it as a module.

**Putting all technical packages into a common module.** This can create a module with overly broad responsibilities and make business modules depend on a hard-to-control shared area. Only create a shared module when there is a clear capability and contract.

**Annotating every package with @ApplicationModule.** Under the explicitly-annotated strategy, the annotation turns a package into a module base package. Do not annotate **internal**, **persistence**, or **config** if they are only implementation details.

**Using @NamedInterface to create a module.** A Named Interface only exposes a package belonging to an existing module. It does not replace a module detection strategy.

**Placing the @SpringBootApplication class too deep.** The application root package is inferred from the application class's package. If this class resides in **com.acme.shop.bootstrap**, the default strategy starts from that package. Place the application class at an appropriate root or configure additional root packages intentionally.

**Skipping the module list after changing the strategy.** A passing **verify()** test does not guarantee the module list matches intent. Print or assert the base packages of modules as part of your review.

## 11. Workflow for Handling Misidentified Packages

When a technical package appears as a module, follow this sequence:

1. Identify the package of the **@SpringBootApplication** class; this is the starting point for module detection.
2. List the modules using **ApplicationModules.of(ShopApplication.class)**.
3. Compare each module's base package against real business boundaries.
4. If a package is only a technical layer, move its classes into the owning business module.
5. If the structure cannot be reorganized immediately, consider **explicitly-annotated** or a custom detection strategy.
6. Annotate the proper business modules if using the explicitly-annotated strategy.
7. Re-check the module list and run **ApplicationModules.verify()**.

When packages are organized by business ownership, Spring Modulith can build a dependency graph that accurately reflects the modules the team wants to govern. This makes architectural rules, API packages, and Named Interfaces much more meaningful during modular monolith development.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): default module detection rules, explicitly-annotated, custom strategy, and additional packages.
- [Javadoc — ApplicationModuleDetectionStrategy](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html): **directSubPackage()**, **explicitlyAnnotated()**, and **getModuleBasePackages()**.
- [Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): inspecting detected modules via **stream()** and **getModuleForPackage()**.
- [Javadoc — JavaPackage](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html): accessing package names and direct sub-packages.
