# Event Listeners Create Required Interfaces

## Required Interfaces in the Module Model

Spring Modulith models each application module through three parts: the API the module provides, the internal implementation, and the contracts the module needs from other modules. The third part is called the *required interface*.

A required interface is a concept in the architectural model. It does not mean Spring Modulith automatically generates a new Java interface. It describes the dependencies a module needs to perform its work, such as:

- Spring beans the module invokes via constructor or field injection.
- Application events for which the module registers listeners.
- Configuration properties published by other modules.

With event-based communication, the module publishing an event provides a contract; the module with a listener for that event requires that contract. Therefore, a listener creates a dependency relationship in the module model, even though the publishing module does not directly call the listener bean.

## How Does an Event Listener Create a Dependency Relationship?

Suppose an application has two modules:

- **orders** manages orders and publishes **OrderCompleted** when an order is completed.
- **inventory** listens to **OrderCompleted** to update inventory stock.

The interaction flow proceeds as follows:

~~~mermaid
flowchart LR
    O["orders<br/>publishes OrderCompleted"] -->|"Application event"| L["inventory<br/>listener receives event"]
    L -. "required interface:<br/>inventory needs orders event" .-> O
~~~

The solid arrow represents the runtime event flow. The dashed arrow represents the dependency direction in the architectural model: **inventory** depends on the event contract provided by **orders**.

This dependency direction is critical. **orders** does not need to know which module will handle **OrderCompleted**. When a new module registers a listener, the publishing module does not have to modify its source code to call the new module. Nevertheless, the architectural model still records that the receiving module must know the published event type.

## Example with @ApplicationModuleListener

Suppose the application's root package is **com.acme.shop**:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── OrderCompleted.java
└── inventory
    └── InventoryOrderCompletedListener.java
~~~

In this example, **OrderCompleted** resides directly in the root package of the **orders** module. The root package is the module's default API, so other modules can reference this public event type.

### Publishing Module

Declare the event as a public data type:

~~~java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
~~~

**OrderManagement** publishes the event after completing the business state change:

~~~java
package com.acme.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        // Perform the order status transition to COMPLETED.

        events.publishEvent(new OrderCompleted(orderId));
    }
}
~~~

**ApplicationEventPublisher** is Spring Framework's event publishing mechanism. The **orders** module simply publishes the business event after performing the required state change. It does not need to reference **InventoryOrderCompletedListener**.

### Receiving Module

The **inventory** module registers a listener:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory stock based on the completed order.
    }
}
~~~

The **OrderCompleted** parameter type indicates that the listener receives events published by the **orders** module. Spring Modulith can use this relationship to determine that the **inventory** module requires the event contract of **orders**.

**@ApplicationModuleListener** is Spring Modulith's recommended way to declare listeners for cross-module integration. This annotation combines handling the event after the publishing transaction commits, executing asynchronously, and running the listener in a separate transaction (**REQUIRES_NEW**). As a result, the listener's work is decoupled from the initial business transaction.

If synchronous processing or different transaction semantics are needed, choose the Spring listener mechanism suited to the requirements. Regardless of the annotation chosen, the event type remains the contract that the receiving module must use.

## Required Interfaces Differ from Spring Bean Calls

There are two common ways for the **inventory** module to use functionality from **orders**.

**Direct Spring bean call:** **inventory** injects a public bean from **orders**. The model records the dependency via the bean type the module uses.

~~~java
@Component
class InventoryService {

    private final OrderQuery orderQuery;

    InventoryService(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }
}
~~~

**Receiving application events:** **inventory** declares a listener receiving **OrderCompleted**. The model records the dependency via the event type the listener handles.

~~~java
@Component
class InventoryOrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Handle event.
    }
}
~~~

Both create a required interface for **inventory**, yet express two different forms of interaction:

| Form | Contract the module requires | Runtime relationship |
|---|---|---|
| Spring bean dependency | Bean/API type of the providing module | Consuming module calls the bean |
| Event listener | Published application event type | Publishing module emits event, listener receives event |

