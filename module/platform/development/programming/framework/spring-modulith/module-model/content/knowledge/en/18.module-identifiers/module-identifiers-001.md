# ApplicationModuleIdentifier Represents the Logical Name

In Spring Modulith, `ApplicationModuleIdentifier` is a value object representing the logical identifier of an application module. It indicates what name the module is referred to by in the architectural model, whereas the base package indicates where the module resides in the source code and the display name provides a human-readable name for documentation. These three concepts are related but not interchangeable.

When logging, looking up modules, declaring dependencies, or matching modules in tests, you should use the identifier returned from `ApplicationModule.getIdentifier()`. Since Spring Modulith 1.3, `getName()` has been deprecated and replaced by `getIdentifier()`. The identifier is also the module name portion used in dependency expressions such as `inventory::api`.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, properly understanding `ApplicationModuleIdentifier` helps the team manage business boundaries, public APIs, and dependencies between packages in a Spring Boot application. It is the identifier of a module in the Spring Modulith model, not a Java class name, database name, Maven artifact name, or UI display name.

## 1. Three Values to Distinguish

An application module has at least three pieces of information that are easily confused:

| Concept | Data type | Example | Purpose |
|---|---|---|---|
| Base package | `JavaPackage` | `com.acme.shop.inventory` | Identifies the Java package region owned by the module |
| Logical identifier | `ApplicationModuleIdentifier` | `inventory` or `stock` | Identifies the module in the model and architectural references |
| Display name | `String` | `Inventory Management` | Human-readable name in documentation or diagrams |

Example of a module with package `com.acme.shop.inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "stock",
    displayName = "Inventory Management"
)
package com.acme.shop.inventory;
```

When Spring Modulith builds the model, the corresponding values are:

```text
Base package:       com.acme.shop.inventory
Logical identifier: stock
Display name:       Inventory Management
```

`ApplicationModuleIdentifier` represents `stock`. It does not store the full package name and is not the `displayName` either. Therefore, if the package is moved or the display name is changed, the identifier can remain unchanged when the team has explicitly declared `id`.

## 2. How Is an Identifier Created?

Spring Modulith needs a logical name for each discovered module. If `id` is not declared, the identifier is usually derived from the module package name relative to the application root. For example, with root package `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
└── customers
```

The default identifiers are usually `orders`, `inventory`, and `customers`.

If the application enables `useFullyQualifiedModuleNames`, the default name may use the full package name, such as `com.acme.shop.inventory`. This configuration affects how default names are derived; it does not change the Java package.

When a stable logical name is needed or you want to decouple the module name from the package name, declare `id` on `@ApplicationModule`:

```java
@org.springframework.modulith.ApplicationModule(id = "stock")
package com.acme.shop.inventory;
```

After that, the module still has the base package `com.acme.shop.inventory`, while the logical identifier is `stock`. This is how architectural references are kept stable when the team renames packages or wants to use a shorter, more business-meaningful module name.

## 3. ApplicationModuleIdentifier Is a Value Object

The `ApplicationModuleIdentifier` type resides in the `org.springframework.modulith.core` package. It represents the identifier of an `ApplicationModule` and provides value operations:

- `of(String)` creates an identifier from a string.
- `toString()` returns the string representation of the identifier.
- `equals()` and `hashCode()` allow comparing identifiers and using them as keys in collections.
- `compareTo()` allows sorting identifiers.

Example:

```java
import org.springframework.modulith.core.ApplicationModuleIdentifier;

ApplicationModuleIdentifier ordersId =
    ApplicationModuleIdentifier.of("orders");

ApplicationModuleIdentifier anotherOrdersId =
    ApplicationModuleIdentifier.of("orders");

System.out.println(ordersId); // orders
System.out.println(ordersId.equals(anotherOrdersId)); // true
```

`ApplicationModuleIdentifier.of(...)` does not accept `null`, an empty string, or a string containing `::`. The `::` delimiter is used by Spring Modulith to separate the module identifier from the named interface name, so it must not be placed inside the identifier.

`ApplicationModuleIdentifier` does not provide a getter like `getValue()` in the current API. When a string representation is needed, use `toString()`. When comparing two identifiers, prefer `equals()` instead of manually comparing strings in multiple places.

## 4. Reading the Identifier from ApplicationModule

Create the module model from the application class and retrieve the module by its logical name:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule inventory = modules.getModuleByName("stock")
    .orElseThrow(() -> new IllegalStateException("Module stock not found"));

