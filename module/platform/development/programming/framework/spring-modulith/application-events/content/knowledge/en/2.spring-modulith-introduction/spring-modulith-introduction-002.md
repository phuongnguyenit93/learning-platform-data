# What Is an Application Module in Spring Modulith?

## 1. From a Spring Boot Application to Business Modules

In a Spring Boot application, Java classes are typically organized into packages. As the number of features grows, splitting packages merely into `controller`, `service`, and `repository` is no longer enough to answer critical questions: *which code is responsible for placing orders, who is allowed to call into inventory, and which features will be affected when one feature changes?*

An **application module** in **Spring Modulith** is an organizational unit **aligned with a business capability** inside the same application. Each module owns the source code and rules for a slice of the business domain, defines what can be used by other modules, and restricts dependencies reaching into internal details. Modules typically run in the same process and are packaged and deployed together as a single Spring Boot application.

For example, an e-commerce system has these capabilities:

- `catalog`: manages products and display information.
- `ordering`: receives, processes, and manages orders.
- `inventory`: manages stock quantities.
- `notification`: sends notifications to customers.

Each capability can be an application module. As a result, the system remains a **modular monolith** (a single deployable application with clear module boundaries), instead of being forced to split into multiple microservices solely to separate responsibilities.

> **Key point:** An application module is an architectural and business boundary. Java packages help represent that boundary; Spring Modulith helps detect, describe, verify, and support how modules collaborate with one another.

## 2. How Does Spring Modulith Detect a Module?

In the default organization style, Spring Modulith treats **direct** subpackages under the Spring Boot application's root package as application modules. Deeper packages usually belong to the internal portion of the corresponding module.

For example:

```text
com.example.shop
├── ShopApplication.java                 <- @SpringBootApplication
├── catalog/                             <- application module: catalog
│   ├── ProductCatalog.java              <- public API
│   └── internal/
│       └── JpaProductRepository.java    <- internal implementation
├── ordering/                            <- application module: ordering
│   ├── Ordering.java                    <- public API
│   ├── OrderPlaced.java                 <- public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── OrderRepository.java
├── inventory/                           <- application module: inventory
│   ├── Inventory.java                   <- public API
│   └── internal/
│       └── StockManagement.java
└── notification/                        <- application module: notification
    └── internal/
        └── OrderNotificationListener.java
```

Example of the main application class:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this structure, `com.example.shop.ordering` is a module; `com.example.shop.ordering.internal` **does not automatically become a peer module**. It is a subpackage of `ordering`.

This leads to two levels that need to be distinguished:

| Concept | Role | Example |
| --- | --- | --- |
| Application module | Architectural unit aligned with a business function | `ordering`, `inventory` |
| Module root package | Location for types that other modules can use by default | `com.example.shop.ordering` |
| Internal package | Contains implementation that other modules should not reference directly | `com.example.shop.ordering.internal` |
| Module API | Contract that the module intentionally exposes to the outside | `Ordering`, `OrderPlaced` |

An application can customize how modules are identified; the direct-subpackage rule above is the **easiest default starting point**, not an immutable rule for every project.

## 3. What Should an Application Module Contain?

### 3.1. Focused Business Responsibility

`ordering` is responsible for placing orders, persisting state, and enforcing order-related rules. `notification` is responsible for sending notifications; it must not arbitrarily modify order state through `ordering`'s repository.

When organized by business capability, common changes to a feature stay within the same module. This reduces having to simultaneously edit multiple technical packages scattered across the entire application.

### 3.2. Public API and Internal Implementation

Suppose `ordering` wants to let other modules create orders via a simple contract:

```java
// com/example/shop/ordering/PlaceOrder.java
package com.example.shop.ordering;

import java.util.UUID;

public record PlaceOrder(UUID productId, int quantity) {}
```

