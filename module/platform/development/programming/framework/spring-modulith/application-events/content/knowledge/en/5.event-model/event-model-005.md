# Integration Events in Spring Modulith

## 1. What Is an Integration Event?

An **integration event** is a message describing a business fact that one component publishes so **other systems or processes** can learn about it and react. For example: once an order is confirmed, an e-commerce application publishes an `orders.confirmed` event so an external shipping system creates a shipment request, an analytics system updates metrics, or a partner service synchronizes the order.

Within the scope of `SPRING_MODULITH_APPLICATION_EVENTS`, we first organize communication across **application modules** using application events to reduce direct coupling, preserve business boundaries, and support publishers, listeners, post-commit processing, the registry, retries, testing, and observability. When communication needs to cross **outside the Spring Boot application**, selected events can become integration events via Spring Modulith's **event externalization** mechanism.

An intuitive picture:

~~~text
Customer confirms the order
  └── orders module records OrderConfirmed inside the transaction
       ├── internal notifications listener → creates an in-app notification
       ├── internal reporting listener     → updates projection
       └── event externalization           → Kafka / AMQP / JMS / ...
                                            └── external shipping system
~~~

Here, **a single business event can drive multiple consumption paths**. Only a subset of events needs to be published externally; not every domain event is an integration event.

### 1.1. Differences Between Event Categories

| Concept | Scope and Purpose | Example |
| --- | --- | --- |
| **Domain event** | Expresses a business fact that occurred within the owning module's domain model | `OrderConfirmed` |
| **Spring application event** | Mechanism for passing events within a Spring `ApplicationContext` via `ApplicationEventPublisher` | Publisher emits an `OrderConfirmed` object |
| **Integration event** | Contract published for other processes/systems to consume, requiring attention to schema, versioning, identity, and durability | `orders.confirmed.v1` message |
| **Command** | Requests a party to perform an action; can be accepted or rejected | `ReserveStock`, `ShipOrder` |
| **Change data capture (CDC) event** | Represents storage-level changes, typically read from a DB change log | A row change in the `orders` table |

A single Java object can serve simultaneously as a domain event and a simple externalized payload, yet **the two contracts serve two distinct audiences**: domain events can evolve alongside the internal model, whereas integration events must account for consumers that cannot be upgraded simultaneously with the source system.

**Application events do not automatically traverse the network.** `ApplicationEventPublisher.publishEvent(...)` dispatches events inside the running application by default. Sending events to Kafka or another broker requires an externalization mechanism, transport dependencies, and appropriate infrastructure configuration.

### 1.2. Events Describe What Happened, Not Implicit Commands

Compare:

- `OrderConfirmed`: "The order has been confirmed." Receiving modules decide on their own whether action is needed.
- `SendOrderConfirmationEmail`: "Send the order confirmation email." This is an action request; if `orders` dictates how `notifications` sends emails, boundaries quickly become tightly coupled.

In systems with an explicit command/messaging architecture, commands also have their place; however, you must distinguish **an established fact** from **a request for work not yet completed**. Naming or publishing with the wrong semantics causes bugs when consumers mistakenly assume the originating business operation is done.

## 2. When Do You Need an Integration Event?

Not every cross-module interaction needs a message broker. Start from the **actual deployment boundary of consumers** and the required level of business consistency.

| Scenario | Suitable Communication Pattern | Rationale |
| --- | --- | --- |
| `notifications` and `orders` live in the same Spring Modulith app | Spring application event + listener | No broker is needed for modules in the same process to communicate |
| Another module must return an immediate result before the transaction can commit | Direct public API or equivalent coordination | The decision is required before completing the business step |
| The shipping system is an independent, separately deployed application | Integration event over a broker or suitable integration channel | Consumers do not share an `ApplicationContext` |
| Partners need to learn about successfully paid orders | Integration event or webhook with a stable contract | Requires messages interpretable externally |
| Internal reporting data tolerates post-commit delay | Post-commit application event | Eventual consistency inside the application is usually sufficient |
| Transaction state must be immediately consistent within one transaction | Explicit transaction/orchestration design | You cannot assume a broker guarantees atomic commits across all systems |

Integration events enable **temporal decoupling**: the producer does not need to wait for consumers to finish before completing the originating operation. However, they introduce new requirements such as message durability, compatible contracts, duplicate handling, late-arriving messages, and cross-system observability.

