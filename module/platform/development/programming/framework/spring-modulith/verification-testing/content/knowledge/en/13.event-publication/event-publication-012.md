# Distinguishing Internal Events from Integration Events

## 1. Two Event Types, Two Commitment Scopes

In Spring Modulith, an application can be organized into application modules such as `orders`, `inventory`, and `notifications`. When an order is confirmed, `orders` publishes an `OrderConfirmed` business event. The `inventory` module in the **same application** listens to reserve stock. Simultaneously, a shipping system **in a separate process** also needs to know the order is confirmed to schedule delivery.

These two needs look similar—both want to hear "the order was confirmed"—yet they carry very different constraints:

- **Internal event:** a business or application message exchanged **within the application boundary**; in Spring Modulith, typically a Java object published via `ApplicationEventPublisher` and handled by `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener`.
- **Integration event:** a message published **across process/system boundaries** to independently deployed consumers; it has an over-the-wire contract covering event name, version, payload structure, routing, timing, and semantics.

**An internal event does not automatically become an integration event just because multiple modules listen to it.** Conversely, an integration event does not have to be a Java class with Spring annotations. In Spring Modulith, an internal event can be **selected and transformed** into a public message via event externalization.

### Visual Example

~~~text
Spring Modulith Application: Shop
┌─────────────────────────────────────────────────────────────┐
│ orders                                                      │
│   OrderService.confirm(orderId)                             │
│      └── publishEvent(OrderConfirmed)                       │
│                  │                                          │
│                  ├── inventory.StockListener                │
│                  │       (internal event, same application) │
│                  │                                          │
│                  └── outbound.Externalization               │
│                          └── OrderConfirmedMessageV1       │
└────────────────────────────────┬────────────────────────────┘
                                 │  Broker: sales.orders.v1
                                 ▼
                        Separate Shipping Service
                        (integration event consumer)
~~~

This lesson belongs to the **Event publication** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. Because the module emphasizes verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events/databases, and CI quality gates, we will not merely compare concepts—we will also write checks for **both sides of the boundary**.

### Learning Objectives

After this lesson, you can:

1. Distinguish internal events from integration events by recipient, contract, lifetime, protocol, and compatibility requirements.
2. Explain why the same business fact can have **two representations**: an in-JVM domain event and an external message contract.
3. Design an internal-to-integration translation layer without coupling business modules to Kafka/RabbitMQ.
4. Identify the limits of transactions, the Event Publication Registry, broker acks, and retry mechanisms.
5. Write `@ApplicationModuleTest` tests for source events, contract tests for payloads/routing, and integration tests for brokers.
6. Combine `ApplicationModules.verify()` with CI quality gates to prevent invalid dependencies and incompatible message changes.

## 2. Detailed Comparison Table

| Criterion | Internal event | Integration event |
| --- | --- | --- |
| **Boundary** | Within one application or application modules in the same deployment. | Across independently deployed applications, processes, services, or organizations. |
| **Contract owner** | Primarily modules in the same repository/release cycle. | Producer and consumers may belong to different teams and release cadences. |
| **Representation** | Typically a Java `record`/POJO. | JSON, Avro, Protobuf, or an agreed format over broker/transport. |
| **Compatibility level** | Can evolve and update modules together in the same version after running tests. | Must preserve backward/forward compatibility or follow a version/migration strategy. |
| **Delivery** | Spring `ApplicationEventPublisher` and listeners in `ApplicationContext`. | Kafka, AMQP, JMS, webhooks, or an out-of-process message transport. |
| **Transaction** | Can execute synchronously or across transaction phases. | Usually emitted after commit; broker send and consumer DB do not share one transaction. |
| **Retry** | Depends on listener type and Event Publication Registry/config. | Depends on externalization adapter, broker, consumer, and separate retry policies. |
| **Idempotency** | Important with async/republication. | Almost mandatory when redeliveries or multiple replicas exist. |
| **Ordering** | Depends on sync/async execution and transactions. | Depends on keys, partitions, broker, consumers, and retries. |
| **Security** | Scoped by code/module boundaries, though data protection still applies. | Requires ACLs, transport encryption, topic authorization, retention, and outbound data filtering. |
| **Primary tests** | `PublishedEvents`, `@ApplicationModuleTest`, listener integration tests. | Contract/schema tests, routing/serializer tests, broker integration, and consumer tests. |

**Do not assume "internal = unreliable" and "integration = durable."** An internal event with transactional listeners and a persistent publication registry can recover after failures; a fire-and-forget HTTP integration event can easily be lost. Durability depends on **design and configuration**, not just the event label.

## 3. Distinguishing Domain Events, Application Events, and Integration Events

Three terms are often used interchangeably:

- **Domain event** expresses a fact that occurred in the business domain, such as `OrderConfirmed`. This is a Domain-Driven Design concept, not tied specifically to Spring.
- **Application event** is an application-level event distribution mechanism. A domain event can be published via Spring's `ApplicationEventPublisher`, though application events can also carry non-domain signals such as cache refresh requests.
- **Integration event** is a message contract for external systems, typically derived from a confirmed, committed business fact.

Classification examples:

| Event name | Appropriate scope | Explanation |
| --- | --- | --- |
| `OrderConfirmed` | Internal domain event | Used between `orders` and `inventory` inside Shop. |
| `RecalculateOrderProjection` | Internal application event | Requests updating an internal projection; not necessarily a public business fact. |
| `OrderConfirmedMessageV1` | Integration event contract | Public notification for the shipping service over a broker. |
| `PaymentCapturedMessageV1` from payment provider | Incoming integration event | Received by Shop from an external system; must be validated and translated into internal actions. |

