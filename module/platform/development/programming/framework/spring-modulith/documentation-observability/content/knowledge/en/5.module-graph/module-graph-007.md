# Dependency Type `EVENT_LISTENER`

## 1. Context: An Arrow That Can Be Read Backward

In a Spring Boot application using **Spring Modulith**, suppose the `order` module publishes an `OrderPlaced` event after creating an order, while the `inventory` module registers a listener to reserve stock. When viewing the **module graph** analyzed by Spring Modulith, you may encounter the edge:

```text
inventory ── EVENT_LISTENER ──> order
```

This does not mean `inventory` emitted an event to `order`. That edge expresses an **architectural dependency**: the `inventory` module declares a listener for an event type provided by the `order` module. The runtime event emission and processing flow can go in the opposite direction, from `order` to the listener in `inventory`.

In the **Module graph** topic of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, reading `EVENT_LISTENER` accurately helps:

- Generate accurate application module boundary documentation without confusing producer with consumer.
- Verify module dependencies using `ApplicationModules` and Documenter diagrams.
- Read the `dependencies[].types` field in the Modulith Actuator endpoint.
- Reconcile static architecture with event metrics, traces, and context propagation during operation.

**Core definition:** `DependencyType.EVENT_LISTENER` in `org.springframework.modulith.core.DependencyType` indicates that **the source module depends on the target module because it declares an event listener for an event exposed by the target module**. “Source” and “target” here are the two ends of the **dependency edge**, not the two ends of the event delivery flow.

## 2. Three Roles to Identify

| Role | Example | Responsibility |
| --- | --- | --- |
| Module exposing the event type (*event owner*) | `order` | Defines the `OrderPlaced` type in the module API; may publish the event when business logic runs |
| Module declaring the listener (*consumer*) | `inventory` | Defines a method handling `OrderPlaced`, thereby referencing a type exposed by `order` |
| Spring event infrastructure | `ApplicationEventPublisher` and Spring's dispatch mechanisms | Delivers a published event to matching listeners according to configuration |

Note: “exposing an event type” and “publishing an event instance” are two distinct actions. Spring Modulith can detect this dependency type from **source-code structure** before any request runs and before any event is actually published.

### 2.1. Two different arrow directions

```mermaid
flowchart LR
    O["order: publishes OrderPlaced"] -->|"publishEvent(...)"| E["Spring event dispatcher"]
    E -->|"invokes listener when eligible"| I["inventory: handles OrderPlaced"]
    I -.->|"EVENT_LISTENER in module graph"| O
```

- **Solid arrows**: runtime event processing flow (publisher → dispatcher → listener).
- **Dashed arrow**: static dependency in the module graph (listener module → module owning the event type).

Therefore, when looking at JSON `inventory.dependencies = [{target: "order", types: ["EVENT_LISTENER"]}]`, read it as: “`inventory` has a listener for an event provided by `order`”. Do not read it as “`inventory` publishes an event to `order`”.

### 2.2. “Depends on” does not mean “must bootstrap the target module”

Spring Modulith distinguishes `EVENT_LISTENER` from `USES_COMPONENT`. With `USES_COMPONENT`, the source module has a dependency via a Spring component of the target module, so initializing the target module may be required when running the source module. With `EVENT_LISTENER`, the dependency indicates that the source module **knows the target module's event type**; in terms of this dependency type's semantics, the listening relationship itself does not force the target module to be bootstrapped solely for the source module to run.

This is the basis of event-based module integration: the event-publishing module does not need to know the list of listening modules. However, in actual tests, each module's beans, databases, or other configurations may still have their own dependencies; do not infer from a single `EVENT_LISTENER` edge that the entire modules are completely independent.

## 3. Minimal Java Example

Suppose the application class sits at `com.example.shop.ShopApplication` and Spring Modulith recognizes direct subpackages as application modules:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderPlaced.java
│   └── OrderService.java
└── inventory/
    └── InventoryOnOrderPlaced.java
```

### 3.1. The `order` module owns the event contract

File `com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