System.out.println(inventory.getIdentifier());
System.out.println(inventory.getBasePackage().getName());
System.out.println(inventory.getDisplayName());
```

Sample output:

```text
stock
com.acme.shop.inventory
Inventory Management
```

`getIdentifier()` returns `ApplicationModuleIdentifier`; `getBasePackage()` returns the base package; `getDisplayName()` returns the name used for display. When logging or serializing the identifier in an internal report, convert it to a string using `toString()`.

Do not continue using `getName()` in new code. This API was deprecated in Spring Modulith 1.3 in favor of `getIdentifier()`, which makes the return type and the meaning of the returned value clearer.

## 5. Looking Up Modules and Comparing Identifiers

`ApplicationModules.getModuleByName(String)` accepts a logical name as a `String` and returns `Optional<ApplicationModule>`. When you already have an `ApplicationModuleIdentifier`, you can use `toString()` to look it up:

```java
ApplicationModuleIdentifier identifier =
    ApplicationModuleIdentifier.of("stock");

ApplicationModule module = modules.getModuleByName(identifier.toString())
    .orElseThrow(() -> new IllegalArgumentException(
        "Unknown module: " + identifier
    ));
```

Because `getModuleByName()` accepts a string, you must pass the current logical identifier. If the module has declared `id = "stock"`, passing `"inventory"` simply because that is the package name may fail to find the module.

To determine which module a type belongs to, use `getModuleByType(...)`; to determine which module a package belongs to, use `getModuleForPackage(...)`. These are queries by type/package location, different from `getModuleByName(...)`, which looks up by identifier.

## 6. Identifiers in allowedDependencies and Named Interfaces

The logical identifier is the first part of a dependency expression with a qualified named interface. Suppose the `inventory` module has identifier `stock` and exposes a named interface `api`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The `orders` module can restrict dependencies to that named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "stock::api"
)
package com.acme.shop.orders;
```

The expression `stock::api` has two parts:

- `stock`: the logical identifier of the module providing the API.
- `api`: the named interface name exposed by that module.

If the identifier is changed from `inventory` to `stock`, any `allowedDependencies` referencing `inventory::api` must be reviewed and updated to `stock::api`. The named interface name `api` does not automatically change with the identifier.

This is an important reason to distinguish the identifier from the package. Java imports still use the package `com.acme.shop.inventory.api`, while the architectural rule uses `stock::api`.

## 7. Identifiers in Shared Modules and Module Tests

Some Spring Modulith configurations also use logical names to reference modules. For example, `sharedModules` on application metadata declares modules considered shared and always included in certain module test bootstraps. These values must match the identifier recognized by the model.

Similarly, `@ApplicationModuleTest(module = "...")` can specify the module to bootstrap when the test resides outside the module's package. When the identifier is customized, use the new logical name in this attribute.

For example, if the inventory module has identifier `stock`:

```java
@org.springframework.modulith.test.ApplicationModuleTest(module = "stock")
class InventoryIntegrationTests {
    // Test the inventory module.
}
```

Not every test needs to specify `module`; when a test resides inside the module package, Spring Modulith can determine the module by package location. However, for configurations that reference the logical name, avoid using the old package name after the identifier has been changed.

## 8. Using Identifiers in Reports and Collections

Because `ApplicationModuleIdentifier` supports equality, hash code, and natural ordering, you can use it to group or sort modules in reports:

```java
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

// Key is ApplicationModuleIdentifier, value is the corresponding module.
Map<ApplicationModuleIdentifier, ApplicationModule> modulesById =
    modules.stream().collect(Collectors.toMap(
        ApplicationModule::getIdentifier,
        module -> module
    ));

// Two identifiers created from the same string compare equal.
ApplicationModule stock = modulesById.get(
    ApplicationModuleIdentifier.of("stock")
);
```

Two calls to `ApplicationModuleIdentifier.of("stock")` produce values that are equal according to `equals()`, so the new identifier can look up an entry previously stored with an earlier identifier in a `Map`.

You can sort the list of modules by identifier:

```java
modules.stream()
    .sorted((left, right) ->
        left.getIdentifier().compareTo(right.getIdentifier()))
    .forEach(module -> System.out.println(
        module.getIdentifier() + " -> " + module.getBasePackage().getName()
    ));
```

When displaying, it is good practice to present both the identifier and the base package if readers need to distinguish the logical name from the source code location. If only the display name is shown, two modules with similar display names may be hard to tell apart in technical reports.

## 9. What Is the Impact of Changing an Identifier?

