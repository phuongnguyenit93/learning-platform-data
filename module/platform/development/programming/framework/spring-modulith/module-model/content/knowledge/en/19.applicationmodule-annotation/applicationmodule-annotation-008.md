# Placing Metadata on Types for Special Cases

Spring Modulith typically reads application module metadata from `package-info.java`. This approach is natural in Java, but some languages such as Kotlin do not support an equivalent package-info file. Spring Modulith provides `@PackageInfo` to mark a type as the carrier of package metadata. Annotations such as `@ApplicationModule` or `@NamedInterface` can be placed on that type to describe the package to which the type belongs.

It is important to distinguish metadata for the entire package from metadata attached directly to a single type. For example, `@PackageInfo` combined with `@NamedInterface("spi")` exposes the SPI package; whereas `@NamedInterface("spi")` placed directly on an interface only assigns that type to the named interface. This lesson explains how to choose the right form, where to place metadata, and how to confirm that Spring Modulith has recognized it.

## Objectives

After this lesson, you will be able to:

- Explain the role of `package-info.java` in module metadata.
- Use `@PackageInfo` to replace package-info with a type.
- Place `@ApplicationModule` on a metadata type in the module's root package.
- Use `@PackageInfo` together with `@NamedInterface` to expose an entire sub-package.
- Distinguish package-level named interfaces from a named interface assigned directly to a single type.
- Choose appropriate metadata placement for the module root, SPI packages, and events packages.
- Understand the `id`, `displayName`, `allowedDependencies`, and `type` attributes of `@ApplicationModule`.
- Inspect the module model to confirm metadata is detected accurately.
- Avoid mistakes caused by placing metadata in the wrong package or placing metadata types in the wrong source set.

## Why Is Metadata on a Type Needed?

In Java, `package-info.java` allows declaring annotations on a package. For example:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory"
)
package com.acme.inventory;
```

This file does not declare a business class. It provides information attached to the `com.acme.inventory` package.

Kotlin has no equivalent `package-info.java` mechanism. Certain source organization setups, code generators, or other JVM languages may also be unable to generate package-info in the way Java expects. Without an alternative, teams would have difficulty declaring package metadata such as module type, dependency policy, or named interfaces.

`@PackageInfo` solves that case. It is an annotation that marks a type as an alternative to Java `package-info.java`. When Spring Modulith looks up annotations on a package, types marked with `@PackageInfo` are also examined.

```kotlin
package com.acme.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(
    id = "inventory",
    displayName = "Inventory"
)
class ModuleMetadata
```

`ModuleMetadata` resides in package `com.acme.inventory`. Because it has `@PackageInfo`, Spring Modulith can treat the annotations on that type as metadata for the package.

If a Java project uses a code generator that cannot produce `package-info.java`, the same approach can be applied using a type:

```java
package com.acme.inventory;

import org.springframework.modulith.ApplicationModule;
import org.springframework.modulith.PackageInfo;

@PackageInfo
@ApplicationModule(id = "inventory")
class InventoryModuleMetadata {}
```

## How Does `@PackageInfo` Work?

`PackageInfo` belongs to the `org.springframework.modulith` package and has the following characteristics:

| Characteristic | Value |
|---|---|
| Target | `TYPE` |
| Retention | `RUNTIME` |
| Available since | Spring Modulith 1.2 |
| Role | Marks a type as an alternative to `package-info.java` |

Because the target is `TYPE`, do not place `@PackageInfo` directly on a package declaration in Java. Place it on a class or metadata type located inside the package to be described.

```kotlin
package com.acme.orders

import org.springframework.modulith.PackageInfo

