# Outbound Integration Events in Spring Modulith

Spring Modulith helps modules within the same application communicate via **application events** to reduce direct coupling and protect business boundaries. Yet many systems must also notify payment services, external warehouses, analytics platforms, or partner applications. In those cases, events need to **leave the application process** via an integration medium such as Kafka, RabbitMQ, another message broker, or a separately operated communication mechanism.

This lesson belongs to the **Internal and Integration Events** chapter, focusing on how to transition from **internal events** to **integration events**, choose where externalization happens, maintain public contracts, handle commits, disconnections, retries, idempotency, testing, and observability. The running example is an e-commerce application with an `orders` module that publishes an event when an order is placed.

> **Key takeaway:** An application event emitted via `ApplicationEventPublisher` does not automatically appear on a broker. Sending events outside the application is **a separate delivery step**, requiring a data contract and reliability guarantees independent of intra-context notifications within the same Spring application context.

## 1. Which Boundary Is Crossed?

In a modular monolith, `orders` may publish `OrderPlaced`, while `billing` and `notifications` register listeners. All components run inside the same JVM and the same Spring application context. Outside the application, another service cannot directly register an `@ApplicationModuleListener` against that context.

| Criterion | Internal application event | Outbound integration event |
| --- | --- | --- |
| Recipients | Modules/beans within the application | Other services, applications, or external systems |
| Delivery mechanism | Spring event multicaster and transactional listeners | Configured broker or integration gateway |
| Data contract | Java type in the module API, evolving alongside the codebase | Payload/serialization and schema kept stable across deployment boundaries |
| Version changes | Typically deployed together in one application | Producer and consumer may run different versions |
| Reliability | Depends on listeners, transactions, and Event Publication Registry if enabled | Also requires publish status, broker acknowledgements, retries, and idempotency |
| Access control | Code in the same application shares the classpath | Authentication, authorization, and sensitive data rules apply |
| Common failures | Post-commit listener failure or duplicate handling | Broker disconnection, timeouts, duplicates, incompatible messages |

An event can be a **valid business fact** yet still not be ready for external publication. For instance, an internal `OrderPlaced` may contain state structures or details needed only by internal modules; external partners should receive only the order ID, timestamp, and shareable total amount.

## 2. When Should Events Be Published Externally?

Suitable scenarios:

1. **Broadcasting business state changes:** a standalone shipping service needs to know an order is ready for dispatch.
2. **Updating external read models:** a data platform ingests newly placed orders to build near-real-time reports.
3. **Integrating with other systems:** an ERP or CRM receives messages about orders, invoices, or updated customers.
4. **Allowing systems to react independently:** the producer avoids synchronously calling a chain of consumer APIs and inheriting their latency.

Not every data change belongs outside the application. Events tied strictly to internal caches, temporary state, or implementation details hold little value externally. Select **publicly meaningful business facts**, rather than externalizing an entire stream of technical mutations.

### Decision Examples

| Need | Reasonable direction |
| --- | --- |
| `billing` in the same application wants to generate an invoice after commit | Internal `OrderPlaced` + transactional listener |
| An analytics service outside the application needs to know about new orders | Integration event `OrderCreatedV1` sent to a broker |
| An API needs to know **immediately** whether inventory was reserved | Command/query over a contract returning a result; do not use outbound events to simulate immediate replies |
| Need to send current order status to an external system on user command | Synchronous API or stateful synchronous workflow; events fit only if async processing is acceptable |
| External partner wants to know every JPA entity change | Redesign into a set of business events; do not send entities/database rows directly |

## 3. Overall Outbound Event Flow

```mermaid
flowchart LR
    C[Client] -->|PlaceOrder command| O[orders module]
    O -->|Persist order in transaction| DB[(Database)]
    O -->|publishEvent| I[OrderPlaced internal event]
    I --> L[Internal billing listener]
    I --> X[Integration adapter / externalizer]
    X -->|serialize + route| B[(Message broker)]
    B --> A[Analytics consumer]
    B --> E[External fulfillment service]
```

