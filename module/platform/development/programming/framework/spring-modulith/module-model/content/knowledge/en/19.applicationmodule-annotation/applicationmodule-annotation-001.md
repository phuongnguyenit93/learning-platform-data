# `@ApplicationModule` and Its Main Attributes

`@ApplicationModule` is a Spring Modulith annotation used to add metadata and rules to an application module. Through this annotation, you can set an identifier and display name for the module, restrict which modules it is allowed to depend on, or choose whether the module is in the `OPEN` or `CLOSED` state.

The annotation is usually placed in `package-info.java` at the root package of the module. This placement keeps the metadata right next to the package boundary it describes. For Kotlin or cases where `package-info.java` is not used, you can place the annotation on a type located in the module's root package.

## 1. Role of `@ApplicationModule`

Suppose a Spring Boot application has the following structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
├── orders
│   ├── OrderManagement.java
│   └── internal
└── inventory
    ├── StockAvailability.java
    └── internal
```

Under the default detection strategy, the direct sub-packages `catalog`, `orders`, and `inventory` are recognized as application modules. You do not need to add `@ApplicationModule` just for Spring Modulith to see them. The annotation is used when you want to add specific metadata or rules for a module.

For example, the `orders` module needs a human-readable display name and should only be allowed to depend on `catalog` and the `api` named interface of `inventory`. You declare this in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = {"catalog", "inventory::api"}
)
package com.example.shop.orders;
```

This annotation describes the metadata of the `orders` module. It does not create a Spring bean, does not spawn a separate process, and does not turn the package into a Gradle project.

## 2. Main Attributes

`@ApplicationModule` has four commonly used attributes:

| Attribute | Meaning | Default Value |
|---|---|---|
| `id` | Technical identifier of the module | Empty string; Spring Modulith derives the identifier from the module model if omitted |
| `displayName` | Friendly name for documentation and display | Empty string; the display name is derived from the module if omitted |
| `allowedDependencies` | List of modules or named interfaces the module is allowed to depend on | By default, dependencies between application modules are unrestricted |
| `type` | Module type, `CLOSED` or `OPEN` | `CLOSED` |

The attributes can be combined in the same annotation. You do not need to declare an attribute if you want to use its default behavior.

## 3. `id`: Technical Identifier of the Module

`id` identifies the module with a stable identifier. This identifier can be used in configurations that reference the module, such as `allowedDependencies`, or in Spring Modulith features that need to identify the module.

Example:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order-processing"
)
package com.example.shop.orders;
```

Here the root package remains `com.example.shop.orders`, while the logical identifier is set to `order-processing`. The package indicates the source code location; `id` indicates the module's identifying name in the model.

Some guidelines when choosing an `id`:

- Choose a short, clear, and stable name.
- Do not include `::`, as this delimiter is used by Spring Modulith to separate a module name from a named interface name.
- Do not use a display name as a technical identifier.
- If you change `id`, review other configurations referencing the old identifier.

If `id` is not declared, Spring Modulith uses an identifier derived from the module structure. For a simple module, the identifier typically corresponds to the sub-package name, such as `orders`.

## 4. `displayName`: Name for Human Readers

`displayName` is a readable name used in documentation and representations of the module model. It allows keeping package names short and stable in source code while still having a label that expresses business responsibility.

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management"
)
package com.example.shop.orders;
```

When generating architecture documentation, the module can be presented with the name `Order Management` instead of merely displaying `orders`.

`displayName` does not determine which packages belong to the module and is not used in place of `id` in `allowedDependencies`. You can change the wording of the display name without changing the package or the technical identifier.

## 5. `allowedDependencies`: Restricting Dependency Direction

`allowedDependencies` declares the application modules that the current module is allowed to depend on. This is a module-level allow-list that helps turn intended dependency directions into a verifiable rule.

For example, `orders` is only allowed to use the `catalog` module and the `api` named interface of `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"catalog", "inventory::api"}
)
package com.example.shop.orders;
```

Common declaration forms:

| Value | Allowed Scope |
|---|---|
| `"catalog"` | Allows depending on the API in the base package (unnamed/default interface) of the `catalog` module |
| `"inventory::api"` | Only allows depending on the `api` named interface of the `inventory` module |
| `"billing::*"` | Allows all explicitly declared named interfaces of `billing`, excluding the base package |
| `"billing::**"` | Allows the entire exposed part of `billing`, including both the base package and named interfaces |

### Distinguishing Omitting the Attribute from Declaring an Empty Array

This is an important detail of `allowedDependencies`:

```java
// No allow-list specified: dependencies are not restricted by this attribute.
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management"
)
package com.example.shop.orders;
```

```java
// Explicit empty allow-list: no dependencies to other application modules are allowed.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {}
)
package com.example.shop.orders;
```

