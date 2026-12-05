# Classpath Scanning and Inferring Package Structure

Spring Modulith can inspect the source code structure of a Spring Boot application to build a model of its application modules. The central API for this task is `ApplicationModules`. When given an application class or base package, Spring Modulith analyzes the classes and packages beneath that starting point, then infers which modules exist, which packages belong to each module, and which parts are API versus internal.

In `SPRING_MODULITH_MODULE_MODEL`, understanding how classpath scanning and package structure inference work is foundational for reading business boundaries, identifying public APIs, and checking inter-module dependencies. This lesson focuses on creating the model with `ApplicationModules`, the default module detection convention, and options when your package structure does not follow that convention.

## 1. What Does `ApplicationModules` Do?

`ApplicationModules` belongs to the `spring-modulith-core` artifact. This class creates an in-memory model of how the application is divided into modules. The model is inferred from the codebase's package structure along with relevant metadata and configuration options.

The starting point is usually the Spring Boot application class annotated with `@SpringBootApplication`:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
    }
}
```

`ApplicationModules.of(ShopApplication.class)` takes the package containing `ShopApplication` as the base package for analysis. From there, Spring Modulith applies the module detection strategy to determine which packages serve as application module base packages.

Keep in mind that `ApplicationModules` builds the architectural model from classes on the classpath. It does not launch the Spring application, does not create an `ApplicationContext`, and does not replace Spring Boot's component scan mechanism. Module modeling and bean registration are two separate concerns.

## 2. Choosing the Base Package to Start Analysis

The application's base package is typically the package containing the class annotated with `@SpringBootApplication`. For example:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, the base package is `com.example.shop`. Under the default detection convention, the direct sub-packages of `com.example.shop` are treated as application modules.

```text
com.example.shop
├── ShopApplication.java
├── inventory
├── order
└── payment
```

Three modules are recognized: `inventory`, `order`, and `payment`. The default logical name of each module is derived from its package relative to the base package.

If you do not want to pass an application class, the API also provides an overload that accepts a package name:

```java
ApplicationModules modules = ApplicationModules.of("com.example.shop");
```

When using this overload, the passed package serves as the starting point for analysis. If the application has metadata configuration on the application class such as `@Modulithic`, passing the application class is usually more appropriate because `ApplicationModules.of(ShopApplication.class)` can read configuration attached to that class.

## 3. Default Module Detection Rules

By default, Spring Modulith treats each direct sub-package of the main package as a module. Deeper packages continue to belong to the corresponding module, unless they are explicitly declared as nested application modules using the appropriate configuration.

Example:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       ├── InventoryManagementImpl.java
│       └── InventoryRepository.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── PlaceOrderService.java
└── payment
    └── PaymentManagement.java
```

Spring Modulith infers three top-level modules:

- `com.example.shop.inventory`
- `com.example.shop.order`
- `com.example.shop.payment`

The `inventory.internal` and `order.internal` packages do not automatically become top-level modules. They are sub-packages belonging to their parent module. Under the default encapsulation convention, the module's base package provides the API; sub-packages are internal unless exposed via a named interface or other configuration.

### Simple Modules and Modules with Sub-packages

A simple module may have only a base package:

```text
com.example.shop.inventory
├── InventoryManagement.java
└── StockItem.java
```

When there are no sub-packages, the `public` types in that package form the module's API. Java package scope can also be used to keep some types package-private.

When a module has sub-packages:

```text
com.example.shop.inventory
├── InventoryManagement.java
├── StockItem.java
└── internal
    ├── InventoryManagementImpl.java
    └── InventoryRepository.java
```

The base package remains the default API. The `internal` package and other sub-packages are treated as internal. A class inside a sub-package sometimes has to be declared `public` so other classes within the same module can use it; the `public` modifier does not automatically make that class part of the cross-module API.

## 4. Creating and Inspecting the Module Model

