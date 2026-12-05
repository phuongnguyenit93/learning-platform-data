# Domain Events in Spring Modulith

## 1. What Is a Domain Event?

In **Domain-Driven Design (DDD)**, a **domain event** represents information about a business-meaningful fact that **has already occurred**. An event records the result of an action or state transition within the domain, such as:

- `OrderPlaced` — the order has been accepted.
- `PaymentAuthorized` — the payment has been authorized.
- `StockReserved` — the required quantity of stock has been reserved.
- `InvoiceIssued` — the invoice has been issued.
- `MembershipExpired` — the membership has expired.

Unlike a command `PlaceOrder` asking *to place an order*, the event `OrderPlaced` announces *that the order has been placed*. A well-designed event expresses a business fact in an immutable form with enough context for interested parties to react without directly accessing the publishing module's internal structures.

In **Spring Modulith**, domain events also serve as communication contracts between **application modules**. The publishing module announces what happened; consuming modules register listeners and execute tasks within their own responsibilities. This style of communication reduces dependencies on internal services and repositories while allowing the application to run as a **modular monolith** in a single JVM.

The scope of the `SPRING_MODULITH_APPLICATION_EVENTS` module is to use application events to protect business boundaries and practice publishers, listeners, post-commit transactions, the Event Publication Registry, retries, testing, and observability for reliable event delivery. To apply those techniques effectively, you must first understand the **business semantics of an event** and the **contract it represents**.

> A domain event describes *what happened in the business*, not *which statements the receiver must execute*. The publisher and receiver may run in the same Spring Boot application while owning separate responsibilities.

## 2. When Does a Change Deserve to Be a Domain Event?

Not every method call, field edit, or database update warrants publishing a domain event. A domain event is valuable when the fact:

1. Has **business meaning** understood alike by product stakeholders and developers.
2. Produces **consequences** elsewhere in the domain or triggers a business policy.
3. Occurs at a **well-defined state milestone** where success criteria can be clearly stated.
4. Has a clear enough name, payload, and timestamp to persist, test, and trace.

Examples for an online store:

| Observed Change | Should It Emit a Domain Event? | Rationale |
| --- | --- | --- |
| Order transitions from `DRAFT` to `PLACED` | Usually yes | It is a business milestone; inventory/notifications need to know |
| User opens the order details page | Usually no | That is a query operation, not a domain-changing fact |
| Repository calls `save()` | Not by itself | That is a technical operation and may be invoked multiple times |
| Payment is authorized | Yes | Downstream fulfillment/invoicing steps may depend on it |
| `updatedAt` field changes | Not by itself | Technical timestamp alone does not state what business event occurred |
| Stock is successfully reserved | Yes | Enables advancing to the order confirmation step |

A helpful design question is: **"What would the business team call what just happened?"** If the only answer is "called service X" or "updated table Y", you may be modeling a technical event rather than a domain event.

### 2.1. Name in the Past Tense

Use names reflecting outcomes: `OrderPlaced`, `DeliveryScheduled`, `StockReservationRejected`. Avoid turning events into commands:

```text
PlaceOrder              <-- command: please create an order
SendConfirmationEmail   <-- command: please send an email
OrderPlaced             <-- domain event: the order has been placed
OrderConfirmed          <-- domain event: the order has been confirmed
```

The chosen name must accurately match the **state actually achieved**. If `OrderPlaced` only means "request received while still awaiting stock", do not send the user a message saying "order confirmed successfully" based solely on this event.

### 2.2. State Emission Conditions Clearly

An event has solid semantics when you can define:

- **Preconditions:** what state or data must be valid before the change?
- **Fact that occurred:** what changed and which module is responsible?
- **Timing:** inside which transaction is it published; do receivers run before or after commit?
- **Identity key:** how do you distinguish two occurrences of the same event type?
- **Expected consequences:** who may be interested and what are they permitted to do with this event?

