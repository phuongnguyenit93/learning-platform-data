# Representing metadata when a language lacks package-info.java

This lesson belongs to the **Explicit detection** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith uses metadata attached to packages to describe application modules, named interfaces, and dependency rules. In Java, package-level metadata is typically declared using a `package-info.java` file. However, some JVM languages such as Kotlin do not support that file declaration mechanism.

Spring Modulith provides the **`@PackageInfo`** annotation to designate a Java/Kotlin type as a metadata carrier in place of `package-info.java`. This type is placed directly inside the package to be described and annotated with `@PackageInfo`, then combined with the corresponding annotation such as `@ApplicationModule` or `@NamedInterface`.

## 1. The problem when a language lacks package-info.java

In Java, you can declare module metadata at the package level:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package example.inventory;
~~~

This file is typically saved at `src/main/java/example/inventory/package-info.java`. The annotation describes the `example.inventory` package, not an individual business class.

Kotlin has no mechanism equivalent to Java's `package-info.java`. If you relied solely on Java's package annotation declaration style, the team would have no suitable place to put metadata for modules or named interfaces.

The issue is not that Spring Modulith lacks Kotlin support. The framework provides an alternative representation: place a metadata type in the package and annotate that type with `@PackageInfo`.

## 2. What is @PackageInfo?

`@PackageInfo` is a Spring Modulith annotation used to mark a type as a **substitute representative for package-info.java**. When looking up package annotations, Spring Modulith also inspects types annotated with `@PackageInfo`.

A metadata carrier typically looks like this:

~~~kotlin
package example.inventory

import org.springframework.modulith.PackageInfo

@PackageInfo
class ModuleMetadata
~~~

In this example:

- `ModuleMetadata` is a type residing in the `example.inventory` package.
- `@PackageInfo` tells Spring Modulith that this type carries metadata for its containing package.
- Module-describing annotations can be placed alongside it on that type.

`ModuleMetadata` is an intuitive class name by convention; the team can choose another name. What matters is that the type resides in the exact package to be described and is annotated with `@PackageInfo`.

The `@PackageInfo` annotation has runtime retention and was introduced in Spring Modulith 1.2. Therefore, if the project uses an older version, check your dependency version before applying this pattern.

## 3. Representing application module metadata

