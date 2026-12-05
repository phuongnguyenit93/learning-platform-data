# Related Components in Spring Modulith

## 1. The Big Picture

Spring Modulith supports building a **modular monolith**: the application is still deployed as a single unit, yet its source code is organized into **business modules with clear boundaries**. Each module owns the behavior and data for a slice of business logic; other modules interact via exposed APIs or through **application events**. In doing so, the system reduces direct coupling between modules without prematurely splitting into multiple independently deployed services.

Within the scope of event-based communication, Spring Modulith can be viewed as a set of collaborating components:

1. **Application module** defines who owns business capabilities and which access points are permitted.
2. **Domain/application event** expresses a business fact that has occurred.
3. **Event publisher** announces the event to Spring's application event infrastructure.
4. **Event listener** in interested modules receives and handles the event.
5. **Transaction and event publication registry** govern when listeners execute and help track incomplete executions.
6. **Testing, architecture verification, and observability tools** help catch invalid dependencies, test event flows, and operate the system.

For example, when the `orders` module confirms an order, the `notifications` module can send a confirmation email while the `reporting` module updates statistics. The two event-receiving modules do not need to directly call internal implementation classes of `orders`.

```mermaid
flowchart LR
    Client[HTTP / UI] --> Orders[Module orders]
    Orders --> DB[(Order data)]
    Orders --> Publisher[ApplicationEventPublisher]
    Publisher --> Event[OrderConfirmed event]
    Event --> Notifications[Module notifications]
    Event --> Reporting[Module reporting]
    Event -. Publication tracking .-> Registry[(Event Publication Registry)]
    Registry -. Track completion .-> Notifications
    Registry -. Track completion .-> Reporting
```

The diagram illustrates **logical responsibilities**; it does not imply each box is a separate process or message broker. With internal application events, components normally still run inside the same Spring Boot application. The registry is additional infrastructure once publication persistence and tracking are configured.

## 2. Application Modules and Business Boundaries

### 2.1. A Module Is Part of the Application, Not a Microservice

In Spring Modulith's default structure, direct subpackages under the application's root package are typically detected as application modules. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── Order.java
│       └── OrderRepository.java
├── notifications
│   ├── OrderNotificationListener.java
│   └── internal
│       └── MailSenderAdapter.java
└── reporting
    └── OrderReportingListener.java
```

In this example, `orders`, `notifications`, and `reporting` are three modules. They belong to the same Java application, yet each module has a distinct responsibility:

| Component | Primary Responsibility | Relationship with Application Events |
| --- | --- | --- |
| `orders` | Creates, updates status, and enforces order rules | Publishes events when a business fact is established |
| `notifications` | Composes and sends notifications to customers | Listens to events and performs auxiliary tasks |
| `reporting` | Builds data for reporting | Listens to events and updates read models or metrics |
| `ShopApplication` | Bootstraps the Spring Boot application | Serves as the entry point for Spring Modulith to detect the module model |

**Key point:** packages are not just for organizing files. Module boundaries carry architectural meaning: other modules should access exposed types rather than directly depending on `orders.internal.OrderRepository` or internal entities.

### 2.2. Public API, Internals, and Named Interfaces

By basic convention, types exposed in the module's root package form the module's API; types in subpackages are generally considered internal unless declared as a **named interface**. Therefore, placing events in `orders.events` is an architectural decision that requires intentionally exposing that package if other modules will use those types.

Example in `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Event in the exposed package:

```java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(UUID orderId, Instant occurredAt) {
}
```

