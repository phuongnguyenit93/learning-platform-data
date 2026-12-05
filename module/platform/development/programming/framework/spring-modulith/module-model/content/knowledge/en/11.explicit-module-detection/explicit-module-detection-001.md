# Detection strategy `explicitly-annotated`

By default, Spring Modulith detects application modules from direct sub-packages of the package containing the Spring Boot application class. This works well when the package structure is already organized by business domain. In large codebases or legacy systems, however, there may be many top-level packages that only serve technical purposes, shared utilities, or packages that should not yet become independent modules. In such cases, the `explicitly-annotated` strategy allows the development team to explicitly designate which packages are modules.

This strategy only considers packages explicitly annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` as application module root packages. As a result, module detection relies on architectural metadata declared by the development team, rather than automatically selecting every direct sub-package.

In `SPRING_MODULITH_MODULE_MODEL`, the choice of detection strategy directly affects how Spring Modulith constructs business boundaries, public APIs, and dependency graphs. This lesson covers how to enable `explicitly-annotated`, annotate modules, organize packages, and verify the results.

## 1. When do you need explicit module detection?

Suppose the application root package is `com.example.shop` and the codebase has the following structure:

```text
com.example.shop
├── ShopApplication.java
├── inventory
├── order
├── payment
├── common
├── configuration
└── support
```

With the default `direct-sub-packages` strategy, all direct sub-packages can be detected as modules, including `common`, `configuration`, and `support`. In actual design, however, these latter three packages may simply be shared infrastructure or application configuration, not independent business modules.

If you only want `inventory`, `order`, and `payment` to be modules, you can annotate them explicitly. This approach is useful when:

- Top-level packages contain many technical components that are not business modules.
- A legacy codebase has a package structure that cannot be reorganized immediately.
- The team wants to explicitly decide which packages belong to the module model and control those changes via code review.
- The application has its own module conventions that do not fit detecting every direct sub-package.

## 2. Enabling the `explicitly-annotated` strategy

Set the `spring.modulith.detection-strategy` property to `explicitly-annotated` in your application configuration.

With `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Or with `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

Once configured, Spring Modulith only selects packages annotated with a supported module annotation. Unannotated direct sub-packages will not automatically become application modules simply because they reside directly beneath the root package.

This property changes the module detection strategy of the Spring Modulith model. It does not change Spring Boot's component scan and does not automatically register or exclude Spring beans.

## 3. Annotating modules with `@ApplicationModule`

In Java, the standard approach is to create a `package-info.java` file in the module's root package and apply `@ApplicationModule`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

Example structure after annotating:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java       // @ApplicationModule
│   ├── InventoryManagement.java
│   └── internal
│       └── InventoryRepository.java
├── order
│   ├── package-info.java       // @ApplicationModule
│   └── OrderManagement.java
├── payment
│   ├── package-info.java       // @ApplicationModule
│   └── PaymentManagement.java
├── common
└── configuration
```

With `explicitly-annotated`, the three packages `inventory`, `order`, and `payment` are selected as modules. `common` and `configuration` are not turned into independent modules if they do not have a matching module annotation.

The annotation must be placed on the exact package you want to make a module. Placing `@ApplicationModule` in `com.example.shop.inventory` marks that package, not the root package `com.example.shop` or a sibling package.

### Combining module metadata

`@ApplicationModule` both marks a package as a module and can declare metadata such as display name, module type, and allowed dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management",
    allowedDependencies = { "catalog", "pricing" }
)
package com.example.shop.inventory;
```

In the example, `inventory` is explicitly detected, has a human-readable display name, and declares a whitelist of modules it is allowed to depend on. Sub-packages such as `inventory.internal` continue to belong to the `inventory` module, unless annotated separately to create a nested module depending on the capabilities of the Spring Modulith version in use.

## 4. Using jMolecules' `@Module` annotation

In addition to `@ApplicationModule`, Spring Modulith also recognizes packages annotated with jMolecules' `@Module` when using the `explicitly-annotated` strategy.

Example in `package-info.java`:

```java
@org.jmolecules.ddd.annotation.Module
package com.example.shop.customer;
```

This annotation belongs to the `org.jmolecules:jmolecules-ddd` artifact. If you choose this annotation style, the project needs to declare the corresponding dependency and manage its version via the BOM or dependency management in use.

```xml
<dependency>
    <groupId>org.jmolecules</groupId>
    <artifactId>jmolecules-ddd</artifactId>
