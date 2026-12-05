# Inspecting Discovered Modules with ApplicationModules

After organizing packages for a modular monolith, you need to know which application modules Spring Modulith has recognized. `ApplicationModules` is the starting point for constructing the model from the application's root package, iterating over the list of discovered modules, and reading details such as module name, display name, base package, and named interfaces.

Inspecting the module list helps catch unintended package structures early. For example, a technical package like `service` or `repository` accidentally placed directly beneath the application root may be recognized as its own module. Conversely, a business module placed outside the root package scope may be missing from the model.

## 1. Building the Model from the Application Root Package

Suppose the Spring Boot startup class resides in the package `com.example.shop`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

You build the module model by passing the startup class to `ApplicationModules.of(...)`:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Spring Modulith uses the package of the passed class as the application root package to discover modules beneath it. Under the default organization, direct sub-packages of the root package are the application modules.

Example package tree:

```text
com.example.shop                  # Application root package
├── ShopApplication.java
├── catalog                        # Application module
│   ├── ProductCatalog.java
│   └── internal
├── orders                         # Application module
│   ├── OrderManagement.java
│   └── internal
└── inventory                      # Application module
    ├── StockAvailability.java
    └── internal
```

In this example, the expected model has three application modules: `catalog`, `orders`, and `inventory`. Deeper sub-packages like `orders.internal` belong to the scope of the `orders` module and do not automatically become sibling modules.

## 2. Iterating Over the List of Discovered Modules

`ApplicationModules` lets you iterate over the `ApplicationModule` instances in the model. You can print the module name, display name, and base package to inspect discovery results:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

for (ApplicationModule module : modules) {
    System.out.printf(
            "name=%s, displayName=%s, basePackage=%s%n",
            module.getName(),
            module.getDisplayName(),
            module.getBasePackage().getName());
}
```

These three pieces of information have distinct meanings:

- `getName()` returns the technical name used to identify the module in the model and in dependency declarations.
- `getDisplayName()` returns a human-friendly name for documentation or reporting.
- `getBasePackage().getName()` indicates the root package owned by the module.

For example, a module might have the technical name `orders`, display name `Order Management`, and base package `com.example.shop.orders`. Do not use the display name instead of the technical name when declaring `allowedDependencies`.

## 3. Reading Each Module's Named Interfaces

In addition to its base package, each module can expose named interfaces. `ApplicationModule.getNamedInterfaces()` returns the collection of named interfaces belonging to that module. You can iterate over them to see which API groups the module exposes:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

for (ApplicationModule module : modules) {
    System.out.println("Module: " + module.getName());

    module.getNamedInterfaces().stream().forEach(namedInterface -> {
        String name = namedInterface.isUnnamed()
                ? "unnamed (default interface)"
                : namedInterface.getName();

        System.out.println("  Interface: " + name);
    });
}
```

A named interface can be declared via `@NamedInterface` on a package or type. Types directly in the base package belong to the default unnamed interface. For the `inventory` module, the output might show the default interface along with named interfaces such as `api` or `reservation`.

Reading this list helps verify whether annotations were placed on the right packages and whether the module exposes the intended contract groups. If a type needs to be used by callers but only appears in an internal package, review its package location and named interface declaration.

## 4. Determining Which Module Owns a Specific Type

When you know a specific type, you can ask the model which module owns that type using `getModuleByType(Class<?>)`:

```java
package com.example.shop;

import com.example.shop.orders.OrderManagement;
import com.example.shop.inventory.api.StockReservation;
import java.util.Optional;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

Optional<ApplicationModule> owner =
        modules.getModuleByType(OrderManagement.class);

owner.ifPresentOrElse(
        module -> System.out.println("Owner: " + module.getName()),
        () -> System.out.println("Type does not belong to a detected module"));
```

If `owner` has a value, the type belongs to the corresponding module in the model. If the result is empty, check the type's package, the application root package, and the discovery structure. A type located directly in the application root package or outside the module scope may not be assigned to any application module.

After finding the owning module, you can check which named interface contains the type using `contains(Class<?>)`:

```java
ApplicationModule module = modules.getModuleByType(StockReservation.class)
        .orElseThrow();

module.getNamedInterfaces().stream()
        .filter(namedInterface -> namedInterface.contains(StockReservation.class))
        .forEach(namedInterface -> System.out.println(namedInterface.getName()));
```

If the type belongs to the unnamed interface, you can use `isUnnamed()` to identify that case. If no named interface contains the type, the type may be an internal detail of the module.

## 5. Distinguishing Discovery from Verification

Building `ApplicationModules` and iterating over modules answers the question: **Which modules did Spring Modulith detect?** This does not yet prove that the modules comply with all architectural rules.

To check dependencies, internal packages, and module rules, call `verify()`:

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

The two steps can yield different outcomes:

| Operation | What Is Checked |
|---|---|
| `ApplicationModules.of(ShopApplication.class)` | Builds the model and discovers modules from the root package |
| Iterating `ApplicationModules` | Inspects modules, base packages, display names, and named interfaces |
| `getModuleByType(...)` | Finds the module owning a type |
| `verify()` | Checks architectural rules such as dependencies, cycles, and internal package access |

A module can be detected properly yet still have invalid dependencies. For example, both `orders` and `catalog` appear in the list, yet `orders` directly imports a type in `catalog.internal`. Successful discovery does not make that reference valid; `verify()` is what checks boundary violations.

## 6. Putting Module Observation into Tests

You can verify that an important type is assigned to the expected module:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.orders.OrderManagement;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void orderManagementBelongsToOrdersModule() {
        var owner = modules.getModuleByType(OrderManagement.class);

        assertTrue(owner.isPresent());
        assertEquals("orders", owner.orElseThrow().getName());
    }

    @Test
    void verifiesModuleRules() {
        modules.verify();
    }
}
```

The first test confirms that `OrderManagement` belongs to the module with technical name `orders`. The second test confirms the architectural rules enforced by Spring Modulith. You can add named interface checks if a module's public API is a critical part of its contract.

## 7. Signs That Discovery Does Not Match Intent

| Observed Result | Cause to Investigate |
|---|---|
| Modules `controller`, `service`, or `repository` appear | Technical packages are sitting directly beneath the application root package |
| The `orders` module is missing | The `orders` package may lie outside the application root package or the wrong anchor class was chosen |
| A business type has no owning module | The type may reside directly in the application root package or outside the discovery scope |
| Module has the right base package, but expected API is missing | Check the root package, sub-packages, and `@NamedInterface` declarations |
| Modules are detected, yet `verify()` fails | Invalid dependencies, cycles, or internal package accesses may exist |

When encountering unexpected results, revisit the package tree before adding annotations. Ensure the application root package is a common ancestor of the modules, direct sub-packages reflect business capabilities, and sub-packages accurately represent APIs or implementations.

## 8. Verification Workflow in a Project

When starting a module model or after changing packages, you can follow this sequence:

1. Select the startup class located in the application root package.
2. Build the model using `ApplicationModules.of(ShopApplication.class)`.
3. Iterate through modules to inspect `getName()`, `getDisplayName()`, and `getBasePackage()`.
4. Iterate through `getNamedInterfaces()` to verify exposed API groups.
5. Use `getModuleByType()` to confirm key types belong to the right modules.
6. Call `verify()` in an architectural test to safeguard dependency rules.

By embedding these steps into automated tests, the team can catch misplaced packages, missing modules, or unintentionally exposed APIs early. `ApplicationModules` thus serves both as a tool for observing the module model and as the foundation for building architectural tests in a modular monolith.
