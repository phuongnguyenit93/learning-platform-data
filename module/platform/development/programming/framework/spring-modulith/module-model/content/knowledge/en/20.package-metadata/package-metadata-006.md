# Managing Metadata When Renaming Packages

In Spring Modulith, packages are not just places to put classes. Package structure also helps the framework recognize application modules, determine which packages are APIs, and verify dependencies between modules. Annotations placed in `package-info.java` supply metadata for those boundaries.

When renaming or moving a package, you need to update both the source code structure and the metadata attached to the package. A refactoring that only changes the directory path or package declaration can leave annotations detached from the intended package, change the module identifier, or make string-based dependency declarations outdated.

This lesson focuses on keeping metadata consistent when renaming an application module's package or a subpackage within a module.

## 1. Where Is Package Metadata Stored?

Java allows declaring annotations and Javadoc at the package level through `package-info.java`. This file usually lives directly in the directory corresponding to the package:

~~~text
src/main/java
└── com
    └── acme
        └── shop
            └── inventory
                ├── package-info.java
                ├── InventoryManagement.java
                ├── internal
                └── spi
~~~

Example `package-info.java` for the `inventory` module:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory",
    allowedDependencies = "catalog::api"
)
package com.acme.shop.inventory;
~~~

The `@ApplicationModule` annotation attaches module metadata to the `com.acme.shop.inventory` package. Here:

- `displayName` is the human-readable name used when describing the module.
- `allowedDependencies` declares the modules or named interfaces this module is permitted to depend on.
- Other attributes of the annotation can describe the identifier or module type depending on the configuration and Spring Modulith version in use.

A subpackage can have its own `package-info.java` to expose a named interface:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
~~~

`package-info.java` is part of the Java source code. The package declaration in the file must match the package the file represents. When renaming a package, move this file with the package and update the `package` line.

## 2. How Do Metadata and Package Names Relate?

Not all metadata depends directly on the package name. Distinguish between the different kinds of names:

| Component | Example | Meaning When Renaming a Package |
| --- | --- | --- |
| Base package | `com.acme.shop.inventory` | Changes when the module is moved or its root package is renamed |
| Default module identifier | `inventory` | May change if the module name is derived from the package name |
| Explicit module identifier | `id = "inventory"` | Remains stable unless actively changed |
| Display name | `Inventory` | Does not change automatically with the package |
| Named interface name | `spi` | Remains stable if the same explicit name is still declared |
| Java fully qualified class name | `com.acme.shop.inventory.InventoryManagement` | Changes when the class moves to a different package |
| Dependency declaration | `inventory::spi` | Changes if the module identifier or named interface name changes |

The key point is that package path, module identifier, and display name are three separate concepts. Renaming a package does not necessarily require changing the identifier or display name, but if the identifier is derived from the package, you must assess the impact on depending modules.

## 3. Before Renaming a Package, Identify the Refactoring Scope

Identify which package is being changed:

1. **Renaming the module's base package:** e.g., `com.acme.shop.inventory` to `com.acme.platform.stock`.
2. **Renaming an internal subpackage:** e.g., `inventory.internal.persistence` to `inventory.storage`.
3. **Moving a subpackage with a named interface:** e.g., `inventory.spi` to `inventory.integration`.

These three cases have different impacts. Changing the base package can affect how Spring Modulith detects the module and its default module identifier. Changing an internal subpackage mainly affects class names, imports, and configurations referencing that package. Moving a subpackage with a named interface also requires keeping or updating the interface name used by consuming modules.

Before refactoring, record:

- The module's current base package.
- `@ApplicationModule` currently declared in `package-info.java`.
- Any `@NamedInterface` annotations on subpackages.
- `allowedDependencies` on providing and consuming modules.
- Package names declared as strings in application configuration.

This helps identify which metadata should remain unchanged and which needs to change according to the new design.

## 4. Changing the Base Package While Keeping the Module Identifier

Suppose the module currently has package:

~~~text
com.acme.shop.inventory
~~~