</dependency>
```

`@Module` is part of jMolecules' DDD architectural vocabulary. `@ApplicationModule` is the annotation provided by Spring Modulith and includes dedicated attributes to describe modules in the Modulith model. If the project does not use jMolecules, simply use `@ApplicationModule`; there is no need to add a dependency just to enable the explicit strategy.

## 5. Comparing `direct-sub-packages` and `explicitly-annotated`

| Criterion | `direct-sub-packages` | `explicitly-annotated` |
|---|---|---|
| Module selection | Selects every direct sub-package of the root package | Selects packages annotated with a supported module annotation |
| Annotation needed for top-level module detection? | No | Yes |
| Direct top-level technical packages | Can be detected as modules | Not selected unless annotated |
| Declaring a new module | Create a direct sub-package within the scan scope | Create a package and annotate it explicitly |
| Architectural intent control | Relies heavily on package location | Expressed directly in package metadata |
| Best suited for | Applications whose top-level packages already reflect modules | Legacy codebases or applications requiring intentional module selection |

Example with the same package tree:

```text
com.example.shop
├── inventory          // @ApplicationModule
├── order              // @ApplicationModule
├── payment            // @ApplicationModule
├── common             // not annotated
└── configuration      // not annotated
```

- With `direct-sub-packages`, all five direct sub-packages can be detected as modules.
- With `explicitly-annotated`, only `inventory`, `order`, and `payment` are detected according to the declared annotations.

## 6. How are unannotated packages handled?

When using `explicitly-annotated`, a package without a module annotation does not automatically become an independent module. Its role depends on its position in the package tree:

- If it lies beneath a detected module, it belongs to the package tree of the nearest enclosing module and is governed by that module's encapsulation rules.
- If it lies directly beneath the root package and does not belong to a detected module, it is not turned into an independent module by the explicit strategy.
- If that package contains code referenced by other modules, review its placement and ownership. A package not assigned to a module should not become a place to arbitrarily share business APIs.

Example:

```text
com.example.shop
├── inventory                 // @ApplicationModule
│   ├── InventoryManagement.java
│   └── internal              // not annotated: belongs to inventory
├── order                     // @ApplicationModule
│   └── OrderManagement.java
└── common                    // not annotated: not a separate module
```

In this structure, `inventory.internal` does not need its own annotation if it is only an internal package of `inventory`. The `common` package is not automatically made into a module just because it is a direct sub-package. If `common` truly is a shared module, annotate it and clearly define its API and dependencies.

## 7. Nested modules also need explicit annotation

Since Spring Modulith 1.3, a module can contain nested application modules. When you want a sub-package to become a module boundary nested inside a parent module, annotate that sub-package with `@ApplicationModule`:

```text
com.example.shop
└── inventory                 // @ApplicationModule
    ├── InventoryManagement.java
    ├── internal               // internal package
    └── replenishment          // @ApplicationModule
        ├── package-info.java
        └── ReplenishmentApi.java
```

`inventory.replenishment` is annotated separately so it can be modeled as a nested module. Without an annotation on the sub-package, it continues to belong to the `inventory` module.

Do not annotate every sub-package just to make the structure look uniform. Only create a nested module when that package has sufficiently clear business responsibilities and dependency boundaries to be managed independently.

## 8. Annotating modules in Kotlin

Kotlin does not support `package-info.java`. For Kotlin modules, you can place `@ApplicationModule` on a type located in the module's root package:

```kotlin
package com.example.shop.inventory

import org.springframework.modulith.ApplicationModule