Suppose the inventory module needs to declare its allowed dependencies. In Java, the metadata can be placed in `package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package example.inventory;
~~~

In Kotlin, place a metadata type right in the module's root package:

~~~kotlin
package example.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(allowedDependencies = "order")
@PackageInfo
class ModuleMetadata
~~~

Both representations above describe the same package metadata. In Kotlin, `@PackageInfo` marks the `ModuleMetadata` type as the substitute for `package-info.java`, while `@ApplicationModule` supplies the application module's metadata.

As another example, a module can declare itself as OPEN:

~~~kotlin
package example.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(type = ApplicationModule.Type.OPEN)
@PackageInfo
class ModuleMetadata
~~~

The `@ApplicationModule` annotation carries the same architectural meaning as when placed on a package in Java. The difference lies in where the annotation is stored: Java uses a package declaration, whereas Kotlin uses a type in the package annotated with `@PackageInfo`.

## 4. Representing metadata for a named interface

A named interface describes a sub-package exposed by a module for other modules to use. If that package has no `package-info.java`, a metadata type can be placed directly inside the sub-package.

For example, suppose the order module wants to expose the `example.order.spi` package under the name `spi`.

Declaration in Java:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package example.order.spi;
~~~

Declaration in Kotlin:

~~~kotlin
package example.order.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
~~~

Here:

- The package being described is `example.order.spi`.
- `@PackageInfo` marks `ModuleMetadata` as the metadata carrier for that package.
- `@NamedInterface("spi")` names the public API segment `spi`.

The contract types reside in the same package, for example:

~~~kotlin
package example.order.spi

interface OrderEventPublisher {
    fun publishOrderPlaced(orderId: String)
}
~~~

Other modules can depend on the `spi` named interface using the syntax `order::spi`. Other internal packages of order remain subject to the module's encapsulation rules.

## 5. Declaring dependencies on a named interface

Once the provider has exposed a named interface, the consumer can declare a specific dependency in its own module metadata.

For example, suppose the inventory module needs to use the order module's SPI:

~~~kotlin
package example.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    allowedDependencies = "order :: spi"
)
@PackageInfo
class ModuleMetadata
~~~

The `order :: spi` syntax consists of:

- `order`: the name of the providing application module.
- `spi`: the name of the named interface exposed by the order module.
- `::`: the separator between the module name and the named interface name.

In the Kotlin configuration, Spring Modulith illustrates the syntax with spaces around `::`; what matters is that the module name and named interface name match the provider's metadata.

The consumer must place its metadata carrier in its own root package. The provider places the named interface's metadata carrier in the exposed sub-package. These two locations describe the two sides of the contract.

## 6. Distinguishing @PackageInfo from @ApplicationModule and @NamedInterface

Each annotation has a distinct role, even though they often appear together:

| Annotation | Role |
|---|---|
| `@PackageInfo` | Marks a type as the substitute for `package-info.java` when Spring Modulith looks up package metadata. |
| `@ApplicationModule` | Declares metadata or rules for an application module, such as module type and allowed dependencies. |
| `@NamedInterface` | Names a sub-package exposed by a module. |

You can visualize it as:

~~~text
example.inventory
└── ModuleMetadata
    ├── @PackageInfo
    └── @ApplicationModule(...)

example.order.spi
└── ModuleMetadata
    ├── @PackageInfo
    └── @NamedInterface("spi")
~~~

`@PackageInfo` does not automatically turn every package into an application module, nor does it automatically expose sub-packages. It merely indicates which type represents the package's metadata. The specific semantics come from the accompanying annotation.

Similarly, merely adding `@PackageInfo` to a class without attaching `@ApplicationModule` or `@NamedInterface` does not declare the corresponding module or named interface rules.

## 7. Relation to the explicit module detection strategy

By default, Spring Modulith detects modules from direct sub-packages of the package containing the `@SpringBootApplication` class. When you want to detect only explicitly annotated packages, you can configure the strategy:

~~~properties
spring.modulith.detection-strategy=explicitly-annotated
~~~

This strategy treats packages annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` as module base packages.

In Kotlin, the module's metadata carrier can provide that annotation:

~~~kotlin
package example.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule
@PackageInfo
class ModuleMetadata
~~~

When using the `explicitly-annotated` strategy, the inventory package is explicitly marked via `@ApplicationModule` on the metadata type representing the package.

It is important to distinguish the two mechanisms:

- **`@PackageInfo`** solves how to represent package metadata in languages without `package-info.java`.
- **`spring.modulith.detection-strategy=explicitly-annotated`** changes how Spring Modulith selects which packages are modules.

You can use a metadata carrier while keeping the default detection strategy. If you use `explicitly-annotated`, ensure every module you want detected has the appropriate `@ApplicationModule` or `@Module` declaration.

## 8. Organizing metadata carriers in a Kotlin project

An application can place metadata carriers per package:

~~~text
src/main/kotlin
└── example
    ├── Application.kt
    ├── inventory
    │   ├── ModuleMetadata.kt
    │   ├── StockAvailability.kt
    │   └── internal
    │       └── StockRepository.kt
    └── order
        ├── ModuleMetadata.kt
        ├── OrderManagement.kt
        └── spi
            ├── ModuleMetadata.kt
            └── OrderEventPublisher.kt
~~~

Each `ModuleMetadata.kt` resides in the package it describes:

- `example.inventory.ModuleMetadata` describes the root package of the inventory module.
- `example.order.ModuleMetadata` describes the root package of the order module.
- `example.order.spi.ModuleMetadata` describes the named interface in the `order.spi` package.

