# `@ApplicationModule` on Package Metadata

Spring Modulith allows placing metadata for an application module directly on its base package via `package-info.java`. This is the ideal place to declare the identifier, display name, allowed dependencies, and module type. When reading the package tree, developers can see the architectural conventions right next to the package they govern.

`@ApplicationModule` can be placed on a package or a type (`@Target({ PACKAGE, TYPE })`). The annotation has runtime retention (`@Retention(RUNTIME)`), so Spring Modulith can read the compiled metadata when building `ApplicationModules` and verifying the architecture. In Java, the standard approach is to place the annotation in `package-info.java` of the module's base package.

## 1. `package-info.java` Is Package Metadata

In Java, `package-info.java` is the file dedicated to package annotations and package documentation. The file must reside in the directory corresponding to the package:

```text
src/main/java
└── com/acme/shop
    ├── ShopApplication.java
    ├── orders
    │   ├── package-info.java
    │   ├── OrderManagement.java
    │   └── internal
    │       └── OrderRepository.java
    └── catalog
        ├── package-info.java
        └── ProductManagement.java
```

For example, the file `src/main/java/com/acme/shop/orders/package-info.java` contains:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management"
)
package com.acme.shop.orders;
```

The package declaration identifies the exact package to which the annotation applies. Because package annotations are declared before the `package` statement, the example uses the fully qualified name `org.springframework.modulith.ApplicationModule` to avoid placing imports in the wrong position.

Upon compilation, the compiler generates package metadata in `package-info.class`. Placing the file in the wrong directory, using the wrong package name, or placing it outside a compiled source set can prevent the metadata from appearing in the model analyzed by Spring Modulith.

## 2. Attributes of `@ApplicationModule`

The `org.springframework.modulith.ApplicationModule` annotation currently provides four main attributes:

| Attribute | Meaning | Default Value |
|---|---|---|
| `id` | Logical identifier of the module | Empty string; Spring Modulith derives the name from the package |
| `displayName` | Human-readable name used in documentation and display | Empty string |
| `allowedDependencies` | List of modules or named interfaces this module is permitted to depend on | No explicit allowlist restriction |
| `type` | Module type, `CLOSED` or `OPEN` | `CLOSED` |

Multiple attributes can be declared together in one package metadata file:

```java
@org.springframework.modulith.ApplicationModule(
        id = "orders",
        displayName = "Order Management",
        allowedDependencies = {
                "catalog",
                "customers::customer-api"
        },
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.orders;
```

In this example, the module has identifier `orders`, display name `Order Management`, and is allowed to depend on `catalog`'s base API and `customers`'s `customer-api` named interface. The `CLOSED` type keeps internal packages inaccessible to other modules.

`id` is the technical name used in module-referencing configurations; do not use `displayName` in `allowedDependencies`. The identifier must not contain `::`, as that delimiter is reserved for the `module::named-interface` syntax.

If `allowedDependencies` is omitted, the module does not enable an explicit allowlist. If an empty array is declared, the module is not allowed to depend on any other module (except for application-wide shared module rules). If one or more entries are declared, dependencies on other modules must match the allowed list.

Module names in the allowlist are local names by default. If the application enables `@Modulithic(useFullyQualifiedModuleNames = true)`, use the fully qualified package name; if a module has an explicit `id`, use that identifier. For named interfaces, the part after `::` must match the name declared in `@NamedInterface`.

## 3. Metadata Configures an Already-Detected Module

Under the default strategy, Spring Modulith treats each direct subpackage of the package containing the Spring Boot application class as an application module. For example, `com.acme.shop.orders` is detected as the `orders` module.

`package-info.java` in `com.acme.shop.orders` supplements information for the module with that base package. It does not create a new module named `package-info`, nor does it turn `orders.internal` into a separate module simply because package metadata exists.

```text
com.acme.shop
├── ShopApplication.java
├── orders                  ← application module
│   ├── package-info.java   ← metadata for orders
│   ├── OrderManagement.java
│   └── internal            ← internal package of orders
│       └── OrderRepository.java
└── catalog                 ← application module
    ├── package-info.java   ← metadata for catalog
    └── ProductManagement.java
```

If the application uses the `explicitly-annotated` detection strategy, `@ApplicationModule` also serves to mark the package selected as a module. With the default strategy, modules are inferred from package location; the annotation on the base package adds metadata and rules for that module.

## 4. `CLOSED` and `OPEN` Modules

`type` determines how Spring Modulith handles access to a module's internals.

### `CLOSED`: Preserving API and Internal Boundaries

`CLOSED` is the default value. A module only exposes its selected API, typically public types in the base package and declared named interfaces. Subpackages such as `orders.internal` are considered internal; other modules may not reference types there.

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.orders;
```

Explicitly declaring `CLOSED` is usually not required because it is already the default, though it can make architectural intent easier to spot when reading package metadata.

### `OPEN`: Allowing Broad Access to Internals

`OPEN` allows other modules to access a module's internal types. Types in the base package and subpackages are placed into an unnamed interface, except for types explicitly assigned to a named interface. This widens the accessible surface and reduces the ability to use package structure to protect internals.

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.legacy;
```

`OPEN` is primarily useful when onboarding a legacy codebase into Spring Modulith incrementally, while all internal packages cannot yet be separated immediately. For new modules with clear boundaries, prefer `CLOSED` and expose only the necessary contracts through named interfaces.

## 5. Setting `allowedDependencies` on Package Metadata

`allowedDependencies` is declared on the consuming module's base package. For example, the `orders` module is only allowed to use the `catalog` API and the `customer-api` named interface of `customers`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "catalog",
                "customers::customer-api"
        }
)
package com.acme.shop.orders;
```

The `customers` module exposes the corresponding named interface on its API package:

```java
@org.springframework.modulith.NamedInterface("customer-api")
package com.acme.shop.customers.api;
```

`orders` can reference types in `customers.api`, but may not reference other internal packages of `customers`. If all named interfaces need to be permitted, the `customers::*` selector covers declared named interfaces; `customers::**` covers both the base API and all named interfaces.

Declaring the allowlist in package metadata has the advantage of placing the rule on the consuming module side, close to the boundary it protects. When a new dependency is added, developers can update the list and let `ApplicationModules.verify()` catch out-of-policy references.

## 6. Nested Application Modules Also Use Package Metadata

Starting with Spring Modulith 1.3, an application module can contain nested modules. To split part of a parent module into a child module, place `@ApplicationModule` on the subpackage that should become a nested module.

For example:

```text
com.acme.shop
└── inventory
    ├── InventoryManagement.java
    ├── internal
    │   └── InventoryRepository.java
    └── replenishment
        ├── package-info.java   ← @ApplicationModule
        ├── ReplenishmentService.java
        └── internal
            └── SupplierGateway.java
```

File `inventory/replenishment/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Inventory Replenishment"
)
package com.acme.shop.inventory.replenishment;
```

`replenishment` becomes a nested module inside `inventory`. Code in the nested module can access the parent module, including the parent's internals. Conversely, the rest of the application can only access the exposed API of the nested module according to module rules. This helps internally decompose a large module while preserving a clear parent-child relationship.

## 7. When `package-info.java` Cannot Be Used

Java supports package annotations via `package-info.java`. Some JVM languages such as Kotlin lack an equivalent package-info mechanism. In that case, Spring Modulith provides `@PackageInfo` to mark a metadata type as an alternative.

Kotlin example:

```kotlin
package com.acme.shop.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = ["catalog"]
)
@PackageInfo
class ModuleMetadata
```

The metadata type must reside in the module's base package. `@PackageInfo` tells Spring Modulith that the type represents package metadata rather than being treated as an ordinary business component.

In Java, prefer `package-info.java` so metadata attaches directly to the package. There is no need to create a `ModuleMetadata` class just to replace Java's built-in package annotation mechanism.

## 8. Verifying That Metadata Is Applied

After declaring package metadata, create the model from the application class and print the modules:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

The model output displays the logical name, base package, and recognized Spring beans. You can use this to confirm that the base package and metadata were read properly.

Then add an architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesPackageMetadata() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks module structure rules, including dependency cycles, API/internal access, and dependencies restricted by `allowedDependencies`. If the annotation is not applied, check the location of `package-info.java`, the package declaration, the source set, and the Spring Modulith version in use.

## 9. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Placing `package-info.java` in the wrong directory | Annotation attaches to a different package or is absent from the model | Place the file in the right package path and check the package declaration |
| Misspelling the package name | Metadata does not apply to the intended module | Match the package declaration with the module's base package |
| Using `displayName` in `allowedDependencies` | Selector does not match the module identifier | Use `id` or the derived module name |
| Placing `@ApplicationModule` on an arbitrary business class | Metadata might not be recognized as module package metadata | Use package-info or a metadata type located in the base package |
| Setting `OPEN` as a quick fix for internal access errors | API surface expands and internal hiding rules weaken | Expose a named interface or reorganize packages if possible |
| Assuming a subpackage with `package-info.java` is always a named interface | `@ApplicationModule` marks a module; `@NamedInterface` marks an API package | Choose the right annotation for the intent |
| Forgetting that nested modules must be marked | Subpackage remains part of the parent module structure under current rules | Place `@ApplicationModule` on the subpackage to split into a nested module |
| Checking only that compilation succeeds | Java compilation does not enforce module rules | Run `ApplicationModules.verify()` |

## 10. Checklist for Declaring Package Metadata

- [ ] Identified the base package of the application module.
- [ ] `package-info.java` resides in the right package directory in the appropriate source set.
- [ ] Package declaration matches the base package being configured.
- [ ] `id` and `displayName` are used for their intended purposes.
- [ ] `allowedDependencies` lists only necessary modules or named interfaces.
- [ ] `type` is `CLOSED` unless there is a clear migration reason to use `OPEN`.
- [ ] Nested modules are marked on their respective subpackages if splitting a parent module.
- [ ] `ApplicationModules.of(...).verify()` is run in architecture tests.

Placing `@ApplicationModule` on package metadata keeps module conventions centrally declared, readable, and verifiable. Combining `package-info.java`, named interfaces, and `verify()` helps preserve boundaries between API, internals, and allowed dependencies throughout development.

## References

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [ApplicationModule.Type API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [PackageInfo annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
