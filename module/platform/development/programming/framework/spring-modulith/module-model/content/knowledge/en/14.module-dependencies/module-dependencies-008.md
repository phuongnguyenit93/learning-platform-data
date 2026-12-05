# Inspecting Dependency Origins via the API Model

When Spring Modulith detects a dependency relationship between two application modules, we often need to know three additional things: **which type in the source module creates the dependency, which type in the target module is referenced, and what kind of dependency it is**. Simply looking at an `orders → inventory` diagram shows the module-level dependency direction, but is not enough to pinpoint the class that needs review.

Spring Modulith provides `ApplicationModule`, `ApplicationModuleDependencies`, and `ApplicationModuleDependency` to query this model. Among them, `ApplicationModuleDependency` is the most important object when inspecting the origin of each dependency: it provides the source type, target type, target module, and dependency type.

## 1. Starting from ApplicationModules

Suppose an e-commerce application has two modules:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       └── StockService.java
└── orders
    └── internal
        └── OrderService.java
```

The `orders` module uses the stock-checking capability exposed by `inventory`:

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

```java
package com.example.shop.orders.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability stockAvailability;

    public OrderService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public void validate(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock in inventory");
        }
    }
}
```

First, build the module model from the Spring Boot application class:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Then find the module owning the source type. `getModuleByType(Class<?>)` returns an `Optional<ApplicationModule>`:

```java
ApplicationModule orders = modules.getModuleByType(OrderService.class)
        .orElseThrow(() -> new IllegalStateException(
                "Module containing OrderService not found"));
```

We have identified the source module `orders`. The next step is retrieving the dependencies this module actually has.

## 2. Distinguishing declared dependencies from materialized dependencies

Spring Modulith models two different perspectives:

- **Allowed dependencies:** modules that the source module is permitted to depend on by configuration, such as `allowedDependencies` in `@ApplicationModule` or modules declared as shared.
- **Materialized dependencies:** actual dependency relationships detected from types in the source code.

You can read the allow-list using `getAllowedDependencies(modules)` and read actual dependencies using `getDirectDependencies(modules)`:

```java
var allowed = orders.getAllowedDependencies(modules);
var actual = orders.getDirectDependencies(modules);

System.out.println("Allowed dependencies:");
allowed.forEach(System.out::println);

System.out.println("Actual direct dependencies:");
actual.uniqueModules().forEach(module ->
        System.out.println(module.getDisplayName()));
```

The two lists answer two different questions. A module may be permitted for use while no code currently references it. Conversely, an actual dependency on a module that has not been allowed can be the reason `verify()` reports a violation.

If a module does not declare an explicit allow-list, do not interpret an empty declared list as a conclusion that the module is forbidden from depending on any module. Distinguish the case where no restriction is declared from the case where an allow-list exists but does not include the target module.

Therefore, when investigating dependencies, examine both the declared policy and the detected relationships. Do not conclude that a dependency exists merely because it appears in the allow-list.

## 3. Retrieving a module's direct dependencies

`ApplicationModule.getDirectDependencies(ApplicationModules, DependencyType...)` returns the direct dependencies of the current module. The result has type `ApplicationModuleDependencies`.

```java
import org.springframework.modulith.core.ApplicationModuleDependencies;

ApplicationModuleDependencies dependencies = orders.getDirectDependencies(modules);

dependencies.stream().forEach(System.out::println);
```

`ApplicationModuleDependencies` is the collection of dependencies detected by Spring Modulith. Some commonly used methods:

| API | Purpose |
|---|---|
| `stream()` | Iterate over each `ApplicationModuleDependency` to inspect specific sources and targets |
| `uniqueModules()` | Retrieve unique target modules, deduplicating repeated modules |
| `contains(ApplicationModule)` | Check whether a dependency exists on the given module |
| `containsModuleNamed(String)` | Check whether a dependency exists on a module with the corresponding name |
| `contains(String)` | Check whether a dependency exists on a type by its fully qualified name |
| `withType(DependencyType)` | Create a dependency collection containing only one selected type |
| `isEmpty()` | Check whether the dependency collection is empty |

If you only need to know which modules `orders` depends on, `uniqueModules()` is sufficient. If you need to know which class creates each relationship, use `stream()` to inspect each dependency object.

## 4. Reading source type, target type, and target module

`ApplicationModuleDependency` provides four core pieces of information:

- `getSourceType()` returns the Java type creating the dependency.
- `getTargetType()` returns the Java type that the source type depends on.
- `getTargetModule()` returns the application module owning the target type.
- `getDependencyType()` returns the dependency category classified by Spring Modulith.

For example, printing the direct relationships of `orders` in a readable format:

```java
import org.springframework.modulith.core.ApplicationModuleDependency;

