# Direct Sub-packages and Conditions to Be Considered a Module

Spring Modulith infers application modules from the application's package structure. Under the default detection strategy, each **direct sub-package** of the application's root package is treated as an application module. Deeper packages continue to belong to the nearest parent module above them, so `order.internal` is by default an internal part of the `order` module, not a standalone module.

This rule makes package structure part of the architectural design. Simply placing a package directly beneath the root package causes Spring Modulith to consider it a module, regardless of whether that package is named `order`, `service`, `repository`, or `common`. The tool does not infer business meaning from names; it applies the module detection strategy to the packages it finds on the classpath.

In `SPRING_MODULITH_MODULE_MODEL`, it is essential to clearly understand the root package, package levels, and the conditions for a package to be recognized as a module before designing public APIs, Named Interfaces, and dependency rules.

## 1. Root Package and Direct Sub-packages

The root package is the starting point for Spring Modulith to locate modules. Typically, it is the package containing the startup class annotated with `@SpringBootApplication` or the application class passed to `ApplicationModules.of(...)`.

For example, the application class resides in the package `com.example.shop`:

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

With this root package, the direct sub-packages are:

```text
com.example.shop
├── inventory
├── order
├── payment
└── customer
```

Their full names are `com.example.shop.inventory`, `com.example.shop.order`, `com.example.shop.payment`, and `com.example.shop.customer`, respectively. Under the default strategy, each of these packages is an application module.

A direct sub-package is a package that adds exactly one name level compared to the root package. For example, `com.example.shop.order` is a direct sub-package of `com.example.shop`, whereas `com.example.shop.order.internal` is a sub-package of `com.example.shop.order`.

## 2. The Default Detection Rule

Spring Modulith uses the `direct-sub-packages` strategy by default. This rule can be understood in three steps:

1. Determine the root package of the application.
2. Find the direct sub-packages of the root package within the analyzed classpath scope.
3. Treat each discovered package as the base package of an application module.

For example:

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

The discovered modules are:

| Module | Module Base Package | Sub-packages Belonging to Module |
|---|---|---|
| `inventory` | `com.example.shop.inventory` | `com.example.shop.inventory.internal` |
| `order` | `com.example.shop.order` | `com.example.shop.order.internal` |
| `payment` | `com.example.shop.payment` | None in this example |

`inventory.internal` and `order.internal` do not become top-level modules under the default strategy because they are nested more than one level below the application root package. They belong to the `inventory` and `order` modules, respectively.

## 3. Conditions for a Package to Be Considered a Module

With the `direct-sub-packages` strategy, a package is recognized as a module when it satisfies the following key conditions:

**It is at the right package level.** The package must be a direct sub-package of the root package being analyzed. Packages at deeper levels do not automatically become top-level modules.

**It is present in the analysis scope.** Spring Modulith needs to see the package via compiled Java types or package metadata on the classpath. An empty directory in the source tree without compiled types or metadata is not enough to create a package that the analyzer can detect.

**The current detection strategy selects it.** If the project switches to `explicitly-annotated` or uses a custom `ApplicationModuleDetectionStrategy`, module selection follows the new strategy instead of relying solely on direct position.

**The package belongs to the root being examined.** A package outside the root package will not automatically appear in the model just because it resides in the same repository or is compiled by the same Java compiler. You may need to add root packages or adjust package organization and discovery.

With the default strategy, there is no need to annotate each direct sub-package with `@ApplicationModule` just for Spring Modulith to recognize it as a module. This annotation is useful when declaring metadata or when using a strategy that requires modules to be explicitly marked.

## 4. Package Level Determines Module Boundaries

Compare the following packages when the root is `com.example.shop`:

| Package | Relationship to Root | Default Role |
|---|---|---|
| `com.example.shop.inventory` | Direct child | `inventory` module |
| `com.example.shop.order` | Direct child | `order` module |
| `com.example.shop.order.internal` | Grandchild of root | Internal package belonging to `order` |
| `com.example.shop.order.persistence.jpa` | Deeper descendant | Package inside `order` |
| `com.example.shared` | Outside root | Not detected from root `com.example.shop` |

A module can organize multiple sub-packages by technical responsibility:

```text
com.example.shop.order
├── OrderManagement.java
├── application
│   └── PlaceOrderService.java
├── domain
│   ├── Order.java
│   └── OrderLine.java
├── persistence
│   └── OrderRepository.java
└── web
    └── OrderController.java
```

All `application`, `domain`, `persistence`, and `web` packages still belong to the `order` module under the default rule. They do not automatically become separate modules just because of their package names.

## 5. Package Names Do Not Determine Business Meaning

Spring Modulith relies on package location to detect modules. It does not infer that `order` represents order business logic or that `service` is merely a technical layer.

For example, if the code is organized as follows:

```text
com.example.shop
├── controller
├── service
├── repository
└── entity
```

Under the default strategy, the four direct sub-packages may be recognized as four modules: `controller`, `service`, `repository`, and `entity`. This usually does not reflect the desired business boundaries, because components of the same business domain are split across multiple technical modules.

For a modular monolith, it is generally better to organize top-level packages by business capability:

```text
com.example.shop
├── customer
│   ├── CustomerManagement.java
│   ├── application
│   └── persistence
├── inventory
│   ├── InventoryManagement.java
│   ├── application
│   └── persistence
└── order
    ├── OrderManagement.java
    ├── application
    └── persistence
```

In doing so, each module can own the logic, data, and technical components serving its exact business domain.

## 6. Is `@ApplicationModule` Required to Become a Module?

