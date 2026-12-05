# The Meaning of `DependencyType` in the Module Model

`DependencyType` is an enum in `org.springframework.modulith.core` used to describe **the nature of a dependency between two `ApplicationModule`s**. It indicates whether the source module is referencing a regular Java type, using a Spring component, referencing an entity, or listening to an event published by the target module.

Thanks to this classification, the dependency graph gains semantic meaning. Two modules can both have a dependency edge to another module while depending on it in different ways. For example, the `checkout` module may invoke a Spring bean from `inventory`, whereas the `notification` module only registers a listener for an event emitted by `order`.

After this lesson, you will be able to:

- Explain the role of `DependencyType` in the inter-module dependency model.
- Distinguish between `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`, and `ENTITY`.
- Understand why a pair of modules can have multiple dependency types.
- Filter dependencies by type using `getDirectDependencies()`, `getAllDependencies()`, and `withType()`.
- Read source, target, and dependency type information via `ApplicationModuleDependency`.

## 1. `DependencyType` Describes the Edge, Not the Module

In the dependency graph, each application module is a node. The relationship between two modules is a directed edge. `DependencyType` attaches a semantic label to a specific dependency relationship.

For example, if `checkout` uses a Spring bean belonging to `inventory`, the directed edge is `checkout → inventory` and the dependency type is `USES_COMPONENT`.

```mermaid
flowchart LR
    checkout["checkout"] -->|"USES_COMPONENT"| inventory["inventory"]
```

`DependencyType` is not a property for selecting a `CLOSED` or `OPEN` module type, nor is it the name of a named interface. It classifies the relationship between a source module and a target module based on how the source module uses types or components from the target module.

In Spring Modulith 2.2.0, the `DependencyType` enum exposes four constants: `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`, and `ENTITY`.

## 2. Meaning of Each Dependency Type

| Constant | Meaning | Example |
|---|---|---|
| `DEFAULT` | Regular Java type dependency (*simple type dependency*) | `checkout` references a contract type or data type in `catalog` |
| `USES_COMPONENT` | Spring component dependency; the target module needs to be bootstrapped to run the source module | `checkout` injects the `InventoryManagement` bean from `inventory` |
| `EVENT_LISTENER` | The source module declares a listener for an event published by the target module; the target module does not need to be bootstrapped just to run the source module | `inventory` listens to `OrderCompleted` emitted by `order` |
| `ENTITY` | The source module references an entity belonging to the target module | `reporting` references the `Customer` entity owned by `customer` |

### `DEFAULT`: Regular Java Type Reference

`DEFAULT` represents a simple type dependency. For example, the `checkout` module uses a `Money` type exposed by the `pricing` module:

```java
package com.acme.shop.pricing;

public record Money(long amountInCents, String currency) {}
```

```java
package com.acme.shop.checkout;

import com.acme.shop.pricing.Money;

public class CheckoutQuote {

    private final Money total;

    public CheckoutQuote(Money total) {
        this.total = total;
    }
}
```

This is a Java type reference between two modules. `Money` is not used here as an injected Spring bean, nor is it an event listener or an entity classified separately. Therefore, the relationship is described as `DEFAULT`.

### `USES_COMPONENT`: Using a Spring Component

When the source module requires a Spring bean provided by another module, Spring Modulith classifies that relationship as `USES_COMPONENT`.

```java
package com.acme.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public boolean reserve(String sku, int quantity) {
        return true;
    }
}
```

```java
package com.acme.shop.checkout;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final InventoryManagement inventory;

    public CheckoutService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

`CheckoutService` needs the `InventoryManagement` bean to operate. The `checkout` module therefore has a component dependency on the `inventory` module. By the definition of `USES_COMPONENT`, the target module needs to be bootstrapped to run the source module.

### `EVENT_LISTENER`: Dependency Through an Event Listener

A module can integrate with another module via events instead of injecting components and calling them directly. The event-publishing module exposes the event type; the consuming module declares a listener that accepts that type.

The `order` module publishes the event:

```java
package com.acme.shop.order;

public record OrderCompleted(String orderId) {}
```

The `inventory` module listens to the event:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderCompleted;
import org.springframework.stereotype.Component;
import org.springframework.modulith.events.ApplicationModuleListener;

@Component
class InventoryOrderListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory state or process inventory business logic
    }
}
```

The dependency has the direction `inventory → order`: the `inventory` module depends on the event exposed by the `order` module. `EVENT_LISTENER` represents a dependency through an event contract; the target module does not need to be bootstrapped just to run the source module. `@ApplicationModuleListener` also provides a way to declare an asynchronous and transactional listener under Spring Modulith's default configuration.

### `ENTITY`: Referencing Another Module's Entity

`ENTITY` describes the case where the source module references an entity belonging to the target module. For example, the `reporting` module needs to reference the `Customer` entity owned by the `customer` module to generate reports.

```text
com.acme.shop.customer
└── Customer.java              <- entity owned by customer

com.acme.shop.reporting
└── CustomerReport.java        <- references Customer
```

This type helps identify a specific form of data dependency. Referencing entities across modules can tightly couple two modules to each other's persistence model and data lifecycle. When designing a modular monolith, consider exposing a query contract or a stable data type instead of letting the consuming module depend directly on internal entities.

Note: The enum API describes `ENTITY` as referencing another module's entity. The Modulith Actuator 2.2.0 JSON documentation lists the values `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` for the `dependencies[].types[]` field; therefore, you should not assume that every dependency graph output displays `ENTITY` in the same way.