// Located in the order module's API package, referenced by other modules.
public record OrderPlaced(UUID orderId) {}
```

File `com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(UUID orderId) {
        // Minimal example: order persistence, validation, and transactions are omitted.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

`OrderService` only knows `OrderPlaced` and `ApplicationEventPublisher`. It **does not import** the listener class in `inventory`, nor does it call the inventory API directly. This is the core benefit of event-driven communication across module boundaries.

### 3.2. The `inventory` module registers the listener

File `com/example/shop/inventory/InventoryOnOrderPlaced.java`:

```java
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    @EventListener
    void on(OrderPlaced event) {
        // Example: update inventory based on event.orderId().
    }
}
```

This is a simple synchronous Spring listener for illustration. In the default example, it is invoked when the event is published. **The decisive points for the module graph** are:

1. The listener is declared in `inventory`.
2. The listener method's parameter has type `OrderPlaced`, belonging to the `order` module API.
3. Therefore `inventory` has an `EVENT_LISTENER` dependency pointing toward `order`.

Spring Modulith also provides `@ApplicationModuleListener`:

```java
import org.springframework.modulith.events.ApplicationModuleListener;

// Replace the annotation on the on(OrderPlaced event) method:
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Post-commit processing work in a separate transaction.
}
```

`@ApplicationModuleListener` is a shortcut for a **transactional + asynchronous** listener that runs in its own transaction after the event-publishing transaction commits successfully. Therefore, if switching the example to this annotation, the publishing business logic must have a **committed transaction**; do not use the minimal `placeOrder()` snippet above as proof that a transactional listener will always run. When applying this in a real project, combine with the Event Publication Registry if tracking and recovering incomplete executions is needed.

Switching from a synchronous listener to an asynchronous one changes **execution and transaction semantics**, but the nature of the `EVENT_LISTENER` edge remains a relationship where one module listens to another module's event type.

## 4. Comparing `EVENT_LISTENER` with Other Dependency Types

An application module can relate to another module through multiple dependency types. Common values seen in the module actuator include:

| Dependency type | Characteristics | Example |
| --- | --- | --- |
| `EVENT_LISTENER` | Source module declares a listener for an event exposed by target module | `inventory` listens to `OrderPlaced` from `order` |
| `USES_COMPONENT` | Source module has a dependency via a Spring component of target module | `order` injects `PaymentOperations` from `payment` |
| `DEFAULT` | Other type/source-code references not classified into the cases above | A type in source module references a DTO/API type of target module |

The `DependencyType` API in newer Spring Modulith releases also includes `ENTITY` to describe references to another module's entity. The list of types output by Actuator and documentation options can change across versions; when writing dependency-filtering code, use the enum of your running version.

**Important:** Two modules can have **multiple dependency types simultaneously**. If `inventory` both listens to `OrderPlaced` and injects a public Spring bean from `order`, the aggregated info in Actuator can contain:

```json
{
  "target": "order",
  "types": ["EVENT_LISTENER", "USES_COMPONENT"]
}
```

This is not contradictory data. It means at least two kinds of connections exist for the same pair of modules; inspect the source code if you want to remove bean coupling and keep only event communication.

## 5. Reading `EVENT_LISTENER` Correctly in the Module Graph and Actuator

### 5.1. Static architectural picture

Example graph considering only two modules:

```mermaid
flowchart LR
    I["inventory (listener)"] -->|"EVENT_LISTENER"| O["order (event owner)"]
```

Read the graph from left to right: **inventory depends on the event type belonging to order**. If the project also has `payment` and `order` injects `PaymentOperations`, there will be an additional `order → payment` edge under `USES_COMPONENT`. Do not merge the two edges erroneously because each edge reflects a different dependency reason.

### 5.2. Modulith endpoint JSON

When the application includes Spring Modulith Actuator (e.g., via `spring-modulith-starter-insight`) and exposes the endpoint, call:

```http
GET /actuator/modulith
```

An **illustrative** response snippet:

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      {
        "target": "order",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

In this structure:

- The `inventory` key is the identifier of the **source module** being described.
- `dependencies[]` contains outgoing dependencies from `inventory`.
- `target: "order"` is the **target module of the dependency**, and also the module declaring the event type.
- `types: ["EVENT_LISTENER"]` indicates *why* the module edge exists.

Do not swap the two ends simply because at runtime the event is emitted from `order`. The JSON holds the **architectural model**, not a history of events sent and processed.

Example Actuator configuration in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
```

Note that the actual URL also depends on `management.server.port`, base path, Spring Security, and endpoint configuration; production should restrict access to internal structural information.

### 5.3. What does having `EVENT_LISTENER` in the graph prove?

| Observation | Valid conclusion |
| --- | --- |
| Edge `inventory → order` with `EVENT_LISTENER` exists | Spring Modulith detected a listener in inventory for an event provided by order |
| No event was ever published | The edge **can still exist** because the model is derived from code structure |
| Edge exists yet listener didn't run in test | Check whether event was actually published, Spring beans/transactions/async, processing errors, configuration conditions |
| Some traces do not show the listener | May be due to sampling, missing instrumentation, or asynchronous context propagation |
| Event publish counter increases | An instrumented event publication occurred; does not conclude the listener succeeded |

Especially with `@ApplicationModuleListener`: because it is a post-commit and asynchronous listener, a successfully completed HTTP request does not prove the listener finished. You may need to monitor the Event Publication Registry, dedicated processing-status metrics, and traces of async tasks.

## 6. Filtering `EVENT_LISTENER` with the `ApplicationModules` API

Spring Modulith provides an architectural analysis API independent of starting an HTTP server. The following example directly retrieves `EVENT_LISTENER` dependencies from the `inventory` module:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class ModuleGraphTests {

    @Test
    void printInventoryEventListenerDependencies() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        var inventory = modules.getModuleByName("inventory")
            .orElseThrow();

        inventory.getDirectDependencies(
                modules, DependencyType.EVENT_LISTENER)
            .stream()
            .forEach(dependency -> System.out.printf(
                "%s -> %s : %s -> %s%n",
                inventory.getIdentifier(),
                dependency.getTargetModule().getIdentifier(),
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()
            ));
    }
}
```

Notable elements:

- `ApplicationModules.of(ShopApplication.class)` analyzes modules under the application package.
- `getModuleByName("inventory")` retrieves the listener module; if custom identifiers are configured, use the actual module name.
- `getDirectDependencies(modules, DependencyType.EVENT_LISTENER)` filters **direct dependencies** by type; it does not mix in transitive dependencies.
- `getSourceType()` and `getTargetType()` trace back to the Java types involved to explain **why** the edge exists.

If you want an architecture test with a clear PASS/FAIL outcome instead of printing to the console, use AssertJ:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class EventListenerDependencyTests {

    @Test
    void inventoryListensToEventOwnedByOrder() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();

        var inventory = modules.getModuleByName("inventory")
            .orElseThrow();

        var targets = inventory
            .getDirectDependencies(modules, DependencyType.EVENT_LISTENER)
            .stream()
            .map(it -> it.getTargetModule().getIdentifier().toString())
            .toList();

        assertThat(targets).contains("order");
    }
}
```

This test deliberately checks the **dependency edge**; it does not replace a test that publishes an event and verifies the listener processes the data properly. Additionally, `modules.verify()` checks the module boundary rules present in the model; it does not automatically enforce “only this exact `EVENT_LISTENER` edge is permitted”. To block unexpected new edges, also assert against the expected target modules and types according to your design.

## 7. Generating Documentation and Checking Module Boundaries

From the same `ApplicationModules` instance, `org.springframework.modulith.docs.Documenter` can be used to export module diagrams, for instance in a documentation-generating test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTests {

    @Test
    void writeModuleDiagram() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml();
    }
}
```

Imports belong in a test class in an appropriate package, with `spring-modulith-docs` added to the test classpath per the project's BOM version. Running the test outputs diagrams, from which you can check `EVENT_LISTENER` edges and remaining relationships. Label formatting and detail levels on diagrams depend on version and Documenter options; when you need to check the **exact type** of an edge, the `DependencyType.EVENT_LISTENER` filter API or `dependencies[].types` JSON from Actuator is a clearer source.

A classic architectural mistake: instead of using only the public `OrderPlaced` type, the `inventory` listener imports `com.example.shop.order.internal.OrderRepository`. In that case, alongside `EVENT_LISTENER`, a dependency on `order`'s internal implementation can appear and `modules.verify()` may flag a boundary violation. Fix the event contract or API between modules rather than “fixing” the graph by hiding the edge in documentation.

If using `@ApplicationModule(allowedDependencies = "...")` to restrict which modules can be referenced, make sure `inventory` is permitted to depend on `order`'s API according to design. Events reduce coupling, but do not exempt modules from declared module rules.

## 8. `EVENT_LISTENER`, Event Metrics, and Traces: How Do They Combine?

At runtime, three observability layers answer three kinds of questions:

| Data source | Question answered | Limitation |
| --- | --- | --- |
| Module graph: `EVENT_LISTENER` | “Which module registers a listener for which module's event?” | Static relationship; does not confirm an event was published |
| Event metrics | “How many events were published during this time window?” | Publication counter does not guarantee listener success |
| Distributed traces | “Which spans did an actual execution pass through, and how long did they take?” | Depends on instrumentation, sampling, and context propagation |

For example, when `inventory → order (EVENT_LISTENER)` exists in the graph yet orders do not reserve inventory:

1. Verify whether `OrderService` calls `publishEvent(new OrderPlaced(...))` in the business branch that actually executes.
2. If Micrometer/Actuator is available, check the event publication meter in the `order` module. An increasing publish metric only proves publication, not that the listener handled it.
3. For a synchronous `@EventListener`, check exceptions at publish time and listener configuration.
4. For `@ApplicationModuleListener`, verify the originating transaction **committed successfully**, async executor configuration, listener errors, and the Event Publication Registry when enabled.
5. If traces are enabled, inspect listener spans, trace sampling, and whether context is propagated across async tasks.
6. After fixing, use an integration test to prove the stock reservation business flow completes; do not rely solely on the presence of an edge in the graph.

Hypothetical example of diagnostic findings:

| Signal | Assessment | Next action |
| --- | --- | --- |
| Graph has `EVENT_LISTENER`, publish counter is 0 | Listener is registered, no publish seen in measured window | Inspect event-publishing branch and metric collection timing |
| Publish counter increments, listener logs errors | Event was published, processing failed | Check logs, publication status, and dependency errors inside listener |
| Event recorded, listener span missing | Incomplete trace or sampled out | Check instrumentation and propagation before drawing conclusions |
| Listener executed, yet graph also shows `USES_COMPONENT` | Beyond listening to events, there is a bean dependency between the two modules | Locate direct bean injections/calls to assess coupling |

**Security and cardinality:** When measuring event metrics, avoid using `orderId` or UUIDs as tags because that creates massive numbers of time series. Use module/event type as bounded tags; transaction identifiers can live in logs/traces per appropriate data protection policies.

## 9. Pitfalls to Avoid

| Misstatement | Accurate understanding |
| --- | --- |
| “`inventory → order (EVENT_LISTENER)` means inventory sends an event to order.” | Edge direction is **listener module → module owning the event type**. |
| “Since `EVENT_LISTENER` exists, the event was definitely published.” | The graph is analyzed from code, not runtime history. |
| “Having `EVENT_LISTENER` means the listener module must call the publisher's beans.” | A listener may only reference the event type; `USES_COMPONENT` describes component coupling. |
| “A pair of modules can only have one dependency type.” | Multiple types can appear in `dependencies[].types`. |
| “Synchronous `@EventListener` and `@ApplicationModuleListener` run identically.” | `@ApplicationModuleListener` is transactional, post-commit, and asynchronous. |
| “Increasing publish meter proves listener succeeded.” | Event publication and listener completion are separate states. |
| “No listener span seen, so `EVENT_LISTENER` does not exist.” | Sampling/instrumentation/propagation can prevent traces from showing the listener. |
| “`modules.verify()` passing guarantees no unintended design dependencies.” | Verification checks active rules; you must still compare the graph against the intended architectural contract. |

## 10. Practice Checklist

- [ ] Accurately state the meaning of `DependencyType.EVENT_LISTENER` and distinguish **dependency source/target** from **runtime publisher/consumer**.
- [ ] Create public event type `order.OrderPlaced` and a listener in `inventory`.
- [ ] Use `ApplicationModules.of(...).getModuleByName(...)` to locate the listener module.
- [ ] Filter with `getDirectDependencies(modules, DependencyType.EVENT_LISTENER)` and confirm the target is `order`.
- [ ] Run `modules.verify()` and check that module APIs are not misused.
- [ ] Reconcile with the Documenter diagram or `/actuator/modulith` endpoint; read `dependencies[].target` and `dependencies[].types` in the right direction.
- [ ] Publish a real event and verify listener completion separately from the dependency graph.
- [ ] If using `@ApplicationModuleListener`, inspect transactions, async executor, registry, and trace propagation as appropriate.
- [ ] Do not confuse `EVENT_LISTENER` with `USES_COMPONENT` or with event propagation spans in traces.

## References

- [Spring Modulith — DependencyType Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html): definitions of `EVENT_LISTENER`, `USES_COMPONENT`, and dependency types.
- [Spring Modulith — ApplicationModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): `getDirectDependencies()` and `getEventsListenedTo()`.
- [Spring Modulith — ApplicationModuleDependency Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html): accessing source/target types and dependency type.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): JSON structure from Modulith Actuator and observability support.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, and Event Publication Registry.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating diagrams and module documentation.
