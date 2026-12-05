# Module annotations in `package-info.java`

In Java, `package-info.java` is where package-level documentation and annotations are declared. Spring Modulith leverages this mechanism to attach architectural metadata directly to an application module's root package. By placing `@ApplicationModule` in `package-info.java`, the development team can mark a package as a module and declare details such as its display name, module type, or which modules it is allowed to depend on.

With the `explicitly-annotated` detection strategy, this annotation also serves to determine which packages are selected as application modules. As a result, architectural intent lives right next to the source code structure and can be checked with `ApplicationModules`.

In `SPRING_MODULITH_MODULE_MODEL`, understanding how to use `package-info.java` properly helps define business boundaries, public APIs, and dependencies between packages in a Spring Boot application.

## 1. What is `package-info.java`?

Java allows annotations and documentation to be declared at the package level. By Java convention, these declarations are placed in a file named strictly `package-info.java`, located in the directory corresponding to the package.

For example, the `com.example.shop.inventory` package has the file:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

The file contents can include Javadoc describing the package, package-level annotations, and the `package` statement:

```java
/**
 * Manages inventory and provides contracts for querying available quantities.
 */
package com.example.shop.inventory;
```

`package-info.java` is not a regular Java class. It is a compilation unit dedicated to package metadata. When compiled, the compiler generates package metadata in the package output, allowing tools and frameworks to read package-level annotations.

Each package should have at most one `package-info.java`. The package name in the file must match the package represented by the directory path.

## 2. Marking an application module with `@ApplicationModule`

Spring Modulith provides the `@ApplicationModule` annotation to describe an application module. In Java, place the annotation immediately before the package declaration in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

The file is located at:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

With the `explicitly-annotated` detection strategy, the `com.example.shop.inventory` package is selected as the root package of the `inventory` module. The default logical name is derived from the package name relative to the application root package, unless the module has an explicit identifier depending on the supported Spring Modulith version.

Placing the annotation on the exact right package is critical. If you want to mark `inventory`, the file must declare `package com.example.shop.inventory;`. Placing the annotation on the root package `com.example.shop` or on a class in another package does not mark the `inventory` module.

## 3. Declaring module metadata in `package-info.java`

`@ApplicationModule` can declare additional metadata to describe design intent. For example, the inventory module specifies a human-readable name and only allows dependencies on `catalog` and `pricing`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management",
    allowedDependencies = { "catalog", "pricing" }
)
package com.example.shop.inventory;
```

Common attributes:

| Attribute | Purpose |
|---|---|
| `displayName` | Human-readable name used in module documentation or reports |
| `allowedDependencies` | List of modules or named interfaces that the current module is allowed to depend on |
| `type` | Encapsulation type of the module, such as `CLOSED` or `OPEN` |
| `id` | Explicit logical identifier, available in Spring Modulith versions supporting this attribute |

If no extra metadata is needed, the annotation without attributes is sufficient to mark the package. Do not declare a dependency whitelist just to make examples more complex; add attributes when they reflect real architectural rules.

### Choosing the module type

Modules are closed by default. If you want to express that choice explicitly in metadata:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.example.shop.inventory;
```

If a module needs to open all of its packages by deliberate architectural decision, you can use `ApplicationModule.Type.OPEN`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.legacy;
```

An open module makes all packages belonging to the module exposed under Spring Modulith rules. It does not change Java visibility and does not automatically register Spring beans. Only use it when wide exposure is intentional; if you only need to share one sub-package, consider `@NamedInterface`.

## 4. How does `package-info.java` participate in module detection?

Spring Modulith provides detection strategies to determine which packages are modules. Two commonly used strategies are:

- `direct-sub-packages`: selects direct sub-packages of the application root package. With this strategy, a package can be detected as a module even without `@ApplicationModule`.
- `explicitly-annotated`: selects only packages annotated with `@ApplicationModule` or a supported module annotation such as jMolecules' `@Module`.

To enable the explicit strategy, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Example package tree:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java       // @ApplicationModule
│   └── internal
├── order
│   ├── package-info.java       // @ApplicationModule
│   └── internal
├── payment
│   └── package-info.java       // @ApplicationModule
├── common                     // not annotated
└── configuration              // not annotated
```

With `explicitly-annotated`, the `inventory`, `order`, and `payment` packages are detected as modules. `common` and `configuration` do not automatically become independent modules because they lack a matching module annotation.

With `direct-sub-packages`, direct sub-packages like `common` and `configuration` can also be detected as modules. Therefore, the choice of detection strategy determines the role of `package-info.java` in the detection process.

## 5. Distinguishing module annotations from class-level annotations

A common mistake is placing an annotation in the wrong spot or confusing package-level annotations with stereotypes used to register beans.

Annotating a package in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.order;
```

This is architectural metadata for the `order` package.

Meanwhile, `@Service` on a class:

```java
package com.example.shop.order.internal;

