# withinRootPackages and Identifying Types in a Root Package

When inspecting a Java type in a Spring Modulith application, you often need to answer two different questions: does that type reside directly in the root package of an application module, and which application module owns that type? These two questions look similar, but they do not have the same meaning.

`ApplicationModules` provides APIs to query the discovered module model. Among them, `withinRootPackages(String className)` checks whether a type resides directly in one of the modules' root packages, while `getModuleByType(…)` finds the module containing that type. Understanding the distinction clearly helps avoid confusing a type's package location, API accessibility, and module ownership.

## 1. Creating the ApplicationModules Model

`ApplicationModules` is an in-memory model describing the application modules that Spring Modulith detects from the application's package structure and configuration. You typically initialize the model using the Spring Boot application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

In a test or architectural verification tool, create the model as follows:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Under the default detection strategy, each direct sub-package of the package containing `ShopApplication` is treated as an application module. For example:

```text
com.acme.shop                         // package of ShopApplication
├── ShopApplication.java
├── order                             // application module: order
│   ├── OrderManagement.java
│   ├── OrderId.java
│   └── internal
│       └── OrderRepository.java
├── inventory                         // application module: inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── customer                          // application module: customer
    └── CustomerManagement.java
```

In this example, `com.acme.shop` is the application's base package. The packages `com.acme.shop.order`, `com.acme.shop.inventory`, and `com.acme.shop.customer` are the root packages (or base packages) of each module. `com.acme.shop.order.internal` is a sub-package belonging to the `order` module; it does not automatically become a separate application module.

You can print the model to inspect the discovered modules:

```java
modules.forEach(System.out::println);
```

The generated model depends on the application class's package, the module detection strategy, and customizations such as `@Modulithic`. Therefore, subsequent queries reflect the exact model you created, not an arbitrary scan of every package on the classpath.

## 2. Distinguishing the Application Root Package and Module Root Packages

The term "root package" often causes confusion because there are two different levels:

| Concept | Example | Role |
| --- | --- | --- |
| Application base package | `com.acme.shop` | Package containing the `@SpringBootApplication` class, serving as the starting point for default module detection |
| Module root package | `com.acme.shop.order` | Base package of the `order` module; public types in this package form the default API of a closed module |
| Module sub-package | `com.acme.shop.order.internal` | Contains internal implementation by default |

Therefore, when saying a type resides in a module's root package, you are referring to that module's base package, such as `com.acme.shop.order`. You are not saying that the type resides in the entire application's base package `com.acme.shop`.

For a closed module, Spring Modulith treats public types in the module's base package as the default API. Sub-packages are treated as internal unless explicitly exposed via a Named Interface or appropriate module configuration. Java may still allow importing a `public` class from a sub-package, but that does not make such access architecturally valid.

## 3. What Does `withinRootPackages(String className)` Check?

`withinRootPackages` is an instance method on `ApplicationModules` with the signature:

```java
boolean withinRootPackages(String className)
```

The method takes the name of a Java type and returns `true` if that type resides directly in one of the root packages of the modules in the model. Sub-packages are not counted.

Suppose there are two classes:

```java
package com.acme.shop.order;

public class OrderManagement {
}
```

```java
package com.acme.shop.order.internal;

public class OrderRepository {
}
```

You can check using the fully qualified name of each type:

```java
boolean managementAtRoot = modules.withinRootPackages(
        OrderManagement.class.getName()
);

boolean repositoryAtRoot = modules.withinRootPackages(
        OrderRepository.class.getName()
);
```

Corresponding results:

| Type | Package of Type | Result | Reason |
| --- | --- | --- | --- |
| `OrderManagement` | `com.acme.shop.order` | `true` | Resides directly in the root package of `order` |
| `OrderRepository` | `com.acme.shop.order.internal` | `false` | Resides in the `internal` sub-package, not directly in the root package |
| `InventoryManagement` | `com.acme.shop.inventory` | `true` | Resides directly in the root package of `inventory` |

This method is a package location check. It does not accept `Class<?>` — it accepts `String className`; using `SomeType.class.getName()` helps avoid typos in the fully qualified name. The argument must be a type name, not just a package name like `com.acme.shop.order`.

The key point is that `false` does not mean the type does not belong to the application or does not belong to any module. It only means the type does not reside directly in a module's root package.

## 4. `getModuleByType(…)` Identifies the Module Owning a Type

If the question is "Which module does this type belong to?", use `getModuleByType(…)`. The method has overloads accepting `Class<?>`, ArchUnit `JavaClass`, or a type name:

```java
import java.util.Optional;
import org.springframework.modulith.core.ApplicationModule;

Optional<ApplicationModule> owner = modules.getModuleByType(
        OrderRepository.class
);
```

In this example, `OrderRepository` resides in `com.acme.shop.order.internal`, yet the module owning it is still `order`. Thus, `getModuleByType(OrderRepository.class)` can return the `order` module while `withinRootPackages(OrderRepository.class.getName())` returns `false`.

You can compare the APIs as follows:

| API | Question Answered | Type in `order.internal` |
| --- | --- | --- |
| `withinRootPackages(className)` | Does the type reside directly in a module's root package? | `false` |
| `getModuleByType(type)` | Which module contains this type? | Module `order` |
| `contains(type)` | Is the type included in this `ApplicationModules` model? | `true` if the type is included in the model |

`getModuleByType` returns `Optional<ApplicationModule>` because no module containing the queried type may be found. Handle the absent case rather than assuming every type on the classpath belongs to an application module:

