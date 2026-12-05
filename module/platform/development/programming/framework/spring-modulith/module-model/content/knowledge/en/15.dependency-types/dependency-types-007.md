# Reading the Dependency Source Instead of Just Looking at Arrows

A dependency graph tells you which module depends on which module, but arrows do not fully explain why that relationship exists. Two modules may be connected because one Spring component uses another component, because one module references an entity belonging to another module, or because it registers a listener for a published event. These relationships have different architectural meanings even though a diagram might represent them with the same arrow.

Spring Modulith provides `ApplicationModuleDependency` to read the details of each relationship. When analyzing an edge, look at the source module, the Java type that creates the relationship, the referenced Java type, the target module, and the `DependencyType`. These details let you trace back from the diagram to the code and accurately assess the impact of the dependency.

## 1. Arrows Are Only a Summary

Suppose a sales application has the modules `orders`, `inventory`, and `customers`. A diagram might display:

```text
orders ─────> inventory
orders ─────> customers
inventory ─> orders
```

The diagram shows that dependency relationships exist between those modules. However, looking only at the arrows cannot answer:

- Does `orders` call a Spring bean of `inventory`, or does it only reference a data type?
- Which entity of `customers` does `orders` depend on?
- Why does `inventory` depend back on `orders`? Perhaps this is an event listener.
- Which Java class creates each relationship, and what is the specific target type?
- Does a module depend on another module directly or only through an intermediate module?

The direction of the dependency graph is the dependency direction: the source module uses or references the target module. For example, if `orders` calls a component of `inventory`, `orders` is the source module and `inventory` is the target module. With events, the dependency direction can be opposite to the runtime direction of publishing and receiving events.

## 2. Reading the Structure of ApplicationModuleDependency

`ApplicationModuleDependency` represents a relationship between two `ApplicationModule`s. The public API provides the following information:

| API | Meaning During Analysis |
|---|---|
| `getSourceType()` | The Java type on the source side that creates the dependency relationship |
| `getTargetType()` | The Java type on the target side that is referenced |
| `getTargetModule()` | The module containing the target type |
| `getDependencyType()` | The classification of the dependency relationship |

The object does not have a `getSourceModule()` method. The source module is determined from the `ApplicationModule` you are querying, such as `orders.getDirectDependencies(modules)`. `getSourceType()` is the specific Java class in the source module, not the module name.

For example, if `OrderManagement` in `orders` uses `InventoryReservation` in `inventory`, a dependency record can be read as follows:

```text
Source module: orders
Source type  : com.acme.shop.orders.OrderManagement
Target type  : com.acme.shop.inventory.InventoryReservation
Target module: inventory
Dependency   : USES_COMPONENT
```

`getSourceType()` and `getTargetType()` return ArchUnit's `JavaClass`. You can call `getName()` to get the fully qualified name of the type. These fields identify the pair of Java types establishing the relationship; they are not a source line location or the exact name of a calling method. To find the call site, open the source class and inspect constructors, fields, methods, or signatures referencing the target type.

## 3. Distinguishing the DependencyTypes

The current `DependencyType` API defines four primary values. Each describes a way the source module depends on the target module.

| Type | Meaning | Questions to Ask |
|---|---|---|
| `USES_COMPONENT` | Component dependency; the target module needs to be bootstrapped for the source module to run | Which component of the target module is used by the source module? |
| `EVENT_LISTENER` | The source module declares a listener for an event exposed by the target module; the target module does not need to be bootstrapped for the source module to run | Which listener is receiving the event, and which module's contract owns the event? |
| `ENTITY` | The source module references an entity belonging to the target module | Why does the source module need to know about that entity? Is the data model being shared too deeply? |
| `DEFAULT` | Default type when the relationship is not classified into a more specialized category | What general relationship does the source and target type pair indicate? |

### USES_COMPONENT: Component Dependency

This is the type to examine when a component in the source module uses a component from the target module. For example:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryReservation;
import org.springframework.stereotype.Service;

@Service
class OrderManagement {

    private final InventoryReservation inventory;

    OrderManagement(InventoryReservation inventory) {
        this.inventory = inventory;
    }

    void complete(Order order) {
        inventory.reserve(order.getProductId(), order.getQuantity());
    }
}
```

This relationship has operational significance: the `orders` module uses a component provided by `inventory`. By definition of `USES_COMPONENT`, the target module needs to be bootstrapped so that the source module can run. When reading the source type, start from `OrderManagement`, then locate the constructor or member receiving `InventoryReservation`.

If multiple source classes in `orders` reference a component from `inventory`, do not assume they are all a single call site. Read each dependency record and inspect the corresponding source class.

### EVENT_LISTENER: Dependency on an Event Contract

Suppose `orders` exposes the `OrderCompleted` event:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
```

