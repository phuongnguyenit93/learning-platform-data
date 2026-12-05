# Distinguishing annotated modules from regular packages

When using the `explicitly-annotated` detection strategy, Spring Modulith only selects explicitly annotated packages as application module root packages. A package annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` can become a module; an unannotated package does not automatically become a module simply because it sits directly under the application root package.

This creates two concepts that need to be distinguished: an **annotated module** is an architectural boundary managed by Spring Modulith; a **regular package** is merely part of the Java package tree and has no module identity of its own. If a regular package lies inside a detected module, it belongs to that module. If it sits alongside modules under the root package and is unannotated, it does not belong to any application module.

In `SPRING_MODULITH_MODULE_MODEL`, distinguishing these two cases properly helps clarify source code ownership, public APIs, and the scope that `ApplicationModules.verify()` can enforce.

## 1. Recap of the `explicitly-annotated` strategy

To detect only annotated packages, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Or in `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

With this strategy, Spring Modulith searches for packages with matching module metadata. The two supported annotations are:

- `org.springframework.modulith.ApplicationModule` — Spring Modulith's annotation, which can declare additional metadata such as `displayName`, `type`, and `allowedDependencies`.
- `org.jmolecules.ddd.annotation.Module` — the module annotation from jMolecules DDD.

Unannotated direct sub-packages will not automatically become modules as they do when using the default `direct-sub-packages` strategy.

## 2. What is an annotated module?

An annotated module is a package selected as the root package of an application module via a module annotation. In Java, the common approach is placing the annotation in that package's `package-info.java`.

For example, annotating the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

File location:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

With the `explicitly-annotated` configuration, the `com.example.shop.inventory` package is detected as a module with the default logical name `inventory`. That module has its own boundary for Spring Modulith to analyze APIs, internal packages, and dependencies.

You can also declare metadata on the annotation:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management",
    allowedDependencies = { "catalog", "pricing" }
)
package com.example.shop.inventory;
```

In this case, `inventory` is still an annotated module; `displayName` supplies a display name, while `allowedDependencies` describes the modules `inventory` is allowed to depend on when applying the whitelist.

## 3. What is a regular package?

A regular package is a package not selected as a module root package by the current detection strategy. Under `explicitly-annotated`, there are two common situations.

**A regular package lying inside an annotated module.** For example, `com.example.shop.inventory.internal` does not have its own module annotation. It still belongs to the `inventory` module, because it lies within that module's package tree and does not create a new module boundary.

**A regular package lying alongside modules under the root package.** For example, `com.example.shop.common` is unannotated while `inventory` and `order` are annotated. `common` does not become an independent module, nor does it belong to `inventory` or `order`; it is code not assigned to any application module.

Example structure:

```text
com.example.shop
├── ShopApplication.java
├── inventory                         // @ApplicationModule
│   ├── package-info.java
│   ├── InventoryManagement.java
│   └── internal                      // regular package belonging to inventory
│       └── InventoryRepository.java
├── order                             // @ApplicationModule
│   ├── package-info.java
│   └── OrderManagement.java
└── common                            // regular package, not assigned to a module
    └── DateTimeProvider.java
```

The outcome can be summarized as follows:

| Package | Has module annotation? | Role under `explicitly-annotated` |
|---|---:|---|
| `com.example.shop.inventory` | Yes | `inventory` module |
| `com.example.shop.inventory.internal` | No | Internal package belonging to `inventory` |
| `com.example.shop.order` | Yes | `order` module |
| `com.example.shop.common` | No | Package not assigned to a module |

The key point: a regular package does not automatically become a module, yet it can still contain Java classes and be used by other parts of the application according to the corresponding rules.

## 4. Package tree and module ownership

Think of an annotated module as an ownership boundary. Sub-packages underneath that module belong to the module's package tree, unless a sub-package is annotated separately to create a nested application module where supported by the Spring Modulith version.

```mermaid
flowchart TD
    Root["com.example.shop"]
    Root --> Inventory["inventory\n@ApplicationModule"]
    Root --> Order["order\n@ApplicationModule"]
    Root --> Common["common\nregular package"]
    Inventory --> Internal["inventory.internal\nregular package in inventory"]
    Inventory --> Spi["inventory.spi\n@NamedInterface (if declared)"]
