# Identifiers in allowedDependencies

When declaring `@ApplicationModule(allowedDependencies = ...)`, Spring Modulith needs to know exactly which module is allowed to be the target of a dependency. Strings in `allowedDependencies` reference the **module identifier** (the module's logical identifier), not a display name intended for documentation or an arbitrary sub-package name.

Spring Modulith lets you set an explicit identifier via the `id` attribute of `@ApplicationModule`. This identifier is used in dependency declarations and module-referencing configurations. Understanding how to set and resolve identifiers helps avoid errors caused by renaming packages, confusing `displayName`, or misspelling named interface names.

## 1. Distinguishing Identifier, Package, and displayName

An application module has a root package, a logical identifier, and optionally a display name. These three concepts serve different purposes:

| Concept | Example | Purpose |
|---|---|---|
| Base package | `com.acme.shop.catalog` | Defines the package scope belonging to the module |
| Module identifier | `product-catalog` | Identifies the module in configurations such as `allowedDependencies` |
| Display name | `Product Catalog` | Human-readable name used in documentation and display |

If `id` is not declared, Spring Modulith derives the module identifier from the package structure. By default, the module name is the direct sub-package name (local module name). If the application enables `useFullyQualifiedModuleNames`, the default name uses the full package. When an explicit `id` is declared, use that identifier in module references.

`displayName` is for display only. Changing `displayName` is not a way to change the module identifier, and this value should not be used in `allowedDependencies`.

## 2. Setting an Identifier with @ApplicationModule

Suppose the `catalog` module has the root package `com.acme.shop.catalog`. Place metadata in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        id = "product-catalog",
        displayName = "Product Catalog"
)
package com.acme.shop.catalog;
```

In which:

- `id = "product-catalog"` is the logical identifier that other modules use when referencing it.
- `displayName = "Product Catalog"` is the display name for documentation or diagrams.
- The root package remains `com.acme.shop.catalog`; the identifier does not change the Java package.

`@ApplicationModule` can be placed on a package or a type residing in the module's root package. Using `package-info.java` keeps metadata right next to the package declaration and makes it easy to recognize when reading the module structure.

The `id` attribute must not contain the `::` delimiter. Spring Modulith uses this delimiter to separate the module identifier and the named interface name in a dependency selector. Choose a non-empty, stable identifier that is unique across the application's modules.

## 3. Using Identifiers in allowedDependencies

Suppose the `orders` module needs to use the API of the `catalog` module. When `catalog` has declared `id = "product-catalog"`, the `orders` module references it using that identifier:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "product-catalog"
)
package com.acme.shop.orders;
```

This declaration allows `orders` to depend on the unnamed API (base package API) of the `product-catalog` module. The package name `catalog` is no longer the reference value to use once the module has the explicit identifier `product-catalog`.

If a module needs to depend on a specific named interface, join the identifier and the named interface name with `::`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "product-catalog::catalog-api"
)
package com.acme.shop.orders;
```

The API-providing module declares the corresponding named interface, for example:

```java
@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog.api;
```

Then, `orders` is allowed to reference types belonging to the `catalog-api` named interface of the module with identifier `product-catalog`. The string `catalog-api` is the name declared in `@NamedInterface`, not implicitly the package name `api`.

## 4. Selector Structure of allowedDependencies

An entry in `allowedDependencies` can specify a module or a specific named interface:

```text
<module-identifier>
<module-identifier>::<named-interface-name>
```

Common selector forms:

| Selector | Allowed scope |
|---|---|
| `product-catalog` | The unnamed API in the module's root package |
| `product-catalog::catalog-api` | The `catalog-api` named interface |
| `product-catalog::*` | All declared named interfaces of the module, excluding the unnamed API in the root package |
| `product-catalog::**` | The unnamed API in the root package and all declared named interfaces of the module |

Multiple entries can be declared when a module needs multiple contracts:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "product-catalog::catalog-api",
                "customer-management::customer-api"
        }
)
package com.acme.shop.orders;
```

