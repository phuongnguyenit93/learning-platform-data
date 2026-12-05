# Module Public APIs in Spring Modulith

In a **modular monolith** architecture, modules run together inside a single Spring Boot application yet still need clear boundaries. Each module owns its business logic, data, and implementation; the rest of the system should only interact with the **public API** that the module deliberately exposes. This is a core principle when organizing communication with **application events** in Spring Modulith: the ordering module can announce "an order has been created" without letting the notification module access its internal services, repositories, or entities.

In the **Modular Architecture** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, this lesson focuses on how to define, expose, and protect module APIs. The examples use publishers, listeners, post-commit processing, and boundary checks to lay the groundwork for adding the event publication registry, retries, and observability for reliable event delivery.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **Java `public`** from a **public API according to Spring Modulith boundaries**.
- Explain the conventions for a module root package, internal subpackages, and named interfaces.
- Design purpose-built APIs: services/facades for direct calls, and event contracts for event-based communication.
- Use `@NamedInterface` to expose part of an API from a subpackage and `@ApplicationModule(allowedDependencies = ...)` to restrict dependencies.
- Design publishers and listeners that rely only on exposed contracts, avoiding implementation leakage.
- Verify module boundaries with `ApplicationModules.verify()` and recognize the limits of static architecture verification.

## 2. What is a module's public API?

A **module's public API** is the set of types and behaviors that a module **allows other modules to use as a stable contract**. An API can include Java interfaces, facades, records/DTOs, value objects, events, or intentional extension points.

For example, an e-commerce system has three modules:

| Module | Owns | Contract to expose |
| --- | --- | --- |
| `ordering` | Ordering, order status, saving order data | `OrderFacade` to place orders; `OrderPlaced` to announce an order was created |
| `notification` | Notification content and delivery methods | Listener receiving `OrderPlaced`; no need to call the ordering repository |
| `analytics` | Statistics and reporting | Listener receiving `OrderPlaced`; no need to know order persistence logic |

Important distinctions:

- **Java language-level `public`** (`public class`, `public record`, `public method`) determines what other code can access syntactically on the classpath/module path.
- **Application-module-level public API** determines which types the **architecture permits** other modules to depend on. A `public` class located in an internal package may still be treated as an **implementation detail**.
- **A public API is not necessarily an HTTP API.** A Java interface or event contract used by modules in the same JVM is also a module API.

Spring Modulith helps model and verify this convention. Under the default module rules, the **root package of an application module** serves as its public API surface; **subpackages** are considered internal unless explicitly exposed via a **named interface**. During architecture verification, Spring Modulith can detect modules depending on internal types even when the Java compiler permits the import.

## 3. Package layout and responsibility boundaries

Suppose the startup class `ShopApplication` resides in package `com.example.shop`, and modules are detected using the default layout from direct subpackages.

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/                      # Application module: ordering
│   ├── OrderFacade.java           # Public API in root package
│   ├── PlaceOrderRequest.java     # Public DTO
│   ├── events/
│   │   ├── package-info.java      # @NamedInterface("events")
│   │   └── OrderPlaced.java       # Exposed event contract
│   └── internal/
│       ├── OrderingService.java   # Implementation detail
│       ├── OrderRepository.java   # Persistence detail
│       └── OrderEntity.java       # Internal entity
├── notification/                  # Application module: notification
│   ├── package-info.java          # allowedDependencies constraint
│   └── internal/
│       ├── OrderNotificationListener.java
│       └── EmailSender.java
└── analytics/                     # Application module: analytics
    └── internal/
        └── OrderAnalyticsListener.java
~~~

With this structure:

1. `ordering` exposes `OrderFacade` and `PlaceOrderRequest` in its root package.
2. `ordering.events` is a subpackage, yet can be additionally exposed as a **named interface**.
3. `ordering.internal` holds implementations and data that consumers should not access.
4. `notification` only needs the `OrderPlaced` event. If this module does not need to place orders synchronously, it can be restricted to depend only on the `ordering::events` interface.

