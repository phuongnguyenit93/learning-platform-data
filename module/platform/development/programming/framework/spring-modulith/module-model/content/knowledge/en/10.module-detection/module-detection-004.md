# Detection Based on the Main Spring Boot Class Package

Spring Modulith uses the package of the Spring Boot application class as the starting point for detecting application modules. Under the default strategy, each direct sub-package of this package is recognized as a module. Therefore, the package location of the `@SpringBootApplication` class in the source code determines the scope Spring Modulith examines when building the module model.

For example, if `ShopApplication` resides in the package `com.acme.shop`, the packages `com.acme.shop.catalog`, `com.acme.shop.order`, and `com.acme.shop.customer` will be recognized as modules. If the application class is placed in `com.acme.shop.bootstrap`, Spring Modulith takes `com.acme.shop.bootstrap` as the root; `com.acme.shop.catalog` and `com.acme.shop.order` are then no longer direct sub-packages of this root.

After this lesson, you will be able to:

- Identify the root package from the Spring Boot application class.
- Predict the modules detected from the application class's package location.
- Recognize the mistake of placing the application class too deep in the package tree.
- Distinguish the package used for module detection from Spring Boot's component scan scope.
- Add root packages using `@Modulithic` and verify the model with `ApplicationModules`.

## 1. The Application Class's Package Is the Root Package

A Spring Boot application typically has a main class annotated with `@SpringBootApplication`:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, the package of `ShopApplication` is `com.acme.shop`. Spring Modulith uses that package as the root package when building the model from the application class. With the default `directSubPackage` detection strategy, the direct sub-packages are the detected modules.

```text
com.acme.shop                         <- root package
├── ShopApplication.java
├── catalog                           <- module: catalog
│   ├── CatalogService.java
│   └── internal
│       └── ProductRepository.java
├── order                             <- module: order
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
└── customer                          <- module: customer
    └── CustomerService.java
```

The detection result is three modules: `catalog`, `order`, and `customer`. The module name is derived from the module package, so `com.acme.shop.order` has the logical name `order`.

Deeper packages such as `com.acme.shop.order.internal` belong to the `order` module. They do not automatically become sibling modules. This is why the package structure should reflect business boundaries directly beneath the root package.

## 2. What Happens If the Application Class Is Placed Too Deep?

Suppose a project has the structure:

```text
com.acme.shop
├── catalog
├── order
└── bootstrap
    └── ShopApplication.java
```

The `ShopApplication` class declares:

```java
package com.acme.shop.bootstrap;

@SpringBootApplication
public class ShopApplication {
    // main(...)
}
```

The root package Spring Modulith derives from the application class is now `com.acme.shop.bootstrap`. Under the `directSubPackage` strategy, Spring Modulith searches for direct sub-packages beneath that root. `catalog` and `order` are sibling packages alongside `bootstrap`, so they are not detected as child modules of the `com.acme.shop.bootstrap` root.

For a predictable application model, place the application class in the shared package above the modules:

```text
com.acme.shop
├── ShopApplication.java              <- place the application class here
├── bootstrap
│   └── StartupConfiguration.java
├── catalog
├── order
└── customer
```

If an architectural reason requires the application class to reside in a separate package, proactively configure additional root packages instead of assuming Spring Modulith will automatically infer the parent package.

## 3. Java Package Names Determine Structure, Not Displayed Folder Names

Java determines packages by the `package` declaration in source code. In a standard project, directory paths mirror package names, yet what Spring Modulith analyzes are the packages of compiled types.

For example:

```java
package com.acme.shop.order;

public class OrderService {
}
```

This type belongs to `com.acme.shop.order`, regardless of whether the file is named `OrderService.java` and which source set it is stored in. To keep module detection clear, maintain consistency between `package` declarations and the source directory structure.

Do not place the `@SpringBootApplication` class in the default package or an overly broad package such as `com`. An overly broad root can pull unrelated namespaces into the analysis scope; an overly deep root can miss business modules that are sibling packages. Choose a root package that expresses the boundary of a single application.