With a bean call, the consuming module usually knows the component providing the functionality directly. With events, the publishing module does not need to know the list of consumers. This reduces direct coupling and makes it easier to add more consumers.

## Publishing Events via Named Interfaces

As the number of types in a module grows, the development team may place events in a separate package to distinguish integration contracts from implementation. That package must be published with a named interface if other modules need to reference the types inside it.

For example, move the event to **com.acme.shop.orders.events**:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The event type resides in this package:

~~~java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
~~~

The **inventory** listener imports the type from the named interface:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory stock.
    }
}
~~~

If the **inventory** module explicitly declares allowed dependencies, it can be restricted to the **events** named interface of **orders**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
~~~

The **orders::events** syntax specifies the exact target module and named interface allowed for use. This declaration lets consumers access the event contract without opening all implementation packages of **orders**.

If **allowedDependencies** is not explicitly declared, Spring Modulith still applies the module's default visibility rules. Either way, the referenced event type must reside within the API published by the source module.

## Verifying Required Interfaces Created from Listeners

Module structure can be checked using **ApplicationModules.verify()**:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

During verification, Spring Modulith analyzes the package structure and dependency relationships expressed in the source code, including the event types handled by module listeners. Several issues can be detected:

- A listener references an event type belonging to another module's internal package.
- A consuming module uses an event contract not published by the source module.
- An event dependency does not match the declared **allowedDependencies** list.
- Package organization causes the event type to belong to a different module than the development team intended.

If a listener fails to compile because the event type is inaccessible, check the package and Java visibility first. If the code compiles but architectural verification fails, read the message to identify the source module, consuming module, and involved named interface.

## Common Misconceptions

**Assuming listeners make the publishing module depend on consumers.** The required interface relationship goes from the module with the listener to the module owning the event type. The publishing module does not need to know consumers.

**Assuming a required interface is an auto-generated Java interface.** It is a description of dependency contracts in the module model. The event type remains a class or record defined by the application.

**Placing an event in an internal package and expecting other modules to use it.** If an event is an integration contract, place it in the default API package or publish a separate package with **@NamedInterface**.

**Assuming using events eliminates architectural dependencies.** Events reduce direct runtime coupling, but consumers still depend on the structure and meaning of the event type. Changes to the event contract can still affect consumers.

**Using events for every call.** If the caller needs an immediate result to proceed with a business decision, a query API or service call may be more appropriate. Events are suited when a module wants to announce something that has happened for interested modules to process independently.

**Confusing the dependency model with a guarantee of successful event processing.** Spring Modulith recognizing a required interface does not by itself guarantee the listener completes successfully. For high reliability requirements, consider the Event Publication Registry to track publications and support retries when a listener fails.

## Practice Exercise

A shop system has three modules: **orders**, **inventory**, and **notifications**. When an order completes, **orders** publishes **OrderCompleted**; **inventory** updates stock and **notifications** sends an email to the customer.

Identify:

1. Which module provides the event contract?
2. Which modules have a required interface depending on the **orders** event?
3. Does the dependency direction in the model go from the publishing module to the listener, or from the listener to the module owning the event?
4. If **OrderCompleted** is moved to the **orders.events** package, what must be declared so consumers are allowed to use the event type?
5. When adding the **notifications** module, do you need to modify **OrderManagement** to call the new module directly?

Expected outcome: **orders** provides the event contract; **inventory** and **notifications** both have required interfaces referencing that event. The architectural dependency direction runs from each consumer to **orders**. If the event sits in a dedicated package, publish the package with a named interface and grant only the needed dependency permission. **OrderManagement** continues publishing events without needing to know its consumers.

## Completion Criteria

You have mastered this topic when you can explain why an event listener creates a required interface, accurately determine the dependency direction between the publishing module and receiving module, organize event types in a public API or named interface, and use **ApplicationModules.verify()** to check that contract.

References:

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ApplicationModule API — getEventsListenedTo](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
