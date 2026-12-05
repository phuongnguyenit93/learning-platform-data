# Adding an Event Listener and Inspecting the Dependency Graph

In a modular monolith, a module can announce that a business action has occurred by publishing an application event. Other modules register listeners to react to that event. This integration style lets the publishing module remain unaware of which modules are interested.

In this hands-on exercise, the **orders** module publishes an **OrderPlaced** event; the **inventory** module listens and reserves stock. After implementing it, you will use Spring Modulith to inspect the dependency graph and distinguish two directions:

- **Source-code dependency:** **inventory** depends on the event contract exposed by **orders**.
- **Runtime event flow:** **orders** publishes **OrderPlaced**, then the listener in **inventory** receives the event.

These two directions differ. Understanding this distinction is a key goal of the exercise.

## 1. Expected Outcomes

After completing this exercise, you will be able to:

1. Expose an event type in a Named Interface of the publishing module.
2. Publish an event via **ApplicationEventPublisher** inside a business transaction.
3. Register a listener with **@ApplicationModuleListener** in the consuming module.
4. Declare **allowedDependencies** matching the Named Interface containing the event.
5. Inspect dependencies of type **DependencyType.EVENT_LISTENER**.
6. Inspect the dependency graph and explain why dependency direction differs from event flow direction.
7. Diagnose common errors when an event type is unexposed or a dependency is not permitted.

## Preparing Dependencies

The example uses **ApplicationModuleListener** from the Spring Modulith Events API. If your project does not already include this artifact, add the Maven dependency; the version can be managed by the Spring Modulith BOM:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-api</artifactId>
</dependency>
~~~

The **ApplicationModules**, **ApplicationModule**, and **DependencyType** APIs belong to Spring Modulith's core module. This exercise assumes the project already has the core module and Spring transaction support.

## 2. Scenario and Initial Structure

Assume an application with two Application Modules under root package **com.acme.shop**:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── events
│   └── internal
└── inventory
    ├── package-info.java
    └── internal
        ├── InventoryService.java
        └── OrderPlacedListener.java
~~~

The **orders** module is responsible for creating and managing orders. The **inventory** module manages stock available to reserve for orders.

Suppose during development **OrderManagement** directly calls the **InventoryService** bean:

~~~java
@Service
public class OrderManagement {

    private final InventoryService inventory;

    OrderManagement(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        // Save order.
        inventory.reserve(orderId);
    }
}
~~~

This is a component dependency from **orders** to **inventory**. The orders module must know about inventory's bean to complete its use case. Later, if modules for sending emails, calculating loyalty points, or updating sales analytics are added, **OrderManagement** would keep accumulating new dependencies.

We will replace that direct call with a meaningful business event.

## 3. Step 1 — Expose the Event Contract in the orders Module

Create a package dedicated to event contracts:

~~~text
src/main/java/com/acme/shop/orders/events
~~~

Place **package-info.java** in this package:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The Named Interface **events** exposes event types that other modules are permitted to reference. Create the **OrderPlaced.java** event:

~~~java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
~~~

An event carries only the data consumers need to process it. In this example, **orderId** is enough for inventory to look up data it owns. Avoid embedding JPA entities or repositories from orders inside the event, as that couples consumers to the publisher's implementation details.

**Checkpoint:** **OrderPlaced** lives in **com.acme.shop.orders.events**, and that package is exposed with **@NamedInterface("events")**.

## 4. Step 2 — Declare the Permitted Dependency in the inventory Module

The inventory module is the consumer because it imports the event type from orders. Place the allowlist on inventory's root package in **inventory/package-info.java**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.inventory;
~~~

The **orders :: events** expression consists of:

- **orders**: logical identifier of the event-publishing module.
- **events**: name of the Named Interface exposing the event type.

This declaration allows inventory to reference the event contract. It does not grant inventory access to repositories or the **orders.internal** package.

If the inventory module already declares **allowedDependencies**, append **orders :: events** to the existing list rather than replacing other valid dependencies.

## 5. Step 3 — Publish the Event from the orders Module

Replace the direct dependency on **InventoryService** with Spring's **ApplicationEventPublisher**.

Example **OrderManagement.java**:

~~~java
package com.acme.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.acme.shop.orders.events.OrderPlaced;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        // 1. Create and save the order.
        // 2. Complete orders's business state changes.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

**OrderManagement** does not import **InventoryService** and needs no knowledge of how many listeners care about **OrderPlaced**. It simply publishes the event after performing its own business state changes.

Publishing the event inside a transaction ensures transactional listeners only execute once the publishing transaction commits successfully. If the transaction rolls back, **@TransactionalEventListener** listeners using the default **AFTER_COMMIT** phase do not fire.

## 6. Step 4 — Add an Event Listener in the inventory Module

Create the listener in inventory's internal package, for example **inventory/internal/OrderPlacedListener.java**:

~~~java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Component;
import org.springframework.modulith.events.ApplicationModuleListener;

import com.acme.shop.orders.events.OrderPlaced;

@Component
public class OrderPlacedListener {

    private final InventoryService inventory;

    public OrderPlacedListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        inventory.reserve(event.orderId());
    }
}
~~~

The listener uses **InventoryService** from the same inventory module. The only cross-module dependency in the example is the **OrderPlaced** event type belonging to the **orders :: events** Named Interface.

Spring Modulith's **@ApplicationModuleListener** is a shortcut for an asynchronous transactional event listener running in its own transaction with **REQUIRES_NEW** propagation. The listener runs after the publishing transaction commits. If the application has not enabled async support yet, enable it with **@EnableAsync** on the application configuration:

~~~java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {
}
~~~

If the application already configures async execution, there is no need to add **@EnableAsync** again.

**Note:** because the listener runs asynchronously, **placeOrder()** may return before **inventory.reserve()** finishes. Do not write runtime tests assuming the listener has already executed the moment the publisher returns.

## 7. Step 5 — Verify the Dependency Graph with ApplicationModules

Create an architecture test in the test source set:

~~~java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class ModuleDependencyGraphTests {

    @Test
    void inventoryDependsOnOrdersThroughAnEventListener() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class).verify();

        ApplicationModule inventory = modules.getModuleByName("inventory")
            .orElseThrow();

        var eventDependencies = inventory.getDirectDependencies(
            modules, DependencyType.EVENT_LISTENER);

        assertThat(eventDependencies.containsModuleNamed("orders")).isTrue();

        var componentDependencies = inventory.getDirectDependencies(
            modules, DependencyType.USES_COMPONENT);

        assertThat(componentDependencies.containsModuleNamed("orders")).isFalse();
    }
}
~~~

What the test checks:

1. **ApplicationModules.of(ShopApplication.class)** constructs the application model from the application class.
2. **verify()** validates the dependency graph, API exposure, and **allowedDependencies**.
3. **getModuleByName("inventory")** retrieves the consumer module.
4. **getDirectDependencies(modules, DependencyType.EVENT_LISTENER)** retrieves only direct dependencies recognized as event listeners.
5. **containsModuleNamed("orders")** confirms inventory has an event-listener dependency on orders.
6. Checking **USES_COMPONENT** confirms the example no longer has a direct component dependency from inventory to orders.

You can also assert which event type inventory listens to:

~~~java
import com.acme.shop.orders.events.OrderPlaced;

assertThat(inventory.getEventsListenedTo(modules))
    .extracting(eventType -> eventType.getName())
    .contains(OrderPlaced.class.getName());
~~~

**getEventsListenedTo(modules)** returns the event types for which the current module declares listeners. This verifies that the event contract is recognized in the application model, independent of whether the listener has fired at runtime.

## 8. Step 6 — Print Dependency Edge Details

**ApplicationModuleDependencies.stream()** yields **ApplicationModuleDependency** objects to inspect source type, target type, and dependency type.

Add the following snippet to the test or a diagnostic method:

~~~java
eventDependencies.stream().forEach(dependency ->
    System.out.printf(
        "%s --[%s]--> %s | source=%s | target=%s%n",
        inventory.getIdentifier(),
        dependency.getDependencyType(),
        dependency.getTargetModule().getIdentifier(),
        dependency.getSourceType().getName(),
        dependency.getTargetType().getName()
    )
);
~~~

Illustrative output:

~~~text
inventory --[EVENT_LISTENER]--> orders
  source=com.acme.shop.inventory.internal.OrderPlacedListener
  target=com.acme.shop.orders.events.OrderPlaced
~~~

The output shows:

- **Source type** is the type in inventory declaring the listener.
- **Target type** is the event type exposed by orders.
- **Target module** is the module owning the event contract.
- **Dependency type** is **EVENT_LISTENER**.

Arrows in the dependency graph point from the consuming module to the module owning the referenced type. Therefore, the edge is **inventory -> orders**.

## 9. Distinguishing the Dependency Graph from Runtime Event Flow

This is the single most important observation in this exercise.

**Source-code dependency graph:**

~~~text
inventory
    |
    | EVENT_LISTENER
    v
orders :: events
~~~

**Runtime event flow:**

~~~text
orders
  |
  | publishes OrderPlaced
  v
inventory listener
  |
  v
InventoryService.reserve(...)
~~~

The two diagrams answer two different questions:

| Perspective | Direction | Meaning |
|---|---|---|
| Dependency graph | **inventory -> orders** | The listener in inventory references the event contract owned by orders |
| Runtime event flow | **orders -> inventory** | Orders publishes the event; inventory receives and processes it |

The event-publishing module does not need to reference any consumer bean or class. Thus, when using only event contracts, orders creates no component dependency on inventory.

**DependencyType.EVENT_LISTENER** also differs from **DependencyType.USES_COMPONENT**. With **USES_COMPONENT**, the target module must be bootstrapped for the source module to use its component. With **EVENT_LISTENER**, the dependency arises from listening to an exposed event; the target module does not need to be bootstrapped as a component dependency to run the source module.

## 10. Step 7 — Observing the Full Module Graph

You can print each module's direct dependencies:

~~~java
modules.stream().forEach(module -> {
    var dependencies = module.getDirectDependencies(modules);

    dependencies.stream().forEach(dependency ->
        System.out.printf(
            "%s --[%s]--> %s%n",
            module.getIdentifier(),
            dependency.getDependencyType(),
            dependency.getTargetModule().getIdentifier()
        )
    );
});
~~~

To generate PlantUML component diagrams, use **Documenter**:

This snippet is optional and requires the **spring-modulith-docs** artifact on the test classpath:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <scope>test</scope>
</dependency>
~~~

~~~java
import org.springframework.modulith.docs.Documenter;

new Documenter(modules)
    .writeModulesAsPlantUml()
    .writeIndividualModulesAsPlantUml();
~~~

The overview diagram displays all Application Modules and their relationships. Individual module diagrams focus on a single module and the modules it directly depends on. You can compare the diagrams with the printed **ApplicationModuleDependencies** output to identify which edges are **EVENT_LISTENER**.

By default, Documenter writes diagrams to the **spring-modulith-docs** directory inside the build directory, such as **target/spring-modulith-docs** with Maven.

## 11. Step 8 — Comparing Before and After Using Events

If prior to this exercise orders directly called an inventory bean:

~~~text
orders --[USES_COMPONENT]--> inventory
~~~

After switching to publishing an event and listening:

~~~text
inventory --[EVENT_LISTENER]--> orders
~~~

At runtime, the event still flows from orders to inventory. The refactoring changes how modules reference each other in source code:

- Orders depends only on Spring's **ApplicationEventPublisher** and the event type it owns.
- Inventory depends on the public event contract **orders :: events**.
- Inventory does not need to import **OrderManagement** or call an orders bean directly.
- Orders does not need to know **OrderPlacedListener** exists.

If any class in orders still injects **InventoryService**, the **orders -> inventory** dependency persists. Adding an event listener does not automatically remove old direct calls; locate and remove them if your goal is event-driven integration.

## 12. Negative Experiments to Understand Enforcement Rules

Apply each change below one at a time, re-run the architecture test, and restore configuration after observing the error.

### Experiment A — Remove the events Named Interface

Temporarily remove or rename **@NamedInterface("events")** from **orders/events/package-info.java**.

Expected: inventory is importing **OrderPlaced** from an unexposed package. **ApplicationModules.verify()** reports an access violation.

Restore **@NamedInterface("events")** so the event contract is exposed again.