For instance, `OrderPlaced` can be emitted once when a new order is recorded in `PENDING_STOCK` state. Attempting to save the same order a second time is not a new `OrderPlaced` occurrence if the operation did not actually establish a new milestone.

## 3. How Do Domain Events Differ from Commands, Application Events, and Integration Events?

These concepts are easily confused because all of them may be passed via an "event" or messaging mechanism.

| Concept | Meaning | Who Decides Processing? | Example |
| --- | --- | --- | --- |
| **Command** | Requests a behavior; can fail | The designated receiver | `PlaceOrder`, `ReserveStock` |
| **Domain event** | A business fact that just happened | Interested consumers react independently | `OrderPlaced`, `StockReserved` |
| **Spring application event** | Mechanism for publishing/receiving events inside `ApplicationContext` | Registered Spring listeners | `publisher.publishEvent(new OrderPlaced(...))` |
| **Integration event** | Event contract intended for other systems/services | Consumers outside the application boundary | `OrderPlacedV1` sent to a broker |
| **Technical event** | Infrastructure change or technical state | Monitoring/technical handlers | `CacheEntryEvicted`, `JobTimedOut` |

**A domain event is a business-modeling concept; a Spring application event is a transport mechanism.** You can use `ApplicationEventPublisher` to pass a domain event between application modules. Calling `publishEvent()` does not automatically turn a technical notification into a meaningful domain event.

**Integration events** generally require a stable cross-process contract, versioning, and dedicated delivery policies. You can derive an integration event from a domain event, without having to expose your internal structure verbatim or send domain events directly over Kafka/RabbitMQ. Spring's `ApplicationEventPublisher` is not a message broker by default.

**Domain events do not equal event sourcing.** Event sourcing persists a stream of events as the source of truth to reconstruct state. A Spring Modulith application can store current state in a relational database while still publishing domain events for other modules to react; event sourcing is not required.

## 4. Where Do Domain Events Live in Module Architecture?

Suppose an e-commerce application is organized by capability:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderCommands.java          # Public contract
│   ├── PlaceOrder.java             # Public command/request
│   ├── OrderPlaced.java            # Public domain event
│   └── internal
│       ├── OrderingService.java
│       └── OrderRepository.java
├── inventory
│   ├── StockReserved.java          # Event owned by inventory
│   └── internal
│       ├── StockReservationListener.java
│       └── ReservationRepository.java
├── notification
│   └── internal
│       └── OrderPlacedListener.java
└── analytics
    └── internal
        └── OrderAnalyticsListener.java
```

`ordering` is the module owning the **order placed** concept, so it defines and publishes `OrderPlaced`. `inventory`, `notification`, and `analytics` only import the event type from the **public API** of `ordering`; they do not import `ordering.internal.OrderRepository`.

```mermaid
flowchart LR
    O[ordering] -->|publish OrderPlaced| E{{OrderPlaced}}
    E -->|listener| I[inventory]
    E -->|listener| N[notification]
    E -->|listener| A[analytics]