You can use the same class name `ModuleMetadata` across multiple packages because their fully qualified names differ. Consistent naming helps readers quickly recognize that these classes serve purely as architectural metadata.

Do not place metadata carriers in a shared package like `example.metadata` expecting the annotations to apply to other packages. The annotated type must reside in the package being described so Spring Modulith looks up metadata in the right scope.

## 9. Common errors

| Error | Cause | Resolution |
|---|---|---|
| Annotations on the metadata carrier are not recognized | Missing `@PackageInfo`. | Annotate the metadata type with `@PackageInfo`. |
| Module is not detected when using the explicit strategy | Package lacks a matching `@ApplicationModule` or `@Module`. | Add module metadata in the root package. |
| Named interface is not recognized | Metadata carrier is in the wrong package or missing `@NamedInterface`. | Place the carrier in the sub-package and declare the interface name. |
| `module::interface` dependency is invalid | Module name or named interface name does not match. | Cross-check names against the provider's metadata. |
| Module metadata is attached to a different package | The carrier was placed outside the package to be described. | Move the carrier into the exact target package. |
| Using `@PackageInfo` as a module detection annotation | Confusing the role of the metadata marker with a module annotation. | Combine `@PackageInfo` with `@ApplicationModule` when declaring a module. |

When a package is not recognized as expected, check in turn the package location of the metadata carrier, the `@PackageInfo` annotation, the module/interface annotation, and the configured detection strategy.

## 10. Verifying metadata after declaration

After placing metadata carriers, you can ask Spring Modulith to build the model and verify the structure:

~~~kotlin
import org.junit.jupiter.api.Test
import org.springframework.modulith.core.ApplicationModules

class ModularityTests {

    @Test
    fun verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application::class.java).verify()
    }
}
~~~

If the project uses Java for the application class, you can pass `Application.class`; if using Kotlin, the `Application::class.java` syntax converts the Kotlin class reference into a Java `Class`.

Besides `verify()`, you can print the detected modules to inspect their names and base packages:

~~~kotlin
val modules = ApplicationModules.of(Application::class.java)
modules.forEach { println(it) }
~~~

The output helps the team confirm which modules were detected and which packages are treated as base packages. When verification fails, read the violation message and cross-check it with the metadata carrier in the corresponding package.

## 11. Adoption workflow

1. **Identify the packages to describe.** Distinguish between an application module's root package and sub-packages to expose.
2. **Create a metadata carrier.** Place a class such as `ModuleMetadata` directly inside that package.
3. **Annotate with `@PackageInfo`.** Tell Spring Modulith that this type substitutes for `package-info.java`.
4. **Add the meaningful annotation.** Use `@ApplicationModule` for module metadata or `@NamedInterface` for an exposed API package.
5. **Choose an appropriate detection strategy.** Keep the default if the package structure already fits; use `explicitly-annotated` if you want to detect only annotated packages.
6. **Declare dependencies.** Use the exposed module names and named interfaces.
7. **Verify the model.** Run `ApplicationModules.verify()` and inspect the list of detected modules.

Keep metadata carriers small, place them in the right package, and declare only necessary information. If a package has multiple distinct responsibilities, review the module or named interface boundaries before adding more annotations.

## Takeaways

When a language such as Kotlin lacks `package-info.java`, Spring Modulith lets you use a type in the package as a metadata carrier. Annotate that type with `@PackageInfo`, then combine it with `@ApplicationModule` to describe an application module or `@NamedInterface` to describe a named API.

`@PackageInfo` solves where metadata is stored; the detection strategy decides which packages are selected as modules. Separating these two responsibilities, placing metadata carriers in the right packages, and verifying with `ApplicationModules.verify()` helps maintain clear module boundaries in Kotlin/Spring Boot applications.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — PackageInfo](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