The business flow has five distinct stages:

1. The `orders` module handles `PlaceOrder`, validates rules, and updates order state.
2. It publishes an **application event** reflecting the `OrderPlaced` fact.
3. An adapter/externalizer produces or selects an **integration event** with a published schema.
4. The sender publishes to the broker and determines delivery outcome via the specific mechanism.
5. Consumers in other systems receive, validate the schema, process, and enforce idempotency themselves.

**A logical pipeline does not mean all steps succeed in one single transaction.** Saving an order in the database and sending a message to a broker involve two separate resources. You must explicitly design for the broker failing right after the order commits.

## 4. Should Internal Events and Integration Events Share One Class?

There are two common approaches.

**Approach A — Directly publish an event already designed as an integration contract.** If the event has a small, stable payload safe to share, the application may choose to externalize that exact type.

**Approach B — Translate an internal event into a dedicated integration event.** When external consumers must not see internal models, or the producer has a different schema lifecycle, create an independent public payload and map from the internal event.

| Consideration | Shared event class | Separate integration DTO |
| --- | --- | --- |
| Simplicity | Less mapping, suited to small events | Requires a mapping/adapter layer |
| Schema independence | Consumers break if the Java type changes | External contract stays intact when internal models evolve |
| Privacy | Easy to accidentally externalize internal fields | Explicitly specifies exposed fields |
| Multi-versioning | Harder when deployments drift across versions | Can maintain V1 alongside V2 |
| Ownership boundaries | Works when the internal event is already a public contract | Clear boundary between internal and integration concerns |

**There is no single right answer for every system.** When an outbound event has multiple independent consumers, separating contracts usually provides safer governance.

