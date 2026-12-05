# Internal Events in Spring Modulith

## 1. What Is an Internal Event?

An **internal event** is a message describing a fact or occurrence **within the application's deployment boundary**, allowing components or application modules in the same application to react without directly calling every receiving service. In Spring Modulith, the common practice is publishing events via Spring's `ApplicationEventPublisher` and registering appropriate listeners.

For example, the **Orders** module successfully confirms an order. After this change is persisted, the **Notifications** module wants to schedule an email and the **Reporting** module wants to update reporting data. Orders can publish an `OrderConfirmed`; the other two modules listen to the same event and handle their own responsibilities.

Internal events solve the problem of **reducing coupling between modules in a modular monolith**, aligning with the goals of `SPRING_MODULITH_APPLICATION_EVENTS`: preserving business boundaries, organizing publishers/listeners, handling post-commit execution, and increasing reliability via the publication registry, retries, testing, and observability.

> **Key distinction:** "Internal" describes the event's usage and transport scope. It does not automatically mean "private Java class," "used inside only one module," or "has only one listener." An internal event can belong to the public contract between **multiple modules** in the same process while not yet being published to external systems.

### Lesson Objectives

After this lesson, you will be able to:

- Explain internal events, their scope, and their role in Spring Modulith architecture.
- Distinguish internal events, commands, state, domain events, and integration events.
- Organize event contracts, publishers, and consumers respecting module boundaries.
- Understand the differences among synchronous listeners, post-commit listeners, and asynchronous listeners.
- Design error handling, publication registry usage, retries, and idempotency appropriately.
- Identify when an internal event is insufficient for an inter-process integration requirement.
- Write tests that verify events, transactions, and state in receiving modules.

## 2. Two Levels of "Internal" in Modular Architecture

The term **internal event** can appear at two levels:

| Scope | Example | Contract to protect |
| --- | --- | --- |
| **Within one module** | Orders emits `OrderPricingCalculated` solely for another component of Orders to observe | Can remain an implementation detail of Orders; external modules do not need to know it |
| **Between modules within one application** | Orders emits `OrderConfirmed` for Notifications and Reporting to process | The event should live in Orders' published API; consumers depend on its name, semantics, and payload |
| **Outside the application** | The system exports `OrderConfirmed` to another service via a broker | At this point it is integration communication; requires cross-network contracts, versioning, and cross-system reliability |

The crucial insight is that a **module boundary** and a **deployment boundary** are not the same thing. In a modular monolith, the Orders, Notifications, and Reporting modules separate responsibilities and dependencies at the architectural level, yet run together inside a single JVM process. Spring's `ApplicationEventPublisher` can dispatch events within that process's Spring application context.

An event used between modules is still an **application-internal event**, even though it needs a public contract at the module boundary. This "publicness" is public to **other modules in the application**, not public to external services.

~~~mermaid
flowchart LR
    subgraph App["One Spring Modulith Application / JVM"]
        subgraph Orders["Orders Module"]
            A["Confirm order"] --> B["publish OrderConfirmed"]
        end
        B --> E(("Spring application events"))
        E --> C["Notifications Module"]
        E --> D["Reporting Module"]
    end
    X["Systems outside JVM"]:::external
    E -.-|"Not automatically delivered to"| X
    classDef external fill:#f3f3f3,stroke:#888,color:#333
~~~

The event bus diagram is logical only. It does not imply that `ApplicationEventPublisher` provides a message broker, disk queue, or network connection.

## 3. What Does an Internal Event Convey?

A well-designed event records **a fact that has happened**, not merely a request to perform work.

| Concept | Example | Meaning |
| --- | --- | --- |
| Command | `ConfirmOrder` | Request to confirm an order; can be rejected |
| State | `Order.status = CONFIRMED` | Current state owned by Orders |
| Internal event | `OrderConfirmed` | Orders announces a successful order confirmation |
| Consumer action | `scheduleConfirmationEmail` | Notifications decides what to do upon receiving the event |
| Integration event | Outbound `OrderConfirmed` message sent to an external system | Transport contract across application boundaries, potentially based on the same business fact |

In practice, `OrderConfirmed` can be a **domain event** (because it describes a business fact) while simultaneously being delivered as a **Spring application event** (because that is the transport mechanism). These are two orthogonal classifications: **business meaning** and **message delivery mechanism**.

