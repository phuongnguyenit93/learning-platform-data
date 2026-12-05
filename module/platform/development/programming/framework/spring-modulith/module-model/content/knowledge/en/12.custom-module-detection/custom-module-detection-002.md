# `getModuleBasePackages(JavaPackage)` and Strategy Input

When the default or **explicitly-annotated** module detection rules do not match an application's structure, Spring Modulith lets you choose which packages become Application Module base packages. That extension point is the **ApplicationModuleDetectionStrategy** interface, with its core method:

~~~java
Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage);
~~~

The method takes a **JavaPackage** object representing the root package that Spring Modulith was initialized to analyze, typically the package containing the **@SpringBootApplication** class. The strategy must return a **Stream<JavaPackage>** consisting of the packages selected as module base packages.

This lesson explains the **JavaPackage** input data, how to traverse and filter packages, how to write a strategy with clear rules, how to register it, and how to verify the resulting module list.

## 1. The role of `getModuleBasePackages()`

Spring Modulith builds the Application Module model from the application's package structure. By default, each direct subpackage of the package containing the Spring Boot application class is treated as a module. When the actual structure has multiple package groups or custom business conventions, you can change how modules are selected using **ApplicationModuleDetectionStrategy**.

This interface resides in the package:

~~~java
org.springframework.modulith.core.ApplicationModuleDetectionStrategy
~~~

The **getModuleBasePackages(…)** method has the following contract:

- The input is **JavaPackage rootPackage**, not a package name as a **String**, **java.lang.Package**, or directory path.
- The input is never **null**.
- The return value is a **Stream<JavaPackage>** that must not be **null**.
- Each returned element is a package that Spring Modulith will treat as the base package of an Application Module.

Spring Modulith invokes the strategy with the package from which the model is initialized. In a typical application, that is the package of the **@SpringBootApplication** class. The strategy is responsible for inspecting the packages underneath and selecting those that match the application's conventions.

## 2. What is `JavaPackage`?

**JavaPackage** is Spring Modulith's abstraction for a Java package in the source-analysis model. This class belongs to **org.springframework.modulith.core** and is built on top of the class model provided by ArchUnit.

Do not confuse **JavaPackage** with:

- **java.lang.Package**: package metadata provided by the JVM at runtime.
- **String**: a package name such as **"com.acme.shop.orders"**.
- **Path** or **File**: a directory path on disk.

A **JavaPackage** carries the information a strategy needs to traverse packages and analyzed types. Commonly used methods include:

| Method | Purpose |
|---|---|
| **getName()** | Gets the fully qualified name, e.g., **com.acme.shop.orders** |
| **getLocalName()** | Gets the last segment, e.g., **orders** |
| **getDirectSubPackages()** | Gets direct subpackages |
| **getSubPackagesMatching(…)** | Finds subpackages matching a predicate |
| **getSubPackagesAnnotatedWith(…)** | Finds subpackages carrying the specified annotation |
| **getClasses()** | Gets the classes belonging to the package within the object's scope |
| **getExposedClasses()** | Gets the public classes exposed by the package |

For example, if **rootPackage** represents **com.acme.shop**, the direct subpackages might be:

~~~text
com.acme.shop                 <- rootPackage
├── orders                    <- getDirectSubPackages()
├── inventory                 <- getDirectSubPackages()
├── payments                  <- getDirectSubPackages()
└── infrastructure            <- getDirectSubPackages()
    └── database              <- deeper nested subpackage
~~~

**getDirectSubPackages()** only returns the immediate child level of the current package. It does not automatically return all deeply nested descendants. If you need to inspect packages across multiple levels, choose an appropriate subpackage traversal API and clearly define which level actually constitutes the module boundary.

## 3. Inspecting strategy input before filtering

A good strategy needs to understand the scope represented by the root package. You can write a simple inspection snippet right inside the method:

~~~java
@Override
public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {

    System.out.println("Application root: " + rootPackage.getName());

    rootPackage.getDirectSubPackages().forEach(candidate ->
        System.out.println(
            candidate.getLocalName() + " -> " + candidate.getName()
        )
    );

    return rootPackage.getDirectSubPackages().stream();
}
~~~

This snippet simply illustrates how to read the data:

- **rootPackage.getName()** tells you which root package Spring Modulith passes into the strategy.
- **getDirectSubPackages()** shows the direct subpackages recognized by the model.
- **getLocalName()** is suitable when the rule is based on the last segment.
- **getName()** is suitable when you need to match the fully qualified name to avoid segment collisions across package groups.