### Experiment B — Remove inventory's Allowlist Entry

Temporarily remove **orders :: events** from inventory's **allowedDependencies** while the module still declares an allowlist.

Expected: the dependency on orders is no longer in the allowed list, so verification reports a disallowed dependency.

Restore the **orders :: events** entry.

### Experiment C — Replace the Listener with a Direct Bean Call

Temporarily inject a bean from the orders module into inventory or call **OrderManagement** directly.

Expected: the dependency is detected under the corresponding component/type reference type rather than purely **EVENT_LISTENER**. If the consuming module has not permitted that dependency, verification fails.

Restore the event listener to preserve the original design.

## 13. Notes on Transactions and Event Reliability

**@ApplicationModuleListener** combines asynchronous processing, a transactional event listener, and a separate transaction with **REQUIRES_NEW**. This ensures the listener runs after the publishing transaction commits and isolates inventory's processing transaction from orders's original transaction.

Several consequences to keep in mind:

- If no transaction is active when publishing the event, a **@TransactionalEventListener**-based listener does not fire under the default phase.
- Because the listener is asynchronous, a processing failure does not necessarily roll back orders's original transaction.
- When listeners can fail or the process can crash between event publication and listener execution, consider Spring Modulith's Event Publication Registry to record publications and support recovery.
- The Event Publication Registry requires an appropriate persistence implementation to store publications durably. Simply adding a listener does not guarantee durable event persistence.

In this exercise, the architecture test verifies only event contracts and the dependency graph. It does not prove that the listener successfully executed inside a Spring ApplicationContext.

## 14. Completion Checklist

- [ ] **OrderPlaced** is a public event type in package **orders.events**.
- [ ] Package **orders.events** is exposed with **@NamedInterface("events")**.
- [ ] The inventory module permits **orders :: events**.
- [ ] **OrderManagement** publishes the event via **ApplicationEventPublisher** inside a transaction.
- [ ] **OrderPlacedListener** uses **@ApplicationModuleListener**.
- [ ] The listener calls only inventory's internal service.
- [ ] **ApplicationModules.verify()** PASSES.
- [ ] **inventory.getDirectDependencies(modules, EVENT_LISTENER)** contains orders.
- [ ] **inventory.getDirectDependencies(modules, USES_COMPONENT)** does not contain orders once direct calls are removed.
- [ ] Can explain why the dependency graph points **inventory -> orders** while runtime event flow moves **orders -> inventory**.
- [ ] Inspected detailed dependency edges or component diagrams.

## 15. Self-Check Questions

1. Why must **OrderPlaced** belong to a Named Interface if inventory imports that event type?
2. Which module owns the event contract and which module owns the listener?
3. Why does the dependency graph show **inventory -> orders** when events are published from orders to inventory?
4. How does **EVENT_LISTENER** differ from **USES_COMPONENT** when bootstrapping modules?
5. If inventory still injects **OrderManagement**, what additional dependency type appears in the graph?
6. Why can **ApplicationModules.verify()** PASS even if the runtime listener has never been invoked?
7. What can happen if an event is published outside a transaction when the listener uses **@ApplicationModuleListener**?
8. When a listener fails to process an event, how does the Event Publication Registry help?

## References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): publishing events, **@ApplicationModuleListener**, transaction semantics, and the Event Publication Registry.
- [Spring Modulith Javadoc — ApplicationModuleListener](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): annotation combining async transactional event listener and **REQUIRES_NEW** transaction.
- [Spring Modulith Javadoc — DependencyType](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html): meaning of **EVENT_LISTENER**, **USES_COMPONENT**, **ENTITY**, and **DEFAULT**.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **getDirectDependencies()**, **getEventsListenedTo()**, and dependency APIs.
- [Spring Modulith Javadoc — ApplicationModuleDependencies](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html): **containsModuleNamed()**, **stream()**, and **uniqueModules()**.
- [Spring Modulith Javadoc — ApplicationModuleDependency](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html): source type, target type, target module, and dependency type.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): **ApplicationModules.verify()** and module boundary rules.
- [Spring Modulith Javadoc — Documenter](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html): generating PlantUML component diagrams for all modules and individual modules.