```java
modules.getModuleByType(OrderManagement.class)
        .ifPresent(module -> System.out.println(module));
```

When you only have a type name, you can use the overload accepting a `String`. A fully qualified name is usually clearer than a simple name, especially when an application has multiple classes with the same simple name:

```java
Optional<ApplicationModule> owner = modules.getModuleByType(
        "com.acme.shop.order.OrderManagement"
);
```

If you want to look up a module from a package instead of a type, use `getModuleForPackage(String name)`:

```java
Optional<ApplicationModule> owner = modules.getModuleForPackage(
        "com.acme.shop.order.internal"
);
```

## 5. The Root Package Is Not Equivalent to the Entire Public API

In the default closed module model, the module's base package is the API package. However, a module can expose additional sub-packages using a Named Interface.

For example, `order` wants to expose events for other modules to consume:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

The `OrderPlaced` type in `com.acme.shop.order.events` can be part of the exposed API of the `order` module. However, it still resides in the `events` sub-package, not directly in the `com.acme.shop.order` root package.

Therefore:

```java
modules.withinRootPackages(OrderManagement.class.getName());
// true: OrderManagement resides in com.acme.shop.order

modules.withinRootPackages(OrderPlaced.class.getName());
// false: OrderPlaced resides in com.acme.shop.order.events
```

This is important to remember when using this method to classify types: **`withinRootPackages` is not a complete check of whether a type belongs to the public API.** It only checks whether the type resides directly in a root package. A type belonging to a Named Interface can still be part of the public API even when the result is `false`.

Similarly, a `true` result does not check the class's `public` modifier. A package-private class can also be placed directly in a root package; Java visibility and package location are two separate properties. To determine actual accessibility, you need to consider both the type's visibility and the architectural rules enforced by Spring Modulith.

## 6. Combining Queries to Verify Structure

In an architecture test, you can combine `withinRootPackages`, `getModuleByType`, and `contains` to express clear assertions:

```java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.acme.shop.order.OrderManagement;
import com.acme.shop.order.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleLookupTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void distinguishesModuleRootTypesFromInternalTypes() {
        assertTrue(modules.withinRootPackages(
                OrderManagement.class.getName()
        ));

        assertFalse(modules.withinRootPackages(
                OrderRepository.class.getName()
        ));

        assertTrue(modules.contains(OrderRepository.class));
        assertTrue(modules.getModuleByType(OrderRepository.class).isPresent());
    }
}
```

The test above demonstrates an important point: `OrderRepository` does not reside directly in the root package, yet it still belongs to the `order` module. If you rely solely on `withinRootPackages` to conclude whether a type belongs to a module, you will misclassify implementation classes in sub-packages.

When you need to inspect all root packages recognized by the model, the current API also provides `getRootPackages()`:

```java
modules.getRootPackages().forEach(System.out::println);
```

The result helps compare the actual base packages against the expected structure. In applications with advanced module configurations or multiple root packages, this is a useful way to understand the scope the model is inspecting.

## 7. When Should Each API Be Used?

Choose the API that matches the architectural question you need to answer:

| Goal | Appropriate API |
| --- | --- |
| Determine whether a type resides directly in a module's root package | `withinRootPackages(type.getName())` |
| Determine which module contains a type | `getModuleByType(type)` |
| Check whether a type is in the created module model | `contains(type)` |
| Determine which module contains a package | `getModuleForPackage(packageName)` |
| List the root packages of the model | `getRootPackages()` |
| Check architectural rules across the entire model | `verify()` |

`withinRootPackages` is appropriate when you need to distinguish types declared directly in the default API package from types in sub-packages. `getModuleByType` is appropriate when you need to look up the module owning a type, including types in internal implementation packages. `verify()` is appropriate when you want Spring Modulith to enforce configured dependency and encapsulation rules.

Do not use `withinRootPackages` as a filter to select modules when initializing `ApplicationModules`. This method does not change the module detection strategy and does not restrict package scanning; it only answers a question about a type's location within an already created model. Selecting the application base package, adding detection packages, or changing the detection strategy belongs to other configuration APIs.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| A module's root package is the package containing `@SpringBootApplication`. | The package containing the application class is the application root; each module has its own root/base package, usually a direct sub-package of the application root. |
| `withinRootPackages` accepts a package name. | The parameter is a type name (`className`); pass `SomeType.class.getName()`. |
| A `false` result means the type does not belong to any module. | A type in a sub-package can still belong to a module; use `getModuleByType` to look up the owning module. |
| A `false` result means the type is not part of the API. | A Named Interface can expose types in a sub-package even though `withinRootPackages` returns `false`. |
| A `true` result guarantees the type is `public`. | The method checks package location, not Java visibility. |
| `withinRootPackages` changes the module detection scope. | It is a boolean query on an already built model; module detection configuration lives in other APIs and settings. |

## 9. Takeaways

`ApplicationModules` lets you view an application as a model of modules rather than just a collection of packages. In that model, each module's root package is its base package, where the default API lives; sub-packages contain internal implementations or separately exposed Named Interfaces.

`withinRootPackages(String className)` only determines whether a type resides directly in a root package. `getModuleByType(…)` answers which module a type belongs to, even when the type resides in a sub-package. The two methods complement each other and should not be used interchangeably.

When reading a type, keep three things separate: which package the type resides in, which module owns it, and whether the type is exposed as an API. Distinguishing these three questions helps design accurate architecture tests and keep modular monolith boundaries clear.

## References

- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