If `notifications` is only permitted to depend on `orders`' event interface, you can declare `notifications/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
```

`orders::events` refers to the `events` named interface of module `orders`. This is an architectural dependency verification rule, not a topic name or queue address. Depending on actual design, a module can expose additional APIs or adjust its allowed dependencies list.

Publishing an event contract tells listener authors which data they can rely on. An event should contain essential, stable data such as `orderId` and confirmation timestamp; avoid turning raw JPA entities containing lazy relationships, mutable state, or internal details into inter-module APIs.

## 3. Components of an Application Event Flow

### 3.1. Event: Describing What Happened

Good events are typically named in the past tense, such as `OrderConfirmed`, `PaymentCaptured`, or `CustomerRegistered`. The name expresses **an event that occurred**, rather than commanding another module to act. This distinction allows adding or removing listeners without modifying business logic in the publishing module.

Several principles for designing events:

- Use clear, readable data values; Java's immutable `record` is a convenient choice.
- Define emission timing: an `OrderConfirmed` event must correspond to an order state confirmed inside the business transaction.
- Keep the contract stable enough that listeners do not need to know the publisher's entity or repository layout.
- If a listener might receive an event again upon retry, include an appropriate business key or event ID to prevent duplicate effects.
- Do not indiscriminately pack sensitive data into events; share only information genuinely needed by receivers.

For instance, an event carrying only `orderId` lets listeners query exposed data via an appropriate API; an event including additional needed fields like `customerId` or notification type reduces reverse calls by listeners. This is a design trade-off balancing autonomy and contract stability.

### 3.2. Publisher: Emitting Events During Business Processing

Spring Framework provides `ApplicationEventPublisher`. Spring Modulith uses Spring's event infrastructure and adds module-based organization along with related capabilities.

Illustrative core of an application service in `orders`:

```java
@Service
public class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository repository,
                        ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void confirmOrder(UUID orderId) {
        Order order = repository.findById(orderId).orElseThrow();
        order.confirm();

        publisher.publishEvent(
            new OrderConfirmed(orderId, Instant.now())
        );
    }
}
```

The snippet is illustrative: `Order`, `OrderRepository`, and imports belong to the specific application. In a JPA project, changes to entities managed by the persistence context can be written upon flush/commit; persistence details are managed by the `orders` module.

`publishEvent(...)` dispatches the event to the **in-process** event system. The call itself does not create a Kafka topic, does not guarantee the event has already been processed by receiving modules, and does not automatically make the event a durable message. Actual behavior depends on the listener type, transaction, and configured Spring Modulith components.

### 3.3. Listener: Reacting in the Receiving Module

An event-consuming listener can live in another module. Spring Framework and Spring Modulith provide several ways to listen to events, each with different timing semantics:

| Mechanism | Typical Execution Timing and Style | Suitable When |
| --- | --- | --- |
| `@EventListener` | Runs synchronously on publish by default, unless configured async | Simple internal processing where tight coupling to publisher flow is acceptable |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | Runs after the associated transaction commits successfully; requires an active transaction by default | Producing side effects only after source data has committed |
| `@ApplicationModuleListener` | Spring Modulith shorthand for a transactional listener running asynchronously in its own transaction | Other modules handle post-commit tasks and need isolation from the main path |

For example, `notifications` can consume `OrderConfirmed` like this:

```java
@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

Here, `NotificationService` belongs to `notifications`; the `orders` module does not need to import or call this service at all. For asynchronous listeners to work properly, the application needs async infrastructure and appropriate configuration; verify those in the Spring Modulith/Spring Boot version you are using.

When `orders` rolls back, a transactional listener in the `AFTER_COMMIT` phase will not execute post-commit order tasks. Conversely, a regular synchronous `@EventListener` might already have run inside the still-uncommitted transaction, so be cautious if the listener sends emails, makes HTTP calls, or interacts outside the database.

### 3.4. Transaction: Binding Events to Data State

Transactions define consistency boundaries. In an ordering flow, two moments must be distinguished:

```mermaid
sequenceDiagram
    participant API as API / Controller
    participant Orders as orders
    participant TX as Transaction
    participant Events as Spring Events
    participant Listener as notifications listener

    API->>Orders: confirmOrder(orderId)
    Orders->>TX: Start / join transaction
    Orders->>Orders: Update order state
    Orders->>Events: publishEvent(OrderConfirmed)
    Note over Events,Listener: Post-commit listener has not run yet
    Orders->>TX: Commit
    alt Commit succeeded
        Events-->>Listener: Deliver event after commit
        Listener->>Listener: Send confirmation / save own state
    else Rollback
        Note over Events,Listener: Do not trigger AFTER_COMMIT listener
    end
```

