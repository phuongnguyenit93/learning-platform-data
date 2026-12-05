# Keeping Metadata Close to the Boundary It Describes

In Spring Modulith, package metadata describes the boundary of the exact package where the metadata is declared. Metadata for an Application Module belongs to the **module's base package**; metadata for a Named Interface belongs to the **exposed subpackage**. Placing annotations in a parent package, another subpackage, or a shared **metadata** directory can cause Spring Modulith to misread the boundary the team intends to describe.

In Java, package metadata is typically placed in **package-info.java** inside the exact package directory. In Kotlin, you can use a class in that package annotated with **@PackageInfo**. This lesson covers placing metadata close to boundaries, distinguishing module metadata from Named Interface metadata, spotting misplacements, and checking the model Spring Modulith actually detects.

## 1. Which Package Does Package Metadata Attach To?

Package metadata is an annotation describing a package in the architectural model. Spring Modulith uses that metadata to understand modules, exposed interfaces, and associated rules.

There are two boundaries to distinguish:

- **Application Module boundary**: the base package representing a module. **@ApplicationModule** describes that module, such as its identifier, display name, OPEN/CLOSED type, or allowed dependencies.
- **Named Interface boundary**: a subpackage exposed as an additional API of the module. **@NamedInterface** describes that exact subpackage.

Example:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders                         <- module boundary
│   ├── package-info.java          <- @ApplicationModule
│   ├── OrderManagement.java
│   ├── spi                        <- named interface boundary
│   │   ├── package-info.java      <- @NamedInterface("spi")
│   │   └── OrderPricingPolicy.java
│   └── internal                   <- implementation detail
│       └── JpaOrderRepository.java
└── inventory                      <- module boundary
    ├── package-info.java          <- @ApplicationModule
    └── InventoryService.java
~~~

Metadata is placed directly in the package it describes. **orders/package-info.java** describes the **orders** module; **orders/spi/package-info.java** describes the **spi** Named Interface belonging to that module.

## 2. Why Must Metadata Be Placed in the Right Location?

A package-level annotation attaches to one specific package. It is not automatically inherited down to every subpackage.

For example, declaring **@ApplicationModule** in **com.acme.shop.orders** describes the **orders** module. It does not turn **com.acme.shop.orders.spi** into a Named Interface on its own. To expose **spi**, metadata is needed directly in the **com.acme.shop.orders.spi** package.

Similarly, placing **@NamedInterface("spi")** in **com.acme.shop.orders** describes the **orders** base package, not the **orders.spi** subpackage. That cannot substitute for metadata at the **spi** boundary.

Placing metadata far from the package it describes also makes it hard for maintainers to answer:

- Which package is being exposed?
- Which module owns the Named Interface?
- Is the annotation still valid after a package is moved?
- Is a subpackage accidentally picking up another package's metadata?

Keeping metadata right at the package boundary lets the source code structure explain its own architecture.

## 3. Placing Application Module Metadata in Java

In Java, create **package-info.java** in the directory corresponding to the module's base package.

Path:

~~~text
src/main/java/com/acme/shop/orders/package-info.java
~~~

Contents:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Orders"
)
package com.acme.shop.orders;
~~~

This file describes the **orders** module. Module attributes such as **id**, **displayName**, **type**, or **allowedDependencies** are declared at this boundary because they describe the module, not an individual implementation class.

Example of the **inventory** module restricting dependencies to the default API of **orders**:

~~~text
src/main/java/com/acme/shop/inventory/package-info.java
~~~

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
~~~

**allowedDependencies** is a rule of the consuming **inventory** module, so the annotation is placed on the **inventory** base package. Do not place this allowlist in the **orders** package just because **orders** is the referenced module.

## 4. Placing Named Interface Metadata in the Right Subpackage

Suppose **orders** wants to expose an SPI for another module to implement a pricing policy. The type resides in:

~~~text
com.acme.shop.orders.spi.OrderPricingPolicy
~~~

Create the file:

~~~text
src/main/java/com/acme/shop/orders/spi/package-info.java
~~~

Contents:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

Now, the **orders.spi** package is exposed as a Named Interface named **spi**. Consumers can declare a dependency on that interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.inventory;
~~~

If the **orders** module also exposes event contracts in the **orders.events** package, create separate metadata at:

~~~text
src/main/java/com/acme/shop/orders/events/package-info.java
~~~

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Each Named Interface is described in its own package. The annotation in **orders.spi** does not expose **orders.events**; the two boundaries require independent metadata.

## 5. Using @PackageInfo Instead of package-info.java in Kotlin

Kotlin does not support Java's **package-info.java**. Spring Modulith provides **@PackageInfo** to mark a type as representing package metadata. That type must reside in the exact package the annotation describes.

Metadata for the **orders** module:

~~~kotlin
package com.acme.shop.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    id = "orders",
    displayName = "Orders"
)
@PackageInfo
class ModuleMetadata
~~~

Metadata for the **spi** Named Interface:

~~~kotlin
package com.acme.shop.orders.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
~~~

The two classes share the name **ModuleMetadata** but belong to different packages. Each class marks metadata for the package containing it.

Metadata for the consumer **inventory** also resides in the consumer's base package:

~~~kotlin
package com.acme.shop.inventory

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    allowedDependencies = "orders :: spi"
)
@PackageInfo
class ModuleMetadata
~~~

Do not place Kotlin metadata classes in a shared package like **com.acme.shop.metadata** expecting their annotations to describe **orders**, **orders.spi**, or **inventory**. The package containing the class is the package for which Spring Modulith reads metadata.

## 6. Distinguishing Module, Named Interface, and Application Root Metadata