An internal event can also be a non-pure-domain application event, such as signaling completion of an internal processing step. However, if the event communicates across modules, favor stable names and semantics rather than coupling to ORM, service methods, or transaction implementation details.

### Event Names Must Be Precise Enough

Prefer names expressing an outcome:

- `OrderConfirmed` — the order was successfully confirmed by Orders.
- `InvoiceIssued` — the invoice was successfully issued.
- `InventoryReserved` — inventory was successfully reserved.
- `PaymentCaptured` — the payment gateway confirmed funds were captured.

Avoid vague names like `DataChanged`, `OrderProcessed`, `SaveEntityEvent`, or command names like `SendEmailNow` when the real intent is publishing a business occurrence.

Choose names reflecting the exact moment that occurred. `PaymentAuthorized` differs from `PaymentCaptured`, and neither automatically equates to `PaymentSettled`. If an HTTP call to a payment provider times out, you cannot claim `PaymentFailed` solely from receiving no response.

## 4. Why Internal Event Communication Reduces Coupling

Suppose after confirming an order, Orders directly invokes:

~~~java
fulfillment.prepare(orderId);
notifications.scheduleConfirmation(orderId);
reporting.recordConfirmedOrder(orderId);
~~~

With this approach, Orders must know at least three service APIs and decide their invocation order. To add a Loyalty consumer, the publisher's code must be edited. If one call fails, you must explicitly determine how that failure affects the main transaction.

With an internal event, Orders simply emits:

~~~java
events.publishEvent(new OrderConfirmed(eventId, orderId, occurredAt));
~~~

Receiving modules register listeners. Orders neither knows nor imports repositories, services, or beans from Notifications or Reporting.

~~~mermaid
flowchart LR
    O["Orders"] -->|"OrderConfirmed"| E(("Internal event"))
    E --> N["Notifications"]
    E --> R["Reporting"]
    E --> L["Loyalty"]
~~~

**Reducing coupling does not mean zero coupling.** Every consumer of `OrderConfirmed` still depends on Orders' public event contract. When adding fields, renaming, changing emission conditions, or shifting semantics, the publisher must treat those as API changes.

Nor is there a guarantee that an internal event is always better than a method call. If Orders needs inventory check results **before deciding whether to confirm an order**, a synchronous call to Inventory's public API may fit better. Internal events excel for independent reactions that the business allows to execute after the primary fact has committed.

## 5. Package Design and Event Contract Ownership

Consider an application with root package `com.acme.shop`:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java             # public contract
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── OrderApplicationService.java
├── notifications
│   └── internal
│       ├── OrderConfirmedListener.java
│       └── NotificationService.java
└── reporting
    └── internal
        └── OrderProjectionService.java
~~~

With Spring Modulith's default module detection, direct subpackages under the root package represent application modules. Types in a module's root package serve as its public API by convention; the `internal` package holds implementation details.

In the example above, Notifications importing `com.acme.shop.orders.OrderConfirmed` is valid per design boundaries, whereas importing `com.acme.shop.orders.internal.OrderRepository` is invalid. Notifications can maintain its own state, but it does not own Orders' entities or repositories.

### When You Want an `orders.events` Package

If you place events in a subpackage `com.acme.shop.orders.events`, check how API exposure is configured. You can mark that package with Spring Modulith's `@NamedInterface`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

It then becomes a named interface usable by other modules under configured dependency rules. Do not assume every subpackage is automatically public.

**Contract ownership** must be clear: Orders defines its event and guarantees its emission conditions; Notifications receives the event and acts strictly within Notifications' own ownership scope.

## 6. Creating Immutable Internal Events

A Java event can use a `record` to carry value data:

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

Here:

- `eventId` identifies **a single event occurrence**. When the system retries delivering the same publication, this ID must remain unchanged.
- `orderId` identifies the source aggregate. One order may emit multiple event types over its lifecycle.
- `occurredAt` is when the event occurred according to the publisher; it does not equate to when a listener receives it and does not guarantee cross-thread ordering.

Events should not contain JPA entities, `EntityManager`, service beans, or mutable objects that could be altered while consumers use them. In particular, passing entities with lazy associations can cause errors when listeners run outside the transaction or leak internal publisher data.

