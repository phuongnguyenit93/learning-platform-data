# Keeping Module Names Stable When Refactoring Packages

In Spring Modulith, the package structure both organizes source code and participates in identifying application modules. Under the default discovery mechanism, a module's logical name is typically derived from its package name relative to the application root package. Consequently, renaming or moving a module's root package can change the module name recognized by Spring Modulith.

This affects places that reference the module name, such as `allowedDependencies`, named interface dependencies, shared module configurations, architecture tests, and code that looks up modules by name. When you need to restructure packages while preserving the module's logical identifier, Spring Modulith provides the `id` attribute in `@ApplicationModule` to set the module name explicitly.

Within `SPRING_MODULITH_MODULE_MODEL`, keeping module identifiers stable preserves business boundaries and reduces cascading changes when reorganizing packages. This lesson distinguishes package name, module identifier, and display name, and then walks through a controlled refactoring workflow.

## 1. Why Can Package Refactoring Change the Module Name?

Suppose the application's root package is `com.example.shop`. By default convention, the package `com.example.shop.inventory` is recognized as a module with the logical name `inventory`:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── InventoryManagementImpl.java
└── order
    └── internal
        └── PlaceOrderService.java
```

In this structure, `inventory` is the package name segment beneath the root package. If you rename the module's root package to `com.example.shop.stock`, the default logical name may change to `stock`:

```text
com.example.shop
├── ShopApplication.java
├── stock
│   ├── InventoryManagement.java
│   └── internal
│       └── InventoryManagementImpl.java
└── order
    └── internal
        └── PlaceOrderService.java
```

This change can affect declarations such as:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

If the refactored module is recognized under the name `stock`, a dependency declared with `inventory` will no longer point to the new module name by default. Lookups such as `getModuleByName("inventory")` will also need to be revisited if the identifier has changed.

What needs to remain stable is the **logical module identifier** when the module's business name is still `inventory`, even though the physical package was renamed from `inventory` to `stock` to reflect a new source code organization.

## 2. Distinguishing Package Name, Module Id, and Display Name

These three concepts serve different roles:

| Concept | Meaning | Example |
|---|---|---|
| Package name | The Java package path containing the module and its classes | `com.example.shop.stock` |
| Module id | The logical identifier Spring Modulith uses to identify the module and reference dependencies | `inventory` |
| Display name | A readable name used in documentation or presentation | `Inventory Management` |

`displayName` is only for display and documentation. Setting `displayName = "Inventory"` does not preserve the logical identifier when the package is renamed. To keep the module identifier stable, you must use the `id` attribute.

## 3. Setting an Explicit Module Id with `@ApplicationModule`

Place the annotation on `package-info.java` in the module's root package. After renaming the package to `com.example.shop.stock`, declare `id` to keep the logical name as `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

The `package-info.java` file must reside in the exact new package:

```text
src/main/java/com/example/shop/stock/package-info.java
```

Spring Modulith will recognize the module at the new package and use the identifier `inventory` according to the declared metadata. As a result, other modules can continue referencing this module by the logical name `inventory`.

The `id` attribute must not contain the `::` string, because Spring Modulith uses this separator in named interface reference syntax, such as `inventory::spi`. Choose a unique, business-meaningful id that is stable enough to survive multiple package reorganizations.

### Preserving Existing Metadata

