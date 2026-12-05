# Checking Which Named Interface a Type Belongs To

When an application module exposes multiple API groups, looking at the package name alone is sometimes not enough to determine which contract a type belongs to. Spring Modulith models these groups using `NamedInterface`. You can use the `ApplicationModules` model to locate the module that owns a type, then inspect each named interface to check whether it contains that type.

Keep in mind that **a named interface is a group of types in an application module's architectural contract**. It does not necessarily mean a Java `interface`. A group can be formed from a package marked with `@NamedInterface`, or from types marked with the same name.

## 1. Each module has a default interface and explicit named interfaces

Suppose an application has an `inventory` module:

```text
com.example.shop.inventory
├── StockAvailability.java
├── api
│   ├── package-info.java
│   └── StockReservation.java
├── spi
│   └── ReservationPolicy.java
└── internal
    └── StockRepository.java
```

By default convention:

- Types located directly in the base package `com.example.shop.inventory` belong to the module's **unnamed interface** (default interface).
- The `api` package can be exposed as a named interface named `api`.
- The `ReservationPolicy` type can be placed into a named interface named `spi` via an annotation placed directly on the type.
- The `internal` package is not exposed if there is no corresponding named interface declaration.

For example, `inventory/api/package-info.java` declares:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

And a type can be attached to a named interface in another way:

```java
package com.example.shop.inventory.spi;

@org.springframework.modulith.NamedInterface("spi")
public interface ReservationPolicy {

    boolean canReserve(String sku, int quantity);
}
```

In the first case, the package annotation places types in the `api` package into the `api` named interface. In the second case, the annotation on the type places `ReservationPolicy` into the `spi` named interface. Types marked with the same name are grouped into the same named interface of the module.

## 2. Find the owning module first

To know which named interface a type belongs to, first identify the application module that contains the type. `ApplicationModules.getModuleByType(Class<?>)` returns an `Optional<ApplicationModule>` corresponding to the module owning the type.

```java
import com.example.shop.ShopApplication;
import com.example.shop.inventory.api.StockReservation;
import java.util.Optional;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

Optional<ApplicationModule> owner =
        modules.getModuleByType(StockReservation.class);
```

If `owner` is empty, Spring Modulith did not find an application module containing the type in the current model. Check the type's package, the application root package, and the module detection strategy. A type outside module scope cannot be concluded to belong to a module's named interface.

If the module is found, you can read the named interfaces exposed by the module using `ApplicationModule.getNamedInterfaces()`.

## 3. Use NamedInterface.contains(Class<?>) for exact identification

The `NamedInterface` API provides `contains(Class<?>)`. A reliable approach is to stream the owning module's interfaces and filter for those containing the exact type being checked:

```java
import com.example.shop.ShopApplication;
import com.example.shop.inventory.api.StockReservation;
import java.util.List;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.NamedInterface;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
Class<?> candidateType = StockReservation.class;

ApplicationModule owner = modules.getModuleByType(candidateType)
        .orElseThrow(() -> new IllegalArgumentException(
                "Type does not belong to any application module"));

List<NamedInterface> matches = owner.getNamedInterfaces().stream()
        .filter(namedInterface -> namedInterface.contains(candidateType))
        .toList();

System.out.println("Module: " + owner.getName());

if (matches.isEmpty()) {
    System.out.println("Type does not belong to any exposed named interface.");
} else {
    for (NamedInterface namedInterface : matches) {
        String name = namedInterface.isUnnamed()
                ? "unnamed (default interface)"
                : namedInterface.getName();

        System.out.println("Named interface: " + name);
    }
}
```

The code snippet performs three steps:

1. `getModuleByType(candidateType)` finds the module owning the type.
2. `getNamedInterfaces().stream()` retrieves that module's named interfaces.
3. `contains(candidateType)` checks whether the type is inside each interface.

`isUnnamed()` distinguishes the default interface from explicitly declared named interfaces. For the default interface, do not infer a technical name from the module's display name; check using `isUnnamed()`.

## 4. Interpreting the results

Suppose the `inventory` module has three API groups:

| Type to check | Declaration location | Expected result |
|---|---|---|
| `StockAvailability` | Directly in `com.example.shop.inventory` | Unnamed interface (default) |
| `StockReservation` | In package marked `@NamedInterface("api")` | Named interface `api` |
| `ReservationPolicy` | Marked `@NamedInterface("spi")` on the type | Named interface `spi` |
| `StockRepository` | In `inventory.internal`, no public annotation | Does not belong to any exposed named interface |

The last two cases must be distinguished carefully: a type can belong to a module while still being internal. If `getModuleByType()` finds the module yet `matches` is empty, that usually indicates the type is not yet in any named interface exposed by the module. It does not mean the type does not exist or does not belong to the module.

If `getModuleByType()` does not find the module, check whether the type lies outside the application root package, in an undiscovered package, or excluded from the model by discovery configuration.

Normally, a type is expected to belong to a single named interface. If the `matches` list has multiple elements, inspect how packages and types are marked as well as any custom named interface detection strategy; do not simply pick the first element and ignore the remaining results.

## 5. Using the result to declare allowedDependencies

When another module needs to use a type belonging to a named interface, the dependency name must point to the right module and named interface. For example, if `orders` needs to use `StockReservation` in `inventory::api`, you can declare it in `orders`'s `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.orders;
```

The `moduleName::namedInterfaceName` syntax specifies the exact contract that the calling module is allowed to use. If the type resides in `inventory`'s unnamed interface, the dependency can be declared using the module name `inventory`.

Checking the type beforehand avoids mistakenly declaring `inventory::api` when the type actually lives in the default interface, or granting access to the entire module when the caller only needs one specific API group.

## 6. Verifying named interfaces in architecture tests

You can turn expectations about API placement into a test to catch when someone moves a type or changes an annotation:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.inventory.api.StockReservation;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class NamedInterfaceTests {

    @Test
    void stockReservationBelongsToInventoryApi() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule inventory = modules.getModuleByType(StockReservation.class)
                .orElseThrow();

        boolean exposedThroughApi = inventory.getNamedInterfaces().stream()
                .anyMatch(namedInterface ->
                        namedInterface.isNamed()
                                && namedInterface.getName().equals("api")
                                && namedInterface.contains(StockReservation.class));

        assertTrue(exposedThroughApi);
    }
}
```

This test simultaneously verifies that the type belongs to the `inventory` module, the interface is named `api`, and that interface actually contains the type. If you only check `getName()` without calling `contains()`, you only know the module has an interface named `api`, not whether the type in question belongs to it.

## 7. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| A named interface is always a Java `interface` | It is an exposed group of types in a module; it can be formed from a package or annotated types |
| Every sub-package is automatically a named interface | Sub-packages are internal by default until exposed via an appropriate mechanism |
| Types in the root package belong to a named interface named `api` | Types in the base package belong to the unnamed interface by default |
| Looking at the package name alone is enough to know which interface a type belongs to | Use `NamedInterface.contains(Class<?>)` to check membership of the type itself |
| Finding no named interface means the type does not belong to any module | The type can belong to a module while still being internal |

Start with `getModuleByType()`, then check `getNamedInterfaces()` and `contains()`. This approach clearly tells you which module a type belongs to, which named interface exposes it, or whether it remains an internal detail that should stay encapsulated.

Reference API documentation: [ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html), [NamedInterfaces](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html), and [NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html).
