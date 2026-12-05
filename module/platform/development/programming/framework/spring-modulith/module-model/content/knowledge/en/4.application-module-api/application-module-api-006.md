# Looking Up a Type by Simple Name or Fully Qualified Name

When building architecture check tools or reports for a Spring Modulith application, sometimes you only have the name of a Java type and need to know which application module it belongs to. `ApplicationModules` provides the `getModuleByType(String)` method to look up a module by a type's simple name or fully qualified name. Once you know the module, `ApplicationModule.getType(String)` can find that exact type within the module's scope.

These two methods let tooling work with the module model without manually parsing package strings. Lookup results are represented with `Optional`, so the program can explicitly handle both found and not-found cases.

## 1. Preparing the Application Module Model

Before performing lookups, create `ApplicationModules` from the Spring Boot application class or the application's root package. For example, suppose a sales application has the main class `ShopApplication`:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Suppose the `order` module has a type named `OrderManagement`:

```java
package com.acme.shop.order;

public class OrderManagement {

    public void placeOrder(String orderId) {
        // Orchestrate order placement logic.
    }
}
```

With the default package structure, `com.acme.shop.order` is the module base package of the `order` module. You can then create the model:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules` discovers modules from the provided starting point. Type lookup methods only operate on types belonging to this discovered model; they are not search utilities for every class on the entire JVM classpath.

## 2. Finding a Module by Simple Name

If you know the class name without specifying the package, pass the simple name to `getModuleByType(String)`:

```java
import java.util.Optional;
import org.springframework.modulith.core.ApplicationModule;

Optional<ApplicationModule> result = modules.getModuleByType("OrderManagement");

result.ifPresentOrElse(
        module -> System.out.println("Type belongs to module: " + module.getName()),
        () -> System.out.println("Type OrderManagement not found")
);
```

The method returns `Optional<ApplicationModule>`:

- If the type is found in the model, the `Optional` contains the module that owns that type.
- If not found, the `Optional` is empty.

A simple name is suitable when the type is well known and unambiguous within the application scope. If multiple packages contain types with the same simple name, prefer the fully qualified name to pinpoint the exact type you want.

## 3. Finding a Module by Fully Qualified Name

A fully-qualified name (FQCN) includes the package and the type name. For `OrderManagement`, the fully qualified name is `com.acme.shop.order.OrderManagement`:

```java
Optional<ApplicationModule> result = modules.getModuleByType(
        "com.acme.shop.order.OrderManagement"
);

ApplicationModule orderModule = result.orElseThrow(
        () -> new IllegalArgumentException("OrderManagement not found in the model")
);

System.out.println(orderModule.getName());
```

Looking up by FQCN is useful when:

- Multiple modules have types with the same simple name, such as `OrderMapper` in `order` and `OrderMapper` in `reporting`.
- A tool receives input from configuration files, logs, or metadata that already contain the fully qualified name.
- You need stable, unambiguous results when packages are reorganized.

The fully qualified name must match the package and type name in the model. Misspelling the package or class name will result in a not-found outcome.

## 4. Using the Class<?> Overload

When the program can already reference the class at compile time, use the overload taking `Class<?>`:

```java
Optional<ApplicationModule> result = modules.getModuleByType(OrderManagement.class);

result.ifPresent(module ->
        System.out.println(OrderManagement.class.getName() + " belongs to " + module.getName())
);
```

This approach has the advantage that the compiler checks the type name, avoiding typos in string literals. It is usually the right choice when writing application code or tests that can directly import the type being looked up.

The three common call styles can be compared as follows:

| Lookup Method | Example | Result Type |
|---|---|---|
| Simple name | `getModuleByType("OrderManagement")` | `Optional<ApplicationModule>` |
| Fully qualified name | `getModuleByType("com.acme.shop.order.OrderManagement")` | `Optional<ApplicationModule>` |
| Class object | `getModuleByType(OrderManagement.class)` | `Optional<ApplicationModule>` |

The two `String` overloads accept either a simple name or an FQCN. The `Class<?>` overload is suitable when the type is already available in source code and you want compile-time type checking.

## 5. Finding a Type Inside a Known Module

Sometimes you already know the module to inspect and just want to find a type within that module's scope. `ApplicationModule.getType(String)` returns an `Optional<JavaClass>` for a type's simple name or fully qualified name.

```java
import com.tngtech.archunit.core.domain.JavaClass;
import java.util.Optional;
import org.springframework.modulith.core.ApplicationModule;