The `inventory` module registers a listener:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderCompleted {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory after the order is completed.
    }
}
```

From a dependency perspective:

```text
inventory.InventoryOnOrderCompleted
        │ declares listener for
        ▼
orders.OrderCompleted

inventory ── EVENT_LISTENER ──> orders
```

The source module is `inventory`, because the listener class resides in this module. The target type is `OrderCompleted`, belonging to the `orders` module. Therefore, `inventory` depends on `orders`'s event contract.

At runtime, the event propagation direction is that `orders` emits `OrderCompleted` and then the listener in `inventory` receives the event. These two directions differ: the dependency graph shows which module depends on which contract, whereas the event flow describes where events are published and where they are handled. Reading `EVENT_LISTENER` helps you recognize that this relationship is unlike a direct component call.

### ENTITY: Referencing Another Module's Entity

For example, the `reporting` module references the `Customer` entity belonging to `customers` to generate reports:

```java
package com.acme.shop.reporting;

import com.acme.shop.customers.Customer;

class CustomerReport {

    String describe(Customer customer) {
        return customer.getId() + " - " + customer.getStatus();
    }
}
```

If `Customer` is recognized as an entity of the `customers` module, the relationship can be classified as `ENTITY`. The source type helps locate the class depending on that entity; the target type indicates the referenced entity.

`ENTITY` describes the reference kind in the module model. From this label alone, you cannot conclude that there is a database query, a transaction, or a data write at runtime. Inspect the source code further to determine how the entity is loaded, passed in, or used.

### DEFAULT: Unspecialized Dependency Relationship

`DEFAULT` is the default value in `DependencyType`. The API documentation does not assign this constant a specific business semantics comparable to `ENTITY`, `EVENT_LISTENER`, or `USES_COMPONENT`. Therefore, you should not interpret `DEFAULT` as “unimportant,” “risk-free,” or “no need to check.”

When encountering `DEFAULT`, read `sourceType` and `targetType`, determine which module owns the target type, and inspect how the source type references that type. The default classification is still a dependency relationship that must be reviewed against module boundaries.

## 4. Listing Dependency Records via the API

To read dependency sources, first build the module model and retrieve the source module. The example below lists the direct dependencies of `orders`:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.ApplicationModuleDependency;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders")
        .orElseThrow();

orders.getDirectDependencies(modules).stream()
        .forEach((ApplicationModuleDependency dependency) -> {
            System.out.printf(
                    "%s -> %s | %s | %s -> %s%n",
                    orders.getDisplayName(),
                    dependency.getTargetModule().getDisplayName(),
                    dependency.getDependencyType(),
                    dependency.getSourceType().getName(),
                    dependency.getTargetType().getName());
        });
```

The output has an illustrative format:

```text
orders -> inventory | USES_COMPONENT | com.acme.shop.orders.OrderManagement -> com.acme.shop.inventory.InventoryReservation
orders -> customers | ENTITY | com.acme.shop.orders.OrderQuery -> com.acme.shop.customers.Customer
```

The source module name comes from the `orders` variable, while the target module comes from `dependency.getTargetModule()`. The two Java types at the end of the line indicate which source class creates the relationship and which target type is referenced. Actual results depend on the application's code structure and metadata.

### Filtering by Dependency Type

`getDirectDependencies()` accepts `DependencyType` arguments to retrieve only specific groups of relationships:

```java
var componentDependencies = orders.getDirectDependencies(
        modules,
        DependencyType.USES_COMPONENT);

var entityDependencies = orders.getDirectDependencies(
        modules,
        DependencyType.ENTITY);
```

Or retrieve all direct relationships and then filter using `withType()`:

```java
import org.springframework.modulith.core.DependencyType;

ApplicationModule inventory = modules.getModuleByName("inventory")
        .orElseThrow();

var eventDependencies = inventory.getDirectDependencies(modules)
        .withType(DependencyType.EVENT_LISTENER);

eventDependencies.stream().forEach(dependency ->
        System.out.println(
                dependency.getSourceType().getName()
                        + " listens to "
                        + dependency.getTargetType().getName()));
```

The methods above return `ApplicationModuleDependencies`, a collection of dependency records. `stream()` iterates over each record; `uniqueModules()` returns the unique target modules. The two operations serve different purposes:

- Use `stream()` when you need to know each pair of `sourceType` and `targetType`, as well as the dependency type.
- Use `uniqueModules()` when you only need to know which target modules the source module depends on.