The name `internal` signals intent to developers, but **the rule does not rely solely on that string**: in the default Spring Modulith model, other subpackages of a module are also considered internal unless declared as a named interface. Moreover, module detection can be customized; the examples in this lesson assume the default module layout.

### Desired dependency diagram

~~~mermaid
flowchart LR
    subgraph O["ordering"]
      API["API / facade"]
      EVENT["Named interface: events<br/>OrderPlaced"]
      IMPL["internal<br/>service, repository, entity"]
      IMPL --> API
      IMPL --> EVENT
    end
    N["notification<br/>OrderNotificationListener"] --> EVENT
    A["analytics<br/>OrderAnalyticsListener"] --> EVENT
~~~

The arrows from `notification` and `analytics` represent **source-code dependencies on the event contract**. At runtime, the `ordering` module publishes the event and Spring dispatches it to the listeners. `ordering` does not import the listeners, so there is no reverse source-code dependency.

## 4. Root package: the default API of an application module

A facade lets callers request an action and receive a clear result without knowing processing details:

~~~java
// file: com/example/shop/ordering/OrderFacade.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderFacade {
    UUID placeOrder(PlaceOrderRequest request);
}
~~~

~~~java
// file: com/example/shop/ordering/PlaceOrderRequest.java
package com.example.shop.ordering;

import java.util.List;
import java.util.UUID;

public record PlaceOrderRequest(
        UUID customerId,
        List<UUID> productIds
) {
    public PlaceOrderRequest {
        productIds = List.copyOf(productIds);
    }
}
~~~

`OrderFacade` and `PlaceOrderRequest` reside directly under `ordering`, so they belong to the default API surface. `List.copyOf(...)` prevents callers from mutating the product list through the reference passed to the record, keeping the data contract easier to control.

The implementation can reside in `ordering.internal`:

~~~java
// file: com/example/shop/ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderFacade;
import com.example.shop.ordering.PlaceOrderRequest;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
class OrderingService implements OrderFacade {

    private final OrderRepository orders;

    OrderingService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public UUID placeOrder(PlaceOrderRequest request) {
        // Hypothetical repository owned exclusively by the ordering module.
        return orders.createOrder(request);
    }
}
~~~

`OrderingService` has package-private visibility and resides in an internal subpackage. Other modules should depend only on `OrderFacade`; Spring injecting beans by interface does not require the implementation class to become part of the module's API.

**When should you use a facade?** When the caller needs an immediate action, must know the outcome before proceeding, or needs a synchronous query. For example, placing an order needs to return the newly created ID. In cases where you can publish a fact and let other modules decide their reactions independently, an **event contract** is usually a better fit.

## 5. Named interfaces: selectively exposing a subpackage

Not every public contract needs to live in the root package. When a module has multiple groups of contracts, grouping them into subpackages makes the code's intent clearer. Spring Modulith lets you expose a subpackage as a **named interface**.

For example, place the event contract in `ordering.events`:

~~~java
// file: com/example/shop/ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

~~~java
// file: com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

The `@NamedInterface("events")` annotation declares the `ordering.events` package as a group of contracts permitted for other modules to reference. Consequently:

- `ordering.events.OrderPlaced` is exposed through the interface named `events`.
- `ordering.internal.OrderEntity` remains an internal type, even if declared `public` in Java source code.
- Consumers can be configured to depend **only** on the `events` interface without accessing all of `ordering`'s APIs.

Suppose `notification` does not need to place orders directly and only reacts to events. Declare this on the root package of the `notification` module:

~~~java
// file: com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

Meaning of the `ordering::events` syntax:

| Part | Meaning |
| --- | --- |
| `ordering` | Name of the application module that `notification` is allowed to reference |
| `::` | Separator between the module and the named interface |
| `events` | Interface name defined by `@NamedInterface("events")` |

