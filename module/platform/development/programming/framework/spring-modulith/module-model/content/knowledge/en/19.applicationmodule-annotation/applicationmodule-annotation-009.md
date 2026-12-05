# Comparing Annotations with the Actual Model

`@ApplicationModule` is where metadata for an application module is declared, whereas `ApplicationModules` and `ApplicationModule` are the actual model that Spring Modulith builds after analyzing packages, the module detection strategy, annotations, and dependencies in code. During an architecture review, simply reading `package-info.java` is not enough to know how Spring Modulith interprets the application. You need to construct the module model, inspect the resolved values, and compare them against the design intent.

This comparison helps uncover issues such as a module having a different identifier than expected, a display name not being loaded, a package being recognized as a separate module, a Named Interface missing types, a module being unintentionally open, or an allowlist not matching actual dependencies.

## 1. Annotations Are Inputs; the Module Model Is the Interpreted Result

`@ApplicationModule` can be placed on a package or on a type residing in the module's root package. In Java, metadata usually lives in `package-info.java`. In Kotlin, the annotation can be placed on a metadata class in the root package, typically combined with `@PackageInfo`.

Example metadata for the `orders` module:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = "inventory",
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.orders;
```

The annotation declares four intents:

- `id`: logical identifier of the module.
- `displayName`: friendly name to display in documentation and reports.
- `allowedDependencies`: modules or Named Interfaces that the module is allowed to depend on.
- `type`: whether the module is closed (`CLOSED`) or open (`OPEN`).

Spring Modulith does not merely copy the annotation into an object. The framework must discover which packages are modules, read the corresponding metadata, identify Named Interfaces, analyze type references, and build the dependency graph. The result is a module model that can be used for verification, documentation, and runtime support.

Therefore, it is important to distinguish:

| Declaration Source | Actual Model |
| --- | --- |
| Annotations and package structure in source | `ApplicationModules` containing the set of discovered modules |
| `id` in the annotation | `ApplicationModule.getIdentifier()` |
| `displayName` in the annotation | `ApplicationModule.getDisplayName()` |
| `type = OPEN/CLOSED` | `ApplicationModule.isOpen()` |
| `allowedDependencies` in the annotation | `ApplicationModule.getAllowedDependencies(modules)` resolved to target modules/interfaces |
| `@NamedInterface` on package/type | `ApplicationModule.getNamedInterfaces()` and `isExposed(type)` |
| Type references and event listeners in code | `getDirectDependencies()` or `getAllDependencies()` |

## 2. Distinguishing the `@ApplicationModule` Annotation from the `ApplicationModule` Model

These two types share the same name but belong to different packages:

| Type | Package | Role |
| --- | --- | --- |
| `@ApplicationModule` | `org.springframework.modulith` | Annotation configuring a module in source code |
| `ApplicationModule` | `org.springframework.modulith.core` | Object describing a module after Spring Modulith analyzes the application |

In the following example, import each appropriately as needed:

```java
import org.springframework.modulith.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
```

In `package-info.java`, the annotation is usually written with its fully qualified name to avoid ambiguity. In model inspection code, use the class `org.springframework.modulith.core.ApplicationModule`.

The annotation targets `PACKAGE` and `TYPE`. This allows Java to use `package-info.java`, while languages without package annotations can use a metadata type in the root package. Placing the annotation on an arbitrary class in a sub-package does not mean that class automatically creates a new module; package location and the module detection strategy still determine which package is the module base package.

In Kotlin, metadata can be placed on a class in the root package using `@PackageInfo`:

```kotlin
package com.acme.shop.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = ["inventory"]
)
class ModuleMetadata
```

In both Java and Kotlin, the goal is for Spring Modulith to read metadata for the exact module root. If the metadata type resides in a sub-package, the model may not apply the annotation to the module the team is inspecting.

## 3. Building the Module Model from the Application Class

`ApplicationModules.of(ShopApplication.class)` is the entry point for Spring Modulith to analyze the application:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

class ModuleModelInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.stream().forEach(System.out::println);
    }
}
```

`ApplicationModules` implements `Iterable<ApplicationModule>` and provides `stream()` to iterate over all discovered modules. You can use `getModuleByName()` to find a module by logical name, `getModuleByType()` to find the module containing a class, or `getModuleForPackage()` to find the module owning a package.

