# Relationship Between Packages, Spring Beans, Application Events, and Modules

In a Spring Boot application organized with Spring Modulith, the four concepts of **package**, **Spring bean**, **application event**, and **application module** are closely related yet not synonymous. Packages create the source code structure for Spring Modulith to identify modules. Beans are objects managed and wired by Spring at runtime. Application events are communication contracts between components. A module is an architectural boundary that groups classes serving a business capability and defines which parts are permitted to be used from the outside.

Understanding this relationship properly helps us answer four questions when designing a modular monolith:

- Which business module does the source code belong to?
- Which components are allowed to call which components directly?
- When two modules need to collaborate, should they use an API or an event?
- How do we verify that those boundaries remain intact as the application evolves?

## 1. Four Concepts from Four Perspectives

| Concept | Role | Primary Question |
|---|---|---|
| Package | Organizes classes and namespaces in source code | Where does this class live? |
| Spring bean | Object created, configured, and lifecycle-managed by Spring | Which objects are managed by Spring and injected where? |
| Application event | Message describing an event that occurred in the application | What do other modules need to know happened? |
| Application module | Business and architectural boundary inferred from package structure | Which module owns this functionality and API? |

A package can contain many kinds of classes: services, repositories, entities, DTOs, events, or utility classes. Not every class in a package is a bean. Conversely, a module typically contains multiple subpackages and multiple beans. An event is not a module either: it is a contract that a publishing module can provide for other modules to consume.

## 2. Packages Are the Foundation for Forming Modules

Spring Modulith uses the application's packages as the basis for building the application module model. With the default structure, direct subpackages of the application's root package are recognized as application modules. For example, if the startup class resides in `com.acme.shop`, the `order`, `inventory`, and `notification` packages can become three modules.

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── ReserveInventoryOnOrderPlaced.java
└── notification
    └── internal
        └── SendOrderConfirmation.java
```

In this example:

- `order` is the module managing orders.
- `inventory` is the module managing stock.
- `notification` is the module sending notifications.
- `internal` is the subpackage containing implementation details of the corresponding module.

By Spring Modulith's default convention, a module's root package is the exposed part; subpackages are considered internal. Therefore, `OrderManagement` and `OrderPlaced` placed directly in `order` can serve as the public API of the `order` module, while `OrderRepository` and `OrderEntity` in `order.internal` are implementation details.

This convention creates a verifiable boundary. A class in the `inventory` module should call `order`'s public API rather than directly importing `order`'s internal repository or entity.

### Internal Packages Are Not Automatically Locked Down by Java or Spring

The word `internal` in a package name does not create a special Java security or access-control mechanism. If a class is `public`, source code in another package can still import it whenever Java access rules allow. Spring component scanning can also detect beans located inside scanned subpackages.

Therefore, there are two perspectives to distinguish:

- **Java and Spring** govern how classes can be accessed, instantiated, and dependency-injected.
- **Spring Modulith** models which package belongs to which module, which parts are API and which parts are internal, and then verifies dependency relationships against that model.

Placing a class in an `internal` package is a way of expressing architectural intent. Upholding that intent requires verification through module rules, rather than relying solely on package names or developer discipline.

## 3. Spring Beans Reside Inside Modules

A Spring bean is an object managed by the IoC container. Stereotypes such as `@Component`, `@Service`, `@Repository`, `@Controller`, or `@Bean` methods in `@Configuration` can register beans into the `ApplicationContext`.

A module can contain many beans alongside non-bean classes. For example, the `order` module might have:

- `OrderManagement`: public facade for other modules to request creating or looking up orders.
- `OrderService`: internal bean orchestrating business logic.
- `OrderRepository`: internal bean for data access.
- `OrderEntity`: data representation class, typically not a Spring bean.
- `OrderPlaced`: event data type, also typically not a bean.

When a bean in module A injects a bean belonging to module B, A's source code must reference B's type. That dependency injection relationship creates a dependency relationship between the two modules from a source-code perspective. What matters is that the referenced type belongs to the API that module B deliberately exposes.

For example, a bean in `inventory` can depend on `OrderManagement` if that class is part of `order`'s API:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.order.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryAdjustmentService {

    private final OrderManagement orderManagement;

    InventoryAdjustmentService(OrderManagement orderManagement) {
        this.orderManagement = orderManagement;
    }

    // Inventory business operations using order's public API.
}
```

