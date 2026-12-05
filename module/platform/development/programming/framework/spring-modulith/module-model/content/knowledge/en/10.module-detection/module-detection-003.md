# How Are Module Packages Without Annotations Recognized?

In the default configuration, Spring Modulith recognizes application modules based on package structure. The package containing the Spring Boot application class is the root package; each direct sub-package of the root package is treated as an application module. Therefore, a package such as `com.acme.shop.catalog` is still recognized as the `catalog` module even without a `package-info.java` file or `@ApplicationModule` annotation.

Deeper sub-packages belong by default to the recognized module. For instance, `com.acme.shop.catalog.internal` is an internal part of the `catalog` module and does not automatically become a standalone module. This rule lets teams start organizing a modular monolith using packages first, then add metadata when finer boundary control is needed.

After this lesson, you will be able to:

- Identify the root package Spring Modulith uses to detect modules.
- Recognize modules from direct sub-packages without requiring annotations.
- Distinguish sub-packages belonging to a module from nested application modules.
- Inspect detection results using `ApplicationModules`.
- Know when to switch to an explicit or custom detection strategy.

## 1. Where Does the Root Package Start?

Spring Modulith uses the package of the Spring Boot application class as the root package. This is typically the class annotated with `@SpringBootApplication` and containing the `main(…)` method.

For example:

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

In this example, the root package is `com.acme.shop`. With the default strategy, Spring Modulith treats its direct sub-packages as module packages.

```text
com.acme.shop                         <- root package
├── ShopApplication.java
├── catalog                           <- application module: catalog
│   ├── CatalogService.java
│   └── internal
│       └── ProductRepository.java
├── order                             <- application module: order
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
└── customer                          <- application module: customer
    └── CustomerService.java
```

From this structure, Spring Modulith discovers three modules: `catalog`, `order`, and `customer`. A module's logical name is derived from the last segment of the package name: `com.acme.shop.catalog` has the module name `catalog`.

The key thing to remember is that `catalog.internal` is not a direct sub-package of `com.acme.shop`; it is a sub-package of the `catalog` module. Hence, this package belongs to the internal structure of the `catalog` module.

## 2. `@ApplicationModule` Is Not Required for Recognition

With the default `directSubPackage` strategy, simply placing a package at the right position in the package tree is enough for Spring Modulith to recognize the module. For example, the package `com.acme.shop.order` can contain only Java classes:

```java
package com.acme.shop.order;

import org.springframework.stereotype.Service;

@Service
public class OrderService {

    public void placeOrder() {
        // Handle order placement logic
    }
}
```

This package is recognized as the `order` module even without a `package-info.java` file.

`@ApplicationModule` is an optional annotation to declare metadata or change how a module behaves, for example:

- Specifying `allowedDependencies` to restrict which modules it may depend on.
- Switching the module to the `OPEN` type.
- Declaring a sub-package as a nested application module.

For instance, when you need to restrict the dependencies of the `order` module, you can add `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.order;
```

Adding the annotation here attaches rules to an already recognized module. The annotation is not a prerequisite for `com.acme.shop.order` to become a module under the default strategy.

## 3. Which Module Do Deeper Sub-packages Belong To?

A module can organize its code into multiple sub-packages. For example:

```text
com.acme.shop
└── order                              <- order module
    ├── OrderService.java
    ├── application
    │   └── PlaceOrder.java
    ├── domain
    │   └── Order.java
    └── internal
        └── OrderRepository.java
```

Without nested module detection configuration, the `application`, `domain`, and `internal` packages all belong to the `order` module. They do not automatically become sibling application modules alongside `order`.

If a module package has no sub-packages at all, it is a simple application module. The module's API then consists of the `public` types in that package itself; package-private types can be kept as internal details because code in other packages cannot reference them under Java access rules.

With the default `CLOSED` module type, the module's root package is the default API for other modules. Sub-packages such as `order.internal` are considered internal. Other modules should not depend on types located there, even if a Java type is declared `public`. This architectural rule is enforced by Spring Modulith via `ApplicationModules.verify()`; the Java compiler may still allow compiling a `public` reference that violates module boundaries.

Inside a module, classes in sub-packages may need to access one another. Because Java's package-private visibility only permits access within the same package, types shared across sub-packages may need to be declared `public`. Doing so does not turn a sub-package into part of the module's public API.

## 4. When Does a Sub-package Become a Nested Application Module?