Not always. With the default `direct-sub-packages` strategy, a direct sub-package is detected by package location. You can add `@ApplicationModule` in `package-info.java` to declare metadata such as display name, module type, or dependency restrictions:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

In this example, the package `com.example.shop.inventory` is already a module under the default rule. The annotation adds metadata to the module.

If the `explicitly-annotated` strategy is chosen, a package needs to be explicitly marked with `@ApplicationModule` or a compatible module annotation supported by Spring Modulith:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

In that case, a package is only selected as a module if it carries matching marker metadata. The same package might be detected under the default strategy but not selected under the explicit strategy if the annotation is missing.

## 7. When a Direct Sub-package Is Not an Intended Module

Because the default rule selects direct sub-packages, technical or supporting packages located at this level can also be recognized as modules. There are several ways to handle this:

**Reorganize packages.** If `common`, `support`, or `configuration` serves only one module, consider placing it inside the module that owns that responsibility.

**Use the explicit strategy.** Annotate the packages that are truly modules with `@ApplicationModule`, then configure `spring.modulith.detection-strategy=explicitly-annotated`.

**Use a custom strategy.** Implement `ApplicationModuleDetectionStrategy` if the application's module selection rules do not match the two built-in strategies.

For example, a custom strategy that selects only specific direct sub-packages by business name:

```java
package com.example.architecture;

import java.util.Set;
import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

class BusinessModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULES = Set.of(
            "com.example.shop.customer",
            "com.example.shop.inventory",
            "com.example.shop.order",
            "com.example.shop.payment");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> MODULES.contains(pkg.getName()));
    }
}
```

Register the strategy using its fully qualified class name:

```properties
spring.modulith.detection-strategy=com.example.architecture.BusinessModuleDetectionStrategy
```

This example assumes all business modules are direct sub-packages of the root. When the package structure changes, the list and strategy must also be updated accordingly.

## 8. Modules Outside the Root Package

Suppose an application has root package `com.example.shop`, while a shared module resides at `com.example.shared.customer`. This module is not a descendant of `com.example.shop`, so it is not detected from that root under the default rule.

Additional root packages can be added using `@Modulithic` on the application class:

```java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.example.shared")
@SpringBootApplication
public class ShopApplication {
}
```

Spring Modulith applies the module detection strategy to the application root package and the additional root packages. Sub-packages of `com.example.shared` can be treated as modules according to the active detection strategy.

`additionalPackages` only adds roots for module detection. It does not automatically turn the entire specified package into a single module, nor does it replace Spring Boot's component scan.

## 9. Inspecting Discovered Modules

After determining the root package, you can build the model and print the modules:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionReport {

    void printModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
    }
}
```

You can also inspect a specific module by its logical name:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

var inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

System.out.println(inventory.getIdentifier());
System.out.println(inventory.getBasePackage());
```

If a direct sub-package does not appear, check whether the package lies under the chosen root, whether the package is present on the classpath, and whether the detection strategy filters it out. If a deeper sub-package appears as an unexpected module, review any nested module configuration or additional root packages.

## 10. Verifying Module Rules with `verify()`

Discovering modules is only the first step. After modeling, verify boundaries and dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the architectural rules supported by Spring Modulith, such as internal package access, cyclic dependencies, and disallowed dependencies when a module declares a whitelist. This check ensures the module structure is not only detected but also adheres to the designed boundaries.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Every package under the root is a module | By default, only direct sub-packages are modules; deeper packages belong to their parent module. |
| Only packages with business names are detected | Detection depends on package position and strategy, without understanding package name semantics. |
| `@ApplicationModule` is required for a direct sub-package to become a module | Not required with the default strategy; the annotation is used to declare metadata or for explicit detection. |
| An empty folder in the source tree is definitely a module | A package must be present in the analyzed scope on the classpath; an empty folder without compiled types or metadata is insufficient for detection. |
| `order.internal` is automatically a separate module | It is a sub-package belonging to the `order` module under the default rule. |
| `additionalPackages` changes component scan | It adds root packages for module detection, without registering Spring beans. |
| `verify()` decides which packages are modules | The detection strategy determines which modules are discovered; `verify()` checks rules on the constructed model. |

## 12. Checklist to Determine Whether a Package Is a Module

- [ ] Identify the correct root package of the application.
- [ ] Check whether the package in question is a direct sub-package of the root.
- [ ] Confirm the package is present on the analyzed classpath.
- [ ] Check whether `spring.modulith.detection-strategy` is using the default, explicit, or custom strategy.
- [ ] Check whether the package is excluded by a custom strategy.
- [ ] Distinguish direct sub-packages from deeper nested packages.
- [ ] Evaluate whether top-level package names reflect a single business responsibility.
- [ ] Use `@Modulithic(additionalPackages = ...)` if additional root packages are needed.
- [ ] Print `ApplicationModules` to confirm actual results.
- [ ] Run `ApplicationModules.verify()` to check boundaries and dependencies.

## 13. Conclusion

Under the default detection strategy, Spring Modulith treats each direct sub-package of the root package as an application module if that package is present within the analyzed classpath scope. Deeper packages belong to their parent module; package names do not determine business meaning, and `@ApplicationModule` is not mandatory merely to recognize direct sub-packages under the default strategy.

When designing a modular monolith, choose a clear root package, place modules by business responsibility, and keep technical packages inside their corresponding modules. If the structure does not fit the direct sub-packages rule, you can use explicit detection, a custom detection strategy, or additional root packages. Finally, inspect the model and run `ApplicationModules.verify()` to confirm that the package arrangement reflects the intended boundaries.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModuleDetectionStrategy` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
