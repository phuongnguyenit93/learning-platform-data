# Default Identifier from Package or Module Name

Spring Modulith assigns a logical identifier to each application module to distinguish modules in the architectural model and reference them in dependency rules. By default convention, the identifier is derived from the module's root package name. For example, a module with base package `com.example.shop.inventory` typically has the identifier `inventory`.

The logical identifier differs from the full package name and the display name. The full package is the Java namespace used in `package` and `import` statements; the identifier is the short name used to identify the module; `displayName` is a human-readable label for documentation or reports. Since Spring Modulith 1.3.0, you can explicitly declare an identifier using the `id` attribute of `@ApplicationModule`, keeping the module name stable when the package is renamed.

In `SPRING_MODULITH_MODULE_MODEL`, identifiers help identify modules, declare `allowedDependencies`, and keep architectural references understandable across refactorings. This lesson explains the default rules, how to set `id`, and how to manage package changes without altering the module's logical identity.

## 1. Three Names to Distinguish

Suppose the inventory module is placed in the package `com.example.shop.inventory`:

| Concept | Example value | Purpose |
|---|---|---|
| Base package | `com.example.shop.inventory` | Java namespace containing the module's classes |
| Module identifier | `inventory` | Logical identifier of the application module |
| Display name | `Inventory Management` | Human-readable name in documentation or reports |

The three values can be related, but they do not substitute for one another. The Java compiler uses the full package to resolve types. Spring Modulith uses the identifier to identify the module and reference it in metadata. The display name serves human readers.

For example, a module can be declared as follows:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

Because `id` is not set, the identifier is derived by convention from the module's root package: `inventory`. `displayName` is `Inventory Management`, while the base package remains `com.example.shop.inventory`.

## 2. Default Identifier Derived from the Package

With a package-based module structure, Spring Modulith typically uses the module's root package name as the default logical name. For example:

```text
com.example.shop
├── inventory
├── order
├── payment
└── customer
```

The corresponding default identifiers are:

| Base package | Default identifier |
|---|---|
| `com.example.shop.inventory` | `inventory` |
| `com.example.shop.order` | `order` |
| `com.example.shop.payment` | `payment` |
| `com.example.shop.customer` | `customer` |

This identifier is the short name that other modules use when declaring dependencies. For example, `order` can allow a dependency on the `inventory` module using `allowedDependencies = "inventory"`.

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This declaration references the providing module's identifier, not an implementation class name and not the full name `com.example.shop.inventory`.

## 3. Setting an Explicit Identifier with `id`

When you want the module name to be independent of the package name, you can declare `id` in `@ApplicationModule` inside the module's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

In this example:

- The base package is `com.example.shop.stock`.
- The explicit identifier is `inventory`.
- The display name is `Inventory Management`.

The module still resides in the `stock` package, but its logical identity is `inventory`. Consuming modules continue to reference the `inventory` identifier in `allowedDependencies`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

Setting `id` is useful when the package name reflects technical organization or needs to be changed, while the module name has already become part of an architectural contract referenced by many other modules.

## 4. Why Is a Stable Identifier Important When Refactoring Packages?

If `id` is not declared, the default identifier is tied to the module package name. Suppose a module initially has the package:

```text
com.example.shop.inventory
```

The default identifier is `inventory`. After the development team renames the package to:

```text
com.example.shop.stock
```

the default identifier may change to `stock`. Metadata referencing the old identifier, such as `allowedDependencies = "inventory"`, must be reviewed and updated to the new name.

If you want to keep the logical identity `inventory`, declare an explicit `id` before or during the refactoring:

```java
@org.springframework.modulith.ApplicationModule(id = "inventory")
package com.example.shop.stock;
```

When the package is moved from `inventory` to `stock`, the identifier remains `inventory`. Consumers depending on this identifier do not have to change dependency strings just because the provider package was reorganized.

Note: keeping the identifier does not mean the entire refactoring requires no updates. `import` statements, package declarations, component scan configurations, resource locations, and Java references to types whose package moved still need to be updated to the new namespace.