Not declaring the attribute means using the default value, which does not restrict dependencies with an allow-list. Conversely, explicitly declaring an empty array means no dependencies on other modules are allowed. These two configurations are not equivalent.

Types that are not assigned to any application module, such as certain types located directly in the application root package, are not treated as dependencies on another application module in this allow-list. This rule also does not replace Java dependencies or external library dependencies.

## 6. `type`: `OPEN` and `CLOSED` Modules

`type` determines how Spring Modulith enforces internal package access rules:

- `Type.CLOSED` is the default. The base package is the default API; sub-packages are considered internal, except packages exposed via a named interface.
- `Type.OPEN` relaxes access to the module's internal types. Types in sub-packages are also included in the unnamed interface, except types or packages already assigned to a dedicated named interface. Open modules are also excluded from the dependency cycle detection algorithm.

Example of declaring a legacy module as open:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.inventory;
```

For new modules or modules with already clear boundaries, you should keep `CLOSED`. `OPEN` is mainly useful when migrating an existing codebase incrementally, where multiple modules still directly access each other's sub-packages.

`OPEN` does not change Java visibility, does not automatically create beans, and does not bypass all dependency rules. For example, a package-private class still cannot be imported from another package under Java rules; the consuming module's `allowedDependencies` also continues to apply independently.

## 7. Where to Place the Annotation?

### Java: `package-info.java`

In Java, the common approach is to place the annotation in `package-info.java` at the root package of the module:

```text
src/main/java/com/example/shop/orders/
├── package-info.java
├── OrderManagement.java
└── internal/
    └── OrderService.java
```

Contents of `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = {"catalog", "inventory::api"},
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.example.shop.orders;
```

The annotation placed at the root package describes the `orders` module and applies to that module. Do not place it in `orders.internal` if the intent is to configure the entire module.

### Kotlin: Placing the Annotation on a Type at the Module Root

Kotlin does not have `package-info.java`. You can place `@ApplicationModule` on a type located in the module's root package:

```kotlin
package com.example.shop.orders

import org.springframework.modulith.ApplicationModule

@ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = ["catalog", "inventory::api"],
    type = ApplicationModule.Type.CLOSED
)
class ModuleMetadata
```

This metadata type needs to reside in the module root package so that Spring Modulith associates the information with the right module.

## 8. `@ApplicationModule` and Module Detection Strategies

It is important to distinguish module detection from customizing module metadata:

- With the default `direct-subpackages` strategy, direct sub-packages of the application root package are recognized as modules. `@ApplicationModule` adds metadata or rules to those modules.
- With the `explicitly-annotated` strategy, only packages marked with `@ApplicationModule` or jMolecules `@Module` are recognized under the explicit strategy.

You can enable explicit detection in `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Therefore, you should not assume that simply adding `@ApplicationModule` will automatically turn a package at any arbitrary location into an application module. Scope and detection behavior still depend on the configured detection strategy.

## 9. Verifying Attributes with `ApplicationModules`

After declaring the annotation, you can build the model and call `verify()` in an architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleConfiguration() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

`verify()` checks the architectural rules enforced by the model, including inter-module dependencies, internal package access, and dependency cycles. If a module declares `allowedDependencies`, its actual dependencies must conform to the allow-list.

When investigating errors, review each attribute with these questions:

- `id`: under what identifier is the module recognized, and do referencing configurations use the exact name?
- `displayName`: does the display name accurately express the business responsibility?
- `allowedDependencies`: is the module allowed to use the module or named interface it is referencing?
- `type`: should the module be closed, or does it temporarily need an open state?

## 10. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `displayName` in `allowedDependencies` | Does not match the module identifier name | Use the logical module name recognized by Spring Modulith, not the display label |
| Setting an `id` containing `::` | Conflicts with the named interface separator syntax | Choose an id without `::` |
| Declaring `allowedDependencies = {}` when wanting no restrictions | Prohibits dependencies on all other application modules | Omit the attribute to use the default value |
| Assuming `@ApplicationModule` always auto-detects a module | The package might not be selected by the current detection strategy | Check `spring.modulith.detection-strategy` and the package location |
| Marking every module as `OPEN` | Weakens internal package protection and excludes modules from cycle detection | Only use OPEN for planned legacy migration needs |
| Placing the annotation in an internal sub-package | Metadata may attach to the wrong module scope | Place it in the module root package or a metadata type there |

## 11. Usage Workflow

When configuring an application module, first identify the root package and business responsibility. Then choose a stable `id`, a clear `displayName`, only declare `allowedDependencies` when you want to restrict dependency directions, and keep `type = CLOSED` unless there is a specific migration reason.

Place the annotation in the module's `package-info.java` in Java or on a metadata type at the module root in Kotlin. Finally, construct `ApplicationModules` and run `verify()` to confirm that the declared metadata and rules align with the package tree and actual dependencies.

References: [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html), [ApplicationModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html), [ApplicationModule.Type Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html).