@PackageInfo
class ModuleMetadata
```

A metadata type is usually an empty class containing no business logic and needing no Spring bean registration. Do not add `@Component` just for Spring Modulith to see it; metadata detection relies on annotations and classes present in the module model, without requiring the class to be registered as a bean.

`@PackageInfo` also does not automatically create an application module, expose an API, or change dependencies. It simply helps Spring Modulith discover other annotations on the type as if they were declared on the package.

## Distinguishing Three Ways of Placing Annotations

An annotation may have target `PACKAGE`, `TYPE`, or both. How it is placed and what it means depend on the specific annotation.

| Placement | Meaning |
|---|---|
| Annotation in `package-info.java` | Metadata applies to the package via Java's standard mechanism |
| Annotation on a type with `@PackageInfo` | The type serves as a metadata source replacing package-info |
| Annotation directly on a type, without `@PackageInfo` | The annotation may apply only to that type, depending on the API and how Spring Modulith interprets it |

For example, `@NamedInterface` can be placed on a package to expose the entire package, or placed directly on a type to assign that type to a named interface. For `@ApplicationModule`, Spring Modulith documentation also supports declaring it directly on a type located in the module's root package, such as to describe `allowedDependencies`. When you want to clearly express that a type acts as a source of package metadata, use `@PackageInfo` together with the corresponding annotation.

Do not assume that every annotation placed on a class automatically becomes package metadata. Always verify the target and lookup rules of the annotation you are using.

## Placing `@ApplicationModule` on a Metadata Type

`@ApplicationModule` customizes information about an application module. The annotation can be used on a package or a type. Common attributes include:

| Attribute | Meaning |
|---|---|
| `id` | Logical identifier of the module |
| `displayName` | Human-readable name used in documentation and display |
| `allowedDependencies` | List of modules or named interfaces the module is allowed to depend on |
| `type` | Module type, typically `CLOSED` or `OPEN` |

In Java, you can declare it on `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management",
    allowedDependencies = { "orders", "catalog :: products" },
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.inventory;
```

In Kotlin, place the metadata type in the exact root package:

```kotlin
package com.acme.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management",
    allowedDependencies = ["orders", "catalog :: products"],
    type = ApplicationModule.Type.CLOSED
)
class ModuleMetadata
```

Kotlin uses array literals in square brackets for annotation array attributes. In Java, the `allowedDependencies` attribute uses Java array syntax.

### Notable Attribute Semantics

`id` is the logical name used in dependency declarations. For example, consumers reference `inventory`, not `Inventory Management`. Identifiers must not contain the `::` delimiter reserved for named interfaces.

`displayName` is a label for human readers. It can contain spaces or natural language and does not change the module identifier.

`allowedDependencies` restricts allowed dependencies when the module declares this policy. For example, `orders` allows using the root API of that module; `catalog :: products` allows using the `products` named interface. An empty array means no dependencies on other modules are allowed. To leave no explicit restriction, keep the attribute at its default value.

`type` defaults to `CLOSED`. With an `OPEN` module, Spring Modulith relaxes internal access checks to support legacy codebase migration. Do not use `OPEN` as a substitute for intentional API exposure.

## Kotlin Case Declaring Only `allowedDependencies`

Spring Modulith documentation illustrates placing `@ApplicationModule` directly on a single type in the root package to declare a dependency policy:

```kotlin
package com.acme.inventory

import org.springframework.modulith.ApplicationModule

@ApplicationModule(allowedDependencies = ["orders"])
class ModuleMetadata
```

This is a supported way to provide module metadata in the root package. When you want to clearly use the type as a package metadata source for multiple annotations, you can also annotate it with `@PackageInfo`:

```kotlin
package com.acme.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(allowedDependencies = ["orders"])
class ModuleMetadata
```

Crucially, the type must reside in the root package of the `inventory` module. If you place the class in `com.acme.inventory.internal`, the annotation binds to that type and sub-package, not the root package `com.acme.inventory`.

## Using `@PackageInfo` to Expose a Named Interface for an Entire Package

Suppose the `orders` module wants to expose the `com.acme.orders.spi` package as an SPI. In Java, the usual approach is to create `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.orders.spi;
```

In Kotlin, create a metadata type directly in the `com.acme.orders.spi` package:

```kotlin
package com.acme.orders.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class SpiPackageMetadata
```

Both approaches express the same intent: exposing the `spi` package as a named interface named `spi` of the `orders` module.

Other types in the package can belong to that interface:

```kotlin
package com.acme.orders.spi

data class OrderLookupRequest(val orderId: String)

data class OrderSummary(val orderId: String, val status: String)

interface OrderLookup {
    fun find(request: OrderLookupRequest): OrderSummary?
}
```

A consumer can restrict its dependencies to the named interface:

```kotlin
package com.acme.reporting

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(allowedDependencies = ["orders :: spi"])
class ModuleMetadata
```

As a result, `reporting` is allowed to use types belonging to `orders.spi` under the published contract. It is not automatically permitted to use every type in the root package or internal packages of `orders`.

## Assigning a Named Interface Directly to a Type

`@NamedInterface` also has target `TYPE`. When placed directly on a type, the annotation assigns that type to the named interface; it does not mean exposing the entire package containing the type.

Example:

```kotlin
package com.acme.orders.spi

import org.springframework.modulith.NamedInterface