In a real strategy, do not keep **System.out.println()** as a permanent logging mechanism. Use a debugger or tests to inspect the input, then keep the method focused on selecting packages.

## 4. Example: selecting only declared business modules

Suppose the application's root package is **com.acme.shop**, which contains both business packages and technical packages:

~~~text
com.acme.shop
├── orders
├── inventory
├── payments
├── config
├── web
└── common
~~~

The application only wants the three business packages to become modules. You can write an allowlist-based strategy:

~~~java
package com.acme.shop.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_NAMES =
        Set.of("orders", "inventory", "payments");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
            .filter(candidate ->
                MODULE_NAMES.contains(candidate.getLocalName()));
    }
}
~~~

Result:

| Package | Returned? | Reason |
|---|---:|---|
| **com.acme.shop.orders** | Yes | Last segment is **orders** |
| **com.acme.shop.inventory** | Yes | Last segment is **inventory** |
| **com.acme.shop.payments** | Yes | Last segment is **payments** |
| **com.acme.shop.config** | No | Not in allowlist |
| **com.acme.shop.web** | No | Not in allowlist |
| **com.acme.shop.common** | No | Not in allowlist |

The strategy does not construct **ApplicationModule** instances by calling a constructor. It only returns the selected **JavaPackage** instances; Spring Modulith uses those packages to build the module model.

## 5. Using fully qualified names when rules span multiple package groups

**getLocalName()** only returns the last segment. If the structure has multiple subgroups, two packages in different branches can share the same local name.

For example:

~~~text
com.acme.shop
├── business
│   ├── orders
│   └── inventory
├── platform
│   ├── orders
│   └── config
└── integrations
    └── payments
~~~

If you only check **getLocalName().equals("orders")**, both **business.orders** and **platform.orders** may be selected if the strategy traverses those packages. When you need an exact restriction, match **getName()**:

~~~java
private static final Set<String> MODULE_BASE_PACKAGES = Set.of(
    "com.acme.shop.business.orders",
    "com.acme.shop.business.inventory",
    "com.acme.shop.integrations.payments"
);

@Override
public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
    return rootPackage.getDirectSubPackages().stream()
        .flatMap(parent -> parent.getDirectSubPackages().stream())
        .filter(candidate ->
            MODULE_BASE_PACKAGES.contains(candidate.getName()));
}
~~~

This example traverses two package levels because the modules sit under **business** and **integrations**. The **platform.orders** package is not selected because its fully qualified name is not in the allowlist.

Choose a traversal depth that matches the actual structure. Traversing too deeply may accidentally select **internal**, **persistence**, or implementation packages as standalone modules.

## 6. Selecting packages by convention instead of an allowlist

If package naming follows a stable convention, the strategy can use a predicate to select modules. For example, the application places modules under a **business** branch:

~~~text
com.acme.shop
└── business
    ├── orders
    ├── inventory
    └── payments
~~~

You can select the **business** package first and then return its direct subpackages:

~~~java
@Override
public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
    return rootPackage.getDirectSubPackages().stream()
        .filter(candidate -> candidate.getLocalName().equals("business"))
        .flatMap(JavaPackage::getDirectSubPackages);
}
~~~

When you need to find nested packages matching a condition, **getSubPackagesMatching(…)** accepts a **BiPredicate<JavaPackage, String>**. The second argument is the relative package name (trailing name) computed from the current package:

~~~java
return rootPackage.getSubPackagesMatching(
    (candidate, trailingName) ->
        trailingName.startsWith("business.")
            && !trailingName.substring("business.".length()).contains(".")
);
~~~

The second condition restricts results to exactly one segment beneath **business**, such as **business.orders**; it excludes deeper packages like **business.orders.internal**. Only use recursive traversal when the structure follows a clear convention and the selected packages are genuinely module base packages. Otherwise, an allowlist of fully qualified names is usually easier to read and less surprising.

## 7. `getModuleBasePackages` is not the place to create Named Interfaces

**getModuleBasePackages(…)** decides **which packages are modules**. It does not decide which subpackages of a module are exposed as Named Interfaces.

The **ApplicationModuleDetectionStrategy** interface also has a default method **detectNamedInterfaces(JavaPackage basePackage, ApplicationModuleInformation information)** to customize Named Interface detection. If you only override **getModuleBasePackages(…)**, Spring Modulith continues to use its default mechanism to detect Named Interfaces.

Distinction:

| API | Responsibility |
|---|---|
| **getModuleBasePackages(rootPackage)** | Selects Application Modules |
| **detectNamedInterfaces(basePackage, information)** | Customizes Named Interfaces inside a module |
| **@ApplicationModule** | Declares metadata and rules for a module |
| **@NamedInterface** | Exposes a module subpackage under an interface name |

