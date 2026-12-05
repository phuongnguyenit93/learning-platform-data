# Placing Annotations on `package-info.java`

In Spring Modulith, application module metadata is commonly declared directly on packages using annotations such as `@ApplicationModule` and `@NamedInterface`. Java allows attaching annotations to a package through a `package-info.java` file. This places architectural information right next to the package it describes, allowing developers to see module type, dependency policies, and API packages directly in the source tree.

In this lesson, an e-commerce application has two modules, `orders` and `catalog`. You will place `@ApplicationModule` on the root package of `orders`, place `@NamedInterface` on the API package of `catalog`, and restrict `orders` to depend only on the exposed named interface.

## 1. What Is `package-info.java`?

`package-info.java` is a special Java file used to declare annotations and documentation for a package. The file must contain the corresponding package declaration; package annotations are written before the `package` statement.

Minimal example:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

This file must reside at the path matching the package in the source set:

```text
src/main/java/com/acme/shop/orders/package-info.java
```

When the compiler processes the source, package metadata is stored in `package-info.class`. Spring Modulith can read this metadata to determine module configuration. The package name in the file must exactly match the directory and the package of the classes belonging to the module.

Some rules to remember:

- Package annotations must precede the package declaration.
- One `package-info.java` file declares only one package.
- The file must be located in a compiled source set, typically `src/main/java`.
- Do not place package annotations on a regular class; package annotations and class annotations occupy different positions.
- Use the fully qualified name of the annotation in the package declaration. Java places import declarations after the package declaration, so an import before `package` cannot be used to shorten a package annotation name.

## 2. Distinguishing the Application Root Package from a Module Root Package

Suppose the application has the structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── catalog
    ├── ProductCatalog.java
    └── api
        └── ProductView.java
```

`ShopApplication` resides in package `com.acme.shop`. Under the default `direct-subpackages` detection strategy, the direct sub-packages `orders` and `catalog` are recognized as application modules.

`com.acme.shop.orders` is the root package of the `orders` module; `com.acme.shop.catalog` is the root package of the `catalog` module. The packages `orders.internal` and `catalog.api` are sub-packages inside their respective modules. They do not automatically become application modules simply by having their own package.

The placement of the annotation determines which package receives the metadata:

| File | Described Package | Purpose |
|---|---|---|
| `com/acme/shop/orders/package-info.java` | `com.acme.shop.orders` | Metadata of application module `orders` |
| `com/acme/shop/catalog/package-info.java` | `com.acme.shop.catalog` | Metadata of application module `catalog`, if needed |
| `com/acme/shop/catalog/api/package-info.java` | `com.acme.shop.catalog.api` | Metadata of named interface `catalog-api` |
| `com/acme/shop/orders/internal/package-info.java` | `com.acme.shop.orders.internal` | Dedicated metadata for an internal package, only when needed for a specific purpose |

Do not place `@ApplicationModule` in `catalog/api/package-info.java` if the intent is to expose an API package of the `catalog` module. That location needs `@NamedInterface`.

## 3. Placing `@ApplicationModule` on the Root Package

`@ApplicationModule` declares metadata for an application module. An example:

```java
// src/main/java/com/acme/shop/orders/package-info.java

@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management"
)
package com.acme.shop.orders;
```

Here, `displayName` provides a readable display name for the module in documentation and reports. The default module identifier is still derived from the package name, which in this example is `orders`.

You can explicitly declare the module type:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.orders;
```

`CLOSED` is the default module type. Other modules can only access the root package and exposed named interfaces. All remaining sub-packages are internal to other modules.

If you want the module to open its sub-packages to other modules, you can use `OPEN`:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.orders;
```

`OPEN` expands the scope of exposed packages according to Spring Modulith rules. Only use it when the module genuinely intends to expose its sub-packages; do not use it to work around a dependency violation that needs redesign.

## 4. Declaring `allowedDependencies` in `package-info.java`

A module can restrict which modules or named interfaces it is allowed to depend on. For example, `orders` only uses the API of `catalog`:

```java
// src/main/java/com/acme/shop/orders/package-info.java

@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "catalog :: catalog-api"
)
package com.acme.shop.orders;
```

`allowedDependencies` is a string array; Java allows shorthand syntax when there is only one element. The selector `catalog :: catalog-api` consists of:

- `catalog`: identifier of the target application module.
- `::`: delimiter between the module and the named interface.
- `catalog-api`: name of the named interface exposed by the target module.

If the module needs multiple dependencies, declare multiple elements:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "catalog :: catalog-api",
                "customers :: customer-api"
        }
)
package com.acme.shop.orders;
```