After creating `ApplicationModules`, you can iterate through the modules to inspect the analyzed structure:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelInspection {

    void printModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
    }
}
```

The output typically includes:

- The logical name of the module.
- The base package of the module.
- The Spring beans recognized inside the module.
- Information about which types belong to the exposed API and which belong to the internal part.

An abbreviated output example might look like this:

```text
## com.example.shop.inventory ##
> Logical name: inventory
> Base package: com.example.shop.inventory
> Spring beans:
  + ….InventoryManagement
  o ….internal.InventoryManagementImpl

## com.example.shop.order ##
> Logical name: order
> Base package: com.example.shop.order
> Spring beans:
  + ….OrderManagement
  o ….internal.PlaceOrderService
```

The visibility markers in the report help distinguish exposed components from internal ones. This is a quick way to check whether your package arrangement reflects your design intent.

You can also retrieve a module by name or determine which module contains a specific type:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

var inventory = modules.getModuleByName("inventory");
var owner = modules.getModuleByType(InventoryManagement.class);
```

These methods return `Optional`, so real-world code needs to handle the case where the corresponding module or type is not found.

## 5. How Does Package Structure Determine Boundaries?

Consider the following two organizational approaches.

### Organizing by Business Capability

```text
com.example.shop
├── inventory
│   ├── InventoryManagement.java
│   └── internal
├── order
│   ├── OrderManagement.java
│   └── internal
└── payment
    ├── PaymentManagement.java
    └── internal
```

This organization produces clear business modules. Each module has its own API and implementation. When `order` needs to check stock, it uses the exposed API of `inventory`.

### Organizing by Technical Layer

```text
com.example.shop
├── controller
├── service
├── repository
└── entity
```

Under the default convention, these direct sub-packages may be recognized as separate modules. The logic for a single business capability such as placing an order ends up scattered across multiple technical modules. The resulting analysis fails to express the business boundaries the development team wants.

Therefore, prioritize placing top-level packages by business capability, and then organize `web`, `application`, `domain`, `persistence`, or `internal` inside each module when needed.

## 6. Customizing the Module Detection Strategy

The direct sub-packages convention works well for most applications with a clear base package. If your application's organization differs, Spring Modulith lets you change the module detection strategy.

### Detecting Only Explicitly Annotated Packages

You can configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

With this strategy, Spring Modulith only treats packages explicitly marked with `@ApplicationModule` or jMolecules' `@Module` annotation as module base packages.

For example, declaring in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

Unmarked packages will not automatically become modules simply because they are direct sub-packages. This is useful when an application has many top-level technical packages and you want to designate modules explicitly.

### Customizing with `ApplicationModuleDetectionStrategy`

If neither built-in strategy fits, you can implement `ApplicationModuleDetectionStrategy` to select which packages are treated as module base packages:

```java
package com.example.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

class ShopModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> !pkg.getName().endsWith(".support"));
    }
}
```

This is an illustrative example showing how to filter sub-packages; actual criteria should be based on your application's conventions. Register the implementation using the `spring.modulith.detection-strategy` property with the fully qualified class name:

```properties
spring.modulith.detection-strategy=com.example.architecture.ShopModuleDetectionStrategy
```

The custom strategy should be placed on the test classpath if it is only used for structural verification and documentation. If Spring Modulith runtime components also need to use the same strategy, ensure the corresponding configuration and dependency are present at runtime.

## 7. Adding Root Packages for Module Detection

In some applications, modules reside under multiple different root packages. `@Modulithic` on the application class lets you declare additional root packages for Spring Modulith to run module detection at those locations:

```java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.example.shared")
@SpringBootApplication
public class ShopApplication {
}
```

Here, `com.example.shop` remains the base package of the application class. Spring Modulith also applies module detection to the additional root package `com.example.shared`. Eligible sub-packages under each root are processed according to the active detection strategy.

`additionalPackages` does not mean every class in that package automatically becomes a module. It adds another starting point for applying the module detection rules. Likewise, this attribute does not replace Spring Boot's component scan.

## 8. Excluding Packages from Analysis

Sometimes a codebase contains generated packages, integration packages, or technical types that should not participate in the module model. `ApplicationModules.of` provides an overload accepting a predicate to ignore matching classes or packages.

