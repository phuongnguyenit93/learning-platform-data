# Renaming Packages While Preserving the Module Contract

This lesson belongs to the **Module identifier** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application into application modules with clear boundaries, public APIs, and dependency relationships. During refactoring, a team may need to rename or move a module's package. If the module name is derived directly from the package, changing the source code structure can cause the logical name referenced by other modules to change as well.

Spring Modulith allows declaring a **logical module identifier** using the `id` attribute of `@ApplicationModule`. Thanks to this, the team can change the module base package while keeping the logical identifier stable, continuing to use that name in `allowedDependencies` and related architectural contracts.

## 1. Package Name and Module Identifier Are Two Different Concepts

An application module has at least two pieces of information to distinguish:

- **Module base package** determines the root package and the scope of types belonging to the module.
- **Module identifier** is the logical name used to identify the module in the Spring Modulith model.

If no explicit identifier is declared, Spring Modulith creates a module name based on the package location relative to the application base package. For example, when an application scans from `com.acme`, a module at `com.acme.foo.bar` may be named `foo.bar`.

This means renaming a package from `com.acme.shop.order` to `com.acme.shop.orders` can cause the derived module name to change from `order` to `orders`.

You can declare the logical identifier independently of the package:

~~~java
@org.springframework.modulith.ApplicationModule(id = "order")
package com.acme.shop.order;
~~~

In this example:

- `com.acme.shop.order` is the module base package.
- `order` is the logical module identifier.
- Sub-packages belong to the `order` module's scope according to the active detection rules.

When the package changes, the team can keep `id = "order"` so the module's logical name remains stable.

## 2. Renaming the Package While Keeping the id Unchanged

Suppose the `order` module initially has the structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── api
│       ├── package-info.java
│       └── OrderQuery.java
└── shipping
    └── package-info.java
~~~