The payload should suffice for consumers to fulfill their responsibilities without breaking module boundaries. If Notifications needs the email language or details as of confirmation time, consider publishing a minimal snapshot aligned with data policies. If a consumer needs the *latest state*, define a public query API or appropriate synchronization mechanism; historical events are not live mirrors of an entity.

### An Event Is a Contract, Not a Shared Mutable Object

Do not add setters allowing listener A to modify an event and listener B to see mutated data. Every listener receives the exact same fact and manages its own state independently. Fields of type `UUID`, `Instant`, and immutable value objects help preserve this contract.

## 7. Publisher: Emitting Events When a Business Fact Occurs

Example of the Orders module confirming an order:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = repository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return; // Repeated command does not create a new confirmation.
        }

        order.confirm(); // Domain validates state transition eligibility.
        repository.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
~~~

This snippet assumes `Order`, `OrderRepository`, and a `Clock` bean are defined. It demonstrates business ordering, not a complete application.

Three mandatory design points:

1. **The state transition must be valid:** `Order.confirm()` enforces preconditions and never publishes `OrderConfirmed` when confirmation is rejected.
2. **The publisher does not control consumers:** Orders does not import or invoke `NotificationService` or `ReportingService`.
3. **Do not ignore concurrency:** checking `isConfirmed()` is insufficient to prevent two concurrent requests from both emitting events. Optimistic locking (`@Version`), synchronization, or database constraints may be needed per business rules.

### Is the Event Published Before or After Commit?

In the example, `publishEvent(...)` is called **inside the `confirm` transaction**. Invoking the publisher does not itself prove the database committed. It hands the event to Spring's dispatch mechanism; listener behavior depends on annotations and how the event multicaster is configured.

If the transaction rolls back after `publishEvent(...)`, the `OrderConfirmed` fact was never durably confirmed. Consumers that must rely on committed state should use an appropriate transactional listener rather than triggering side effects before commit.

## 8. Internal Listeners: Synchronous vs. Post-Commit

Spring supports multiple ways to register listeners. Their differences directly affect transactions, errors, and consistency.

| Listener approach | Typical timing | Transactions and errors |
| --- | --- | --- |
| `@EventListener` | Synchronous by default upon publish unless the multicaster is configured with another executor | Can run in the publisher's transaction; exceptions can propagate back to the caller |
| `@TransactionalEventListener` | Defaults to the `AFTER_COMMIT` phase of the active transaction | Triggers only after commit; the annotation itself does not make it async or open a new write transaction |
| `@Async` with transactional listener | Schedules callback on an async executor when async support is enabled | Errors no longer propagate synchronously to the source transaction; requires monitoring and handling |
| Spring Modulith's `@ApplicationModuleListener` | Shorthand for a post-commit, async listener with its own transaction | Fits inter-module side effects independent of the publisher's commit |