```java
ApplicationModule orders = modules.getModuleByName("orders")
        .orElseThrow(() -> new IllegalStateException("orders module not found"));

ApplicationModule owner = modules.getModuleByType(OrderLookup.class)
        .orElseThrow();

ApplicationModule packageOwner = modules.getModuleForPackage(
        "com.acme.shop.orders.spi"
).orElseThrow();
```

These three queries answer three different questions:

- Does a module with logical identifier `orders` exist?
- Which module does type `OrderLookup` belong to?
- Which module owns the `com.acme.shop.orders.spi` package?

If a query finds no result, check the module detection strategy and root packages before concluding that the annotation was ignored.

## 4. Comparing Base Package, Identifier, and Display Name

Suppose the module package is `com.acme.shop.orders` and the annotation declares `id = "orders"`, `displayName = "Order Management"`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleMetadataTests {

    @Test
    void reflectsDeclaredModuleMetadata() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
                .orElseThrow();

        assertThat(orders.getBasePackage().getName())
                .isEqualTo("com.acme.shop.orders");
        assertThat(orders.getIdentifier().toString())
                .isEqualTo("orders");
        assertThat(orders.getDisplayName())
                .isEqualTo("Order Management");
    }
}
```

Each API has its own meaning:

- `getBasePackage()` returns the module's root package.
- `getIdentifier()` returns `ApplicationModuleIdentifier`, the logical identifier.
- `getDisplayName()` returns the friendly name for display.

Do not use the display name instead of the identifier when looking up modules or declaring `allowedDependencies`. Display names may contain spaces or change for documentation purposes; identifiers must remain stable for use in the module model and dependency expressions.

If `id` is not declared, the identifier is typically derived from the local name of the module package, unless the application is configured to use fully-qualified module names. Therefore, inspect `getIdentifier()` rather than inferring it from the package name.

## 5. Comparing `OPEN` and `CLOSED` Module Types

By default, an application module is `CLOSED`. A closed module exposes an API and keeps types in sub-packages internal. An `OPEN` module does not protect internal packages in the same way; types in sub-packages are considered part of the unnamed interface unless explicitly assigned to a Named Interface.

Example of declaring an open module:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.legacy;
```

Comparing against the model:

```java
ApplicationModule legacy = modules.getModuleByName("legacy")
        .orElseThrow();

assertThat(legacy.isOpen()).isTrue();
```

For a closed module:

```java
assertThat(orders.isOpen()).isFalse();
```

The model exposes `isOpen()` to confirm whether the module is open. If a module is supposed to be closed yet the model returns `true`, check the `type` annotation, metadata types in Kotlin, or whichever metadata source was used to construct the module.

Do not conclude a module is `OPEN` just because a few internal types are exposed via a Named Interface. A Named Interface exposes a selective API region; `OPEN` relaxes the internal boundary of the entire module.

## 6. Comparing Public API and Internal Types

A module has its root package as the default API. Sub-packages can be exposed via Named Interfaces. The model provides `getNamedInterfaces()`, `isExposed(Class<?>)`, and `getInternalTypes()` to inspect the resolved boundaries.

Suppose the `orders` module has the structure:

```text
orders
├── package-info.java
├── OrderManagement.java
├── spi
│   ├── package-info.java
│   └── OrderLookup.java
└── internal
    └── OrderRepository.java
```

The `orders.spi` package is exposed:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
```

Comparing in a test:

```java
import static org.assertj.core.api.Assertions.assertThat;

var spi = orders.getNamedInterfaces().getByName("spi");

assertThat(spi).isPresent();
assertThat(orders.isExposed(OrderLookup.class)).isTrue();
assertThat(orders.isExposed(OrderManagement.class)).isTrue();
assertThat(orders.isExposed(OrderRepository.class)).isFalse();
```

`getNamedInterfaces()` returns the set of interfaces exposed by the module, including the unnamed interface of the root package and explicitly declared Named Interfaces. `getByName("spi")` looks up an interface by name. `isExposed(type)` answers whether a type belongs to an interface exposed by the module.

`getInternalTypes()` provides the types considered internal:

```java
orders.getInternalTypes().stream()
        .map(com.tngtech.archunit.core.domain.JavaClass::getName)
        .forEach(System.out::println);
