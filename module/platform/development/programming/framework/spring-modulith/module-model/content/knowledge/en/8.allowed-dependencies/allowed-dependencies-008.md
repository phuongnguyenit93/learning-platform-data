# Changing a Module Identifier and Its Impact on Configuration

In Spring Modulith, each application module has a logical identifier that other modules reference in dependency rules and that the framework uses to recognize the module in the model. This identifier can be derived from the package layout or declared explicitly via the `id` attribute of `@ApplicationModule`. When changing the identifier, the Java package may stay the same, but configurations and code referencing the old name need to be reviewed.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, the identifier is part of the architectural contract: `allowedDependencies` uses it to specify the target module; model query APIs and module tests can also accept that logical name. Understanding the difference between the identifier, the base package, and the display name helps teams rename modules safely without breaking dependency rules or test configurations.

## 1. Distinguishing Identifier, Package, and Display Name

These three values serve different purposes:

| Value | Example | Purpose |
|---|---|---|
| Base package | `com.acme.shop.inventory` | Java package location represented by the application module |
| Module identifier | `inventory` or `stock` | Logical identifier used to reference the module |
| Display name | `Inventory Management` | Human-readable name used for documentation and display |

For example, the `com.acme.shop.inventory` package can declare:

```java
@org.springframework.modulith.ApplicationModule(
    id = "stock",
    displayName = "Inventory Management"
)
package com.acme.shop.inventory;
```

In this case, the base package remains `com.acme.shop.inventory`, the logical identifier is `stock`, and the display name is `Inventory Management`. `displayName` is for humans reading reports; it does not replace the identifier and is not the value to write in `allowedDependencies`.

If `id` is not declared, Spring Modulith uses the module name derived from package detection. Under default configuration, that name is usually the direct sub-package name, such as `inventory`. If the application enables `@Modulithic(useFullyQualifiedModuleNames = true)`, the default name used is the fully qualified package name. Therefore, when a project uses fully qualified naming mode, check the actual identifier before changing dependency configuration.

## 2. Declaring an Explicit Identifier with @ApplicationModule

The `id` attribute separates the logical identifier from the package name. This is useful when packages are renamed to reflect a new code structure while dependent modules should still reference the same logical name.

For example, `inventory` has identifier `stock`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "stock"
)
package com.acme.shop.inventory;
```

`id` is a string that must not contain the `::` separator, because Spring Modulith uses `::` to distinguish a module name from a named interface name in dependency expressions. Choose an identifier that is short, meaningful, and unique across the application.

An identifier does not create an application module on its own and does not move packages. Modules are still discovered from the package structure or configured detection strategy. `id` only customizes the logical name the model attaches to an already-discovered module.

## 3. allowedDependencies Must Use the Target Module's Identifier

Suppose `orders` needs to depend on the `api` named interface of the `inventory` module. Before changing the identifier, the configuration might be:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

After `inventory` declares `id = "stock"`, the dependency must reference the new identifier:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "stock::api"
)
package com.acme.shop.orders;
```

The part before `::` is the target module's identifier; the part after `::` is the named interface name exposed by the target module. If you only change `id` while keeping `allowedDependencies = "inventory::api"`, Spring Modulith can no longer find the target module under the old name and structure verification may fail.

If a module only allows dependencies on the target module's root package, the configuration can contain just the identifier, such as `allowedDependencies = "stock"`. If using a named interface, keep the exact interface name after `::`; changing the identifier does not automatically rename named interfaces.

Note that `allowedDependencies` is declared on the module creating the dependency. When changing the identifier of the `inventory` module, locate all consumer modules whose configuration references `inventory` and update them to `stock`.

## 4. Reading the Identifier from ApplicationModule

When writing verification code or generating reports, read the identifier from the model instead of inferring it from the package name:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule stock = modules.getModuleByName("stock")
    .orElseThrow(() -> new IllegalStateException("Module stock not found"));

