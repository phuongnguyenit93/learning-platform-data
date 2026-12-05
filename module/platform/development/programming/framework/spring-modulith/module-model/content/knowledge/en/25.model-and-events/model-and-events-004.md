# Event Types in the API Package

In a modular monolith, a module can publish an event to notify others that a business occurrence has taken place. Other modules register listeners for the event and carry out their own responsibilities. This communication style reduces direct-call dependencies between modules, yet the event data type remains part of the shared contract used by both the publisher and the consumers.

With Spring Modulith, if an event is consumed by another module, the event type must reside in the API exposed by the publishing module. You can place the event in the module's root package or in a named interface annotated with `@NamedInterface`. Placing the event in an `internal` package creates a dependency on internal details and violates module boundaries when another module references that type.

## 1. Why Do Event Types Belong to the Publisher's API?

Suppose the `orders` module emits a notification when an order completes. The `billing` module needs the information to generate an invoice, and the `notifications` module needs to send a confirmation email.

```text
com.example
├── orders
│   ├── api
│   │   └── OrderCompleted.java
│   └── internal
│       └── OrderService.java
├── billing
│   └── BillingEventHandler.java
└── notifications
    └── NotificationEventHandler.java
```

The `OrderCompleted` event is a contract owned by `orders`. Consuming modules only need to know the data exposed by the contract, such as the order ID, total amount, and completion timestamp. They do not need to know how `OrderService` persists orders, how entities are mapped, or how internal transactions are organized.

Therefore, place the event type in an API package of the publishing module. This lets Spring Modulith recognize the dependency on an exposed interface and enables architectural verification via `ApplicationModules.verify()`.

## 2. Exposing Events via a Named Interface

A clean organization is to create an `api` package inside the `orders` module and mark it as a named interface. Create `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.orders.api;
```

Declare the event in the same package:

```java
package com.example.orders.api;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(
        UUID orderId,
        BigDecimal total,
        Instant completedAt
) {}
```

`OrderCompleted` is a Java record, so its data components are exposed via accessors and cannot be reassigned after instantiation. This suits events carrying immutable data. A record's immutability applies directly only to its component references; if an event contains mutable collections or objects, create immutable copies or include only the necessary value data in the event.

The `api` named interface exposes the event to other modules. Types such as `OrderEntity`, repositories, or service implementations can remain in internal packages and do not need to appear in this contract.

## 3. Publishing Events from the Owning Module

The `orders` module uses `ApplicationEventPublisher` to emit the event after completing its business operation:

```java
package com.example.orders.internal;

import com.example.orders.api.OrderCompleted;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void completeOrder(UUID orderId) {
        // Validate and update order status inside the orders module.

        events.publishEvent(new OrderCompleted(
                orderId,
                new java.math.BigDecimal("125.00"),
                Instant.now()
        ));
    }
}
```

The snippet uses an illustrative total amount to focus on event structure. In a real application, the `orders` module obtains the total from computed business results and emits the event only after order completion conditions are satisfied.

Events are created and published by the module owning the contract. Other modules should not construct `OrderCompleted` themselves to ask `orders` to perform an operation; an event describes what has happened. If you need to request processing and receive a result, use an appropriate synchronous API.

## 4. Listening for Events from Another Module

The `billing` module imports the event from the `orders::api` named interface and registers a listener:

```java
package com.example.billing;

import com.example.orders.api.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventHandler {

    @ApplicationModuleListener
    public void on(OrderCompleted event) {
        // Create an invoicing request based on event data.
    }
}
```

`@ApplicationModuleListener` is a listener designed for communication between application modules. By default, this annotation combines asynchronous execution with `@TransactionalEventListener` at the `AFTER_COMMIT` phase and a new transaction for the listener. As a result, the event is processed after the event-publishing transaction commits successfully; the listener does not run synchronously on the publishing thread. If an event is published outside a transaction, a transactional listener is not invoked by default unless an appropriate fallback is configured.

When notifications are also needed, the `notifications` module can register another listener accepting the same `OrderCompleted` type. The publishing module does not need to know how many listeners are registered.

## 5. Restricting Dependencies to the Named Interface

In `package-info.java` of the `billing` module, declare that it is only allowed to depend on the `api` named interface of `orders`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::api"
)
package com.example.billing;
```

The value `orders::api` explicitly specifies the target module and the permitted named interface. `BillingEventHandler` can then reference `OrderCompleted` because this type resides in the exposed API.

If `OrderCompleted` is moved into `com.example.orders.internal`, `billing` will reference an internal type. Spring Modulith can detect this violation during module structure checks, even if the Java classes still compile because the type is declared `public` and Spring can instantiate the listener.

If a separate named interface is unnecessary, you can place the event directly in the root package `com.example.orders`. The root package is a module's default public API. Consuming modules can then declare `allowedDependencies = "orders"` if they want to restrict dependencies at the module level rather than per named interface.

## 6. Choosing Appropriate Data for the Event Contract

A public event is a contract that may be consumed by multiple modules and outlive a single deployment. Event design should be stable, describe the business occurrence, and carry only the data needed by recipients.

- Prefer identifiers, values, timestamps, and descriptive event data. Recipients can use an ID to query additional information via an appropriate API if necessary.
- Avoid exposing JPA entities, Hibernate proxies, repositories, or internal services. Such types couple the contract to implementation details and persistence lifecycles.
- Do not include shared mutable objects across modules in events. Use records with value types, or copy collections into immutable forms.
- Name events after occurrences that have already happened, such as `OrderCompleted`, `PaymentReceived`, or `ShipmentDispatched`.
- When changing event structure, review existing listeners. Adding fields can use defaults or explicit compatibility strategies; renaming or removing fields can break consumers.

For example, an event containing only `orderId` may suffice if consumers have permission to call a public API for order details. If consumers need the exact total at the moment of completion, including `total` in the event preserves the point-in-time fact without depending on order state that could change later.

## 7. Verifying Module Boundaries

Create an architecture test to confirm that event types are used through the exposed API:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesRespectTheirBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This check analyzes dependencies between modules, including references to `OrderCompleted` inside listeners. If the event is placed in an internal package or the `billing` module references an unpermitted named interface, the check reports a corresponding violation.

When designing event contracts, verify both sides: the publishing module owns and exposes the event type; the receiving module references only the allowed API surface. Successful listener registration in the ApplicationContext does not replace this architectural check.

## 8. Hands-On Exercise

1. Create the `orders` module and the `orders.api` package.
2. Annotate `orders.api` with `@NamedInterface("api")` and declare the `OrderCompleted` record.
3. Publish the event with `ApplicationEventPublisher` after an order completion operation succeeds.
4. Create a listener in the `billing` module using `@ApplicationModuleListener`.
5. Restrict `billing` to depend only on `orders::api` via `allowedDependencies`.
6. Run `ApplicationModules.of(Application.class).verify()` to check the architecture.
7. Try moving `OrderCompleted` into `orders.internal`, observe the violation, and move the event back to the API package.

After the exercise, you should be able to explain why event types belong to the publishing module's API, why consumers must depend on an exposed named interface or root package, and why internal entities or services should not be placed in event contracts.

## References

- [Application Modules – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Events – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/events.html)
- [NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
