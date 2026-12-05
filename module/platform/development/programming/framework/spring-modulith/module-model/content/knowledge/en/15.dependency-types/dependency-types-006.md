# Grouping Multiple Dependency Types During Analysis

A module can depend on another module in multiple ways. Sometimes it injects a Spring bean to call business logic; sometimes it listens to an application event; sometimes it references an entity owned by another module. Looking only at a graph of arrows between modules tells you which module relates to which, without revealing the nature of each relationship.

Spring Modulith assigns a type to dependencies using `DependencyType`. When analyzing the module model, you can filter multiple dependency types at once, retrieve direct or transitive dependencies, and group the results by type to uncover the application's coupling profile. This view distinguishes component calls, event-based communication, and entity sharing, instead of treating all relationships as the same kind of dependency.

## 1. Why Group Dependencies by Type?

Suppose a sales application has the modules `order`, `inventory`, `customer`, `shipping`, and `reporting`. Some relationships might be:

```text
order ------ USES_COMPONENT ------> inventory
order ------ USES_COMPONENT ------> customer
shipping --- EVENT_LISTENER ------> order
reporting -- ENTITY --------------> order
```

Each relationship reflects a different integration style:

- `order` invokes inventory and customer APIs via Spring beans.
- `shipping` receives the `OrderPlaced` event published by `order`.
- `reporting` references an entity belonging to the `order` module to build reports.

If you only count arrows, you might conclude all three are simply “one dependency.” Yet their architectural implications differ greatly. Bean dependencies typically create bootstrap constraints and direct calls. Event listeners create a relationship from consumer to event owner without requiring the event owner to be bootstrapped just to run the consumer. Entity dependencies indicate that one module's data model is being referenced by another module.

Grouping dependencies by type helps answer concrete questions:

- Which module has many direct component calls?
- Which module publishes events to many consumers?
- Which module exposes entities outside its boundary?
- Do direct dependencies differ significantly from transitive dependencies?
- Does a module depend on multiple modules for different reasons, or through a single primary integration contract?

## 2. Values of `DependencyType`

Spring Modulith 2.2 provides the enum `org.springframework.modulith.core.DependencyType` with four values:

| Type | Meaning | Common Indicators |
| --- | --- | --- |
| `USES_COMPONENT` | The source module depends on the target module via a component dependency; the target module must be bootstrapped to run the source module | Injecting or using a Spring bean belonging to another module |
| `EVENT_LISTENER` | The source module depends on the target module by declaring a listener for an event published by the target module | `@EventListener`, `@TransactionalEventListener`, `@ApplicationModuleListener`, or `ApplicationListener` |
| `ENTITY` | The source module references an entity belonging to the target module | Using a JPA entity or entity type owned by another module |
| `DEFAULT` | Default classification value; the API does not assign it specialized communication semantics like the other three | Requires inspecting the source type, target type, and code creating the relationship |

`DEFAULT` is a valid enum value, not the name of a business communication style. The API clearly describes the semantics of `USES_COMPONENT`, `EVENT_LISTENER`, and `ENTITY`, whereas `DEFAULT` has no analogous specialized description. When encountering it, inspect `sourceType`, `targetType`, and the code creating the relationship to understand the actual dependency. Do not assume that `DEFAULT` means bean injection or an event listener.

These types describe dependencies detected in the module model. They are not an exhaustive list of every possible form of communication in the system. For example, a configuration string read via `Environment.getProperty()` or a manually constructed HTTP call might not produce a dependency edge of the same kind as a Spring bean reference.

## 3. Distinguishing the Nature of Each Dependency Type

### `USES_COMPONENT`: Calling Another Module's Component

Suppose `order` needs to check stock using an API provided by `inventory`:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean hasAvailableStock(Sku sku, int quantity);
}
```

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

The relationship `order -> inventory` is classified as `USES_COMPONENT`. The `order` module needs `inventory`'s component to carry out its business flow. When analyzing this type, check whether the API truly needs a synchronous response and whether the consumer depends on too many components of the target module.

### `EVENT_LISTENER`: Reacting to Events Published by Another Module

The `order` module emits `OrderPlaced`, and `shipping` registers a listener:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderEvents {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Prepare shipment from orderId.
    }
}
```