~~~mermaid
flowchart LR
    UI[API / UI] --> Orders[orders module]
    Orders --> DB[(Business DB)]
    Orders --> Publisher[ApplicationEventPublisher]
    Publisher --> Local[Internal listeners]
    Publisher --> Ext[Event externalization]
    Ext --> Broker[(Message broker)]
    Broker --> Shipping[Shipping service]
    Broker --> Analytics[Analytics service]
~~~

The diagram highlights the **deployment boundary**: the `orders` module, internal listeners, and the externalizer all belong to the modular monolith; `Shipping service` and `Analytics service` are out-of-process consumers.

## 3. Who Owns the Event and the Data?

An integration event is valuable when emission authority rests with **the module that truly owns the business fact**.

Suppose:

- `orders` owns orders and confirmation status.
- `payments` owns payment transactions.
- `inventory` owns stock and reservations.
- `shipping` lives in an external system and owns the fulfillment lifecycle.

Only `orders` may decide when to publish `OrderConfirmed`. The `payments` module can publish `PaymentCaptured`; receiving `PaymentCaptured` **does not automatically mean** the order is confirmed if `orders` enforces additional rules. The shipping system should not inspect an internal `orders` table to guess order status.

### 3.1. Ownership Boundaries Must Be Reflected in the Contract

| Component | Ownership and Behavior | Data Published Externally |
| --- | --- | --- |
| `orders` | Confirms/cancels orders, enforces order rules | `orderId`, `occurredAt`, selected status or attributes |
| `payments` | Records payment success, failure, or refund | `paymentId`, `orderId`, outcome category |
| `shipping` | Packing, delivery, and tracking workflows | Publishes its own events when shipment status changes |
| `analytics` | Reads events to build projections | Must never directly mutate `orders` source data |

If consumers need more data, the producer must choose between two options: add a **minimal snapshot** to the payload or expose a **stable query API**. Never ship JPA entities, repositories, or objects with lazy associations across a broker.

### 3.2. Domain Events vs. Integration DTOs: Share or Separate?

Two common strategies:

1. **Reuse the same event:** simple when the domain payload is already immutable, stable, free of internals, and external consumers accept its schema.
2. **Separate integration DTOs from domain events:** useful when external schemas need versioning, stable field names, restricted fields, or independent evolution across multiple consumers.

Example internal domain event type:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

Example integration-layer DTO (illustrative, not claiming the framework generates it automatically):

~~~java
package com.example.shop.orders.integration;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmedV1(
    UUID eventId,
    String eventType,
    int schemaVersion,
    UUID orderId,
    Instant occurredAt
) {
    public static OrderConfirmedV1 from(OrderConfirmed source) {
        return new OrderConfirmedV1(
            source.eventId(),
            "orders.confirmed",
            1,
            source.orderId(),
            source.occurredAt()
        );
    }
}
~~~

The `from(...)` method assumes `OrderConfirmed` is imported and an adapter in `orders` is permitted to use both types. The second DTO must not force consumers to know entity mapping details or depend on internal packages. Spring Modulith supports **mapping** before broker dispatch; you can use that capability to decouple the external message representation from the original event object when needed.

## 4. Designing an Integration Event Contract

Once an event leaves the process, its contract becomes the boundary between independently deployable systems. At a minimum, define **semantics, schema, versioning, identifiers, timestamps, routing, and data policies**.

### 4.1. An Illustrative Payload

~~~json
{
  "eventId": "9258cc53-c7c0-4d16-9632-4b090fae69f2",
  "eventType": "orders.confirmed",
  "schemaVersion": 1,
  "aggregateId": "e7a86f12-b8f0-4394-a74c-b99b421830ee",
  "occurredAt": "2026-11-25T08:00:00Z",
  "data": {
    "orderId": "e7a86f12-b8f0-4394-a74c-b99b421830ee",
    "currency": "VND",
    "amountMinor": 420000
  }
}
~~~

This is a **team-designed schema**, not a mandatory default JSON format imposed by Spring Modulith. If you externalize a `record` directly, the default payload depends on the transport's serializer configuration. When using an envelope like the example, write the corresponding mapping/serialization logic.