Since Spring Modulith 1.3, a module can contain nested application modules. For a sub-package to become a nested module inside, you must declare it explicitly with `@ApplicationModule`.

For example, to split out `shipping` from the `order` module, create:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.order.shipping;
```

The package tree after declaration:

```text
com.acme.shop
└── order                              <- parent module
    ├── OrderService.java
    ├── internal
    │   └── OrderRepository.java
    └── shipping                       <- nested module
        ├── package-info.java          <- @ApplicationModule
        ├── ShippingService.java
        └── internal
            └── CarrierGateway.java
```

`order.shipping` is now a nested application module inside `order`. Access rules between the nested module and the parent module are managed separately by Spring Modulith. If `order.shipping` has no annotation and is not selected as a module by a custom strategy, it remains a sub-package belonging to the `order` module.

## 5. Changing the Module Detection Strategy

The default strategy fits business-aligned package structures, though some projects may want to recognize only explicitly marked packages.

Spring Modulith supports the `explicitly-annotated` strategy. When configured:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Spring Modulith only treats packages annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` as module base packages. In this mode, an unannotated `com.acme.shop.order` package will not be detected merely because it is a direct sub-package of the root package.

Consequently, the exact same package tree can yield different results depending on the strategy:

| Package | `directSubPackage` (default) | `explicitly-annotated` |
|---|---|---|
| `com.acme.shop.catalog` without annotation | Detected | Not detected |
| `com.acme.shop.order` with `@ApplicationModule` | Detected | Detected |
| `com.acme.shop.order.shipping` with `@ApplicationModule`, inside recognized `order` module | Recognized as nested module | Detected per explicit configuration |

When you need to select modules using a custom convention, you can implement `ApplicationModuleDetectionStrategy`. The strategy receives the root package and returns the packages selected as module base packages. Register the implementation using the `spring.modulith.detection-strategy` property with its fully qualified class name.

Example implementation skeleton:

```java
package com.acme.shop;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

class ShopModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage basePackage) {
        // Select module packages according to the project's convention.
        return basePackage.getDirectSubPackages().stream()
                .filter(pkg -> pkg.getLocalName().endsWith("Module"));
    }
}
```

Register the strategy:

```properties
spring.modulith.detection-strategy=com.acme.shop.ShopModuleDetectionStrategy
```

The example above selects only direct sub-packages whose names end with `Module`. Replace the filter with your project's convention. If the default strategy already matches your package structure, there is no need to create a custom implementation.

## 6. Adding Root Packages with `@Modulithic`

Normally, Spring Modulith starts from the package containing the application class. If the application has an additional independent namespace that needs to be analyzed as another root package, you can configure `additionalPackages` on `@Modulithic`:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

With this configuration, Spring Modulith also applies module detection to the additional root package `com.acme.shared`. Direct sub-packages of the additional root are processed according to the configured detection strategy.

`@Modulithic` is where you customize how Spring Modulith analyzes the whole application, such as additional root packages, system name, or shared modules. It does not replace the default strategy's direct sub-package detection rule.

## 7. Observing Results with `ApplicationModules`

You can construct the module model from the application class and print the results to check which packages Spring Modulith recognized:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

The output lists the logical name, base package, and Spring beans belonging to each module. Check the following points:

1. Is the root package indeed the package containing `ShopApplication`?
2. Is each direct sub-package recognized as a module as expected?
3. Do deeper sub-packages belong to their parent module or have they been declared as nested modules?
4. Are internal packages being referenced illegally by other modules?
5. If using `explicitly-annotated`, do all modules that should be detected have the appropriate annotation?

`ApplicationModules.verify()` helps detect dependencies that violate module rules. You should place this call inside a JUnit architectural test to run alongside the project's automated test suite:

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

## 8. Key Takeaways

In the default configuration, Spring Modulith takes the package of the `@SpringBootApplication` class as the root and automatically recognizes each direct sub-package as an application module. Deeper sub-packages belong by default to the parent module; creating a nested module requires an explicit declaration via `@ApplicationModule`. An annotation is not required for module recognition under the default strategy, though it can add metadata such as `allowedDependencies` or `type`. If switching to `explicitly-annotated`, packages without an annotation will not be detected solely by their position in the package tree. Use `ApplicationModules.of(ShopApplication.class)` and `verify()` to observe and verify the actual model.

## References

- [Spring Modulith Fundamentals – Simple and Advanced Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules)
- [Spring Modulith Fundamentals – Nested Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.nested)
- [Spring Modulith Fundamentals – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.detection)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