```

During review, do not just check that the Named Interface exists. Verify that the right types meant to be exposed belong to that interface and that repositories/implementations are not accidentally exposed.

## 7. Comparing Declared `allowedDependencies`

`allowedDependencies` in the annotation is the allowlist of permissions for the source module. In the module model, `getAllowedDependencies(modules)` resolves those expressions into the corresponding target modules and Named Interfaces.

For example, the `billing` module declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders :: spi",
        "inventory"
    }
)
package com.acme.shop.billing;
```

You can read back the resolved allowlist:

```java
import java.util.Set;
import java.util.stream.Collectors;

Set<String> allowed = billing.getAllowedDependencies(modules).stream()
        .map(dependency -> {
            String moduleName = dependency.getTargetModule()
                    .getIdentifier().toString();

            var namedInterface = dependency.getTargetNamedInterface();

            return namedInterface == null
                    ? moduleName
                    : moduleName + " :: " + namedInterface.getName();
        })
        .collect(Collectors.toSet());
```

Expected result equivalent to:

```text
orders :: spi
inventory
```

Methods to understand:

- `getTargetModule()` returns the allowed target module.
- `getTargetNamedInterface()` returns the allowed Named Interface, or `null` if the dependency allows the target module's unnamed/base API.
- `getAllowedDependencies(modules)` includes explicitly declared dependencies as well as modules marked as shared at the application level.

Distinguish three configuration cases:

| Annotation | Meaning in the Module Model |
| --- | --- |
| Omitting `allowedDependencies` | No explicit allowlist applied; the module is not restricted to a specific module list |
| `allowedDependencies = {}` | No explicit dependencies to other modules allowed; application-level shared modules are still counted as allowed dependencies |
| `allowedDependencies = { "orders :: spi" }` | Only allows dependencies on the `spi` Named Interface of the `orders` module along with any declared shared modules |

Therefore, do not interpret an empty allowed dependencies list as though the annotation declared an empty allowlist. The annotation's default value represents an unrestricted mode; an explicit empty array is a clear restrictive policy.

This is a list of granted permissions, not the list of dependencies currently used by the code. To see which modules the code actually references, inspect direct dependencies.

## 8. Comparing Actual Dependencies Discovered from Code

Suppose `billing` injects `OrderLookup` from `orders.spi` and `InventoryManagement` from the `inventory` module. Those type references create actual dependencies from `billing` to the two target modules.

Retrieve direct dependencies:

```java
import org.springframework.modulith.core.ApplicationModuleDependency;

billing.getDirectDependencies(modules).stream()
        .forEach(dependency -> System.out.printf(
                "%s -> %s (%s)%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName(),
                dependency.getDependencyType()
        ));
```

`ApplicationModuleDependency` provides:

- `getSourceType()`: the type in the source module creating the dependency.
- `getTargetType()`: the type in the target module being referenced.
- `getTargetModule()`: the module owning the target type.
- `getDependencyType()`: the detected dependency kind, such as `USES_COMPONENT`, `EVENT_LISTENER`, `ENTITY`, or `DEFAULT`.

To inspect transitive dependencies as well:

```java
var allDependencies = billing.getAllDependencies(modules);
```

Start with direct dependencies when comparing against the allowlist. Transitive dependencies help understand blast radius, but they do not automatically grant the source module permission to call an intermediate module's API.

## 9. Distinguishing Allowed Permissions from Existing Dependencies

This is one of the most important points when reviewing the module model:

| Concept | API | Question |
| --- | --- | --- |
| Allowed dependency | `getAllowedDependencies(modules)` | Where is the module allowed to depend? |
| Actual direct dependency | `getDirectDependencies(modules)` | What does the current code directly depend on? |
| Actual transitive dependency | `getAllDependencies(modules)` | Which modules can the code reach through intermediate dependencies? |
| Public API | `getNamedInterfaces()` and `isExposed(type)` | Which types is the module exposing? |
| Internal types | `getInternalTypes()` | Which types remain in the internal area? |