dependencies.stream().forEach(dependency -> {
    String source = dependency.getSourceType().getName();
    String target = dependency.getTargetType().getName();
    String targetModule = dependency.getTargetModule().getDisplayName();
    String kind = dependency.getDependencyType().name();

    System.out.printf("%s --[%s]--> %s (module: %s)%n",
            source, kind, target, targetModule);
});
```

An illustrative output may look like:

```text
com.example.shop.orders.internal.OrderService
  --[USES_COMPONENT]-->
com.example.shop.inventory.StockAvailability
  (module: Inventory)
```

Reading in the source → target direction helps identify exactly which module is creating the dependency. Seeing `OrderService` as the source type tells us to start investigating from the order handling class; `StockAvailability` as the target type shows the contract that class is using.

## 5. Distinguishing dependency types

`DependencyType` classifies relationships between application modules. The main values include:

| Type | Meaning |
|---|---|
| `DEFAULT` | Default dependency category, not belonging to specialized kinds such as entity, event listener, or component |
| `USES_COMPONENT` | Dependency via a component; the target module needs to be bootstrapped for the source module to run |
| `ENTITY` | Source module references an entity belonging to the target module |
| `EVENT_LISTENER` | Source module declares a listener for an event published by the target module; the target module does not need to be bootstrapped just to run the source module under this listener relationship |

For example, `OrderService` injecting a component provided by `inventory` may be represented with `USES_COMPONENT`. If code references an entity from another module, the model may classify it as `ENTITY`. A listener receiving another module's event creates an `EVENT_LISTENER` relationship.

The dependency type helps understand the nature of the relationship, but does not replace reading the source and target types. Two dependencies of the same type can still be created by different classes and reference different types.

## 6. Filtering dependencies by type

The `getDirectDependencies(...)` and `getAllDependencies(...)` methods accept an optional list of `DependencyType` values. You can filter to investigate a specific group of relationships:

```java
import org.springframework.modulith.core.DependencyType;

var componentDependencies = orders.getDirectDependencies(
        modules, DependencyType.USES_COMPONENT);

