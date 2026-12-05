# `@PackageInfo` When Representing Metadata

In Spring Modulith, a package's metadata can be declared using `package-info.java`. This works well in Java, but Kotlin has no equivalent mechanism. When you need to describe a package in Kotlin, you can create a class directly inside that package and mark the class with `@PackageInfo`.

`@PackageInfo` tells Spring Modulith that the marked class represents the metadata of the package containing it. Annotations on this class are also considered when Spring Modulith looks up package annotations. As a result, you can declare `@NamedInterface`, `@ApplicationModule`, and related metadata on a regular class.

After this lesson, you will be able to:

- Explain the role of `@PackageInfo` and the relationship between a metadata class and its containing package.
- Use `@PackageInfo` together with `@NamedInterface` to declare a named interface in Kotlin.
- Use a metadata class to declare module configuration when `package-info.java` cannot or should not be used.
- Recognize cases where `@PackageInfo` is unnecessary as well as common configuration mistakes.

## 1. Why is `@PackageInfo` needed?

Spring Modulith needs to know which packages are APIs permitted for use by other modules, which packages are internal implementation details, and which named interfaces a module is allowed to depend on. This information is typically declared using package-level annotations.

In Java, `package-info.java` is the natural place for package annotations:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

The annotation at the top of the file applies to the `com.acme.shop.order.spi` package. Spring Modulith can read that metadata when building the module model.

Kotlin does not support `package-info.java`. If you simply place `@NamedInterface` on a regular Kotlin class, that class is merely a marked type. Spring Modulith needs a signal indicating that this class represents metadata for the entire package. `@PackageInfo` provides that signal.

```kotlin
package com.acme.shop.order.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
```

The `ModuleMetadata` class resides in the `com.acme.shop.order.spi` package. `@PackageInfo` marks the class as the metadata representative of the package; `@NamedInterface("spi")` supplies the metadata content, namely the name of the named interface. Other types in the same package, such as `OrderPricingPort`, belong to the `spi` named interface according to Spring Modulith's package rules.

Key point to remember: **`@PackageInfo` does not create a named interface on its own, nor does it automatically open package access.** It identifies which class is used as the metadata declaration site. Annotations such as `@NamedInterface` determine under what name the package is exposed.

## 2. How does `@PackageInfo` work?

`org.springframework.modulith.PackageInfo` is an annotation with the following characteristics:

| Characteristic | Meaning |
|---|---|
| `@Target(TYPE)` | Placed on a type, usually a metadata class. |
| `@Retention(RUNTIME)` | The annotation remains available at runtime so Spring Modulith can inspect it. |
| Available since Spring Modulith 1.2 | The project needs a Spring Modulith version that supports this annotation. |
| Role | Marks a type as an alternative to `package-info.java`; annotations on the type are also considered when resolving package metadata. |

The metadata class must belong to the exact package being described. For example, a class in `com.acme.shop.order.spi` represents the metadata of the `com.acme.shop.order.spi` package; placing it in `com.acme.shop.order` attaches the metadata to a different package.

A metadata class typically contains no business logic. It simply gathers architectural declarations related to the package. Giving it a clear name such as `ModuleMetadata` or `PackageMetadata` helps readers recognize the purpose of the class.

## 3. Declaring a named interface in Kotlin

Suppose the `order` module has an SPI contract so other modules can provide or use order pricing functionality. We want to expose that contract while keeping the internal implementation inside the module.

```text
com.acme.shop
├── ShopApplication.kt
├── order
│   ├── OrderManagement.kt
│   ├── spi
│   │   ├── ModuleMetadata.kt
│   │   └── OrderPricingPort.kt
│   └── internal
│       └── DefaultOrderPricingService.kt
└── inventory
    └── InventoryService.kt
```

`OrderPricingPort.kt` declares the contract to expose:

```kotlin
package com.acme.shop.order.spi

interface OrderPricingPort {
    fun calculateTotal(orderId: String): Long
}
```

`ModuleMetadata.kt` declares the named interface for that package:

```kotlin
package com.acme.shop.order.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
```

When analyzing the application structure, Spring Modulith recognizes `com.acme.shop.order.spi` as a named interface named `spi`. Therefore, other modules can reference types in this package according to Spring Modulith's dependency rules.

Meanwhile, `com.acme.shop.order.internal` remains an internal package under the standard module structure. Making a type `public` in the language does not mean that type is exposed as a module API. Spring Modulith's architectural rules determine whether other modules are allowed to depend on that package.

### Comparing the two declaration styles