### 4.1. Order Module's Internal Event

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {}
```

This event is owned by `orders` and exposed on the module API. Through `OrderPlaced`, internal modules learn that an order was just placed and can look up details via a public query API if needed.

### 4.2. Separate Integration DTO

```java
// com.example.shop.integrations.OrderCreatedV1.java
package com.example.shop.integrations;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String currency,
        BigDecimal totalAmount,
        UUID correlationId
) {}
```

For the externally published schema:

- Keep `eventId` **stable across retries**; do not generate a new one on each resend.
- `orderId` is the business entity key.
- `occurredAt` indicates when the event was recorded, not necessarily when the broker received it.
- `currency` and `totalAmount` are approved public data; the amount must be captured consistently with the order at creation time.
- `correlationId` supports tracing if the system propagates this ID.

The `V1` suffix illustrates one way to manage versions. Depending on the system, a schema registry and metadata version may be used, but contract changes must be managed rather than simply renaming classes.

## 5. Publishing Internal Events in the Owning Module

The `orders` application service publishes `OrderPlaced` after applying business rules:

```java
// com.example.shop.orders.internal.PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        Order order = Order.place(command.customerId(),
                                  command.sku(),
                                  command.quantity());
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now(clock),
                command.correlationId()
        ));

        return order.id();
    }
}
```

In this example, `PlaceOrder`, `Order`, and `OrderRepository` are illustrative types to be implemented per business rules, and a `Clock` bean must be configured. The goal is showing **the source of truth belongs to `orders`**; the module knows nothing about Kafka topics or external consumer endpoints.

Crucial detail: `publishEvent(...)` is invoked **inside the transaction, before commit**. It is an event publication call, **not proof that the transaction committed**. If the transaction rolls back, synchronous listeners running immediately upon publish could cause unwanted side effects. For outbound events based on committed data, an appropriate transaction-aware mechanism is required.

## 6. Approach 1: Spring Modulith Event Externalization

Spring Modulith provides **event externalization** capabilities integrating with several messaging technologies through support modules matching the framework version. This lets you designate which events leave the application and configure routing/serialization.

In versions supporting this annotation, you can mark an event type eligible for external delivery:

```java
// Illustrates an integration event type selected for externalization.
// Verify compatible packages/APIs and routing for the Spring Modulith
// version your project uses before adopting.
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized
public record OrderCreatedForIntegration(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Placing this event in the **owning module's public API**, or an intentionally exported named interface, lets integration components see the contract without importing internal repositories/entities.

For this snippet to work, the application must also:

1. Add the externalization dependency matching the broker and Spring Modulith version.
2. Configure broker connectivity, serialization, event selection/routing, and target destinations per your API version.
3. **Actually publish** an `OrderCreatedForIntegration` instance upon business success; annotating the class does not emit events by itself.
4. Configure transactions, the publication registry/recovery, and observability according to desired guarantees.
5. Test broker integration and send failures in the project environment.

**Note:** Externalization is a distinct capability; merely adding `@ApplicationModuleListener` or `@Externalized` does not automatically grant full durable delivery guarantees. Routing keys, topics, publication completion criteria, and resubmission mechanisms must be verified against the starter/adapter version in use. Do not assume the framework automatically maps a class name to your system's topic convention.

### When to Choose Built-In Externalization?

It fits well when an event is already designed for external publication, the broker infrastructure is supported by Spring Modulith, and routing/serialization policies meet requirements. It reduces glue code in the application, though you still own schema governance, broker authentication, retries, and monitoring.

## 7. Approach 2: Adapter Translating Internal Events into Integration Events

When internal and external schemas must differ, use an outbound adapter **belonging to an integration module**. That module listens to the public internal event `OrderPlaced` and translates it into `OrderCreatedV1`.

Example abstract interface for the outbound gateway:

```java
// com.example.shop.integrations.internal.OutboundEventGateway.java
package com.example.shop.integrations.internal;

import com.example.shop.integrations.OrderCreatedV1;

interface OutboundEventGateway {

    // Application contract: returns only when the broker has acknowledged
    // accepting the message per the chosen ACK policy.
    // Throws an exception if unconfirmed; explicit timeout handling is required.
    void publishAndConfirm(
            String destination,
            String partitionKey,
            OrderCreatedV1 event);
}
```

Event-listening adapter:

```java
// com.example.shop.integrations.internal.OrderExternalizationListener.java
package com.example.shop.integrations.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderQueries;
import com.example.shop.orders.OrderSummary;
import com.example.shop.integrations.OrderCreatedV1;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderExternalizationListener {

    private final OrderQueries orderQueries;
    private final OutboundEventGateway gateway;

    OrderExternalizationListener(
            OrderQueries orderQueries,
            OutboundEventGateway gateway) {
        this.orderQueries = orderQueries;
        this.gateway = gateway;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        OrderSummary snapshot = orderQueries.findForIntegration(
                event.orderId());

        OrderCreatedV1 externalEvent = new OrderCreatedV1(
                event.eventId(),          // do not generate a new eventId on retry
                event.orderId(),
                event.occurredAt(),
                snapshot.currency(),
                snapshot.totalAmount(),
                event.correlationId()
        );

        gateway.publishAndConfirm(
                "orders.created.v1",
                event.orderId().toString(),
                externalEvent
        );
    }
}
```

The types `OrderQueries`, `OrderSummary`, and the `OutboundEventGateway` implementation are **example contracts**, not APIs generated by Spring Modulith. `OrderQueries.findForIntegration(...)` must be deliberately exposed by the `orders` module and restricted to shareable data.

Why this design works:

- The `orders` module does not import broker clients, topics, or integration module classes.
- The adapter imports only the **public API** of `orders`, never `orders.internal`.
- The external event has its own payload and version.
- The listener signals success only once the gateway confirms publishing per the ACK policy; if the method merely **starts a future and returns immediately**, the registry could mark it complete before the broker accepts the message.

**Snapshot warning:** the example queries `OrderSummary` at dispatch time. If an order can change before the listener runs or retries, it could produce a payload **different from the state when the event occurred**. When consumers need the exact amount at order placement time, include the necessary immutable snapshot inside `OrderPlaced` when published, or store a snapshot/outbox record at the business moment. Do not rely on live queries to reconstruct historical facts if data can mutate.

### Do Not Equate Successful Send with Successful Consumption

A broker acknowledgement per configuration confirms **the broker received it** (to the extent supported by the broker/client). It **does not** prove the consumer finished business processing. If you need guarantees that the consumer completed, design an explicit confirmation workflow (such as result events, workflow state, retries, and timeouts).

## 8. Transactions, Durability, and Windows of Potential Event Loss

The order creation flow involves two separate outcomes: the database confirms the order was saved, and the broker confirms the message was received.

```mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant R as Publication Registry / Outbox
    participant X as Externalizer
    participant K as Message Broker
    participant C as External Consumer

    O->>DB: Save order and publish event in transaction
    O->>R: Record publication/outbox per configured mechanism
    O->>DB: Commit
    Note over O,R: Post-commit processes only confirmed events
    R-->>X: Pending publication to send
    X->>K: Publish integration event
    K-->>X: ACK per configuration
    X-->>R: Mark delivery completed
    K-->>C: Deliver message
    C->>C: Idempotent processing
```

The diagram represents a **reliability design pattern**; specific states and transactions of the registry/outbox depend on implementation. Do not infer from the diagram that the database and broker participate in a single distributed transaction.

### Critical Failure Windows

| Failure moment | Possible outcome | Recovery requirement |
| --- | --- | --- |
| Order-saving transaction rolls back | Order does not exist | Do not externalize an uncommitted fact |
| Order committed, app crashes before send | Order exists, but broker never received it | Requires durable publication/outbox written in the source transaction plus recovery |
| Broker receives message, producer times out before ACK | Broker may have received it, producer does not know | Retries may produce duplicate messages; keep `eventId` stable |
| Broker ACK succeeds, app crashes before marking publication complete | Broker has the message; send state remains pending | May resend; consumer must be idempotent |
| Consumer receives and crashes after side effect but before consumer ACK | Side effect may already have happened | Consumer-side idempotency, transactions, and independent recovery |

**Simply publishing post-commit via an in-memory callback does not close the crash window** between commit and callback execution. If losing events is unacceptable, use a durable recording mechanism such as the Event Publication Registry with appropriate persistence or a transactional outbox, paired with recovery.

### Event Publication Registry vs. Transactional Outbox

Spring Modulith's Event Publication Registry tracks event publications to transactional listeners and can support externalization depending on the configured module/adapter. With a repository persisting publication state, incomplete entries can be found and resubmitted according to policy.

A **transactional outbox** stores integration messages/send intents in an outbox table **within the same transaction** as business changes; a worker/publisher reads the outbox, sends to the broker, and updates status. This is a general strategy implementable via custom tooling or built-in integrations, and does not share an identical name or schema across every Spring Modulith version's Event Publication Registry.

Selection table:

| Need | Approach |
| --- | --- |
| Using Spring Modulith transactional events with suitable registry storage | Consider publication registry + supported externalization/recovery adapters |
| Broker lacks a supported adapter, or independent payload/outbox control is wanted | Transactional outbox + dedicated publisher |
| Non-critical event where loss on crash is acceptable | Non-durable post-commit handling may suffice, with documented limitations |
| Must return synchronous outcome in the HTTP request | Result-returning command/API contract or stateful workflow; outbound events cannot substitute |

You cannot claim **end-to-end exactly-once** solely by using a registry, outbox, or Kafka. Depending on crash boundaries and brokers, the same event may be redelivered; consumers must handle duplicates.

## 9. Routing, Partition Keys, and Event Ordering

An integration event must have a managed **destination** and routing rules.

Example outbound message metadata:

```text
destination: orders.created.v1
message-key: <orderId>
event-type: OrderCreated
schema-version: 1
event-id: <eventId>
correlation-id: <correlationId>
payload: { orderId, occurredAt, currency, totalAmount }
```

This example illustrates an application-designed contract, not mandatory header names imposed by Spring Modulith or every broker.

- **Destination/topic:** identifies the event stream; name it after business semantics rather than implementation class names.
- **Partition/routing key:** on brokers supporting partitioning, choosing `orderId` helps messages for the same order land on the same partition.
- **Event ID:** used to deduplicate on retries or redeliveries.
- **Schema version:** governs payload evolution.
- **Correlation ID:** supports cross-system tracing.

**Do not assume global ordering.** For example, Kafka preserves order within a partition per broker semantics, yet end-to-end ordering still depends on producers, retries, partition keys, consumer concurrency, and multiple emission sources. If you must guarantee an order progresses `CREATED` → `PAID` → `CANCELLED`, establish a key strategy, sequence/aggregate version, and out-of-order handling rules.

A complementary approach is including a monotonically increasing per-order `aggregateVersion` in the event contract. Consumers can detect stale versions or missing sequence numbers. This works only if the producer generates and publishes versions consistently.

## 10. Schema Packaging and Version Governance

External consumers read integration events in JSON, Avro, Protobuf, or another agreed format. A Java record is the producer-side representation; **the wire payload is the inter-service contract**.

Example JSON for `OrderCreatedV1`:

```json
{
  "eventId": "02b51e75-77f1-4a2d-b4dd-4a5199d0c238",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "c68e7d7c-7673-40d5-9d25-a3ca3bc381d1",
  "occurredAt": "2026-11-25T08:00:00Z",
  "currency": "VND",
  "totalAmount": 250000,
  "correlationId": "c8a18bc3-1929-4854-b075-e717ec14c2e1"
}
```

This JSON is an example adding envelope fields—it is not automatically generated just by defining a `record`. The producer/serializer must enforce a consistent contract.

### Compatible vs. Breaking Changes

| Change | Risk |
| --- | --- |
| Adding an optional field that consumers safely ignore | Generally easier to keep compatible |
| Renaming or removing a field consumers rely on | Can break existing consumers |
| Changing `totalAmount` meaning from pre-tax to post-tax | Breaks semantics even though JSON structure is unchanged |
| Changing ID from UUID to integer | Can break parsers and identity logic |
| Changing event type from "placed" to "placement requested" | Breaks the business contract |
| Major structural or business rule changes | Consider publishing a V2 schema/event in parallel during transition |

Every public integration event should be documented with **emission conditions, field meanings, schema, routing, duplicate/retry behavior, ordering, access rights, and consumer expectations**. With multiple consumers, a schema registry and contract tests reduce version-skew deployment failures.

### Sensitive Data

Never externalize JPA entities, payment card details, auth tokens, full addresses/emails, or personal data purely out of convenience. Send only approved, necessary fields, and apply topic authorization, TLS, secret management, retention policies, and log sanitization per environment.

## 11. Consumers Must Tolerate Duplicates and Out-of-Order Delivery

Suppose the broker delivers `OrderCreatedV1` twice after a retry. The consumer must not create two shipment records.

One idempotent design pattern:

```text
Upon receiving a message:
  1. Validate supported schema and route.
  2. Begin a transaction in the consumer system.
  3. Insert eventId into inbox/processed_events with a unique constraint.
  4. If eventId already exists: skip duplicate side effect.
  5. If absent: execute business logic and persist state in the same transaction.
  6. Commit and ACK the broker per consumer mechanism.
```

This is the **inbox / idempotent consumer pattern**, adapted to your persistence transactions and external systems. If the consumer calls a shipping service lacking idempotency support, recording `processed_events` alone may not prevent duplicate side effects if a crash occurs between the API call and persisting completion.

### Recoverable vs. Unrecoverable Errors

- **Transient:** broker timeouts, network hiccups, temporary database locks; retry with backoff and an attempt cap.
- **Permanent:** unsupported schema, payload violating business preconditions, corrupted source data; diagnose root cause, fix contract, or route to an error queue.
- **Poison message:** a message that consistently causes the consumer to fail; consider a dead-letter queue/topic with alerting and manual triage procedures.

Unbounded retries can stall partitions, amplify duplicates, or overload external systems. Systems must define timeouts, retry budgets, backoff, and recovery workflows based on each event's criticality.

## 12. Layered Testing for Outbound Events

### 12.1. Verify the Source Module Emits the Right Internal Event

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents` to verify emitted events:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventsTest {

    @Autowired Orders orders;

    @Test
    void placingOrderPublishesEvent(PublishedEvents events) {
        UUID orderId = orders.place(
                new PlaceOrder(UUID.randomUUID(), "BOOK-1", 2,
                               UUID.randomUUID())
        );

        assertThat(events.ofType(OrderPlaced.class)
                         .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

This example assumes `Orders`, `PlaceOrder`, and test persistence are configured. The test verifies **the internal publisher**; it does not prove the broker received the event. If the test transaction rolls back, post-commit listeners may not run even though `PublishedEvents` observed the publication.

### 12.2. Verify Mapping and Contracts

Test the mapper to verify:

- `eventId` is preserved unchanged from internal event to outbound event.
- Snapshots do not pull current data in place of historical data if the contract specifies order-placement time.
- JSON/schema uses exact field names, data types, timestamp formats, and contract version.
- No sensitive internal fields appear in the payload.
- Retrying the same internal event produces the same essential data or idempotency key.

These tests can run without a broker.

### 12.3. Verify Broker Integration

Integration tests with an appropriate test broker (e.g., Testcontainers) can prove:

1. A successful transaction produces the expected message on the configured route.
2. A rolled-back transaction does not emit invalid business messages externally.
3. Broker rejection/timeout leaves the publication incomplete.
4. Recovery/resubmission transitions incomplete publications to succeeded once the broker recovers.
5. Broker receipt followed by producer crash does not cause **duplicate side effects** on the consumer.
6. V1 events are accepted by older consumer versions per compatibility policy.
7. Events from two different orders do not trigger false ordering assumptions.

In tests, assert persisted publication/outbox records and real messages on the broker, not just whether a mocked `publish(...)` was invoked.

### 12.4. Verify Module Boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Structural tests detect invalid dependencies, such as an adapter importing `orders.internal.OrderRepository`. They do not replace schema, message delivery, and retry behavior tests.

## 13. Operational Observability: Knowing Where an Event Got Stuck

When an incident occurs—"order was created, but the shipping system never received it"—you need to distinguish:

- Did the order commit to the database?
- Was `OrderPlaced` published inside the transaction?
- Is there an incomplete publication/outbox record?
- Did the mapper hit a serialization/schema error?
- Did the producer receive a broker ACK?
- Does the broker hold the message, and has the consumer group read it?
- Did the consumer succeed, or is it retrying / dead-lettered?

An **illustrative** structured log entry:

```json
{
  "eventId": "02b51e75-77f1-4a2d-b4dd-4a5199d0c238",
  "sourceModule": "orders",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "destination": "orders.created.v1",
  "orderId": "c68e7d7c-7673-40d5-9d25-a3ca3bc381d1",
  "correlationId": "c8a18bc3-1929-4854-b075-e717ec14c2e1",
  "publicationStatus": "PENDING",
  "retryCount": 3
}
```

This is **not** JSON automatically emitted by Spring Modulith. Applications can build logs/metrics from the registry and publisher while avoiding logging sensitive payloads.

Track pending/failed publication counts, oldest publication age, retry counts, serialization error rates, latency to ACK, dead-letter queue counts, and consumer lag. A useful dashboard must distinguish **producer send succeeded** from **consumer processing succeeded**.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `publishEvent` automatically sends to Kafka/RabbitMQ | No messages leave the application | Configure real externalization or an outbound adapter |
| Externalizing an entire JPA entity directly | Schema and data leaks, hard to serialize | Use a stable integration DTO with a minimal payload |
| Generating a new `eventId` on every retry | Consumers struggle to detect duplicates | Generate the ID when the business fact forms; keep it stable on resend |
| Registering only an in-memory after-commit listener | Events can be lost on crash | Registry persistence/recovery or transactional outbox |
| Gateway sends asynchronously and returns immediately | Publication marked successful before broker ACK | Wait for result/ACK per contract or reliably track future and delivery state |
| Assuming broker ACK means consumer finished | Premature success reporting | Track consumer state separately or use a response event |
| Changing field semantics without versioning | Old consumers silently misprocess data | Manage contracts, schema versions, and migrations |
| Using a new `orderId` for retries of the same business action | New event confused with redelivery | Preserve appropriate business keys and message IDs |
| Consumer lacks an inbox/idempotency | Duplicate side effects on broker redelivery | Unique constraints, idempotency keys, and transactions |
| Republishing internal events repeatedly to "push" external messages | Multiple internal listeners re-run unnecessarily | Recover the specific publication/outbox rather than re-executing business logic |
| Ignoring topic security and retention | Data exposure, unauthorized readers | Authorization, TLS, payload minimization, and safe logging |

## 15. Scenario Exercise

The `shop` application creates orders and publishes `OrderPlaced`. A standalone shipping service must receive order details via a broker. An analytics service also wants to consume the same stream.

Resolve the following:

1. Which type is the internal event? Which type is the public broker contract?
2. If a customer changes their address after placing an order, should the shipping service read the **current** address from `orders` to reconstruct the old event?
3. If the database commits the order while the broker is disconnected, how do you retain the publication to resend later?
4. If the broker received the message and the producer timed out, can a retry cause the consumer to see two messages?
5. Who owns idempotency once the shipping system has created a waybill?
6. When the producer changes `totalAmount` to the amount **after refunds**, can it keep the V1 event name/schema?
7. Can `ApplicationModules.verify()` validate all the behaviors above?

<details>
<summary>Suggested Answers</summary>

1. `OrderPlaced` belongs to the `orders` API; `OrderCreatedV1` is the integration DTO with an approved schema/version and shareable payload. Sharing a single type is possible only if the contract genuinely fits both.
2. No, if the event requires a snapshot at order-placement time. Persist/include an immutable snapshot when the business logic creates the event/outbox entry.
3. Configure a durable Event Publication Registry with supported recovery, or a transactional outbox written in the same transaction that saves the order.
4. Yes. The producer cannot be sure whether the broker received it; the consumer must tolerate redelivery via a stable `eventId` or business key.
5. The shipping consumer is responsible for preventing duplicate waybill creation, combining broker/idempotency checks with an appropriate key.
6. Do not silently alter semantics. Evaluate compatibility and introduce a new version/schema if consumers rely on the old meaning.
7. `verify()` checks declared module structural constraints. You must add tests for transactions, mapping/schema, broker, retries, and consumers to validate end-to-end correctness.

</details>

## 16. Takeaways

- **Internal events** express facts inside the Spring application context; **integration events** are contracts published for other systems with independent schemas and lifecycles.
- Spring Modulith can **externalize** events through integration modules, or an application can use an **outbound adapter** to translate internal events into integration DTOs.
- Protect boundaries by letting the business module emit events, having the adapter import only the public API, and keeping broker/topic/schema details in the integration layer.
- `publishEvent` does not mean the transaction committed, and a broker ACK does not mean the consumer finished.
- For durable delivery requirements, use a persisted registry/outbox with recovery; retries can produce duplicate messages, so recipients must be idempotent.
- Managing event IDs, snapshots, schema versions, partition keys, security, tracing, and observability are integral parts of designing outbound integration events.

**Official References:**

- [Spring Modulith — Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Data Commons — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html)