| Field | Meaning and Notes |
| --- | --- |
| `eventId` | Unique identifier for the event; supports duplicate detection |
| `eventType` | Category of business fact; should be named independently of Java classes |
| `schemaVersion` | Contract version for compatibility control |
| `aggregateId` | Source entity/aggregate identifier used for routing or ordering |
| `occurredAt` | Timestamp when the business fact occurred, typically standardized in UTC |
| `data` | Data genuinely required by consumers under the agreed contract |

You do not have to include every single field; select based on requirements. For instance, `amountMinor` expresses money in the agreed minor unit, avoiding floating-point ambiguity and currency confusion. When supporting multiple currencies, specify units and rounding rules clearly.

### 4.2. Events Must Represent Established Facts

If `orders` publishes `OrderConfirmed` inside a transaction that subsequently rolls back, the shipping system must not receive a message claiming the order was confirmed. Therefore, for critical events, use **transactional event handling** paired with a suitable publication/dispatch persistence mechanism to bind business state to publication.

In Spring Modulith, native externalization relies on transactional listeners working with the event publication registry. Publishing from a `@Transactional` service lays the groundwork for recording the publication in the same business transaction once a durable registry is configured. Exact components and guarantees depend on version, backend, and transport.

### 4.3. Compatibility Across Version Upgrades

For events consumed by external systems, **you cannot always require all consumers to upgrade at the exact same time**. When evolving schemas:

- Adding optional new fields with clear defaults is generally far more compatible than removing or renaming existing fields.
- Changing the meaning of `OrderConfirmed` to "payment received while awaiting stock reservation" is a **semantic** change and may require introducing a new event type.
- Exercise caution when changing data types, date formats, currency units, enum names, or nested JSON structures.
- For breaking changes, introduce a new schema version or event type along with a migration plan.
- If unprocessed publications or broker backlogs still exist, updated consumers may still encounter older schemas.

For example, `orders.confirmed.v1` and `orders.confirmed.v2` can run side by side during a transition window with a clear compatibility plan. Whether version numbers belong in topic names or inside payloads is an architectural choice; agree on the convention with consumers.

### 4.4. Data Protection and Limiting Exposure Scope

Integration events can be copied, retained long-term, and delivered to multiple consumers. Never put emails, street addresses, phone numbers, tokens, sensitive payment data, or full order records onto a broker by default. Publish only strictly necessary fields; consider topic read permissions, transport encryption, retention policies, and data deletion rules.

`eventId` and `traceId` can power observability without logging personal data.

## 5. Event Externalization in Spring Modulith

Spring Modulith provides the ability to **select application events for externalization** to supported transports. Basic usage involves three steps:

1. Add the Spring Modulith dependency matching your broker.
2. Mark which event types are exposed externally, typically with `@Externalized`.
3. Define the target/routing destination and ensure appropriate transport and registry configuration.

### 5.1. Difference Between Internal Publisher and Externalizer

The business producer continues using `ApplicationEventPublisher`. The externalizer is a separate component observing selected events and dispatching them to external infrastructure, so the producer never calls `KafkaTemplate` or `RabbitTemplate` directly for each consumer.

~~~mermaid
sequenceDiagram
    participant API as Client API
    participant Orders as orders service
    participant DB as Business DB
    participant Events as Spring event publisher
    participant Registry as Publication registry
    participant Externalizer as Event externalizer
    participant Broker as Kafka / AMQP
    participant Consumer as External consumer

    API->>Orders: confirm(orderId)
    Orders->>DB: Update order (transaction)
    Orders->>Events: publishEvent(OrderConfirmed)
    Events->>Registry: Record publication (when configured)
    Orders->>DB: Commit
    DB-->>Orders: Commit succeeded
    Events-->>Externalizer: Handle event post-commit
    Externalizer->>Broker: Send integration message
    Broker-->>Externalizer: Transport delivery result
    Externalizer->>Registry: Mark complete on success
    Broker-->>Consumer: Deliver message
    Consumer->>Consumer: Check duplicate and process
~~~

This diagram illustrates the **logical** flow of externalization based on listeners and the registry. Details of broker acknowledgments, callback ordering, resubmission, and transaction commit timing depend on actual configuration. **Publication completion on the producer side does not prove the consumer processed the message successfully.**

### 5.2. Kafka Example

Assume the project uses a Spring Modulith version supporting annotation-based externalization. In Gradle, configure the following illustrative dependencies, letting a Spring Boot-compatible BOM/Dependency Management control versions:

~~~kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-events-kafka")
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
~~~