Accordingly, code in `notification` is allowed to depend on the exposed `OrderPlaced` event, but cannot arbitrarily reference `ordering`'s facade or other implementations if dependency constraints forbid it. **This restriction is checked by Spring Modulith's architecture verification**, rather than the Java compiler enforcing `allowedDependencies` on its own.

If a consumer needs access to both the root API and the events group, represent that dependency need accurately in the module design and configure the corresponding named interfaces. Do not open up the entire module just because a listener needs one event.

### Public in Java yet not architecturally public

The code below illustrates an invalid dependency:

~~~java
package com.example.shop.notification.internal;

// Violates module boundaries: imports ordering implementation.
import com.example.shop.ordering.internal.OrderEntity;

class OrderNotificationHelper {
    void prepare(OrderEntity order) {
        // Tightly coupled to ordering's entity and data structure.
    }
}
~~~

If `OrderEntity` is declared `public`, this code **can compile cleanly in Java**. However, referencing an internal subpackage violates default Spring Modulith boundaries and can be caught by `ApplicationModules.verify()`. If the entity is package-private, the Java compiler blocks cross-package access upfront.

Fix it to use the valid API:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;

class OrderNotificationHelper {
    void prepare(OrderPlaced event) {
        // Depends only on the event contract data.
    }
}
~~~

Do not overuse named interfaces to expose all internal entities, repositories, or services. Broadening the API makes it increasingly hard for modules to change independently.

## 6. Event APIs: publish facts, not processing steps

In `SPRING_MODULITH_APPLICATION_EVENTS`, a particularly important API type is the **event contract**. The publishing module announces a business-meaningful event; interested modules listen and perform tasks within their own scope of ownership.

Suppose the full version of `OrderingService` persists data and publishes an event:

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderFacade;
import com.example.shop.ordering.PlaceOrderRequest;
import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService implements OrderFacade {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderingService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Override
    @Transactional
    public UUID placeOrder(PlaceOrderRequest request) {
        UUID orderId = orders.createOrder(request);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                Instant.now(clock)
        ));

        return orderId;
    }
}
~~~

This is illustrative code: `OrderRepository` is the module's private persistence component, and `Clock` is configured as a bean to control time in tests. This example replaces the simplified implementation from the previous section rather than creating two coexisting `OrderingService` beans.

Notice the dependency directions:

- `OrderingService` knows `ApplicationEventPublisher` and `OrderPlaced`.
- `OrderingService` **does not import** `OrderNotificationListener` or `OrderAnalyticsListener`.
- Consumers only need to import `OrderPlaced` from the `ordering::events` named interface.
- The event carries an ID and timestamp; it does not carry `OrderEntity`, a persistence context, or lazy-loading objects across module boundaries.

### Listener in the consuming module

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final EmailSender emailSender;

    OrderNotificationListener(EmailSender emailSender) {
        this.emailSender = emailSender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        emailSender.sendOrderConfirmation(event.orderId());
    }
}
~~~

`EmailSender` is an implementation owned by `notification`. Spring Modulith's `@ApplicationModuleListener` supports a transactional listener model that runs **after the source transaction commits**, typically asynchronously in its own transaction when async infrastructure is enabled and properly configured.

Why does this matter for **public APIs**? Because changes on the publisher side only change the **published fact**; the publisher does not know its subscribers and does not dictate what actions subscribers must take. The `notification` module can swap email for push notifications without modifying `OrderingService`, as long as the `OrderPlaced` contract remains suitable.

### Source-code dependencies vs. runtime flow do not match in direction

~~~mermaid
flowchart TD
    O["ordering.internal<br/>OrderingService"] -->|publish| E["OrderPlaced<br/>ordering::events"]
    E -->|listener| N["notification.internal<br/>OrderNotificationListener"]
    E -->|listener| A["analytics.internal<br/>OrderAnalyticsListener"]
