# Internal Packages Within Spring Modulith Module Boundaries

## 1. Why are internal packages needed?

Spring Modulith helps build a **modular monolith**: multiple business modules run inside the same Spring Boot application, yet each module has verifiable **dependency boundaries**. In the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, these boundaries are especially important because one goal of application events is so that the event-publishing module does not have to know which modules will handle it.

For example, when the `orders` module creates an order, the `notifications` module wants to send a confirmation email. If `notifications` reads the orders table directly via `orders`'s `OrderRepository`, the two modules become tightly coupled to each other's persistence details. Instead, `orders` can publish a public `OrderPlaced` event; `notifications` listens to the event without touching order repositories, entities, or implementation services.

**Internal packages** are where classes go that **only serve the internal implementation of a module**: repositories, entities, adapters, helpers, internal workflows, and listeners used solely within that module. Java's package mechanism governs compilation and visibility via `public`/`protected`/`private`/package-private; Spring Modulith adds a layer of **architectural conventions and inter-module dependency verification**.

## 2. Module root and sub-packages

Suppose the `ShopApplication` class sits in package `com.example.shop` and the application follows Spring Modulith's default module detection: each direct sub-package such as `orders` or `notifications` is an application module.

```text
com.example.shop
├── ShopApplication.java
├── orders/                           ← orders module
│   ├── OrderManagement.java          ← API in base package
│   ├── OrderPlaced.java              ← public event
│   ├── internal/                      ← internal details
│   │   ├── DefaultOrderManagement.java
│   │   ├── OrderRepository.java
│   │   └── OrderEntity.java
│   └── persistence/                   ← also an internal package
│       └── OrderJpaMapper.java
└── notifications/                    ← notifications module
    └── internal/
        ├── OrderNotificationListener.java
        └── EmailSender.java
```

In the default model:

| Location | Meaning to other modules |
| --- | --- |
| `com.example.shop.orders` | **Base package** of the `orders` module; types accessible externally per Java rules can belong to the module's default public API |
| `com.example.shop.orders.internal` | Sub-package, **considered internal** to `orders` |
| `com.example.shop.orders.persistence` | Also an internal package, even though its name is not `internal` |
| `com.example.shop.notifications.internal` | Implementation details owned by the `notifications` module |

Key takeaway: **`internal` is not a mandatory special keyword**. Under the default module organization, **sub-packages under the base package** are treated as internal parts, unless explicitly exposed as a named interface. Naming it `internal` helps developers recognize the design intent, though the name itself does not create the boundary.

> The rules described here apply to module structures following default conventions. When a project customizes module detection strategies or declares another layout, verify the actual base packages before concluding which packages are internal.

## 3. Java `public` differs from a module's public API

A class declared `public` in `orders.internal` can still be **allowed by the Java compiler to be imported** from `notifications` if both sit on the classpath. Yet that dependency **violates Spring Modulith boundaries by convention**.

Example to avoid:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.internal.OrderRepository; // Internal dependency!

class NotificationLookup {
    private final OrderRepository orders;

    NotificationLookup(OrderRepository orders) {
        this.orders = orders;
    }
}
```

Common points of confusion:

- `public` only determines visibility at **the Java language level**; it does not assert that the type should become an inter-module API.
- `package-private` is not accessible from its own sub-packages. For instance, `orders` and `orders.internal` are **two separate Java packages**.
- Spring component scanning can still detect `@Service`, `@Repository`, or `@Component` beans in internal packages if they fall within the scan scope. **Just because a bean can be managed by Spring does not mean it is a contract for other modules to use**.
- When multiple modules live in the same JVM, Spring Modulith **is not a runtime sandbox or firewall**. Architectural compliance relies on API design and dependency verification, such as `ApplicationModules.verify()`.

To make the distinction clear: a `public` class in `orders.internal` might need to be public because of Spring proxies, mapping, or another framework; it still **must not be referenced directly by other modules**.

## 4. Organizing API and implementation when publishing application events

With application-event communication, a clean layout typically includes:

1. **Public contracts** owned by the publishing module: event types and business APIs other modules are permitted to use.
2. **Internal implementation**: order-processing services, repositories, entities, helpers, and event-publishing logic.
3. **Listeners of receiving modules**: placed inside the internal package of the receiving module itself; importing only the publisher's public event types.

### 4.1. Event in `orders`'s public API

```java
// File: orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