## 4. Modulith Root Package and Component Scan Are Two Separate Concepts

`@SpringBootApplication` also activates Spring Boot's component scan. By default, Spring Boot scans the application class's package and its sub-packages for beans. The `scanBasePackages` attribute can alter the component scan scope.

For example:

```java
@SpringBootApplication(scanBasePackages = {
        "com.acme.shop",
        "com.acme.shared"
})
public class ShopApplication {
}
```

The declaration above adjusts where Spring Boot looks for components. It should not be treated as a way to declare additional root packages for the Spring Modulith model. Spring Modulith provides its own configuration for that via `@Modulithic(additionalPackages = ...)`.

Distinguishing responsibilities:

| Configuration | Purpose |
|---|---|
| Package of `ShopApplication` | Default root package for Spring Modulith module detection |
| `@SpringBootApplication(scanBasePackages = ...)` | Packages Spring Boot scans to find components |
| `@Modulithic(additionalPackages = ...)` | Additional root packages included in the Spring Modulith model |
| `spring.modulith.detection-strategy` | How module base packages are selected inside root packages |

A bean being found by Spring component scan does not automatically prove that its package has been recognized as an application module. Inspect the Modulith model separately.

## 5. Adding Root Packages with `@Modulithic`

When an application needs to analyze an additional independent namespace, you can use `@Modulithic` on the application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

In this configuration, `com.acme.shop` remains the root taken from the application class's package; `com.acme.shared` is added as another root package for Modulith analysis. Sub-packages of each root are processed according to the active detection strategy.

You can specify multiple additional packages:

```java
@Modulithic(additionalPackages = {
        "com.acme.shared",
        "com.acme.integration"
})
@SpringBootApplication
public class ShopApplication {
}
```

Only add root packages that truly belong to the architectural scope to be verified. If a namespace contains only shared libraries and is not an application module, consider the shared modules mechanism or an organization suited to that purpose rather than turning every package into a business module.

## 6. Choosing the Right Class When Creating `ApplicationModules`

In an architectural test, the class passed to `ApplicationModules.of(...)` determines the application from which the model is built:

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

Pass the main application class of the application under test. If you accidentally pass a configuration class nestled deep inside `com.acme.shop.bootstrap`, that package can become the starting point of the model built from that class, leading to detection results that differ from the intended model.

To observe discovered modules before verifying:

```java
var modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
modules.verify();
```

When reading the output, match the logical name and base package of each module against the actual package tree. If a module is missing, check the application class's package, the detection strategy, and `additionalPackages` configuration before editing individual module metadata.

## 7. Package Design Checklist for the Application Class

When initializing or refactoring a Spring Modulith application, check:

1. The `@SpringBootApplication` class resides in the application's common root package.
2. Each business module is a direct sub-package of the root under the default strategy.
3. Deeper packages are organized inside the module that owns them.
4. `scanBasePackages` is not confused with Spring Modulith's root package.
5. Additional independent root packages are declared via `@Modulithic(additionalPackages = ...)` when needed.
6. Tests pass the right application class to `ApplicationModules.of(...)`.
7. `ApplicationModules.verify()` runs in the project's architectural test suite.

## 8. Key Takeaways

The package of the Spring Boot application class is the default root package for Spring Modulith module detection. Under the `directSubPackage` strategy, direct sub-packages of the root are application modules; deeper sub-packages belong to their parent module. Placing the application class too deep can leave business modules outside the detection scope. `scanBasePackages` controls Spring Boot component scanning, whereas `@Modulithic(additionalPackages = ...)` adds root packages to the Modulith model. Always construct the model using the proper application class and verify the results with `ApplicationModules.verify()`.

## References

- [Spring Modulith Fundamentals – Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules)
- [Spring Modulith Fundamentals – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.detection)
- [Spring Modulith API – `@Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Boot – `@SpringBootApplication` and component scan](https://docs.spring.io/spring-boot/reference/using/using-the-springbootapplication-annotation.html)
