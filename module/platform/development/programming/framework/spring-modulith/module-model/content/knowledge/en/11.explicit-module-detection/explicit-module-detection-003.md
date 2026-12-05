# jMolecules `@Module` and its relationship with Modulith

Both jMolecules and Spring Modulith describe module boundaries in a Java application, yet they stem from two different goals. jMolecules provides an architectural vocabulary based on Domain-Driven Design (DDD), in which `@Module` marks a package as a business module. Spring Modulith builds an application module model for a Spring Boot application, then uses that model to verify dependencies, document the structure, and support module-level testing.

Spring Modulith understands jMolecules' `org.jmolecules.ddd.annotation.Module` annotation. Because of this, you can use `@Module` as a signal for module identification when choosing an explicit detection strategy. The important point is that you must enable the right detection strategy; simply adding the annotation to a package does not automatically change the default detection strategy.

## 1. What does jMolecules `@Module` express?

In DDD, a module is a way to group related concepts and responsibilities within a domain model. jMolecules' `@Module` provides metadata so tools can recognize which package represents that module.

The annotation resides in the `org.jmolecules:jmolecules-ddd` artifact, in the package:

```java
org.jmolecules.ddd.annotation.Module
```

`@Module` is designed to be placed on a package, typically via `package-info.java`:

```java
@org.jmolecules.ddd.annotation.Module(
    id = "catalog",
    name = "Product Catalog",
    description = "Manage product information and lifecycle"
)
package com.example.shop.catalog;
```

The attributes have the following meanings:

| Attribute | Meaning |
|---|---|
| `id` | Stable identifier of the module. If left empty, tools can infer an identifier from the annotated element, typically the package. |
| `name` | Human-readable module name. |
| `value` | Alias for `name`; you should choose one of the two attributes. |
| `description` | Short description of the module's responsibility for tools that understand jMolecules metadata. |

You should choose an `id` that is short, stable, and meaningful within the application scope. The display name can change based on wording or documentation language without having to change the technical identifier.

`@Module` is architectural metadata. It does not create a Spring bean, does not spawn a separate process, and does not turn the package into a Gradle project. A detected application module can still run alongside other modules within a single Spring Boot application.

## 2. How does Spring Modulith support jMolecules?

Spring Modulith includes a metadata integration layer for jMolecules' `@Module`. When analyzing packages, Spring Modulith can use this annotation to extract module information, such as display name and module identifier, rather than inferring everything solely from package names.

The relationship between the two libraries can be understood in three parts:

- **jMolecules provides the DDD vocabulary:** `@Module` states that this package represents a module in the domain model.
- **Spring Modulith selects modules to include in the model:** the detection strategy decides which packages are treated as application modules.
- **Spring Modulith verifies and uses the model:** `ApplicationModules` builds the module list, determines dependency relationships, and enforces architectural rules when `verify()` is called.

Thus, jMolecules helps express intent in source code; Spring Modulith uses that intent to build a verifiable modular monolith model.

## 3. Distinguishing between the default and explicit detection strategies

By default, Spring Modulith uses the `direct-subpackages` strategy: direct sub-packages of the package containing the `@SpringBootApplication` class are recognized as application modules.

For example:

```text
com.example.shop
├── ShopApplication.java
├── catalog       # Detected by package location
├── orders        # Detected by package location
└── inventory     # Detected by package location
```

With the default strategy, the packages above are recognized whether `@Module` is present or not. Therefore, adding `@Module` is not a mandatory requirement for Spring Modulith to detect those direct sub-packages.