Here Spring is responsible for providing the `OrderManagement` bean to `InventoryAdjustmentService`. Spring Modulith cares about the architectural relationship created by the `inventory` module referencing a type belonging to the `order` module.

If `InventoryAdjustmentService` imports `com.acme.shop.order.internal.OrderRepository`, the application may still compile and Spring may still instantiate the bean. However, that relationship cuts into the internals of the `order` module, eliminating the ability to change the repository without affecting other modules. This is precisely the kind of dependency that the module model needs to detect.

## 4. Application Events Are Communication Contracts Between Modules

When a module needs to notify other modules about a business event, application events save the publisher from having to directly call beans of each recipient.

For example, after an order is created, the `order` module publishes an `OrderPlaced` event. The `inventory` module listens to reserve stock; the `notification` module listens to send a confirmation. The `order` module simply publishes the event and does not need to know how many listeners are handling it.

```mermaid
flowchart LR
    O[Module order] -->|publishes OrderPlaced| E((Application event))
    E -->|listener| I[Module inventory]
    E -->|listener| N[Module notification]
```

### The Event Type Must Be an Exposed Contract

If other modules need to receive the event, the event type must reside in the API surface exposed by the publishing module. With the default structure, you can place the event in the publishing module's root package:

```java
package com.acme.shop.order;

import java.util.List;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        List<OrderLine> lines
) {

    public record OrderLine(String productCode, int quantity) {}
}
```

An event should describe a business occurrence that has already happened, such as `OrderPlaced`, `PaymentCaptured`, or `ShipmentDispatched`. Its payload should contain the data recipients need for processing, typically identifiers and immutable values. Avoid putting JPA entities, repositories, or types from internal packages into the payload, as doing so leaks implementation details from the publishing module to receiving modules.

### Event-Publishing Module

An internal bean of `order` can use `ApplicationEventPublisher` to publish the event:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

@Service
class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void placeOrder(UUID orderId, List<OrderPlaced.OrderLine> lines) {
        // Validate and persist the order.
        events.publishEvent(new OrderPlaced(orderId, lines));
    }
}
```

This snippet illustrates where the event is published in the business flow. In a real application, `orderId` and `lines` are generated or obtained from order processing results before the event is published.

### Event-Receiving Module

A bean in `inventory` can register a listener using `@EventListener` or `@TransactionalEventListener`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.order.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ReserveInventoryOnOrderPlaced {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // Request stock reservation based on orderId and lines in the event.
    }
}
```

`@TransactionalEventListener` lets you bind when the listener executes to a transaction phase. In the example, the listener runs after the event-publishing transaction commits successfully. This is useful when subsequent processing needs to read already-committed data. If you use a standard `@EventListener`, the listener is invoked synchronously by default on the event-publishing thread; the execution timing and transaction context may therefore differ from a transaction-phase-bound listener.

### Events Reduce Direct Coupling but Do Not Eliminate All Dependencies

At runtime, `order` publishes the event and the listeners of `inventory` and `notification` react. However, from a source-code perspective, listeners still have to reference the `OrderPlaced` type. Therefore, receiving modules still depend on the event contract owned by the `order` module.

You can express these two directions as follows:

- **Runtime control flow:** `order` publishes the event; modules with registered listeners are invoked.
- **Source-code dependency:** `inventory` and `notification` reference the event type exposed by `order`.

Events keep the publishing module from depending on specific listeners. They do not make the event contract disappear, nor do they automatically turn the application into a distributed message broker system. Spring application events are an in-application communication mechanism; if durability, retries, or cross-process communication are required, an appropriate persistence and delivery mechanism must be designed.

## 5. Named Interfaces Extend the API Without Exposing an Entire Subpackage