- `spring-modulith-events-kafka` provides Kafka externalization integration; the application must have valid Kafka configuration.
- `spring-modulith-starter-jdbc` is a registry option using JDBC and appropriate serialization; depending on the project, you may also choose JPA, MongoDB, or another supported backend.
- Manage compatible BOM/versions, datasource, transaction manager, and schema migrations. This snippet does not cover full broker/DB infrastructure or production settings.

Event contract selected for externalization:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.confirmed.v1::#{#this.orderId()}")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

With Kafka, in the `target::key` format, `orders.confirmed.v1` is the logical target typically mapped to a **topic**, and the expression `#{#this.orderId()}` computes the **message key** from the event. Keying by `orderId` helps route events for the same order to the same Kafka partition under a consistent partitioner; **it does not by itself guarantee global ordering across all consuming systems**.

Application Java code publishing the event:

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher events,
                    Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.confirm();
        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
~~~

`OrderRepository`, the `Order` aggregate, and `Clock` configuration are assumed components of the sample project. With Spring Data/JPA, saving the aggregate depends on how the persistence context is managed; the snippet's goal is to show **the event emission point inside the transaction flow**, not to build a standalone runnable application.

Notably, this service only knows `ApplicationEventPublisher` and the business contract—it **knows nothing about Kafka hostnames, consumer topics, or shipping service endpoints**. Externalization dependencies and annotations are kept in the appropriate contract/configuration layer.

### 5.3. Three Steps Performed by the Externalizer

| Step | Question | Typical Mechanism |
| --- | --- | --- |
| **Selection** | Which events are allowed to go external? | `@Externalized` or type-based selection configuration |
| **Mapping** | Send the event object itself or an external DTO? | Mapping to produce appropriate payload, headers, and schema |
| **Routing** | Where should it go and with what key? | Routing target and routing key, broker-dependent |

By default, only appropriately annotated event types within configured packages are externalization candidates. You can customize selection, mapping, and routing via configuration APIs depending on your version. When mapping to an external DTO, **default routing may still evaluate against the original event**; if routing must inspect the mapped payload, configure it according to that version's API.

### 5.4. Brokers and Adapters Are Not Uniform

| Infrastructure | Spring Modulith Artifact | Routing Details to Note |
| --- | --- | --- |
| **Kafka** | `spring-modulith-events-kafka` | Target is the topic; key can serve as Kafka message key |
| **AMQP/RabbitMQ** | `spring-modulith-events-amqp` | Routing key pairs with configured exchanges/bindings |
| **JMS** | `spring-modulith-events-jms` | Target maps to destination; does not support Kafka-style routing keys |
| **Spring Messaging** | `spring-modulith-events-messaging` | Target maps to `MessageChannel`; routing is passed via appropriate metadata |

Available adapters may change across Spring Modulith versions. Do not assume `target` means the same kind of address on every broker. For example, a Kafka topic differs from a RabbitMQ exchange/routing key; whether topics or queues are auto-created belongs to the broker's own configuration.

## 6. Databases, Transactions, and the Event Publication Registry

### 6.1. The Dual-Write Problem

Suppose the business flow must both update an order in the database and send a Kafka message:

~~~text
BEGIN TRANSACTION
UPDATE orders SET status = 'CONFIRMED'
COMMIT
send Kafka "orders.confirmed"
~~~

If the application crashes **after the database commits but before Kafka receives the message**, the order is confirmed yet the shipping system never receives the event. Reversing the order risks the broker receiving the event while the database transaction later rolls back.

This is the **dual-write** problem across two systems with independent transactions. Simply placing `@Transactional` around a method calling both database and broker **does not create a single atomic transaction**. You need an appropriate publication management mechanism.

### 6.2. How Much Does Spring Modulith's Registry Solve?

Spring Modulith's Event Publication Registry persists **publications for transactional event listeners** within the business transaction when a suitable backend is configured. Each listener/target publication tracks its processing state; upon listener success, the registry records completion. On failure, incomplete publications can be inspected and resubmitted via the configured mechanism.

For native listener-based externalization, broker dispatch is structured by Spring Modulith as a transactional listener; the registry helps track and recover failed dispatches.