| Language/organization style | Metadata location | How to mark |
|---|---|---|
| Java | `package-info.java` in the target package | Place `@NamedInterface("spi")` directly on the package. |
| Kotlin | A class such as `ModuleMetadata` in the target package | Place both `@PackageInfo` and `@NamedInterface("spi")` on the class. |

Both styles express the same architectural intent. If a Java package already has an appropriate `package-info.java`, there is no need to create an extra metadata class just to use `@PackageInfo`.

## 4. Using a metadata class for module configuration

`@PackageInfo` can also be combined with `@ApplicationModule` when metadata needs to be declared at a module's root package. For example, the `inventory` module is only allowed to depend on the `spi` named interface of the `order` module:

```kotlin
package com.acme.shop.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(allowedDependencies = ["order :: spi"])
class ModuleMetadata
```

The string `order :: spi` consists of the module name `order`, the `::` separator, and the named interface name `spi`. This declaration restricts `inventory`'s allowed dependencies to the exposed interface surface of `order`.

If the `inventory` module uses Java, the equivalent metadata can be placed in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: spi"
)
package com.acme.shop.inventory;
```

Do not think of `@PackageInfo` as an annotation that replaces `@ApplicationModule` or `@NamedInterface`. Each annotation has its own responsibility: `@PackageInfo` identifies the metadata-representing class; `@ApplicationModule` configures the module; `@NamedInterface` exposes a package under the specified interface name.

## 5. When should you use it?

Use `@PackageInfo` when you need to declare package-associated metadata and the project cannot use `package-info.java`, especially in Kotlin codebases. It is also useful when a team wants to keep architectural metadata right alongside the package's types in an easy-to-find class.

There is no need to add `@PackageInfo` if a Java package is already described directly via `package-info.java`. Nor do you need to create a metadata class for every package. Only create one in packages that need metadata declared, such as a named interface package or a root package with `@ApplicationModule` configuration.

When designing a metadata class, follow these principles:

- Place the class inside the exact package it describes.
- Use a dedicated class with a clear name and no business logic.
- Place `@PackageInfo` together with the package-describing annotations on that class.
- Keep the named interface name consistent with the value used in `allowedDependencies`.
- Verify that the version of `spring-modulith-core` used by your project provides `PackageInfo`.

## 6. Common mistakes and how to fix them

| Symptom | Possible cause | How to fix |
|---|---|---|
| Named interface does not appear as expected | Metadata class is missing `@PackageInfo` or placed in the wrong package. | Add `@PackageInfo` and move the class into the exact package being described. |
| Other modules are not allowed to reference types in SPI | Package is not marked with `@NamedInterface`, or the consuming module has not declared the matching dependency. | Check `@NamedInterface("spi")` and `allowedDependencies = ["order :: spi"]`. |
| Assuming adding `@PackageInfo` is enough to expose an API | `@PackageInfo` only marks where metadata lives; it does not define a named interface. | Add the architecturally meaningful annotation, such as `@NamedInterface("spi")`. |
| Metadata does not affect the expected package | The metadata class is in a different package than the one being configured. | Check the `package` line at the top of the file and the source directory structure. |
| `PackageInfo` not found at compile time | The Spring Modulith version in use does not include this annotation, or the required dependency is missing. | Use Spring Modulith 1.2 or later and check the `spring-modulith-core` dependency. |

## 7. Verifying the module structure

After declaring metadata, verify the module model with `ApplicationModules`. The architecture test below asks Spring Modulith to analyze the application and validate the dependency rules:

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

If using Kotlin, you can write the equivalent call:

```kotlin
import org.junit.jupiter.api.Test
import org.springframework.modulith.core.ApplicationModules

class ModularityTests {

    @Test
    fun verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication::class.java).verify()
    }
}
```

When the test fails, read the message to identify the violating package or dependency. If `inventory` needs to use `OrderPricingPort`, check that the type actually resides in `com.acme.shop.order.spi`, that the package has `@PackageInfo` and `@NamedInterface("spi")`, and that `inventory`'s dependency configuration references `order :: spi` properly.

## 8. Key takeaways

`@PackageInfo` serves as a bridge so Spring Modulith can read package metadata from a class. It is especially useful in Kotlin, where `package-info.java` does not exist. Place the metadata class inside the package being described and combine `@PackageInfo` with an annotation carrying specific semantics such as `@NamedInterface` or `@ApplicationModule`. Then use `ApplicationModules.verify()` to check whether the boundaries and dependency rules match the design.

## References

- [Spring Modulith – Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API – `PackageInfo`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