Changing `id` does not automatically rename Java packages. However, any configuration or code referencing the old logical identifier must be checked.

Suppose a module switches from identifier `inventory` to `stock`:

| Location | Before | After |
|---|---|---|
| `@ApplicationModule(id = ...)` | `inventory` | `stock` |
| `getModuleByName(...)` | `"inventory"` | `"stock"` |
| `allowedDependencies` | `inventory::api` | `stock::api` |
| `sharedModules` | `inventory` | `stock` |
| `@ApplicationModuleTest(module = ...)` | `inventory` | `stock` |
| Base package | `com.acme.shop.inventory` | Unchanged if only the ID changes |
| Java import | `com.acme.shop.inventory.api.*` | Unchanged if only the ID changes |

Search for identifier references across source code, tests, and application configuration. If the identifier is used in runtime metadata, observability, or module-aware integrations, check how those components consume the module name. Changing the ID does not automatically migrate data, rename tables, rename Maven artifacts, or modify application-managed configuration strings.

## 10. Common Misconceptions

- **“ApplicationModuleIdentifier is the package name.”** Incorrect. The base package and logical identifier are two separate properties; the identifier can be customized via `@ApplicationModule(id = "...")`.
- **“The identifier is the display name.”** `displayName` is for display; the identifier is used to reference the module in the model and architectural configuration.
- **“ApplicationModule.getName() is still the API to use.”** This method was deprecated in 1.3; new code should use `getIdentifier()`.
- **“ApplicationModuleIdentifier has getValue().”** The current API provides `of(String)`, `toString()`, `equals()`, `hashCode()`, and `compareTo()`; there is no `getValue()` getter.
- **“An identifier can contain `::`.”** Not allowed, because `::` separates the module from the named interface in dependency expressions.
- **“Changing a package automatically updates all dependencies.”** If the default identifier is derived from the package, the logical name may change accordingly; reference strings must still be reviewed. If the ID is declared explicitly, it can be kept stable when moving packages.
- **“Use `getModuleByName()` with the base package.”** This method looks up by logical name. To find a module from a package, use `getModuleForPackage()`.
- **“The identifier is a persistent database ID.”** This is an identifier in the Spring Modulith model; do not assume it is a data key or a public identifier for external systems.

## 11. Safe Workflow for Using Identifiers

When designing or changing a module identifier, follow these steps:

1. **Identify the base package.** Check the base package that Spring Modulith discovers for the module.
2. **Choose the logical identifier.** Use a short, meaningful name that is unique within the application and does not contain `::`.
3. **Declare an explicit ID if needed.** Set `id` in `@ApplicationModule` when you want to decouple the logical name from the package.
4. **Read the identifier from the model.** Use `ApplicationModule.getIdentifier()` instead of manually concatenating strings from the package or calling the deprecated `getName()` API.
5. **Update references.** Review `allowedDependencies`, `getModuleByName`, `sharedModules`, module tests, and integrations that use the logical name.
6. **Verify qualified dependencies.** Ensure the part before `::` is the new identifier and the part after is the correct named interface.
7. **Write tests.** Compare against `ApplicationModuleIdentifier.of(...)`, verify module lookups, and run `ApplicationModules.verify()`.
8. **Update reports.** Display the identifier alongside the base package or display name so readers understand each value accurately.

Testing example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierTests {

    @Test
    void exposesTheExpectedLogicalIdentifier() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        var stock = modules.getModuleByName("stock").orElseThrow();

        assertThat(stock.getIdentifier())
            .isEqualTo(ApplicationModuleIdentifier.of("stock"));
        assertThat(stock.getBasePackage().getName())
            .isEqualTo("com.acme.shop.inventory");
    }

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The first test proves that the logical identifier `stock` can differ from the base package `com.acme.shop.inventory`. The second test checks dependencies and architectural boundaries according to the discovered model.

## Conclusion

`ApplicationModuleIdentifier` is a value object representing the logical name of an application module. Retrieve it from `ApplicationModule.getIdentifier()`, create values from strings with `ApplicationModuleIdentifier.of(...)`, compare with `equals()`, and convert to a string with `toString()` when needed. Keep the logical identifier, base package, and display name distinct; use the identifier in module lookups, `allowedDependencies`, shared modules, and module tests. When changing an ID, review all references to the logical name and run tests along with `ApplicationModules.verify()` to ensure the architectural model remains consistent.

## References

- [Spring Modulith — ApplicationModuleIdentifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — @ApplicationModule annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
