# Unidirectional Dependencies

## 1. Why does dependency direction determine module boundary quality?

In a **modular monolith** application, modules run together in a single process yet still require clear business and source-code boundaries. A boundary is only truly useful if each module knows **who it is allowed to depend on** and **which modules are allowed to use its API**.

Suppose an e-commerce application has four modules:

- `catalog` manages product information eligible for sale.
- `orders` creates orders, validates ordering conditions, and publishes order events.
- `notifications` sends confirmations to customers when orders are created.
- `analytics` aggregates metrics from order events.

When `orders` needs to look up a price, it calls the **public API** of `catalog`. Once an order is placed, `orders` publishes `OrderPlaced`; `notifications` and `analytics` register listeners to react. If `orders` does not import classes belonging to `notifications` or `analytics`, adding new notification types or reports will not force edits to the orchestration logic inside `orders`.

**Unidirectional dependency** means a relationship between two modules is defined in one explicit direction, such as `orders → catalog`. If the reverse direction `catalog → orders` also appears, the two modules form a **direct dependency cycle** and can no longer evolve independently with ease. With multiple modules, cycles can also be indirect: `A → B → C → A`.

The goals of this lesson are to understand:

1. How dependency direction in **source code** differs from event delivery direction at runtime.
2. How to use public APIs, internal packages, and application events to keep the dependency graph **acyclic**.
3. How Spring Modulith detects boundary violations via `ApplicationModules.verify()` and constrains dependencies with `allowedDependencies`.
4. How to preserve unidirectional dependencies when using post-commit listeners, the Event Publication Registry, and retries.

## 2. Distinguishing code dependencies from runtime communication flow

One module **depends on** another at the Java level when its source code references types or APIs belonging to the other module. For example:

~~~java
// Code belonging to the orders module
import com.example.shop.catalog.CatalogQuery;

class OrderApplicationService {
    private final CatalogQuery catalog;

    OrderApplicationService(CatalogQuery catalog) {
        this.catalog = catalog;
    }
}
~~~

Importing `CatalogQuery` creates a static dependency edge **orders → catalog**, because `orders` needs `catalog`'s API to compile. Arrow direction in a dependency graph should be defined consistently as **consuming module → consumed module**.

With events, a detail that often causes confusion is that **runtime event flow direction can be opposite to source-code dependency direction**:

~~~mermaid
flowchart LR
    subgraph DEP["Source dependency graph — A → B means A uses B's API"]
        N["notifications"] -->|"imports OrderPlaced"| O["orders"]
        A["analytics"] -->|"imports OrderPlaced"| O
        O -->|"uses CatalogQuery"| C["catalog"]
    end
~~~

At runtime, `orders` publishes the event, while `notifications` and `analytics` receive it:

~~~mermaid
flowchart LR
    O["orders"] -->|"publish OrderPlaced"| E(("Application Event"))
    E -->|"dispatch"| N["notifications"]
    E -->|"dispatch"| A["analytics"]
~~~

The two diagrams describe **two different kinds of relationships**. Because `notifications` must know the `OrderPlaced` class, it has a Java dependency on `orders`'s event API. Yet `orders` knows nothing about `notifications`'s listeners or services; thus **no reverse source-code dependency edge exists**.

Saying "using events means zero dependencies" is inaccurate. An event is still a **contract between the publishing module and receiving modules**. The benefit lies in the publishing module not having to know every receiver or call their implementations.

## 3. The dependency graph must be a DAG

Architecture can be modeled as a **directed graph**: each vertex is a module, and each edge is an allowed source-code dependency. The ideal graph for independence is a **DAG (directed acyclic graph)**—a directed graph with **no cycles**.

Example of a valid graph:

~~~mermaid
flowchart TB
    N["notifications"] --> O["orders"]
    A["analytics"] --> O
    O --> C["catalog"]
    I["inventory"] --> C
    F["fulfillment"] --> O
    F --> I
~~~

Here, `fulfillment` can depend on both `orders` and `inventory` APIs; that does not create a cycle on its own. A DAG also **does not mandate** a rigid multi-layer architecture or restricting each module to at most one dependency.

Example of an invalid graph:

~~~mermaid
flowchart LR
    O["orders"] --> P["payments"]
    P --> I["inventory"]
    I --> O
~~~