System.out.println("Identifier: " + stock.getIdentifier());
System.out.println("Base package: " + stock.getBasePackage().getName());
System.out.println("Display name: " + stock.getDisplayName());
```

Starting from Spring Modulith 1.3, `ApplicationModule.getIdentifier()` is the API used to read the logical identifier. `getName()` has been deprecated since this version and should be replaced with `getIdentifier()`. `getBasePackage()` still tells you the Java package the module represents; `getDisplayName()` returns the display name.

`ApplicationModules.getModuleByName(...)` accepts the logical name to look up a module. When the identifier has been customized, pass the new identifier, such as `stock`, instead of continuing to use the old package name `inventory`.

## 5. Configurations and References to Review When Changing an ID

Changing an identifier can affect multiple places beyond the owning module's `package-info.java` file:

| Location | Value to review | Before → After example |
|---|---|---|
| `@ApplicationModule(allowedDependencies = ...)` | Target module identifier | `inventory::api` → `stock::api` |
| `ApplicationModules.getModuleByName(...)` | Name used to look up module | `"inventory"` → `"stock"` |
| `@ApplicationModuleTest(module = ...)` | Module bootstrapped when test is outside module package | `module = "inventory"` → `module = "stock"` |
| `@ApplicationModuleTest(extraIncludes = ...)` | Modules added to test slice | `"inventory"` → `"stock"` |
| `@Modulithic(sharedModules = ...)` or `@Modulith.sharedModules` | Names of modules considered shared | update if module changes ID |
| Module-based filters or runtime integrations | `ApplicationModuleIdentifier` | check configuration and logic using the identifier |

Not every project uses all of the locations above. Search the application's source code, tests, and configuration for module name strings being referenced. Pay special attention to test configurations placed outside the module package, since they must specify the logical name via the `module` attribute.

## 6. Distinguishing Identifier Changes from Package Changes

These two changes can happen independently:

**Changing only the identifier:** the `com.acme.shop.inventory` package stays the same, while `id` changes from `inventory` to `stock`. Java imports do not need to change solely because the identifier changed. However, references using the logical name such as `allowedDependencies`, `getModuleByName`, `sharedModules`, and test configurations need to be updated.

**Changing only the package:** the `com.acme.shop.inventory` package is moved to `com.acme.shop.stock`. Without an explicit `id`, the default logical name usually changes to match the new package name, so referencing configurations also need to be updated. If the module already declared `id = "inventory"`, the identifier can remain stable while the underlying package changes.

Even when keeping the identifier stable, changing the package can still require updating Java imports, `package-info.java`, named interface locations, component scanning, and package-based configurations. `id` only decouples the logical name from the package; it does not make package refactoring automatic.

Example of keeping the identifier stable across a package rename:

```java
// Before: com.acme.shop.inventory/package-info.java
@org.springframework.modulith.ApplicationModule(id = "stock")
package com.acme.shop.inventory;
```

```java
// After: com.acme.shop.warehouse/package-info.java
@org.springframework.modulith.ApplicationModule(id = "stock")
package com.acme.shop.warehouse;
```

Consumer modules still reference `stock::api`. However, Java code using types in the moved package still has to update the corresponding imports.

## 7. Impact on Shared Modules and Fully Qualified Names

`@Modulithic` or `@Modulith` on the application class can declare `sharedModules` and `useFullyQualifiedModuleNames`:

```java
@org.springframework.modulith.Modulithic(
    sharedModules = "stock",
    useFullyQualifiedModuleNames = false
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {}
```

`sharedModules` lists the logical names of modules treated as shared and always included in certain module test bootstraps. If a shared module's identifier changes, update the corresponding value.

`useFullyQualifiedModuleNames` determines whether the default name derived from the package is a local name or a fully qualified package name. This is an application-level setting, not an attribute that changes `displayName`. If the project enables fully qualified naming or has `additionalPackages`, inspect the identifiers generated by the model before and after the change; avoid mixing fully qualified package names with explicit logical IDs in the same configuration.

## 8. Impact on Runtime Metadata and Observability Tools

Spring Modulith can export module metadata to `META-INF/spring-modulith/application-modules.json`. This metadata contains `ApplicationModuleIdentifier` values and is used by runtime support to recognize module structure. Some module-aware integrations, such as Flyway migration filters or observability, also work with `ApplicationModuleIdentifier`.

Therefore, after changing an ID:

- Rebuild the application so exported metadata reflects the new identifier.
- Check module-based filters or migration rules if the project uses Spring Modulith Flyway support.
- Check dashboards, log/metric/trace queries, or internal reports if they group data by module identifier.
- Do not assume migration files, schemas, or Java packages automatically rename themselves to match `id`; those structures have their own rules and management tools.

Changing an identifier does not migrate data, rename tables, move packages, or automatically update application-managed configuration strings.

## 9. Safe Process for Changing an Identifier

When you need to rename `inventory` to `stock`, you can follow this sequence:

1. **Inventory references.** Search for `inventory` in `allowedDependencies`, `getModuleByName`, `@ApplicationModuleTest`, `extraIncludes`, `sharedModules`, and application-specific configuration. Distinguish module names from package names, table names, or display names.
2. **Choose the new identifier.** Ensure the identifier is unique, clear, and does not contain `::`. Decide whether the old identifier should be kept instead to avoid breaking configuration contracts.
3. **Update the module declaration.** Set `id = "stock"` on the owning module's root package.
4. **Update consumers.** Change dependencies referencing the target module to `stock`, keeping named interface names unchanged if the API has not changed.
5. **Update tests and shared modules.** Adjust module names in test slices and bootstrap configurations using the old identifier.
6. **Check runtime integrations.** Review exported metadata, module-aware Flyway configuration, and observability if the project uses them.
7. **Verify the model.** Use `ApplicationModules` to confirm the identifier is recognized properly and call `verify()` to catch invalid dependencies.
8. **Run related tests.** Run module integration tests, bootstrap tests, and affected migration/observability tests.

Example of verifying the identifier and architectural rules:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierTests {

    @Test
    void usesStockAsInventoryModuleIdentifier() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        var module = modules.getModuleByName("stock").orElseThrow();

        assertThat(module.getIdentifier().toString()).isEqualTo("stock");
        assertThat(module.getBasePackage().getName())
            .isEqualTo("com.acme.shop.inventory");
    }

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The first test confirms that the logical identifier and the base package are two distinct values. The second test checks the dependency rules enforced by Spring Modulith. If the package is also changed, update the base package assertion while keeping the identifier assertion if `id` remains `stock`.

## 10. Common Misconceptions

- **"Changing displayName changes the module identifier."** `displayName` is only for display; `id` is the logical identifier.
- **"Changing the package always requires changing the ID."** If `id` is declared explicitly, the identifier can stay stable when the package is moved.
- **"Changing `id` automatically updates allowedDependencies."** Reference strings in consumers must be reviewed and updated.
- **"An identifier is allowed to contain `::`."** `::` is the separator between module and named interface, so it cannot be used inside `id`.
- **"The name in ApplicationModuleTest is the package name."** The `module` attribute takes the logical name of the module when the test is outside the module package.
- **"A successful build means all configurations have been updated."** Name strings in custom configuration, tests, or observability systems may not be caught by the compiler.
- **"When the identifier changes, packages, databases, and migrations change too."** `id` only changes the logical identifier; package and data changes require separate planning.

## Conclusion

A module identifier is the logical name used to reference an application module. Use `@ApplicationModule(id = "...")` when you need to keep the identifier stable across package changes or want a clearer logical name. When changing an ID, update `allowedDependencies`, model queries, module test configurations, shared modules, and runtime integrations that use the identifier. Keep the three concepts `getIdentifier()`, `getBasePackage()`, and `getDisplayName()` separate, and run `ApplicationModules.verify()` along with related tests to confirm the configuration after the change.

## References

- [Spring Modulith — ApplicationModule annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — ApplicationModule model](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Modulithic annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