The relationship is recorded in the direction `shipping -> order` with type `EVENT_LISTENER`. The consumer depends on `order`'s event contract; the event-publishing module does not need to know the list of consumers. When analyzing this group, examine which events have many consumers, which payloads are becoming critical contracts, and which listeners need post-commit or asynchronous handling.

### `ENTITY`: Referencing Another Module's Entity

Suppose `reporting` uses the `OrderEntity` entity owned by the `order` module:

```java
package com.acme.shop.reporting.internal;

import com.acme.shop.order.persistence.OrderEntity;
import org.springframework.stereotype.Repository;

@Repository
class OrderReportRepository {

    // Query OrderEntity to generate reports.
}
```

An entity-referencing relationship can be classified as `ENTITY`. It indicates that the consuming module knows about the persistence model or entity type of the data-owning module. This is often a point to scrutinize: does the consumer really need the entity, or does it only need a read model, query API, or event containing published data?

`ENTITY` does not by itself conclude that the design is wrong in every case. It is a signal to evaluate ownership, coupling to the persistence model, and the source module's ability to evolve its schema/domain model.

### `DEFAULT`: Dependencies Requiring Further Context

`DEFAULT` is the default type in the enum. The API documentation details the specialized types such as component, event listener, and entity; for `DEFAULT`, you need to inspect the source/target types and specific code to determine the nature of the relationship.

When aggregating metrics, do not lump `DEFAULT` into `USES_COMPONENT` merely because both are inter-module dependencies. Keep it as a separate group for investigation. If the `DEFAULT` group grows after a refactoring, that is a reason to review the referenced types and how the framework classifies them.

## 4. Retrieving Direct Dependencies of a Module

Create the module model and find the module to analyze:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class DependencyAnalysis {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule order = modules.getModuleByName("order")
                .orElseThrow();

        var dependencies = order.getDirectDependencies(modules);
    }
}
```

`getDirectDependencies(modules)` returns the direct dependencies of the `order` module. If you pass `DependencyType` values as varargs, the result contains only the requested types:

```java
var operationalDependencies = order.getDirectDependencies(
        modules,
        DependencyType.USES_COMPONENT,
        DependencyType.EVENT_LISTENER
);
```

In the example, the analysis team retrieves only component dependencies and event listener dependencies. You can add `ENTITY` or `DEFAULT` if you need to inspect all other relationship types.

If no types are passed, the API returns all direct dependencies recorded by the module model. This is a good starting point to see which modules a module directly depends on.

## 5. Grouping Dependencies with `ApplicationModuleDependencies.stream()`

`ApplicationModuleDependencies` is the materialized set of dependencies of a module. It provides `stream()` to iterate over each dependency. You can use `Collectors.groupingBy()` to group by `getDependencyType()`. Continuing in the same `inspect()` context as the example above, the `dependencies` variable holds the result from `order.getDirectDependencies(modules)`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.modulith.core.ApplicationModuleDependency;
import org.springframework.modulith.core.ApplicationModuleDependencies;
import org.springframework.modulith.core.DependencyType;

Map<DependencyType, List<ApplicationModuleDependency>> grouped =
        dependencies.stream()
                .collect(Collectors.groupingBy(
                        ApplicationModuleDependency::getDependencyType
                ));
```

The result is a map: each key is a `DependencyType`, and each value is the list of dependencies of that type. After building `grouped`, you can print the groups to inspect details:

```java
grouped.forEach((type, entries) -> {
    System.out.println("== " + type + " ==");

    entries.forEach(dependency -> System.out.printf(
            "%s -> %s [target module: %s]%n",
            dependency.getSourceType().getName(),
            dependency.getTargetType().getName(),
            dependency.getTargetModule().getBasePackage().getName()
    ));
});
```

Each `ApplicationModuleDependency` provides key details:

- `getDependencyType()` — the dependency type.
- `getSourceType()` — the Java type creating the dependency on the source module side.
- `getTargetType()` — the Java type being referenced on the target module side.
- `getTargetModule()` — the target application module.

With this information, you not only know that `order` depends on `inventory`, but also which class in `order` creates the relationship and which type in `inventory` is being used.

Note: the number of items in a group is the count of dependency records provided by the module model, which is not necessarily equal to the number of unique source/target module pairs. Multiple types in the same source module can reference multiple types in the same target module.