~~~

The diagram above illustrates the **runtime event delivery flow**. At the Java dependency layer, `notification` and `analytics` import the `OrderPlaced` type from `ordering`. Spring Modulith does not require `ordering` to import recipients to know that events are handled.

## 7. Distinguish communication styles at the API boundary

A module can expose multiple types of contracts because business requirements vary.

| Communication style | Public contract | When to use | Things to watch out for |
| --- | --- | --- | --- |
| **Synchronous facade** | `OrderFacade.placeOrder(request)` | Need an immediate result or error | Caller knows the serving module and has a direct dependency |
| **Domain/application event** | `OrderPlaced` | Announce a fact for multiple parties to react independently | Listeners may run post-commit and asynchronously; no immediate completion guarantee |
| **Command sent to one party** | `ReserveInventory` or equivalent facade | Request execution of a specific action | Must identify the responsible party, result state, and retry behavior |
| **Integration message** | Message carrying mapped `OrderPlaced` | Notify external processes or systems | Requires serialization, versioning, transport, and delivery policies |

**An event is not synonymous with a message.** `OrderPlaced` is a business fact described in code. A message on Kafka/RabbitMQ can carry a corresponding payload and metadata; calling `ApplicationEventPublisher.publishEvent(...)` in Spring Boot does not automatically send a message through a broker.

Inside Spring Modulith, application events can travel completely through Spring's event infrastructure within the same JVM. When externalization is needed, the system must select and configure the corresponding adapter. Thus, the module API can stabilize first while event transport mechanisms are added later.

## 8. Transactions and the event contract

Defining a public API is not just about **type names and data fields**. For events, consumers must also understand *when* the event is meaningful:

1. `ordering` opens a transaction and saves the order.
2. `ordering` calls `publishEvent(new OrderPlaced(...))`.
3. The transaction can **commit** or **roll back** after the publish call.
4. Consumers must decide whether to react immediately at publish time or only after the data has committed.

Example with a standard Spring listener:

~~~java
@EventListener
void on(OrderPlaced event) {
    // By default, may run synchronously right when published.
}
~~~

With a post-commit transactional listener:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Runs after the transaction has committed successfully.
}
~~~

`@TransactionalEventListener` uses the `AFTER_COMMIT` phase by default; the code states the phase explicitly for readability. When published outside an active transaction, a transactional listener will not run by default unless an appropriate fallback is configured. If a post-commit callback needs to write data to the database, it must establish a suitable new transaction, such as `REQUIRES_NEW` or the built-in mechanism of `@ApplicationModuleListener`.

Therefore, an event contract should clearly describe:

- **Timing semantics:** "processed in memory," "recorded in transaction," or "committed"?
- **Data visibility:** can consumers assume the order ID can already be queried from committed data?
- **Error policy:** does a consumer error affect the publisher's transaction?
- **Reprocessing:** can a consumer receive the same event multiple times?

In the post-commit `@ApplicationModuleListener` model, an email failure does not automatically roll back an already committed order. However, that **does not automatically guarantee** the event cannot be lost or that the listener is guaranteed to be retried.

## 9. Event APIs must support reliability

A simple event contract:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

The three fields serve distinct roles:

- `eventId`: identifies the **event occurrence**, usable for tracking completed processing and deduplication.
- `orderId`: identifies the **order**, enabling correlation with the business aggregate.
- `occurredAt`: business timestamp when the event was recorded; not necessarily when the consumer received or finished processing it.

If the same event is redelivered on retry, **keep the same `eventId`**. Do not generate a new event ID on redelivery, otherwise consumers cannot easily detect duplicate processing.

Spring Modulith provides the **Event Publication Registry** to record publications for supported listeners, track completion, and help find incomplete publications when a suitable storage mechanism is configured. This is the infrastructure for reliable event delivery; **the public API still needs an appropriate data contract** to implement idempotency and traceability.