## 5. Comparing Default Identifiers and Explicit Identifiers

| Criterion | Default identifier | Explicit identifier |
|---|---|---|
| Value source | Derived from the module's root package name | The `id` attribute of `@ApplicationModule` |
| Example | Package `com.example.shop.inventory` → `inventory` | Package `com.example.shop.stock` with `id = "inventory"` |
| Depends on package name | Yes | Not directly dependent on the package name once `id` is set |
| When renaming the package | The default identifier may change accordingly | The identifier stays the same if `id` is unchanged |
| When appropriate | The package name is stable and accurately reflects the module | The module needs a stable identity across refactorings, or the package name should not be the contract |

You do not need to set `id` for every module. If a package already carries a stable business name and there is no reason to separate the logical identity, the default identifier is simple and easy to understand.

## 6. Identifiers Used in `allowedDependencies`

`allowedDependencies` references modules via their identifiers. For example, the `order` module depends on the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

If `inventory` uses the default identifier from the package `com.example.shop.inventory`, the string `inventory` matches that identifier.

If the provider changes its package to `com.example.shop.stock` while declaring `id = "inventory"`, the consumer still references `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory"
)
package com.example.shop.stock;
```

The consumer does not need to change `allowedDependencies` solely because the provider's base package changed.

### Dependencies on Named Interfaces

The module identifier is also the first part of the dependency syntax for named interfaces. Suppose the `inventory` module exposes the `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.stock.spi;
```

The consumer declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

The `inventory` part is the module identifier; the `spi` part is the named interface name. The full package name `com.example.shop.stock.spi` is not used in place of `inventory::spi` in dependency metadata.

## 7. `displayName` Is Not an Identifier

`displayName` serves to present the module name for human readers. It does not replace `id` and is not the string to use in `allowedDependencies`.