```

The diagram depicts the runtime event flow. Actual **source-code dependencies** point from consumer modules to the public `OrderPlaced` type in `ordering`; `ordering` does not import consumer listeners. This contrast between data flow and Java type dependency direction prevents unnecessary reverse coupling.

In the default layout, direct subpackages of the Spring Boot application's base package are typically recognized as application modules. Public types of a module normally live in its root package, while implementation details live in the `internal` subpackage. When you need to expose a subpackage such as `ordering.events`, you can declare a **named interface** with `@NamedInterface`; never assume every nested package is part of the public API.

## 5. Designing a Domain Event with a Clear Contract

### 5.1. Prefer Immutable Values

In modern Java, a `record` is a concise way to represent payloads without mutable state:

```java
// ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID productId,
        int quantity,
        Instant occurredAt) {
}
```

`eventId` identifies **a specific occurrence** of the event. `orderId` is the **business key** grouping events related to the same order. `occurredAt` records when the event was created; distinguish this timestamp from when the transaction commits or when a listener begins processing.

A `record` provides immutability at the field-reference level, **not automatic deep immutability** if it holds mutable lists or objects. When an event carries a collection, copy it into an immutable structure before publishing—for example, using `List.copyOf(items)` in the compact constructor to prevent external callers from mutating the list after publication.

### 5.2. Carry Enough Data, Avoid Stuffing Entire Entities

The payload must supply the facts consumers need to act, without containing JPA entities, Hibernate proxies, or internal object graphs. Those types introduce persistence coupling and break easily when listeners execute after the originating transaction.

For instance, for `inventory` to reserve stock, `productId` and `quantity` may be required; `analytics` may need only `orderId` and timestamp. Do not add sensitive fields just because one consumer happens to want them: personal data, payment credentials, and access tokens should not spread beyond legitimate business need.

There are two data retrieval strategies:

| Strategy | Advantages | Considerations |
| --- | --- | --- |
| Event carries essential values | Consumers process immediately with fewer callbacks to the publisher | Larger payload; requires data protection and versioning |
| Event carries ID and consumers call a public API | Small payload; can fetch latest state | Increases coupling/latency; data read later may differ from event time |

If consumers must compute using a **snapshot at the moment the event occurred**, carrying only an ID and reading current state afterward may be insufficient. Decide explicitly what point in time the event represents.

### 5.3. Publish Only When a Business Transition Actually Occurs

For example, `OrderPlaced` is created only when a new order placement command satisfies all rules and persists successfully. Never emit an order-placed event merely during validation, viewing a cart, or calling `save()` on an unchanged order.

If a `PlaceOrder` command is retried by a client, the application must guard against creating duplicate orders and emitting unintended new events using a business idempotency key such as `checkoutRequestId`.

## 6. Practice: From Command to Domain Event in Spring

Suppose the `ordering` API receives an order placement request, creates an order in `PENDING_STOCK` status, and publishes `OrderPlaced`. Inventory may process later, so **order placement accepted** does not mean **stock has been reserved**.

### 6.1. Command Contract and Module API

```java
// ordering/PlaceOrder.java
package com.example.shop.ordering;

import java.util.UUID;

public record PlaceOrder(
        UUID customerId,
        UUID productId,
        int quantity) {
}
```

```java
// ordering/OrderCommands.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderCommands {
    UUID place(PlaceOrder request);
}
```

### 6.2. Publisher Creating a Domain Event Inside a Transaction

```java
// ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderCommands;
import com.example.shop.ordering.OrderPlaced;
import com.example.shop.ordering.PlaceOrder;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService implements OrderCommands {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderingService(OrderRepository orders,
                    ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder request) {
        if (request.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        UUID orderId = UUID.randomUUID();
        orders.insertPending(
                orderId, request.customerId(),
                request.productId(), request.quantity());

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                request.customerId(),
                request.productId(),
                request.quantity(),
                Instant.now());

        publisher.publishEvent(event);
        return orderId;
    }
}
```

`OrderRepository` and `insertPending(...)` are **internal persistence contracts whose implementation is omitted** in this example. Running this in production requires implementing the repository, database schema, validation, duplicate-request handling, and appropriate Spring dependencies.

Key points to observe:

1. The `ordering` service itself decides **when** an order is genuinely created.
2. The event is a business data object with no references to repositories or Spring beans.
3. `publishEvent()` is invoked **inside the transaction** that saves the order.
4. `place()` returning does not assert that asynchronous listeners have finished.
5. If the order-creation transaction rolls back, `AFTER_COMMIT` listeners will not run.

**Timing note:** When `publishEvent()` executes, the transaction has **not necessarily committed yet**. "Fact that occurred" in domain terminology refers to the business state established by the service; consumers that must observe durable state generally need to wait for a successful commit.

### 6.3. Listener in the Consuming Module

`inventory` is responsible for reserving stock. It listens to `OrderPlaced` via the Spring Modulith API:

```java
// inventory/internal/StockReservationListener.java
package com.example.shop.inventory.internal;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockReservationListener {

    private final StockReservations reservations;

    StockReservationListener(StockReservations reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(
                event.orderId(),
                event.productId(),
                event.quantity());
    }
}
```

`StockReservations` is an internal `inventory` service/repository whose `reserveOnce(...)` method is **designed to be idempotent** by `orderId`. If stock is insufficient, the service should produce an appropriate business outcome rather than faking success; a full implementation might publish `StockReserved` or `StockReservationRejected` owned by `inventory`.

Spring Modulith's `@ApplicationModuleListener` uses a **transactional event listener** model, executing asynchronously after the publishing transaction commits and running the listener inside its own transaction. This fits well when the consuming module should act after `ordering`'s data has been persisted.

```mermaid
sequenceDiagram
    autonumber
    participant API as Client
    participant O as ordering
    participant DB as Database
    participant I as inventory
    API->>O: place(PlaceOrder)
    O->>DB: insert PENDING_STOCK
    O->>O: publishEvent(OrderPlaced)
    O->>DB: Commit transaction
    O-->>API: orderId
    Note over O,I: Post-commit processing
    O-->>I: on(OrderPlaced)
    I->>DB: reserveOnce(orderId, productId, qty)
