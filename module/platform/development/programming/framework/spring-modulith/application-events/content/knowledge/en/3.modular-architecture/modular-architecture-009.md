# Recommended Package Structure for Spring Modulith Application Events

## 1. Goals of package organization

In a Spring Boot application built with **Spring Modulith**, business modules run inside the same process yet still need clear dependency boundaries. When modules communicate using **application events**, the package structure should help developers easily answer four questions:

1. Which module owns a business event?
2. Which modules are permitted to see that event type?
3. Where should publishers and listeners live so internal details are not exposed?
4. How can module boundaries be verified and post-commit processing operated?

A suitable structure for the **SPRING_MODULITH_APPLICATION_EVENTS** learning module should serve both goals: reducing coupling between modules and providing clear places for publishers, listeners, event contracts, the publication registry, retries, testing, and observability.

The starting principle is **packaging by business capability** (*package by feature*), rather than grouping the entire application's source code by technical layers such as `controller`, `service`, `repository`, or `listener` at the application root.

## 2. How does Spring Modulith view packages?

Under its default module detection strategy, Spring Modulith treats **direct subpackages** under the application's root package as application modules. For example, with root package `com.acme.shop`:

~~~text
com.acme.shop
├── ShopApplication
├── orders             <-- orders module
├── notifications      <-- notifications module
├── loyalty            <-- loyalty module
└── payments           <-- payments module
~~~

Each module can have further subpackages to hold implementations, APIs, and events. Under Spring Modulith's standard module model:

- Types placed directly in the **module's root package** form the module's default API.
- Types nested inside subpackages, such as `orders.internal`, are internal details under module boundaries; other modules should not access them directly.
- A subpackage can be **deliberately exposed** with `@NamedInterface`, such as exposing `orders.events` under the name `events`.
- `@ApplicationModule(allowedDependencies = ...)` can be used in `package-info.java` to explicitly declare which modules or named interfaces a module may depend on.

Key point: a Java `public class` **is not synonymous** with an API permitted for inter-module use. A `public` class in `orders.internal` remains an internal component under Spring Modulith architecture. The goal is to prevent consuming modules from directly importing repositories, entities, or internal services of the publishing module.

How Spring Modulith detects modules also depends on detection configuration and any module annotations/metadata used. This lesson uses the **one module per direct subpackage** model for illustration.

## 3. Reference package structure for an application with multiple listeners

Online store example: the **orders** module manages orders; **notifications** sends notifications; **loyalty** awards points; **payments** manages payments.

~~~text
src/
├── main/
│   ├── java/com/acme/shop/
│   │   ├── ShopApplication.java
│   │   │
│   │   ├── orders/
│   │   │   ├── package-info.java
│   │   │   ├── events/
│   │   │   │   ├── package-info.java        # @NamedInterface("events")
│   │   │   │   ├── OrderPlaced.java
│   │   │   │   └── OrderCancelled.java
│   │   │   └── internal/
│   │   │       ├── OrderApplicationService.java
│   │   │       ├── OrderRepository.java
│   │   │       └── OrderEntity.java
│   │   │
│   │   ├── notifications/
│   │   │   ├── package-info.java            # allows only orders::events
│   │   │   └── internal/
│   │   │       ├── SendOrderConfirmation.java
│   │   │       └── NotificationGateway.java
│   │   │
│   │   ├── loyalty/
│   │   │   ├── package-info.java            # allows only orders::events
│   │   │   └── internal/
│   │   │       ├── AwardPointsOnOrderPlaced.java
│   │   │       └── LoyaltyRepository.java
│   │   │
│   │   └── payments/
│   │       ├── events/
│   │       │   ├── package-info.java        # @NamedInterface("events")
│   │       │   └── PaymentCompleted.java
│   │       └── internal/
│   │           ├── PaymentApplicationService.java
│   │           └── PaymentRepository.java
│   │
│   └── resources/
│       └── application.yml                 # Spring and event persistence config
│
└── test/
    └── java/com/acme/shop/
        ├── ModularityTests.java
        ├── orders/
        │   └── OrderModuleTests.java
        └── notifications/
            └── NotificationModuleTests.java
~~~

This is a **recommended structure**, not a rigid template you must copy verbatim. For a small module, you can place `OrderPlaced` directly in the `orders` package and omit `orders.events`; the next section explains both choices.

### Role of each location

