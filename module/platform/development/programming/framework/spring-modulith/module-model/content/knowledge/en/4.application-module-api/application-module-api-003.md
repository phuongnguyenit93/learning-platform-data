# Reading a Module's Named Interfaces

In a modular monolith, a module can contain multiple packages, yet only a subset of them is allowed to serve as the API for other modules. Spring Modulith represents these public surfaces using `NamedInterface`. When you need to check what a module exposes, you can read `NamedInterfaces` from `ApplicationModule`, inspect each interface's name, list the types contained in it, and look up an interface by name.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, reading named interfaces helps you understand business boundaries and contracts between packages in a Spring Boot application. This is a useful step when reviewing dependencies, designing `allowedDependencies`, writing architecture tests, or generating module documentation. You are querying the model that Spring Modulith discovers from the application's package structure and metadata.

## 1. What is a Named Interface?

An application module typically has a root package and several subpackages. By convention, the module's root package forms the default API (the unnamed interface). Subpackages are treated as internal implementation details. If you want to expose an additional specific package, you mark that package with the `@NamedInterface` annotation.

For example, the `inventory` module has the structure:

```text
com.acme.shop.inventory
├── InventoryManagement.java       // Default API of the module
├── api
│   ├── package-info.java           // Named Interface "api"
│   └── InventoryOperations.java
└── internal
    └── InventoryRepository.java   // internal detail
```

In `api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

This declaration places the types in the `com.acme.shop.inventory.api` package into a named interface called `api`. Other modules can be permitted to depend on that surface. Types in `internal` remain implementation details and are not exposed merely because they have the `public` modifier.

A named interface does not have to be a Java `interface`. It is a group of types exposed together, which may include classes, interfaces, enums, or other types discovered by Spring Modulith in the marked package.

## 2. Distinguishing Three Similarly Named API Types

Spring Modulith has three commonly encountered types when working with this concept:

| Type | Package | Role |
|---|---|---|
| `@NamedInterface` | `org.springframework.modulith` | Annotation used to mark a package or provide metadata for an exposed package |
| `NamedInterface` | `org.springframework.modulith.core` | Represents a specific interface in the model, including its name and member types |
| `NamedInterfaces` | `org.springframework.modulith.core` | The collection of `NamedInterface` instances belonging to an application module |

Key point to remember: the annotation is used when declaring source code structure; the two classes in the `core` package are used when reading the discovered model. `ApplicationModule.getNamedInterfaces()` returns a `NamedInterfaces`, not annotations.

## 3. Retrieving the ApplicationModule to Read

First, create the application model with `ApplicationModules.of(...)`, then find the module by name:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule inventory = modules.getModuleByName("inventory")
    .orElseThrow(() -> new IllegalStateException("Module inventory not found"));
```

`getModuleByName()` returns an `Optional<ApplicationModule>` because the module might not exist in the model. Handling the missing case right at the lookup point avoids null errors and clarifies the snippet's assumptions. Replace `ShopApplication.class` with your project's root Spring Boot application class and use the module's exact logical name.

If you do not yet know the module names, you can traverse the model first:

```java
modules.stream()
    .map(ApplicationModule::getName)
    .sorted()
    .forEach(System.out::println);
```

## 4. Reading All Named Interfaces of a Module

After retrieving `ApplicationModule`, call `getNamedInterfaces()` to obtain the collection of interfaces exposed by the module:

```java
import java.util.Comparator;

import org.springframework.modulith.core.NamedInterface;
import org.springframework.modulith.core.NamedInterfaces;

NamedInterfaces interfaces = inventory.getNamedInterfaces();

interfaces.stream()
    .sorted(Comparator.comparing(NamedInterface::getName))
    .forEach(namedInterface -> {
        String kind = namedInterface.isUnnamed() ? "unnamed" : "named";

        System.out.println(namedInterface.getName() + " (" + kind + ")");

        namedInterface.forEach(type ->
            System.out.println("  - " + type.getName())
        );
    });
```

`NamedInterfaces` is an iterable collection and also provides `stream()`. Each element is a `NamedInterface`. You read the name with `getName()`, use `isUnnamed()` to identify the default API, and iterate over the interface's member types. Each type element here is an ArchUnit `JavaClass`; `getName()` returns the fully qualified name of the type.

Sorting by name keeps the output deterministic and easy to compare across runs. This is helpful when generating reports, snapshots, or checking results in tests. If you only need to print quickly, you can use `interfaces.forEach(...)` without creating a stream.

## 5. Reading the Default API and Named Interfaces Separately

`NamedInterfaces` includes the unnamed interface representing the root package's default API. You can access it directly:

```java
NamedInterface defaultApi = inventory.getNamedInterfaces().getUnnamedInterface();

System.out.println("Default API:");
defaultApi.forEach(type -> System.out.println(type.getName()));
```

To check whether the module declares at least one explicit named interface, use `hasExplicitInterfaces()`:

```java
boolean hasAdditionalApi = inventory.getNamedInterfaces().hasExplicitInterfaces();
```

This method checks for explicitly declared interfaces. A value of `false` does not mean the module has no API; the root package still serves as the default API by convention.