For example, excluding the `com.example.shop.generated` package and its sub-packages:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.example.shop.generated..")
);
```

The passed predicate defines the condition identifying types to ignore. The `..` syntax in the package matcher can be used to match a package along with its sub-packages. Exclude intentionally; skipping an important business package can leave the model missing modules or overlooking dependencies that should be verified.

## 9. Nested Modules and Named Interfaces

Sub-packages are normally considered internal to the parent module. Starting with Spring Modulith 1.3, you can declare a nested application module by annotating that sub-package with `@ApplicationModule`.

Example:

```text
com.example.shop
└── inventory
    ├── InventoryManagement.java
    ├── internal
    └── replenishment
        ├── package-info.java  // @ApplicationModule
        └── ReplenishmentApi.java
```

When `com.example.shop.inventory.replenishment` is annotated, Spring Modulith can model it as a nested module inside `inventory`. This is a way to split a large module when it already has distinct internal business boundaries that need to be managed.

If you only want to expose a sub-package without creating a nested module, use `@NamedInterface` on that package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

A named interface expands the module's API surface. The package still belongs to the `inventory` module, but other modules are permitted to depend on the group of types exposed under the name `spi`.

## 10. Verifying the Model After Scanning

After creating the model, print the structure and run architectural verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModulesTests {

    @Test
    void inspectsAndVerifiesModuleArrangement() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

`modules.forEach(System.out::println)` helps inspect the model produced by the analysis. `verify()` checks architectural rules such as dependency cycles, internal package access, and disallowed dependencies when a module declares a whitelist.

If the result does not match your intent, check in the following order:

1. Is the application class located in the desired base package?
2. Are modules direct sub-packages under the default strategy?
3. Is any technical package being mistakenly recognized as a module?
4. Is any business package outside the root package or being excluded?
5. Are `spring.modulith.detection-strategy`, `@Modulithic(additionalPackages = ...)`, or `@ApplicationModule` annotations altering detection results?
6. Should a sub-package be an internal package, a named interface, or a nested module?

Do not reorganize packages just to make the report look pretty. Define your intended business boundaries first, and then adjust the structure or detection strategy so the model accurately reflects those boundaries.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `ApplicationModules` starts the Spring context to find beans | It analyzes the codebase and builds the module model; component scan and context startup are separate mechanisms. |
| Every sub-package is a module | By default only direct sub-packages of the root package are modules; deeper packages belong to the parent module unless declared as nested modules. |
| Packages like `service` and `repository` are always an appropriate structure | If placed directly under the root package, they may be recognized as separate modules; organize by business module instead. |
| A `public` class in a sub-package is automatically part of the module API | Sub-packages are internal by default; a named interface or appropriate configuration is required to expose it. |
| `additionalPackages` expands component scan | This attribute adds root packages for module detection; it does not register Spring beans. |
| `verify()` only prints the structure | `verify()` executes architectural checks and throws an error if violations are found. |

## 12. Checklist for Using `ApplicationModules`

- [ ] Identify the application class or base package as the starting point.
- [ ] Create the model using `ApplicationModules.of(...)`.
- [ ] Verify that direct sub-packages are recognized as modules.
- [ ] Confirm deeper sub-packages belong to the right parent module or nested module.
- [ ] Print the model with `modules.forEach(System.out::println)` to inspect logical names, base packages, and Spring beans.
- [ ] Use `explicitly-annotated` or a custom detection strategy only when the structure requires it.
- [ ] Use `@Modulithic(additionalPackages = ...)` when additional root packages are needed.
- [ ] Exclude packages using a predicate intentionally.
- [ ] Distinguish nested modules from named interfaces.
- [ ] Run `modules.verify()` to check boundaries and dependencies.

## 13. Conclusion

`ApplicationModules` creates an in-memory module model from the codebase, starting from the specified application class or package. Under the default convention, each direct sub-package of the base package is an application module; deeper packages belong to the parent module and are treated as internal unless explicitly exposed or declared as nested modules.

By understanding the scan starting point, package inference rules, and detection strategy options, the development team can inspect module structure before enforcing dependency rules. Combining model inspection with `ApplicationModules.verify()` helps catch package arrangements that fail to reflect business boundaries early.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — `ApplicationModuleDetectionStrategy` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
