# ApplicationModule Represents a Specific Module

In Spring Modulith, `ApplicationModule` is the model object representing a specific application module within a Spring Boot application. It describes a package region with business responsibilities, along with the information needed to understand that region's boundaries and contracts. When you need to work with the `orders`, `inventory`, or `customers` module, you retrieve the corresponding `ApplicationModule` from the overall `ApplicationModules` model.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, understanding `ApplicationModule` helps you inspect module structure, identify public APIs, view the base package, and verify dependencies in a modular monolith. This object is an architectural descriptor discovered by Spring Modulith from the application's packages and metadata; it is not a Spring bean or a business service created to handle requests.

## 1. What is ApplicationModule?

A Spring Boot application can be organized into multiple business modules. For example, a sales system might consist of:

- `orders`: manages orders and rules related to the order lifecycle.
- `inventory`: manages inventory and stock reservation or release operations.
- `customers`: manages customer information and policies.

With the package structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
├── inventory
│   ├── InventoryManagement.java
│   └── internal
└── customers
    ├── CustomerManagement.java
    └── internal
```

Spring Modulith discovers module packages beneath the application package. Each module is represented in the model by an `ApplicationModule`. This object provides a unified entry point to query information about the module instead of having to parse package names or scan the classpath manually.

`ApplicationModule` can be understood as a structured description of a module boundary. Depending on configuration and the Spring Modulith version, the model can provide information such as the module name, base package, named interfaces, and related architectural metadata. This information supports architectural observability and verification.

## 2. Distinguishing ApplicationModules and ApplicationModule

These two types have a collection-and-element relationship:

| Type | Meaning | Common Usage |
|---|---|---|
| `ApplicationModules` | The overall model containing the application modules discovered in the application | Create the model, iterate over all modules, look up a module by name, and verify structure |
| `ApplicationModule` | The model representing a specific module | Read the module's name and metadata, inspect public APIs, and understand package boundaries |

You can think of `ApplicationModules` as the application's module catalog, and `ApplicationModule` as a specific entry in that catalog. When you need to view the system-wide structure, work with `ApplicationModules`; when you need to inspect an individual business capability, retrieve the corresponding `ApplicationModule`.

Note that there are two similarly named types in Spring Modulith:

| Type | Package | Role |
|---|---|---|
| `@ApplicationModule` | `org.springframework.modulith` | Annotation used to declare metadata or rules for a module package |
| `ApplicationModule` | `org.springframework.modulith.core` | Model object representing a discovered module |

The annotation resides in source code to declare architectural intent. The object in the `core` package is the modeled result that a program can query. Do not confuse the annotation with the model object just because they share the same name.

## 3. Creating the Model and Retrieving an ApplicationModule

First, create `ApplicationModules` from the Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Then, look up a module by its logical name:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders")
    .orElseThrow(() -> new IllegalStateException("Module orders not found"));
```

`getModuleByName()` returns an `Optional<ApplicationModule>`, because the requested name might not exist in the model. Use `orElseThrow()` when the absence of the module indicates a configuration error or broken program assumption. If finding the module is optional, you can use `ifPresent()` or handle the `Optional` as needed.

The name passed in is the module's logical name according to the Spring Modulith model. With the default package structure, this name typically corresponds to the direct subpackage name beneath the application package, for example `orders` in `com.acme.shop.orders`.

## 4. Reading a Module's Identification Information

Once you have retrieved an `ApplicationModule`, you can read its name and base package:

```java
System.out.println("Module name: " + orders.getName());
System.out.println("Base package: " + orders.getBasePackage().getName());
```

`getName()` returns the module name. `getBasePackage()` provides the base package that the module represents; the package object provides the full name via `getName()`. These two pieces of information help distinguish the logical name used in architectural rules from the fully qualified Java package name used in source code.

For example, for `orders`:

| Property | Illustrative Value | Meaning |
|---|---|---|
| Module name | `orders` | The module name in the model |
| Base package | `com.acme.shop.orders` | The base package in source code |
| Root application package | `com.acme.shop` | The application package used as the discovery starting point |

Do not construct package names by manually concatenating strings when you can read them directly from the model. Fetching data from `ApplicationModule` ensures reports reflect the structure that Spring Modulith actually recognizes.

## 5. Reading the Public API of an ApplicationModule

A module can expose a default API in its root package as well as explicitly declared named interfaces. `ApplicationModule` provides `getNamedInterfaces()` to read that set of API surfaces:

```java
import org.springframework.modulith.core.NamedInterface;

orders.getNamedInterfaces().stream()
    .forEach(namedInterface -> {
        System.out.println("Interface: " + namedInterface.getName());

        namedInterface.forEach(type ->
            System.out.println("  - " + type.getName())
        );
    });
```

