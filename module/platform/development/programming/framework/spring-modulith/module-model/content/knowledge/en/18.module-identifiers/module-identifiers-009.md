# Setting Application-Wide Module Naming Rules

By default, Spring Modulith sets the logical identifier of an application module to the package name relative to the scanned root package. For example, a module residing at `com.acme.shop.catalog` under the root `com.acme.shop` has the identifier `catalog`. When an application has multiple root packages, different roots can both contain a `catalog` sub-package, leading to identifier collisions.

You can set a naming rule shared across the entire application using the `useFullyQualifiedModuleNames` attribute on `@Modulithic`. When this attribute is enabled, Spring Modulith uses the full package name as the identifier, such as `com.acme.shop.catalog` and `com.acme.shared.catalog`. This is a useful option when using `additionalPackages` or when module names must not collide across multiple namespaces.

After this lesson, you will be able to:

- Distinguish local module names from fully qualified module names.
- Enable the fully qualified naming rule with `@Modulithic(useFullyQualifiedModuleNames = true)`.
- Understand the relationship between the root package, `additionalPackages`, and module identifiers.
- Update `allowedDependencies` and `sharedModules` to match the active identifiers.
- Inspect actual identifiers using `ApplicationModules` and `ApplicationModule.getIdentifier()`.

## 1. How Are Logical Module Identifiers Created?

Spring Modulith discovers application modules from selected packages beneath the root package. Each module has a logical identifier to distinguish it in the module model. By default, the identifier is the package name portion below the root package.

For example, the application class resides in `com.acme.shop`:

```text
com.acme.shop                         <- root package
├── ShopApplication.java
├── catalog                           <- module identifier: catalog
├── checkout                          <- module identifier: checkout
└── inventory                         <- module identifier: inventory
```

With this structure, the local identifiers are `catalog`, `checkout`, and `inventory`, respectively. The full package name of the `catalog` module is still `com.acme.shop.catalog`, while the default identifier is simply `catalog`.

The module name in the model is not the application's display name. The `systemName` attribute of `@Modulithic` sets the logical name of the overall system for generated documentation; it does not change module identifiers. Similarly, `ApplicationModuleIdentifier` is a value object representing an identifier, not a configuration for assigning an arbitrary alias to a package.

## 2. Why Can Multiple Root Packages Cause Name Collisions?

An application may need to analyze additional namespaces beyond the main Spring Boot application class's package. `@Modulithic(additionalPackages = ...)` allows declaring additional root packages. Spring Modulith will run module detection for each of those roots.

Suppose the application has the structure:

```text
com.acme.shop                         <- root from ShopApplication
├── ShopApplication.java
├── catalog                           <- shop's catalog module
└── checkout                          <- checkout module

com.acme.shared                       <- additional root
├── catalog                           <- shared catalog module
└── configuration                     <- shared configuration module
```

Declaring the additional root:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

If local names are used, both `com.acme.shop.catalog` and `com.acme.shared.catalog` have the identifier `catalog`. This situation creates ambiguity when declaring dependencies, selecting modules in tests, or reading the module model.

## 3. Enabling Fully Qualified Module Names Application-Wide

Add `useFullyQualifiedModuleNames = true` to the `@Modulithic` annotation on the main application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(
        additionalPackages = "com.acme.shared",
        useFullyQualifiedModuleNames = true
)
@SpringBootApplication
public class ShopApplication {
}
```

With this configuration, identifiers are generated from full package names:

| Module package | Default identifier | Identifier with fully qualified enabled |
|---|---|---|
| `com.acme.shop.catalog` | `catalog` | `com.acme.shop.catalog` |
| `com.acme.shop.checkout` | `checkout` | `com.acme.shop.checkout` |
| `com.acme.shared.catalog` | `catalog` | `com.acme.shared.catalog` |
| `com.acme.shared.configuration` | `configuration` | `com.acme.shared.configuration` |

The two modules sharing the local name `catalog` now have distinct identifiers. This rule is applied by default to modules created in the application module arrangement, including additional root packages.

The default value of `useFullyQualifiedModuleNames` is `false`. If there are no name collisions across root packages and the team prefers concise identifiers, you can keep the default.

## 4. `@Modulith` Can Be Used Instead of `@Modulithic`

Spring Modulith also provides the `@Modulith` annotation, which combines Modulith conventions with `@SpringBootApplication` and exposes the corresponding attributes as aliases. If the project uses this annotation on the application class, the same option can be enabled:

```java
package com.acme.shop;

import org.springframework.modulith.Modulith;

@Modulith(
        additionalPackages = "com.acme.shared",
        useFullyQualifiedModuleNames = true
)
public class ShopApplication {
}
```

Choose the annotation that matches how the project declares its application class. You do not need to declare both `@Modulith` and `@Modulithic` on the same class just to enable the fully qualified naming rule.

## 5. Updating Places That Reference Module Identifiers

When enabling fully qualified names, configurations and code snippets using module names must use the new identifiers. If old local names are kept, Spring Modulith will not find the module under that name or the allowlist will not point to the intended module.

### `allowedDependencies`

Suppose `checkout` needs to depend on the `api` named interface of module `com.acme.shared.catalog`. Declare it in the `checkout` package:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "com.acme.shared.catalog::api"
)
package com.acme.shop.checkout;
```