Listening after commit prevents side effects for rolled-back data changes. However, **after commit does not guarantee processing succeeds**: the process might stop before the listener finishes, the email service might fail, or an external operation might execute multiple times upon retry.

For business invariants that must hold immediately when the API returns—such as preventing overselling stock—do not indiscriminately offload all stock checking or reservation onto asynchronous listeners. Immediate consistency constraints belong in an appropriate transactional or business coordination mechanism. Application events are especially useful for notifications, projection updates, auditing, or work suited to **eventual consistency**.

## 4. Event Publication Registry and Reliable Event Delivery

### 4.1. What Does the Registry Do?

Spring Modulith includes an **event publication registry** mechanism to track publications destined for transactional event listeners. When configured with a suitable storage backend, the system can persist incomplete publication state and mark it completed once the listener finishes successfully.

Distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| **Event published** | The publisher dispatched an event to the in-application dispatch mechanism |
| **Publication recorded** | Registry infrastructure recorded event delivery for a target listener per configured mechanism |
| **Publication completed** | The listener finished and the registry recorded successful processing status |

One event with multiple listeners can correspond to multiple publications. For instance, the same `OrderConfirmed` might succeed in `notifications` yet fail in `reporting`; state must be tracked **per listener**, rather than with a single success flag for the entire event.

The registry typically integrates with transactions to preserve consistency between committed business data and pending publications. The storage backend can rely on persistence options supported by your Spring Modulith version; add the proper dependencies and configuration, as using `ApplicationEventPublisher` alone does not create a durable registry.

### 4.2. When a Listener Fails, What Should the System Do?

Suppose `orders` committed successfully, yet the email service is temporarily down:

```text
orders: update order           -> COMMITTED
OrderConfirmed                 -> published
notifications listener         -> FAILED
registry (if configured)       -> incomplete publication
recovery / appropriate replay  -> listener retries processing
notifications listener         -> COMPLETED
registry                       -> mark completed
```

The registry provides the basis to **inspect and resume incomplete publications**, though retry/resubmission policies, trigger timing, durability guarantees, and operational procedures depend on your configuration, version, and actual backend. Do not assume all errors automatically recover right away without corresponding configuration or operational mechanisms.

More importantly: a listener might send an email successfully yet fail before the registry records completion. The next attempt might send the email again. Therefore, reliable flows must account for **potential duplicate processing (at-least-once from the consumer perspective)** instead of assuming each event causes exactly one side effect.

Common mitigation techniques include:

- Attach an `eventId` or appropriate business key pair to identify a specific event occurrence.
- Record processed status under a unique key in the receiving module, within the same transaction that writes internal state changes when applicable.
- Design updates to be idempotent, such as transitioning status to `CONFIRMED` only if not already in that state.
- When integrating with external systems, supply the target API's idempotency key (when supported) or a corresponding duplicate-control mechanism.
- Monitor incomplete publications, failure causes, and bounded retry policies.

**A registry does not replace idempotency design**, nor does it turn a local transaction into a distributed transaction with an external service.

## 5. Supporting Foundation and Tooling Components

Spring Modulith builds on several components in the Spring ecosystem. They serve distinct roles, and not all of them are mandatory for every application.