If you want only annotated packages to become application modules, enable the `explicitly-annotated` strategy in `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

This strategy selects packages annotated with one of two annotations:

- Spring Modulith `@ApplicationModule`.
- jMolecules `@Module`.

In that case, a package without a suitable annotation will not automatically become an application module simply because it is a direct sub-package of the application root. This is an important difference when switching from the default organization to explicit detection.

## 4. Declaring modules with jMolecules `@Module`

Suppose an e-commerce application has three business modules: `catalog`, `orders`, and `inventory`. We annotate each package with `@Module` in `package-info.java`.

`catalog/package-info.java`:

```java
@org.jmolecules.ddd.annotation.Module(
    id = "catalog",
    name = "Product Catalog",
    description = "Manage product information"
)
package com.example.shop.catalog;
```

`orders/package-info.java`:

```java
@org.jmolecules.ddd.annotation.Module(
    id = "orders",
    name = "Orders",
    description = "Receive and process orders"
)
package com.example.shop.orders;
```

`inventory/package-info.java`:

```java
@org.jmolecules.ddd.annotation.Module(
    id = "inventory",
    name = "Inventory",
    description = "Track stock quantities and availability"
)
package com.example.shop.inventory;
```

With the `explicitly-annotated` configuration, Spring Modulith uses the annotated packages to build the application module model:

```text
com.example.shop
├── ShopApplication.java
├── catalog       @Module(id = "catalog")
├── orders        @Module(id = "orders")
└── inventory     @Module(id = "inventory")
```

The identifiers `catalog`, `orders`, and `inventory` can be used in the module model and dependency configurations. Display names such as `Product Catalog` serve documentation and human readers; do not use display names as dependency names.

## 5. How does jMolecules `@Module` differ from Spring Modulith `@ApplicationModule`?

The two annotations overlap partially, but they do not completely replace each other.

| Criterion | jMolecules `@Module` | Spring Modulith `@ApplicationModule` |
|---|---|---|
| Goal | Mark a module using DDD vocabulary | Configure a Spring Modulith application module |
| Placement | Package or annotation type, typically `package-info.java` | Package or type in the module root package |
| Name metadata | `id`, `name`/`value`, `description` | `id`, `displayName`, and other Modulith metadata |
| Specify allowed module dependencies | No equivalent `allowedDependencies` attribute | Has `allowedDependencies` |
| Choose open/closed state | No equivalent `type` attribute | Has `type = Type.OPEN` or `Type.CLOSED` |
| Used as an explicit detection marker | Yes | Yes |

Choose `@Module` when you want to express DDD modules in jMolecules' language and share that metadata with tools in the jMolecules ecosystem. Choose `@ApplicationModule` when you need to directly configure Spring Modulith-specific policies such as dependency allow-lists or open/closed state.

Do not assume `@Module` automatically provides every feature of `@ApplicationModule`. If the application needs specific dependency policies, configure them using Spring Modulith's mechanism and verify the result against the actual model. Avoid declaring two overlapping sets of metadata without verifying which annotation is being used to populate module information.

## 6. Building the model and verifying annotated modules

After declaring annotations and enabling the detection strategy, you can use `ApplicationModules` to inspect the detected modules:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionExample {

    void printModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        for (ApplicationModule module : modules) {
            System.out.printf(
                    "id=%s, displayName=%s, basePackage=%s%n",
                    module.getIdentifier(),
                    module.getDisplayName(),
                    module.getBasePackage().getName());
        }
    }
}
```

This snippet shows the identifier, display name, and base package that Spring Modulith assigned to each module. If a module does not appear, check whether the package is annotated correctly, whether the annotation is in the corresponding `package-info.java`, and whether the detection strategy is configured in the test environment.

Next, call `verify()` to check the dependency structure:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesExplicitlyDetectedModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks Spring Modulith's architectural rules, such as dependency cycles, internal package access, and allow-lists if declared by a module. The jMolecules annotation helps identify modules and provide metadata; it does not replace the architectural verification step.

## 7. Notes on dependencies and Kotlin

To use the Java annotation `org.jmolecules.ddd.annotation.Module`, the application must have the `org.jmolecules:jmolecules-ddd` artifact on the classpath. Spring Modulith recognizes the annotation when this artifact is present and supports the corresponding metadata.

```kotlin
dependencies {
    implementation("org.jmolecules:jmolecules-ddd:<jmolecules-version>")
}
```

Choose a jMolecules version compatible with your Spring Boot platform and project dependency management. There is no need to add a custom annotation named `Module` if you are already using the official annotation.

One note for Kotlin: the `kmolecules-ddd` artifact provides most of the corresponding DDD vocabulary, but currently does not provide the `org.jmolecules.ddd.annotation.Module` annotation. Therefore, if explicit detection is needed in Kotlin, you can use `@ApplicationModule` on a type located in the module root package as supported by Spring Modulith, or choose a suitable custom detection strategy.

## 8. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Adding `@Module` makes Spring Modulith switch to explicit detection automatically | You must configure `spring.modulith.detection-strategy=explicitly-annotated` |
| `@Module` and `@ApplicationModule` are the same annotation | They have different goals and attributes, though both can mark modules for discovery |
| Every package needs `@Module` when using the default strategy | `direct-subpackages` detects modules by package location |
| `@Module` automatically checks dependencies between modules | Spring Modulith performs verification using `ApplicationModules.verify()` |
| `@Module` creates a Spring bean or an independent service | The annotation only describes architectural metadata for the package |
| `@Module` can replace `allowedDependencies` and `Type.OPEN` | These policies belong to Spring Modulith's `@ApplicationModule` configuration |

## 9. Workflow for adopting in a modular monolith

When you want to use jMolecules with Spring Modulith, start by identifying modules according to business capabilities. Annotate packages with `@Module` if the team wants to use jMolecules' DDD vocabulary, then enable `explicitly-annotated` so Spring Modulith only picks up explicitly declared packages.

Next, build the model with `ApplicationModules.of(ShopApplication.class)`, inspect the name and base package of each module, and call `verify()` to detect invalid dependencies. If you need to restrict allowed module dependencies or open a legacy module, use the specialized attributes of `@ApplicationModule` and re-test the configuration.

This combination keeps DDD metadata expressed directly in source code, while Spring Modulith handles building the application module model and verifying the boundaries of the modular monolith.

References: [Spring Modulith – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.customizing-detection), [Spring Modulith – ApplicationModuleInformationFactory.JMoleculesModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleInformationFactory.JMoleculesModule.html), [jMolecules – Module annotation source](https://github.com/xmolecules/jmolecules/blob/main/jmolecules-ddd/src/main/java/org/jmolecules/ddd/annotation/Module.java).