```

The diagram shows **logical ordering**. Because the listener is asynchronous, the exact timing between returning the response to the client and starting the listener is not strictly ordered like the vertical arrows; only the **post-commit listener** precondition is preserved.

### 6.4. One Domain Event with Multiple Consumers

The same `OrderPlaced` event can be handled by `analytics` to update reports and by `notification` to send an **"order request received"** notification. These consumers operate independently within their own responsibilities.

`ordering` should never call `analytics.internal.DashboardRepository` or `notification.internal.EmailSender`. When a new consumer is introduced, the publishing module simply continues emitting the `OrderPlaced` fact per its contract.

## 7. Domain Events and Transactions: What Is Guaranteed?

In Spring Framework, three listener styles appear frequently:

| Mechanism | Typical Timing | Appropriate When |
| --- | --- | --- |
| `@EventListener` | Follows the multicaster; synchronous at publish time by default | Simple in-process work with clear awareness of inline failure impact |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT`; other phases configurable | Only want processing when the transaction reaches a specific phase |
| `@ApplicationModuleListener` | Spring Modulith asynchronous transactional listener running in its own transaction | Post-commit coordination across application modules |

With `@TransactionalEventListener`, you can declare the phase explicitly:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderPlaced event) {
    // Process after the publisher transaction commits.
}
```

`@TransactionalEventListener` is **not asynchronous by default**. `@ApplicationModuleListener` adds an execution model tailored for Spring Modulith. A transactional listener triggered when no transaction is active normally **does not run** unless `fallbackExecution` is configured.

### 7.1. Three Distinct Moments

1. **Event creation:** `OrderingService` constructs `OrderPlaced` with `occurredAt`.
2. **Primary data commit:** the `ordering` transaction completes, making the `PENDING_STOCK` row durable.
3. **Consumer processing:** the `inventory` listener receives the event and executes in a separate transaction.

If the transaction in step 2 rolls back, a post-commit listener will not be invoked. If step 2 succeeds but step 3 fails, **the order does not automatically roll back**; the system must track and recover the downstream step. This is **eventual consistency**.

### 7.2. Never Publish the Same Fact from Multiple Places

During an order submission flow, controllers, aggregates, services, and repositories may all be involved. There should be **only one owner deciding when to emit a given business milestone**, or a single clear mechanism that collects and publishes events. If both the controller and the service construct `OrderPlaced`, consumers may receive two events for the same order placement.

Define explicitly: **who publishes, when it is published, what data is carried, and what the before/after states are**. Unit tests should verify that no event is emitted when validation or the transaction fails.

## 8. Publishing Events from Aggregates: `@DomainEvents` and `AbstractAggregateRoot`

In DDD, the **aggregate root** is responsible for enforcing invariants and deciding state transitions for a cluster of domain objects. There are two common ways to emit domain events out of an aggregate.

**Approach 1 — The application service publishes events explicitly:** as in `OrderingService` above. Transaction boundaries are easy to trace, and this fits well when the service directly establishes the milestone.

**Approach 2 — The aggregate registers events, and the repository publishes them on save:** Spring Data supports `@DomainEvents` to collect events exposed by an aggregate and `@AfterDomainEventPublication` to clear the registered list afterward. Spring Data Commons also provides `AbstractAggregateRoot` as a base helper class for registering events.

Conceptual example:

```java
import java.util.UUID;
import org.springframework.data.domain.AbstractAggregateRoot;