```java
// com/example/shop/ordering/Ordering.java
package com.example.shop.ordering;

import java.util.UUID;

public interface Ordering {
    UUID place(PlaceOrder command);
}
```

The implementation goes in the `internal` subpackage:

```java
// com/example/shop/ordering/internal/OrderApplicationService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPlaced;
import com.example.shop.ordering.Ordering;
import com.example.shop.ordering.PlaceOrder;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService implements Ordering {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    OrderApplicationService(OrderRepository repository,
                            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder command) {
        UUID orderId = repository.create(
                command.productId(), command.quantity());
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

In the example, `OrderRepository` is an infrastructure interface **defined by the `ordering` module itself**; storage implementation and configuration are omitted to keep the focus on module boundaries. The code snippets serve as architectural illustrations rather than a complete standalone runnable project.

`Ordering` and `PlaceOrder` reside in the root package, so they are exposed for other modules to use. `OrderApplicationService` and `OrderRepository` are in `internal`, making them private details of `ordering`. Java's `public` keyword and the concept of an *application module's public API* are two different things: even a `public` class inside `internal` should not become a dependency target for another module.

### 3.3. Intentional Dependencies

Suppose `notification` needs to read order information to build an email body. It can call a published API of `ordering` or receive business events published by `ordering`. It **should not** directly call `ordering.internal.OrderRepository`.

```mermaid
flowchart LR
    O[ordering] -->|OrderPlaced| N[notification]
    I[inventory] -->|public API when needed| O
    N -.->|Do not reference directly| R[ordering.internal]
```

The arrows show communication or dependency direction at the architectural level, not that the two modules are deployed independently or communicate over HTTP. In a monolithic Spring Boot application, both method calls and event publishing can take place within the same JVM.

## 4. Modules Communicating via Application Events

One reason to clearly define application modules is to **reduce direct dependencies** between features. With Spring Modulith, a module can publish an event indicating what happened; interested modules register their own listeners.

### 4.1. Event-Publishing Module

`ordering` declares an event type in the module's API section:

```java
// com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

In the `place()` method above, after recording the order, `ordering` calls:

```java
events.publishEvent(new OrderPlaced(orderId));
```

`OrderPlaced` expresses an **event that has occurred**. It describes a business fact rather than issuing a specific command like `SendConfirmationEmail`. Consequently, `ordering` does not need to know how many modules will react to that event or how each module handles it.

### 4.2. Event-Receiving Module

`notification` can listen to the event using `@ApplicationModuleListener`:

```java
// com/example/shop/notification/internal/OrderNotificationListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {
    private final ConfirmationSender sender;

    OrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendForOrder(event.orderId());
    }
}
```

`ConfirmationSender` is a private component of `notification` used to send notifications; its implementation is omitted. The listener belongs to the **receiving module**, while the event type belongs to the **publishing module's API**.

The execution flow can be viewed as follows:

```mermaid
sequenceDiagram
    participant Client as Client
    participant O as ordering
    participant DB as Database
    participant N as notification
    Client->>O: place(PlaceOrder)
    O->>DB: Save order
    O->>O: publishEvent(OrderPlaced)
    O-->>Client: orderId
    Note over O,N: Post-commit listener with @ApplicationModuleListener
    O-->>N: OrderPlaced(orderId)
    N->>N: Send confirmation
```

In Spring Modulith, `@ApplicationModuleListener` is the go-to choice for cross-module event listening: it combines transactional event handling with asynchronous execution and a dedicated listener transaction. Under the common pattern shown in this example, the listener is triggered **after the order placement transaction commits successfully**. As a result, notification sending does not need to live inside `ordering`'s business transaction.

Let's distinguish three common options:

| Mechanism | Key Characteristics | Best Suited When |
| --- | --- | --- |
| Direct module API call | Caller knows the contract and receives the result or error immediately | Immediate information or a decision is needed to complete the business operation |
| `@EventListener` | Standard application event listener; synchronous at publish time by default unless configured otherwise | Simple tasks that do not need separation across transaction boundaries |
| `@ApplicationModuleListener` | Transactional listener, typically running asynchronously after commit in its own transaction | Reacting to an already-completed change, such as sending notifications |