```

In the diagram:

- `inventory` and `order` are separate modules because they are annotated.
- `inventory.internal` is an internal package of `inventory`, not a new module.
- `inventory.spi` also belongs to the `inventory` module; if annotated with `@NamedInterface`, it becomes an exposed API group rather than an independent module.
- `common` is not assigned to any module because it lies outside the annotated module packages.

## 5. What does a package unassigned to any module mean?

A package not assigned to any module is still ordinary Java code on the classpath. However, it has no separate module boundary for Spring Modulith to enforce encapsulation rules on as it does for an application module.

This has two consequences:

1. Modules can reference code not assigned to any module. Spring Modulith documentation states that when a module declares `allowedDependencies`, that module's code is permitted to reference the listed modules as well as code belonging to no module.
2. Code not assigned to a module has no API package or internal package in the module model. If multiple modules use it, ownership and contract stability must be governed by other design conventions.

Therefore, do not arbitrarily place important business types in an unannotated sibling package and treat them as a shared module. If `common` has an independent business responsibility, annotate it as a module and expose a clear API. If it only holds small technical utilities, consider placing it inside an owning module or keeping its usage scope very narrow.

## 6. Comparison with the `direct-sub-packages` strategy

The same package tree can produce different models depending on the detection strategy.

```text
com.example.shop
├── inventory        // @ApplicationModule
├── order            // @ApplicationModule
├── common           // not annotated
└── configuration    // not annotated
```

| Package | `direct-sub-packages` | `explicitly-annotated` |
|---|---|---|
| `inventory` | Module because it is directly under root | Module because it has an annotation |
| `order` | Module because it is directly under root | Module because it has an annotation |
| `common` | Module because it is directly under root | Not a module because it is unannotated |
| `configuration` | Module because it is directly under root | Not a module because it is unannotated |

The difference lies in the condition for selecting module root packages. With `direct-sub-packages`, package location decides. With `explicitly-annotated`, the module annotation decides.

## 7. Using jMolecules' `@Module`

Besides Spring Modulith's annotation, a package can also be marked with jMolecules' `@Module`:

```java
@org.jmolecules.ddd.annotation.Module
package com.example.shop.customer;
```

When configured with `explicitly-annotated`, this package is treated as a module root package. The annotation belongs to the `org.jmolecules:jmolecules-ddd` artifact; the project needs that dependency if using this annotation style.

jMolecules' `@Module` is a general DDD vocabulary. Spring Modulith's `@ApplicationModule` is suitable when you need to declare additional Spring Modulith-specific metadata, such as `allowedDependencies`, `displayName`, or `type`.

## 8. Nested application modules differ from regular packages

Since Spring Modulith 1.3, you can create nested application modules by annotating a sub-package inside an existing module. When a sub-package is not annotated, it continues to belong to the parent module.

For example:

```text
com.example.shop
└── inventory                         // @ApplicationModule
    ├── package-info.java
    ├── InventoryManagement.java
    ├── internal                      // regular package belonging to inventory
    └── replenishment                 // @ApplicationModule
        ├── package-info.java
        └── ReplenishmentManagement.java
```

In the example, `inventory.replenishment` is annotated separately so it becomes a nested module. `inventory.internal` is not annotated, so it continues to belong to the parent `inventory` module.

Do not confuse `@NamedInterface` with a nested module. `@NamedInterface` exposes a package as an API group of the current module; `@ApplicationModule` on a sub-package creates a nested module boundary.

## 9. Checking which modules are detected

After enabling `explicitly-annotated`, build the model and print the detected modules:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

If you want to confirm a specific module exists:

```java
var inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

System.out.println(inventory.getIdentifier());
System.out.println(inventory.getBasePackage());
```

To investigate why a package does not appear as a module, determine:

- Does the package have a supported module annotation?
- Is the annotation on the exact intended root package?
- Is the package within the root package analyzed by `ApplicationModules`?
- Is the package a sub-package inside another module and therefore treated as belonging to the parent module?
- Is the detection strategy actually set to `explicitly-annotated`?

## 10. Verifying dependencies and unassigned packages

You can verify boundaries with `ApplicationModules.verify()`:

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

When a module declares `allowedDependencies`, Spring Modulith checks dependencies on other modules against the whitelist. Code not assigned to any module is treated as code outside the modules in the model and can be referenced by modules. Therefore, putting a class in an unannotated `common` package is not equivalent to creating a `common` module with enforced boundaries and APIs.

If you want `common` to become a true module, annotate that package with `@ApplicationModule` or jMolecules' `@Module`, then define the APIs and dependencies other modules are allowed to use.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| All direct sub-packages are modules when `explicitly-annotated` is enabled | Only packages annotated with a supported module annotation are selected. |
| Unannotated packages do not contain valid code | They are still normal Java packages; they simply have no application module identity. |
| Sub-package `inventory.internal` needs an annotation to belong to `inventory` | Not needed; it belongs to the parent module unless annotated as a nested module. |
| Sibling package `common` automatically belongs to `inventory` | No; it belongs to no module if it is not under a detected module or annotated separately. |
| A package unassigned to a module is equivalent to a shared module | Unassigned code lacks the boundaries, APIs, and dependency rules of an application module. |
| `@NamedInterface` creates a new module | It only exposes a package as an API group of the owning module. |
| `@Module` and `@ApplicationModule` are completely identical | Both can mark modules for detection; `@ApplicationModule` also provides Spring Modulith-specific metadata. |

## 12. Checklist for distinguishing modules and regular packages

- [ ] Check that the active detection strategy is `explicitly-annotated`.
- [ ] Identify which packages are annotated with `@ApplicationModule` or jMolecules' `@Module`.
- [ ] Check which module each unannotated sub-package resides inside.
- [ ] Distinguish unannotated sibling packages from internal packages belonging to a parent module.
- [ ] Do not treat a package unassigned to a module as a bounded shared module.
- [ ] Annotate `common` as a module if it genuinely has its own responsibility and contract.
- [ ] Use `@NamedInterface` when you only need to expose a sub-package.
- [ ] Use `@ApplicationModule` on a sub-package when a nested module is needed and supported by your version.
- [ ] Inspect the model with `ApplicationModules.of(...).forEach(...)`.
- [ ] Run `ApplicationModules.verify()` to check dependencies and encapsulation.

## 13. Conclusion

With the `explicitly-annotated` detection strategy, a detected module is a package explicitly annotated with `@ApplicationModule` or jMolecules' `@Module`. An unannotated package does not automatically become a module. If it lies under the root package of a detected module, it belongs to the parent module; if it sits as a sibling under the application root without annotation, it is code unassigned to any module.

This distinction helps the development team clearly understand which parts have module boundaries managed by Spring Modulith and which remain regular packages. Annotate modules with clear business responsibilities, keep implementation packages inside their owning module, and govern shared code with an intentional contract. Use `ApplicationModules` to inspect the model and `verify()` to verify dependencies against the designed boundaries.

## References

- [Spring Modulith — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Application Module Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [jMolecules — DDD annotations](https://github.com/xmolecules/jmolecules)