If the old `package-info.java` already declared dependency rules or a module type, move the necessary metadata to the new package and combine them in the same annotation:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management",
    allowedDependencies = { "catalog", "pricing" }
)
package com.example.shop.stock;
```

This example illustrates preserving the identifier while maintaining the allowed dependency list. Keep only the attributes that the current module actually uses; do not add `allowedDependencies` if the project does not have an allowlist policy or does not need that restriction.

## 4. Impact on Dependent Modules

When the `inventory` module moves to the `stock` package while still declaring `id = "inventory"`, consuming modules continue using the logical id `inventory` in dependency configurations.

For example, the `order` module still allows dependencies on the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

If the module only exposes a named interface called `spi`, the dependency can be restricted as follows:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

The module name in the `module::named-interface` syntax is the logical id. Therefore, keeping `id = "inventory"` allows declarations referencing `inventory::spi` to remain unchanged after the root package moves to `com.example.shop.stock`.

Other configurations should also be reviewed if they reference the module name, such as `sharedModules` in the `@Modulithic` configuration, tests that select modules by name, and code that generates architecture reports. Using a constant or a centralized place to manage logical names in application code can help reduce errors from repeated string literals.

## 5. A Stable Module Id Does Not Preserve the Java Package

This is a critical point when planning a refactor: `id` preserves the module's logical name, but it does not preserve Java package names or class names.

For example, before refactoring, another module might import the API as follows:

```java
import com.example.shop.inventory.InventoryManagement;
```

After the class moves to the new package, the import must change to match the actual location:

```java
import com.example.shop.stock.InventoryManagement;
```

The module id `inventory` does not keep the old `com.example.shop.inventory` package alive. Java references, component scan configurations, resource locations, serialization configurations, or fully qualified class names stored in external configurations still need to be updated as part of the refactoring scope.

Similarly, if event classes, DTOs, or named interfaces are moved across packages, their consumers must also update their imports. A stable logical id preserves the module name in the architecture model; it does not automatically generate compatibility classes or aliases for the old package.

## 6. Ensuring Spring Modulith Still Discovers the Module

Setting `id` does not change module discovery rules. By default, Spring Modulith looks for modules in direct subpackages of the package containing the Spring Boot application class. Therefore, after refactoring, verify that the new package still lies within the appropriate discovery scope.

For example, with the application root package `com.example.shop`, moving from `com.example.shop.inventory` to `com.example.shop.stock` keeps the module at the direct subpackage level. However, if you move it into a deeper package such as `com.example.shop.features.stock`, you must review how modules are discovered. Starting with Spring Modulith 1.3, nested application modules can be declared explicitly with `@ApplicationModule` on the corresponding package; a project can also use a detection strategy that only recognizes annotated packages or a custom detection mechanism.

Do not treat `id` as a package relocation configuration. It only provides the logical identifier for an already discovered module. If the module is no longer discovered due to a package structure change, setting `id` alone will not fix that issue.

## 7. Workflow for Refactoring Packages While Keeping the Module Id

A safe workflow can be carried out in the following steps:

1. **Record the current identity.** Identify the root package, current module name, named interfaces, and the modules currently depending on it.
2. **Choose a stable id.** If the business name remains the same, use that name as the logical id, such as `inventory`. Avoid tying the id to temporary package names or team names that change easily.
3. **Move the package and metadata.** Move the classes to the new package, along with `package-info.java`, preserving required attributes such as `id`, `allowedDependencies`, `displayName`, or `type`.
4. **Update Java references.** Fix imports, package declarations, component scans, resource paths, and configurations that use fully qualified class or package names.
5. **Review dependencies by logical id.** Check `allowedDependencies`, named interface dependencies, and `sharedModules`. Keep the old name if the id was preserved; if intentionally changing the id, update all referencing sites.
6. **Verify module discovery.** Confirm that the new module is still recognized by Spring Modulith at the right location and with the right boundaries.
7. **Run architecture and application tests.** Verify the module model, dependencies, and related business flows.

## 8. Verifying the Module Id After Refactoring

You can use `ApplicationModules` to build the model and look up the module by its logical id:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentityTests {

    @Test
    void verifiesInventoryIdentifier() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule inventory = modules.getModuleByName("inventory")
                .orElseThrow(() -> new IllegalStateException("inventory module not found"));

        System.out.println("Module identifier: " + inventory.getIdentifier());
        System.out.println("Module package: " + inventory.getBasePackage());
    }
}
```

After refactoring, the expected outcome is that the module is found by the id `inventory`, while the base package reflects the new location `com.example.shop.stock`. These two pieces of information illustrate the separation between logical identity and physical package.

You should also have an architecture test:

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

This test helps detect modules that are not properly discovered, dependencies on internal packages, or dependencies that do not match metadata. Additionally, run business tests to confirm that renaming the package did not break wiring, component scanning, or serialization.

## 9. Version Compatibility and Common Misconceptions

The `id` attribute has been part of the `@ApplicationModule` API since Spring Modulith 1.3.0. The 1.2.10 API does not list this attribute. If your project uses an older version, check the actual dependency version before using `id = "inventory"`; you may need to upgrade Spring Modulith or treat the package rename as a module rename and update related references.

| Misconception | Correct Understanding |
|---|---|
| `displayName` keeps the module name stable | `displayName` is only for display; use `id` to set the logical identifier. |
| Setting `id` keeps the Java package unchanged | `id` does not change package declarations or import paths. |
| Setting `id` makes the module automatically discovered anywhere | The module must still be discovered according to the configured detection strategy and package arrangement. |
| `allowedDependencies` must change to match the new package name | Dependencies reference the logical module id; if the id is preserved, the module name in dependencies can stay the same. |
| `::` can be used in a module id | The `::` delimiter is reserved for named interface reference syntax and is not allowed in an id. |
| Editing `package-info.java` alone completes the refactor | You must update imports, component scanning, resources, configurations, and tests referencing the old package. |

## 10. Checklist for Keeping Module Names Stable

- [ ] Identify the application root package and the module's current base package.
- [ ] Identify the logical module id currently referenced by other modules.
- [ ] Use `@ApplicationModule(id = "...")` if your Spring Modulith version supports it and you need to preserve the id across refactoring.
- [ ] Move `package-info.java` to the new package and preserve necessary metadata.
- [ ] Check `allowedDependencies`, named interface dependencies, and `sharedModules`.
- [ ] Update imports and configurations that use fully qualified package or class names.
- [ ] Confirm that the module is still discovered under the detection strategy.
- [ ] Verify the module using `getModuleByName(...)`, `getIdentifier()`, and `getBasePackage()`.
- [ ] Run `ApplicationModules.verify()` along with related business tests.

## 11. Conclusion

Spring Modulith's default module name is tied to the package structure. When changing the root package, the inferred module name can change and affect configurations or code that reference the module. In supported versions, `@ApplicationModule(id = "inventory")` allows keeping the logical identifier stable even when the physical package is moved to a new location.

Distinguish module id from Java package and display name: the id is for architectural identification, the package is for organizing classes and discovery, and the display name is for documentation. When refactoring, keep metadata in the right place, update Java references, confirm module discovery, and run architecture tests to ensure module boundaries remain consistent.

## References

- [Spring Modulith Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 1.3.0 — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/1.3.0/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith 1.2.10 — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/1.2.10/api/org/springframework/modulith/ApplicationModule.html)