@ApplicationModule(
    displayName = "Inventory Management"
)
class ModuleMetadata
```

The `ModuleMetadata` type serves as the carrier for module metadata. It must reside in the root package of the module you want to mark. When using the `explicitly-annotated` strategy, Spring Modulith can rely on the annotation on that type to detect the corresponding package.

With Java, continue to prefer `package-info.java` because the annotation is attached directly to the package and is easy to spot in the source structure.

## 9. Checking detection results

After enabling the explicit strategy and annotating the packages, build the model with `ApplicationModules`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

You can inspect a module by its logical name:

```java
var inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

System.out.println(inventory.getIdentifier());
System.out.println(inventory.getBasePackage());
```

If a package is not detected, check:

1. Is `spring.modulith.detection-strategy` properly configured to `explicitly-annotated`?
2. Is `package-info.java` in the right source directory and the right package?
3. Is `package-info.java` compiled and present on the classpath being analyzed?
4. Is the annotation `@ApplicationModule` or jMolecules' `@Module` supported by Spring Modulith?
5. Does the package lie under the root package being analyzed or under a configured additional root?
6. If using Kotlin, is the annotation placed on a type in the module's root package?

## 10. Verifying dependencies and module boundaries

Accurate module detection is not enough; you must verify that dependencies adhere to APIs and architectural rules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesExplicitlyDetectedModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules on the detected model, including internal package access, cyclic dependencies, and disallowed dependencies when a module declares a whitelist. If a module is missed due to a missing annotation, add the metadata or adjust the root package and detection strategy according to architectural intent.

Do not annotate a package as a module just to make a dependency error disappear. Determine whether that package has an independent business responsibility, who owns the API, and what dependency direction makes sense.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `explicitly-annotated` still automatically selects every direct sub-package | This strategy only selects packages annotated with a supported module annotation. |
| Only `@ApplicationModule` is accepted | Spring Modulith also supports jMolecules' `@Module` when the corresponding dependency is present. |
| Unannotated packages are always removed from the code model | They do not become independent modules; sub-packages under a detected module still belong to that module's package tree. |
| You must annotate the `internal` package as well | Not necessary if that package is only an internal implementation part of the parent module. |
| The annotation automatically registers Spring beans | The annotation is used for module detection and metadata; component scanning remains a separate mechanism. |
| Enabling the explicit strategy changes Java packages | It changes how module root packages are selected, not the names or locations of packages in source code. |
| `verify()` automatically finds and annotates missing modules | The detection strategy and annotations determine modules; `verify()` checks the created model. |

## 12. Checklist for enabling `explicitly-annotated`

- [ ] Identify the application root package used for module detection.
- [ ] Enable `spring.modulith.detection-strategy=explicitly-annotated`.
- [ ] Annotate each module root package with `@ApplicationModule` or jMolecules' `@Module`.
- [ ] Place the annotation in `package-info.java` for Java.
- [ ] For Kotlin, place `@ApplicationModule` on a type in the module's root package.
- [ ] Do not annotate implementation-only sub-packages unless you intend to create a nested module.
- [ ] Review unannotated packages directly under the root; they do not automatically become modules.
- [ ] Confirm package metadata is compiled and present on the classpath.
- [ ] Inspect the results with `ApplicationModules.of(...).forEach(...)`.
- [ ] Run `ApplicationModules.verify()` to check dependencies and encapsulation.

## 13. Conclusion

The `explicitly-annotated` detection strategy requires a package to be explicitly annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` to be selected as an application module root package. This configuration provides exact control over which modules appear in the model, which is especially useful for legacy codebases or structures with many top-level technical packages.

When using this strategy, annotate the exact root package of each module, keep implementation packages inside their owning module, and only create nested modules when there is a genuine business boundary. Combine `ApplicationModules` to inspect results and `verify()` to check dependencies, keeping the package model consistent with the modular monolith architecture.

## References

- [Spring Modulith — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 1.2 — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/1.2/fundamentals.html)
- [Spring Modulith — `ApplicationModuleDetectionStrategy` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [jMolecules — GitHub project and DDD annotations](https://github.com/xmolecules/jmolecules)