For instance, when a listener records that an email was sent, the strategy can look like this:

~~~text
OrderPlaced(eventId=E1, orderId=O1)
                |
                v
       Already handled E1 successfully?
          /           \
        Yes            No
        |              |
   Safely skip     Attempt to send email
                       |
                 Save result / error
~~~

This is a conceptual diagram. To prevent duplicate processing under concurrency, apply appropriate database constraints, transactions, and/or idempotency keys. When calling external systems, duplicate prevention also depends on whether the target API supports idempotency keys.

Do not put retry policies, internal persistence states, registry classes, or broker DTOs into the business contract if consumers do not need them. Consumers must understand **what happened** and **how to identify the event**, while delivery mechanics can evolve independently.

## 10. Keep APIs small, stable, and properly scoped

### 10.1. Base APIs on consumer needs

Do not expose an entire repository just because `notification` needs the customer's name. Depending on the domain, you can:

- Include a minimal, legitimate data snapshot in the event (e.g., notification type and locale).
- Expose a purposeful query API for consumers to fetch data.
- Delegate content preparation to the module owning the data or integrate through a clear contract.

The choice depends on consistency, sensitive data, latency, and evolvability. **Querying back after receiving an event** introduces a runtime dependency and may observe mutated data; **a snapshot in the event** preserves context at event time but enlarges the contract.

### 10.2. Avoid leaking the persistence model

Example to avoid:

~~~java
public record OrderPlaced(OrderEntity entity) {}
~~~

This exposes JPA details, relationships, lazy loading, and entity versioning to consumers. Instead:

~~~java
public record OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt) {}
~~~

Events do not have to contain only IDs, but their fields must be **meaningful contract data**, not persistence details accidentally leaked out.

### 10.3. Manage contract versioning

For events used by multiple modules:

1. Add fields only when genuinely needed and define default handling for older consumers.
2. Avoid changing the meaning of existing fields without a migration plan.
3. Distinguish in-application Java contract versioning from broker integration message schema versioning.
4. When there are multiple consumer groups, use named interfaces to specify the exact contracts each group needs.

For cross-process messaging, rolling deployments and consumers running different versions than producers may require stricter schema evolution than a single modular monolith build.

### 10.4. Avoid cyclic dependencies

If `ordering` calls a service in `notification` and `notification` imports a repository in `ordering`, the two modules can form a dependency cycle and become hard to maintain.

Application events invert the communication direction: `ordering` publishes `OrderPlaced`, and `notification` depends only on the event contract. Still, events only reduce coupling when designed properly; a listener calling back into multiple internal implementations still creates tangled coupling.

## 11. Verify boundaries with Spring Modulith

One of Spring Modulith's benefits is the ability to **verify application module structure** based on the package model and declared constraints.

In application tests, you can write:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When run with the appropriate Spring Modulith dependencies, `verify()` can detect architectural errors such as:

- A module referencing types from another module's **internal subpackages**.
- Dependencies violating `allowedDependencies` declarations.
- Dependency cycles between application modules detected by the model.

For instance, if `notification` declares a dependency only on `ordering::events` yet accidentally imports `ordering.internal.OrderRepository`, the verification test should report a violation under the configured module model.

**Important limitation:** architecture verification based on code structure and dependencies does not by itself prove that listeners will be invoked, post-commit handling is accurate, retries succeed, or messages are delivered exactly once. Those behaviors require runtime testing and appropriate observability.

When testing modules, `@ApplicationModuleTest` also bootstraps a module according to Spring Modulith boundaries to focus on testing logic and permitted interactions. For application events, tests should also verify:

| Scenario | What must be proven |
| --- | --- |
| Order placed successfully | `OrderPlaced` is published with a valid `orderId` and `eventId` |
| Transaction rollback | Post-commit listener does not execute side effects |
| Consumer fails | The already committed order transaction is not "rolled back"; incomplete publications are handled as configured |
| Same event redelivered | Consumer handles it safely without duplicating business work |
| New consumer added | Publisher still has no code dependency on the consumer |