This collection includes the unnamed interface representing the default API and any explicitly exposed named interfaces. Each `NamedInterface` describes a public surface along with its member types.

For example, the `inventory` module might expose `InventoryOperations` in a named interface `api`. The `orders` module may be allowed to depend on `inventory::api`, while repository classes in the `internal` package remain implementation details. Reading named interfaces helps you understand which types a module allows external callers to use.

## 6. ApplicationModule and Inter-Module Dependencies

A module does not exist in isolation from the rest of the application. It can use the public API of other modules according to modeled dependency rules. For example, `orders` needs to invoke a stock reservation operation from `inventory`:

```text
orders  ───────>  inventory::api
```

In `orders/package-info.java`, you can restrict dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: api"
)
package com.acme.shop.orders;
```

Here `inventory` is the logical name of the target module and `api` is the named interface it exposes. `ApplicationModule` represents one side of this relationship in the model; `ApplicationModules` provides the application-wide context for Spring Modulith to check relationships between modules.

When designing dependencies, keep dependency directions easy to understand and avoid creating cycles between modules. A module should access another module's public contract rather than calling internal implementation classes directly.

## 7. Using ApplicationModule in Reports and Tests

You can use `ApplicationModule` to generate a concise report of discovered modules:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .sorted((left, right) -> left.getName().compareTo(right.getName()))
    .forEach(module -> {
        System.out.println("Module: " + module.getName());
        System.out.println("Package: " + module.getBasePackage().getName());
        System.out.println("Named interfaces:");

        module.getNamedInterfaces().stream()
            .forEach(namedInterface ->
                System.out.println("  - " + namedInterface.getName())
            );
    });
```

This output is useful when you want a quick view of package boundaries and API surfaces. If you need to persist the report, consider mapping the data to a DTO or simple structure rather than letting the presentation layer depend directly on Spring Modulith model objects.

A test can confirm that a critical business module has been discovered:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleTests {

    @Test
    void discoversOrdersModule() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
            .orElseThrow();

        assertThat(orders.getName()).isEqualTo("orders");
        assertThat(orders.getBasePackage().getName())
            .isEqualTo("com.acme.shop.orders");
    }
}
```

The test above safeguards assumptions about the module's existence and package identity. To verify dependency rules and architectural constraints as well, you need to call `verify()`:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Reading metadata and verifying architecture are two complementary tasks: metadata helps you inspect the model, while `verify()` checks whether the model violates the rules enforced by Spring Modulith.

## 8. Distinguishing ApplicationModule from Other Concepts

The term "module" appears at multiple layers in the Java ecosystem. It is important to distinguish them clearly:

| Concept | Scope | Characteristics |
|---|---|---|
| Spring Modulith's `ApplicationModule` | Inside a Spring Boot application | Describes package boundaries and contracts between business regions |
| Java Platform Module System (JPMS) | Platform-level Java module | Declares modules via `module-info.java`, controlling `requires` and `exports` |
| Maven/Gradle module | Build unit | Can be built and have dependencies managed as a subproject |
| Microservice | Deployment and runtime unit | Typically has its own process, deployment, and communication across network boundaries |

`ApplicationModule` does not by default create a separate JAR, a JPMS module, an independent process, or a microservice. Application modules in a modular monolith typically run together within a single application and are deployed together as a single unit. Their value lies in observable and verifiable architectural boundaries.

## 9. Common Misconceptions

- **Treating `ApplicationModule` as a Spring bean.** It is an architectural model object used to describe module structure, not a business service to inject into a controller.
- **Confusing `ApplicationModule` with `ApplicationModules`.** One type represents a specific module; the other represents the collection of modules in the application.
- **Confusing the annotation with the model class.** `org.springframework.modulith.ApplicationModule` is the annotation; `org.springframework.modulith.core.ApplicationModule` is the model type.
- **Assuming an application module is a microservice.** Package boundaries in a modular monolith do not automatically create process or deployment boundaries.
- **Inferring packages and APIs solely from the module name.** Read the information from the model object and named interfaces instead of relying on unverified naming conventions.
- **Assuming retrieving an ApplicationModule means the architecture is valid.** Being able to read the model only confirms that the module was discovered; `ApplicationModules.verify()` is needed to check architectural rules.

## Conclusion

`ApplicationModule` is the structured representation of a specific module within a Spring Boot application. You retrieve it from `ApplicationModules`, use `getName()` and `getBasePackage()` to understand its identity and base package, and read `getNamedInterfaces()` to discover its public API surfaces. When you combine reading metadata with `allowedDependencies` rules and `ApplicationModules.verify()`, your team can clearly manage business boundaries and inter-package dependencies right inside a modular monolith.