A **command** like `ReserveStock` requests work, whereas an **event** like `StockReserved` states that work occurred. Never rename a command into an event just to use annotations: names and semantics must reflect business facts. In integration, this distinction matters because consumers must know whether they can reject a request and whether duplicates can arrive.

## 4. Same Business Fact: Why Two Payloads?

Internal events can include details useful to modules released alongside the application; integration events should be **minimal, stable public contracts that do not leak internal models**.

Suppose the source defines:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt,
        BigDecimal payableAmount,
        String currency,
        int orderVersion
) {}
~~~

The `inventory` module cares about `orderId` and `orderVersion`. The external shipping system only needs the following committed facts:

~~~json
{
  "schemaVersion": 1,
  "eventType": "sales.order-confirmed",
  "eventId": "d35dbff8-c269-41da-89e6-fc5e639c17e1",
  "orderId": "be3b1ac3-2d14-4c08-a6cb-a6ce1547eae5",
  "confirmedAt": "2026-11-26T03:30:00Z",
  "orderVersion": 4
}
~~~

This JSON is illustrative. If the recipient does not need `payableAmount` and `currency`, do not include them in the contract "for convenience." If shipping later needs cash-on-delivery amounts, design a controlled contract change clarifying whether taxes/fees are included.

### 4.1. Which Identifiers Need to Be Stable?

Distinguish carefully:

- `orderId`: business entity identifier, which can appear across many events in an order's lifecycle.
- `eventId`: identifier of **one business fact**; when the same message is redelivered, this value **must not change**.
- `orderVersion`: aggregate version number if systems need to detect out-of-order events.
- `publicationId`: identifier of **one delivery to a target listener** inside Spring Modulith's Event Publication Registry; does not replace the public `eventId`.
- Broker offset/message ID: assigned by transport infrastructure; usually not a business key for consumer deduplication.

One internal event can produce multiple target publications: e.g., to `inventory`, `notifications`, and the externalizer. Thus, **counting registry publications does not equal counting how many times the producer called `publishEvent`**.

### 4.2. Why Not Send the JPA Entity Directly?

Sending `OrderEntity` to a broker can:

1. Expose unnecessary or sensitive fields.
2. Fail serializing lazy-loaded associations or proxies.
3. Couple consumers to the producer's package names, database schema, and framework.
4. Turn internal refactors into breaking external contract changes.
5. Cause newer classes/entities to become incompatible with older queued messages during replay.

An immutable public DTO containing only approved fields is far easier to test. **Message contracts must be independent of JPA details**, even when the source event is published via Spring.

## 5. Spring Modulith Architecture Example: orders, inventory, and outbound

Assume `ShopApplication` is in `com.example.shop`; under default detection, direct sub-packages are application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── internal
│   │   ├── OrderEntity.java
│   │   └── OrderRepository.java
│   └── events
│       ├── OrderConfirmed.java
│       └── package-info.java
├── inventory
│   ├── OrderConfirmationListener.java
│   └── package-info.java
└── outbound
    ├── OrderMessageExternalization.java
    ├── package-info.java
    └── contract
        └── OrderConfirmedMessageV1.java
~~~

### 5.1. Exposing the Right Internal Event API

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

File `outbound/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.outbound;
~~~

Both `inventory` and `outbound` may depend only on the `orders :: events` named interface, never importing `orders.internal.OrderRepository`. The `outbound` module is an **integration adapter**; it knows broker contracts, while `orders`'s core knows nothing about Kafka or RabbitMQ.

### 5.2. Source Module Publishes a Domain Event After State Transition

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderConfirmed;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.NoSuchElementException;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findByIdForUpdate(orderId)
                .orElseThrow(() -> new NoSuchElementException(
                        "Order not found"));

        if (!order.confirmIfPending()) {
            return; // No new state transition.
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                Instant.now(),
                order.getPayableAmount(),
                order.getCurrency(),
                order.getVersion()));
    }
}
~~~

This example focuses intentionally on events. `OrderRepository` provides an appropriate locking read method (e.g., `@Lock(PESSIMISTIC_WRITE)` with JPA); `OrderEntity` exposes `confirmIfPending()`, `getPayableAmount()`, `getCurrency()`, and `getVersion()`. Implement those entity/repository classes and schemas in a real project.

A `@Transactional` service calls `publishEvent` **inside the transaction**, yet a `@TransactionalEventListener(AFTER_COMMIT)` runs only upon successful commit. If the source transaction rolls back, after-commit callbacks are not triggered. `PublishedEvents` can still observe the publish call that occurred before rollback; do not confuse the two.

If `orderVersion` is a `@Version` field incremented by JPA during flush/commit, be careful: reading it before flush may not reflect the final version. When versions are part of a contract, clearly define version generation, flushing, and transaction tests so wrong sequence numbers are never emitted. You can maintain an explicit domain sequence or emit from confirmed state depending on your data model.

### 5.3. Receiving Module Within the Same Application

File `inventory/OrderConfirmationListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {

    private final StockReservationService reservations;

    OrderConfirmationListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        reservations.reserveOnce(event.eventId(), event.orderId());
    }
}
~~~

`StockReservationService` is an internal bean of `inventory` to be implemented. `@ApplicationModuleListener` provides transactional event listener, asynchronous execution, and new-transaction semantics via Spring Modulith.

The listener receives the **internal Java object** `OrderConfirmed`, without reading Kafka, parsing JSON schemas, or knowing about `OrderConfirmedMessageV1`. Reprocessing can occur if a publication remains incomplete; therefore `reserveOnce` must enforce durable idempotency.

