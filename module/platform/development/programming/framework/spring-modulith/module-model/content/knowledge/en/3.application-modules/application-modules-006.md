# Reading the System Name and Application-Wide Metadata

In Spring Modulith, `ApplicationModules` creates an architectural model of the entire application from the main Spring Boot class. This model allows reading the system name, listing the application modules, and inspecting descriptive information as well as the dependency rules declared for each module.

The ability to read metadata is useful when you want to inspect the application structure programmatically, generate architectural reports, or support internal tooling. Instead of inferring module names from directory paths yourself, let Spring Modulith build the model from packages and metadata declared in the source code.

## 1. ApplicationModules Is the Model of the Entire Application

`ApplicationModules` is the main entry point for discovering application modules. You create the model from the application class:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(systemName = "shop")
@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, `@Modulithic` declares metadata at the application level. The `systemName` attribute sets the identifier name for the system to `shop`. This name describes the entire modular monolith application, not the name of an individual application module.

Initialize the model with `ApplicationModules.of(ShopApplication.class)`:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelExample {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        System.out.println("System name: " + modules.getSystemName());
        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules.of(...)` uses the application class as the starting point to discover packages and build the model. `getSystemName()` reads the system name from the model; `forEach` lets you iterate through the discovered modules. You can use `stream()` when you want to filter, map, or aggregate the module list with the Java Stream API.

## 2. Distinguishing Application-Level and Module-Level Metadata

Metadata can be declared at multiple levels, with each level answering a different set of questions:

| Level | Declaration Location | Described Information |
|---|---|---|
| Application-wide | `@Modulithic` on the application class | System identifier name and related module discovery configuration |
| Application module | `@ApplicationModule` in the module's `package-info.java` | Display name, module type, and allowed module dependencies |
| Named interface | `@NamedInterface` in `package-info.java` of the exposed package | Name of an additional exposed public interface of the module |

For example, the `shop` system has the `order`, `inventory`, and `customer` modules. The system name identifies the overall model; `order`'s metadata specifically describes the responsibilities and dependency rules of the order module.

Do not equate the system name with a module's display name. A system can contain many modules, and each module has its own metadata.

## 3. Declaring Metadata for an Application Module

`@ApplicationModule` is placed in `package-info.java` at the module base package. For example, the `order` module can declare:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

Where:

- `displayName` provides a human-readable name for the module in reports and visualization tools.
- `allowedDependencies` restricts which modules `order` is permitted to depend on according to the architectural model.
- The package containing `package-info.java` is the module base package, so the metadata is attached to the `order` module.

If a module needs to use a specific named interface, you can declare a dependency on that interface name, such as `inventory :: spi`, after the `inventory` module exposes the `spi` named interface.

A named interface can be declared in a sub-package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

The `inventory.spi` package still belongs to the `inventory` module. The annotation simply marks that package as part of a named exposed API. Other implementation packages in `inventory` retain their internal role by default convention.

## 4. Reading the Module List and Basic Information

After creating the model, you can access a module by name or iterate over the entire list. For example:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInventory {

    void printModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(module -> {
            System.out.println("Module: " + module.getName());
            System.out.println("Base package: " + module.getBasePackage());
            System.out.println("Display name: " + module.getDisplayName());
        });

        ApplicationModule order = modules.getModuleByName("order");
        System.out.println("Order module: " + order);
    }
}
```

The module name and base package help identify which modules were discovered and which package serves as the root for each module. The display name supports human-oriented reports. `getModuleByName("order")` helps access a specific module when you already know its identifier name.

When you need to look up by a Java type belonging to a module, you can use `ApplicationModules`'s type-based module lookup API. This is useful when writing tooling that associates architectural information with a specific class instead of parsing package names manually.

## 5. Metadata Is Used for Architectural Verification

Metadata is not just for display. Declarations such as `allowedDependencies` and named interfaces provide information for Spring Modulith to determine which dependencies are valid.

For example, if `order` is only permitted to depend on `inventory`, the declaration on `order` clarifies the architectural intent. When code in `order` references another module not in the allowed list, architectural verification can detect the violation.

You can verify the entire model using:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.junit.jupiter.api.Test;

class ModularityTests {

    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks dependency rules and the architectural constraints provided by the module model. Therefore, declared metadata should accurately reflect the dependency policy the development team wants to maintain.

When verification fails, inspect the calling module, target module, and reported dependency type. Then compare against `allowedDependencies` and the exposed named interfaces. If the dependency is valid from a business standpoint, adjust the metadata or API according to a deliberate architectural decision and re-run verification.

## 6. Using Metadata to Generate Architectural Reports

An internal tool can use the model to print the list of modules and the system name. A simple example:

```java
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureReport {

    void print() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        System.out.println("Application: " + modules.getSystemName());
        System.out.println("Modules:");

        modules.stream()
                .sorted((left, right) -> left.getName().compareTo(right.getName()))
                .forEach(module -> System.out.printf(
                        "- %s (%s)%n",
                        module.getName(),
                        module.getBasePackage()
                ));
    }
}
```

The snippet above generates a report containing the system name and the module list sorted by name. You can extend the report to display readable names, named interfaces, and declared dependencies. When integrated into CI, the report helps reviewers quickly understand the module scope guarded by the architectural tests.

Prefer pulling data from the `ApplicationModules` model rather than scanning source directories yourself. Manual scanning can miss module discovery rules, exposed packages, or annotation metadata that Spring Modulith has already processed.

## 7. Notes on Reading and Managing Metadata

1. **Place annotations in the right locations.** `@Modulithic` belongs on the application class; `@ApplicationModule` belongs in the module's `package-info.java`; `@NamedInterface` belongs on an exposed sub-package.
2. **Use stable names.** Choose consistent `systemName` and module names so reports, documentation, and internal tools can reference them reliably.
3. **Distinguish identifier names from display names.** Module names used for lookups and dependency references must stay consistent; `displayName` is intended for human readers.
4. **Declare dependencies accurately.** `allowedDependencies` expresses architectural policy. Do not add every module to the list just to make the check pass.
5. **Keep public APIs small.** Named interfaces should only contain contracts meant to be shared. Do not expose implementation or repository packages just because another module needs access to them.
6. **Verify after metadata changes.** Run `ApplicationModules.of(ShopApplication.class).verify()` to confirm the model and dependency rules remain valid.

## 8. Practice Exercise

Given a sales application with the `order`, `inventory`, and `customer` modules, perform the following steps:

1. Declare `@Modulithic(systemName = "shop")` on `ShopApplication`.
2. Place `@ApplicationModule(displayName = "Order Management", allowedDependencies = "inventory")` in `com.acme.shop.order/package-info.java`.
3. Declare the `spi` named interface in `com.acme.shop.inventory.spi`.
4. Create `ApplicationModules` from `ShopApplication.class` and read the system name.
5. Iterate through the module list, printing the name, base package, and display name.
6. Look up the `order` module using `getModuleByName("order")`.
7. Run `verify()` and try adding a disallowed dependency to observe the verification output.
8. Write a short report listing the system name and the discovered modules.

After the exercise, explain how application-level metadata differs from module-level metadata, and why `allowedDependencies` helps maintain architectural boundaries.

## 9. Takeaways

- `ApplicationModules.of(ShopApplication.class)` creates the application module model from the application class.
- `@Modulithic(systemName = "shop")` declares an application-wide identifier name; it can be read from the model via `getSystemName()`.
- `@ApplicationModule` describes a module's metadata, such as its display name and allowed dependencies.
- `@NamedInterface` exposes a sub-package as a named API part.
- You can iterate over modules, look them up by name, and use `verify()` to check architectural rules.
- Prefer using the Spring Modulith model as the data source for architectural reports instead of inferring modules from directory structure yourself.

Once you understand how to read the system name and metadata, you can build tools to observe the application-wide structure, check dependency rules, and maintain a modular monolith along clearly declared boundaries.