A broad allowlist may be valid yet fail to reflect actual needs. For example, `billing` is allowed to use `orders :: **`, while the code only uses `orders :: spi`. This is an opportunity to narrow permissions so the module contract is clearer.

Conversely, if actual code depends on `customer` while the allowlist does not permit it, the model records the actual dependency and verification may report a violation. Do not fix it by immediately adding the module to the allowlist; first verify whether that dependency aligns with the design.

## 10. Comparing Module Detection with Annotations

Annotations can only affect the module model if the package containing metadata is included in discovery. The module detection strategy determines which packages are treated as module base packages.

For example, the default strategy recognizes direct sub-packages of the application package. If `explicitly-annotated` is used, modules must be marked with `@ApplicationModule` or jMolecules `@Module` according to the strategy's rules.

You can check the set of discovered modules:

```java
Set<String> moduleIdentifiers = modules.stream()
        .map(module -> module.getIdentifier().toString())
        .collect(Collectors.toSet());

assertThat(moduleIdentifiers).containsExactlyInAnyOrder(
        "orders",
        "inventory",
        "billing"
);
```

If a module is missing, check:

- Is the package located under a scanned root package?
- Does the detection strategy require an annotation that has not been added to the package?
- Is `@ApplicationModule` placed on the root package or an appropriately located type?
- Is there a custom strategy or source factory changing the module arrangement?
- Does the actual identifier differ from the default package name?

`ApplicationModules.getRootPackages()` also shows the root packages being used to build the module arrangement:

```java
modules.getRootPackages().forEach(System.out::println);
```

## 11. Comparing Nested Modules and Package Ownership

If the application has nested application modules, a parent package may contain separately discovered child modules. Do not assume by default that every sub-package is an internal package of the parent module.

You can query which module owns a package:

```java
ApplicationModule owner = modules.getModuleForPackage(
        "com.acme.shop.orders.internal"
).orElseThrow();
```

If that package is recognized as a nested module, `owner` may be the child module instead of the `orders` module. You can inspect parent/child relationships:

```java
boolean hasParent = modules.hasParent(owner);

var nestedModules = modules.getNestedModules(orders);
```

This is useful when the module model differs from the package structure the reviewer expects. Confirm package ownership before evaluating Named Interfaces or internal access.

## 12. Using `verify()` to Check Architectural Consistency of the Model

After comparing metadata, run verification:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleModel() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules of the module model, including dependency cycles, internal package access, and dependencies outside the allowlist when a module declares restrictions. It does not on its own know which set of modules matches the team's business expectations. Therefore, combine `verify()` with assertions on module identifiers, base packages, Named Interfaces, and key metadata.

If you want to obtain violations instead of having the method throw an exception immediately, you can use:

```java
var violations = modules.detectViolations();

if (violations.hasViolations()) {
    System.out.println(violations);
}
```

`detectViolations()` executes verification and returns `Violations`. Use this when you want to collect diagnostics; tests should still fail when unresolved violations remain.

## 13. Building a Meaningful Metadata Verification Test