class Order extends AbstractAggregateRoot<Order> {

    private final UUID id;
    private boolean placed;

    Order(UUID id) {
        this.id = id;
    }

    void place() {
        if (placed) {
            return;
        }
        placed = true;
        registerEvent(new OrderMarkedPlaced(id));
    }
}

record OrderMarkedPlaced(UUID orderId) {}
```

This is a minimal example illustrating **event registration inside an aggregate**, not a standalone runnable Spring Data entity/repository. Production use requires persistence mapping and saving through an appropriate repository; the event type must also sit in the module API if other modules reference it.

**Common pitfall:** `registerEvent(...)` only records the event inside the aggregate. The event is published through Spring Data's repository mechanism on supported operations; it is **not** an immediate dispatch call. Never mix service-level publishing and aggregate-level registration for the same event without strict control, or consumers may process duplicates.

Choosing the emission style depends on your project architecture: if invariants are tightly encapsulated within the aggregate, registering events right at the state transition feels natural; if business orchestration lives in application services, publishing from the service can be clearer.

## 9. Event Publication Registry and Reliable Delivery

When a critical domain event is handled by a post-commit listener, the major risk is that **the publisher commits, yet the listener fails or the process stops before completion**. Spring Modulith provides the **Event Publication Registry** to track publications targeting transactional event listeners.

High-level flow:

```mermaid
flowchart TD
    A[Business change in transaction] --> B[Publish domain event]
    B --> C[Register publication for listener]
    C --> D{Publisher commit?}
    D -->|Rollback| X[Skip AFTER_COMMIT listener]
    D -->|Commit| E[Execute post-commit listener]
    E --> F{Processing succeeded?}
    F -->|Yes| G[Mark publication complete]
    F -->|Error| H[Publication incomplete]
    H --> I[Observe and reprocess per policy]
    I --> E