~~~mermaid
flowchart TD
    A[Business transaction starts] --> B[Mutate data]
    B --> C[Publish application event]
    C --> D[Registry persists publication]
    D --> E{Transaction commits?}
    E -->|No| F[Rollback: do not publish business outcome]
    E -->|Yes| G[Externalizer sends to broker]
    G --> H{Send succeeded?}
    H -->|Yes| I[Mark publication complete]
    H -->|Error| J[Keep state requiring reprocessing]
    J --> K[Appropriate recovery / retry]
    K --> G
~~~

The diagram illustrates the principle. Enlisting registry persistence into the source transaction happens **only when proper transaction and persistence infrastructure is configured**. Detailed states can differ between versions (for example, Spring Modulith 2.x exposes a more explicit publication lifecycle).

### 6.3. A Registry Is Not a Full-Fledged Outbox Engine

A true **transactional outbox** stores the intent to send a message inside the same database transaction, and a dedicated processor reads the outbox and relays messages to the broker with claiming, retries, and concurrency control. The event publication registry handles tracking/recovering listener publications, without automatically providing all coordination and ordering features of a dedicated outbox processor.

Spring Modulith **2.1** adds externalization options backed by outbox solutions such as Namastack Outbox or JobRunr alongside listener-based externalization. When a project requires multi-replica coordination, ordering guarantees, automated retries, and steady dispatch, evaluate your version, adapters, and externalization modes before finalizing the architecture.

| Criterion | Listener + Registry Externalization | Dedicated Outbox |
| --- | --- | --- |
| Records publication alongside source transaction | Yes, when registry is properly configured | Yes, by transactional outbox design |
| Recovers failed publications | Resubmit API/mechanisms per configuration | Typically includes dedicated dispatcher and retry policies |
| Multi-instance coordination | Must be evaluated and designed as needed | Usually a core responsibility of the outbox engine |
| Cross-event ordering | Not globally guaranteed by default | Can be controlled per key/stream if supported by engine |
| Tracks external consumer completion | No | No; consumers still need their own ACKs/offsets and idempotency |

Do not set `spring.modulith.events.externalization.mode: outbox` without a compatible outbox dependency and version; the property only works when the project supplies the corresponding implementation.

### 6.4. When Is a Publication Considered Complete?

For the externalizer, "sent" typically corresponds only to **the transport/adapter completing under its own semantics**, such as the broker acknowledging the publish call. That **does not mean** the consumer has processed the message and committed its data.

Distinguish three moments:

1. **Business committed:** source business state is confirmed in the database.
2. **Broker accepted:** transport successfully published the message per configured guarantees.
3. **Consumer processed:** the receiver handled the message and recorded its own progress.

Each moment can fail independently. Passing trace/event IDs across systems provides end-to-end visibility, without turning three separate transactions into one shared transaction.

## 7. Reliability: Retries, Duplicates, Ordering, and Idempotency

### 7.1. The Same Event Can Be Delivered Multiple Times

Suppose the externalizer sends a message to the broker successfully, then the application crashes before the registry marks completion. When the publication is replayed, the broker may receive **two copies** of the same integration event. This can happen even with well-configured producer retries.

Consumers must never assume end-to-end `exactly-once` just because a broker supports transactions or deduplication. Actual guarantees depend on the producer, broker, consumer, destination database, and external side effects.

### 7.2. Designing Idempotency Around `eventId`

A consumer can store `processed_event_id` with a unique constraint in its own database. Upon receiving the same `eventId` again, the consumer detects that the event was already applied.

~~~sql
CREATE TABLE processed_integration_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Illustrative pseudocode:

~~~text
consume(message):
    validate schema / event type / version
    begin transaction
      insert processed_event_id (unique)
      if ID already exists:
          skip duplicate business update
      if ID is new:
          apply local changes per contract
    commit
    acknowledge message/offset per consumer mechanism
~~~

The ID check and data update should be coordinated **atomically within the consumer's transaction** whenever possible. If the consumer calls an external API before marking completion, a retry could still invoke that API again; in that case, use provider idempotency keys or a compensation/reconciliation workflow.

### 7.3. Per-Aggregate Ordering

For a single order, `OrderConfirmed` might be published followed by `OrderCancelled`. With multiple producer instances, retries, or multiple partitions, receivers can observe a different order than expected without an explicit strategy.

- In Kafka, choosing a consistent key by `orderId` groups messages for the same order into one partition assuming a consistent producer/partitioner.
- Preserving order **within one partition** does not guarantee ordering across topics, partitions, or abnormal recovery paths.
- Add `aggregateVersion` or a sequence number if consumers must detect stale or late-arriving events.
- Design the consumer's state machine to reject invalid transitions rather than blindly applying events in arrival order.
- When strict legal/business ordering is required, evaluate outbox designs with key-based dispatching.

