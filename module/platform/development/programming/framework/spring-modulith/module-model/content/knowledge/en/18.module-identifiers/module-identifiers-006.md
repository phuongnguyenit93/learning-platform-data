# Keeping the Identifier Stable When Changing the Display Name

A module's display name can change according to language, business terminology, or how the team wants to present documentation. The logical identifier, on the other hand, serves to identify the module in the module model and in configurations referencing that module. These two values have different purposes, so the display name should not be used as a technical identifier.

Spring Modulith lets you declare these two values separately with `@ApplicationModule`: `id` is the module's logical identifier, while `displayName` is the human-readable name used for display and documentation. When changing `displayName`, keep `id` unchanged. If the module package is renamed during a refactoring, an explicit `id` also helps keep the logical identity stable.

After this lesson, you will be able to:

- Distinguish package names, logical module identifiers, and display names.
- Declare `id` and `displayName` using `@ApplicationModule`.
- Change the display name without altering the module identifier.
- Preserve the identifier when moving or renaming a module package.
- Update dependency references and tests using the logical identifier.
- Inspect identifiers and display names with `ApplicationModules`.
- Plan safe renames for an application that already has multiple consumer modules.

## 1. Three Naming Concepts to Distinguish

A module has at least three values that are easily confused:

| Value | Example | Purpose |
|---|---|---|
| Package name | `com.acme.shop.orders` | Organizes Java/Kotlin source code and defines the base package |
| Logical identifier | `order-management` | Identifies the module in Spring Modulith and module references |
| Display name | `Order Management` | Displayed in documentation, diagrams, or observability interfaces |

The package name is the technical address of the code. The logical identifier is the stable name used by the module model. The display name is a reader-friendly label.

For example, a module can be declared as follows:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        displayName = "Order Management"
)
package com.acme.shop.orders;
~~~

In the declaration above:

- The module's package is `com.acme.shop.orders`.
- The logical identifier is `order-management`.
- The display name is `Order Management`.

The three values may be similar in content, but they do not share the same role. When the project needs to change business terminology, only the display name needs to change. When the team restructures packages, the package name can change. If an explicit `id` is declared, the logical identifier only changes when the team intentionally decides to change the module's identity; if left as the default, the identifier may change along with the package.

## 2. Why Does the Identifier Need to Be Stable?

The logical identifier is typically used in places outside the package where the module is declared:

- `allowedDependencies` references modules that a consumer is permitted to use.
- `getModuleByName(...)` looks up a module in `ApplicationModules`.
- The `sharedModules` configuration can list modules that must be bootstrapped alongside the module under test.
- Architecture tests may assert that a module with a specific identifier exists.
- Architectural documentation or internal workflows may use the identifier to link to a capability.

If the identifier changes merely because the team wants to adjust presentation, those references may no longer match. A presentation change then turns into a configuration and architectural change.

For example, consumers are referencing `orders`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::api"
)
package com.acme.shop.billing;
~~~

If the team simply wants to display the new name “Order Management”, there is no need to change the dependency reference. Keep the `orders` identifier and change `displayName`.

## 3. How Are Default Identifiers Formed?

If `id` is not declared, Spring Modulith creates a logical identifier from the discovered module package. With standard package conventions, the module name is the package segment beneath the application's root package.

Example:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
├── orders
└── inventory
~~~

When the root package is `com.acme.shop`, the `orders` module typically has the default identifier `orders`.

If the application enables `useFullyQualifiedModuleNames = true`, default names use the full package instead of the local name under the root. This configuration is useful when an application has multiple root packages containing modules with colliding local names.

Example:

~~~java
@org.springframework.modulith.Modulithic(
        useFullyQualifiedModuleNames = true
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {
}
~~~

In that case, the module's default identifier may be `com.acme.shop.orders`.

Default identifiers are convenient when the package structure is already stable. However, if a package is renamed, the package-derived identifier may change as well. Set an explicit `id` when a module needs a stable logical identity across package renames or root package changes.

## 4. Declaring `id` and `displayName` with `@ApplicationModule`

`@ApplicationModule` can be placed on the module's `package-info.java`. This is the common way to declare metadata for the root package.

Create the file `src/main/java/com/acme/shop/orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        displayName = "Order Management"
)
package com.acme.shop.orders;
~~~

`id` is the logical identifier. According to the Spring Modulith API, this value must not contain the `::` delimiter, because that delimiter is used when referencing named interfaces in the form `module::interface`.

`displayName` is the reader-friendly name. The API describes it as a name used for display and documentation purposes. You can use Vietnamese, English, or any business terminology agreed upon by the team.

A practical convention:

- Use short, stable, easy-to-type identifiers such as `orders`, `order-management`, `catalog`.
- Use display names that describe responsibility, such as `Order Management`.
- Keep identifiers unique within the application module model.
- Do not embed versions, team names, or owner names in identifiers.
- Avoid using display names in dependency rules or module lookup code.

Lowercase and hyphen conventions are a team design choice, not the only mandatory requirement of the annotation. What the API explicitly requires is that `id` must not contain `::`.

## 5. Changing the Display Name While Keeping the Identifier Unchanged

Suppose the module was initially declared as:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        displayName = "Orders"
)
package com.acme.shop.orders;
~~~

After standardizing on new business terminology, the team wants to display “Order Management”. Change only `displayName`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        displayName = "Order Management"
)
package com.acme.shop.orders;
~~~

The logical identifier remains `order-management`. Therefore, the following dependency reference still uses the same value:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order-management::api"
)
package com.acme.shop.billing;
~~~

This change does not require editing the package, named interface, or `allowedDependencies`. Those parts only need to change if the contract or code structure actually changes.

## 6. Distinguishing Display Name Changes from Package Changes

Changing a display name and changing a package are two different types of changes:

| Change | Package name | Logical identifier | Display name |
|---|---|---|---|
| Presentation change only | Unchanged | Unchanged | Changed |
| Package change, no `id` declared | Changed | May change with the package | May remain unchanged |
| Package change, with explicit `id` | Changed | Unchanged if `id` is kept | May remain or change |
| Deliberately changing logical identity | May remain or change | Changed | Independent |

For example, suppose the team wants to rename package `com.acme.shop.orders` to `com.acme.shop.ordering`. If the module does not yet have an explicit `id`, the default identifier may change from `orders` to `ordering`. In that case, consumers using `orders::api` must be updated.

If the module already has `id = "order-management"`, the team can move the package while keeping that logical identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        displayName = "Order Management"
)
package com.acme.shop.ordering;
~~~

The identifier remains `order-management`, while the new package is `com.acme.shop.ordering`.

Note: `id` only stabilizes the module's logical identity. It does not rename Java packages, fix imports, move files, or replace the refactoring steps required for Spring component scanning, persistence scanning, or tests.

## 7. Using Identifiers in `allowedDependencies`

When a provider module has a named interface, the dependency reference combines the logical identifier and the named interface name using `::`.

Example of the orders module exposing an API:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.ordering.api;
~~~

The billing module is only allowed to use that API:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order-management::api"
)
package com.acme.shop.billing;
~~~

Here:

- `order-management` is the provider's logical identifier.
- `api` is the named interface name exposed by the provider.
- `::` separates the module identifier and the named interface.

If `displayName` is changed from “Orders” to “Order Management”, the dependency reference remains `order-management::api`.

If the identifier is changed to `sales-orders`, the dependency reference must change to `sales-orders::api`. This is an identity contract change and requires updating the affected consumers.

## 8. Looking Up Identifiers and Display Names in the Module Model

`ApplicationModules` provides `getModuleByName(String)` to look up a module by logical name. The `ApplicationModule` object provides two separate accessors:

- `getIdentifier()` returns the logical identifier.
- `getDisplayName()` returns the name used for display.

Example:

~~~java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentityInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("order-management")
                .orElseThrow();

        System.out.println("Identifier: " + orders.getIdentifier());
        System.out.println("Display name: " + orders.getDisplayName());
        System.out.println("Base package: " + orders.getBasePackage());
    }
}
~~~

The output may show:

~~~text
Identifier: order-management
Display name: Order Management
Base package: com.acme.shop.ordering
~~~

The three lines show that logical identity, display name, and package location are managed separately. This is a useful check after changing a display name or moving a package.

## 9. Writing Architecture Tests to Protect Identifiers

If an identifier is referenced by other modules, verify the existence of that identifier in an architecture test.

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleIdentityTests {

    @Test
    void keepsOrderManagementIdentifierStable() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules
                .getModuleByName("order-management")
                .orElseThrow();

        assertThat(orders.getIdentifier().toString())
                .isEqualTo("order-management");
        assertThat(orders.getDisplayName()).isEqualTo("Order Management");
        assertThat(orders.getBasePackage().getName())
                .isEqualTo("com.acme.shop.ordering");
    }
}
~~~

This test protects three decisions:

- Consumers continue identifying the module via `order-management`.
- The module's display name is `Order Management`.
- The module's current package is `com.acme.shop.ordering`.

If the display name changes for editorial reasons, the team only needs to update the display name assertion if they want to lock down that text. If the architectural requirement is that the identifier stay stable, keep the identifier assertion even when the display name changes.

When you want to verify all dependency rules, you can add `modules.verify()` in architecture tests. Identifier tests and dependency graph tests protect two different aspects of the module model.

## 10. Identifiers and `useFullyQualifiedModuleNames`

`@Modulithic(useFullyQualifiedModuleNames = true)` instructs Spring Modulith to use the full package as the module's default name instead of the local name beneath the root package. This is useful when multiple root packages have modules with colliding names.

Example:

~~~java
@org.springframework.modulith.Modulithic(
        additionalPackages = "com.acme.shared",
        useFullyQualifiedModuleNames = true
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {
}
~~~

Without an explicit `id`, a module in `com.acme.shop.orders` may be identified by the full name `com.acme.shop.orders`. A module with the same local name in the `com.acme.shared` root can be distinguished by its full package.

If a module has an explicit `id`, use the declared identifier to reference the module. Do not infer an identifier from the display name or from part of a package. Verify the actual result with `ApplicationModules` after changing metadata or root packages.

When enabling fully qualified names, review:

- Values in `allowedDependencies`.
- Module values in `sharedModules`.
- Calls to `getModuleByName(...)`.
- Architecture tests and internal scripts that look up modules by name.

Maintaining a consistent identifier convention across the entire application makes dependency metadata easier to read.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Changed display name and lookup test fails | Test passes display name as the argument to `getModuleByName` | Look up by logical identifier |
| `allowedDependencies` cannot find module | Dependency string uses display name instead of identifier | Use `id` or the actual default identifier |
| Package rename breaks dependency rule | Default identifier derived from package changed | Declare an explicit `id` or update all references |
| Named interface reference is invalid | Wrong module identifier or wrong interface name | Check `id`, `@NamedInterface`, and `module::interface` syntax |
| Annotation id is rejected | Value contains `::` | Choose an identifier without this delimiter |
| Two modules are hard to distinguish | Local identifiers collide across roots | Enable fully qualified module names or choose distinct explicit `id`s |
| Documentation still shows old name | Display name declared in other metadata or docs not regenerated | Check module annotations and regenerate documentation per project workflow |
| Module is no longer detected after package move | New package no longer matches root or detection strategy | Check root package, detection strategy, and module model |

## 12. Safe Renaming Workflow

When the team wants to change a display name or package, follow this order:

1. Identify the current identifier using `ApplicationModules` or module metadata.
2. Note consumers referencing that identifier in `allowedDependencies`, `sharedModules`, and architecture tests.
3. If the module does not have an explicit `id` yet and needs to keep its identity across a package rename, add `id` before moving the package.
4. Change `displayName` to the new business terminology while keeping `id` unchanged.
5. If a package rename is needed, perform the package refactoring and update Java/Kotlin imports along with related configurations.
6. Rebuild the module model and confirm `getModuleByName(id)` still finds the module.
7. Verify `getDisplayName()` and the base package reflect the expected values.
8. Run architecture tests and verify `allowedDependencies` still points to the right provider.
9. Update display documentation and diagrams generated from the module model.
10. Only change `id` when there is a deliberate decision about logical identity; in that case, update all consumer references in the same change.

You do not need to change an identifier merely to align capitalization, language, or terminology in documentation. A logical identifier should have a longer lifespan than a display name.

## 13. Hands-On Exercise

You start with the module:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "customer",
        displayName = "Customer"
)
package com.acme.shop.customer;
~~~

A CRM module uses the named interface `customer::api`. The team wants to change the display name to “Customer Profile” and then move the package from `com.acme.shop.customer` to `com.acme.shop.customers`.

Perform the following:

1. Rewrite `package-info.java` with the new display name while keeping `id = "customer"`.
2. Move the module package to `com.acme.shop.customers`.
3. Keep the named interface name `api` unchanged.
4. Check `allowedDependencies = "customer::api"` on the CRM module.
5. Use `ApplicationModules.getModuleByName("customer")` to look it up.
6. Confirm `getDisplayName()` returns “Customer Profile”.
7. Confirm the new base package is `com.acme.shop.customers`.
8. Run `ApplicationModules.verify()` to check the dependency graph.

Expected result:

| Property | Value after change |
|---|---|
| Package | `com.acme.shop.customers` |
| Identifier | `customer` |
| Display name | `Customer Profile` |
| Named interface | `api` |
| Dependency reference | `customer::api` |

Explain why CRM does not need to change its dependency reference when the package and display name changed while the logical identifier was preserved.

## 14. Identifier Review Checklist

- [ ] Package name is treated as code location, not display name.
- [ ] Module has a clear logical identifier when stability across package refactorings is needed.
- [ ] Display name accurately describes responsibility and business language.
- [ ] `id` does not contain `::`.
- [ ] Identifier is used consistently in `allowedDependencies`.
- [ ] `sharedModules` and lookups use the logical identifier.
- [ ] Named interface references have the form `module-id::interface-name`.
- [ ] Tests verify module existence using `getModuleByName(id)`.
- [ ] Package renames update related imports and Java/Spring configurations.
- [ ] Module model is still properly discovered after changes.
- [ ] `ApplicationModules.verify()` reports no new violations.
- [ ] Display documentation uses the new display name.

## 15. Key Takeaways

Package name, logical identifier, and display name are three different values. The package name organizes source code; the identifier identifies the module in the module model and dependency references; the display name helps readers understand the module in documentation and display interfaces. Use `@ApplicationModule(id = "...", displayName = "...")` to separate the two names at the module level. When changing the display name, keep `id` unchanged. When changing a package, an explicit `id` helps preserve logical identity, though package-related imports and configurations must still be updated. Use `ApplicationModules.getModuleByName(id)`, `getIdentifier()`, and `getDisplayName()` to verify the result.

## References

- [Spring Modulith API – `@ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API – `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API – `Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