| Location | Role | Dependency rule |
| --- | --- | --- |
| `orders.events` | Public event types owned by **orders**. | Listening modules depend only on the event contract. |
| `orders.internal` | Order processing, transactions, persistence, publisher. | Not exposed for direct use by other modules. |
| `notifications.internal` | Listeners and notification-sending logic. | May import public events; must not import `orders` implementations. |
| `loyalty.internal` | Listeners and point-awarding policies. | Depends on events, not on `orders.internal`. |
| `payments.events` | Events published by payments. | Other modules use them only when business needs require. |
| `src/test/java/.../orders` | Tests scoped to the orders module context. | Verifies event publication and business boundaries. |
| `src/test/java/.../notifications` | Behavior tests for notification listeners. | Verifies event reactions, error handling, and deduplication. |

The core idea lies in **ownership**: `OrderPlaced` belongs to the **orders** module because that module determines when an order has been created. The **notifications** module should neither define `OrderPlaced` on behalf of orders nor require orders to import `NotificationService`.

## 4. Where should event contracts live?

### Option A: place events directly in the module's root package

This is a simple option for a module with few public contracts:

~~~text
com.acme.shop.orders
├── OrderPlaced.java
└── internal/
    ├── OrderApplicationService.java
    └── OrderRepository.java
~~~

`com.acme.shop.orders.OrderPlaced` belongs to the module's default API. Consuming modules import only that type, never `orders.internal.*`.

**Advantages:** easy to understand, minimal annotations, suited for introductory lessons or small modules.

**Limitations:** as the number of events, query APIs, and command APIs grows, the root package can become crowded and make contract categories harder to distinguish.

### Option B: place events in a subpackage with a named interface

When a module has multiple contracts, you can extract a dedicated package:

~~~text
com.acme.shop.orders
├── events/
│   ├── package-info.java
│   ├── OrderPlaced.java
│   └── OrderCancelled.java
└── internal/
    ├── OrderApplicationService.java
    └── OrderRepository.java
~~~

Contents of `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The `orders.events` package is now exported as the named interface `events` of the `orders` module. For consuming modules, the syntax to reference this named interface is **`orders::events`**.

A module that also has synchronous query contracts can organize an `orders.api` package with another named interface. You do not have to expose all of `orders.internal` just because one consumer needs to listen to `OrderPlaced`.

**Advantages:** clearly expresses API surfaces by purpose, separates events from implementations, and makes explicit dependency restrictions convenient.

**Limitations:** requires maintaining `package-info.java` and keeping dependency restrictions consistent. Oversimplifying by dumping everything into an application-wide `events` package can obscure business event ownership.

### Immutable event example

File `orders/events/OrderPlaced.java`:

~~~java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

Event design should prioritize:

- **Past-tense naming:** `OrderPlaced`, `PaymentCompleted`; expresses a business fact, unlike a command such as `SendConfirmationEmail`.
- **Small, immutable data:** identifiers, timestamps, and fields required by the contract; use `record` when appropriate.
- **No JPA entities or repositories:** avoids lazy loading, mutable state, and coupling to internal persistence.
- **Do not embed listener decisions in events:** `OrderPlaced` does not need `shouldSendEmail` or `shouldAwardPoints`; those are policies of the consuming modules.
- **Compatibility:** changing event fields or types requires evaluating all consumers, especially when persisted publications exist for replay.

If multiple consumers need additional data, consider adding a field that genuinely belongs to the event contract or using a public query API with an explicit dependency. Avoid turning the event into a full entity copy merely for convenience.

## 5. Define dependency boundaries with `package-info.java`

A listener in `notifications` is allowed to see `orders::events` without accessing `orders` implementations.

File `notifications/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
~~~

Similarly, `loyalty/package-info.java` can use:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.loyalty;
~~~

In this illustrative setup, both consumers only need to depend on `orders`' `events` named interface. If `notifications` later also listens to `payments::events`, add the allowed dependency after confirming the real requirement:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = { "orders::events", "payments::events" }
)
package com.acme.shop.notifications;
~~~

You can visualize the dependency direction as follows:

~~~mermaid
flowchart LR
    subgraph ORD["Module orders"]
        P["orders.internal<br/>OrderApplicationService"]
        E["orders.events<br/>OrderPlaced"]
        P -->|"publish"| E
    end

    subgraph NOT["Module notifications"]
        N["notifications.internal<br/>SendOrderConfirmation"]
    end

    subgraph LOY["Module loyalty"]
        L["loyalty.internal<br/>AwardPointsOnOrderPlaced"]
    end

    N -. "references orders::events" .-> E
    L -. "references orders::events" .-> E
~~~