Not every annotation belongs to the same boundary:

| Metadata | Location | What It Describes |
|---|---|---|
| **@Modulithic** | Spring Boot application class | Overall modulith configuration, such as additional packages and module naming |
| **@ApplicationModule** | Module's base package | Identity, module type, and module dependency rules |
| **@NamedInterface** | Exposed subpackage | An additional API boundary of the module |
| **@PackageInfo** | Metadata type in target package (Kotlin) | Marks a type as an alternative to **package-info.java** for reading package annotations |

For example, **@Modulithic** on **ShopApplication** configures the application model. It does not replace **@ApplicationModule** in **orders** or **inventory**, nor does it replace **@NamedInterface** in **orders.spi**.

Keeping each kind of metadata at the right level helps readers know which changes affect the entire application, which affect only one module, and which only expose a subpackage.

## 7. Common Metadata Placement Mistakes

### Placing Named Interface in a Parent Package

~~~java
// File: com/acme/shop/orders/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders;
~~~

This annotation describes the **orders** package. If the goal is to expose **orders.spi**, move the annotation to **orders/spi/package-info.java**.

### Placing Metadata in a Shared Metadata Package

~~~text
com.acme.shop
├── metadata
│   └── ModuleMetadata.java
├── orders
└── inventory
~~~

The class lives in **com.acme.shop.metadata**, so package metadata annotations attach to that package. They do not describe **orders** or **inventory**.

### Placing Kotlin ModuleMetadata in the Wrong Package

~~~kotlin
package com.acme.shop.orders.internal

@PackageInfo
@ApplicationModule(type = ApplicationModule.Type.OPEN)
class ModuleMetadata
~~~

If the intent is to configure the **orders** module, this metadata is placed too deep inside **orders.internal**. Move the metadata type back to the **com.acme.shop.orders** base package.

### Using One Named Interface for Multiple Unrelated Boundaries

If **orders.spi** and **inventory.spi** are two separate groups of contracts, each package needs its own metadata. Do not consolidate annotations into a parent package assuming all subpackages with the same name will be exposed.

### Renaming a Package Without Moving Metadata

When refactoring **orders.spi** to **orders.integration.spi**, move **package-info.java** or the Kotlin metadata type and update the package declaration. If you only move source types and leave metadata in the old package, the new boundary might no longer be exposed as intended.

## 8. Metadata Does Not Replace Java Visibility or Component Scanning

Spring Modulith package metadata describes module architecture. It does not alter Java modifiers or bean initialization configuration on its own.

- **@NamedInterface** does not make a package-private class public.
- **@ApplicationModule** does not register classes as Spring beans on its own.
- **@PackageInfo** only marks a type used as package metadata; it is not a component annotation.
- **@ComponentScan** and JPA entity scan configuration remain separate Spring Boot/Spring Framework mechanisms.

A Named Interface typically contains public types so other modules can reference them. Spring Modulith then checks whether actual dependencies cross exposed boundaries.

## 9. Checking Metadata Actually Detected by Spring Modulith

After placing package metadata, you can verify the model:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PackageMetadataTests {

    @Test
    void detectsModuleAndNamedInterfaceAtTheirPackages() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        var orders = modules.getModuleByName("orders").orElseThrow();

        assertThat(orders.getBasePackage().getName())
            .isEqualTo("com.acme.shop.orders");

        assertThat(orders.getNamedInterfaces().getByName("spi"))
            .isPresent();

        modules.verify();
    }
}
~~~

The test checks three things:

1. The **orders** module is detected from the right base package.
2. The **spi** Named Interface appears in its owning module.
3. The application model's dependencies and access rules remain valid.

You can print all Named Interfaces to investigate:

~~~java
modules.stream().forEach(module -> {
    System.out.println("Module: " + module.getIdentifier());
    System.out.println("Base package: " + module.getBasePackage().getName());

    module.getNamedInterfaces().stream()
        .forEach(namedInterface ->
            System.out.println("Interface: " + namedInterface.getName()));
});
~~~

If **spi** does not appear, check the package declaration and metadata file location before editing **allowedDependencies**. A consumer cannot reference a Named Interface that the provider has not exposed in the model.

## 10. Process for Keeping Metadata Close to Boundaries

When creating a module or refactoring packages, follow this sequence:

1. Identify the base package representing the Application Module.
2. Place **package-info.java** or a Kotlin metadata type directly in that base package.
3. Declare **@ApplicationModule** at the module boundary if explicit module metadata is needed.
4. Identify each subpackage that needs to be exposed as an additional API.
5. Place **@NamedInterface** or Kotlin **@PackageInfo** directly in each exposed subpackage.
6. Place **allowedDependencies** on the base package of the consuming module.
7. When renaming packages, move metadata with the package boundary and fix the package declaration.
8. Verify base packages and Named Interface lists using **ApplicationModules**.
9. Run **ApplicationModules.verify()** to confirm actual dependencies respect boundaries.

An easy-to-maintain rule of thumb is: **metadata lives in the same package it describes**. Module metadata travels with the base package; Named Interface metadata travels with the exposed package; application metadata stays with the application class. When source code and metadata move together, architectural boundaries are less likely to drift after refactorings.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): placement of **@ApplicationModule**, **@NamedInterface**, Java **package-info.java**, and Kotlin **@PackageInfo**.
- [Spring Modulith Javadoc — PackageInfo](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html): **@PackageInfo** marks a type as an alternative to Java **package-info.java** when looking up package annotations.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): metadata describing an Application Module.
- [Spring Modulith Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html): metadata exposing a package or assigning types to a Named Interface.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **getBasePackage()** and **getNamedInterfaces()** for inspecting the detected model.