## 3. A Module Pair Can Have Multiple Dependency Types

Dependency types are not mutually exclusive at the module-pair level. A module can both use a Spring component and register an event listener for the same target module.

For example, the `billing` module invokes the `OrderQuery` bean from `order` and simultaneously listens to `OrderCompleted` emitted by `order`. The relationship between `billing` and `order` can carry both types:

```mermaid
flowchart LR
    billing["billing"] -->|"USES_COMPONENT"| order["order"]
    billing -->|"EVENT_LISTENER"| order
```

When exported as JSON via Modulith Actuator, a module can have a dependency entry whose `target` is the target module and whose `types` array contains multiple values. For example, the Spring Modulith documentation shows module `b` depending on module `a` with `types` containing `EVENT_LISTENER` and `USES_COMPONENT`.

This means you should not count each module pair as having only a single dependency type. Inspect each dependency type to understand how the modules communicate with each other.

## 4. Reading Dependency Types via the API

`ApplicationModuleDependency` represents a specific dependency. The API provides the following information:

- `getSourceType()`: the Java type that creates the dependency.
- `getTargetType()`: the Java type being referenced.
- `getTargetModule()`: the target application module.
- `getDependencyType()`: the dependency type.

You can retrieve a module by name and then iterate through its direct dependencies:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.ApplicationModuleDependency;
import org.springframework.modulith.core.DependencyType;

class DependencyInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule checkout = modules.getModuleByName("checkout")
                .orElseThrow();

        checkout.getDirectDependencies(modules).stream()
                .forEach((ApplicationModuleDependency dependency) -> System.out.printf(
                        "%s -> %s (%s)%n",
                        dependency.getSourceType().getName(),
                        dependency.getTargetType().getName(),
                        dependency.getDependencyType()
                ));
    }
}
```

The code snippet above prints the source type, target type, and `DependencyType` of each direct dependency. `getDirectDependencies()` returns `ApplicationModuleDependencies`, a collection that can be iterated with `stream()`.

If you are only interested in component dependencies, pass the desired type to filter into the method:

```java
var componentDependencies = checkout.getDirectDependencies(
        modules,
        DependencyType.USES_COMPONENT
);

componentDependencies.stream().forEach(System.out::println);
```

Or retrieve all direct dependencies and then filter using `withType()`:

```java
var eventDependencies = checkout.getDirectDependencies(modules)
        .withType(DependencyType.EVENT_LISTENER);
```

`getAllDependencies()` retrieves indirect dependencies as well; you can pass `DependencyType` similarly to restrict the types inspected:

```java
var allEventDependencies = checkout.getAllDependencies(
        modules,
        DependencyType.EVENT_LISTENER
);
```

Dependency depth and dependency type are two separate criteria: `getDirectDependencies()` only retrieves direct edges, whereas `getAllDependencies()` also includes indirect dependencies. `DependencyType` filters the nature of the relationships in that result set.

## 5. Dependency Types in Modulith Actuator

If Spring Modulith Actuator is enabled, the `GET /actuator/modulith` endpoint can expose the module structure as JSON. Each module has a `dependencies` field; each item consists of:

- `target`: the name of the module being depended on.
- `types`: the dependency types between the source module and the target module.

A condensed example following the documentation structure:

```json
{
  "a": {
    "basePackage": "example.a",
    "dependencies": []
  },
  "b": {
    "basePackage": "example.b",
    "dependencies": [
      {
        "target": "a",
        "types": ["EVENT_LISTENER", "USES_COMPONENT"]
      }
    ]
  }
}
```

Read the JSON in the direction from the source module to the target module. In the example, module `b` depends on module `a` in two ways: using a component and listening to an event. This is a useful observation tool when you want to inspect the architecture in a running environment.

## 6. When Should You Care About Each Type?

| Type | Architectural Question to Ask |
|---|---|
| `DEFAULT` | Is the module depending directly on too many data types or contracts of another module? |
| `USES_COMPONENT` | Does the source module need to bootstrap components of the target module? Can a direct call be replaced with an event contract? |
| `EVENT_LISTENER` | Is the event a stable public contract? Does the listener need asynchronous processing and guarantees that publications are not lost? |
| `ENTITY` | Is the consuming module depending on entities and persistence models owned by another module? |

No type is automatically good or bad. `USES_COMPONENT` can be appropriate when synchronous queries or operations are needed; `EVENT_LISTENER` is useful when decoupling two business flows; `DEFAULT` can be a small, stable type reference; `ENTITY` can be a sign that two modules share too much of their data model. Evaluate based on the business context and contract ownership.

## 7. Key Takeaways

`DependencyType` classifies how an application module depends on another module. `DEFAULT` is a regular type reference; `USES_COMPONENT` is a Spring bean/component dependency; `EVENT_LISTENER` is a dependency through a listener for another module's event; `ENTITY` denotes a reference to an entity in the target module. A pair of modules can have multiple dependency types at the same time. Use `ApplicationModule.getDirectDependencies()` or `getAllDependencies()` to retrieve relationships, `ApplicationModuleDependencies.withType()` to filter them, and `ApplicationModuleDependency.getDependencyType()` to read the type of each edge.

## References

- [Spring Modulith 2.2.0 API – `DependencyType`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith API – `ApplicationModuleDependency`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [Spring Modulith API – `ApplicationModule` and dependency methods](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API – `ApplicationModuleDependencies`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html)
- [Spring Modulith – Production-ready Features and Modulith Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