If `orders` calls the payments API, `payments` accesses the inventory API, and `inventory` imports an implementation from `orders`, the three form a dependency cycle. Common consequences include:

- Changing one module's API forces multiple other modules to change along with it.
- Testing one module in isolation becomes difficult because cyclic dependencies must be instantiated.
- Separating package structure and transaction rules in the future becomes harder.
- State ownership blurs: one module might call back to mutate another module's data.
- Nested runtime call loops become likely, causing hard-to-trace business and transaction bugs.

Spring Modulith can inspect module dependencies detected in source code and flag dependency cycles. Even so, an acyclic Java graph **does not guarantee** there are no indirect business loops over SQL, synchronous events, or HTTP; those flows must also be designed and tested.

## 4. Building an example where orders depends only on catalog

Suppose each direct sub-package under `com.example.shop` is an application module under Spring Modulith's conventional configuration:

~~~text
com.example.shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogQuery.java           # Public API
│   ├── ProductView.java            # Public DTO
│   └── internal/
│       ├── ProductEntity.java
│       └── JpaCatalogQuery.java
├── orders/
│   ├── OrderPlaced.java            # Public event
│   └── internal/
│       ├── OrderEntity.java
│       ├── OrderRepository.java
│       └── OrderApplicationService.java
├── notifications/
│   └── internal/
│       ├── OrderPlacedNotificationListener.java
│       └── NotificationService.java
└── analytics/
    └── internal/
        └── OrderPlacedProjectionListener.java
~~~

Under Spring Modulith's API conventions, types in a module's root package can be exposed to other modules, while internal packages are not permitted access paths. When a sub-package needs to be exposed, define a **named interface** instead of exposing the entire implementation.

### 4.1. catalog provides a stable read API

~~~java
// CatalogQuery.java
package com.example.shop.catalog;

import java.util.UUID;

public interface CatalogQuery {
    ProductView requireSellable(UUID productId);
}
~~~

~~~java
// ProductView.java
package com.example.shop.catalog;

import java.math.BigDecimal;
import java.util.UUID;

public record ProductView(UUID productId, BigDecimal price) {}
~~~

`ProductView` is an immutable DTO. `orders` does not need to import `ProductEntity`, `JpaCatalogQuery`, or `CatalogRepository`. The `catalog` module can change how it queries the database as long as it preserves the exposed API contract.

### 4.2. orders handles business logic and publishes an event

~~~java
// OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

~~~java
// OrderApplicationService.java
package com.example.shop.orders.internal;

import com.example.shop.catalog.CatalogQuery;
import com.example.shop.catalog.ProductView;
import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final CatalogQuery catalog;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderApplicationService(CatalogQuery catalog,
                                   OrderRepository orders,
                                   ApplicationEventPublisher events,
                                   Clock clock) {
        this.catalog = catalog;
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(UUID productId, UUID customerId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        ProductView product = catalog.requireSellable(productId);
        OrderEntity order = orders.save(
                OrderEntity.create(product.productId(), customerId,
                                   quantity, product.price()));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.getId(),
                customerId, Instant.now(clock)));
        return order.getId();
    }
}
~~~

The illustrative snippet assumes `OrderEntity`, `OrderRepository`, `Clock`, and an implementation of `CatalogQuery` have been created and configured. If product prices can change, the rule for storing the **snapshotted order price** must be explicitly defined by `orders`; the example above stores the price received when creating the order.

Here, `orders` depends on `catalog` **via a read API**; order persistence steps belong to `orders.internal`. After placing the order, `orders` publishes a business fact: `OrderPlaced`. It does not import `NotificationService` and does not need to know how many listeners exist.

### 4.3. notifications receives the event from orders

~~~java
// OrderPlacedNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedNotificationListener {
    private final NotificationService notifications;

    OrderPlacedNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmationOnce(
                event.orderId(), event.customerId());
    }
}
~~~

`sendOrderConfirmationOnce(...)` is an illustrative method: its implementation must include a deduplication key (for example `orderId + notificationType`) and persist appropriate delivery state. A Java annotation alone does not guarantee once-only sending.

The static dependency of `notifications` is **notifications → orders**, because the listener imports the public event type. Only the receiving module changes when adding a notification channel; the `orders` module stays untouched.

If `analytics` also listens to `OrderPlaced`, it only needs to know the event and write its own projection. `analytics` should not read `orders.internal.OrderRepository` directly and mutate tables belonging to `orders`.