Example schema addition:

~~~json
{
  "eventId": "ccb7cb1d-78f4-4660-bb1e-a58d82080677",
  "eventType": "orders.cancelled",
  "aggregateId": "e7a86f12-b8f0-4394-a74c-b99b421830ee",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-25T08:35:00Z"
}
~~~

`aggregateVersion` must be generated by a domain model defining a reliable sequence; never derive it from timestamps when concurrent operations can occur.

### 7.4. Error Classification and Handling Policies

| Scenario | Recommended Behavior |
| --- | --- |
| Broker temporarily unavailable | Keep publication/outbox incomplete; retry with backoff and attempt limit |
| Producer restarts after commit | Recover valid publications using the selected registry/outbox mechanism |
| Duplicate message reaches consumer | Deduplicate by ID and apply idempotent business logic |
| Consumer receives incompatible schema | Route to error queue/DLQ or quarantine for investigation; avoid infinite retries |
| Late or out-of-order event | Use versions/state machine and stale-event handling policies |
| External service succeeded but response was lost | Design idempotency keys/reconciliation; never blindly assume the request never ran |
| One consumer fails while another succeeds | Each consumer tracks status and recovers independently |

**Retries should have limits, backoff, and observability**, because endlessly retrying an event with a bad schema or invalid data can congest the system. A dead-letter queue is a useful tool at the broker/consumer layer under clear operational policies, not an automatic built-in feature of `ApplicationEventPublisher`.

## 8. Example: Journey of an Order Confirmation Event

### 8.1. Designing the Complete Flow

Suppose a Spring Modulith application has `orders`, `notifications`, and `reporting`; an independent `shipping-service` runs separately.

**Step 1 — Define the business fact.** `orders` emits `OrderConfirmed` only after order confirmation rules pass.

**Step 2 — Design the internal event.** Immutable `OrderConfirmed(eventId, orderId, occurredAt)` living in the appropriate API/named interface of `orders`.

**Step 3 — Choose internal consumers.** `notifications` handles email via a post-commit listener; `reporting` updates its own projection.

**Step 4 — Select the integration event.** `shipping-service` needs to be notified when an order is ready for shipment creation. Evaluate whether `OrderConfirmed` is semantically accurate; if shipping only begins after packing, define a distinct event such as `OrderReadyForShipment`.

**Step 5 — Configure externalization.** Select meaningful events, configure topic/target, routing key, and serializer; use a durable registry or outbox matching requirements.

**Step 6 — Implement the consumer.** The consumer trusts only the public contract, checks version and duplicates, applies its own state machine, and commits progress only after saving needed changes.

**Step 7 — Test failure scenarios.** Pause the broker, restart the producer, resend old events, and inject errors into the consumer to verify recovery.

~~~mermaid
flowchart TB
    subgraph App[Spring Modulith - shop application]
      Orders[orders] --> Pub[ApplicationEventPublisher]
      Pub --> Notify[notifications listener]
      Pub --> Report[reporting listener]
      Pub --> Ext[Externalization adapter]
      Ext -. publication .-> Reg[(Registry / outbox)]
    end
    Ext --> Broker[(orders.confirmed.v1 topic)]
    Broker --> Ship[shipping-service]
    Ship --> ShipDB[(Shipping DB)]
~~~

### 8.2. Never Equate Distinct Outcomes

After the confirm-order API returns HTTP `200` or `202` per its contract, you can only conclude what **the API promised to guarantee**. If it guarantees that the confirmation transaction committed, you cannot infer from that alone that the email was sent, the broker accepted the message, or the shipping service created a shipment.

An operational dashboard might display separate statuses:

| System | Question to Answer | Data Source |
| --- | --- | --- |
| `orders` | Is the order confirmed? | `orders` business database |
| Externalizer | Was the event sent to the broker? | Registry/outbox and transport telemetry |
| Broker | How many messages are queued? | Topic/queue metadata and broker metrics |
| `shipping-service` | Has the shipment request been created? | Shipping database and consumer progress |
| `notifications` | Was the email sent, or does it need retry? | Notifications data and processing status |

Separating statuses by ownership supports operations and incident triage when part of the system is slow or failing.