File `order/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "order",
    displayName = "Order Management"
)
package com.acme.shop.order;
~~~

The API package is exposed with the name `api`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.order.api;
~~~

The `shipping` module is allowed to use that API:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::api"
)
package com.acme.shop.shipping;
~~~

After refactoring, the team renames the module base package from `com.acme.shop.order` to `com.acme.shop.orders`:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── api
│       ├── package-info.java
│       └── OrderQuery.java
└── shipping
    └── package-info.java
~~~

New metadata file:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "order",
    displayName = "Order Management"
)
package com.acme.shop.orders;
~~~

The named interface keeps the name `api`, while its package declaration moves to the new package:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
~~~

The `shipping` module can still declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::api"
)
package com.acme.shop.shipping;
~~~

The logical name `order` and the named interface name `api` did not change, so the dependency string `order::api` remains unchanged. This is the primary benefit of decoupling the logical identifier from the package name.

## 3. What Does @ApplicationModule(id) Declare?

The `id` attribute of `@ApplicationModule` sets the identifier for the application module. If this attribute is omitted, the default value is an empty string and the framework uses naming rules based on the package/module source.

Example:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "order"
)
package com.acme.shop.orders;
~~~

Key points to remember:

- `id` is the logical name of the module.
- `id` is not a Java package name.
- `id` can stay stable across changes to the module base package name.
- The `id` value must not contain the `::` delimiter, as this symbol is used to reference named interfaces.
- Each module in the same model must have its own identifier, not colliding with another module.

If you need a friendly display name in documentation or diagrams, use `displayName`:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "order",
    displayName = "Order Management"
)
package com.acme.shop.orders;
~~~

`id` serves logical identification; `displayName` serves human presentation. You can change the display name without changing the identifier.

## 4. Dependencies on Modules Using Logical Identifiers

When a module declares `allowedDependencies`, the module name portion of the dependency string must match the logical identifier declared by the providing module.

For example, `inventory` exposes the named interface `availability`:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

The `inventory` module can declare its own identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "inventory"
)
package com.acme.shop.inventory;
~~~

The `order` module allows dependencies on that named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "order",
    allowedDependencies = "inventory::availability"
)
package com.acme.shop.orders;
~~~

The dependency structure can be read as follows:

| Part | Meaning |
|---|---|
| `inventory` | Logical identifier of the providing module. |
| `::` | Delimiter separating the module and named interface. |
| `availability` | Name of the named interface exposed by the providing module. |

If the `inventory` package is renamed while `id = "inventory"` and `@NamedInterface("availability")` are kept unchanged, consumers still reference `inventory::availability`.

Conversely, if `id` is changed to `stock`, consumers declaring `inventory::availability` must be updated to `stock::availability`.

## 5. Distinguishing id, displayName, Package Name, and Named Interface Name

These four types of names have different roles:

| Component | Example | Role |
|---|---|---|
| Module base package | `com.acme.shop.orders` | Defines the package scope and types belonging to the module. |
| Logical module identifier | `order` | Identifies the module in the model and dependency declarations. |
| Display name | `Order Management` | Display name in documentation or diagrams. |
| Named interface name | `api` | Identifies a public API group within a module. |

Do not use `displayName` in place of `id`. Changing the display name only changes how the module is presented; it is not a way to preserve or change the logical name referenced in dependencies.

Similarly, keeping `id` unchanged does not cause the old Java package to continue existing. The base package and the fully qualified names of classes still change with the refactoring.

## 6. id Does Not Replace Module Detection

Declaring `@ApplicationModule(id = "order")` only sets the identifier for a module that has already been discovered. It does not arbitrarily select any package as a module base package and does not automatically expand the application's scan scope.

With the default strategy, Spring Modulith looks for application modules in direct sub-packages of the package containing the `@SpringBootApplication` class. Therefore, when renaming a package:

- If the new package remains in the exact position expected by the default detection strategy, the module continues to be discovered by that convention.
- If the new package moves to a deeper nested location, the team needs to evaluate an appropriate module detection strategy, nested modules, or explicit marking.
- If the new package lies outside the application base package, review the module discovery scope and Spring Boot component scanning configuration.

For example, changing `com.acme.shop.order` to `com.acme.shop.orders` still keeps the module at the direct sub-package level of `com.acme.shop`. However, moving to `com.acme.shop.business.orders` may require adjusting detection, because `business` becomes the direct sub-package.

Therefore, address two separate questions:

1. Is the new package discovered by Spring Modulith as a module base package?
2. Once discovered, does the module retain the desired logical identifier?

## 7. id Does Not Preserve Full Java Class Names

Keeping `id` stable only preserves the logical module identifier. It does not preserve fully qualified class names, package declarations, or Java imports.

Example before renaming the package:

~~~java
import com.acme.shop.order.api.OrderQuery;
~~~

After moving to the new package:

~~~java
import com.acme.shop.orders.api.OrderQuery;
~~~

The following still need to be updated to the new package:

- `package` declarations in Java files.
- `import` statements in consumers.
- `package-info.java` of the module and named interfaces.
- Component scanning, entity scanning, or package-based integration configurations if used by the project.
- Reflection, serialization mappings, or external configurations referencing fully qualified class names.
- Tests, fixtures, and documentation mentioning the old package name.

A logical identifier is not a package alias and does not generate compatibility classes in place of moved classes.

## 8. Kotlin Can Declare id Using a Metadata Carrier

If a project uses Kotlin and does not have `package-info.java`, place metadata on a type in the root package, marked with `@PackageInfo`:

~~~kotlin
package com.acme.shop.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    id = "order",
    displayName = "Order Management"
)
@PackageInfo
class ModuleMetadata
~~~

A named interface in a sub-package can also use a metadata carrier:

~~~kotlin
package com.acme.shop.orders.api

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@NamedInterface("api")
@PackageInfo
class ModuleMetadata
~~~

The metadata carrier type must reside in the exact package it describes. `@PackageInfo` tells Spring Modulith that the type represents package metadata; `@ApplicationModule` sets the module identifier, and `@NamedInterface` sets the public API name.

## 9. Workflow for Renaming a Package While Keeping the Module Contract

The refactoring can be carried out in the following sequence:

1. **Record the current identifier.** Identify the module's logical id and display name.
2. **Record consumers.** Find `allowedDependencies` declarations referencing the module or named interfaces.
3. **Finalize the target package.** Ensure the new location is still recognized by the module detection strategy.
4. **Declare an explicit id.** Add `@ApplicationModule(id = "...")` before or in the same change as the package rename.
5. **Move the module and metadata.** Update package declarations of classes, package metadata, and named interfaces.
6. **Keep named interface names if the contract is unchanged.** If the API capability remains the same, continue using the same names such as `api`, `availability`, or `spi`.
7. **Update Java references.** Fix imports, component scanning, reflection, and package-dependent configurations.
8. **Keep dependency declarations.** If the logical id and named interface name are unchanged, strings like `order::api` can remain unchanged.
9. **Verify the model.** Confirm the module is discovered at the new package, has the desired identifier, and does not violate dependency rules.
10. **Update documentation.** Synchronize diagrams, package trees, and developer guides with the new location.

If the intention is to also change the module's logical name, treat that as a separate contract change: update all consumers referencing the old identifier within the same migration plan.

## 10. Verifying the Module Identifier After Renaming a Package

After moving the package, use `ApplicationModules` to verify the structure:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Spring Modulith's model API provides `ApplicationModule.getIdentifier()` to read the logical identifier and `getBasePackage()` to read the module base package. When inspecting via code or a debugger, these two values confirm that the new package has been associated with the desired identifier.

You can use the following snippet to inspect the model:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

for (ApplicationModule module : modules) {
    System.out.printf(
        "id=%s, basePackage=%s%n",
        module.getIdentifier(),
        module.getBasePackage()
    );
}
~~~

The expected output after refactoring looks like:

~~~text
id=order, basePackage=com.acme.shop.orders
id=inventory, basePackage=com.acme.shop.inventory
~~~

The package name changed, while the logical identifier of `order` remained `order`. Then, `verify()` checks dependencies and encapsulation rules against the new model.

## 11. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Module gets an unexpected new identifier | `id` is not declared, so the name is derived from the new package. | Declare a stable `@ApplicationModule(id = "...")`. |
| Module disappears after renaming the package | The new package is no longer recognized by the detection strategy. | Check the application base package and detection strategy. |
| Consumer no longer has a valid dependency | `id` or named interface name changed, but `allowedDependencies` was not updated. | Synchronize the identifier and `module::interface` string. |
| Java fails to compile after refactoring | Imports or package declarations still use old names. | Update fully qualified class names. |
| Spring does not create beans | The new package lies outside the component scanning scope or scan configuration. | Check component scan and related configurations. |
| Two modules use the same id | The identifier no longer uniquely distinguishes modules. | Choose a distinct identifier for each module. |
| Using displayName to preserve dependencies | Confusing the display name with the logical identifier. | Use the `id` attribute for the logical name. |

## Key Takeaways

The package name determines the location and source code scope of an application module; the logical identifier determines the module name in the Spring Modulith model. When renaming a package, declaring `@ApplicationModule(id = "order")` keeps the identifier stable so dependencies like `order::api` continue referencing the right module and named interface.

However, `id` does not replace module detection, does not preserve Java fully qualified class names, and does not automatically update component scanning. Keep the identifier and named interface names when the logical contract does not change, update the necessary package references, and run `ApplicationModules.verify()` to confirm the model after refactoring.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — ApplicationModuleIdentifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [Spring Modulith — ApplicationModuleSource API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSource.html)