@NamedInterface("spi")
interface OrderLookup
```

In this approach, `OrderLookup` is assigned to the `spi` named interface. Other classes in the same package do not automatically belong to the interface merely by sitting next to it. If a contract consists of an interface, request, and response types, you must assign the related types to the same named interface or use `@PackageInfo` to expose the entire package.

You can assign a type to multiple named interfaces by providing multiple names when the type genuinely belongs to multiple contracts:

```kotlin
@NamedInterface("spi")
interface OrderLookup
```

In Java, declaring multiple names can be written as follows:

```java
@NamedInterface({ "spi", "query-api" })
public interface OrderLookup {}
```

Only do this when the two APIs have distinct business reasons. Assigning multiple names arbitrarily obscures contract boundaries and consumer dependency policies.

## Placing the Metadata Type in the Right Package

A metadata type describes the package to which it belongs. Therefore, package placement is an essential condition:

```text
com.acme
├── Application.kt
├── orders
│   ├── ModuleMetadata.kt          # @PackageInfo + @ApplicationModule
│   ├── OrderManagement.kt
│   └── spi
│       ├── SpiPackageMetadata.kt  # @PackageInfo + @NamedInterface
│       └── OrderLookup.kt
└── reporting
    ├── ModuleMetadata.kt          # @PackageInfo + @ApplicationModule
    └── ReportService.kt
```

`orders.ModuleMetadata` describes the `orders` module. `orders.spi.SpiPackageMetadata` describes the `orders.spi` package. Do not place both metadata types in `com.acme.orders` and expect the `@NamedInterface` annotation to apply to `com.acme.orders.spi`.

Using the same class name `ModuleMetadata` across multiple packages causes no conflict because their fully qualified names differ. Still, you can choose purpose-descriptive names such as `OrdersModuleMetadata` and `SpiPackageMetadata` to make code easier to search.

## When to Use `package-info.java` vs. Type Metadata?

| Situation | Appropriate Approach |
|---|---|
| Module written in Java with package-info support | Use `package-info.java` |
| Module written in Kotlin | Use a metadata type with `@PackageInfo` when package-level lookup is needed |
| Only want to assign a specific interface/class to a named interface | Place `@NamedInterface` directly on the type |
| Want to expose an entire SPI or events package | Use `@PackageInfo` + `@NamedInterface` on a metadata type in that package |
| Want to declare module dependencies on a type in the root package | Place `@ApplicationModule` on the type as supported by Spring Modulith; use `@PackageInfo` when the type acts as package metadata |
| Want to declare a nested module | Place `@ApplicationModule` on the package or metadata type belonging to that nested package |

`package-info.java` remains the clear and familiar choice in Java. `@PackageInfo` is an alternative mechanism when the language or tooling does not support package-info; there is no need to create metadata types in Java solely to avoid a working package-info file.

## Does a Metadata Type Need to Be a Spring Bean?

No. `@PackageInfo` is a runtime annotation so Spring Modulith can recognize the type when analyzing packages. `ModuleMetadata` does not need `@Component`, `@Service`, or `@Configuration` for the metadata to take effect.

Avoid putting business logic into metadata types. If a class acts as both package metadata and a holder of service methods, readers struggle to separate architectural configuration from application behavior. Keep metadata classes simple and stable.

Recommended example:

```kotlin
package com.acme.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(id = "inventory")
class InventoryModuleMetadata
```

Unnecessary:

```kotlin
@Component
@PackageInfo
@ApplicationModule(id = "inventory")
class InventoryModuleMetadata {
    fun reserveStock() {
        // Business logic does not belong in metadata.
    }
}
```

Place business logic in beans belonging to the module and let metadata types solely describe structure.

## Source Sets and Classpath

Spring Modulith analyzes classes present on the classpath when building `ApplicationModules`. The metadata type must be compiled and present in the source set being analyzed.

| Where to Place Metadata Type | When Appropriate |
|---|---|
| `src/main/kotlin` or `src/main/java` | Metadata is needed at production runtime, runtime verification, or documentation generated from the main artifact |
| `src/test/kotlin` or `src/test/java` | Metadata only serves model tests or documentation tests on the test classpath |

If runtime verification requires a custom module arrangement or named interface, the metadata must exist in the production artifact. Placing metadata solely in the test source set can cause model tests to see a different structure than the running application.

For modules that only use metadata in tests, you can place the type in the test source set if the application class and test classpath genuinely include that package. Keep the same module detection setup across related tests so results do not contradict each other.

## Verifying That Metadata Is Recognized

After creating the metadata type, build the module model from the application class:

```kotlin
import org.springframework.modulith.core.ApplicationModules

val modules = ApplicationModules.of(Application::class.java)
modules.forEach { println(it) }
```

The output displays the logical name, base package, and recognized Spring beans. Check whether the module has the expected `id`, `displayName`, and base package.

To verify dependencies:

```kotlin
import org.junit.jupiter.api.Test
import org.springframework.modulith.core.ApplicationModules

class ModularityTests {