## 9. Testing Integration Events at the Right Level

### 9.1. Testing the Business Publisher

When invoking `OrderManagement.confirm(orderId)` with valid data, verify:

- The order transitions to a valid state.
- `OrderConfirmed` is published at the right point in the flow.
- `eventId` is non-null, and `orderId` and `occurredAt` match the contract.
- When confirmation fails or the transaction rolls back, no post-commit externalization occurs for a non-existent outcome.

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to test module-scoped event publication. These verify **that the publisher emitted the event**, without replacing real tests against a broker and registry.

### 9.2. Testing Externalization

In integration tests using real Kafka/RabbitMQ or an equivalent test environment, verify:

1. Eligible events are selected for externalization.
2. Unselected events **are not published externally**.
3. Topic/target and key are computed accurately per aggregate.
4. Payload matches the schema and version expected by consuming contracts.
5. When the source transaction rolls back, no valid message is dispatched.
6. When the broker is temporarily down, publications are recorded/recovered as configured.
7. Once redelivered successfully, publications do not remain stuck in error state.

For `@Externalized`, a unit test inspecting the Java annotation checks only its presence; **integration tests with real configuration** prove wiring, transactions, serialization, and transport work together.

### 9.3. Testing the Consumer

Include at least these cases:

| Case | Expected Result |
| --- | --- |
| Receive valid event for the first time | Creates or updates local data accurately |
| Receive the same `eventId` again | Does not duplicate side effects |
| Receive event with unsupported `schemaVersion` | Follows error classification policy; does not corrupt data |
| Receive `OrderCancelled` before `OrderConfirmed` | Does not perform invalid state transitions; follows state machine |
| Consumer DB commit fails | Broker/consumer mechanism re-delivers instead of falsely acknowledging completion |
| External API succeeds but response is lost | Does not duplicate action if external side supports idempotency |

For systems with strict ordering or high throughput requirements, test across multiple partitions, multiple consumer instances, and resubmission bursts during recovery.

### 9.4. Verifying Module Architecture

Internal modules must still respect Spring Modulith boundaries even when externalization is used:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check catches invalid source dependencies under the module model; it **does not guarantee** message delivery or idempotency in out-of-process consumers.

## 10. Observing and Operating Integration Event Flows

Because integration events cross network and database boundaries, observe each stage separately. Design operational questions up front:

- When was an event emitted by the business logic, and did it commit?
- Which publications are incomplete, and how many retries have occurred?
- What was the last externalizer error and for which target?
- How large is the broker backlog; are there producer timeouts or publish failures?
- How long do consumers take to process events, and why is lag growing?
- Which events were skipped due to duplicates or incompatible schemas?

### 10.1. Suggested Log/Trace Fields

~~~json
{
  "eventId": "9258cc53-c7c0-4d16-9632-4b090fae69f2",
  "eventType": "orders.confirmed",
  "aggregateId": "e7a86f12-b8f0-4394-a74c-b99b421830ee",
  "module": "orders",
  "externalTarget": "orders.confirmed.v1",
  "publicationStatus": "pending",
  "attempt": 2
}
~~~

These field/log names are observability suggestions, **not a mandatory schema or fixed status vocabulary** from Spring Modulith. Do not log full payloads containing personal or confidential data. Add correlation IDs or distributed trace IDs to connect originating requests with events and consumers.

### 10.2. Useful Metrics

| Metric | Description |
| --- | --- |
| `event_publications_pending` | Number of publications awaiting processing |
| `event_publication_failures_total` | Total failed externalization attempts |
| `event_externalization_latency` | Time from commit to broker acceptance, where measurable |
| `consumer_lag` | Consumer lag per broker semantics |
| `consumer_duplicate_total` | Duplicate messages detected by the consumer |
| `consumer_processing_latency` | Processing duration per message on the consumer |

These are **suggested metric names** for building dashboards, not a claim that Spring Modulith emits these exact names automatically. For completed registries retaining long history, plan archiving and cleanup policies so publication tables do not grow unbounded.

## 11. Common Misconceptions

### "Using `ApplicationEventPublisher` automatically sends events to Kafka"

False. Spring's publisher operates inside the application. Sending externally requires externalization dependencies, event selection, a broker adapter, connection configuration, and publication management.

### "Every domain event should become an integration event"

False. Many domain events exist solely for internal handling. Over-exposing them couples external systems to internal model details, increases data-leakage risk, and complicates versioning. Select events based on consumer needs and business ownership.