componentDependencies.stream().forEach(dependency ->
        System.out.printf("%s -> %s%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()));
```

Or inspect only dependencies created by event listeners:

```java
var eventDependencies = orders.getDirectDependencies(
        modules, DependencyType.EVENT_LISTENER);
```

At the `ApplicationModuleDependencies` level, `withType(DependencyType)` can also filter an already retrieved dependency collection:

```java
var eventOnly = orders.getDirectDependencies(modules)
        .withType(DependencyType.EVENT_LISTENER);
```

Filtering by type is useful when a module has multiple integration styles. For example, a team may want to view component dependencies to find coupling between services, and separately inspect event listeners to evaluate asynchronous communication relationships.

## 7. Distinguishing direct dependencies from transitive dependencies

Suppose the model has the following relationships:

```text
orders ───────> inventory
   │
   └──────────> shipping ───────> inventory
```

`orders` directly depends on `inventory` and `shipping`. `shipping` also depends on `inventory`. When viewing all transitive dependencies of `orders`, we can see the modules that `orders` depends on through intermediate modules.

Spring Modulith provides:

- `getDirectDependencies(modules)`: retrieves only direct dependencies.
- `getAllDependencies(modules)`: retrieves the module's dependencies, including transitive ones.
- `getDependencies(modules, DependencyDepth, DependencyType...)`: selects the depth and dependency types to query.

For example:

```java
import org.springframework.modulith.core.DependencyDepth;

var direct = orders.getDirectDependencies(modules);
var transitive = orders.getAllDependencies(modules);

var immediateOnly = orders.getDependencies(
        modules, DependencyDepth.IMMEDIATE);

var allLevels = orders.getDependencies(
        modules, DependencyDepth.ALL);
```

`DependencyDepth.IMMEDIATE` restricts to the direct level; `DependencyDepth.ALL` includes transitive levels. Use direct dependencies when looking for the class creating a specific edge. Use all dependencies when you want to understand the broader scope of modules a module depends on indirectly.

Do not confuse the list of unique modules with the detailed dependency list. A target module may be referenced by multiple source types or through multiple target types. `uniqueModules()` aggregates target modules into one list, whereas `stream()` preserves each `ApplicationModuleDependency` for root-cause investigation.

## 8. Finding the module and types creating a specific dependency

If you already know the target module to investigate, you can filter dependencies by target module or target type:

```java
var inventory = modules.getModuleByName("inventory").orElseThrow();

var dependenciesToInventory = orders.getDirectDependencies(modules).stream()
        .filter(dependency -> dependency.getTargetModule().equals(inventory));

dependenciesToInventory.forEach(dependency ->
        System.out.printf("Source: %s, target: %s%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()));
```

If you already know the target type, you can filter by fully qualified name:

```java
import com.example.shop.inventory.StockAvailability;

var dependenciesToStockAvailability = orders.getDirectDependencies(modules).stream()
        .filter(dependency -> dependency.getTargetType().getName()
                .equals(StockAvailability.class.getName()));
```

The result shows which source types in `orders` reference `StockAvailability`. If there are multiple results, investigate each source type because they may represent different use cases.

## 9. How far does the API model take you?

`ApplicationModuleDependency` provides origin information at the type level. It tells you the source class and target class, but does not directly provide the method name, field name, constructor parameter, or line number that created the dependency.

For example, if the result indicates:

```text
OrderService -> StockAvailability
```

we know the `OrderService` class depends on `StockAvailability`. To locate the exact constructor, field, or method referencing this type, use your IDE's Find Usages or search the source code by type name. The API model acts as a signpost to narrow down the investigation scope.

Additionally, the API model only reflects dependencies that Spring Modulith detects within the analyzed modules and classpath scope. A dependency on a type outside application modules, an excluded type, or code outside the analyzed scope may not appear as an edge between two application modules.

## 10. Combining tracing with verification

Reading the dependency model helps trace origins and understand structure; `verify()` checks architectural rules. The two operations complement each other:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import com.example.shop.orders.internal.OrderService;

class ModuleDependencyTests {

    @Test
    void inspectsAndVerifiesOrdersDependencies() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByType(OrderService.class)
                .orElseThrow();

        orders.getDirectDependencies(modules).stream().forEach(dependency ->
                System.out.printf("%s -> %s [%s]%n",
                        dependency.getSourceType().getName(),
                        dependency.getTargetType().getName(),
                        dependency.getDependencyType()));

        modules.verify();
    }
}
```

When the test runs, the tracing code prints the direct dependencies of `orders`; `verify()` then checks configured module rules, such as allowed dependencies and internal API access. Being able to read a dependency in the model does not by itself prove that the dependency is valid.

## 11. Dependency investigation workflow

When you spot a suspicious edge in the module diagram, follow this sequence:

1. Build `ApplicationModules` from the application's root class.
2. Locate the source module using `getModuleByType()` or `getModuleByName()`.
3. Retrieve `getDirectDependencies(modules)` to focus on direct edges.
4. Iterate over `ApplicationModuleDependencies.stream()` to read `getSourceType()`, `getTargetType()`, `getTargetModule()`, and `getDependencyType()`.
5. If needed, filter by target module, target type, or `DependencyType`.
6. Use IDE Find Usages to find the exact method, field, or constructor in the source type.
7. Check transitive dependencies with `getAllDependencies()` or `getDependencies(..., DependencyDepth.ALL)` when a broader scope is needed.
8. Call `ApplicationModules.verify()` to confirm architectural rules.

By combining the module-level graph with source types and target types, you can go from a high-level edge like `orders → inventory` down to the exact class creating the relationship. That helps the team assess whether a dependency reflects a business contract or unnecessarily ties a module to an implementation.

References: [ApplicationModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html), [ApplicationModuleDependencies Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html), [ApplicationModuleDependency Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html), [DependencyType Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html).