If multiple classes in `orders` depend on `inventory`, the unique modules list displays `inventory` only once. That is suitable for module-level statistics, but insufficient when tracing the source code creating each relationship.

### Distinguishing Direct and Transitive Dependencies

`getDirectDependencies(modules)` returns only the direct dependencies of the module under inspection. `getAllDependencies(modules)` includes transitive dependencies as well.

Example:

```text
orders ─────> inventory ─────> products
```

For `orders`, `inventory` is a direct dependency; `products` is a transitive dependency if `orders` does not reference that module directly. When searching for the source class that creates an edge, start with `getDirectDependencies()` to avoid mistakenly attributing an intermediate module's relationship to the module under inspection.

## 5. A Consistent Workflow for Reading Dependency Records

When you spot a notable edge in a diagram or verification output, follow these steps in order:

1. **Identify the source module:** which module is being queried or sits at the tail of the arrow?
2. **Read `getDependencyType()`:** is the relationship classified as component, entity, event listener, or default?
3. **Read `getSourceType()`:** which class in the source module establishes the relationship?
4. **Read `getTargetType()`:** which class or type in the target module is referenced?
5. **Read `getTargetModule()`:** which module owns the target type, and does that module expose the required API?
6. **Open the source type:** inspect constructors, fields, method parameters, listener annotations, or relevant signatures to understand why the dependency exists.
7. **Assess impact:** determine whether the relationship fits module contracts, creates unintended coupling, or should be shifted to another event/API.

For instance, if a diagram shows `inventory -> orders`, do not jump to the conclusion that `inventory` calls a service in `orders`. If the record has `EVENT_LISTENER`, verify that `sourceType` is a listener in `inventory` and `targetType` is a public event of `orders`. If the record has `USES_COMPONENT`, locate the source component and target component to determine which modules need to be bootstrapped together.

## 6. Dependency Type Does Not Imply Access Permission

`DependencyType` explains the nature of a detected relationship. It does not by itself state that the relationship is permitted by architectural rules.

For example, `orders` might depend on `customers` with `USES_COMPONENT`, yet the target type resides in an internal package that `customers` has not exposed. Or `orders` might use the `customers` module even though `orders`'s `allowedDependencies` does not permit that relationship.

Therefore, separate two questions:

- **What is the relationship?** Read `ApplicationModuleDependency` and `DependencyType`.
- **Is the relationship valid?** Use named interfaces, `allowedDependencies`, and `ApplicationModules.verify()` to check architectural rules.

A dependency record helps explain a violation by pointing to the source class and target type involved. When `verify()` reports that a module accesses an unexposed API or depends outside its allowlist, go back to the record to pinpoint the specific source type before fixing it.

## 7. Common Mistakes When Reading Dependency Sources

| Misreading | Accurate Reading |
|---|---|
| Treating the arrow as a function call order | The arrow shows module dependency direction; execution flow must be determined from code or runtime traces |
| Treating `sourceType` as the source module name | This is the Java type establishing the relationship; the source module is the module being queried |
| Treating `targetType` as the entire target module | This is the specific Java type being referenced; `getTargetModule()` indicates the module containing that type |
| Collapsing every dependency record between two modules into one relationship | A pair of modules can have multiple source classes, target types, or dependency types |
| Looking only at `uniqueModules()` when investigating errors | `stream()` is needed to preserve the details of each dependency record |
| Treating `DEFAULT` as an unimportant dependency | It is still a dependency; read the source type and target type to understand its meaning |
| Assuming `EVENT_LISTENER` is a direct component call | It is a dependency on an event contract; the runtime event emission direction can be opposite to the dependency direction |
| Assuming the dependency type determines whether a relationship is allowed | You must separately check named interfaces, `allowedDependencies`, and the result of `verify()` |

## 8. Checklist When Investigating an Edge

- [ ] Correctly identified the source module and target module.
- [ ] Recorded the `DependencyType` of each dependency record.
- [ ] Identified `sourceType` and `targetType`.
- [ ] Distinguished direct dependencies from transitive dependencies.
- [ ] Opened the source class to locate the constructor, field, method, or listener creating the relationship.
- [ ] Checked whether the target type belongs to an exposed API of the target module.
- [ ] Checked `allowedDependencies` and the result of `ApplicationModules.verify()` when validity needs to be evaluated.

When you have the complete source type, target type, and dependency type, a generic arrow becomes an explainable and traceable relationship. That forms the basis for deciding whether to keep the dependency, expose a contract, switch to events, or adjust module boundaries.

## References

- [ApplicationModuleDependency API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [ApplicationModuleDependencies API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