Example:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Stock and Availability Management"
)
package com.example.shop.stock;
```

In this configuration:

- The identifier is `inventory`.
- The display name is `Stock and Availability Management`.
- The base package is `com.example.shop.stock`.

The consumer still declares `allowedDependencies = "inventory"`. If the team edits `displayName` to `Inventory`, the identifier does not change because of that.

Choose a display name so readers understand the module's responsibility. Choose a short, stable identifier suitable for architectural metadata. Avoid using a display name containing spaces as a dependency value.

## 8. Choosing a Good Identifier

An identifier is a logical name referenced in many places, so it should follow a consistent convention:

- **Short and business-meaningful:** `inventory`, `order`, `customer`, `pricing`.
- **Stable:** avoid tying identifiers to team names, personal names, sprint names, or temporary implementation details.
- **Unique within the application model:** avoid two modules having the same identifier, which causes ambiguity when referenced.
- **Consistent in formatting:** use a single casing style and naming convention across the entire application.
- **Do not misuse display names:** an identifier should be an easy-to-use token in `allowedDependencies`; display names are for readable prose.

For example, if the package is `com.example.shop.inventory.persistence`, it is usually a sub-package belonging to the `inventory` module; you should not set a module identifier to `persistence` just because that package contains repositories. Only create a separate module when there is a genuinely independent responsibility and dependency boundary.

## 9. Version Compatibility Notes

The `id` attribute of `@ApplicationModule` has been supported since Spring Modulith 1.3.0. Earlier 1.2.x versions such as 1.2.10 do not have this attribute on the annotation. If the source code uses:

```java
@org.springframework.modulith.ApplicationModule(id = "inventory")
package com.example.shop.stock;
```

but the project uses a version that does not support `id`, the compiler will report that the corresponding annotation attribute cannot be found.

Before using an explicit identifier, check the Spring Modulith version managed by the project's BOM or dependency management. Do not upgrade a single Spring Modulith module on its own while ignoring version alignment across artifacts in the same library suite.

If the project is on an older version, you can continue using the default identifier derived from the package and plan a version upgrade before adopting an explicit `id`.

## 10. Checking Identifiers in the Module Model

After declaring packages and metadata, build the model with `ApplicationModules`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

The model output helps verify the discovered modules, root packages, and corresponding identification details. When a module has an explicit `id`, confirm that the identifier shows the desired logical name.

Structural checks can be added to tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules such as allowed dependencies, internal package access, and dependency cycles. If an identifier is changed, this check helps catch dependency references that have not been updated.

## 11. Workflow for Refactoring a Package While Keeping the Identifier Stable

Suppose the `inventory` module needs to move from package `com.example.shop.inventory` to `com.example.shop.stock`, while consumer modules should still reference the name `inventory`.

1. **Identify the current identifier.** Check whether the module is using a default identifier or an explicit `id`.
2. **Choose the logical name to preserve.** Confirm that `inventory` is still an appropriate name for the module's responsibility.
3. **Declare an explicit `id`.** Set `@ApplicationModule(id = "inventory")` in the `package-info.java` of the new package.
4. **Move the package and update imports.** Refactor the classes to `com.example.shop.stock`; update Java references and related configurations.
5. **Keep dependency metadata.** Consumers continue using `inventory` or `inventory::spi` if that is the preserved identifier.
6. **Verify named interfaces.** Ensure package metadata and named interface names remain correct after the move.
7. **Run architectural verification.** Use `ApplicationModules.verify()` to confirm modules and dependencies are recognized properly.
8. **Run runtime tests.** Confirm component scanning, bean registration, and business flows still work after the refactoring.

A stable identifier reduces the number of changes in architectural metadata, but does not replace updating the Java namespace and testing the application.

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| The identifier is the full package name | The identifier is the module's logical name; the base package is the Java namespace. |
| The identifier is always `displayName` | `displayName` is for presentation only; dependencies reference the identifier. |
| Renaming a package does not affect the default identifier | Default identifiers derived from the package can change when the module package is renamed. |
| Setting `id` keeps the Java package unchanged | `id` preserves the logical identity; package declarations and imports still change when refactoring. |
| `allowedDependencies` uses the full base package | It references the module identifier, such as `inventory` or `inventory::spi`. |
| Changing `displayName` requires editing dependencies | Changing the display name does not change the identifier. |
| Every module needs an explicit `id` | It is only needed when separating logical identity from the package name or keeping the ID stable across refactorings. |
| The `id` attribute exists in all Spring Modulith versions | `id` is supported since Spring Modulith 1.3.0; check your version before using it. |

## 13. Checklist for Managing Module Identifiers

- [ ] Identify the module's base package and default identifier.
- [ ] Distinguish the identifier from the full package name and `displayName`.
- [ ] Use the identifier in `allowedDependencies` and named-interface dependencies.
- [ ] Choose an explicit `id` if the module needs to keep its logical identity across package refactorings.
- [ ] Ensure the identifier is unique and follows a consistent naming convention.
- [ ] Verify that your Spring Modulith version supports the `id` attribute.
- [ ] Update package declarations, imports, and related configurations when moving a package.
- [ ] Keep dependency metadata unchanged if the identifier has not changed.
- [ ] Inspect the model using `ApplicationModules`.
- [ ] Run `ApplicationModules.verify()` and Spring context tests after refactoring.

## 14. Conclusion

By default convention, Spring Modulith derives a module identifier from the root package name of the application module. The identifier is a short logical name used to identify the module and reference it in `allowedDependencies`; it is distinct from the Java base package and `displayName`.

When you need to keep a module's identity stable across package refactorings, you can declare `@ApplicationModule(id = "...")` starting in Spring Modulith 1.3.0. For example, a module moving from the `inventory` package to `stock` can still retain the `inventory` identifier, allowing consumers to continue referencing the same logical name. Use meaningful and stable identifiers, check library versions, update Java namespaces after refactoring, and run `ApplicationModules.verify()` to confirm that dependency metadata remains valid.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith 1.3 — Release notes](https://github.com/spring-projects/spring-modulith/releases/tag/1.3.0)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