and `package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory",
    allowedDependencies = "catalog::api"
)
package com.acme.shop.inventory;
~~~

The team decides to move the module to the `com.acme.platform.stock` namespace. If you want the module's logical name to remain `inventory`, you can declare an explicit identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory",
    allowedDependencies = "catalog::api"
)
package com.acme.platform.stock;
~~~

Then:

- The new base package is `com.acme.platform.stock`.
- The module identifier is kept as `inventory`.
- The display name remains `Inventory`.
- Dependencies from other modules can continue using `inventory` provided other contract conditions have not changed.

`id` decouples the module's logical identity from the package name. This is useful when an organization wants to reorganize Java namespaces without changing the module name referenced by other modules.

If no explicit identifier is declared, Spring Modulith may derive the module name from the package. When the package name or module location changes, the derived identifier may change too. Verify the actual identifier after refactoring rather than assuming it stayed the same.

## 5. If the Module Identifier Changes, Update Dependencies on the Consumer Side

Suppose before refactoring, the `order` module was permitted to depend on the `spi` named interface of the `inventory` module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.acme.shop.order;
~~~

If the target module's identifier changes from `inventory` to `stock`, the consuming module's declaration needs to be updated:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "stock::spi"
)
package com.acme.shop.order;
~~~

The string `inventory::spi` has two parts:

- `inventory` is the module identifier.
- `spi` is the named interface name exposed by that module.

Therefore, check both parts. Renaming a module identifier while forgetting to update `allowedDependencies` can cause architecture verification to fail or leave the configuration no longer describing the intended contract.

One module can be used by many other modules. When an identifier changes, search for all dependency declarations pointing to the old identifier, not just the nearest module in the business flow.

## 6. Keeping Named Interfaces Stable When Moving Subpackages

Suppose the `inventory.spi` package is currently exposed as follows:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
~~~

The `order` module uses the named interface via the `inventory::spi` dependency.

The team wants to move the package to `inventory.integration`. You can keep the interface name `spi` if the logical contract is still the existing SPI:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.integration;
~~~

Then the package path changes, while the named interface name remains `spi`. Consuming modules continue referencing `inventory::spi`, provided the module identifier is also preserved.

If the design intent changes and the team wants to rename the interface to `integration`, update the annotation:

~~~java
@org.springframework.modulith.NamedInterface("integration")
package com.acme.shop.inventory.integration;
~~~

Then update the consuming module's dependency from `inventory::spi` to `inventory::integration`.

An explicit name in `@NamedInterface("...")` lets the team control the contract name independently of the package path. Choose a name that reflects the interface's role and only rename it when you intend to change that logical contract.

## 7. String-Based References to Review

Package refactoring usually updates imports and package declarations. Package names stored as string literals might not be updated automatically by the IDE.

Review the following places:

| Location | Example | What to Do |
| --- | --- | --- |
| `@Modulithic` | `additionalPackages = "com.acme.fulfillment"` | Update if the base package moved |
| `@ApplicationModule` | `allowedDependencies = "inventory::spi"` | Update if the module identifier or named interface name changed |
| `@NamedInterface` | `@NamedInterface("spi")` | Keep as-is if the contract name is still `spi`; change if intentionally renaming |
| Spring scan configuration | `basePackages = "com.acme.shop.inventory"` | Update the package path |
| JPA or repository scan | `packages = "com.acme.shop.inventory.persistence"` | Update the package path |
| Custom tests and documentation | Fully qualified package strings | Update to match the new structure |

In particular, `additionalPackages` on `@Modulithic` takes package names declared as strings. If the base package moves and this string is not updated, Spring Modulith might not detect the module at the new location as intended.

`allowedDependencies`, on the other hand, uses module identifiers and named interface identifiers, not Java fully qualified package names. Do not replace this string with a package path merely because the package was renamed.

## 8. Controlled Package Refactoring Workflow

You can follow this sequence:

### Step 1: Snapshot Current Metadata

Record the contents of `package-info.java` at the base package and subpackages with named interfaces. Identify the current module identifier and declared dependencies.

### Step 2: Decide the Post-Rename Identifier

Choose one of two directions:

- Keep the current module identifier via `@ApplicationModule(id = "...")` if the new package is only a source organization change.
- Change the identifier if the logical module name also needs to change, then prepare to update all consuming modules.

Do not use `displayName` as a substitute for the identifier. `displayName` is for presentation, while the identifier is used in the model and dependency declarations.

### Step 3: Move the Package and `package-info.java`

Use your IDE's package refactoring feature or an equivalent refactoring tool to move source files. Verify that `package-info.java` is in the new directory and that the `package` line changed to the new package path.

If the old package had `@ApplicationModule`, the annotation must continue to be attached to the new base package. If a subpackage had `@NamedInterface`, move that metadata file with the package and keep or rename the interface according to the decision in the previous step.

### Step 4: Update References

Review imports, fully qualified class names, component scans, repository scans, `additionalPackages`, `allowedDependencies`, and other configurations storing package names or identifiers as strings.

Classify each value before editing:

- Package paths must change to the new Java package.
- Module identifiers only change when the module's logical name changes or the default identifier changed.
- Named interface names only change when the contract is renamed.
- Display names only change when you want to change how the module is presented.

### Step 5: Inspect Package Metadata

Open each relevant `package-info.java` and confirm:

- The `package` line matches the source path.
- `@ApplicationModule` is still on the expected base package.
- `@NamedInterface` is still on the exposed package.
- Identifier and dependency attributes reflect the right new module/interface names.
- Package-level Javadoc still accurately describes current responsibilities.

### Step 6: Verify the Module Model

Build the model from the application class and run verification:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructureAfterPackageRefactoring() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check catches modules not recognized as expected, dependencies on internal packages, disallowed dependencies, and other boundary violations.

### Step 7: Regenerate Module Documentation

If the project generates an Application Module Canvas or architectural documentation from Spring Modulith, regenerate it after refactoring. Compare the displayed base packages, module identifiers, named interfaces, and dependencies to spot any leftover old metadata.

## 9. Common Mistakes When Renaming Packages

**Moving classes while leaving `package-info.java` in the old location.** Package-level annotations stay attached to the old package or no longer describe the new package. Move and update the metadata file together with the package.

**Updating only imports while forgetting the package declaration.** Imports in other classes may have been updated, yet `package-info.java` still declares the old package. Check both the file path and the `package` line.

**Renaming a package and unintentionally changing the module identifier.** If the identifier is derived from the package name, changing the package can break other modules' dependencies. Use an explicit identifier when you need to keep the logical name stable.

**Changing `displayName` expecting to fix dependencies.** `displayName` is a display name. Dependencies use module identifiers and named interface identifiers.

**Putting a package path into `allowedDependencies`.** Strings in `allowedDependencies` reference module identifiers, optionally with a named interface using the `module::interface` syntax. It is not a place for Java package declarations.

**Renaming a subpackage while forgetting the named interface name.** If the contract is renamed, consuming modules need to update their dependencies to the new interface name. If only the package moves and the explicit interface name stays the same, dependencies can remain unchanged.

**Assuming the IDE automatically fixes every configuration string.** Refactoring tools generally handle package declarations and imports better than string values inside annotations or configuration. Search across the codebase for string-based references.

## 10. Pre-Completion Refactoring Checklist

- [ ] Clearly identified whether changing a base package, an internal subpackage, or a package with a named interface.
- [ ] Moved `package-info.java` with the package and updated the package declaration.
- [ ] Confirmed `@ApplicationModule` still attaches to the new base package.
- [ ] Decided whether to keep or change the module identifier; used explicit `id` when logical name stability is needed.
- [ ] Confirmed `displayName` still fits the new module name.
- [ ] Checked `@NamedInterface` annotations and interface names used by other modules.
- [ ] Updated `allowedDependencies` if the module identifier or named interface name changed.
- [ ] Updated `@Modulithic(additionalPackages = ...)` if the base package was declared as a string and moved.
- [ ] Reviewed scan configurations, imports, and fully qualified class names containing the old package.
- [ ] Ran `ApplicationModules.of(ShopApplication.class).verify()`.
- [ ] Regenerated Application Module Canvas or architectural documentation if used by the project.

## 11. Conclusion

Renaming a package in a Spring Modulith application changes both source code structure and the metadata describing module boundaries. Move `package-info.java` with the package, update the package declaration, and re-verify `@ApplicationModule` and `@NamedInterface` annotations.

Distinguish package paths from module identifiers, named interface names, and display names before editing string-based declarations. If you only want to reorganize Java namespaces, you can preserve the module identifier using `@ApplicationModule(id = "...")`. If the identifier or interface name changes, update dependencies across all consuming modules. Finally, use `ApplicationModules.verify()` and regenerate module documentation to confirm post-refactor metadata accurately reflects the new structure.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Java Language Specification — Package Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html)