import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {
}
```

marks the class as a Spring bean candidate. The two annotations serve different purposes:

| Annotation | Where is it placed? | Effect |
|---|---|---|
| `@ApplicationModule` | Module root package, typically in `package-info.java` | Marks a module and declares architectural metadata |
| `@NamedInterface` | Sub-package to expose, typically in `package-info.java` | Exposes the package as a named API group |
| `@Service` | On a class | Marks the class as a Spring service bean candidate |
| `@Repository` | On a repository class or interface | Marks a data access component for Spring |

`@ApplicationModule` does not replace component scanning, does not create beans, and does not change how Spring injects dependencies.

## 6. Combining module annotations with Named Interfaces

A module can declare metadata at its root package and expose one or more sub-packages using named interfaces. Each package has its own `package-info.java` file.

`inventory` module metadata:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

Named interface `spi`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Named interface `reporting`:

```java
@org.springframework.modulith.NamedInterface("reporting")
package com.example.shop.inventory.reporting;
```

Both named interfaces still belong to the `inventory` module; they do not become separate modules. Other modules can declare dependencies on a specific API group, such as `inventory::spi`.

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

In this example, `order` is only allowed to depend on the `spi` named interface of `inventory` per the declared whitelist.

## 7. Sub-packages do not need annotations if they are strictly internal

There is no need to add `@ApplicationModule` to every sub-package. Given the structure:

```text
com.example.shop.inventory
├── package-info.java           // @ApplicationModule
├── InventoryManagement.java
├── application
│   └── RecalculateStockService.java
├── domain
│   └── StockItem.java
└── internal
    └── InventoryRepository.java
```

Only the root package `com.example.shop.inventory` is marked as a module. The `application`, `domain`, and `internal` packages belong to that module unless explicitly declared as nested modules where supported by the Spring Modulith version.

If you annotate a sub-package with `@ApplicationModule`, you are expressing an intent to create a nested module boundary, not merely organizing folders. Only do so when the sub-package has sufficiently independent business responsibilities and dependency rules.

## 8. Rules for writing `package-info.java` properly

Follow these points so the annotation is recognized by the compiler and Spring Modulith:

1. **Exact file name:** use strictly `package-info.java`, not `PackageInfo.java` or `package-info.txt`.
2. **Exact directory:** place the file in the source directory matching the package, e.g. `src/main/java/com/example/shop/inventory/`.
3. **Exact package declaration:** the package name in the file must match the target package.
4. **Place annotations before the package declaration:** package annotations appear before the `package ...;` line.
5. **Keep one file per package:** do not create multiple `package-info.java` files for the same package in the same source set.
6. **Ensure it is compiled:** the file must be in a source set and its compiled output must be on the classpath analyzed by Spring Modulith.
7. **Do not over-annotate:** only annotate packages that are genuinely modules or packages that genuinely need to be exposed.

Example of a complete file with Javadoc and annotation:

```java
/**
 * Manages inventory, available quantities, and related integration contracts.
 */
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management",
    allowedDependencies = "catalog"
)
package com.example.shop.inventory;
```

## 9. Checking annotations and detected modules

After compiling the application or appropriate test source set, you can build the module model with `ApplicationModules`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

To look up a module by logical name:

```java
var inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

System.out.println(inventory.getIdentifier());
System.out.println(inventory.getBasePackage());
```

If a module is not detected, check whether `package-info.java` is in the right package, whether it is compiled, and whether it is on the analyzed classpath. If using `explicitly-annotated`, check that the annotation is `@ApplicationModule` or jMolecules' `@Module`.

## 10. Verifying boundaries with `ApplicationModules.verify()`

Once modules are detected, verify dependency and encapsulation rules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleMetadataAndDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the generated module model, including dependencies and boundary violations that Spring Modulith supports detecting. If a module declares `allowedDependencies`, actual references must conform to the whitelist. If a module is closed, accessing an unexposed sub-package may be flagged as a violation.

This check does not replace Spring context startup tests. `ApplicationModules` checks the architectural model; context tests confirm component scanning, bean registration, and dependency injection work properly.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `package-info.java` is a Java class that needs to be instantiated | It is a compilation unit used for package documentation and package annotations. |
| `@ApplicationModule` must be placed on the `ShopApplication` class | The annotation must be attached to the module's root package, typically via `package-info.java`. |
| Every sub-package needs `package-info.java` | Only create the file when package metadata, a module annotation, or a named interface is needed. |
| `@ApplicationModule` automatically registers beans | The annotation describes the module; Spring beans still need stereotypes or `@Bean`. |
| `@NamedInterface` creates a new module | It exposes a sub-package as an API group belonging to the owning module. |
| Placing `@ApplicationModule` in a sub-package just adds metadata | It can create a nested module if supported by the version and detection model; annotate intentionally. |
| Having `package-info.java` in the source tree is enough | The file must be processed by the compiler and its metadata must be present on the analyzed classpath. |

## 12. Checklist for creating module annotations

- [ ] Identify the root package to be recognized as an application module.
- [ ] Create `package-info.java` in the exact package directory.
- [ ] Write the package declaration matching the package path.
- [ ] Place `@ApplicationModule` before the package declaration.
- [ ] Declare `displayName`, `allowedDependencies`, or `type` when actually needed.
- [ ] If using `explicitly-annotated`, ensure the detection strategy is configured.
- [ ] Only annotate sub-packages when you genuinely intend to create a nested module.
- [ ] Use `@NamedInterface` separately for sub-packages that need to be exposed as APIs.
- [ ] Confirm `package-info.java` is compiled and present on the classpath.
- [ ] Inspect the model with `ApplicationModules.of(...).forEach(...)`.
- [ ] Run `ApplicationModules.verify()` to check boundaries and dependencies.

## 13. Conclusion

`package-info.java` is the natural place to declare package-level metadata in Java. Spring Modulith uses `@ApplicationModule` here to mark an application module's root package and declare rules such as display name, module type, or allowed dependencies. When using the `explicitly-annotated` detection strategy, this annotation also determines which packages are selected as modules.

Place the file in the right directory, use the exact package declaration, ensure the file is compiled, and annotate only architecturally meaningful packages. Distinguish `@ApplicationModule` from `@NamedInterface` and Spring stereotypes to keep clear boundaries between modules, API packages, and bean registration. Finally, use `ApplicationModules` to inspect the model and `verify()` to check the declared rules.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `@NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Java Language Specification — Package Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html#jls-7.4)