**Note on reliability:** Publishing internal events does not automatically turn an application into an *exactly-once* event delivery system. If the process stops between commit and listener execution, or if the listener fails, a mechanism is needed to track and finish reprocessing. Spring Modulith provides the **Event Publication Registry** to record events published to transactional listeners and track incomplete executions; durable persistence, retry/resubmission, and idempotency must be configured, designed, and tested according to your needs. A listener that sends emails or updates data should be resilient to reprocessing.

This forms the foundation for diving deeper into publishers, listeners, `AFTER_COMMIT`, the registry, retries, testing, and event observability in subsequent lessons of this learning module.

## 5. How Does Spring Modulith Protect Module Boundaries?

Clear package naming only establishes the initial structure. When developers accidentally import an `internal` class from another module, the Java application can still compile. Spring Modulith provides a module model to **verify architectural rules**.

### 5.1. Verifying Inter-Module Dependencies

Example of an architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void respectsApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(...)` builds the module model from the application. `verify()` checks rules such as cyclic dependencies between modules and invalid access to internal types, along with configured restrictions. This test requires the appropriate Spring Modulith and JUnit dependencies in the project.

Example of an invalid dependency:

```java
// Inside notification: avoid doing the following.
import com.example.shop.ordering.internal.OrderRepository;
```

`notification` would become tightly coupled to how `ordering` stores data. Changing the repository could force changes in other modules; module boundary checks help catch this issue early.

### 5.2. Restricting Allowed Module Dependencies

You can use `@ApplicationModule` in `package-info.java` to add module metadata and declare allowed module dependencies:

```java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"ordering"})
package com.example.shop.notification;
```

When declared this way, dependencies between `notification` and other modules are checked against the `allowedDependencies` list. This turns architectural conventions into verifiable rules. `allowedDependencies` **does not** automatically grant access to `ordering.internal`; the target module's API must still be respected.

A project should include these checks in its test/CI pipeline to catch violations as soon as code changes are made.

### 5.3. Named Interfaces When Exposing Part of a Subpackage

By default, the public API lives primarily in the module's root package. Sometimes a module has multiple contract groups, such as `ordering.events` dedicated to events. Spring Modulith allows exposing a **named interface** instead of forcing all public types into the same package:

```java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

Then, a module with restricted dependencies can reference the named interface using a name like `ordering::events`. This is an API design tool and should only be used when contracts genuinely need clear separation; for small modules, keeping public types in the root package is usually easier to understand.

## 6. How Does an Application Module Differ from a Package, Maven Module, and Microservice?

| Aspect | Java package | Maven/Gradle module | Spring Modulith application module | Microservice |
| --- | --- | --- | --- | --- |
| Primary goal | Group Java types by namespace | Organize builds and dependencies between artifacts | Define business capability boundaries within an application | Split functionality into independently deployable services |
| Management unit | Namespace/package | Build project or subproject | Module detected/described by Spring Modulith | Separate process/service |
| Deployment | Does not dictate deployment model | Can produce a separate JAR | Usually shares a Spring Boot application | Usually deployed independently |
| Collaboration | Imports, method calls | Dependencies between artifacts | Public API, named interfaces, application events | HTTP, messaging, gRPC, etc. |
| Architectural control | Mainly via Java visibility and conventions | Build dependencies | Checks module relationships and boundaries | Network contracts and runtime controls |

These concepts can be **combined**; they are not mutually exclusive. A Spring Modulith application still uses Java packages; a project may use one or more Maven/Gradle modules. If a business group later needs to be extracted into a separate service, well-defined boundaries make evaluating and extracting that service easier, though Spring Modulith **does not automatically convert** modules into microservices.

