# How Changing Packages Affects the Module Model

In Spring Modulith, Java packages are a critical input for recognizing application modules. Therefore, renaming or moving a package can change which module owns a type, whether that type belongs to the API or internal implementation, and which dependencies appear in the architectural model.

Not every package change creates a new module. The outcome depends on the new package's position relative to the application root package and each module's root package. Moving a sub-package within the same module usually only changes the fully qualified names of its types; promoting it to a direct sub-package of the application root can turn it into a separate module; moving a type from an internal package to the root package can make that type part of the default API.

## 1. Spring Modulith Detects Modules from the Java Package Tree

Suppose the Spring Boot startup class resides in `com.acme.shop`:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

With the default detection strategy, each direct sub-package of the package containing the application class is treated as an application module. Deeper packages belong to the corresponding module, unless the application declares a nested structure or another detection strategy.

```text
com.acme.shop                         // application root
├── ShopApplication.java
├── order                             // module root: order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory                         // module root: inventory
│   └── InventoryManagement.java
└── customer                          // module root: customer
    └── CustomerManagement.java
```

Here `order`, `inventory`, and `customer` are three modules. `order.internal` still belongs to the `order` module. Spring Modulith does not rely merely on directory names on disk; it analyzes Java package names and each package's position in the package tree. In a standard Java project, directory paths mirror package names, yet it is the `package` statement in source code that determines a type's fully qualified name.

Thus, a package refactoring can alter the structure Spring Modulith sees, even when method bodies and business logic remain unchanged.

## 2. Moving a Package Within the Same Module

Consider the package `com.acme.shop.order.internal.payment`:

```text
com.acme.shop
└── order
    ├── OrderManagement.java
    └── internal
        └── payment
            ├── PaymentAuthorizer.java
            └── PaymentGatewayAdapter.java
```

If moved to `com.acme.shop.order.payment`, the new package still sits beneath the `com.acme.shop.order` root package:

```text
com.acme.shop
└── order
    ├── OrderManagement.java
    ├── internal
    └── payment
        ├── PaymentAuthorizer.java
        └── PaymentGatewayAdapter.java
```

Under default detection, `payment` remains a sub-package belonging to the `order` module; it does not automatically become a new application module. Therefore, at the module graph level, ownership remains `order` and this move normally does not add dependencies between modules.

However, the fully qualified names of the classes have changed, for example:

```java
// Before moving
package com.acme.shop.order.internal.payment;

// After moving
package com.acme.shop.order.payment;
```

Imports, tests, reflection configurations, and places referencing class names as strings still need updating. If the new package belongs to a Named Interface or is annotated in `package-info.java`, move and inspect the corresponding metadata.

## 3. Promoting a Sub-package to the Application Root Level Can Create a New Module

Suppose `payment` was initially a sub-package of `order`:

```text
com.acme.shop
└── order
    ├── OrderManagement.java
    └── payment
        ├── PaymentService.java
        └── PaymentRepository.java
```

If the package is moved to `com.acme.shop.payment`, it becomes a direct sub-package of the application root:

```text
com.acme.shop
├── order
│   └── OrderManagement.java
├── payment
│   ├── PaymentService.java
│   └── PaymentRepository.java
└── inventory
    └── InventoryManagement.java
```

With default discovery, Spring Modulith can recognize `payment` as a new application module. This is not merely a code relocation. Types that previously belonged to the `order` module now belong to the `payment` module; dependencies between them are recalculated based on reference relationships after the move.

For example, before splitting, `OrderManagement` called `PaymentService` directly within the same module. Once `PaymentService` becomes a separate module, that relationship becomes an `order -> payment` dependency. If `order` declares `allowedDependencies`, you must check whether `payment` is already on the allowed list.

Such a package move can change:

- The list of discovered application modules.
- The module owning the moved types.
- Direct dependencies between the old module and the new module.
- Each module's default API and internal packages.
- Module names used in `allowedDependencies` or documentation tools.

Before moving, decide whether `payment` is truly an independent capability or just an implementation detail of `order`. The package structure should reflect that ownership decision.

## 4. Renaming a Root Package Can Change Module Identity

In the default model, a module name is typically derived from the module's root package name. For example, `com.acme.shop.order` represents the `order` module. If the root package is renamed to `com.acme.shop.purchase`, the discovered module will be named `purchase`.