Sometimes a module needs to keep most subpackages internal while still exposing a group of types with a clear purpose. Spring Modulith supports named interfaces to mark a subpackage as a named, publicly exposed interface.

For example, the `order` module can place integration contracts in `order.spi`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

Other modules can then depend on the `spi` named interface per module configuration, instead of arbitrarily accessing every subpackage of `order`. When using `allowedDependencies`, the module name and named interface name are declared in the form `order::spi`.

Named interfaces are suitable when distinguishing between API groups, such as a primary business API and an SPI for integration extensions. Do not create a named interface for every package; every additional exposed interface is a commitment that the module must maintain.

## 6. How Does Spring Modulith Verify Relationships Between Modules?

`ApplicationModules` builds the module model from the application's root package and analyzes dependency relationships between components. You can use `verify()` in an architectural test to check the model:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Verification helps detect architectural issues such as:

- A module accessing another module's internal package.
- Modules forming a dependency cycle.
- A module depending on a module or named interface not permitted by declared rules.

For example, the `inventory` module can declare that it is only allowed to depend on the `order` module:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order"
)
package com.acme.shop.inventory;
```

When you need to restrict the dependency to a named interface, you can declare `order::spi`. This configuration clarifies which module is permitted to use which contract, while enabling architectural tests to catch unexpected dependencies.

Note that `verify()` checks the architectural model inferred from source code and configuration. It does not replace business logic testing, transaction testing, or testing that listeners actually perform the right work.

## 7. Choosing Between Calling a Bean and Publishing an Event

Not all inter-module communication requires events. Choose the mechanism based on the semantics of the interaction:

| Scenario | Usually Appropriate Communication | Reason |
|---|---|---|
| Need to ask another module to perform an operation and get an immediate result | Call public API via bean | The caller needs the result or needs to know whether the operation succeeded |
| Need to announce an occurrence so one or more modules can react | Application event | The publisher does not need to know the list of recipients |
| Need to share a data type or stable contract | Public API or named interface | The contract is placed where ownership is clear |
| Need to access another module's repository, entity, or internal service | Redesign API or event | Internal access leaks implementation details |

A practical rule is: use an API call when you need to ask or command; use an event when you want to announce that a business event has happened. Do not publish events merely to avoid designing an API, and do not directly call another module's bean if the caller does not genuinely need a synchronous result.

## 8. Common Misconceptions

**Assuming every package is a module.** In the default structure, modules are identified from direct subpackages of the application's root package. Deeper packages are normally internal to a module unless marked as a named interface.

**Assuming a `public` class is automatically a module API.** `public` is Java's access level. A module's API also depends on package location and Spring Modulith's module model. A `public` class inside an internal package remains an implementation detail with respect to module boundaries.

**Assuming a Spring bean is itself a module.** A bean is an object managed by the container; a module is an architectural boundary. One module can contain many beans, whereas one bean does not create a new module.

**Assuming events eliminate all dependencies.** Listeners still reference the event type. Events reduce dependencies on implementations and recipient lists, yet the event contract still needs to be exposed and managed.

**Assuming application events are inherently delivered durably.** The in-memory event mechanism does not automatically guarantee retries after a process stops or message delivery across different applications. Durable delivery requirements need corresponding persistence and error-handling solutions.

## 9. Checklist When Designing a Module

When adding a feature to a modular monolith, check in order:

1. Which business capability does the feature belong to, and which module package should it live in?
2. Which classes are public API, and which classes belong in internal packages?
3. Are beans directly referencing only the APIs of other modules?
4. Is the interaction a request needing a result or a notification about an event that occurred?
5. Are the event type and payload within the public contract, without dragging in entities or internal classes?
6. Do dependency relationships create cycles or exceed `allowedDependencies`?
7. Does the `ApplicationModules.of(...).verify()` check run in the project's test workflow?

When packages, beans, and events are placed in their proper roles, a module becomes a business unit with clear boundaries: packages express structure, beans execute behavior, APIs and events define communication contracts, and Spring Modulith provides the model to verify those contracts over time.