/** Business fact: an order has been recorded. */
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Placing `OrderPlaced` in the base package lets other modules depend on a **small, stable contract** without needing to know `OrderEntity`, `OrderRepository`, or internal transactions in `orders`. The event payload uses immutable values suited for persistence, replay, and crossing module boundaries.

### 4.2. Publisher implemented in an internal package

```java
// File: orders/internal/DefaultOrderManagement.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;
import java.util.UUID;

@Service
class DefaultOrderManagement {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    DefaultOrderManagement(
            OrderRepository repository,
            ApplicationEventPublisher events
    ) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void placeOrder(OrderEntity order) {
        repository.save(order);
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

Here `OrderRepository` and `OrderEntity` are internal details; `OrderPlaced` is the contract other modules need to see. This illustrative example focuses on package placement and boundaries. In a real application, calls into `orders` should go through a public API like `OrderManagement`, and the API should accept business parameters/values rather than letting external modules pass `OrderEntity` directly.

Because `placeOrder` is transactional, listeners using the `AFTER_COMMIT` phase will only run once the transaction commits successfully. **Publishing an event before commit does not by itself prove durable event delivery**: tracking and recovering deliveries requires configuring the Event Publication Registry appropriately.

### 4.3. Listener in `notifications`'s internal package

```java
// File: notifications/internal/OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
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
```

`OrderNotificationListener` is an implementation detail **of `notifications`**, so placing it in `notifications.internal` makes sense. It only imports `OrderPlaced` from `orders`'s public API. The `orders` module does not need to import any type from `notifications`.

Spring Modulith's `@ApplicationModuleListener` is convenient for receiving events post-commit asynchronously and handling them in a dedicated transaction. It does not make email sending a rollbackable side effect, nor does it guarantee an email is sent only once. When a listener may be re-executed, apply an **idempotency key** or appropriate duplicate-prevention mechanism at the sender/receiver side.

Desired dependency diagram:

```mermaid
flowchart LR
    subgraph O["Module orders"]
        OA["API: OrderPlaced"]
        OI["Internal: service / repository / entity"]
        OI -->|"publish"| OA
    end
    subgraph N["Module notifications"]
        NL["Internal: OrderNotificationListener"]
        NS["Internal: EmailSender"]
        NL --> NS
    end
    NL -->|"subscribe via API"| OA
```

There is **no reverse dependency** from `orders.internal` to `notifications.internal`. The publisher exposes the event; listening modules actively choose how to react.

## 5. When a sub-package needs to be exposed: Named Interface

A module may have multiple public contracts—for example, grouping all events under `orders.events` instead of keeping everything in the base package. Under default conventions, `orders.events` is still an internal package. To expose it as a **named interface**, use `@NamedInterface` in `package-info.java`:

```text
orders/
├── OrderManagement.java
├── events/
│   ├── package-info.java
│   ├── OrderPlaced.java
│   └── OrderCancelled.java
└── internal/
    ├── DefaultOrderManagement.java
    └── OrderRepository.java
```

```java
// File: orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Then events inside `orders.events` become part of the `orders::events` named interface. Modules using it can import `com.example.shop.orders.events.OrderPlaced`; meanwhile `orders.internal.OrderRepository` remains internal.

If you want to explicitly restrict dependencies from the `notifications` module, you can declare its allowed dependencies:

```java
// File: notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
```

When constrained with `allowedDependencies` as shown, `notifications` may only depend on the declared `orders::events` contract. To use another base-package API or another interface, you must **review and declare the corresponding allowed dependencies**. This expresses deliberate coupling between modules via a very small contract.

Note: `@NamedInterface` only clarifies **the exposed area of a module**. It does not make events run asynchronously, become transactional, or get persisted; those are separate mechanisms at the Spring Events/Spring Modulith Events layer.

## 6. What if another module needs internal data?

Common situation: `notifications` receives `OrderPlaced`, yet needs the customer's email address to send the message, whereas `orders.internal.OrderEntity` holds that email address.

There are three design options to weigh:

| Option | When to apply | Boundary to maintain |
| --- | --- | --- |
| Include minimal data in the event | The needed value is available at publish time and safe to store/transmit | Event holds only necessary business data; avoid putting entire JPA entities |
| Query via a public API on `orders` or the customer-owning module | Listener needs current live data, or large payloads shouldn't be copied into events | API lives in base package/named interface; repository stays internal |
| Build a projection/read model owned by the receiving module | Need to reduce runtime coupling or optimize read queries | Synced asynchronously; accept latency and handle duplicate/out-of-order events |