```text
Before: com.acme.shop.order
After:  com.acme.shop.purchase
```

Renaming a root package changes the fully qualified names of types inside and can change the module name referenced by architectural configurations. Review:

- `@ApplicationModule` in the module's `package-info.java`.
- `allowedDependencies` of consuming modules, if the module name is listed directly.
- `module :: named-interface` strings in allowlists.
- Tests, documentation, and architecture diagrams mentioning the module name.
- Configuration or source code using class/package names as strings.

If a module uses custom detection configuration or additional metadata, do not infer the module name solely from the last package segment. Rebuild the `ApplicationModules` model and observe the actual module name after refactoring.

## 5. Changing Packages Can Move a Type from Internal to API

For a closed module, the root package is the default API package; unexposed sub-packages are internal. Therefore, a type's position in the package tree affects how other modules are allowed to use it.

Initially, `OrderRepository` resides in an internal package:

```java
package com.acme.shop.order.internal;

public class OrderRepository {
}
```

If it is moved up to the root package:

```java
package com.acme.shop.order;

public class OrderRepository {
}
```

This type now sits in the default API package of the `order` module. Other modules can reference it without violating the internal package access rule. However, a repository becoming part of the public API is usually a sign to reconsider the design: do other modules really need to know how orders are persisted, or do they only need a business operation provided through `OrderManagement`?

The reverse direction is also important. Moving a type from the root package down into a sub-package can turn a previously public API type into an internal one. If consumers are already using that type, `ApplicationModules.verify()` will catch accesses to a package that is no longer exposed.

Thus, a package refactoring can change the API boundary even without altering the class's `public` modifier.

## 6. Named Interfaces Depend on Their Package and Metadata

A module can expose a sub-package with `@NamedInterface`. For example, `order.events` is an event contract:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

Consumers can declare a specific dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

If `order.events` is moved to `order.integration.events`, ensure that `package-info.java` and the `@NamedInterface("events")` annotation are placed in the new package. If the interface name `events` is kept, the `order :: events` reference can remain unchanged because the Named Interface name is an explicit contract; however, the fully qualified names of the event types change, so imports in consumers must be updated.

If the Named Interface is renamed from `events` to `integration`, allowlists using `order :: events` must be reviewed and updated to `order :: integration`. If the module's root package is also renamed from `order` to `purchase`, the module name in allowlists must change accordingly.

Moving a type from a Named Interface back to the root package, or from the root package into a sub-package, also alters the kind of API consumers use. Treat this as a contract change, not merely a file reorganization task.

## 7. The Dependency Graph Is Rebuilt from Packages and Types After Refactoring

Spring Modulith analyzes relationships between modules from compiled code and package structure. Type references, Spring component dependencies, and event listeners can create dependency edges. When packages or type ownership change, the dependency graph can change too.

Example before splitting `payment`:

```text
order
└── internal.payment.PaymentService
```

`PaymentService` is an internal implementation detail inside `order`. After moving it into a separate module:

```text
order ----------------> payment
  OrderManagement       PaymentService
```

If `OrderService` continues to inject `PaymentService`, a call relationship previously inside the same module is now a dependency between two modules. The `order` module must use the exposed API of `payment` and allow that dependency if it declares `allowedDependencies`.

Conversely, moving a shared type into the `order` module may cause other modules to lose an API they previously depended on. The dependency graph may lose an edge or turn into an invalid internal package access.

Therefore, after every package change affecting module roots or API boundaries, rebuild `ApplicationModules` and run `verify()` to inspect the new model.

## 8. The Application Root Package Affects Discovery and Component Scanning

The package containing the `@SpringBootApplication` class is normally the starting point for Spring Boot's default component scanning and is also the root package used when creating the `ApplicationModules.of(ShopApplication.class)` model.

If you move the application class from `com.acme.shop` to `com.acme`, the default scanned package scope can widen. If you move the application class down to `com.acme.shop.bootstrap`, modules at `com.acme.shop.order` may no longer be sub-packages of the new package and will not be discovered under the default configuration.

For example:

```text
Before:
com.acme.shop
├── ShopApplication.java
├── order
└── inventory

After moving the application class down:
com.acme.shop.bootstrap
└── ShopApplication.java

com.acme.shop
├── order
└── inventory
```

