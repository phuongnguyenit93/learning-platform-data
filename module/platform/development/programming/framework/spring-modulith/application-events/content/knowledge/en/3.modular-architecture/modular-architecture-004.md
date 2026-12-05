# Event-Based Communication in Spring Modulith Architecture

## 1. Why do modules need to communicate via events?

A modular application typically has multiple related business capabilities with distinct responsibilities. For example, in an e-commerce system:

- The **Orders** module manages orders and decides when an order is confirmed.
- The **Fulfillment** module creates packing and shipping requests.
- The **Notifications** module sends notifications to customers.
- The **Reporting** module updates data for reporting.

After Orders confirms an order, the remaining three modules may need to carry out follow-up tasks. An intuitive approach is for Orders to directly call `FulfillmentService`, `NotificationService`, and `ReportService` one by one. Doing so gradually forces Orders to know each receiving module's API, the order in which to invoke them, and how a failure in one module impacts the entire operation.

**Event-based communication** shifts the integration point: Orders simply publishes a business fact that has occurred, such as `OrderConfirmed`. Interested modules register their own listeners and handle work within their own ownership boundaries.

In **SPRING_MODULITH_APPLICATION_EVENTS**, this mechanism is implemented using Spring application events combined with Spring Modulith utilities. The goal is to reduce direct dependencies, protect module boundaries, and support trackable, recoverable event delivery when needed.

~~~mermaid
flowchart TB
    subgraph Direct["Coupled via direct calls"]
      O1["Orders"] --> F1["Fulfillment"]
      O1 --> N1["Notifications"]
      O1 --> R1["Reporting"]
    end
    subgraph Events["Decoupled via events"]
      O2["Orders"] -->|"publish OrderConfirmed"| Bus(("Application event"))
      Bus -->|"subscribe"| F2["Fulfillment"]
      Bus -->|"subscribe"| N2["Notifications"]
      Bus -->|"subscribe"| R2["Reporting"]
    end
~~~

The event bus diagram here is a logical model of in-application publish/subscribe. By default, `ApplicationEventPublisher` operates **within the same Spring process**; it does not automatically create a durable queue or an external message broker.

### Learning objectives

After this lesson, you will be able to:

1. Choose between direct calls and events based on business requirements and transactions.
2. Place event contracts in the right public API area of a Spring Modulith module.
3. Create publishers and listeners, distinguishing synchronous listeners from post-commit listeners.
4. Design idempotency, publication tracking, and error handling for failed events.
5. Test module boundaries and event flows across multiple modules.

## 2. Comparing direct calls and event-based communication

The core difference lies in dependency relationships. With direct calls, the requesting module knows exactly which module must answer. With events, the publisher knows only **what happened**; deciding what action to take belongs to the receiving module.

| Criterion | Direct public API call | Publish/subscribe via events |
| --- | --- | --- |
| Purpose | Request an operation or obtain an immediate result | Announce a business fact to interested parties |
| Inter-module dependency | Caller knows the invoked interface/service | Publisher knows only the event contract; subscribers depend on the public contract |
| Response | Returns a value or throws an exception per call | Typically no synchronous return value from consumers |
| Transaction | Can share a transaction if called synchronously in-app | Depends on listener type; post-commit listeners run in separate transactions |
| Number of recipients | Caller orchestrates each call itself | Multiple independent listeners subscribe to the same event |
| Error handling | Errors propagate directly back to the caller | Requires retry strategy, tracking, and idempotency protection |
| Update latency | Results are usually visible as soon as the call finishes | May be delayed or complete at different times |
| Suitable scenarios | Checking mandatory preconditions, fetching values for current decisions | Sending notifications, starting post-commit workflows, updating read models |

**Events are not the default choice for every interaction.** When Orders must know the result of a credit limit check **before accepting an order**, a synchronous call via the Credit module's public API may be clearer and more appropriate. Once an order is confirmed and a notification needs to be sent, an event is a good choice because notification work can happen independently.

Ask yourself:

- *Do I need an answer immediately to decide the outcome of the current operation?* Prefer a synchronous API.
- *Do I simply want to let other parts know a fact that just occurred?* Consider an event.
- *If the listener fails, must the main transaction be canceled?* If yes, do not blindly offload that responsibility to an `AFTER_COMMIT` listener.
- *Can the work be processed asynchronously and retried?* Post-commit events are usually a good fit.

## 3. Roles in an event flow

An inter-module event communication flow has four components:

| Component | Responsibility | Example |
| --- | --- | --- |
| **Publisher** | Executes business logic inside its module; publishes an event once an outcome is confirmed | `OrderApplicationService` |
| **Event contract** | Describes a business fact as stable data that other modules are permitted to know | `OrderConfirmed` |
| **Spring event infrastructure** | Delivers the event to registered listeners according to configured semantics | `ApplicationEventPublisher` |
| **Subscriber/listener** | Interprets the event and updates state or triggers side effects in its own module | `OrderConfirmedListener` |

The publisher does not need to know how many listeners exist. This makes it possible to add the Reporting module later without modifying the order confirmation flow in Orders, provided the contract still meets its needs.

However, receiving modules **still depend on the event contract**. Thus, events do not eliminate dependencies altogether; they shift the dependency onto a narrow, public, business-meaningful contract.

## 4. Protecting module boundaries when publishing events

In Spring Modulith's default structure, direct subpackages under the application's root package typically correspond to application modules. Types in a module's root package belong to the exposed API by convention; internal subpackages are not arbitrarily accessible from other modules by default.

Simple structure example:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java          <-- public event contract
│   └── internal
│       ├── OrderApplicationService.java
│       ├── Order.java
│       └── OrderRepository.java
├── fulfillment
│   └── internal
│       ├── OrderConfirmedListener.java
│       └── FulfillmentRequestRepository.java
└── notifications
    └── internal
        └── OrderNotificationListener.java
~~~

With this organization:

- Fulfillment can import `com.acme.shop.orders.OrderConfirmed` from Orders' public API.
- Fulfillment should **not** import `com.acme.shop.orders.internal.OrderRepository` or mutate Orders entities.
- Orders does not need to import listeners, entities, or repositories from Fulfillment or Notifications.
- Persistence details and processing rules stay inside the owning module.

Another option is placing event contracts in a subpackage such as `orders.events`. In that case, if other modules should use that subpackage, expose it as a **named interface** using `@NamedInterface` per Spring Modulith configuration. Merely creating a subpackage does not make the types inside part of the public API.

Example `com/acme/shop/orders/events/package-info.java` when using a named interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

This lets you build a clear API without exposing internal entities. Just pick **one** sensible structure for the project: the running example below puts `OrderConfirmed` directly in the module root for clarity.

### How does an event contract differ from an entity?

Avoid using the JPA `Order` entity itself as the event payload:

~~~java
// Not recommended: leaks the persistence model to other modules.
events.publishEvent(order);
~~~

An entity may carry lazy-loaded relationships, setters, and mutable state tied to a transaction. When consumers depend on an entity, an internal change in Orders can break many other modules.

Instead, the contract should contain only the necessary information about the event:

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

A `record` is a fitting choice for an immutable event payload. If consumers need the order amount or customer ID **at confirmation time**, include only the data that is genuinely needed and safe to expose, rather than forcing consumers to reach into internal entities. Avoid putting secrets, unnecessary personal data, or mutable objects into the payload.

## 5. Example: publisher emits an event upon completing business logic

Suppose an application service resides in the Orders module. It confirms the order, saves state, and announces the event:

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

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return; // Avoid re-emitting an event for a repeated no-op call.
        }

        order.confirm(); // Enforce state transition rules in the domain.
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
~~~

The example assumes `Order`, `OrderRepository`, and a `Clock` bean exist. Creating entities, managing transactions, and checking invariants belong to Orders, not to the event bus.

Three key points:

1. **The event is emitted for a business fact:** `OrderConfirmed` is meaningful only when the confirmation succeeds validly.
2. **The publisher does not choose consumers:** there is no source-code dependency from Orders to Fulfillment or Notifications.
3. **`publishEvent(...)` does not mean commit succeeded:** it is called inside the transaction. Synchronous listeners may run immediately, whereas post-commit listeners are triggered only after the transaction commits.

The `order.isConfirmed()` check only handles repeated callbacks in a simple flow. Under concurrent requests, Orders still needs optimistic/pessimistic locking or appropriate unique constraints so two concurrent requests do not both observe an unconfirmed state and emit duplicate events.

## 6. Listeners: each module decides its own reaction

Fulfillment receives the event and creates a fulfillment request:

~~~java
package com.acme.shop.fulfillment.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final FulfillmentService fulfillment;

    OrderConfirmedListener(FulfillmentService fulfillment) {
        this.fulfillment = fulfillment;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        fulfillment.openRequestIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

Notifications can also listen to the same contract:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.scheduleOrderConfirmationIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

`openRequestIfAbsent` and `scheduleOrderConfirmationIfAbsent` are illustrative internal service APIs to be implemented with each module's own transactions and data constraints.

**Fulfillment does not depend on Notifications**: one opens a shipping request, the other schedules a notification. When adding a new subscriber, Orders does not need to know. Each subscriber has its own business rules and error handling.

### Why is idempotency needed?

An event may be redelivered during recovery or retries. If Fulfillment creates a new record every time it hears the same `OrderConfirmed`, one order could spawn multiple fulfillment requests.

The typical solution is designing **idempotent** operations:

- Store processed `eventId` values in a dedicated table or use a business key such as `orderId` if the rule is at most one request of that kind per order.
- Enforce a database unique constraint on the appropriate key, because checking "does not exist yet" in Java is insufficient under concurrency.
- Place recording the processed event marker and updating Fulfillment state within the **same transaction**.
- For external side effects (sending email, calling APIs), use an idempotency key or persist the send request durably before executing.

An Event ID identifies a single event occurrence: when reprocessing **that exact event**, keep the same ID. If emitting a new event with the same `orderId` representing a different business transition, the ID must differ and consumers must distinguish them per domain rules.

## 7. Choosing the right listener mechanism for transactions

Spring Framework and Spring Modulith support several event-handling styles. They differ in callback timing, synchronicity, and transaction behavior.

| Mechanism | Characteristics | Impact |
| --- | --- | --- |
| `@EventListener` | By default, invoked synchronously when the publisher emits the event | Consumer may run before the publisher's transaction commits; listener errors can affect the publisher call |
| `@TransactionalEventListener` | Waits for the `AFTER_COMMIT` phase by default | Reacts only after transaction commit; the annotation itself does not create an async thread or a new write transaction |
| `@Async` + `@TransactionalEventListener` | Callback is scheduled asynchronously when async execution is configured | Publisher does not wait for consumer completion; requires attention to executor and exception handling |
| `@ApplicationModuleListener` | Spring Modulith convenience annotation: post-commit, async listener running in a new transaction | Suitable for cross-module tasks that can complete independently after commit |

`@ApplicationModuleListener` is designed for communication across application modules and combines the behavior of `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. Appropriate async processing support must be configured when using it, and you must remember that the listener's transaction is separate from the publisher's already committed business transaction.

### Post-commit timeline

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders
    participant DB as Orders DB
    participant E as Event infrastructure
    participant F as Fulfillment
    participant N as Notifications
    Client->>O: confirm(orderId)
    O->>DB: Update Order (Orders transaction)
    O->>E: publishEvent(OrderConfirmed)
    O->>DB: COMMIT
    E-->>F: @ApplicationModuleListener
    E-->>N: @ApplicationModuleListener
    F->>F: Create request (separate transaction)
    N->>N: Schedule notification (separate transaction)
~~~

The diagram depicts responsibilities and does not guarantee Fulfillment always runs before Notifications. With asynchronous listeners, actual ordering depends on the executor, system load, and processing duration.

**When Orders rolls back**, post-commit listeners are not triggered for a canceled transaction. **When Orders commits but Fulfillment fails**, Orders' commit is not undone. This is an inherent property that must be accepted and explicitly designed into the business workflow.

A default `@TransactionalEventListener` typically requires the event to be published inside a transaction; if published outside a transaction, the listener is not called unless `fallbackExecution` is enabled and its semantic differences are accepted.

### When not to split with a post-commit listener

If creating an order can only be considered successful when **inventory has been reserved immediately**, stock reservation may need to happen synchronously before commit or via a dedicated reserve/confirm workflow. Moving a mandatory constraint into an asynchronous listener can cause the API to report success before the business invariant is satisfied.

Therefore, event design must begin by asking about **consistency constraints**, not merely wanting fewer service calls.

## 8. Eventual consistency and per-module state

Post-commit event communication typically creates a window during which states across modules **have not yet converged**:

~~~text
12:00:00.000  Orders:        CONFIRMED
12:00:00.010  Fulfillment:   No fulfillment request yet
12:00:00.020  Notifications: No notification yet
12:00:00.500  Fulfillment:   REQUESTED
12:00:01.200  Notifications: SCHEDULED
~~~

This can be completely normal if the business allows asynchronous processing. Each module owning state is the authority on its actual status; never assume that publishing an event means all consumers have already finished processing.

For instance, an order management UI might display "Confirmed, preparing fulfillment" while the fulfillment request has not yet been created. If a UI demands an exact aggregated state, clearly specify the data source, synchronization mechanism, and acceptable latency bounds.

Aspects to consider:

| Situation | Approach |
| --- | --- |
| Listener runs a few seconds late | Display an intermediate state; monitor processing latency against SLAs |
| Event is redelivered | Perform idempotent operations using a business key or event ID |
| Two events for the same aggregate arrive out of order | Use versions, state-machine guards, or query current state per contract |
| Consumer must know the latest current state | Provide a public query API or a read model with explicit synchronization |
| A step must finish before the API returns success | Use a synchronous API or redesign the workflow; do not assume post-commit listeners run immediately |

**Do not treat an event as a "command to update another module's state."** The publisher announces a fact; the consumer receives the information and applies its own rules to decide whether to transition state. That keeps data ownership inside each module.

## 9. Reliability: Event Publication Registry, retries, and observability

Basic Spring application events are scoped to a single process. If the application stops after Orders commits but before Fulfillment finishes processing, a durable mechanism is needed to know which publications remain incomplete.

Spring Modulith's **Event Publication Registry** helps track event delivery to transactional listeners when an appropriate publication persistence mechanism is configured. Depending on the version and setup, publications are recorded in the database, marked completed after successful listener execution, and can be reprocessed when incomplete.

~~~mermaid
flowchart TD
    A["Orders publishes OrderConfirmed"] --> B["Transaction commits"]
    B --> C["Publication awaiting listener"]
    C --> D{"Listener succeeded?"}
    D -->|Yes| E["Mark completed"]
    D -->|Error| F["Publication incomplete"]
    F --> G["Monitor / recover / retry"]
    G --> D
~~~

The registry solves **tracking and recovering publications**, but does not guarantee that every consumer side effect happens only once. For example, Fulfillment may commit its request, and then the process crashes before the registry marks the publication completed. On recovery, the listener may be invoked again. Therefore, pair the registry with idempotency.

Practical items to prepare for production:

1. **Publication storage:** choose a persistence integration (JDBC/JPA or another option supported by your Spring Modulith version) suited to your database and initialize schemas/migrations.
2. **Recovering incomplete publications:** configure resubmission/republication mechanisms and schedules appropriate for your version; do not assume infinite automatic retries by default.
3. **Controlled retries:** distinguish transient errors (timeouts) from unrecoverable business errors; apply backoff/attempt limits if required by your environment.
4. **Idempotency:** protect DB state and side effects by event ID or business key; keep consumer transactions explicit.
5. **Observability:** track pending publication counts, publication age, error counts, commit-to-completion latency, and per-listener success rates.
6. **Diagnostics:** consistently log/trace `eventId`, `orderId`, event type, and listener name without logging sensitive data.

Example of helpful log entries:

~~~text
eventType=OrderConfirmed eventId=... orderId=... listener=Fulfillment status=COMPLETED
eventType=OrderConfirmed eventId=... orderId=... listener=Notifications status=FAILED reason=SMTP_TIMEOUT
~~~

When events must cross process boundaries to microservices or brokers, add an appropriate externalization/outbox/messaging mechanism. Simply using `ApplicationEventPublisher` and `@ApplicationModuleListener` does **not** automatically set up Kafka or RabbitMQ integration.

## 10. Design contracts for long-term multi-module use

A good event contract should be small, clear, and carry stable business meaning.

### Name events after facts that happened

Prefer:

- `OrderConfirmed`: the order has been confirmed.
- `PaymentCaptured`: payment was captured successfully.
- `ShipmentDispatched`: the shipment was handed over to the carrier.

Avoid imperative names like `SendOrderEmailNow` when the intent is to announce order confirmation; imperative events pull decision-making responsibility back onto the publisher.

### Choose the payload

Data categories typically considered include:

- **Identity:** `eventId`, `orderId`, and IDs of related entities.
- **Business snapshot:** finalized values at event emission time, if consumers genuinely need them.
- **Metadata:** `occurredAt` or `aggregateVersion` when ordering or reconciliation is needed.
- **Schema evolution:** conventions for adding, renaming, or changing field semantics once consumers depend on the contract.

Do not put ORM objects, connections, service beans, or internal database schemas into events.

### Evolving schemas

Suppose initially you only had `OrderConfirmed(eventId, orderId, occurredAt)`. Later, Notifications needs the customer's locale. There are three typical options: add a stable snapshot field to the event, call a public query API on a module owning that data, or maintain a read model inside Notifications. Each has trade-offs in coupling, performance, and replaying historical events.

Keep in mind that pending publications may still contain payloads in the older schema. When rolling out breaking changes, define a compatibility strategy or serialization migration matching your storage mechanism.

### Control event chains

A listener can publish a new event when *its own module's work* completes—for example, Fulfillment receives `OrderConfirmed` and produces `FulfillmentRequested`. This enables multi-step workflows, but can easily introduce cycles:

~~~text
OrderConfirmed
    -> FulfillmentRequested
        -> OrderStatusChanged
            -> OrderConfirmed (unintended cycle)
~~~

Explicitly map who owns each state, state-transition conditions, and which events fire only once. Guard terminal states to prevent a redelivered event from reverting business state.

## 11. Testing communication and module boundaries

Valuable tests verify that events accurately express facts, contracts are legally accessible, listeners react properly, and recovery mechanisms produce no duplicate side effects.

### 11.1. Verifying inter-module dependencies

Spring Modulith can analyze the module model and verify dependency rules. Example architecture test:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check is useful for detecting when a module references types outside another module's public API or violates boundary rules supported by Spring Modulith. It does not by itself prove business flows or idempotency are correct.

### 11.2. Testing the publisher

In Orders module tests, verify:

- Successful confirmation updates state and publishes the expected event with ID, aggregate ID, and required data.
- Rejected confirmation does not emit a "confirmed" event.
- Repeated calls do not trigger an extra business state transition.
- If the transaction rolls back, no post-commit consumer result is treated as successful.

You can use `@ApplicationModuleTest` and Spring Modulith's `PublishedEvents` support to inspect emitted events in the test context. Exact assertion styles depend on API versions; check your project's module test setup.

### 11.3. Testing listeners and final state

For Fulfillment, tests should cover:

| Case | Expected outcome |
| --- | --- |
| Valid `OrderConfirmed` received | Creates exactly one fulfillment request and persists Fulfillment state |
| Duplicate delivery of the same event | No second request is created |
| Temporary consumer failure | Publication remains incomplete according to the configured registry |
| Successful reprocessing | Publication completes; state is not duplicated |
| Stale event arrives after newer business change | State rules prevent backward transitions or invalid processing |
| Notifications fails | Orders commit is not undone; Fulfillment still processes independently |

For post-commit and asynchronous listeners, tests should **await the final condition with a finite timeout**, rather than using fixed sleeps or assuming `publishEvent` finishes synchronously. Tests wrapped in rollback-by-default transactions may also prevent `AFTER_COMMIT` listeners from firing as they do in production.

### 11.4. Distinguish the two testing levels

- **Architecture tests:** verify valid dependencies between modules and that event contracts sit in the right API.
- **Integration tests:** verify events are published/received and state or side effects are persisted properly across transactions.

Both are necessary because code can respect dependency rules while having broken business logic; conversely, integration tests can pass even while one module illicitly imports another module's internal repository.

## 12. Hands-on exercise: decouple a direct-call flow

Suppose you start with code like:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    orders.confirm(orderId);
    fulfillment.createRequest(orderId);
    notifications.sendOrderConfirmed(orderId);
}
~~~

This illustrative snippet mixes distinct responsibilities into one use case and assumes both Fulfillment and Notifications outcomes are part of a synchronous confirmation flow. Before refactoring, identify which dependencies are mandatory immediate invariants.

For work allowed to run post-commit, proceed through these steps:

1. Identify the fact in Orders to publish: `OrderConfirmed`; place the contract in the module's public API.
2. Have Orders execute its transaction, update state, and call `publishEvent`.
3. Move Fulfillment and Notifications work into independent `@ApplicationModuleListener` handlers.
4. Protect listeners with unique constraints/idempotency and separate transactions.
5. Configure the publication registry along with monitoring/recovery if reliability across application restarts is required.
6. Add architecture tests and integration tests for listener failures, rollbacks, and duplicate events.
7. Define intermediate states on the API/UI and acceptable processing latency targets.

**Self-check questions:**

- If Fulfillment fails after Orders commits, should the order confirmation API return an error and revert Orders state? Why or why not?
- If a Loyalty module is added to award points for confirmed orders, does Orders code need to change?
- Why might placing an event contract inside `orders.internal` violate module boundaries?
- Why must the Event Publication Registry still be paired with idempotent listeners?
- If deducting inventory is a mandatory precondition for confirmation, should it be moved entirely to a post-commit listener?

## 13. Summary

Event-based communication allows application modules in Spring Modulith to extend behavior around business facts while reducing direct calls and the number of modules a publisher must know about. To achieve this, event contracts must live in a clear public API; publishers announce facts, and consumers own their own state and processing rules.

When choosing post-commit listeners, accept that state across modules converges over time. The Event Publication Registry, publication recovery, controlled retries, idempotency, module testing, and latency observability form the practical foundation for reliable event delivery. Choosing between synchronous and asynchronous handling must still be grounded in the business invariants, fault tolerance, and consistency requirements of each use case.