## 6. Creating Integration Events via an Adapter Instead of Modifying Business Core

Define the public message DTO in `outbound/contract/OrderConfirmedMessageV1.java`:

~~~java
package com.example.shop.outbound.contract;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmedMessageV1(
        int schemaVersion,
        String eventType,
        UUID eventId,
        UUID orderId,
        Instant confirmedAt,
        int orderVersion
) {}
~~~

The external DTO **intentionally omits** monetary amounts and currency from the internal event. It reflects the exact contract required by the shipping service.

### 6.1. Configuring Externalization

Spring Modulith provides `EventExternalizationConfiguration` to select events for externalization, map them to public payloads, and route to brokers. The pattern below uses Java configuration instead of placing `@Externalized` directly on the domain event:

~~~java
package com.example.shop.outbound;

import com.example.shop.orders.events.OrderConfirmed;
import com.example.shop.outbound.contract.OrderConfirmedMessageV1;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;
import org.springframework.modulith.events.RoutingTarget;

import java.util.Map;

@Configuration(proxyBeanMethods = false)
class OrderMessageExternalization {

    @Bean
    EventExternalizationConfiguration externalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
                .select(event -> event instanceof OrderConfirmed)
                .mapping(OrderConfirmed.class, event ->
                        new OrderConfirmedMessageV1(
                                1,
                                "sales.order-confirmed",
                                event.eventId(),
                                event.orderId(),
                                event.confirmedAt(),
                                event.orderVersion()))
                .route(OrderConfirmed.class, event ->
                        RoutingTarget.forTarget("sales.orders.v1")
                                .andKey(event.orderId().toString()))
                .headers(OrderConfirmed.class, event -> Map.of(
                        "eventType", "sales.order-confirmed",
                        "schemaVersion", "1",
                        "eventId", event.eventId().toString()))
                .build();
    }
}
~~~

This is an example of **one externalization configuration bean**. Do not simultaneously declare another bean selecting/sending the same event without understanding how configurations merge, to avoid duplicate messages or incorrect selection.

Points to test:

- `select`: only `OrderConfirmed` leaves the app, not every internal event.
- `mapping`: maps to `OrderConfirmedMessageV1`, excluding `payableAmount` and `currency`.
- `route`: logical target `sales.orders.v1` and routing key `orderId`; with Kafka, target is typically the topic and key governs partitioning.
- `headers`: supplies type, version, and `eventId` for consumers, logging, and tracing.

Exact configuration methods and features depend on your Spring Modulith version. Verify against your project's dependencies before adapting this into production code.

### 6.2. Can You Select with @Externalized Instead?

Yes. If the team accepts placing an integration annotation on the event type, Spring Modulith provides `@Externalized` to opt in:

~~~java
@Externalized("sales.orders.v1")
public record OrderConfirmed(/* fields */) {}
~~~

When you want to keep infrastructure annotations out of the domain layer, use programmatic selection as in Section 6.1. The two approaches have **trade-offs**:

| Selection style | Advantages | Disadvantages |
| --- | --- | --- |
| `@Externalized` on event | Immediately obvious which events go external. | Domain event carries externalization annotations; contract changes/refactors require care. |
| Selector in adapter | Decouples infrastructure, easy to enforce an external-event allowlist. | Needs tests to avoid forgetting new events; configuration is centralized elsewhere. |

Note that `@Externalized` marks **the event type to externalize**; it does not define a stable JSON contract or version migration automatically. Without mapping, the adapter may serialize the original Java event directly—sometimes acceptable, though usually worth evaluating before treating it as a long-term public API.

### 6.3. Why Not Manually Publish Two Events?

A tempting anti-pattern:

~~~java
publisher.publishEvent(new OrderConfirmed(...));
kafkaTemplate.send("sales.orders.v1", jsonPayload);
~~~

If Kafka send runs **inside the database transaction**, the broker may receive the message before the DB rolls back. Meanwhile, the source use case becomes tightly coupled to Kafka and serializers.

An even worse pattern is publishing both `OrderConfirmed` and `OrderConfirmedMessageV1` as two separate Spring events without clarifying for listeners: this creates two notification paths, extra publications, and ID synchronization headaches.

Instead, keep **one business fact** at the source and an **explicit adapter** translating/externalizing after commit with appropriate persistence and recovery.

## 7. Transaction Boundaries: Internal Events Are Not Broker Messages

### 7.1. Event Published Inside a Transaction That Rolls Back

~~~java
var transaction = new TransactionTemplate(transactionManager);

transaction.executeWithoutResult(status -> {
    publisher.publishEvent(new OrderConfirmed(
            eventId, orderId, Instant.now(), amount, "VND", 1));
    status.setRollbackOnly();
});
~~~

`publishEvent` was invoked, so `PublishedEvents` can observe the event. However:

- `@TransactionalEventListener(AFTER_COMMIT)` is not triggered.
- `@ApplicationModuleListener` does not execute on the after-commit path.
- After-commit externalization adapters **do not send a broker message** for that rolled-back transaction.
- Publication Registry entries persisted in the same source transaction (when properly configured) also roll back.

This **differs** from a synchronous `@EventListener` performing side effects immediately at publish time: HTTP/email calls in a synchronous listener can occur **before** rollback and are not undone by database rollback.

### 7.2. Source Committed Yet Broker Unavailable

If `orders`'s transaction commits yet the externalizer cannot reach the broker:

- The order **still exists**.
- The message was likely not accepted by the broker.
- With persistent Event Publication Registry, the externalizer publication stays **incomplete** for observation and reprocessing.
- Apply a resubmission policy based on age, error, attempt count, and deployment topology; never re-call `OrderService.confirm(orderId)` to "resend."

**Never infer broker delivery from source transaction status.** Producer DB commit and broker ack are two separate technical milestones.

### 7.3. Broker Received the Message, Consumer Has Not Processed Yet

Broker acknowledgment allows the externalizer to mark the publication completed, yet the consumer may still:

- Not have read the message due to lag.
- Read it yet fail parsing the schema version.
- Read it successfully and then roll back its own consumer DB transaction.
- Time out after performing an external side effect.

That is why we separate:

| Milestone | Evidence confirmed | Not yet confirmed |
| --- | --- | --- |
| `PublishedEvents` sees `OrderConfirmed` | Source code emitted the internal event. | Commit, broker send, consumer effect. |
| Registry stores publication to externalizer | Post-commit delivery attempt is tracked. | Broker acceptance. |
| Externalizer completed | Adapter send succeeded per client/ack mechanism. | Consumer business processing. |
| Consumer reads record | Message reached the consumer. | Side effect committed; duplicate-free execution. |
| Consumer saves marker + side effect in tx | DB effects committed in that transaction. | All external non-DB side effects are exactly once. |

### 7.4. Sent Successfully Yet Ack Lost

1. Broker receives `OrderConfirmedMessageV1`.
2. Application fails to record completion (crash or lost ack).
3. Registry retains an incomplete publication.
4. Recovery resends the same message.
5. Broker/consumer may see **two copies of the same `eventId`**.

This is why integration consumers must be idempotent. An internal event never leaving the JVM can still be re-invoked when the publication registry recovers; across a broker, network errors, offsets, replays, and multiple replicas add further duplication paths.

## 8. Integration Contracts and Versioning Strategies

### 8.1. A Contract Is More Than a JSON Schema

A complete integration event contract should define:

| Property | Question to answer |
| --- | --- |
| Event name | What business meaning does `sales.order-confirmed` carry? |
| Emission condition | Only after the order commits in `CONFIRMED` status? |
| Schema version | How do consumers distinguish `v1` and `v2`? |
| IDs | `eventId` for deduplication; `orderId` for correlation; `orderVersion` for out-of-order detection? |
| Timestamps | Is `confirmedAt` UTC or local; what meaning and precision? |
| Target/key | Topic, routing key, partitioned by order or by event? |
| Required fields | Are nulls, missing fields, or defaults allowed? |
| Delivery | Can messages repeat, arrive late, arrive out of order; what is the replay policy? |
| Security | Are PII, tenant IDs, or restricted fields included? |
| Retention | How long do messages stay in the broker, and how might consumers replay them? |

**Never change a field's meaning while keeping the schema identical.** For example, changing `confirmedAt` from when the order was confirmed to when the message was sent to Kafka corrupts consumer SLA calculations even though JSON still parses.

### 8.2. Evaluating Changes

| Change | Risk | Verification action |
| --- | --- | --- |
| Add optional field `deliveryZone` | Possibly safe for consumers ignoring unknown fields. | Consumer compatibility tests and defaults. |
| Add required field with no default | Usually breaking. | Bump version, migrate, or provide fallback. |
| Change `orderId` from UUID string to integer | Breaking. | Version contract / managed dual-read. |
| Rename topic `sales.orders.v1` | Routing-breaking. | Broker subscriptions/ACLs and migration. |
| Change Kafka key from `orderId` to `eventId` | May break per-aggregate ordering. | Test partitioning/ordering assumptions. |
| Rename internal Java packages while keeping DTO and wire format | Potentially safe. | Serialization/broker contract tests. |
| Change `confirmedAt` from UTC to local time | Semantically breaking. | Golden fixtures, timezone tests. |
| Enable replay policies on broker | Consumers may receive more duplicates. | Idempotency tests. |

"Adding a field is always backward-compatible" is missing a qualifier: many consumers enforce strict schemas or reject unknown fields. Compatibility must be verified against actual serializers, schema registries, and consumers.

### 8.3. How V1 and V2 Coexist

A system can:

- Keep **one topic**, carry `schemaVersion` in the payload, and let consumers support multiple versions.
- Create **topics per major version**, e.g., `sales.orders.v1` and `sales.orders.v2`, and migrate consumers gradually.
- Use a schema registry if supported by stack and architecture, enforcing backward/forward/transitive compatibility.

There is no single universal choice. However, if dual-publishing the same business fact to two topics, consumers subscribed to both can process duplicates. Keep **`eventId` stable across equivalent representations** and define explicit deduplication and migration rules.

## 9. Incoming Integration Events: The Reverse Direction Needs Boundaries Too

An external system may publish `PaymentCapturedMessageV1` to a broker; the `payments` module inside Shop needs to react. Never let an inbound adapter take raw JSON and directly mutate `OrderEntity` or fire a random Spring event pretending an internal transaction already committed.

Appropriate flow:

~~~mermaid
flowchart LR
    A["Payment provider / broker"] --> B["Inbound adapter"]
    B --> C["Validate schema, auth, idempotency"]
    C --> D["payments application service"]
    D --> E["Transaction: persist outcome"]
    E --> F["publishEvent(PaymentRecorded)"]
    F --> G["Internal post-commit listeners"]
~~~

An **incoming integration event** is data crossing from outside the trust boundary. The adapter must:

1. Verify authentication/origin and permissions per broker/transport.
2. Validate schema version, event type, IDs, and business values.
3. Deduplicate duplicate deliveries using a durable key.
4. Invoke a public application service or command handler rather than reaching into another module's internals.
5. Commit data and the idempotency marker in an appropriate transaction.
6. If needed, publish a **new internal event** expressing the business fact confirmed inside Shop.

Example inbound handler at the integration layer (abbreviated snippet):

~~~java
@Service
class PaymentCapturedInboundAdapter {

    private final PaymentApplicationService payments;

    PaymentCapturedInboundAdapter(PaymentApplicationService payments) {
        this.payments = payments;
    }

    public void onMessage(PaymentCapturedMessageV1 message) {
        if (message.schemaVersion() != 1) {
            throw new UnsupportedMessageVersionException(
                    message.schemaVersion());
        }

        payments.recordExternalCapture(
                message.eventId(), message.orderId(), message.amount());
    }
}
~~~

`PaymentApplicationService.recordExternalCapture(...)` must manage its own transaction, persist the deduplication marker, and validate permissions/business rules. `PaymentCapturedMessageV1` and the exception are contract/types to implement; this snippet is not runnable standalone.

An external "payment captured" event does not automatically mean the internal application "completed the order": verification, fraud checks, or reconciliation may still apply.

## 10. Testing Internal Events with @ApplicationModuleTest

In the `orders` module, tests prioritize **source behavior**: each confirmation transition emits exactly one `OrderConfirmed` with the right internal payload.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderConfirmed;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderConfirmedPublicationTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    @Test
    void confirmsOrderAndPublishesInternalEvent(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        repository.saveAndFlush(
                new OrderEntity(id, new BigDecimal("129900"), "VND"));

        orders.confirm(id);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, id))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.confirmedAt()).isNotNull();
                    assertThat(event.currency()).isEqualTo("VND");
                });
    }

    @Test
    void repeatedConfirmationDoesNotPublishAgain(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        repository.saveAndFlush(
                new OrderEntity(id, new BigDecimal("129900"), "VND"));

        orders.confirm(id);
        orders.confirm(id);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, id))
                .hasSize(1);
    }
}
~~~

This snippet assumes repository/entity constructors and methods described in Section 5.2, along with a ready test datasource and transaction manager. **Do not put an outer `@Transactional` on the test class** when two service calls need independent commits or when testing after-commit listeners in extended tests.

`PublishedEvents` indicates the application event was published within test scope. It **does not confirm a broker message was created**, let alone that the shipping system processed it. This is a vital boundary between internal-event testing and integration-event testing.

### 10.1. Testing Internal Receiving Modules

In `inventory`, use `@ApplicationModuleTest` with the receiving module's own listener and service. A meaningful test should:

- Trigger the handler with a valid `OrderConfirmed`.
- Verify the stock-reservation side effect via the receiving module's repository.
- Reprocess the same `eventId` and assert no duplicate record is created for the same work.
- Simulate a database error and check that the listener transaction rolls back while the publication stays recoverable.

With asynchronous `@ApplicationModuleListener`, use Spring Modulith's `Scenario` or condition-based waiting with a timeout. Never place a DB assertion right after `publishEvent` assuming the callback already finished if it runs on another executor.

## 11. Testing Integration Contracts: Selection, Mapping, and Routing

A dedicated test in `com.example.shop.outbound` can verify adapter logic **without starting Kafka**:

~~~java
package com.example.shop.outbound;

import com.example.shop.orders.events.OrderConfirmed;
import com.example.shop.outbound.contract.OrderConfirmedMessageV1;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.events.EventExternalizationConfiguration;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class OrderMessageContractTests {

    private final EventExternalizationConfiguration config =
            new OrderMessageExternalization()
                    .externalizationConfiguration();

    @Test
    void selectsAndConvertsToPublicContract() {
        var event = new OrderConfirmed(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-26T03:30:00Z"),
                new BigDecimal("129900"), "VND", 4);

        assertThat(config.supports(event)).isTrue();
        assertThat(config.supports(new Object())).isFalse();

        assertThat(config.map(event)).isEqualTo(
                new OrderConfirmedMessageV1(
                        1,
                        "sales.order-confirmed",
                        event.eventId(),
                        event.orderId(),
                        event.confirmedAt(),
                        event.orderVersion()));

        var target = config.determineTarget(event);
        assertThat(target.getTarget()).isEqualTo("sales.orders.v1");
        assertThat(target.getKey())
                .isEqualTo(event.orderId().toString());

        assertThat(config.getHeadersFor(event))
                .containsEntry("schemaVersion", "1")
                .containsEntry("eventId", event.eventId().toString());
    }
}
~~~

The **negative check** `supports(new Object()).isFalse()` illustrates that the selector does not emit every object. In a real project, test with a concrete internal event that **must never be externalized**, such as `RebuildOrderCache` or an event holding restricted data.

This test protects **selection, mapping, logical routing, and headers**, yet does not prove:

- That the Kafka/AMQP serializer actually produces bytes matching the contract.
- That the broker accepted the message.
- That the message is sent **after commit** rather than before commit.
- That consumers understand the schema and handle duplicates properly.

### 11.1. Serialization Tests with Golden Payloads

If using JSON, test with the **exact Jackson serializer configuration** used by the application. Example assertion block (assuming `ObjectMapper objectMapper` and `OrderConfirmedMessageV1 message` exist):

~~~java
String json = objectMapper.writeValueAsString(message);
var tree = objectMapper.readTree(json);