These are **test scenarios to implement in deeper steps**, not results already confirmed solely by `verify()`.

## 12. Common design mistakes

| Symptom | Problem | Fix |
| --- | --- | --- |
| Another module imports `ordering.internal.*` | Coupling to implementation | Use the root API or an exposed named interface |
| Putting all classes in the root package | API becomes too broad; hard to tell which types are stable | Move implementations to subpackages; keep only required contracts |
| Exposing JPA entities in events | Leaks persistence model and lazy loading | Use records/DTOs containing IDs and well-defined business data |
| `ordering` calls each listener directly | Publisher knows every consumer | Publish one event and let each consumer register a listener |
| Having `@NamedInterface` without running `verify()` | Violations slip in unnoticed by the Java compiler | Add architectural verification in tests/CI |
| Treating `@Async` as durable event delivery | Crashes can lose unfinished work | Design appropriate registry/persistence, retries, and idempotency |
| Changing event fields without managing impact | Consumers may fail to compile or misinterpret events | Manage contracts and versioning workflows |
| Using events for operations needing immediate results | Hard to express success criteria and handle errors | Consider a synchronous facade/command for that operation |

## 13. Hands-on exercise: protect APIs across three modules

Build a sample application with `ordering`, `notification`, and `analytics`:

1. In the root of `ordering`, expose `OrderFacade` and `PlaceOrderRequest`. Put service, repository, and entity implementations in `ordering.internal`.
2. Create `OrderPlaced` in `ordering.events` with `eventId`, `orderId`, and `occurredAt`; declare `@NamedInterface("events")` in `package-info.java`.
3. In the root of `notification`, declare `@ApplicationModule(allowedDependencies = "ordering::events")`. Create a listener that imports only `OrderPlaced` and calls an internal notification service.
4. In `analytics`, create a second listener that updates statistics from the event. Do not modify `OrderingService` when adding the new consumer.
5. Write a test with `ApplicationModules.of(ShopApplication.class).verify()` and run it to check dependencies.
6. Intentionally add an import to `ordering.internal.OrderEntity` in `notification`; predict the violation type, check the test output, and then remove the import.
7. Simulate an order transaction rollback and a post-commit listener failure; explain the difference between module boundaries and event delivery reliability.

### Self-check questions

**Question 1.** Is a `public class` in `ordering.internal` automatically part of the module's public API?

*No.* `public` is only Java visibility; under default Spring Modulith boundaries, internal subpackages cannot be used by other modules unless properly exposed via configuration.

**Question 2.** Why do we need `@NamedInterface("events")` when a root package API already exists?

*To selectively expose contracts from a subpackage*, and allow consumers to depend only on that specific group of event contracts rather than unrelated APIs or implementations.

**Question 3.** Does a consumer knowing the `OrderPlaced` type defeat the goal of reducing coupling?

*No.* The consumer has an **intentional dependency on a contract**; the design reduces coupling to implementations and avoids requiring the publisher to know every consumer.

**Question 4.** Does `ApplicationModules.verify()` prove that events are delivered reliably?

*No.* It verifies module architecture; delivery, transactions, retries, idempotency, and recovery require separate configuration, behavioral testing, and observability.

## 14. Key takeaways

**A module's public API is a commitment about what the module allows external code to depend on**, not just classes marked with the `public` keyword. In Spring Modulith, the root package provides the default API, named interfaces selectively expose subpackages, and `allowedDependencies` together with `ApplicationModules.verify()` govern how those contracts are used.

For application events, place event types on the exposed API surface, keep publisher and listener implementations inside their owning modules, and exchange only necessary business data. As you add post-commit processing, the Event Publication Registry, retries, testing, and observability, clear API boundaries allow modules to evolve without depending on each other's implementation details.