`@ApplicationModuleListener` combines the semantics of `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. Prepare proper async execution configuration and understand listener transaction boundaries, especially under high load.

By default, a `@TransactionalEventListener` is not invoked if no active transaction exists at publish time; `fallbackExecution` is a separate configuration option when you want to handle non-transactional callers too.

### Example Notifications Consumer

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {

    private final NotificationService notifications;

    public OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.scheduleConfirmationIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

`scheduleConfirmationIfAbsent` is an illustrative business method implemented by Notifications. It should persist the send request in the receiving module's transaction, check for duplicates, and be backed by an appropriate database constraint.

**Assign responsibilities properly:** this listener may schedule a notification, but it must never confirm the order on Orders' behalf. Even if sending email fails, Orders can remain completed as `CONFIRMED`. The two states belong to two different modules.

## 9. Event Flow and Transaction Boundaries

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders
    participant DB as Database
    participant E as ApplicationEventPublisher
    participant N as Notifications
    participant R as Reporting
    Client->>O: confirm(orderId)
    O->>DB: Order -> CONFIRMED (in Orders TX)
    O->>E: publish OrderConfirmed
    O->>DB: COMMIT
    E-->>N: Listener AFTER_COMMIT
    E-->>R: Listener AFTER_COMMIT
    N->>N: schedule email (separate transaction)
    R->>R: update projection (separate transaction)
~~~

This diagram illustrates the model when listeners are configured to run **after commit**, such as with `@ApplicationModuleListener`. It does not depict default behavior of all `@EventListener` methods.

Scenarios to distinguish:

- **Orders rolls back:** `Order.status` does not become `CONFIRMED` in the DB; `AFTER_COMMIT` listeners do not process a rolled-back confirmation.
- **Orders commits, both consumers succeed:** state across Orders, Notifications, and Reporting eventually converges per each module's rules.
- **Orders commits, Notifications fails:** Orders' state does not automatically roll back. Reporting can still succeed, while Notifications needs a recovery mechanism.
- **Duplicate event:** the same `OrderConfirmed` may be redelivered; Notifications must be idempotent.
- **Delayed listener:** between commit and listener execution, Orders is confirmed while Notifications has not yet created the send request. This can be a valid eventual consistency state.

Consequently, an admin UI may need to show "Order confirmed; notification pending" and expose event delivery errors. Never assume all modules have updated the moment `publishEvent` returns.

## 10. Internal Event Reliability: The Publication Registry

Spring's `ApplicationEventPublisher` operates within the Spring application context. In a basic setup, event publishing does not automatically create a durable message queue. If the JVM stops after commit but before listeners complete, there is a risk of missed side effects without a mechanism to record and recover publications.

Spring Modulith provides the **Event Publication Registry** to track event publications to **transactional event listeners** once the application configures an appropriate publication storage backend.

Conceptually, the registry supports:

1. Recording publications that need processing by listeners.
2. Tracking which listeners completed and which publications remain incomplete.
3. Marking a publication completed when processing meets the corresponding criteria.
4. Supporting reprocessing of incomplete publications depending on configuration and library version.

~~~mermaid
flowchart TD
    A["Orders emits OrderConfirmed"] --> B["Publication is tracked"]
    B --> C["Orders transaction commits"]
    C --> D{"Listener succeeded?"}
    D -->|Yes| E["Mark publication completed"]
    D -->|No| F["Publication incomplete"]
    F --> G["Monitor and recover / republish"]
    G --> D
~~~

When durability is required, implement publication storage matching your database and Spring Modulith configuration; JDBC/JPA support or alternatives depend on the version. Prepare schemas/migrations and operate recovery for incomplete publications.

**The registry does not turn an internal event into an integration event**, nor does it guarantee **exactly-once** delivery. Recovering a publication can cause a listener to receive an event again after already committing its own data; therefore, **idempotency is always a critical consumer design responsibility**.

### Retries and Failures Do Not Mean Emitting a New Business Event

If Notifications fails to send an email, do not emit `OrderConfirmedRetry` from Orders. Reprocess the existing `OrderConfirmed` publication or retry the send task inside Notifications per defined policy. When redelivering the same event, preserve `eventId` so duplicates can be recognized.

An exception caused by invalid data should not be retried infinitely like a network timeout. Classify failure causes and establish backoff/retry caps, logging, and manual or automated remediation workflows.

## 11. Idempotency and Late-Arriving Events

Suppose the application stops after Notifications committed its email job record but before the publication was marked completed. Upon recovery, Notifications may reprocess `OrderConfirmed`.

A consumer must not implement logic like:

~~~java
public void on(OrderConfirmed event) {
    notifications.insertNewEmailJob(event.orderId());
}
~~~

if that action creates a brand-new job every time. Instead, scheduling must be idempotent by `eventId` or a valid **business key**. For example, if each Order has at most one order confirmation email:

~~~text
notification_job
-------------------------------------
id | order_id | event_id | status
-------------------------------------
1  | A        | E1       | PENDING

UNIQUE(order_id, notification_type)
~~~

A "create if not exists" check in Java must be backed by a database unique constraint or suitable concurrency control. If using a `processed_events` table, recording the event marker and updating state must occur inside the **same consumer transaction** to avoid marking success when work did not actually commit.

For external side effects outside the database like emails or carrier APIs, a DB transaction cannot roll back an email already sent. Use provider idempotency keys, durable jobs/outboxes, or business rules to tolerate and detect duplicate sends.

### A Late Event Is Still a Historical Fact

Example:

~~~text
T1: OrderConfirmed(orderId = A)
T2: OrderCancelled(orderId = A)
T3: Notifications receives redelivery of OrderConfirmed from T1
~~~

At T3, "the order was once confirmed" remains historically true, yet it does not mean the order **is currently** confirmed. If policy forbids sending confirmation notifications after cancellation, Notifications must check rules via known state, versions, or an appropriate public query API.

`occurredAt` is useful for tracing but does not guarantee global ordering. If a consumer builds projections requiring per-aggregate ordering, consider `aggregateVersion`, state transition guards, or resynchronization mechanisms.

## 12. How Do Internal Events Differ from Integration Events?

Even though both can describe the same fact, their **destinations, contracts, and operations** differ.

| Criterion | Internal event | Integration event |
| --- | --- | --- |
| **Scope** | Components/modules in the same application | Consumers outside the application, typically in other processes |
| **Typical transport** | Spring event infrastructure inside the JVM | Broker, queue, HTTP/webhook, or integration infrastructure |
| **Payload** | Java object per internal event contract | Needs cross-system serialization and compatible schemas |
| **API** | Module's public API if shared by multiple modules | Versioned integration contract published for external consumers |
| **Transactions** | Can tie publisher transaction and post-commit listeners | No shared cross-system database transaction by default |
| **Durability / retries** | Depends on listeners and publication registry setup | Depends on broker, outbox, consumer offset/ack, and recovery |
| **Security** | Shared within application scope and module boundaries | Must address authentication, authorization, secrets, network exposure |
| **Evolution** | Modules can deploy together in one application build | External systems have independent lifecycles; longer compatibility windows |

**Example:** Orders emits an internal `OrderConfirmed`. Notifications in the same application listens to schedule an email. An external CRM system also needs to know the order was confirmed; that requires emitting an integration message via a broker/API with an appropriate contract. `ApplicationEventPublisher.publishEvent(...)` by itself sends nothing to the CRM.

Spring Modulith provides **event externalization** mechanisms when broker integration is needed; that is an explicit architectural and configuration choice, not a default property of every internal event. You can map an internal domain event to a dedicated integration event to control schema, sensitive fields, stability, and public semantics.

### Not Every Internal Event Should Be Externalized

An event like `OrderPriceCacheInvalidated` may be helpful for an internal cache while holding zero meaning for a CRM. Conversely, `OrderConfirmed` may be valuable to external partners; evaluate allowable fields, versioning contracts, security requirements, and delivery durability.

Do not use an internal payload rich with ORM details as a public contract over a broker. Separate the transport layer when integration lifecycles and schema ownership demand it.

## 13. When Should You Choose an Internal Event?

You can use the following decision table in module design:

| Scenario | Suggestion | Why |
| --- | --- | --- |
| Orders must check credit limit before confirming | Synchronous public API call to the limit-owning module | The result is a mandatory precondition of the current transaction |
| Orders confirmed; Notifications needs to send email | Post-commit internal event | Independent task; can tolerate delay or retries |
| Reporting needs to update projection on confirmation | Post-commit internal event | Reduces coupling and accepts eventual consistency |
| An internal component wants to record non-critical metrics | Internal listener or suitable instrumentation | Avoids changing business APIs across modules |
| An external CRM service needs to know orders are confirmed | Integration event / externalization | Must cross a deployment boundary |
| Task must execute strictly once in an external system | Idempotency/protocol design and reconciliation | A single event bus does not guarantee exactly-once side effects |
| Multiple steps must all succeed before returning | Synchronous coordination or explicit workflow/compensation | Async events do not provide immediate invariants on their own |

Practical rule: determine the use case's **consistency constraints** first. Only then choose between events and synchronous APIs. If a step must complete before confirming the primary transaction, merely adding a post-commit listener can cause the system to report success too early.

## 14. Testing Internal Events in Spring Modulith

A good test suite should prove:

1. The publisher emits the event only when the business fact truly occurred.
2. The event contract resides in a valid module API.
3. Listeners receive the event and update state owned by their module.
4. Rollbacks, duplicates, exceptions, and retries do not corrupt business state.
5. Post-commit processing completes within an acceptable timeframe.

### 14.1. Verifying Module Boundaries

Spring Modulith allows verifying dependencies across modules:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void noIllegalDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check detects dependency and boundary violations analyzable by `ApplicationModules`, though it does not prove event-handling behavior is correct.

### 14.2. Testing the Publisher

In Orders module tests, verify:

- Successful `confirm(orderId)` updates state and publishes `OrderConfirmed` with the right `orderId`.
- Rejected `confirm(orderId)` does not emit a "confirmed" event.
- Repeated calls do not emit a new business event without a state transition.
- A rolled-back transaction does not cause `AFTER_COMMIT` listeners to act as if committed.

Use `@ApplicationModuleTest` and Spring Modulith's published-event verification utilities per your version's API. When testing after-commit behavior, ensure the test transaction actually commits; tests that open a transaction and roll back at the end by default can prevent post-commit callbacks from running.

### 14.3. Testing Listeners and Operations

| Case | What to verify |
| --- | --- |
| First `OrderConfirmed` | Notifications creates exactly one send job with valid status |
| Receiving same `eventId` again | Does not duplicate the job |
| Notifications transient failure | Incomplete publication trace exists when registry is configured |
| Publication reprocessed | Job is not duplicated and publication completes in tracking storage |
| Orders cancelled before old event processed | Listener does not produce side effects violating Notifications policy |
| Reporting fails while Notifications succeeds | Reporting's failure does not roll back Orders' committed transaction |

For async listeners, **wait on a completion condition with a bounded timeout** instead of using fixed `Thread.sleep(...)`. To simulate process restarts, write integration tests backed by the actual registry storage; unit tests alone cannot prove durability across abrupt JVM termination.

### 14.4. Internal Observability

Record details such as `eventId`, `eventType`, `aggregateId`, `listener`, `publicationStatus`, and latency from commit to processing. Monitor incomplete publication counts, their age, errors per listener, and processing throughput to catch issues early.

Do not log full payloads containing personal data or business secrets. With retries, logs should correlate attempts via the same event ID and correlation ID, aiding investigation without inventing new business "Retry" events.

## 15. Practice Exercise: From Direct Coupling to Internal Events

Suppose Orders initially calls Notifications after confirmation:

~~~java
@Transactional
public void confirmOrder(UUID id) {
    orders.confirm(id);
    notifications.sendConfirmation(id);
}
~~~

Refactor notification handling so it runs post-commit:

1. Define a public event `OrderConfirmed(eventId, orderId, occurredAt)` in Orders.
2. Have the Orders application service update state and then call `ApplicationEventPublisher.publishEvent(...)`.
3. Have Notifications register an `@ApplicationModuleListener` and create an email job keyed by `eventId`/business key.
4. Add a unique constraint so delivering the same event twice does not create two jobs.
5. If reliability across restarts is required, configure the publication registry and incomplete-publication replay mechanism.
6. Write tests for success, rollback, listener failure, and duplicate delivery.
7. Observe latency and decide how the UI presents intermediate states.

**Try answering these questions:**

- Why is `OrderConfirmed` an internal event even though Notifications belongs to another module?
- Why is `ApplicationEventPublisher` alone insufficient to send messages to Kafka or an external CRM system?
- If Orders rolls back, will post-commit listeners run?
- When a listener commits the email job but crashes before the registry marks completion, what happens on redelivery?
- If business rules mandate inventory must be reserved *before* Orders confirms, should you rely solely on an async internal event?

## 16. Summary

An **internal event** is an application-scoped communication mechanism enabling modules to publish business facts without knowing specific consumers. In Spring Modulith, an event can be shared across multiple modules in the same JVM and still remain an internal event; therefore, its contract must reside in the proper module API and be guarded in name, semantics, and payload.

When implementing, distinguish **publishing inside a transaction** from **processing after commit**, and embrace eventual consistency across modules. `@ApplicationModuleListener` supports post-commit, asynchronous, separate-transaction listeners. The Event Publication Registry and retries aid publication recovery when backed by suitable storage, yet consumers must still remain idempotent and surface observable failures.

When events must cross into another process or external system, design a dedicated **integration event** or externalization mechanism. Keeping this boundary explicit allows a Spring Modulith architecture to reduce internal coupling while avoiding confusion around durability, transactions, and delivery guarantees.