The part before `::` is the fully qualified module identifier; the part after is the named interface name. If the consuming module is allowed to use the entire API of the target module, you can use the full identifier with the appropriate wildcard, such as `com.acme.shared.catalog::**`.

### `sharedModules`

The `sharedModules` attribute on `@Modulithic` declares modules always included in the bootstrap of module integration tests. When fully qualified naming is enabled, use the full identifier here:

```java
@Modulithic(
        additionalPackages = "com.acme.shared",
        useFullyQualifiedModuleNames = true,
        sharedModules = "com.acme.shared.configuration"
)
@SpringBootApplication
public class ShopApplication {
}
```

If a module was marked as shared using the old local identifier `configuration`, update it to `com.acme.shared.configuration` after enabling the option.

### Querying Modules with `ApplicationModules`

When you need to retrieve a module by name, use the full identifier:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule catalog = modules
        .getModuleByName("com.acme.shared.catalog")
        .orElseThrow();

System.out.println(catalog.getIdentifier());
System.out.println(catalog.getBasePackage());
```

`getIdentifier()` returns the module's `ApplicationModuleIdentifier`. You can also create a value object from a string with `ApplicationModuleIdentifier.of("com.acme.shared.catalog")` when an API expects an identifier. This method only constructs an object representing the chosen name; it does not enable the fully qualified rule and does not modify the module model.

## 6. Verifying Actual Module Names

After changing the configuration, rebuild the module model from the main application class and print the modules:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

The output for each module displays its logical name and base package. Cross-check the displayed identifiers against the values used in `allowedDependencies`, `sharedModules`, and tests. If a module does not appear or a dependency is not recognized, check the root package, `additionalPackages`, and identifiers before changing Java packages.

You can add a JUnit check to lock down the naming configuration:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModularityTests {

    @Test
    void verifiesApplicationModuleArrangement() {
        var modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("com.acme.shop.catalog")).isPresent();
        assertThat(modules.getModuleByName("com.acme.shared.catalog")).isPresent();

        modules.verify();
    }
}
```

The example uses AssertJ to demonstrate verifying the existence of two non-colliding identifiers; include the AssertJ import according to the project's test dependencies.

## 7. Trade-Offs When Choosing Fully Qualified Names

| Criterion | Local name | Full package name |
|---|---|---|
| Brevity when declaring dependencies | Short, e.g. `catalog` | Longer, e.g. `com.acme.shared.catalog` |
| Multiple root packages with same sub-module name | Identifiers may collide | Distinguished by full package |
| Reading the module model | Easy to scan in a single-root app | Clearly shows the owning namespace |
| Renaming Java packages | Local identifier may remain unchanged if relative position stays the same | Identifier changes with the full package |
| Configuring `allowedDependencies` and `sharedModules` | Uses short names | Must use full identifiers |

Do not enable fully qualified names merely because full names appear clearer. Choose based on the root package structure and collision-avoidance requirements. If an application has only one root and no two modules share a local name, short identifiers are usually easier to read and change less when parent packages are restructured.

## 8. Distinguishing Naming from Module Detection

`useFullyQualifiedModuleNames` only determines how identifiers are created from packages already selected as modules. It does not determine which packages are discovered and does not replace the detection strategy.

| Mechanism | Role |
|---|---|
| `spring.modulith.detection-strategy` | Selects packages considered module base packages |
| `ApplicationModuleDetectionStrategy` | Customizes the rule for selecting module packages |
| `@Modulithic(additionalPackages = ...)` | Adds root packages for running module detection |
| `@Modulithic(useFullyQualifiedModuleNames = true)` | Uses full package names as module identifiers |
| `@ApplicationModule(allowedDependencies = ...)` | Restricts module identifiers or named interfaces a module may depend on |

For example, if a custom detection strategy selects `com.acme.shop.catalog`, the fully qualified option will make that module's identifier `com.acme.shop.catalog`. If the strategy does not select this package as a module, enabling fully qualified names will not by itself turn the package into a module.

## 9. Key Takeaways

By default, Spring Modulith uses package names relative to the root as logical module identifiers. When there are multiple root packages, sub-modules with the same name can collide. Set `useFullyQualifiedModuleNames = true` on `@Modulithic` or `@Modulith` to use full packages as identifiers across the application module arrangement. After enabling it, update module references in `allowedDependencies`, `sharedModules`, and module-querying code. This option adjusts how discovered modules are named; it does not change the detection strategy, package boundaries, or create arbitrary aliases.

## References

- [Spring Modulith 2.2.0 – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 2.2.0 API – `@Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith 2.2.0 API – `@Modulith`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulith.html)
- [Spring Modulith 2.2.0 API – `ApplicationModuleIdentifier`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [Spring Modulith 2.2.0 API – `ApplicationModuleSource`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSource.html)
