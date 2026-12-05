# allowedDependencies Does Not Match the Identifier

When Spring Modulith reports a disallowed dependency even though the module name looks right, the cause usually lies in the identifier that the module model actually uses. Values in `allowedDependencies` must match the target module's logical identifier and, if declaring a named interface, must also match that interface's name.

For example, the `shipping` module wants to use `inventory`'s API. Configuring `inventory::api` is valid only if the model detects the target module with identifier `inventory` and that module actually exposes a named interface `api`. Display names in documentation, Java class names, folder names, or package names guessed by the team may differ from the identifier Spring Modulith uses.

This lesson explains how to determine the real identifier, spot common mistakes, and fix `allowedDependencies` without accidentally opening access to internal packages.

## 1. Understand the structure of a dependency identifier

An application module has a root package, a logical identifier, and optionally multiple named interfaces. For example:

~~~text
com.example
├── Application.java
├── inventory
│   ├── package-info.java
│   ├── StockAvailability.java
│   ├── api
│   │   ├── package-info.java
│   │   └── StockSummary.java
│   └── internal
│       └── StockRepository.java
└── shipping
    ├── package-info.java
    └── ShippingService.java
~~~

Under default module detection, direct subpackages beneath the application's root package are application module root packages. With the structure above, the local logical names of the modules are typically `inventory` or `shipping`.

The `inventory` module has its default API in root package `com.example.inventory`. The `api` subpackage becomes a named interface only when explicitly exposed:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.inventory.api;
~~~