You can filter for explicit interfaces when iterating:

```java
inventory.getNamedInterfaces().stream()
    .filter(NamedInterface::isNamed)
    .forEach(namedInterface ->
        System.out.println(namedInterface.getName())
    );
```

`isNamed()` and `isUnnamed()` are two clear ways to report the interface kind. You should not infer that an interface is internal merely because its name is not `api`; public visibility is determined by the model and declarations, not by arbitrary naming.

## 6. Looking Up a Named Interface by Name

When the name is known in advance, use `getByName()` instead of scanning the entire collection:

```java
NamedInterface api = inventory.getNamedInterfaces()
    .getByName("api")
    .orElseThrow(() -> new IllegalStateException(
        "Named interface 'api' not found in inventory"
    ));

api.forEach(type -> System.out.println(type.getName()));
```

`getByName()` returns an `Optional<NamedInterface>`. This lets the program clearly distinguish between two cases: the module exposes the requested interface, or that name does not exist in the model. If the missing interface is an architectural configuration error, `orElseThrow()` is the appropriate choice. If the interface is optional, you can use `ifPresent()` or `orElse(...)` according to your logic.

Example checking whether a specific type belongs to the `api` interface:

```java
boolean isExposed = api.contains(InventoryOperations.class);
```

The `contains(Class<?>)` method checks whether the given type is part of the named interface. You can also find which interface contains that type by filtering:

```java
inventory.getNamedInterfaces().stream()
    .filter(namedInterface -> namedInterface.contains(InventoryOperations.class))
    .map(NamedInterface::getName)
    .forEach(System.out::println);
```

A type can be checked across the set of interfaces to understand which surfaces expose it. By design, avoid placing the same type in multiple interfaces unless there is a clear intention, as doing so can make contracts between modules harder to interpret.

## 7. Connecting Named Interfaces with Dependency Rules

Reading named interfaces is most useful when the results are cross-checked against dependency rules. Suppose `orders` is only allowed to use the `api` interface of `inventory`, which can be declared in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: api"
)
package com.acme.shop.orders;
```

The name `inventory` is the target module's logical name; `api` is the named interface name within that module. The `module :: interface` syntax restricts dependencies to the exposed API surface. When no explicit dependency is declared, other modules can still use the default API in the root package under Spring Modulith's default rules.

When reading the results, check three things:

1. Whether the target module exists in `ApplicationModules`.
2. Whether `getNamedInterfaces()` returns an interface with the exact declared name.
3. Whether the type being called by the consuming module belongs to an allowed interface or an internal package.

Seeing a type in the named interface list only indicates that the type belongs to the module's exposed surface. It does not by itself prove that all existing dependencies are valid; rule verification must be performed separately.

## 8. Example Test for Reading a Named Interface

You can write a test to guard an important public contract. The following example assumes the `inventory` module declares the `api` interface and places `InventoryOperations` inside it:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.NamedInterface;

class NamedInterfaceTests {

    @Test
    void exposesInventoryOperationsThroughApi() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule inventory = modules.getModuleByName("inventory")
            .orElseThrow();

        NamedInterface api = inventory.getNamedInterfaces()
            .getByName("api")
            .orElseThrow();

        assertThat(api.contains(InventoryOperations.class)).isTrue();
    }
}
```

This test will fail if the module no longer exposes the `api` interface or if `InventoryOperations` is moved out of that surface. This is a model-level contract test, making package or annotation changes more intentional.

To check the overall structure and dependencies, add a dedicated architecture verification test:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

A test that reads named interfaces confirms a specific API exists. `verify()` checks the architectural rules enforced by Spring Modulith, including inter-module dependency violations. The two checks complement each other and serve different goals.

## 9. Common Misconceptions

- **Confusing the annotation with the model class.** `org.springframework.modulith.NamedInterface` is the declaration annotation; `org.springframework.modulith.core.NamedInterface` is the model object returned when reading the structure.
- **Assuming every subpackage is an API.** Subpackages are normally internal unless exposed via a named interface or appropriate module configuration.
- **Assuming an unnamed interface means there is no API.** The unnamed interface is precisely the default API in the module's root package.
- **Assuming a named interface only contains Java interfaces.** It can contain various kinds of Java types; the name describes a grouped public surface.
- **Using a package name instead of an interface name.** In `allowedDependencies`, the part after `::` must match the named interface name recognized by the model.
- **Treating listing interfaces as architectural verification.** Reading the model helps inspect APIs; run `ApplicationModules.verify()` to check dependency rules.

## Conclusion

To inspect a module's public API, retrieve `ApplicationModule` from `ApplicationModules`, call `getNamedInterfaces()`, and iterate over or look up the needed `NamedInterface` instances. `getUnnamedInterface()` provides the default API, `getByName()` finds explicit interfaces, and `contains()` confirms whether a type belongs to that surface. Combining model inspection with `allowedDependencies` and `verify()` enables a team to clearly understand which contracts a module exposes and protect those boundaries during development.

## References

- [Spring Modulith — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Javadoc: ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Javadoc: NamedInterfaces](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html)
- [Javadoc: NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)