Each entry must reference the exact identifier of the target module and, if `::` is present, the exact exposed named interface name. `*` and `**` have different meanings: `*` only covers named interfaces; `**` covers both the root package and all named interfaces.

## 5. Default Identifiers and Fully Qualified Module Names

By default, Spring Modulith uses local module names derived from packages. For example:

```text
com.acme.shop
├── orders
├── catalog
└── customers
```

The corresponding default identifiers are usually `orders`, `catalog`, and `customers`. If multiple root packages are included in the same Modulith and local module names might collide, you can request fully qualified package names via `@Modulithic`:

```java
@org.springframework.boot.autoconfigure.SpringBootApplication
@org.springframework.modulith.Modulithic(
        useFullyQualifiedModuleNames = true
)
public class ShopApplication {
}
```

When this option is enabled, the default name used in module references will be the full package, such as `com.acme.shop.catalog`. This option is useful when an application has multiple root packages and child modules could have colliding local names.

Do not mix local names and fully qualified names in the same allowlist without clearly knowing the application's naming mode. If a module has an explicit `id`, use that declared identifier consistently in `allowedDependencies` and related module-referencing configurations.

## 6. Inspecting Identifiers Recognized by the Module Model

You can inspect each module's identifier using the `ApplicationModule.getIdentifier()` API:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(module -> System.out.printf(
        "package=%s, id=%s, displayName=%s%n",
        module.getBasePackage().getName(),
        module.getIdentifier(),
        module.getDisplayName()));
```

`getIdentifier()` returns `ApplicationModuleIdentifier`, a value object representing the logical identifier. `toString()` lets you display the identifier value. This API is useful when you need to confirm that Spring Modulith read the module's metadata correctly.

After checking identifiers, run architecture tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesAllowedModuleIdentifiers() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks whether actual dependency relationships comply with `allowedDependencies`. If an identifier in the allowlist does not point to an existing module, or a specified named interface does not exist, dependency resolution will fail and the metadata or selector must be fixed.

## 7. Common Mistakes

| Incorrect declaration | Why it is wrong | How to fix |
|---|---|---|
| `allowedDependencies = "Product Catalog"` | Uses `displayName` instead of the identifier | Use `product-catalog` |
| `allowedDependencies = "catalog"` when the module sets `id = "product-catalog"` | References an old name or inferred package name | Use `product-catalog` |
| `allowedDependencies = "product-catalog::api"` when the named interface is named `catalog-api` | Interface name does not match metadata | Use `product-catalog::catalog-api` |
| `id = "product-catalog::catalog-api"` | Puts selector delimiter into the module identifier | Only set `id = "product-catalog"` |
| Using full package when the app uses local names | Does not match default naming mode | Use local names or enable `useFullyQualifiedModuleNames` consistently |
| Changing `id` without updating the allowlist | Consuming modules still reference the old identifier | Update all references and re-run verification |
| Using `*` when wanting to include the root package API | `*` only selects named interfaces | Use `**` if the base package API is also needed |

Another note: `allowedDependencies` has three states to distinguish. Omit the attribute to keep the default unrestricted allowlist behavior; declare an empty array to disallow dependencies on other modules; declare one or more entries to allow only the listed modules/interfaces. Shared modules configured at the application level are still handled by Spring Modulith according to shared module rules.

## 8. Safe Workflow for Changing a Module Identifier

When you need to change a module's identifier, follow this sequence:

1. Identify the root package and current identifier using `ApplicationModules`.
2. Change `id` in the providing module's metadata.
3. Find all `allowedDependencies` referencing the old identifier and update them to the new identifier.
4. Update other configurations that reference module identifiers, such as the shared modules list if present.
5. Run `ApplicationModules.of(ShopApplication.class).verify()` to catch incorrect selectors or disallowed dependencies.
6. Re-check architectural documentation and diagrams if they display identifiers or display names.

The identifier is the technical name referenced by other modules. Keep it stable across package or presentation changes if the dependency contract does not need to change. When renaming solely for readability, consider updating `displayName` instead of changing `id`.

## References

- [Spring Modulith – Fundamentals: Explicit Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [ApplicationModuleIdentifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Modulithic annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