In the latter structure, `order` and `inventory` do not lie beneath `com.acme.shop.bootstrap`. The default module model built from `ShopApplication.class` may no longer recognize them as before. Spring Boot's default component scanning also changes with the application class's package.

When changing the application root, also inspect `@ComponentScan`, `@EntityScan`, `@EnableJpaRepositories`, `@ConfigurationPropertiesScan`, and other package-based configurations. You may need to declare base packages explicitly or use appropriate discovery configuration. Do not assume changing the startup class's package affects only import names.

## 9. How to Observe the Module Model After Changing Packages

You can print the module model to see how the framework recognizes the new structure:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void printsDetectedModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
    }

    @Test
    void verifiesDetectedModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

After changing packages, examine the output with these questions:

1. Which modules were detected, and which disappeared or newly appeared?
2. Does each module's root package match its expected capability?
3. Do moved types still belong to the old module or have they moved to the new module?
4. Which types moved from an API package to an internal package, or vice versa?
5. Do Named Interfaces and `allowedDependencies` still point to the right modules/interfaces?
6. Does the dependency graph have new edges, missing edges, or new cycles?

`verify()` checks the architectural rules supported by the model, such as internal package access, dependencies outside allowlists, and module cycles. It does not replace testing component scanning, entity scanning, or package names stored as strings in the application.

## 10. Safe Package Refactoring Workflow

Before changing packages, determine the level of the change:

| Scope of Change | Impact to Check |
| --- | --- |
| Sub-package within the same module | Fully qualified names, imports, tests, and Named Interface metadata if present |
| Package promoted to direct sub-package of the application root | Can create a new module and transfer ownership of types |
| Module root package renamed | Module name, API package, `allowedDependencies`, Named Interfaces, and architecture documentation |
| Type moved between root package and sub-package | Default API boundary changes |
| Package containing `@SpringBootApplication` class changed | Application root, module discovery, component scan, and other scan base packages |

Then follow this sequence:

1. Record the current module model and dependency graph using `ApplicationModules`.
2. Determine the desired ownership of packages and types after refactoring.
3. Move sources along with `package-info.java`, updating fully qualified names and imports.
4. Review `@ApplicationModule`, `@NamedInterface`, `allowedDependencies`, and related scan configurations.
5. Rebuild the `ApplicationModules` model to confirm module discovery.
6. Run `ApplicationModules.verify()` and resolve violations by addressing their root causes.
7. Run appropriate application tests to confirm components, repositories, and configuration properties are still discovered.

Do not rely solely on the IDE updating imports or the project compiling cleanly. The compiler does not know which module should own a type or which package should be part of the API. Architectural tests confirm those decisions.

## 11. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| Renaming a folder always creates a new module. | Spring Modulith analyzes Java packages and positions in the package tree, not merely folder names on disk. |
| Every sub-package is an application module. | By default, only direct sub-packages of the application root are modules; deeper packages usually belong to the parent module. |
| Moving a sub-package within the same module always changes the dependency graph. | Module ownership usually stays the same, though fully qualified names and API boundaries may change. |
| Promoting a sub-package to the application root level is just moving code. | It can create a new module and transfer ownership, introducing dependency edges between modules. |
| Keeping the `public` modifier means the API does not change when moving packages. | Package location determines whether a type belongs to the API package or an internal package of a closed module. |
| Changing a root package does not affect configuration. | Module names, allowlists, Named Interfaces, component scans, and package-based configurations may need updates. |
| If the project compiles, the module model is still valid. | You must rebuild `ApplicationModules` and run `verify()` to check the new boundaries and dependencies. |

## 12. Key Takeaways

Changing packages can alter the module model because Spring Modulith recognizes application modules from the Java package tree. Moving a sub-package within the same module usually preserves ownership; promoting a package to a direct sub-package of the application root can create a new module; renaming a root package can change the module name; moving a type between a root package and a sub-package can alter API boundaries.

When refactoring, check the application root package, module root packages, `package-info.java`, Named Interfaces, `allowedDependencies`, and scanning configurations. After moving files, rebuild `ApplicationModules`, inspect the detected modules, and run `verify()` to confirm the dependency graph and boundaries. A package change is only complete when the resulting structure still reflects the ownership, APIs, and dependency relationships the team intends.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot Reference — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