```

The registry tracks **which listener an event was published to and which executions remain incomplete**. With an appropriate durable persistence implementation, this state can also be used to recover after a process restart. However, **enabling, persisting, re-dispatching, and retry policies depend on configuration and version**; never assume that simply adding `@ApplicationModuleListener` provides a complete automatic retry system.

In particular, marking a listener invocation complete in the registry does not make external system effects **exactly once**. Suppose a listener sends an email successfully, then the process crashes before the publication is marked complete; on retry, the email could be sent again. Consumers must design business-level idempotency.

### 9.1. Event ID and Idempotency Keys

A unique ID per event helps detect duplicate messages, yet **which key you choose to deduplicate depends on the behavior being protected**:

| Behavior | Common Idempotency Key | What Must Be Protected |
| --- | --- | --- |
| Consumer records an event | `(consumerName, eventId)` | Never apply the exact same event twice inside the consumer |
| Reserve stock per order | `orderId` | Never deduct inventory twice when re-receiving an event |
| Issue invoice | `orderId` or business invoice key | Never issue two invoices for the same obligation |
| Send order confirmation | `(orderId, notificationType)` | Never create duplicate notification requests |

Example table for tracking processed events:

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inserting into `consumed_event` and updating internal data should happen in the **same transaction** whenever possible. If you mark an event "processed" first and then perform business logic in a separate transaction that fails, retries will skip the event even though work never finished.

For external systems such as an email provider, SQL transactions cannot wrap sending the email; combine provider idempotency keys (if supported), delivery state tracking, retry policies, and business rules governing resends.

### 9.2. Classifying Errors to Respond Correctly

**Transient technical errors:** database timeouts, dropped network connections, providers returning 503. These can be retried with backoff and attempt limits.

**Valid business outcomes:** `inventory` detects insufficient stock. Express this as an explicit outcome such as `StockReservationRejected`, rather than throwing an exception that retries an impossible request indefinitely.

**Contract errors:** a required field is missing, a consumer does not support the schema, or an event was emitted with wrong semantics. These require monitoring, fixing, and controlled reprocessing.

**Uncertain execution errors:** the consumer called an external system that succeeded, then lost the connection before receiving the response. You must verify state or apply idempotent handling before retrying.

Therefore, sound domain event design goes hand in hand with knowing how to **retry safely** and when **not to retry**.

## 10. Versioning and Evolving Event Contracts

When multiple modules depend on `OrderPlaced`, changing its payload has cross-module impact. Manage events like **public contracts**.

- **Adding an optional field:** can stay compatible if every consumer handles its absence.
- **Renaming or removing a field:** can break existing consumers; requires a planned migration.
- **Changing event semantics:** riskier than renaming a type; for example, changing `OrderPlaced` from "order accepted" to "order paid" violates semantic contracts.
- **Changing data types:** `String` to enum, or `long` to `UUID`, requires evaluating serializers and all consumers.
- **Changing processing order:** never assume all asynchronous listeners receive events in the same order.

For in-JVM communication, a single build typically compiles shared classes together, catching incompatibilities early. Nevertheless, **durable publications can survive across deployments**; when changing an event class, consider whether payloads persisted under an older version can still be deserialized. For events sent to a broker, apply versioning or compatibility schemes suitable for independent consumers.

A contract specification should document:

| Property | Question to Answer |
| --- | --- |
| Name and semantics | Which business milestone does the event represent? |
| Owner | Which module has authority to publish it? |
| Trigger | What is the exact condition for emission? |
| Payload | Which fields are mandatory and why? |
| ID and timestamp | How are two occurrences distinguished and correlated with transactions? |
| Consumers | Which modules listen and which fields do they depend on? |
| Schema evolution | How will in-flight persisted publications be read after a deployment? |

Do not mechanically add an `eventVersion` field to every record purely out of formality; choose compatibility strategies that genuinely fit your storage and transport mechanisms.

## 11. Avoiding New Coupling While Using Events

Using domain events reduces direct dependencies, yet **does not automatically guarantee sound module architecture**.

### 11.1. Never Import Internal Classes of the Publishing Module

Wrong:

```java
// Inside inventory: depending on ordering's persistence internals.
import com.example.shop.ordering.internal.OrderRepository;
```

Better: the consumer uses `OrderPlaced` from `ordering`'s API with needed data in the payload, or calls a public API of `ordering` when additional reads are genuinely required.

### 11.2. Watch Out for Cyclic Dependencies Between Event Types

Suppose `inventory` imports `ordering.OrderPlaced`, and `ordering` imports `inventory.StockReserved` to react to the outcome. At the Java module level, dependencies become `ordering → inventory → ordering` even though runtime communication uses events.

You can extract a **workflow orchestration** module relying on public contracts, or re-evaluate event ownership if appropriate for the domain. For example, `fulfillment` listens to `StockReserved` and calls `ordering.OrderWorkflow` without `ordering` importing types from `inventory`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {
    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The test above helps detect boundary violations and dependency cycles. Running it requires an application package structure and the corresponding Spring Modulith test dependencies.

### 11.3. Events Are Not a Shortcut for Every Call

When you need to check a condition synchronously to make an immediate decision, calling another module's **public API** may fit better. For example, if the business requires inventory to be reserved before returning `CONFIRMED`, an asynchronous flow based on `OrderPlaced` will require an intermediate `PENDING_STOCK` state and completion logic afterward. Never claim final completion right when publishing an event.

A domain event should exist because of a **business fact**, not merely to dodge every API dependency.

## 12. Testing Domain Events According to Their Semantics

Tests should verify **emission conditions, payload, transactions, listeners, and reprocessing behavior**, not just check that `publishEvent()` was called.

| Scenario | Expected Outcome |
| --- | --- |
| Valid order placement | Emits one `OrderPlaced` with the right `orderId` and product |
| Invalid quantity | No order created, no `OrderPlaced` emitted |
| Publisher transaction rolls back | `AFTER_COMMIT` listener does not execute |
| `inventory` receives the same event twice | Does not reserve or deduct stock twice |
| Transient listener failure | Incomplete publication is detected with an appropriate registry |
| Retry succeeds | Exactly one business effect completes and the publication is updated |
| Two consumers receive one event | Each consumer reacts independently with no shared mutable state |
| Consumer imports internal repository | Architecture test flags the violation |

Spring Modulith provides `@ApplicationModuleTest` to test individual application modules. Depending on version, `PublishedEvents` and `Scenario` help assert emitted events and wait for asynchronous event outcomes. Skeleton example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingEventTests {

    @Test
    void publishesOrderPlacedAfterValidTransition() {
        // Arrange: create valid order data, initialize test repository.
        // Act: call public API OrderCommands.place(...).
        // Assert: verify exactly one OrderPlaced with matching orderId,
        //         productId, quantity, and non-null eventId.
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable integration test. When implementing, write concrete assertions using `PublishedEvents` or `Scenario` matching your project's Spring Modulith version. Asynchronous listeners should be verified using conditional waiting with timeouts and test utilities rather than fixed `Thread.sleep(...)` calls.

A particularly valuable test is an **event naming/meaning test**: when an order is in `PENDING_STOCK`, `OrderPlaced` is published while `OrderConfirmed` is **not** yet published. This prevents developers from accidentally altering contract semantics during refactoring.

## 13. Observing and Tracing Domain Events in Production

Event-driven communication spreads steps across different points in time, so you must observe both business state and event processing outcomes.

Collect:

- **Event identity:** `eventId`, event type, owner module, and `orderId`.
- **Correlation:** shared business flow ID linking `OrderPlaced → StockReserved → OrderConfirmed`.
- **Timing:** creation time, commit time, listener start and end times (where measurable).
- **Publication:** target listener, completed/incomplete status, attempt count, and last error.
- **Business outcomes:** count of `PENDING_STOCK` orders exceeding SLA, orders confirmed or rejected.

Example log entry with personal data redacted:

```json
{
  "eventId": "f86b2d5a-7ec9-4fb7-92e1-935b34c9f74d",
  "eventType": "OrderPlaced",
  "module": "ordering",
  "orderId": "11ae891c-cc5e-48c2-89a4-74764940b961",
  "correlationId": "b12bbff6-037b-40be-967b-7743091af178",
  "status": "PUBLISHED"
}
```

These fields can integrate with Micrometer/Tracing, Spring Boot Actuator, and operational dashboards when configured. Spring Modulith **does not automatically generate** all of these metrics/logs by default; appropriate instrumentation is required. Avoid writing personal info, payment details, or sensitive payloads into unprotected logs.

Counting emitted `OrderPlaced` events is **insufficient** to prove the overall flow completed. Cross-check incomplete publications against actual order states and consumer outcomes.

## 14. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Naming a domain event `SendEmailEvent` | Turns the event into a command for a target module | Name after the business fact, e.g., `OrderPlaced` |
| Publishing `OrderPlaced` before confirming valid order creation | Consumers process an unsaved order | Emit at the business state transition; use after-commit listeners |
| Putting JPA entities in events | Persistence coupling, lazy-loading/mutable-state errors | Publish only IDs and needed immutable data |
| Treating `publishEvent()` as sending to a broker | Misunderstands process boundaries and delivery guarantees | Distinguish application events from integration events |
| Assuming `@EventListener` always runs after commit | Consumers may execute before the publisher commits | Choose a transactional listener with the right phase |
| Omitting `eventId` or business keys | Hard to trace and prevent duplicate processing | Add proper identity/idempotency keys |
| Catching and swallowing all exceptions in a listener | Publication may be marked successful despite business failure | Separate technical errors from domain outcomes; handle failures explicitly |
| Using async events while immediately returning final status | Customers see confirmed order before stock is reserved | Return an intermediate status or use a synchronous workflow |
| Changing `OrderPlaced` semantics after consumers exist | Consumers run wrong logic while code still compiles | Preserve semantic contracts; plan versioned evolution |
| Skipping module relationship checks | Event types can still introduce cyclic dependencies | Run `ApplicationModules.verify()` in CI |

## 15. Hands-On Exercise

**Context:** An application has `ordering`, `inventory`, and `notification` modules. Business rules require publishing `OrderPlaced` when a new order is accepted. `inventory` reserves stock; `notification` sends an "order received" message rather than "order confirmed."

**Tasks:**

1. Write a precise single-sentence definition of `OrderPlaced`: what happened and what is **not yet** guaranteed?
2. Create an `OrderPlaced` record with `eventId`, `orderId`, `productId`, `quantity`, and `occurredAt`; decide which package/API owns it.
3. In `ordering`, create a `PENDING_STOCK` order and publish the event via `ApplicationEventPublisher` inside `@Transactional`.
4. In `inventory`, use `@ApplicationModuleListener` and protect `reserveOnce()` against duplicate delivery of the same event.
5. Test the rollback scenario for order placement and verify the post-commit listener does not execute.
6. Intentionally throw an error in the listener; with a durable registry configured, inspect incomplete publications and perform controlled reprocessing.
7. Evaluate whether `notification` should react to `OrderPlaced` or wait for `OrderConfirmed` to avoid sending misleading messages.
8. Write an `ApplicationModules.verify()` architecture test and prevent other modules from importing `ordering`'s `internal` classes.

**Extension Questions:**

- Should a `PlaceOrder` command retried twice by a client produce two `OrderPlaced` events? What business-level key prevents that?
- If `inventory` experiences duplicate processing, is a single `eventId` sufficient to prevent deducting stock twice in every scenario?
- If the transaction committed and the email listener sent the email before the process crashed prior to marking completion, what does the registry detect and which operation must idempotency protect?
- If `OrderPlaced` later adds an order total field, how do you maintain compatibility with consumers and persisted publications from the older version?

**Completion Criteria:** You can articulate domain event semantics, distinguish commands from events and application events from integration events; design immutable payloads with clear ownership and API boundaries; explain post-commit behavior, the registry, retries, and idempotency; and test event flows without exposing internal module details.

## 16. Summary

A **domain event** is an immutable record of a business-meaningful milestone; it differs from both commands and technical message transport mechanisms. In Spring Modulith, domain events such as `OrderPlaced` can be published with `ApplicationEventPublisher` and reacted to by other modules via `@ApplicationModuleListener`, keeping business ownership and inter-module APIs clear. Choosing the right emission point, processing after commit, tracking incomplete publications, enforcing idempotency, testing, and tracing are essential for keeping event flows reliable as the application grows.