## 5. Protecting dependency direction with Spring Modulith

Spring Modulith constructs the application module model from the package layout and enables verifying the discovered module relationships. Two essential tools for **unidirectional dependencies** are public APIs and restricting which modules may be depended upon.

### 5.1. Expose only the types that must be used

For instance, `catalog` exposes `CatalogQuery` and `ProductView` in its root package, keeping repositories/entities in `catalog.internal`. Other modules import only public types. If `orders` tries to import `catalog.internal.ProductEntity`, it reaches into another module's implementation, breaking encapsulation boundaries.

When placing APIs in a sub-package, declare a *named interface* by convention:

~~~java
// com/example/shop/catalog/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.catalog.api;
~~~

Types placed in `catalog.api` then form an exposed interface surface named `catalog::api`. Only use this example if those interfaces/DTOs are actually moved into that package; in the snippet above, `CatalogQuery` and `ProductView` reside in the root `catalog` package.

### 5.2. Restrict allowed module references

You can declare a constraint for `orders` in `package-info.java`:

~~~java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.example.shop.orders;
~~~

This declaration states that `orders` is allowed to depend on the `catalog` module, in addition to foundational components outside the application's module model. If `orders` accidentally imports an API from `notifications` or an unpermitted business module, module verification can detect the out-of-scope dependency.

When using the *named interface* `catalog::api`, you can narrow the restriction further:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog::api"
)
package com.example.shop.orders;
~~~

The `package-info.java` snippets above **are two alternative configurations**—do not place both into the same package simultaneously. The dependency list must match the actual package/API organization; if `orders` legitimately needs another module's API, declare it explicitly and re-check the graph.