assertThat(tree.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(tree.path("eventType").asText())
        .isEqualTo("sales.order-confirmed");
assertThat(tree.path("eventId").asText()).isNotBlank();
assertThat(tree.path("orderId").asText()).isNotBlank();
assertThat(tree.path("orderVersion").asInt()).isEqualTo(4);
assertThat(tree.has("payableAmount")).isFalse();
assertThat(tree.has("currency")).isFalse();
~~~

Because the DTO includes `Instant`, configure proper Java Time support in the serializer; verify UTC timestamps and exact wire formatting. **Golden fixtures** or JSON schemas approved by the consumer team are stronger than comparing a DTO against objects created by the producer itself.

### 11.2. Testing Semantics, Not Just Fields

Beyond `json.path(...)`, include assertions verifying:

- `schemaVersion` matches the published contract.
- `orderVersion` supports ordering / out-of-order detection per business rules.
- `confirmedAt` is the business confirmation timestamp, not when the Kafka producer ran.
- The event is produced **once per state transition**, even on repeated commands.
- Sensitive fields never accidentally leak into the DTO or headers.

## 12. Broker Integration Tests: From Contract to Real Messages

An integration test with Kafka/AMQP/JMS must verify **wire behavior**, rather than just verifying a mock publisher. With Kafka, an example scenario:

1. Bootstrap the Spring Boot application, Event Publication Registry persistence, and a Kafka test broker (Testcontainers or compatible embedded broker).
2. Provision topic `sales.orders.v1`; configure serializer/deserializer, keys, and test ACLs.
3. Create a test order and invoke `OrderService.confirm(id)` via the Spring-managed bean so the transaction genuinely commits.
4. Have the test consumer receive the topic record after commit.
5. Assert key `orderId`, `schemaVersion`, `eventType`, `eventId`, `confirmedAt`, `orderVersion`, and **absence of internal fields**.
6. Verify headers and that the message deserializes cleanly using the **consumer configuration**.
7. Include a rollback control: publish inside a transaction marked rollback-only; no corresponding message is externalized.

Example assertions on `ConsumerRecord<String, String> record` read by an appropriate test consumer:

~~~java
assertThat(record.topic()).isEqualTo("sales.orders.v1");
assertThat(record.key()).isEqualTo(orderId.toString());

var payload = objectMapper.readTree(record.value());
assertThat(payload.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(payload.path("eventType").asText())
        .isEqualTo("sales.order-confirmed");
assertThat(payload.path("orderId").asText())
        .isEqualTo(orderId.toString());
assertThat(payload.has("payableAmount")).isFalse();
~~~

This is only the **assertion portion**, not a complete runnable test class. The harness must create consumers, isolate offsets, wait for messages with timeouts, clean fixtures, and use compatible deserializers (many Kafka JSON configs return objects or byte arrays rather than `String`).

### 12.1. Why Negative Assertions on Rollback Are Tricky

If a test receives no message within 100 ms, the adapter might simply still be queued on an executor or the broker might be slow. "Not seen immediately" **is not enough** to prove rollback prevented externalization. Reliable tests need:

- Source transactions explicitly controlled via `TransactionTemplate` or throwing services.
- A **commit control branch** that genuinely receives the message.
- Filtering by unique `eventId` with isolated consumer offsets or test topics.
- Checking the publication registry retains no committed record for the rolled-back event when persistence is configured.
- Sensible observation deadlines; never rely solely on fixed `Thread.sleep`.

### 12.2. Testing Broker Failures and Retries

Stop or fault the broker in a controlled way, let the source commit, and verify:

1. The source transaction still commits as designed.
2. The externalizer publication remains incomplete if broker delivery failed.
3. Once the broker recovers, resubmission delivers the message with the right target, key, and payload.
4. The same `eventId` may appear more than once if a broker ack was lost; consumers do not duplicate side effects.

Do not confuse **retrying an externalizer publication** with **republishing the domain event**; the latter can trigger local listeners and externalization all over again.

## 13. Verifying Module Boundaries in the Same Codebase

Using internal events does not eliminate module dependencies: `inventory` imports `OrderConfirmed` from `orders`; so does `outbound`. Those dependencies must pass through a public named interface.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches cyclic dependencies, unexposed API usage, and `allowedDependencies` violations under Spring Modulith rules. If `outbound` imports `orders.internal.OrderRepository` to assemble messages, architecture tests catch that violation.

**Limitation:** `ApplicationModules.verify()` does not read external JSON contracts, start brokers, or guarantee consumers succeed. Clean architecture and valid integration contracts are **two separate quality gates**, and both are required.

### 13.1. Checking Dependencies Flow in the Intended Direction

Intended dependency graph:

~~~mermaid
flowchart LR
    O["orders.events (public named interface)"]
    I["inventory (application module)"]
    B["outbound (adapter module)"]
    K["Kafka / AMQP broker"]
    S["Shipping service"]

    I -->|"uses event API"| O
    B -->|"uses event API"| O
    B -->|"externalizes DTO"| K
    K --> S
~~~

There should be no `orders` → `outbound.KafkaAdapter` or `orders` → `shipping service implementation` dependency. Business modules should focus on publishing **internal facts**, while integration boundaries are managed inside adapters.

## 14. Reliability, Idempotency, and Ordering Across Both Worlds

### 14.1. One Internal Event, Multiple Deliveries

For `OrderConfirmed`, the registry can track:

- A publication to `inventory.OrderConfirmationListener`.
- A publication to the externalizer sending `OrderConfirmedMessageV1`.

If `inventory`'s listener succeeds while the broker errors, the internal publication can complete while the externalizer publication stays incomplete. They do not share a single processing transaction. The externalizer completing **also does not** mean the shipping consumer has processed it.

### 14.2. Idempotency for Local Listeners and External Consumers

In local listeners, if retries occur due to incomplete publications, use `eventId` and a durable processing marker to protect side effects.

In external consumers, the same event ID can arrive via the broker multiple times due to lost-ack retries. A database-backed handler pattern:

~~~java
@Transactional
public void on(OrderConfirmedMessageV1 message) {
    if (processedEvents.existsById(message.eventId())) {
        return;
    }

    shipments.createFromOrder(
            message.orderId(), message.orderVersion());
    processedEvents.save(new ProcessedEvent(message.eventId()));
}
~~~

This is an **abbreviated pattern**. Require a unique key on `eventId`, a transaction enclosing both the side effect and the marker, and race handling when two consumers concurrently see it unprocessed. For email/HTTP/payment gateways, database transactions **do not undo** external side effects; use provider idempotency keys or an appropriate dispatch/outbox model.

### 14.3. Ordering Is Not Guaranteed Automatically

Asynchronous internal `@ApplicationModuleListener` methods do not automatically process every event for the same order in exact publish order; external brokers can also receive delayed or reordered events due to retries.

With Kafka, an `orderId` key routes messages for the same order to the same partition under default partitioner rules, yet ordering still depends on **producer** behavior, replica counts, distribution, and recovery. If consumers must process `OrderConfirmed` before `OrderShipped`, include `orderVersion`, state guards, or appropriate buffering/rejection for out-of-order events.

Never treat `orderVersion` as a reliable sequence number unless source code guarantees accurate incrementing and publishing within the transaction; test concurrency, flushing, and commits.

## 15. Choosing the Right Event Type by Scenario

| Need | Start with | Reason |
| --- | --- | --- |
| `orders` notifies `inventory` in the same Spring Modulith app. | Internal application/domain event. | Module coupling can be controlled with named interfaces and module tests. |
| `orders` needs to update an internal projection. | Internal event or direct internal handling. | No need for a public message contract without external consumers. |
| Send order status to a separate shipping service. | Integration event DTO via externalization. | Consumer deploys independently, needing schema versions, routing, and delivery semantics. |
| Notify 5 partner systems about price changes. | Governed integration event contract. | Different organizations/release cycles; requires security and compatibility. |
| Receive payment-captured webhook from an external provider. | Incoming integration message → adapter → application service. | Prevent external payloads from directly mutating domain entities. |
| Ask another system to **perform** an action and return a result. | Command/message or contracted API call, per semantics. | Distinguish action requests from facts that already occurred. |
| Keep source DB transaction and broker send lossless. | Internal event + persistent publication registry / evaluate outbox. | Needs consistency across commit, retry, and recovery. |

The choice depends on **deployment boundaries and contract ownership**, not merely naming a class ending in `Event`.

## 16. CI Quality Gates for Internal Events and Integration Events

The `SPRING_MODULITH_VERIFICATION_TESTING` module should combine these checks:

| Test / Gate | What does it protect? | Example assertion |
| --- | --- | --- |
| **Architecture test** | No importing another module's internal implementations. | `ApplicationModules.of(...).verify()`. |
| **Internal producer test** | Right business fact published, no duplicates. | `@ApplicationModuleTest`, `PublishedEvents` filtered by `orderId`. |
| **Internal consumer test** | Receiving module handles events with proper tx and idempotency. | DB side effect happens once when replaying the same `eventId`. |
| **External selection test** | Only permitted events leave the app. | Positive and negative `config.supports(event)` checks. |
| **Mapping test** | External DTO matches schema without leaking internal fields. | `config.map(event)` equals expected DTO. |
| **Routing/headers test** | Topic/key/type/version do not drift from contract. | `determineTarget`, `getHeadersFor`. |
| **Serialization/contract test** | Consumers can read wire schemas and legacy fixtures. | JSON/Avro/Protobuf schema compatibility. |
| **Commit/rollback test** | Events in rolled-back transactions are not externalized. | `TransactionTemplate` + broker/registry control. |
| **Broker integration test** | Adapter genuinely sends expected messages/headers. | Test consumer reads record and checks payload. |
| **Failure/recovery test** | Broker outages do not lose retryable publications. | Incomplete publication → resubmit → completed. |
| **Inbound adapter test** | External inputs are validated, deduplicated, and protect domain integrity. | Invalid schemas rejected; replays do not duplicate effects. |
| **Security test** | No sensitive data exported, broker permissions configured. | Contracts free of PII; ACL/config policy checks. |

Fast tests (architecture, module, mapping/contract) should run on every pull request. Broker and database integration tests can run in dedicated stages while remaining mandatory **quality gates** for externalization changes. For async listeners, wait on conditions with timeouts instead of fixed `Thread.sleep`.

### Distinct Metrics That Should Not Be Mixed

- **Internal event count:** events published inside the application.
- **Registry incomplete count:** incomplete publications per target listener, including the externalizer if tracked.
- **Broker send error rate:** failure rate sending messages to the broker.
- **Consumer lag:** messages sitting on the broker not yet processed by consumers.
- **Business convergence lag:** delay from order confirmed until shipping actually receives and processes it.

A Registry publication completing for the externalizer **does not mean consumer lag is zero**. Metrics must measure each stage separately rather than merging them into one "successful event" number.

## 17. Common Anti-Patterns

1. **Sharing one JPA entity as both internal event and public integration DTO.** Leaks DB models, complicates versioning, and breaks serialization.
2. **Assuming an event with multiple listening modules is already an integration event.** Modules in the same application remain internal in scope.
3. **Renaming a class to `IntegrationEvent` and assuming you have a contract.** Still requires schema, semantics, target, key, retries, and compatibility.
4. **Letting `OrderService` import `KafkaTemplate` and send before commit.** Couples infrastructure and risks sending messages for rolled-back transactions.
5. **Omitting a mapping/selection allowlist.** Risks leaking sensitive events or changing payloads unintentionally.
6. **Using Java package names as long-term topic names unchecked.** Refactors can break routing.
7. **Confusing `PublishedEvents` with broker delivery.** It checks application event calls, not end-to-end externalization.
8. **Confusing Registry completed with consumer completed.** The Registry tracks its own target delivery, not unbounded downstream consumers.
9. **Assuming broker send success equals exactly once.** Lost acks or resubmissions can cause duplicates.
10. **Failing to test older versions.** Messages sitting in brokers or storage for days must still deserialize after upgrades.
11. **Ignoring ordering and concurrency.** Consumers processing an older version after a newer version can corrupt state.
12. **Granting incoming external messages direct access to internal entities.** Breaks module boundaries and skips validation/idempotency.

## 18. Practice Exercise

A Spring Modulith payment application:

- The `payments` module updates payment state and publishes `PaymentCaptured`.
- The `accounting` module in the same application records ledger entries.
- The `fraud-monitoring` service in another system needs payment notifications via Kafka.
- The Kafka contract `payments.captured.v1` contains `schemaVersion`, `eventId`, `paymentId`, `capturedAt`, `amountMinor`, and `currency`; keyed by `paymentId`.

### Questions

1. Is `PaymentCaptured` delivered to `accounting` an internal event or an integration event?
2. What is the JSON contract `PaymentCapturedMessageV1` consumed by `fraud-monitoring`?
3. Why shouldn't `PaymentJpaEntity` be pushed directly to Kafka?
4. If the payment transaction rolls back after `publishEvent`, can `PublishedEvents` see the event? Should the broker receive a notification?
5. If the broker accepts the message yet the producer loses the ack and resubmits, what does the consumer need?
6. If `amountMinor` changes from an integer to decimal major units while keeping version 1, what problem occurs?
7. Is `ApplicationModules.verify()` alone enough to prove the Kafka contract is intact?
8. If `accounting` succeeds yet Kafka is unavailable, must the source transaction roll back?

### Suggested Answers

1. **Internal event**, because `accounting` is a module in the same application; Spring Modulith can deliver it via `@ApplicationModuleListener`.
2. **Integration event contract**, because the external consumer deploys independently and relies on wire schemas and routing.
3. Entities may contain proxies, sensitive fields, and internal persistence structures; a public DTO is far more stable.
4. `PublishedEvents` **can see** that publish was called; after-commit externalization **does not send** messages for rolled-back transactions.
5. **Idempotency** keyed by `eventId` within its transaction/side effect; retries may deliver duplicates.
6. That is a breaking change in both data type and currency unit semantics; bump/migrate versions and run consumer compatibility tests.
7. No. `verify()` protects static dependency boundaries; it does not check serializers, topics, schemas, or external consumers.
8. Committed source transactions cannot automatically roll back; use registry/retry/recovery and compensation models if required by business rules.

## 19. Checklist When Designing Event Boundaries

- [ ] Clearly identify recipients: **in-process application modules** or **independently deployed consumers**.
- [ ] Internal events express accurate business facts, never disguising commands as events.
- [ ] A valid state transition emits only the expected event; duplicate-emission guards exist.
- [ ] Public event APIs belong to `@NamedInterface` and receiving modules declare accurate `allowedDependencies`.
- [ ] Core modules do not depend directly on Kafka/RabbitMQ/external DTOs when preserving clean separation.
- [ ] Integration DTOs are dedicated contracts, never raw serialized JPA entities.
- [ ] Contracts define name, schema version, `eventId`, aggregate ID, timestamp, payload semantics, target/key/headers.
- [ ] Externalize only allowlisted events; include negative tests for prohibited events.
- [ ] Mapping strips sensitive data and has golden fixture/schema compatibility tests.
- [ ] Externalization ties to business commits; pair rollback tests with commit controls.
- [ ] Persistent publication registry or outbox strategies exist if broker outages must not lose messages.
- [ ] Distinguish broker acks, Registry completed status, and consumer side effects.
- [ ] Consumers are idempotent, tolerate duplicates/retries, and handle out-of-order arrivals.
- [ ] Schema versioning/migration strategies cover queued messages across versions.
- [ ] Incoming integration events enter through validating adapters and public application services.
- [ ] `@ApplicationModuleTest`, contract tests, broker integration tests, and `ApplicationModules.verify()` all run in CI.

**Conclusion:** **Internal events** express and distribute facts among components within a single application; **integration events** are durable message contracts in both meaning and format between independent systems. Spring Modulith can turn an internal event into an integration message via externalization, yet it is **boundary adapters, schemas, routing, transaction semantics, retries/idempotency, and contract test suites** that protect the system during independent deployments and upgrades.

### References for API and Behavior Verification

- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, Event Publication Registry, externalization, and broker adapters.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module structure and dependencies.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): execution timing of `@TransactionalEventListener`.

> Compatibility note: `EventExternalizationConfiguration`, routing, publication registry, and broker adapter APIs must be verified against your **actual Spring Modulith version**. Java snippets in this lesson are teaching design examples and do not replace adding entities/repositories, broker configs, schemas, and running integration tests. Professional Content QA is performed in the next workflow step.