Dashed arrows represent **source-code dependencies** from consumers to the event contract. At runtime, `orders` **publishes** the event, while `notifications` and `loyalty` **receive** it. Distinguishing these two directions prevents the misconception that the publishing module must import listeners to send notifications.

Also distinguish `allowedDependencies` from a list of event consumers: this annotation controls **whom the current module is allowed to depend on**, not where events must be delivered.

## 6. Place the publisher in the business service owning the transaction

Example order-creation handler in `orders.internal`:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(OrderRepository orders,
                            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        OrderEntity order = orders.save(OrderEntity.create(command));

        events.publishEvent(new OrderPlaced(
                order.getId(),
                order.getCustomerId(),
                Instant.now()
        ));

        return order.getId();
    }
}
~~~

`OrderRepository`, `PlaceOrderCommand`, and `OrderEntity` are illustrative internal types of `orders`, not Spring Modulith APIs. The example assumes `orders.save(...)` returns an entity with an assigned ID.

Key takeaways from this structure:

1. **The publisher lives in the `orders` module**, where the business context exists to know when `OrderPlaced` should be emitted.
2. **There are no direct calls** to `NotificationService` or `LoyaltyService`.
3. **The event contract is imported from the public package** `orders.events`.
4. **The order-creation transaction is managed by `orders`.** Post-commit listeners wait for the transaction to commit successfully before reacting.

Remember that `ApplicationEventPublisher.publishEvent(...)` publishes a Spring application event. This call alone **does not guarantee all listeners have finished**, is not asynchronous by default, and does not durably persist events on its own.

## 7. Place listeners in consuming modules

File `notifications/internal/SendOrderConfirmation.java`:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SendOrderConfirmation {

    private final NotificationGateway notifications;

    SendOrderConfirmation(NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(
                event.orderId(), event.customerId()
        );
    }
}
~~~

File `loyalty/internal/AwardPointsOnOrderPlaced.java`:

~~~java
package com.acme.shop.loyalty.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPlaced {

    private final LoyaltyService loyalty;

    AwardPointsOnOrderPlaced(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyalty.awardPointsForOrder(event.orderId());
    }
}
~~~

`NotificationGateway` and `LoyaltyService` are internal abstractions of each consumer and need real implementations in an actual project.

Spring Modulith's `@ApplicationModuleListener` combines event processing **after the publishing transaction commits**, **asynchronously**, and inside the listener's own transaction. This is a common choice for notifications, auditing, index synchronization, or awarding points after an order has been created.

If you need **synchronous** reactions or reactions **inside the same transaction**, pick a listener mechanism and transaction boundary matching your business needs; do not mechanically apply `@ApplicationModuleListener` to every task. For example, verifying sufficient stock before accepting an order usually requires an explicit validation or reservation step.

In a larger project, create **one listener per specific responsibility** instead of building a `GlobalEventListener` handling every event type. The two listeners above can be modified, tested, and operated independently.

## 8. Runtime flow and why package structure helps

~~~mermaid
sequenceDiagram
    autonumber
    participant API as API/Customer
    participant O as orders.internal
    participant DB as Order DB
    participant E as Spring event infrastructure
    participant N as notifications.internal
    participant L as loyalty.internal

    API->>O: placeOrder(command)
    O->>DB: Save order (transaction)
    O->>E: publishEvent(OrderPlaced)
    O->>DB: Commit
    O-->>API: orderId
    E-->>N: OrderPlaced (after commit)
    E-->>L: OrderPlaced (after commit)
    N->>N: Send confirmation
    L->>L: Award points
~~~

The diagram depicts **logical relationships** and omits scheduling details of asynchronous listeners; execution order between `notifications` and `loyalty` is **not guaranteed**. One listener may succeed while the other fails.

The package layout directly supports maintenance:

- Want to change order-creation rules: go to `orders.internal`.
- Want to add exposed event fields: inspect `orders.events` along with its consumers.
- Want to change email templates: go to `notifications.internal`.
- Want to adjust points policies: go to `loyalty.internal`.
- Want to find the event publisher: search for `publishEvent(new OrderPlaced(...))` in `orders`.
- Want to find every recipient: search for listeners taking an `OrderPlaced` parameter across the project.

The publisher does not need to change simply because a new module subscribes to the same event. However, the event contract remains a shared dependency that must be managed carefully when evolving.

## 9. Placing Event Publication Registry configuration and retry mechanisms

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners. When configured with an appropriate persistence mechanism (e.g., via a supported persistence integration), publications can be recorded and marked completed once consumers succeed.