The allowlist restricts the dependencies that the module is permitted to create. It does not create dependencies itself, nor does it replace API exposure on the target module. If `orders` source code references an internal package of `catalog`, simply adding `catalog` to the allowlist does not make that internal package a valid API.

## 5. Placing `@NamedInterface` on the API Package

`@NamedInterface` marks a sub-package as an exposed API with a specific name. Suppose `catalog` wants to expose the `api` package:

```java
// src/main/java/com/acme/shop/catalog/api/package-info.java

@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog.api;
```

Then place types belonging to the public contract in that package:

```java
package com.acme.shop.catalog.api;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductView> findBySku(String sku);
}
```

```java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public record ProductView(
        String sku,
        String displayName,
        BigDecimal price) {
}
```

Because both types reside in `catalog.api`, they belong to the `catalog-api` named interface. Consuming modules can reference them if the dependency policy allows it.

A named interface should contain stable contracts: facades, interfaces, DTOs, or event types that other modules need to know about. Avoid putting implementations, repositories, or persistence entities into the API package merely because those types happen to have the `public` modifier.

## 6. Keeping Internal Packages Without `NamedInterface`

The `catalog` module can organize its implementation as follows:

```text
com.acme.shop.catalog
├── api
│   ├── package-info.java       ← @NamedInterface("catalog-api")
│   ├── ProductCatalog.java
│   └── ProductView.java
└── internal
    ├── ProductCatalogService.java
    └── persistence
        ├── ProductRepository.java
        └── ProductEntity.java
```

No special annotation is required to declare `internal` as internal. In a `CLOSED` module, sub-packages not exposed via a named interface are not part of the module's API. Types inside them can still be used across packages within the module if Java visibility permits.

For example, the implementation can live in the `internal` package:

```java
package com.acme.shop.catalog.internal;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductView;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService implements ProductCatalog {

    @Override
    public Optional<ProductView> findBySku(String sku) {
        // Query internal persistence and convert to a public DTO.
        return Optional.empty();
    }
}
```

Spring can still component-scan the internal package and create beans. The fact that the package is not exposed in Spring Modulith only restricts dependencies between application modules; it does not prevent Spring from managing internal beans.

## 7. When Is `package-info.java` Needed for Modules and Named Interfaces?

Not every package needs a `package-info.java` file. Create the file only when you want to declare package metadata or documentation for that package.

| Need | Location | Annotation |
|---|---|---|
| Set display name, module type, or allowlist | Module root package, e.g., `orders` | `@ApplicationModule` |
| Expose an API sub-package | API package, e.g., `catalog.api` | `@NamedInterface` |
| Keep implementation packages internal | Sub-packages like `catalog.internal` | Usually no annotation needed |
| Write Javadoc for a package only | Package to document | Javadoc in `package-info.java` |

When using `direct-subpackages`, Spring Modulith can detect modules without `@ApplicationModule`; the annotation is added when explicit metadata is needed. When using the `explicitly-annotated` detection strategy, the module package must be marked with `@ApplicationModule` or a supported module marker such as jMolecules `@Module`.

Do not confuse `@NamedInterface` with a module marker. A named interface exposes a portion of the API of an already recognized module; it does not create a new application module on its own.

## 8. Checking the Structure of `package-info.java`

A valid file must have the exact package declaration. For example, suppose the following file sits in the `catalog/api` directory yet declares package `com.acme.shop.catalog`:

```java
@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog;
```

This attaches metadata to the root package `catalog`, not `catalog.api`. As a result, the named interface may not be recognized on the package the developer intended. Fix the package declaration to:

```java
@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog.api;
```

Other common mistakes:

- The file named `package-info.java` is misnamed, such as `package-info.java.txt` due to an editor hiding file extensions.
- The file is placed in `src/test/java` when the metadata is needed in the production artifact.
- The package declaration differs from the package of classes or the directory containing the file.
- Multiple `package-info.java` files are created in different packages due to confusing the module root with an API sub-package.
- The annotation is placed on the `OrderManagement` class instead of the `com.acme.shop.orders` package.
- The module identifier in `allowedDependencies` does not match the discovered module name.
- The name in `@NamedInterface` does not match the selector in `allowedDependencies`.

## 9. Verifying Annotations with `ApplicationModules`

After declaring package metadata, construct the module model and verify it:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @org.junit.jupiter.api.Test
    void verifiesModulePackageMetadata() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `orders` only imports types from `catalog.api`, its dependencies are restricted by `catalog :: catalog-api`, and there are no cycles, verification will succeed.

To inspect the discovered module model:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