## 6. Filtering a Single Type or Multiple Types

If you only need a single type, you can use `withType()` on `ApplicationModuleDependencies`:

```java
var eventDependencies = dependencies.withType(
        DependencyType.EVENT_LISTENER
);

var entityDependencies = dependencies.withType(
        DependencyType.ENTITY
);
```

`withType()` returns a new `ApplicationModuleDependencies` containing only the requested type. It does not mutate the original dependency collection.

If you want to retrieve multiple types at once, pass multiple enum values into the `ApplicationModule` API:

```java
var collaborationDependencies = order.getDirectDependencies(
        modules,
        DependencyType.USES_COMPONENT,
        DependencyType.EVENT_LISTENER
);
```

This is appropriate when the analysis focuses on the two main collaboration styles: calling components and listening to events.

`DependencyType.allBut(…)` is useful when you want to build the retained set of types by excluding certain values from the enum:

```java
var typesToInspect = DependencyType.allBut(
        DependencyType.ENTITY
).collect(Collectors.toSet());

var dependenciesWithoutEntity = dependencies.stream()
        .filter(dependency -> typesToInspect.contains(
                dependency.getDependencyType()
        ))
        .toList();
```

In the example, we retrieve every dependency record except `ENTITY`. This approach is useful when generating custom reports or when the list of types to exclude is easier to express than the list to keep.

## 7. Distinguishing Direct and Transitive Dependencies

Direct dependencies show which modules a module references in its own code. Transitive dependencies show which modules are reachable through intermediate modules.

Suppose:

```text
order ------> inventory ------> catalog
  |
  +---------> customer
```

`order` has direct dependencies on `inventory` and `customer`. `catalog` is a transitive dependency via `inventory`, assuming `order` does not directly reference types from `catalog`.

Retrieve direct dependencies:

```java
var direct = order.getDirectDependencies(modules);
```

Retrieve all dependencies, including transitive ones:

```java
var all = order.getAllDependencies(modules);
```

Or use `getDependencies()` when you want to specify both dependency depth and dependency types at the same time:

```java
import org.springframework.modulith.core.DependencyDepth;

var immediateComponentDependencies = order.getDependencies(
        modules,
        DependencyDepth.IMMEDIATE,
        DependencyType.USES_COMPONENT
);

var allEventAndComponentDependencies = order.getDependencies(
        modules,
        DependencyDepth.ALL,
        DependencyType.USES_COMPONENT,
        DependencyType.EVENT_LISTENER
);
```

`DependencyDepth.IMMEDIATE` restricts to direct relationships; `DependencyDepth.ALL` expands to transitive relationships; `DependencyDepth.NONE` indicates retrieving no dependencies at any depth. When analyzing a module's coupling, start with direct dependencies. Use depth `ALL` when you need to see indirect blast radius or modules that may appear during bootstrap.

Do not treat a transitive dependency as permission to use an API directly. If `order` needs to call `catalog`'s API, that direct dependency must be expressed in code and the corresponding allowlist; the fact that `inventory` depends on `catalog` does not automatically grant permission to `order`.

## 8. Aggregating Dependencies by Type Across the Whole Application

You can iterate over all modules and aggregate direct dependencies into global groups:

```java
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.modulith.core.ApplicationModuleDependency;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

Map<DependencyType, Long> countsByType = modules.stream()
        .flatMap(module -> module.getDirectDependencies(modules).stream())
        .collect(Collectors.groupingBy(
                ApplicationModuleDependency::getDependencyType,
                Collectors.counting()
        ));

countsByType.forEach((type, count) ->
        System.out.printf("%s: %d dependency records%n", type, count));
```

This report shows the number of dependency records of each type across the entire module model. If you want to compare individual modules, group by source module first, and then group by `DependencyType`. For governance reports, retain the source module name, target module name, source type, and target type so readers can trace back to the code.

Counts are only an initial signal. A module with few dependencies that relies on a central entity may be riskier than a module with many independent event listeners. Read the relationship type, dependency direction, ownership, and contract stability together.

## 9. Interpreting Grouped Results to Spot Architectural Issues

After grouping, interpret the findings according to the intent of each type:

| Prominent Group | Analysis Question | Direction to Review |
| --- | --- | --- |
| Many `USES_COMPONENT` | Is the module calling too many components of other modules? Do those calls need to be synchronous? | Narrow the API, consolidate operations behind a business facade, or move side effects to events if appropriate |
| Many `EVENT_LISTENER` | Which events is the module consuming? Are any events shared by many consumers? | Review event contracts, business semantics, transaction phases, and listener idempotency |
| Many `ENTITY` | Is the module accessing entities or persistence models owned by other modules? | Route queries through an API/read model or publish needed data via an appropriate contract |
| Many `DEFAULT` | Which types and code are creating these dependencies? | Inspect each source/target type to understand the nature of the relationship before drawing conclusions |
| Sharp rise in transitive dependencies | Is a module depending on a long chain of intermediate modules? | Inspect direct dependencies, avoid indirect API usage, and shorten coupling chains |

There is no universal numeric threshold for every application. A dependency can be completely reasonable if it represents a stable contract with clear ownership. The goal is to uncover relationships that are hard to explain, depend on implementations, or cross agreed-upon module boundaries.

## 10. Combining Dependency Grouping with `allowedDependencies` and Verification

`DependencyType` describes the actual type of relationship; `allowedDependencies` describes the modules or Named Interfaces a module is permitted to use. These two concepts complement each other.

For example, `order` is only permitted to depend on `inventory` and `customer`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "customer" }
)
package com.acme.shop.order;
```

After grouping dependencies, the team can inspect which relationship type creates each allowed dependency. If `order` has an `ENTITY` dependency to `customer`, even though the module is in the allowlist, it is still worth reviewing whether entities are being shared unintentionally.

Run the architecture check:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces architectural rules such as no dependency cycles, no internal package access, and no dependencies outside the allowlist. It does not automatically decide whether a group of `ENTITY` or `USES_COMPONENT` dependencies represents good business design. Interpreting the results and deciding to refactor still belong to the development team.

## 11. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| Every dependency between two modules is the same. | `DependencyType` distinguishes component, event listener, entity, and default types. |
| `EVENT_LISTENER` means the event-publishing module depends on the consumer. | The dependency direction goes from the listener module to the module owning the event. |
| `ENTITY` is just a form of `USES_COMPONENT`. | It indicates that the module references another module's entity, typically indicating data coupling. |
| `DEFAULT` is a specific communication style like REST or messaging. | It is the default type; you must read the source/target types to understand the actual relationship. |
| `withType()` accepts multiple types at once. | `withType()` filters a single type; `ApplicationModule` APIs accept multiple `DependencyType` values via varargs. |
| `getAllDependencies()` returns only direct dependencies. | This API includes transitive dependencies as well; use `getDirectDependencies()` when only direct edges are needed. |
| Counting dependency records is counting unique dependent modules. | A pair of modules can have multiple dependency records due to multiple referenced types. |
| A dependency being in the allowlist means the design is already good. | The allowlist only permits the relationship; it does not evaluate whether ownership or coupling level is reasonable. |

## 12. Key Takeaways

Spring Modulith classifies relationships between application modules using `DependencyType`: `USES_COMPONENT`, `EVENT_LISTENER`, `ENTITY`, and `DEFAULT`. These types help identify whether a module is calling a component, listening to an event, referencing an entity, or has a dependency that needs closer inspection.

To analyze them, retrieve a module with `ApplicationModules.getModuleByName()`, query direct or transitive dependencies via `getDirectDependencies()`, `getAllDependencies()`, or `getDependencies()`, and then group the records using `ApplicationModuleDependencies.stream()` and `Collectors.groupingBy(ApplicationModuleDependency::getDependencyType)`. Use `withType()` when you need a single group, and pass multiple enum values into varargs when filtering multiple types at once.

When reading the results, always inspect the source type, target type, target module, and dependency direction. Combine counts with relationship type, depth, and ownership to spot notable coupling. Finally, use `allowedDependencies` and `ApplicationModules.verify()` to keep dependencies within architectural boundaries, while still evaluating the business design in real-world context.

## References

- [Spring Modulith API — `DependencyType`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModuleDependencies`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html)
- [Spring Modulith API — `ApplicationModuleDependency`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [Spring Modulith API — `DependencyDepth`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyDepth.html)