A sensible split of responsibilities looks like this:

| Component | Recommended location | Responsibility |
| --- | --- | --- |
| Event contract | `orders.events` | Describes the event owned by `orders`. |
| Publisher | `orders.internal` | Emits the event when the order-creation business operation occurs. |
| Transactional listeners | `notifications.internal`, `loyalty.internal` | Execute consumer behavior after commit. |
| Registry persistence/configuration | Application configuration and suitable infrastructure module | Enables publication persistence, recovery mechanisms, and related settings. |
| Idempotency | Consumer owning the side effect | Prevents sending notifications or awarding points twice on replay. |
| Retry/recovery policy | Event operations and relevant consumers | Defines when to republish, retry limits, and handling prolonged failures. |
| Monitoring/tracing | Observability configuration and consumers | Tracks incomplete publications, processing duration, and errors. |

Avoid creating `com.acme.shop.events` merely as a "dumping ground" for all events from `orders`, `payments`, and `loyalty`. Doing so obscures contract ownership and encourages modules to bypass business boundaries. Nor does the registry **have to be a separate business module**: it is an infrastructure capability of Spring Modulith, configured appropriately for the system.

Another important detail: **the registry does not automatically turn every execution into exactly-once**. For example, a listener may send an email successfully yet stop before marking the publication complete; a retry may resend the email. Therefore:

~~~text
notifications.internal
├── SendOrderConfirmation.java
├── NotificationGateway.java
└── NotificationDeliveryRepository.java  # tracks idempotency if needed
~~~

If notification delivery might repeat, the consumer can store a unique key such as `(eventType, orderId, channel)` or a stable event identifier in its own data store. Specific implementation depends on business rules and the notification provider. For loyalty points, a unique constraint on `orderId + pointRule` can prevent duplicate credits.

**Limitation:** using only in-memory `ApplicationEventPublisher` without configuring publication persistence and recovery does not guarantee events will be replayed safely after an application crash. A reliable design combines properly transacted publishers, a registry where required, retry-safe listeners, and observability tools.

## 10. Verify module boundaries

A package structure pays off only with automated verification. Spring Modulith provides the `ApplicationModules` model to analyze dependencies and detect invalid relationships.

Application-wide verification example:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

In the recommended structure, these two dependencies must be avoided:

~~~java
// WRONG: notifications accesses orders implementation
import com.acme.shop.orders.internal.OrderRepository;

// WRONG: orders calls notifications implementation directly
import com.acme.shop.notifications.internal.NotificationGateway;
~~~

Instead, consumers only import:

~~~java
// RIGHT: depends on the exported event contract
import com.acme.shop.orders.events.OrderPlaced;
~~~

With `@NamedInterface("events")` and `allowedDependencies = "orders::events"`, architecture tests catch accidental unintended dependencies. Exact verification checks also depend on module metadata and configured verification rules.

### Testing events in the right module

You can write dedicated module tests:

- **`OrderModuleTests`** in the `orders` context using `@ApplicationModuleTest`, verifying that invoking order creation publishes `OrderPlaced` with expected data. Spring Modulith provides `PublishedEvents` to inspect published events.
- **`NotificationModuleTests`** verifying that a valid `OrderPlaced` causes `notifications` to send a confirmation for the right order. Simulate sender failures and retries to verify idempotency.
- **Transactional integration tests** confirming post-commit listeners do not execute when the order-creation transaction rolls back.
- **Recovery tests** against an actual registry setup to check incomplete publications, recovery behavior, and completion state.

With asynchronous listeners, tests must await/synchronize on outcomes deterministically, avoiding the assumption that listeners have already finished as soon as the publisher method returns.

## 11. Organizational patterns that easily cause problems

### 11.1. Splitting by technical layers at the application root

~~~text
com.acme.shop
├── controllers/
├── services/
├── repositories/
├── listeners/
└── events/
~~~

These packages mix code from multiple business domains. Under default module detection, they may even be detected as `controllers`, `services`, and `repositories` modules that do not reflect business boundaries. Changing one feature forces edits scattered across many packages.

**Adjustment:** organize `orders`, `notifications`, and `loyalty` as module packages; inside each module, split `internal`, `api`, `events`, or other subpackages as needed.

### 11.2. Grouping every event into one global package

~~~text
com.acme.shop.events
├── OrderPlaced.java
├── PaymentCompleted.java
└── LoyaltyPointsAwarded.java
~~~