If you need to inspect a module's direct dependencies:

```java
var orders = modules.getModuleByName("orders").orElseThrow();

orders.getDirectDependencies(modules).forEach(dependency ->
        System.out.println(
                dependency.getTargetModule().getDisplayName()
                        + " | " + dependency.getDependencyType()
                        + " | " + dependency.getTargetType().getName()));
```

If verification reports access to an unexposed type, inspect the target type's package and check the corresponding `package-info`. If it reports a disallowed dependency, compare the module identifier and named interface name in `allowedDependencies` with the target module's metadata.

## 10. Testing an Intentional Violation

After the architecture test passes, temporarily add a dependency from `orders` to the internal implementation of `catalog`:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.ProductCatalogService;

class OrderDebugProbe {

    private final ProductCatalogService catalog;

    OrderDebugProbe(ProductCatalogService catalog) {
        this.catalog = catalog;
    }
}
```

Because `ProductCatalogService` is declared `public`, Java can compile this reference. However, the `catalog.internal` package does not belong to the `catalog-api` named interface, so Spring Modulith must detect a module boundary violation when `verify()` runs.

After observing `Violations`, delete the test class and re-run the architecture test. Do not add `catalog.internal` to the named interface merely to make the test green. If another module genuinely needs a capability, design a public contract with a clear name and scope.

## 11. Workflow for Placing Annotations in a New Module

Follow this sequence:

1. **Create the root package:** place the module under the root package containing the Spring Boot application class.
2. **Decide the module type:** use `CLOSED` if you want to expose only the base package and named interfaces; choose `OPEN` only intentionally.
3. **Create `package-info.java` at the module root:** declare `@ApplicationModule` when explicit metadata is needed or when using `explicitly-annotated`.
4. **Identify cross-module contracts:** list the types that other modules genuinely need to use.
5. **Create the API package:** place contract types in a dedicated sub-package.
6. **Mark the named interface:** add `@NamedInterface` to the API package's `package-info.java`.
7. **Place implementations in `internal`:** do not mark implementation packages as named interfaces.
8. **Declare the dependency policy:** add `module :: interface` selectors to `allowedDependencies` on the consuming module.
9. **Run the architecture test:** call `ApplicationModules.verify()` and read all `Violations` if any occur.
10. **Review the source tree:** ensure file paths and package declarations match.

## 12. Quick Troubleshooting Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Module has no metadata even though `package-info.java` was created | File placed in the wrong source set or wrong package declaration | Check the file path and `package` line |
| `explicitly-annotated` strategy does not find the module | Missing `@ApplicationModule` on the root package | Place the annotation in `module-root/package-info.java` |
| Named interface does not appear | `@NamedInterface` is in the wrong package or the file is not compiled | Check `api/package-info.java` and the package declaration |
| `allowedDependencies` does not recognize the named interface | Selector uses the wrong module id or interface name | Match the module name and `@NamedInterface` value |
| Another module still fails on internal access | Target type is outside the base package and named interfaces | Move the caller to the API or design an appropriate named interface |
| Spring does not create beans in an internal package | Component scan or bean condition mismatch | Check Spring scanning separately; do not open the module to fix bean discovery |
| Java compiles successfully but Modulith verify fails | Java visibility is broader than module visibility | Keep the package internal and fix the consuming module's dependency |

## 13. Completion Checklist

- [ ] `package-info.java` is in the right source set with the exact filename.
- [ ] The package declaration matches the directory path and class packages.
- [ ] `@ApplicationModule` is placed at the module's root package when metadata is needed.
- [ ] Module type `CLOSED` or `OPEN` is chosen intentionally.
- [ ] `@NamedInterface` is placed on the sub-package containing the public API.
- [ ] The named interface name matches the selector in `allowedDependencies`.
- [ ] Internal packages are not accidentally marked as named interfaces.
- [ ] Consuming modules only reference types from allowed APIs.
- [ ] Module discovery is clearly distinguished from Spring component scanning.
- [ ] `ApplicationModules.of(...).verify()` passes.
- [ ] Tested an internal dependency to confirm the architecture test catches violations.
- [ ] Removed the test probe code and confirmed verification passes again.

`package-info.java` is the natural place for package-level architectural metadata. Placing `@ApplicationModule` at the root package describes the module; placing `@NamedInterface` on an API package selectively exposes contracts. When package declarations, annotations, and `allowedDependencies` align, module boundaries become easy to read and can be verified automatically by Spring Modulith.

## References

- [Spring Modulith – Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [NamedInterface annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Java Language Specification – Package Declarations and Annotations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html)