A good test does not need to assert every implementation detail. Choose the metadata that defines the module's contract:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleMetadataTests {

    @Test
    void comparesDeclaredMetadataWithTheActualModel() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
                .orElseThrow();

        assertThat(orders.getBasePackage().getName())
                .isEqualTo("com.acme.shop.orders");
        assertThat(orders.getIdentifier().toString())
                .isEqualTo("orders");
        assertThat(orders.getDisplayName())
                .isEqualTo("Order Management");
        assertThat(orders.isOpen()).isFalse();
        assertThat(orders.isExposed(OrderLookup.class)).isTrue();
        assertThat(orders.isExposed(OrderRepository.class)).isFalse();

        Set<String> namedInterfaces = orders.getNamedInterfaces().stream()
                .filter(namedInterface -> namedInterface.isNamed())
                .map(namedInterface -> namedInterface.getName())
                .collect(Collectors.toSet());

        assertThat(namedInterfaces).contains("spi");

        modules.verify();
    }
}
```

This test protects key architectural decisions:

- Does the module have the expected base package and identifier?
- Is the display name loaded properly?
- Is the module closed?
- Is the `OrderLookup` contract exposed?
- Does the repository remain internal?
- Does the `spi` Named Interface appear in the model?
- Do all dependencies satisfy architectural rules?

If a package is renamed or a module identifier changes intentionally, update the assertions alongside the architectural change. Assertions make contract changes visible to reviewers rather than letting the model shift silently.

## 14. Signs That Annotations and the Model Are Out of Sync

| Sign | Possible Cause | How to Investigate |
| --- | --- | --- |
| `getModuleByName()` does not find the module | Module was not discovered or identifier differs from expected | Check root packages, detection strategy, and `getIdentifier()` of the modules |
| Identifier differs from package name | Explicit `id` or fully-qualified module names | Read `getIdentifier()`; do not infer from package name |
| Display name differs from expected | Metadata was not placed on the package/type read by the module model, or display value was derived from identifier | Check `package-info.java`, metadata types in the root package, and `getIdentifier()` |
| Module is unexpectedly treated as `OPEN` | `type = OPEN` in annotation or other metadata | Check `isOpen()` and source annotations |
| Named Interface does not appear | Package/type annotation in the wrong place, package outside module, or altered by custom discovery | Check `getNamedInterfaces()` and `isExposed(type)` |
| Allowed dependency is missing a target | Wrong identifier in annotation or target module/interface not yet discovered | Inspect `getAllowedDependencies(modules)` and the target's module model |
| Allowed dependency exists but actual dependency does not use it | Allowlist is broader than current need | Compare allowed dependencies with direct dependencies and consider narrowing |
| Actual dependency is absent from allowlist | Code has an unauthorized reference or metadata is outdated | Inspect source/target types, dependency type, and decide whether it should be allowed |
| `verify()` passes but an expected module is missing | Module was excluded by the detection strategy | Assert the expected set of identifiers instead of only calling `verify()` |
| Package is assigned to a different module than expected | Nested module or another root package governs ownership | Use `getModuleForPackage()` and inspect nested modules |

## 15. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| Annotations are the module model | Annotations are input metadata; `ApplicationModules` builds the model from discovery, metadata, and code |
| `id` and `displayName` are interchangeable | `id` is the logical identifier; display name is solely for display |
| Putting `@ApplicationModule` anywhere creates a module there | The package must be recognized by the detection strategy; the annotation must sit on the right module root/metadata type |
| `allowedDependencies` represents actual dependencies | It is the list of permitted dependencies; actual edges are read via `getDirectDependencies()` |
| Having a Named Interface means every type in the module is exposed | Only types belonging to exposed interfaces form the API; internal types can remain hidden |
| `getAllowedDependencies()` only returns raw annotation values | The API returns dependencies resolved to target modules/interfaces and may include shared modules |
| Passing `verify()` proves the module list matches design intent | Assertions on expected modules and metadata are needed to catch omitted modules |
| `OPEN` is equivalent to a broad Named Interface | `OPEN` relaxes the module's internal boundary; a Named Interface selectively exposes part of the API |

## 16. Takeaways

`@ApplicationModule` declares metadata such as `id`, `displayName`, `allowedDependencies`, and `type`. `ApplicationModules.of(…)` interprets package structure, detection strategy, metadata, and code to construct the module model. Therefore, when reviewing annotations, inspect the result via `ApplicationModule` instead of checking source declarations alone.

Use `getIdentifier()`, `getDisplayName()`, `getBasePackage()`, and `isOpen()` to compare module identity and type. Use `getNamedInterfaces()`, `isExposed()`, and `getInternalTypes()` to confirm API boundaries. Use `getAllowedDependencies(modules)` to read granted permissions, then compare against `getDirectDependencies(modules)` and `getAllDependencies(modules)` to understand what the code actually depends on.

Finally, combine assertions on module identifiers and metadata with `ApplicationModules.verify()`. The actual model is the basis for evaluating module arrangement; annotations only express the initial configuration intent.

## References

- [Spring Modulith 2.2 — Fundamentals: Application Modules and Explicit Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `@ApplicationModule` annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModule.AllowedDependencies`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.AllowedDependencies.html)
- [Spring Modulith API — `ApplicationModuleDependency`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [Spring Modulith API — `NamedInterfaces` and `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html)
