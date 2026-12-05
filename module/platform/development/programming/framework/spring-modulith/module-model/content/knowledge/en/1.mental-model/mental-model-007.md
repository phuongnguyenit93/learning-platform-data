# Distinguishing Logical Modules Within an Application from Gradle Modules

When designing a Spring Boot application as a modular monolith, we often divide the application into parts such as `catalog`, `orders`, and `inventory`. Spring Modulith treats these parts as **application modules** (logical modules of the application). Meanwhile, Gradle also has the concept of a **project module** (Gradle module) for splitting a build into multiple projects.

Both concepts are called “modules,” yet they answer two different questions:

- **Spring Modulith logical module:** which business functionality belongs to which part of the application, which parts are allowed to depend on which parts, and which APIs are exposed?
- **Gradle module:** which source code is compiled in which project, which project depends on which project, and which artifacts does the build produce?

Understanding this difference clearly helps us design business boundaries first, and only then decide whether to split the build structure.

## 1. What Is a Logical Module in Spring Modulith?

A logical module is a unit of code organization centered on a business capability or application responsibility. For example, a sales system might have `catalog` for managing products, `orders` for handling orders, and `inventory` for managing stock.

These modules still belong to **a single Spring Boot application**. They typically run in the same process, the same JVM, and are deployed together with the application. Splitting into modules creates architectural boundaries inside the application; it does not by itself create independent services or processes.

By default, Spring Modulith infers modules from the package structure. If the application's root package is `com.example.shop`, direct subpackages such as `catalog`, `orders`, and `inventory` are recognized as application modules.

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       ├── ProductEntity.java
│       └── ProductCatalogImpl.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderService.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockRepository.java
```

In this example, `catalog`, `orders`, and `inventory` are three logical modules. Subpackages such as `catalog.internal` and `orders.internal` contain the implementation details of the corresponding modules.

### Public API and Internal Implementation

By Spring Modulith's default convention, types located directly in a module's root package form the API that other modules can use. Subpackages are treated as internal parts. Thus, the `orders` module can call `ProductCatalog` in the `catalog` package, but should not directly access `ProductEntity` or internal repositories of `catalog`.

For example, the `orders` module uses `catalog`'s API:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;

class OrderService {

    private final ProductCatalog productCatalog;

    OrderService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }
}
```

This design keeps data ownership and implementation details inside the `catalog` module. The `orders` module only knows the contract exposed by `catalog`, allowing `catalog` to change how it stores or processes data with minimal impact on callers.

If you need to expose an API located in a subpackage, you can mark that package with `@NamedInterface`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.catalog.api;
```

Then `catalog::api` is a named interface that other modules can depend on. Opening a named interface should be an intentional decision: the exposed package becomes part of the contract that the owning module must maintain.

You can also declare allowed module dependencies in `@ApplicationModule`, placed in `package-info.java` of the module to be constrained:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"catalog", "inventory::api"}
)
package com.example.shop.orders;
```

This declaration states that `orders` is allowed to use the default API of `catalog` and the `api` named interface of `inventory`. Module names and named interface names must match the actual application structure.

## 2. What Is a Gradle Module?

A Gradle module is more accurately referred to as a **Gradle subproject** in a multi-project build. It is a unit of the build system that can have its own configuration file, source sets, dependencies, and compilation or packaging tasks.

A multi-project build can declare projects in `settings.gradle`:

```groovy
rootProject.name = 'shop'

include(':catalog', ':orders', ':inventory')
```

Each project can have its own `build.gradle`. For example, the `orders` project declares a dependency on the `catalog` project:

```groovy
dependencies {
    implementation(project(':catalog'))
}
```

Gradle uses this declaration to construct the build dependency graph. Depending on plugins and configuration, each project may produce a JAR or another artifact. Gradle manages compilation, classpaths, task ordering, packaging, and build optimization mechanisms.

A Gradle project is not inherently a standalone application. For example, a Spring Boot application in the `app` project can depend on library projects `catalog`, `orders`, and `inventory`; when packaged, these libraries can still be bundled into the same Spring Boot executable JAR and run in the same process.

Gradle understands the relationships between projects in the build. It does not inherently know that `orders` is the order business area, which package is `catalog`'s public API, or whether `orders` is mistakenly accessing internal parts of `catalog`. Package-level architectural rules must be modeled and verified with an appropriate tool, such as Spring Modulith.

## 3. Comparing the Two Kinds of Modules