Do not move `OrderEntity` or `OrderRepository` to the base package just to **bypass boundary warnings**. If multiple modules continually need access to that detail, revisit module responsibility splits, public API design, or data ownership.

Especially for post-commit handling, listeners should avoid relying on an entity attached to the publisher's persistence context. Passing an ID or an immutable data snapshot avoids lazy-loading coupling, transaction lifecycle issues, and internal ORM changes.

## 7. Verifying package boundaries with Spring Modulith

Add an architectural test to verify dependencies across modules:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Under the default model, this check detects invalid dependencies such as the `notifications` module accessing `orders.internal.OrderRepository` or dependency cycles between modules. It also validates `allowedDependencies` constraints and declared named interfaces.

Example analysis:

```text
// Valid dependency:
notifications.internal.OrderNotificationListener
    --> orders.OrderPlaced

// Disallowed dependency detected by architectural verification:
notifications.internal.NotificationLookup
    --> orders.internal.OrderRepository
```

For the test to stay useful, include it in your CI pipeline. Do not look only at direct import lines: dependencies can arise via constructor parameters, method signatures, annotations, or return types. When a violation is found, check **who owns the contract and data**, then fix the design rather than moving files just to turn the test green.

Boundary testing and event-delivery testing are complementary: `ApplicationModules.verify()` checks **dependency architecture**, while integration tests must check **commit/rollback, listeners, registry, retries, and idempotency**. An architectural test cannot prove that an event was processed successfully after a database commit.

## 8. Common design mistakes

### Mistake 1: Placing events in `orders.internal.events`

If `notifications` has to import `orders.internal.events.OrderPlaced`, the receiving module depends on an internal package of the publishing module. If an event is a shared contract, move it to the base package or an exposed named interface. Package paths are also part of a Java type's contract; when relocating event classes already persisted for replay, evaluate data and serializer compatibility.

### Mistake 2: Exposing all repositories/entities for convenience

Moving `OrderRepository` up to `orders` lets other modules import it, but exposes database structure and persistence workflows. Later ORM or table changes can impact multiple modules. Expose only genuinely necessary business operations.

### Mistake 3: Having the publisher call the receiving module's listener directly

`orders.internal.OrderService` calling `notifications.internal.EmailSender` means the publisher knows implementation details of the receiver. That defeats the purpose of reducing coupling with application events; when sending email is an independent side effect, publish an event and let the receiving module register its own listener.

### Mistake 4: Assuming `public` or `@Component` grants cross-boundary access

Spring can instantiate the bean and the Java compiler can compile the import, yet the module architecture can still be invalid. Focus on verifying dependency direction between modules rather than relying solely on whether the program runs.

### Mistake 5: Confusing package boundaries with event delivery guarantees

Placing listeners in `notifications.internal` and events in `orders.events` clarifies dependencies. It **does not** by itself solve lost publications, listener failures, duplicate processing, or event ordering. For reliable event delivery, choose the post-commit phase, configure an appropriate Event Publication Registry/recovery mechanism, use controlled retries, design idempotency, and monitor incomplete publications.

## 9. Checklist for application-event modules

Before integrating two modules with application events, check:

1. **Owner**: which module owns the event? Does the event name express a business fact of that module?
2. **API**: is the event type located in the base package or an exposed named interface?
3. **Internal**: do repositories, entities, helpers, and implementation services remain inside internal sub-packages of the owning module?
4. **Dependency direction**: does the receiving module import only public events/APIs; does the publishing module avoid importing listeners or internal services of the receiving module?
5. **Transaction**: when is the event published; should listeners run inside the source transaction or after commit?
6. **Reliability**: if a listener fails or the process restarts, are appropriate detection, retry, recovery, and deduplication mechanisms in place?
7. **Testing**: does `ApplicationModules.verify()` run in CI alongside integration tests covering commit, rollback, and retries?

**Takeaway:** Internal packages protect **encapsulation and implementation ownership** for each Spring Modulith module. When events sit in a small public API, publishers and receivers can evolve their internals with minimal mutual impact. Package boundaries establish the architectural foundation; transactions, the Event Publication Registry, retries, and idempotency address the operational requirements of reliable event delivery.