ApplicationModule orderModule = modules.getModuleByName("order")
        .orElseThrow(() -> new IllegalArgumentException("Module order not found"));

Optional<JavaClass> simpleNameResult = orderModule.getType("OrderManagement");
Optional<JavaClass> qualifiedNameResult = orderModule.getType(
        "com.acme.shop.order.OrderManagement"
);

simpleNameResult.ifPresent(type -> System.out.println(type.getName()));
```

There are two separate lookup steps here:

1. `modules.getModuleByName("order")` finds the module by its module identifier name.
2. `orderModule.getType("OrderManagement")` finds the type inside the selected module.

The `JavaClass` type is ArchUnit's type model used by Spring Modulith when analyzing source code. It is not `java.lang.Class`. When you only need to determine which module contains a class already available in source code, `getModuleByType(OrderManagement.class)` is typically more direct.

## 6. Handling Optional Results Safely

The lookup methods return `Optional` to indicate that a result may not exist. Avoid calling `.get()` immediately without checking, as an empty result will throw `NoSuchElementException`.

You can choose the handling style based on your needs:

```java
// Case where the type must exist in the model.
ApplicationModule module = modules.getModuleByType("OrderManagement")
        .orElseThrow(() -> new IllegalStateException("OrderManagement does not belong to any module"));

// Case where the type is only optional information.
modules.getModuleByType("LegacyOrderAdapter")
        .ifPresent(moduleFound -> System.out.println(moduleFound.getName()));

// Case where a fallback value is desired.
String moduleName = modules.getModuleByType("OrderManagement")
        .map(ApplicationModule::getName)
        .orElse("unknown");
```

Choose the handling strategy that matches the business intent. If the type is required to exist, `orElseThrow` surfaces the error near the lookup site with a specific message. If the type may be absent, `ifPresent` or `orElse` allows processing to continue intentionally.

## 7. Looking Up a Type Does Not Mean Exposing an API

`getModuleByType(...)` answers which module a type belongs to. That result does not establish that other modules are allowed to depend on that type.

For example, both of the following types can be found in the model:

```text
com.acme.shop.inventory
├── StockAvailability.java
└── internal
    └── StockRepository.java
```

`StockAvailability` resides in the module base package and can serve as part of the default public API. `StockRepository` resides in the `internal` subpackage, which is an internal implementation detail. Being able to look up `StockRepository` only confirms that Spring Modulith knows the type belongs to the `inventory` module; it does not turn that type into an exposed API.

When designing inter-module dependencies, also check public API rules and named interfaces. Use `ApplicationModules.verify()` to detect invalid architectural dependencies across the entire model.

## 8. Practice Exercise

Suppose the `com.acme.shop` application has the modules `order`, `inventory`, and `reporting`. Both `order` and `reporting` have an `OrderMapper` type in their respective packages.

1. Create `ApplicationModules` from `ShopApplication.class`.
2. Look up `OrderManagement` by simple name and print the returned module name.
3. Look up `OrderManagement` by the FQCN `com.acme.shop.order.OrderManagement`.
4. Look up the same type using `OrderManagement.class`.
5. Look up `OrderMapper` by simple name, then try using an FQCN to specify the type belonging to the desired module.
6. Retrieve the `order` module with `getModuleByName("order")`, then call `getType("OrderManagement")`.
7. Try looking up a nonexistent type and handle the `Optional.empty()` result.
8. Look up a type inside an `internal` package; explain why finding the type does not mean it is a public API.

After the exercise, explain the difference between a module name, a type's simple name, an FQCN, and `Class<?>`, as well as why you should use an FQCN when a simple name is not sufficient to identify a type.

## 9. Key Takeaways

- `ApplicationModules.getModuleByType(String)` finds the module containing a type by simple name or fully qualified name and returns `Optional<ApplicationModule>`.
- `ApplicationModules.getModuleByType(Class<?>)` finds the module from a `Class` object known at compile time.
- `ApplicationModule.getType(String)` finds a `JavaClass` inside an already known module, also supporting a simple name or FQCN.
- Use the fully qualified name when you need to specify the package explicitly, especially if types share the same simple name.
- Always handle empty `Optional` results; never call `.get()` without checking.
- Being able to look up a type does not mean the type is exposed as an API. Continue checking module boundaries and dependency rules.

Official API reference: [ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html) and [ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html).