A global `events` package hides the fact that `OrderPlaced` is owned by `orders` while `PaymentCompleted` is owned by `payments`. Consumers may end up depending on a "shared event module" containing everything.

**Adjustment:** keep each event contract close to its publishing module, e.g., `orders.events` and `payments.events`; create a genuinely independent contract/communication module only when business architecture truly requires one.

### 11.3. Placing listeners inside the publishing module just for easy searching

~~~text
orders.internal
├── OrderApplicationService.java
├── SendOrderEmailListener.java
└── AwardLoyaltyPointsListener.java
~~~

Two listeners perform work for `notifications` and `loyalty` while living inside `orders`. This forces `orders` to know the technical dependencies of other modules.

**Adjustment:** place each listener in the module **responsible for the side effect**. Maintain documentation listing consumers of `OrderPlaced` if traceability is needed, rather than bundling every listener in one place.

### 11.4. Allowing direct access to implementations

~~~text
notifications.internal.SendOrderConfirmation
    -> orders.internal.OrderRepository
~~~

Even when Java code compiles, this dependency leaks persistence models, breaks module boundaries, and causes internal changes in `orders` to impact `notifications`.

**Adjustment:** carry sufficient stable data in the event or create a purposeful public query interface. Never expose all of `internal` just to satisfy a local need.

### 11.5. Using events to replace every direct call

When a calling module needs an **immediate** result to make a decision inside the same business flow, an explicit synchronous API call may be more suitable. Post-commit events are ideal for reacting after a fact has occurred, yet introduce latency and eventual consistency across modules.

For instance, confirming payment limits before accepting an order should be modeled as a business step with a clear outcome. Sending a confirmation email after order creation succeeds is a strong candidate for an event.

## 12. Rules of thumb for choosing package structure

| Situation | Recommended layout | Reason |
| --- | --- | --- |
| New project, few events | Put `OrderPlaced` directly in `orders`. | Contract exported from the root package; simple while learning. |
| Module with many events | `orders.events` + `@NamedInterface("events")`. | Separates event contracts and sets explicit dependency limits. |
| Module with multiple distinct APIs | Create purpose-specific named interfaces like `api`, `events`. | Consumers depend only on what they actually need. |
| Sending notifications after order creation | Listener in `notifications.internal`. | `notifications` owns notification policies. |
| Awarding points after order creation | Listener in `loyalty.internal`. | `loyalty` owns point rules and deduplication. |
| Post-commit tasks that may fail | Use transactional listeners; configure registry/recovery as needed. | Tracks incomplete publications and manages retries. |
| Enforcing boundaries | `package-info.java` + `ApplicationModules.verify()`. | Catches modules depending on invalid implementations. |
| Evolving event schemas | Keep payloads small; review consumers and pending publications. | Reduces compatibility risks during replay. |

### Checklist when creating a new module

1. Identify the **business capability** the module owns and create a direct subpackage under the application package.
2. Put services, repositories, entities, and internal policies in `<module>.internal` or clearly named internal subpackages.
3. Identify which events represent **facts published by this module**, creating immutable records with minimal payloads.
4. Export events via the module's root package or a named interface such as `events`.
5. Place listeners in the module owning the **consuming behavior**, never piling them onto the publisher.
6. Where appropriate, declare `allowedDependencies` and run `ApplicationModules.verify()`.
7. Test event publication, post-commit processing, rollbacks, failures, and replay.
8. For critical tasks, design idempotency and incomplete-publication monitoring before going to production.

## 13. Hands-on exercise

Building on the structure above, add an internal alert feature when an order is canceled:

- The `orders` module publishes `OrderCancelled(orderId, occurredAt)` in `orders.events`.
- A new `audit` module lives directly under `com.acme.shop`.
- `audit.internal` contains a `RecordOrderCancellation` listener using `@ApplicationModuleListener`.
- `audit/package-info.java` restricts dependencies to `orders::events`.
- Do not add imports of `audit.internal` into `orders.internal`.
- Add tests for the cancellation event, rollback scenarios, and module boundary verification.

Question to explain afterward: **If `audit` writes data successfully yet the listener has not been marked complete, what happens on replay?** Hint: design a unique key based on `orderId` and audit action type to handle duplicate deliveries safely.

**Key takeaway:** Effective package structure for Spring Modulith Application Events starts with **business modules**, keeps event ownership in the **publishing module**, places listeners in **consuming modules**, exposes only the exact contracts needed, and hides implementations. This organization reduces coupling, supports independent testing, and simplifies managing post-commit tasks, the registry, retries, and observability.