The consumer module `shipping` declares dependencies in its own `package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
~~~

The syntax has two parts:

- The part before `::` is the providing module's identifier.
- The part after `::` is the name of the named interface the consumer module is allowed to use.

A package named `api` does not automatically become a named interface name just because the package is called `api`. The annotation must be declared and the name in the annotation must match the part after `::`.

## 2. Distinguish identifier, display name, and package name

These three values serve different purposes:

| Value | Example | Role |
|---|---|---|
| Root package | `com.example.inventory` | Package location of the module |
| Logical identifier | `inventory` | Identifier used in `allowedDependencies` by default |
| Display name | Inventory Management | Human-friendly name shown in documentation |

Do not use `displayName` to declare `allowedDependencies`. `displayName` is for readers, whereas the identifier is used by Spring Modulith to link modules in the architecture model.

In the default layout, the local identifier is usually derived from the module package name. Thus, if the root package is `com.example.inventory`, `inventory` is normally the right identifier. However, some configurations cause the identifier to differ from the last package segment; inspect the model instead of guessing.

## 3. Inspect the identifier that Spring Modulith actually detects

Before editing annotations, print the module model to see the logical names and root packages Spring Modulith recognized:

~~~java
package com.example;

import org.springframework.modulith.core.ApplicationModules;

class InspectModules {

    public static void main(String[] args) {
        var modules = ApplicationModules.of(Application.class);
        System.out.println(modules);
    }
}
~~~

The module model output contains details about each module, logical name, and root package. Compare those details against the values in `allowedDependencies`.

With the current Spring Modulith API, you can query a module by name and inspect the named interfaces it exposes:

~~~java
var modules = ApplicationModules.of(Application.class);

modules.getModuleByName("inventory")
        .ifPresent(module -> {
            System.out.println(module.getIdentifier());
            System.out.println(module.getNamedInterfaces());
        });
~~~

If the module's identifier was changed to `stock`, query by `stock`. The `getIdentifier()` API was introduced in Spring Modulith 1.3; for older versions, consult the API for your project's version or inspect the `modules` model representation.

To diagnose, confirm in order:

1. `Application.class` sits in the expected root package.
2. The providing module is actually detected.
3. The providing module's identifier matches the part before `::`.
4. The named interface exists and its name matches the part after `::`.
5. The consumer module declares the dependency in the right package.

## 4. Wrong module name errors

A frequent mistake is using a plural name or a custom business name instead of the logical identifier.

For instance, a module has root package `com.example.inventory`, yet the consumer declares:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventories"
)
package com.example.shipping;
~~~

While the actual identifier is `inventory`. Fix it to:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.shipping;
~~~

If you need to restrict to the `api` named interface, use:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
~~~

Do not add class names like `StockRepository` or `StockAvailability` to `allowedDependencies`. This attribute describes module relationships, not a list of classes allowed for import.

## 5. Wrong named interface name errors

Suppose the `api` package is declared as:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.inventory.api;
~~~

Yet the consumer writes:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::public-api"
)
package com.example.shipping;
~~~

The module identifier `inventory` is right, but the named interface `public-api` does not exist. Update one side so they match. If you want to keep the name `api`, the consumer must use:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
~~~

If you want the named interface to be `public-api`, update the annotation on the exposed package:

~~~java
@org.springframework.modulith.NamedInterface("public-api")
package com.example.inventory.api;
~~~

When renaming a named interface, find and update all consumers referencing the old name. Package names and named interface names are separate concepts; the annotation value is what is used in `module::interface` syntax.

## 6. Custom identifier via @ApplicationModule(id)

In Spring Modulith versions supporting the `id` attribute on `@ApplicationModule`, a module can declare a stable identifier instead of the default logical name. For example:

~~~java
@org.springframework.modulith.ApplicationModule(id = "stock")
package com.example.inventory;
~~~

If the `inventory` module has an `api` named interface, consumers must reference the `stock` identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "stock::api"
)
package com.example.shipping;
~~~

In this case, using `inventory::api` will not match the custom identifier `stock`.

Distinguish `id` from `displayName`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "stock",
        displayName = "Inventory Management"
)
package com.example.inventory;
~~~

- `stock` is the logical identifier used in module relationships.
- `Inventory Management` is the display name for documentation and human readers.

Do not use the `displayName` string in `allowedDependencies`. When changing a module's `id`, search for every reference to the old identifier, including `allowedDependencies` and other configurations using module names.

## 7. Local identifier and fully-qualified module name

By default, Spring Modulith uses local module names. For instance, `com.example.inventory` is typically identified as `inventory`.

If an application has multiple root packages detected via `additionalPackages` containing modules with the same local name, you can configure fully-qualified module names:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(useFullyQualifiedModuleNames = true)
@SpringBootApplication
class Application {
}
~~~

When this option is enabled, default identifiers are formed from full package names. For example, a dependency on the `api` named interface may need to be written as:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "com.example.inventory::api"
)
package com.example.shipping;
~~~

If the consumer still uses `inventory::api` while the model expects `com.example.inventory::api`, the identifier will not match.

Enable fully-qualified names only when required by multiple root packages or module name collisions. When changing this option, review all `allowedDependencies` and module-referencing configurations so they follow the same convention.

## 8. Check whether the module is detected

An identifier cannot match if the target module does not yet appear in the model. By default, Spring Modulith looks for application modules in direct subpackages of the package containing the Spring Boot application class.

For instance, with the application class in `com.example`, the following structure matches default detection:

~~~text
com.example
├── Application.java
├── inventory
└── shipping
~~~

If a module lies outside the root package, sits deeper than expected, or is managed by a custom detection strategy, inspect how modules are detected:

- Place the application class in the right root package.
- If using `@Modulithic(additionalPackages = ...)`, confirm the additional package is declared.
- If using the `explicitly-annotated` detection strategy, ensure the module package is annotated with `@ApplicationModule` or jMolecules `@Module`.
- If using a custom `ApplicationModuleDetectionStrategy`, confirm the strategy is registered and selects the right module root packages.
- If using nested modules, check the parent and child module identifiers in the actual model.

Do not fix an undetected module error by adding a guessed string to `allowedDependencies`. First make the module appear in the model.

## 9. Place allowedDependencies on the right side

`allowedDependencies` is declared on the consuming module, meaning the module creating the dependency.

For example, `shipping` uses `inventory`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
~~~

Putting this configuration in `inventory`'s `package-info.java` has the opposite meaning: it specifies which modules `inventory` is allowed to depend on. It does not grant `shipping` permission to use `inventory`.

Read the relationship directionally:

~~~text
shipping  ─────depends on─────>  inventory::api
  consumer                         provider
  declares                         provides
  allowedDependencies              named interface
~~~

If a violation message states that the `shipping` module is not allowed to depend on `inventory`, inspect the annotation on `shipping`'s root package first.

## 10. Choose the exact named interface scope

When declaring explicit dependencies, you can specify the API scope that the consumer is allowed to use:

| Syntax | Meaning |
|---|---|
| `inventory` | Declares a dependency on the `inventory` module by module identifier |
| `inventory::api` | Allows the `api` named interface |
| `inventory::*` | Allows all declared named interfaces; excludes the root package |
| `inventory::**` | Allows the root package and all declared named interfaces |

If the consumer needs the root package and a specific named interface, declare each appropriate entry or use a covering syntax intentionally. Do not use a broad wildcard just to silence identifier errors; doing so weakens control over the API surface.

A package named `internal` remains internal if it is not exposed according to the module model. Adding the module name to `allowedDependencies` does not turn every subpackage into a public API. With `OPEN` modules, internal access rules may differ; use that module type only when the project intentionally adopts the corresponding legacy migration strategy.

## 11. Understand the default state and empty lists

A common point of confusion is that leaving `allowedDependencies` at its default differs from declaring an empty list.

- Omitting `allowedDependencies`: does not enable an explicit module dependency allowlist restriction.
- Declaring `allowedDependencies` with an empty list: the module is not allowed to depend on any other application module under that list.
- Declaring one or more identifiers: only dependencies matching the declared entries are allowed.

Therefore, if you accidentally write an annotation with `allowedDependencies = {}`, tests may report that all dependencies are disallowed. If the goal is not to restrict dependencies with an allowlist, leave the attribute at its default value. If you want strict module protection, declare the exact required dependencies.

## 12. Troubleshooting and fixing workflow

When `verify` reports that `allowedDependencies` does not match the identifier, follow this sequence:

1. Read the source module in the violation message. That is the module whose `allowedDependencies` annotation needs checking.
2. Print `ApplicationModules.of(Application.class)` to view the module list and logical names.
3. Confirm the target module exists in the model and identify its root package.
4. Confirm whether the module has a custom `id` or uses a local or fully-qualified identifier.
5. If the dependency uses `module::interface`, inspect the `@NamedInterface` annotation and exact name.
6. Verify `allowedDependencies` is declared on the consumer and in the right `package-info.java`.
7. Edit the identifier or named interface only after confirming the actual model.
8. Re-run `ApplicationModules.verify()` and check related dependencies.

You can keep a simple architecture test:

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedModuleDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

If the test still fails, read the entire violation list. A consumer may have multiple mismatched dependency identifiers; fixing the first error does not guarantee the remaining entries are correct.

## 13. Practice exercise

1. Create an `inventory` module with root package `com.example.inventory` and named interface `api`.
2. Declare `@NamedInterface("api")` in `package-info.java` of package `inventory.api`.
3. Declare that `shipping` may depend only on `inventory::api`.
4. Intentionally change `inventory` to `inventories` and run `verify` to observe the error.
5. Restore the correct identifier, then change `api` to `public-api` in `allowedDependencies` to observe the named interface error.
6. Try setting custom `id = "stock"` on the `inventory` module and update the consumer to `stock::api`.
7. If the project uses fully-qualified module names, inspect the displayed identifier and update dependencies accordingly.
8. Run the architecture test and explain why Java compilation can succeed while Spring Modulith verification still fails.

After the exercise, you should be able to distinguish module identifier, package name, display name, and named-interface name; inspect the real identifier from the `ApplicationModules` model; and fix dependencies on the consumer side without accidentally widening APIs.

## References

- [Explicit Application Module Dependencies and Named Interfaces – Spring Modulith](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Verifying Application Module Structure – Spring Modulith](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModule Annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Modulithic Annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