| Component | Role | When to Pay Attention |
| --- | --- | --- |
| **Spring Boot** | Bootstrapping, application configuration, and bean management | Present in nearly all Spring Modulith applications |
| **Spring Modulith Core** | Models application modules, boundaries, and dependencies; verifies architecture | When designing and validating module structure |
| **Spring Framework Events** | `ApplicationEventPublisher`, `@EventListener`, dispatch mechanism | Internal event publishing and receiving flows |
| **Spring Transaction Management** | `@Transactional`, transaction lifecycle, `@TransactionalEventListener` | When events depend on business commit outcomes |
| **Event Publication Registry** | Tracks publications and listener outcomes using an appropriate backend | When failed publications must be handled and recovered |
| **Spring Data / JDBC / JPA** | Stores business data or provides persistence infrastructure | Depends on storage choice; durable registries require a compatible backend |
| **Spring Modulith Test** | Tests modules along architectural boundaries | When testing individual modules and controlled interactions |
| **Spring Modulith Observability** | Observes inter-module interactions and integrates with suitable metrics tools | When diagnosing and operating cross-module communication |
| **Spring Modulith Documenter** | Generates module structure documentation and diagrams | When explaining or reviewing architecture |
| **Event externalization / broker** | Forwards selected events to Kafka, AMQP, or supported platforms via integrations | When integrating with systems outside the application |

### 5.1. Spring Modulith Core: Detecting and Verifying Dependencies

Spring Modulith can build a module model from the application and detect violations such as one module accessing types inside another module's internal packages. Basic verification example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {

    @Test
    void verifiesArchitecture() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

This check detects **source-code dependencies that violate modeled boundaries**. It does not evaluate complete business correctness or guarantee every event processes successfully. Module annotations such as `@ApplicationModule` and `@NamedInterface` help specify which relationships are valid.

### 5.2. Spring Modulith Test: Testing Modules with Events

`@ApplicationModuleTest` helps initialize a module-scoped test context, focusing verification on the selected module's behavior and interactions. For tasks involving application events, test suites should verify business-meaningful conditions:

- `orders` publishes `OrderConfirmed` after the order state is confirmed according to business rules.
- `notifications` produces the required notification upon receiving a valid event.
- Post-commit listeners create no side effects when the source transaction rolls back.
- Repeated listener executions do not produce unintended results.
- When a registry is present, publication failure and recovery scenarios are tested against a realistic backend.

Architecture tests, module tests, and transactional integration tests solve different problems. An application with a passing `modules.verify()` still needs tests for listener logic, transactions, and failure recovery.

### 5.3. Observability and Architectural Documentation

At development time, module diagrams are helpful for seeing which module depends on which, which APIs are exposed, and whether cycles exist. At runtime, logs, metrics, and traces answer different questions: when an event was published, which listener is slow, which publications are incomplete, and whether errors are recurring.

Good observability should attach `eventId`, event type, publishing module, receiving module, processing timestamp, and completion status. These fields aid incident investigation, while avoiding writing sensitive data to logs. Observability tools and the documenter complement architectural understanding; they do not replace verifying business outcomes.

### 5.4. External Brokers Are Optional Components

**Internal application events** and **messages sent to a broker** are two distinct steps. `ApplicationEventPublisher` supports events within a Spring application. When events must reach other applications, Spring Modulith offers externalization mechanisms integrating with supported messaging technologies depending on dependencies and versions.

```mermaid
flowchart LR
    A[orders] --> E[OrderConfirmed]
    E --> I[Internal listener]
    E --> X[Event externalization - optional]
    X --> B[(Message broker)]
    B --> S[External service]
```

No broker is required for two modules in the same modular monolith to use application events. Conversely, when sending events out to other systems, you must also design message contracts, routing, serialization, retries, and duplicate handling on external consumers. That is a system-integration concern broader than internal event dispatch.

## 6. Choosing the Right Communication Style

Not every interaction between modules should use events. You can use the following questions to select the right communication approach:

| Need | Typically Reasonable Approach | Reason |
| --- | --- | --- |
| Module A needs an immediate answer to decide commit | Call module B's public API, or design appropriate transaction/business coordination | The result must be available before finishing the current flow |
| Module B needs to know an order was confirmed to send a notification | Event and post-commit listener | Adds behavior without creating a direct dependency from `orders` to `notifications` |
| Multiple modules need to update derived data | Single event with independent listeners | Receiving modules own their respective updates |
| A post-commit task can experience transient failures | Event + appropriate registry + recovery mechanism + idempotency | Incomplete work can be tracked and reprocessed |
| Another application needs to receive the notification | Externalization or broker integration | Messages must leave the application process |