| Criterion | Spring Modulith Logical Module | Gradle Module |
|---|---|---|
| Primary question | How is the application divided by business responsibilities and boundaries? | Which build projects is the source code split into? |
| Described by | Primarily packages; optionally `@ApplicationModule` and `@NamedInterface` | Projects declared in `settings.gradle` and configured via build scripts |
| Scope | Architecture inside an application | Structure of the build |
| Key boundaries | Public API, internal packages, and dependency direction between application modules | Project dependency relationships, classpaths, tasks, and artifacts |
| How it is verified | `ApplicationModules.verify()` verifies the modeled module rules | Gradle verifies and executes the dependency graph and build rules |
| Deployment output | Does not automatically create separate artifacts or processes | Can produce separate JARs or artifacts depending on plugins and configuration |

The point to remember is that **package boundaries and project boundaries are not identical**. When multiple application modules live inside the same Gradle project, the Java compiler can still see `public` classes across them. Gradle does not automatically stop a class in `orders` from importing an internal class of `catalog`. Spring Modulith helps detect that kind of architectural violation when we run module verification.

## 4. A Single Gradle Project Can Contain Multiple Logical Modules

This is a common organization when building a modular monolith. We keep a single Gradle project for the Spring Boot application while dividing packages into multiple application modules:

```text
shop/                         # A single Gradle project
├── build.gradle
└── src/main/java/com/example/shop/
    ├── ShopApplication.java
    ├── catalog/              # Application module
    ├── orders/               # Application module
    └── inventory/            # Application module
```

In this structure:

- Gradle treats all of the source code above as one project to compile and package the application.
- Spring Modulith identifies three logical modules from the `catalog`, `orders`, and `inventory` packages.
- Modules can be checked for dependency cycles, internal package access, and declared dependency restrictions.
- The application can still be deployed as a single modular monolith.

You can add an architectural test to verify the module model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When the test runs, Spring Modulith analyzes the application structure and reports an error if violations of the module rules enforced by the model are detected. As a result, architectural boundaries are verified automatically in the build pipeline even before splitting modules into separate Gradle projects.

## 5. When Should You Split into Multiple Gradle Projects?

You can choose a roughly one-to-one mapping between application modules and Gradle projects:

```text
Gradle build: shop
├── :app
├── :catalog
├── :orders
└── :inventory
```

This approach can be useful when parts need to be compiled or reused independently, have project-level dependencies requiring tight management, have separate artifact release workflows, or when the build is large enough that splitting projects brings clear benefits.

However, splitting Gradle projects increases the number of build scripts, dependency configurations, and coordination conventions across projects. It also does not replace business API design. If an `orders` Gradle project directly depends on too many internal details of `catalog`, placing them in two separate projects will not necessarily create a good business boundary.

You can use the following signals to decide:

| Need | Appropriate Direction |
|---|---|
| Want to group code by business area, expose clear APIs, and verify dependency direction | Start with Spring Modulith application modules |
| Want to keep a single deployable application while having multiple business boundaries | A single Gradle project containing multiple application modules is usually sufficient |
| Need to compile, reuse, or release part of the codebase as a separate artifact | Consider splitting into a Gradle project |
| Simply want to create additional directories or packages named after modules | Not enough reason to create a new Gradle project |

A practical approach is to start with a single Gradle project and define application modules around business capabilities. Only when a need for independent building or distribution is demonstrated should you consider moving part of the codebase to its own Gradle project. After splitting, you still need to preserve the API model and dependency rules at the application level.

## 6. Do Not Confuse with the Java Platform Module System

Java also has **JPMS modules** (Java Platform Module System), typically declared in `module-info.java` using directives such as `requires` and `exports`. JPMS governs which packages a Java module depends on and exports at the Java platform level.

The three concepts serve different purposes:

- A Spring Modulith application module describes architectural and business boundaries inside a Spring application.
- A Gradle project module describes how source code is organized and built within a build.
- A JPMS module describes a module at the Java module system level.

A project can use Gradle without using JPMS; it can also organize multiple Spring Modulith application modules inside a single Gradle project. Do not infer that having Spring Modulith module packages requires `module-info.java`, or that each Gradle project must correspond to a separate runtime process.

## 7. How to Think When Designing

When starting a modular monolith, identify business capabilities and data ownership first. For each application module, clarify which API the module exposes, which packages are internal, and which modules are allowed to depend on it. Then use `ApplicationModules.of(ShopApplication.class).verify()` to put these rules under automated checks.

Next, evaluate build needs: can a single Gradle project handle compilation, testing, and packaging? If yes, keep the build structure simple and use Spring Modulith to guard logical boundaries. If independent artifacts or build cycles are needed, split Gradle projects based on that need and continue verifying the application architecture.

Keep two questions in mind when reading a project structure:

1. **Where are the business boundaries?** This is a question about Spring Modulith application modules.
2. **Where are the compilation and packaging boundaries?** This is a question about Gradle projects.

Answering these two questions separately avoids conflating the word “module” with a single type of boundary, while allowing business architecture and build structure to evolve according to the application's actual needs.