    @Test
    fun verifiesModuleStructure() {
        ApplicationModules.of(Application::class.java).verify()
    }
}
```

For a named interface, verify the dependency is declared with the exact name:

```kotlin
@PackageInfo
@ApplicationModule(allowedDependencies = ["orders :: spi"])
class ReportingModuleMetadata
```

If the consumer is still reported for accessing an internal package, check these points in order:

1. Is the metadata type located in the exact package you intend to describe?
2. Does the type have `@PackageInfo` when the goal is to replace package-info?
3. Does `@NamedInterface` have the exact name and sit on the metadata type of the package to expose?
4. Does the type imported by the consumer actually reside in that named interface package?
5. Does the consumer declare `allowedDependencies` with the right module identifier and named interface?
6. Is the metadata type on the classpath of the test/runtime being executed?

If the module model is correct but Spring fails to inject a bean, that is a runtime wiring issue. `@PackageInfo` does not register beans and does not replace component scanning.

## Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Placing `@PackageInfo` on a package declaration | The annotation only has target `TYPE` | Place it on a class/metadata type inside the package |
| Forgetting `@PackageInfo` on a metadata type | The type is not treated as a package-info replacement | Add `@PackageInfo` when package-level lookup is needed |
| Placing the metadata type in the wrong sub-package | The annotation describes the package containing that type | Move the type to the right root package or named interface package |
| Placing `@NamedInterface` directly on a class and assuming the whole package is exposed | A type-level annotation only assigns the marked type | Use `@PackageInfo` + `@NamedInterface` to expose the package |
| Using `@ApplicationModule` on an unintended sub-package | The package may become a nested application module | Check base packages and place the annotation in the right location |
| Using `@PackageInfo` as an API exposure annotation | `@PackageInfo` only marks a metadata source | Combine it with `@NamedInterface` when exposing a package |
| Placing a metadata type in the test source set when runtime metadata is needed | Production classpath does not contain the type | Move the metadata into the main source set |
| Adding `@Component` to a metadata type | Confusing package metadata with a Spring bean | Keep the metadata type standalone without unnecessary stereotypes |
| Using display name as a dependency identifier | `displayName` is only for human readers | Use `id` or the logical module name in `allowedDependencies` |
| Assuming `@PackageInfo` creates a new module | The annotation does not auto-detect modules | Use `@ApplicationModule` and the appropriate detection strategy |

## Workflow for Applying Type Metadata

When you need to place metadata on a type, follow this order:

1. Identify the package to describe: module root or sub-package.
2. If Java supports `package-info.java`, decide whether to continue using that mechanism.
3. If using type metadata, create a dedicated type in the exact package.
4. Annotate the type with `@PackageInfo` when replacing package-info in package annotation lookup.
5. Place `@ApplicationModule` or `@NamedInterface` accordingly on the metadata type.
6. If assigning only a single type to a named interface, you may place `@NamedInterface` directly on that type.
7. Ensure the metadata type resides in the source set matching where the module model is analyzed.
8. Print `ApplicationModules` to inspect discovered modules and APIs.
9. Run `verify()` to confirm dependencies and module boundaries.
10. Keep the metadata type small, clear, and free of business logic.

## Self-Assessment Exercise

A Kotlin application has an `orders` module and an `orders.spi` sub-package. The team wants to:

- Set `id = "orders"` and `displayName = "Order Management"` on the module root.
- Allow the `orders` module to depend only on `customers`.
- Expose the entire `orders.spi` package as the `spi` named interface.
- Allow the `reporting` module to depend specifically on `orders :: spi`.

Create metadata types for the `orders` module and the `orders.spi` package, and configure `reporting`'s dependency using its own metadata type. Explain why the three types must reside in their three respective packages.

One possible implementation:

Metadata in `com.acme.orders`:

```kotlin
package com.acme.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = ["customers"]
)
class OrdersModuleMetadata
```

Metadata in `com.acme.orders.spi`:

```kotlin
package com.acme.orders.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class OrdersSpiMetadata
```

Metadata in `com.acme.reporting`:

```kotlin
package com.acme.reporting

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(allowedDependencies = ["orders :: spi"])
class ReportingModuleMetadata
```

The three types sit in three different packages because each type describes metadata for the package that contains it. After creating them, print the module model and run `ApplicationModules.of(Application::class.java).verify()` to check the result.

## Conclusion

`@PackageInfo` allows a type to replace `package-info.java` when Spring Modulith looks up package annotations. It is an essential option for Kotlin and cases where package-info cannot be used. Place the metadata type in the exact package to be described, combine `@ApplicationModule` or `@NamedInterface` according to your goal, and distinguish package-level metadata from annotations attached directly to a single type. Inspect the module model after making changes to ensure metadata is properly recognized in the required source set and classpath.

## References

- [Spring Modulith Reference — Fundamentals: Open Modules, Explicit Dependencies and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `PackageInfo`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith 1.2 M3 — Support for Package Info Types](https://spring.io/blog/2024/03/22/spring-modulith-1-2-m3-released/)