### "Persisting publications guarantees consumers process events exactly once"

False. The registry tracks publishing/dispatch work on the source application side; consumers still need their own state, offsets/ACKs, and idempotency. Duplicates can still arise from retries or lost acknowledgments.

### "`@Transactional` makes the database and Kafka commit atomically"

False. Standard transactions protect resources managed by the configured transaction manager. Coordinating database and broker requires an appropriate publication architecture; never assume two independent resources commit atomically.

### "Messages arriving at Kafka in order mean consumers everywhere receive them in order"

False. Ordering must be stated in terms of topics/partitions/keys, concurrency, retries, and consumer state machines. You cannot infer global ordering solely from setting a Kafka key.

### "Spring Modulith Registry is a production outbox engine for every requirement"

Do not assume this by default. The registry tracks publications and aids recovery; requirements such as multi-instance orchestration, strict ordering, claiming, and complex dispatch policies must be evaluated separately. Spring Modulith 2.1 offers outbox integrations, depending on the backend and configuration used.

### "An integration event is just renaming a DTO and sending JSON"

False. An integration event encompasses **business semantics**, ownership, compatible contracts, transactions, routing, and error-handling policies. Valid JSON syntax alone is not enough for receivers to interpret messages accurately.

## 12. Practice Exercise and Completion Criteria

**Problem:** A Spring Modulith application has `orders`, `billing`, and `notifications` modules. When `orders` confirms an order, a standalone `logistics` system must create a shipment. Some events were lost when Kafka briefly went down; some shipments were created twice after retries.

### 12.1. Implementation Requirements

1. Determine which module owns emitting the order confirmation event and the business conditions making it valid.
2. Design the `orders.confirmed.v1` integration event contract with `eventId`, `orderId`, `occurredAt`, and any other required fields.
3. Configure Spring Modulith to externalize the right event to a Kafka topic keyed by `orderId`.
4. Configure a durable registry or appropriate outbox to manage events not yet successfully dispatched.
5. Build a logistics consumer that records `eventId` and prevents creating multiple shipments for the same order upon redelivery.
6. Write test cases: transaction rollback, broker outage, event replay, duplicate event, consumer restart.
7. Observe incomplete publications and consumer lag using appropriate logs and metrics.

### 12.2. Acceptance Checklist

- [ ] Events are emitted only when the originating business rules are genuinely satisfied.
- [ ] Externalized events carry clear semantics and stable schemas for external consumers.
- [ ] The producer does not depend directly on consumer implementations or private endpoints.
- [ ] Publications are protected when the source transaction commits while the broker is temporarily unavailable.
- [ ] Consumers handle redelivery safely and define policies for invalid events and incompatible schemas.
- [ ] Routing/keys/ordering are specified consistently with transport guarantees.
- [ ] Tests verify commit, rollback, failed dispatch, replay, and duplicate scenarios.
- [ ] In-flight incomplete events can be monitored without manually inspecting database tables one by one.

### 12.3. Self-Check Questions

1. What is the biggest difference between an internal domain event and an integration event?
2. Why should you avoid automatically externalizing every application event in a Spring Modulith app?
3. How does `@Externalized("orders.confirmed.v1::#{#this.orderId()}")` express target and routing key for Kafka?
4. Why does the publication registry not prove an external consumer has finished processing?
5. What can happen if the broker accepts a message but the producer crashes before marking completion?
6. Why must event IDs be paired with a unique constraint or concurrency-safe idempotency strategy?
7. When should you separate an integration DTO from a domain event?
8. What consequences can follow from changing an event's meaning even while keeping its schema unchanged?
9. How does listener-based externalization differ from a dedicated outbox engine?
10. Which signals indicate that the producer is operating normally while a consumer is falling behind?

## 13. References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners, publication registry, event externalization, backends/adapters, and operational considerations.
- [Spring Modulith API — `@Externalized`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/Externalized.html): annotation for externalizing events to external infrastructure.
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): configuration properties for the event registry and externalization in the current reference documentation.

From an architectural viewpoint, **an integration event is a contract that crosses deployment boundaries**. Spring Modulith helps select and externalize application events, yet flow quality still depends on defining accurate business facts, persisting publications aligned with transactions, designing versioning, handling duplicates, recovering from errors, and monitoring both producers and consumers.