## 7. Good Module Design: Choosing Boundaries Around Business Changes

Consider two ways of organizing the same system:

```text
# Prone to cross-dependencies as the system grows
com.example.shop
├── controllers/
├── services/
├── repositories/
└── entities/

# Grouped by business capability
com.example.shop
├── ordering/
│   └── internal/
├── inventory/
│   └── internal/
└── notification/
    └── internal/
```

With the first approach, order processing can spread across `controllers`, `services`, `repositories`, and `entities`. With the second approach, components dedicated to ordering live together in the `ordering` area, making it easy to see who owns the business capability and which modules are allowed to depend on it.

However, renaming packages alone is not enough. You need clear decisions on:

1. **Who owns the data?** For example, `ordering` owns the order lifecycle; `inventory` owns stock levels.
2. **What must happen immediately?** If an order cannot be confirmed without checking stock, a synchronous API or appropriate transaction design may be needed.
3. **What can be processed later?** Confirmation emails, metric updates, or report building are usually good fits for application events.
4. **Which types must other modules know about?** Only publish necessary interfaces, request/result types, and events; hide internal entities and repositories whenever possible.
5. **How are boundaries verified?** Write an `ApplicationModules.verify()` test and run it alongside regular tests.

**Do not use events for every call.** When a calling module needs a synchronous result to decide business validity, a direct API may be clearer and more appropriate. Events are especially useful for announcing what happened so other modules can independently decide their reactions.

## 8. Common Misconceptions

| Common Misconception | Accurate Understanding |
| --- | --- |
| “Every Java package is an application module.” | By default, Spring Modulith treats direct subpackages of the application package as modules; deeper subpackages are usually internal. |
| “Any `public` class is part of the module API.” | Java visibility is not synonymous with architectural API; types in internal packages should not be depended upon by other modules. |
| “Using application modules means you must deploy separately.” | Multiple application modules can still run together inside a single Spring Boot application. |
| “Publishing an event guarantees the receiver processes it exactly once.” | You must consider commits, the registry, error handling, retries, and idempotency; exactly-once is not guaranteed by default. |
| “Spring Modulith prevents compiling all invalid dependencies automatically.” | Architectural rules need to be verified, typically via `ApplicationModules.verify()` in tests/CI. |
| “The more modules, the better.” | Boundaries should reflect actual capabilities and independence; splitting too finely can create hard-to-manage dependencies. |

## 9. Hands-On Exercise

Suppose you need to add a feature to **send a notification after an order is successfully placed** in a Spring Boot application containing `ordering`, `inventory`, and `notification`.

**Requirements:**

1. Place the order-placement interface in the `ordering` root package and keep the repository in `ordering.internal`.
2. Define `OrderPlaced` as an immutable record belonging to the `ordering` API.
3. Publish `OrderPlaced` inside a transactional order-placement operation.
4. Place the listener in `notification.internal`, using `@ApplicationModuleListener` to react after the order transaction completes.
5. Write an `ApplicationModules.of(ShopApplication.class).verify()` test.
6. Try adding a reference from `notification` to `ordering.internal` and observe the architecture test result; then fix it using the public API or an event.
7. Describe how to handle notification delivery failures: retry behavior, tracking incomplete event publications, and protecting the listener against duplicate sends.

**Completion criteria:** You can identify each module's responsibilities, list the public contracts between modules, explain when the listener is invoked, and confirm via tests that no module depends on another module's internal details.

## 10. Key Takeaways

An application module in Spring Modulith represents **a well-bounded slice of business functionality** right inside a Spring Boot application. The root package is where the API is exposed; subpackages store internal implementation details. Modules collaborate via direct contracts when immediate responses are needed, or via application events when announcing a business event without coupling the publisher to receivers. Spring Modulith adds module detection, boundary verification, and transactional event support, helping evolve a monolithic application into a structured and maintainable system.