Do not return **orders.spi** from **getModuleBasePackages()** if the goal is only to expose an SPI. Doing so tells the framework to treat that package as its own module base package under the strategy, rather than as a Named Interface belonging to **orders**.

## 8. Registering the strategy with Spring Modulith

After writing the implementation class, register it with the property:

~~~properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
~~~

The property value is the fully qualified name of the strategy class. Place the configuration where appropriate for its intended usage:

- If the strategy is only used for architecture verification and documentation generation in tests, you can place the class and configuration in test sources.
- If Spring Modulith runtime components also need the strategy—such as **ApplicationModuleInitializer**, actuator, or observability support—you must declare **spring-modulith-core** as a compile-time dependency and ensure the strategy is present on the runtime classpath.

The configured strategy must be loadable by the classloader at the time Spring Modulith builds the model. If the property has the wrong class name or the class is missing from the classpath, model creation will fail.

## 9. Verifying the strategy's output

After registering the strategy, write a test to print or assert the module list and verify the structure:

~~~java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class CustomModuleDetectionTests {

    @Test
    void detectsOnlyBusinessModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        Set<String> basePackages = modules.stream()
            .map(module -> module.getBasePackage().getName())
            .collect(Collectors.toSet());

        assertThat(basePackages).containsExactlyInAnyOrder(
            "com.acme.shop.orders",
            "com.acme.shop.inventory",
            "com.acme.shop.payments"
        );

        modules.verify();
    }
}
~~~

The test confirms two separate things:

1. The detected set of packages matches the expected list of business modules.
2. The dependency graph of the detected model conforms to architectural rules when calling **verify()**.

**verify()** cannot determine on its own whether the allowlist in a custom strategy accurately reflects the business domain. An assertion on the list of base packages is necessary to catch cases where the strategy accidentally omits a module or picks the wrong package.

## 10. Common mistakes when implementing a strategy

**Returning Stream<String> instead of Stream<JavaPackage>.** The strategy must return package objects obtained from the model, not package name strings. Use **getName()** for matching, but return the **JavaPackage** itself.

**Returning null.** The contract requires a non-null stream. When no modules are found, return **Stream.empty()**; however, confirm that this is the intended outcome.

**Using getLocalName() when segment names can collide.** Match fully qualified names using **getName()** if there are multiple package branches or modules with identical names.

**Traversing recursively without defining module boundaries.** You can mistakenly select **internal**, **api**, or **persistence** as modules. Clearly identify which package level represents a module before calling deep traversal APIs.

**Confusing the root package with a module package.** The **rootPackage** input is the application package from which Spring Modulith was initialized. The returned module packages must be the base packages beneath that root according to the application structure.

**Assuming the strategy automatically configures Spring component scanning.** **ApplicationModuleDetectionStrategy** governs Spring Modulith's module model. It does not automatically change **@ComponentScan**, JPA entity scanning, or Spring Boot runtime configuration.

**Forgetting to check Named Interfaces.** Selecting the right modules does not mean API subpackages are exposed correctly. Verify Named Interfaces and consumer dependency rules separately.

## 11. Workflow for designing a custom strategy

When building a strategy for an application, follow this sequence:

1. Identify the package containing the **@SpringBootApplication** class; that is the root input of the model.
2. Inspect **rootPackage.getName()** and the list of **getDirectSubPackages()**.
3. Decide whether module base packages sit at the direct level or a deeper nested level.
4. Choose a filtering rule using local names, fully qualified names, annotations, or a naming convention.
5. Return a **Stream<JavaPackage>** made up of packages from the model itself.
6. Register the strategy via **spring.modulith.detection-strategy**.
7. Write assertions verifying the detected set of base packages.
8. Run **ApplicationModules.verify()** to check the dependency graph.
9. Verify Named Interfaces separately if the application needs to customize exposed API packages.

A good custom strategy has clear input, an easily explainable package selection rule, and testable output. When **getModuleBasePackages(…)** selects only the packages that genuinely represent business capabilities, Spring Modulith's verification, documentation, and module testing steps will all rely on a consistent model.

## References

- [Spring Modulith Reference — Fundamentals, Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html): root package input, implementing and registering **ApplicationModuleDetectionStrategy**.
- [Javadoc — ApplicationModuleDetectionStrategy](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html): the **getModuleBasePackages()** contract and Named Interface customization methods.
- [Javadoc — JavaPackage](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html): **getName()**, **getLocalName()**, **getDirectSubPackages()**, and package traversal methods.