### 5.3. Automated structural verification

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTest {

    @Test
    void dependenciesFollowModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` is a module-boundary verification step well suited for CI: it can detect access to non-public internals, disallowed dependencies, and cycles between application modules. Verification outcomes depend on the module configuration, packages, and relationships detected by Spring Modulith.

Do not rely solely on code **compiling successfully**. Java allows importing a public class in another package, yet that does not mean the class is permitted across Spring Modulith boundaries.

## 6. How to handle bidirectional dependencies when they arise

Suppose a system initially has these relationships:

~~~text
orders   -> notifications   // orders calls email sending when creating an order
notifications -> orders     // notifications reads order status
~~~

There are at least three approaches, each addressing a different root cause:

**Approach 1: Publish an event when the receiver only needs to react to an occurrence.**

- `orders` publishes `OrderPlaced` after recording the order.
- `notifications` imports the `OrderPlaced` type and registers its own listener.
- Remove the direct call from `orders` to `notifications` if sending the notification is a secondary side effect rather than a mandatory condition for accepting the order.

The static graph becomes **notifications → orders**. If email fails, the order can still exist; add retries and idempotency.

**Approach 2: Use a read-only API from the owning module when live state is needed.**

If `notifications` needs the latest order details, `orders` exposes `OrderLookup` returning a DTO. `notifications` still depends unidirectionally on `orders`, without importing internal entities or repositories.

**Approach 3: Move orchestration into the business module genuinely responsible for the workflow.**

Suppose both `orders` and `payments` must make decisions based on each other while needing immediate results. A `checkout` module can orchestrate via public APIs:

~~~mermaid
flowchart TB
    X["checkout"] --> O["orders"]
    X --> P["payments"]
~~~

This diagram fits when `checkout` genuinely owns the checkout workflow and invariants can be upheld across those APIs. Do not invent an artificial orchestrator module just to make the graph look tidy; if two pieces co-own a tight data invariant, reconsider **business boundaries and data ownership**.

Do not create a `common` module to dump every module's entities, repositories, and services into one place. That typically just **relocates coupling into a shared spot** without clarifying behavioral ownership. A shared kernel should contain only genuinely shared, stable, and well-scoped concepts.

## 7. Unidirectional does not mean every interaction is asynchronous

Business needs govern choosing between a synchronous API and an event:

| Scenario | Typical dependency relationship | Appropriate communication style |
| --- | --- | --- |
| `orders` needs the current price before placing an order | `orders → catalog` | Synchronous `CatalogQuery` API call |
| `notifications` reacts when an order is created successfully | `notifications → orders` | Listener for `OrderPlaced` |
| `analytics` updates reporting data | `analytics → orders` | Event and dedicated projection |
| `checkout` must know whether payment succeeded or failed before replying | `checkout → payments` | API call or transactional workflow with explicit states |
| A module reads its own data | Adds no cross-module dependency | Internal repository/service |

Distinguish carefully:

**`@EventListener`:** under standard Spring configuration, the listener executes **synchronously at `publishEvent(...)`**. If the listener calls back into the source module, it can create complex call chains even when the Java graph has no direct import cycle. Exceptions in a synchronous listener can also impact the publisher's transaction.

**`@TransactionalEventListener`:** by default, triggers only after a successful commit (`AFTER_COMMIT`) when the event is published inside an active transaction. This annotation does not automatically enable async execution and does not open a new transaction on its own. If published outside a transaction, the listener does not run by default unless `fallbackExecution = true` is configured.

**`@ApplicationModuleListener`:** provided by Spring Modulith, combining post-commit execution, async execution, and a dedicated transaction (`REQUIRES_NEW`). This pattern fits reactions that depend on committed outcomes, such as notifications or projection updates. Ensure async infrastructure and an executor are appropriately configured in the application.

With the model where `orders` publishes an event and `notifications` processes it after commit, a notification failure **cannot roll back the committed order**. This is a consistency trade-off, not merely an annotation detail.

## 8. Preserving boundaries in reliable event processing

If application events only exist in memory, the system can lose work when the process stops between the source module's commit and listener execution. Spring Modulith provides the **Event Publication Registry** to record publications for tracked transactional listeners, enabling detection of incomplete publications and supporting recovery.

A typical flow:

~~~mermaid
sequenceDiagram
    participant API as API Client
    participant O as orders
    participant DB as Database
    participant R as Publication Registry
    participant N as notifications
    API->>O: placeOrder(...)
    O->>DB: Save order (transaction A)
    O->>R: Record publication for eligible listener (A)
    O->>DB: COMMIT A
    DB-->>API: Order created successfully
    R-->>N: Deliver event after commit
    N->>DB: Persist notification status (transaction B)
    N-->>R: Processing complete
~~~

The diagram simplifies how Spring executes events and the registry; implementations and completion-marking timing may vary by version/configuration. To persist publications durably, select an appropriate registry backend (such as JDBC/JPA) and configure the database and transactions. Using `@ApplicationModuleListener` alone does not turn an event into a durable message.

Unidirectional boundaries remain intact when:

1. `orders` only publishes `OrderPlaced` belonging to its own API.
2. The registry is technical event-delivery infrastructure, **not a business API of `notifications`** that `orders` has to call.
3. `notifications` owns its retry policy, delivery status, attempt limits, and side-effect tracking.
4. Listeners handle events idempotently using a business key such as `(order_id, notification_type)`. Publications may be redelivered after a failure or restart.
5. Incomplete publication counts, processing latency, listener errors, and retry counts are observed to catch incidents without coupling the receiver's monitoring logic into the publisher.

**The Event Publication Registry does not guarantee external side effects happen exactly once.** If an email is sent successfully and the JVM stops before completion is recorded, recovery can lead to resending. Safety here is the responsibility of idempotency design and processing state within the receiving module.

Do not turn internal events into a "trick" to hide a dependency when the publisher actually needs the receiver's result before committing. In that case, use a synchronous API or an explicit stateful long-running workflow.

## 9. Testing goes beyond checking arrows on a diagram

A unidirectional dependency architecture must be validated across three levels:

| Verification level | Question | Evidence |
| --- | --- | --- |
| Module structure | Are there cycles or unauthorized internal API accesses? | `ApplicationModules.of(...).verify()` PASSES |
| Communication contract | Does the publisher emit the right event and does the consumer use the right public event? | Independent publisher and listener tests |
| Transactions and reliability | Do rollbacks, duplicate deliveries, and retries corrupt data? | Integration tests with real commits, failure simulation, and recovery |

Scenarios worth testing:

- **API violation:** try importing `catalog.internal.ProductEntity` in `orders`. Structural verification should detect it if that dependency falls within the analyzed module scope.
- **Dependency cycle:** add a call from `catalog` to `orders`'s API while `orders → catalog` already exists. Structural verification should detect the cycle.
- **Publisher rollback:** create an order and then throw an exception inside the transaction. An `AFTER_COMMIT` listener must not process as though the order completed.
- **Listener failure:** the committed order remains intact; the failed publication is stored/tracked properly according to the configured registry.
- **Duplicate listener delivery:** redeliver the same `OrderPlaced`, ensuring the notification table/action does not produce unintended duplicate effects.
- **Consumer decoupling:** remove the `analytics` module or add a `reporting` listener without modifying `orders` business code.

With asynchronous `@ApplicationModuleListener`, tests must genuinely trigger commit and **wait for the outcome with a timeout**; do not assert immediately after `publishEvent(...)`. If a test method is wrapped in an auto-rolling-back test transaction, `AFTER_COMMIT` listeners may never run.

`verify()` does not inspect every real-world dependency path, such as raw SQL via `JdbcTemplate` touching another module's tables, reflection, or dependencies over external endpoints. Combine it with code reviews and data ownership rules for those cases.

## 10. Migrating a monolith with bidirectional dependencies to unidirectional ones

When refactoring an existing system, prioritize verifiable steps:

1. **Map the current graph.** List each module and all cross-boundary imports, injections, API calls, and data read/write paths. Flag direct and indirect cycles.
2. **Identify the source of truth and owner.** Which module is responsible for order state, transactions, inventory, or notifications? Only the owner decides how that data is written.
3. **Define small public APIs.** Separate required interfaces/DTOs/value objects from internal repositories/entities. Do not assume every `public` class belongs in an inter-module contract.
4. **Classify interactions.** Calls needing immediate responses use APIs; reactions to committed outcomes can use events.
5. **Replace unnecessary dependency directions.** Move orchestration to the appropriate owner, or shift secondary calls to listeners consuming the source module's events.
6. **Set up structural checks.** Add `allowedDependencies` and `ApplicationModules.verify()`; add tests for events, rollbacks, and idempotency.
7. **Observe after changes.** Monitor listener latency, pending publications, retry results, and projection data when shifting from synchronous to post-commit execution.

An apparently simple change like replacing `notifications.send(...)` with `publishEvent(...)` can alter **transaction semantics**. Decide beforehand whether the system accepts a successful order even when email sending fails; if so, define a notification recovery policy.

## 11. Hands-on exercise: detecting and breaking a dependency cycle

Given a system with three modules:

~~~text
orders         -> payments        // Order placement calls PaymentService
payments       -> notifications   // Payment calls NotificationService
notifications  -> orders          // Email looks up OrderRepository
~~~

Perform the following:

1. Draw the static dependency graph and point out the cycle. Identify which APIs/repositories are crossing boundaries.
2. Determine whether sending an email is mandatory for payment to succeed. If not, replace the call from `payments` to `notifications` with a `PaymentConfirmed` event in `payments`'s API.
3. Have `notifications` import only `PaymentConfirmed` and, if needed, call a public read-only API of `orders`. Never import the internal `OrderRepository`.
4. Re-check the graph: `orders → payments`, `notifications → payments`, and `notifications → orders`. The `payments → notifications` edge is gone, so the cycle in the initial example is eliminated.
5. Set appropriate `allowedDependencies` and run `ApplicationModules.of(...).verify()` in a test.
6. Write tests for successful payment, transaction rollback, listener failure, and redelivering the same event; define a deduplication key for emails.

**Thought questions:** if `notifications` still requires `payments` to call it and wait for a result, how far can events go toward breaking the source-code cycle? If an event is emitted after commit while the registry lacks durable persistence, what can a JVM crash cause? If `notifications` imports `orders.OrderPlaced`, which direction does the source-code dependency point and why?

## 12. Guiding principles

**Unidirectional dependencies** are a rule about **APIs and source code**: the using module knows the public contract of the used module, while the used module does not need to know the caller's implementation. A system with many dependencies is still healthy if those relationships form no cycles and preserve business ownership.

With Spring Modulith, expose necessary interfaces/DTOs/events, hide internal repositories/entities, constrain `allowedDependencies` when appropriate, and run `ApplicationModules.verify()` in CI. **Application events** prevent the publisher from depending directly on consuming modules, though consumers still depend on the event contract. When listeners run after commit, add the publication registry, recovery capabilities, idempotency, and tests to keep boundaries solid even when failures occur.

**Official reference documentation:**

- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