A helpful practical rule is **letting the publishing module stay responsible for its own business outcome**, while listening modules handle only the downstream consequences they own. For instance, `orders` is responsible for confirming orders; `notifications` is responsible for sending notifications and may temporarily fail without altering the already-committed confirmation transaction.

## 7. Example Connecting the Components in a Use Case

Consider the requirement: "Customer confirms an order; the system sends a notification and updates sales metrics."

**Step 1 — Define boundaries.** `orders` owns order state; `notifications` owns notifications; `reporting` owns metrics. Prevent receiving modules from directly modifying `orders`' internal repository.

**Step 2 — Expose the event contract.** `orders` defines `OrderConfirmed(orderId, occurredAt)` and exposes it via a named interface, such as `orders::events`.

**Step 3 — Mutate data and publish the event.** `orders` confirms the order inside `@Transactional`, then calls `ApplicationEventPublisher.publishEvent(...)` within the same business flow.

**Step 4 — Process after commit.** Listeners with post-commit semantics receive the event once the confirmation transaction succeeds. `notifications` sends the confirmation; `reporting` updates projections or appropriate statistics.

**Step 5 — Guard against failures.** If sending the notification fails, the receiving module needs a controlled retry mechanism; if using a durable registry, monitor incomplete publications. Processing logic must also be safe if the same event is handled multiple times.

**Step 6 — Verify architecture and behavior.** Use `ApplicationModules.verify()` to catch unauthorized dependencies; use business and integration tests to verify commits, listeners, and failure scenarios.

The components collaborate along a clear chain:

```text
Module + exposed event contract
             ↓
Business service + transaction
             ↓
ApplicationEventPublisher
             ↓
Transactional / application-module listener
             ↓
Post-commit processing in receiving module
             ↓
Registry, recovery, idempotency, observability (as needed)
```

## 8. Common Misconceptions

**"Having application events means modules are completely independent."** Events reduce one kind of dependency, yet listeners still depend on the event contract; modules themselves may still share a database, transactions, or deployment environment. You must continue managing public APIs and business boundaries.

**"Calling `publishEvent()` means the event has finished processing."** Calling publish does not prove post-commit listeners have completed. You must check execution results or publication status through an appropriate mechanism.

**"`@EventListener` and `@ApplicationModuleListener` are the same."** Default synchronous listeners have different semantics from asynchronous post-commit listeners. Confusing them easily leads to triggering external actions before a transaction truly succeeds or misjudging API latency.

**"The registry guarantees duplicate processing never happens."** After a failure, a retry may re-run an action that an external system already completed. You must proactively design for idempotency and monitor recovery.

**"Modules communicating via events require Kafka."** Kafka and brokers serve message delivery across processes/systems. Application events inside Spring Modulith operate entirely within a single Spring Boot application.

**"Every business step should be converted into an async event."** Where immediate consistency is mandatory, retain coordination aligned with transactions and business outcomes. Post-commit events fit tasks where delayed completion is acceptable.

## 9. Self-Check Knowledge Questions

1. Why should `notifications` listen to `OrderConfirmed` instead of directly calling `orders`' internal repository?
2. What difference between default `@EventListener` and `@ApplicationModuleListener` affects email sending when a transaction rolls back?
3. If the same event has two listeners and one fails, why must status be tracked per publication?
4. Does a configured registry eliminate the need for idempotency in listeners? Why or why not?
5. When stock availability must be verified **before** accepting an order, what should be considered before choosing an asynchronous listener?
6. When are internal application events sufficient, and when is externalization to a broker required?

Understanding the roles of modules, event contracts, publishers, listeners, transactions, and the registry helps you design clearer communication between Spring Modulith modules. Testing, architecture verification, and observability components provide the evidence to evaluate whether that design behaves properly in both normal and failure scenarios.
