# External Events: Publishing Application Events Beyond Application Boundaries

## 1. What Is an External Event?

In **Spring Modulith Application Events**, a business module can publish an event via `ApplicationEventPublisher` so other modules within the **same application** can react. Yet sometimes that information also needs to be sent to a standalone system—such as a shipping service, data warehouse, mobile app, or partner system.

When an event is **published outside the application process boundary** via Kafka, AMQP, JMS, or another messaging mechanism, we are dealing with an **external event**. The payload intended for external consumers is often called an **integration event**. The two concepts are related, though they emphasize different aspects:

- **Externalization** is the act of selecting, transforming, and sending an event from the application to external infrastructure.
- **Integration event** is the data contract received and understood by external systems.
- **Internal application/domain event** is an event serving communication among modules inside the same application, potentially carrying details tailored to the internal model.

For example, when the `orders` module confirms an order, it publishes `OrderConfirmed` internally. The `notifications` module in the same application can react via `@ApplicationModuleListener`; simultaneously, an external shipping system needs to know the order is confirmed to schedule delivery. We select `OrderConfirmed` to **externalize** into an `order.confirmed.v1` message.

Lesson goal: learn **when to emit external events, how to publish them with Spring Modulith, how to decouple integration contracts from domain models**, and how to handle errors, replays, idempotency, observability, and testing.

## 2. How Do Internal Events and External Events Differ?

| Criterion | Internal application event | External/integration event |
|---|---|---|
| Recipients | Modules or listeners in the same Spring process | Other applications, processes, or organizations |
| Transport | `ApplicationEventPublisher` and Spring listeners | Broker/transport: Kafka, AMQP, JMS, message channel, etc. |
| Contract | Typically Java types compiled and deployed together | Must account for schemas/serialization, multiple versions, and independent lifecycles |
| Rate of change | Can be updated simultaneously with internal modules | Must remain compatible with slower-deploying consumers |
| Failure scope | In-application processing errors, depending on listener type | Network, broker, serialization, timeout, consumer failures, and message backlogs |
| Transactions | Can execute synchronously or post-commit | Local DB transaction **does not automatically span** the broker and consumer DB |
| Observability | Logs, module tests, publication registry | Adds broker metrics, consumer lag, dead-letter queues, correlation, and contract tests |
| Reliability | Depends on listener and registry persistence | Requires designing publication tracking, retry/recovery, idempotency, and recipient acknowledgements |

**An external event is not simply an `@EventListener` running on another machine.** Once messages cross a broker, data needs a stable wire format, identifiers for duplicate handling, access controls, and dedicated operational rules.

Not every internal event should be sent outside. Externalize only events that hold external value and are permitted to be shared. An event like `OrderCacheInvalidated` is usually an internal technical detail; an event like `OrderConfirmed` can be a useful business milestone for integration.

## 3. End-to-End View: From Transaction to External Consumer

Suppose the `shop` application has `orders`, `notifications`, and an independently running `shipping-service`:

```mermaid
flowchart LR
    subgraph APP["Spring Modulith Application: shop"]
        O["orders<br/>Confirm order"]
        E["OrderConfirmed<br/>application event"]
        N["notifications<br/>internal listener"]
        X["Spring Modulith<br/>Event Externalization"]
        R["Event Publication Registry<br/>(if configured)"]
        O -->|"publishEvent"| E
        E -->|"after commit"| N
        E -->|"select & map"| X
        R -.->|"track publication"| X
    end
    X -->|"message"| B[("Kafka / AMQP / JMS")]
    B -->|"deliver"| S["shipping-service<br/>consumer"]
```

The logical flow consists of these steps:

1. `orders` executes the business state transition inside a transaction and emits `OrderConfirmed`.
2. Spring invokes matching listeners. With Spring Modulith's default externalization, sending the event to a broker executes via a **post-commit transactional event listener**.
3. The externalization component decides **whether the event is sent externally**, **what payload is sent**, and **which destination it goes to**.
4. The broker accepts the message and distributes it to consumers per configuration.
5. `shipping-service` reads the integration event and updates its own business state; the consumer must manage errors, retries, and duplicates itself.

**DB commit, broker receipt, and consumer completion are three distinct milestones.** The order-creation HTTP API may already have returned success even though the shipping system has not yet seen or processed the message.

## 4. Easily Confused Concepts: External Events, Outbox, and Brokers

| Concept | What does it solve? | What does it NOT solve by itself? |
|---|---|---|
| `ApplicationEventPublisher` | Emits events within a Spring application | Sending across networks/brokers automatically |
| `@Externalized` | Marks an event for selection by Spring Modulith externalization | Creating topics, brokers, or an idempotency strategy |
| `EventExternalizationConfiguration` | Customizes event selection, payload mapping, headers, and routing | Guaranteeing external consumers completed processing |
| **Event Publication Registry** | Persists publication status and supports recovering incomplete publications when persistence is configured | Exactly-once side effects at the consumer |
| **Outbox pattern** | Persists outbound event work within the local data transaction and forwards it reliably | Eliminating duplicates entirely on redelivery |
| **Message broker** | Receives, stores/forwards messages per broker capabilities and config | Replacing business contracts and consumer duplicate checks |

Spring Modulith supports built-in externalization via asynchronous listeners. Current Spring Modulith documentation also describes **dedicated outbox** options via Namastack Outbox or JobRunr (introduced in the 2.1 branch). Check **which Spring Modulith version you are using** before applying specific outbox configurations.

## 5. Declaring the Business Event in the Publishing Module

In this example, `orders` is the module owning the "order confirmed" fact. We use an immutable Java record carrying only data valuable for integration:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.confirmed.v1::#{#this.orderId()}")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal confirmedTotal,
        String currencyCode
) {}
```

Meaning of this declaration:

- `@Externalized` is a Spring Modulith annotation marking an event type for external delivery. You can also use the corresponding jMolecules annotation if the application adopts that ecosystem.
- `orders.confirmed.v1` is the logical **target**; with Kafka integration, it can serve as the topic name.
- The `target::key` syntax supplies a **routing key**. The `#{#this.orderId()}` SpEL expression extracts `orderId` from the event; in Kafka, the key helps partition events belonging to the same order.
- `eventId` is the unique identifier of the **originating event**; it must remain unchanged if the publication is resent.
- `occurredAt` captures when the business event occurred; `confirmedTotal` and `currencyCode` are snapshots taken when the order was confirmed.

Note: `@Externalized` causes the event type to be **selected for externalization** when matching broker configuration exists. It does not mean simply defining the class allows the system to send messages automatically; the application still needs dependencies, connection settings, and an existing broker/topic/queue.

### Publishing the Event Inside the Business Transaction

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CheckoutService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    CheckoutService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return orderId;
        }

        order.confirm(); // Check order invariants.
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                clock.instant(),
                order.getConfirmedTotal(),
                order.getCurrencyCode()
        ));

        return orderId;
    }
}
```

The `Order` and `OrderRepository` types are illustrative code owned by `orders`; a real application must implement the domain model, transaction manager, `Clock` bean, and concurrent confirmation handling. The `confirm` method itself never invokes `KafkaTemplate` or a recipient's HTTP client.

Two critical principles apply:

- **Emit only after the business decision succeeds**, inside an appropriate transaction boundary. On rollback, the post-commit externalization listener will not emit events for the rolled-back transaction.
- **Never regenerate `eventId` when retrying an old publication.** Retries must preserve the original message identity so consumers have a basis for deduplication.

In larger designs, placing broker annotations directly on domain events is a **simpler trade-off**. If you want the domain unaware of integration mechanisms, configure selection/mapping via Java configuration and separate out a stable integration DTO.

## 6. Configuring Spring Modulith Externalization

Per Spring Modulith documentation, externalization support depends on a **broker-specific artifact**. Gradle example for Kafka:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-events-kafka"
    // Other Spring Boot / Spring Kafka / persistence dependencies
    // must be configured per your project version.
}
```

The application needs valid Kafka connectivity (bootstrap servers, serializers, security, etc.) and appropriate topics. For AMQP, swap in `spring-modulith-events-amqp` alongside broker dependencies like Spring Rabbit; JMS uses `spring-modulith-events-jms`; Spring Messaging uses `spring-modulith-events-messaging` and a corresponding target channel.

| Infrastructure | Spring Modulith artifact | Typical target/key interpretation |
|---|---|---|
| Kafka | `spring-modulith-events-kafka` | Target is the topic; routing key becomes the message key |
| AMQP | `spring-modulith-events-amqp` | Routing key is used in AMQP routing; requires exchange/binding configuration |
| JMS | `spring-modulith-events-jms` | Does not use routing keys like Kafka/AMQP |
| Spring Messaging | `spring-modulith-events-messaging` | Target names a `MessageChannel` bean, optionally bridged via Spring Integration |

With default annotation-based selection, Spring Modulith selects event types annotated with `@Externalized` within packages managed by Spring Boot. Unselected events continue to be processed purely internally.

Check per version/library: serializers, topic/queue names, broker existence requirements, and publish confirmation behavior. Different broker configurations yield different message delivery guarantees.

## 7. Separating Domain Events and Integration DTOs via Mapping

Sometimes an `OrderConfirmed` record suits internal modules well but makes a poor external contract. For example, the shipping system only needs `orderId` and `confirmedAt`, and external consumers require a stable schema even as the domain model evolves.

In that case, map the source event to an **integration DTO**:

```java
package com.example.shop.integration;

public record OrderConfirmedMessageV1(
        String eventId,
        String orderId,
        String confirmedAt,
        String totalAmount,
        String currency
) {}
```

Fields are converted to strings purely to illustrate an explicit wire contract; in production systems, agree on schema, timestamp encoding, and monetary types across producer and consumers.

Programmatic configuration can be used:

```java
package com.example.shop.integration;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

@Configuration(proxyBeanMethods = false)
class ExternalEventConfiguration {

    @Bean
    EventExternalizationConfiguration externalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
                .select(EventExternalizationConfiguration
                        .annotatedAsExternalized())
                .mapping(OrderConfirmed.class, event ->
                        new OrderConfirmedMessageV1(
                                event.eventId().toString(),
                                event.orderId().toString(),
                                event.occurredAt().toString(),
                                event.confirmedTotal().toPlainString(),
                                event.currencyCode()))
                .build();
    }
}
```

How each step works:

1. **Selection** determines which events go to the broker; here it uses `@Externalized`.
2. **Mapping** converts `OrderConfirmed` into `OrderConfirmedMessageV1`.
3. **Routing** continues using information from the **source event**, unless configuration overrides routing based on the mapped object.
4. **Serialization** is performed by the messaging infrastructure per serializer configuration.

If you do not want `@Externalized` on domain classes, switch to configuring **type/package-based selection and programmatic routing**. That keeps all integration decisions in an adapter module; verify the exact builder API for your version.

**Important:** mapping does not mean Spring Modulith guarantees every consumer understands the JSON. The wire contract must specify field names, versions, data types, access permissions, and schema change policies. If old messages remain in the broker, new consumers must handle old data or follow a migration plan.

## 8. Event Routing and Message Keys

External event routing is more than naming topics. It impacts traceability and how brokers handle messages.

Example:

```text
target: orders.confirmed.v1
key:    30d2aeb7-... (orderId)
event:  OrderConfirmedMessageV1
```

With Kafka, using the same `orderId` as the key typically routes events for a single order to the same partition (assuming consistent partitioner config and partition count). Yet this **does not guarantee system-wide ordering**, especially under async execution, retries, partition count changes, or multiple producers. With AMQP, routing key semantics depend on exchanges and bindings; JMS does not use routing keys this way.

Design options:

| Key | When to use? | Points to watch |
|---|---|---|
| `orderId` | Consumers want to process multiple events for one order sequentially | Ideal for grouping events of the same aggregate |
| `customerId` | Consumers group processing per customer | Unsuitable if strict per-order ordering is required |
| `eventId` | Each event has a distinct key, easy to correlate | Does not co-locate events of the same entity |
| No key | Consumers do not require entity-based routing | Cannot infer aggregate-level ordering |

Avoid placing sensitive data such as email addresses or phone numbers in keys unnecessarily; keys often appear in logs, operational tools, and broker storage metadata.

## 9. Transactions and What "Sent" Means

External events cross multiple boundaries, each of which can succeed or fail independently.

```mermaid
sequenceDiagram
    autonumber
    participant Caller as Client
    participant Orders as orders
    participant DB as Application DB
    participant X as Event Externalizer
    participant B as Broker
    participant C as External Consumer

    Caller->>Orders: confirm(orderId)
    Orders->>DB: Write Order in transaction
    Orders->>Orders: publishEvent(OrderConfirmed)
    Orders->>DB: Commit
    alt Commit succeeds
        DB-->>X: Trigger post-commit listener
        X->>B: Send integration event
        alt Broker accepts send
            B-->>X: Result/ack per config
            B-->>C: Deliver message
            C->>C: Check eventId then process
        else Send fails / timeout
            X-->>X: Publication incomplete<br/>for retry/recovery if registry exists
        end
        Orders-->>Caller: Order confirmed
    else Rollback
        DB-->>Orders: Transaction failed
        Orders-->>Caller: Report error
        Note over X: AFTER_COMMIT listener does not run
    end
```

The diagram illustrates **causal relationships**, not a strict wall-clock order between HTTP response, broker ack, and consumer completion; externalization runs asynchronously under default settings.

Separate three states:

- **Business committed:** the `orders` DB accepted the state change.
- **Sent/broker-accepted:** the producer received confirmation from broker infrastructure per ack settings.
- **Consumed/completed:** the receiving system finished processing and persisted its business effect.

Even when the broker returns an ACK, that **does not mean** every consumer has updated its data. When a consumer fails or restarts, the same message may be redelivered. Design around **at-least-once delivery on retried paths**, expecting duplicates rather than promising end-to-end exactly-once across the whole pipeline.

## 10. Event Publication Registry and Externalization Recovery

Spring Modulith implements default externalization as a transactional event listener forwarding to a broker sender. When backed by an **Event Publication Registry with suitable persistent storage** (such as JDBC/JPA), the system can record listener publications and track incomplete sends for resubmission.

A typical scenario:

1. `OrderConfirmed` is published inside the order confirmation transaction.
2. The registry records the externalization publication per integration and transaction settings.
3. The order transaction commits and the externalizer begins sending.
4. The broker is unavailable or the client times out; the publication is not marked complete.
5. An operational/recovery task locates and replays the incomplete publication.
6. If the broker actually accepted the message in step 4 without the producer receiving the ACK, the resend can cause **the consumer to receive it twice**.

The registry prevents silently dropping failed work, though it does not create absolute atomicity between the local DB and broker. Moreover, durable support depends on **persistence artifacts, serializers, and retry/resubmission configuration**. Never assume merely adding `@Externalized` gives you full recovery out of the box.

### How Does a Dedicated Outbox Differ?

The **Outbox pattern** writes a record describing the outbound message **within the same transaction** as business changes, and a separate component picks up records to send to the broker. This isolates network I/O from the main transaction and supports controlled replay.

Starting in Spring Modulith **2.1**, official documentation added support for delegating externalization to **Namastack Outbox** or **JobRunr** when advanced outbox capabilities are required. On supported versions, for example selecting the mode:

```properties
spring.modulith.events.externalization.mode=outbox
```

This mode takes effect only when **a matching outbox starter, backend, and required configuration** are present; never assume the property creates an outbox by itself without dependencies. The default mode per current documentation is `module-listener`. If your project uses an older Spring Modulith release, check the guide for that exact version before copying properties.

### Common Failure Table

| Failure point | Impact | Handling direction |
|---|---|---|
| Source transaction rolls back | Post-commit event is never sent | Return business error; do not emit success messages |
| App stops after commit before sending | Risk of losing messages without durable tracking | Appropriate persistent registry/publication or outbox |
| Broker receives message, ACK lost | Producer may resend and cause duplicates | Deduplicate by `eventId` at the consumer |
| Serializer fails on older events | Stalled publications or send failures | Versioning, deserialization tests, and migrations |
| Consumer fails mid-processing | Broker may redeliver message | Retries, backoff, DLQ, and idempotency |
| Consumer commits DB then crashes before ack | Message may arrive again | Persist processed-event marker in the same local transaction |

## 11. Designing Integration Events for Multiple System Versions

Because external events may sit in brokers and consumers deploy independently, **the schema is a public cross-system API**.

Example wire contract:

```json
{
  "eventId": "7ca123ab-9d9a-4672-bc11-09f7ea8940a1",
  "eventType": "order.confirmed",
  "schemaVersion": 1,
  "orderId": "45c98ca3-1127-46ba-86aa-4b9031765160",
  "occurredAt": "2026-11-25T08:00:00Z",
  "confirmedTotal": "249000.00",
  "currencyCode": "VND"
}
```

This is an **illustrative JSON contract**, not a structure automatically imposed by Spring Modulith; when using Java mapping from Section 7, if you want `eventType` and `schemaVersion`, you must declare or add them in your DTO/headers.

Design guidelines:

- **Event names** describe what happened, e.g., `order.confirmed`, not commands like `send.shipping.request`.
- **Event ID** remains stable across retries so recipients can deduplicate. **Business IDs** identify aggregates.
- **Intentional snapshots:** provide fields recipients need as of occurrence time so they do not have to query mutated state.
- **Clear time formats:** prefer UTC/ISO-8601 (e.g., `Instant` on the producer) with consistent timezone rules.
- **Currency:** store exact decimal amounts and currency codes, defining rounding/tax/discount rules.
- **Versioning:** establish version fields/names and compatibility conventions before consumers depend on them.
- **Security:** never automatically emit full JPA entities, secrets, tokens, or unnecessary personal data.

For breaking changes, consider a new version or new topic with parallel support during migration. Even for additive changes, verify consumers tolerate unknown new fields or missing fields in older messages.

## 12. External Consumers Must Manage Idempotency Themselves

Suppose `shipping-service` receives `OrderConfirmedMessageV1` and creates a delivery plan. On network errors, the broker may redeliver the same message. Never rely on the producer "emitting only once" to guarantee the consumer executes only once.

An illustrative processing model:

```java
// Consumer application pseudocode; broker configuration omitted.
// Implement with appropriate transactions and unique constraints.
@Transactional
public void handle(OrderConfirmedMessageV1 message) {
    String consumer = "shipping-service";
    String eventId = message.eventId();

    if (processedEvents.existsByConsumerAndEventId(
            consumer, eventId)) {
        return;
    }

    shipping.createPlanIfAbsent(message.orderId());
    processedEvents.save(new ProcessedEvent(consumer, eventId));
}
```

**Note on concurrent delivery:** checking `exists(...)` then calling `save(...)` is not enough to prevent race conditions. Back it with a unique constraint in the data store and handle conflict exceptions; update the shipping plan and processed record in a single local transaction whenever possible.

Also clarify what `createPlanIfAbsent` means: if a plan already exists for the same `orderId` from another valid flow, enforce accurate business keys and handling rules. With further external side effects (partner HTTP calls), you may need idempotency keys, inbox/outbox tables, or reconciliation jobs.

**Consumer ACKs** should only occur once results are safely persisted per the infrastructure contract. If a message is received but cannot be processed, apply retry with backoff and a DLQ; avoid infinite retry loops that overload systems.

## 13. Observing and Testing the External Event Path

Unlike testing an in-JVM `@EventListener`, testing externalization requires observing both **the adapter and the broker**.

### 13.1. Testing in the Source Module

Use application/module tests to verify:

- When order confirmation succeeds, the publisher emits `OrderConfirmed` with the right `eventId`, `orderId`, and snapshots.
- When the transaction rolls back, the post-commit externalization path sends no message.
- When an order is already confirmed, repeated calls do not emit redundant semantically identical events beyond business rules.

Spring Modulith offers module test utilities like `@ApplicationModuleTest`, `PublishedEvents`, and structural verification. However, testing "event emitted in JVM" **does not prove** the broker received the message.

### 13.2. Testing Mapping and Schemas

- Given a sample `OrderConfirmed`, verify the mapped JSON/DTO and exact routing target.
- Verify `eventId` and `orderId` are preserved intact.
- Verify serialization for `UUID`, `Instant`, `BigDecimal`, monetary amounts, and currency codes.
- Test reading **older message versions** with the current consumer, not just round-tripping with the same code version.

### 13.3. Broker Integration Testing

Use a test broker or Testcontainers/embedded broker to verify:

1. Committing the source transaction produces the expected topic/queue, key, and payload.
2. Inducing a broker connection failure retains the publication for recovery if a registry/outbox is configured.
3. Restoring connectivity and executing the recovery/resubmit workflow delivers the message.
4. Delivering the same message twice produces only one business outcome under idempotency.
5. Simulating consumer failures exercises backoff, DLQ routing, and observable status.

Do not rely on fixed `Thread.sleep` calls to guess when listeners/brokers finish. Wait on observable conditions with bounded timeouts.

### 13.4. Operational Metrics and Logs

| Area | Data to monitor |
|---|---|
| Producer | Selected event count, send success/failure counts, latency to broker |
| Registry/outbox | Incomplete publication count, oldest pending record age, resubmit count |
| Broker | Topic/queue health, latency, backlog, authentication errors |
| Consumer | Lag, retries, DLQ count, duplicate suppression rate, completion time |
| Tracing | `eventId`, `orderId`, `correlationId` (if used), event type, and version |

Do not dump full payloads containing sensitive data into logs for "easy debugging." Use essential metadata plus masking/retention matching application policies.

## 14. Common Pitfalls

| Pitfall | How to avoid it |
|---|---|
| Exposing internal entities as public APIs | Map to stable integration DTOs |
| Assuming `@Externalized` alone works out of the box | Configure dependencies, broker, serializers, and permissions |
| Sending directly to a broker before DB commit | Use post-commit mechanisms and consider registry/outbox |
| Treating broker ACK as consumer completion | Track consumer outcomes independently |
| Believing registry/outbox guarantees exactly-once | Deduplicate by `eventId` and business keys |
| Assuming global ordering by default | Design keys, partitions, concurrency, and retry handling |
| Ignoring old schemas sitting in backlogs | Versioning, contract tests, and migrations |
| Publishing every internal event externally | Select only events with clear consumers and sharing rights |

## 15. Practice Scenario: From Internal Event to External Event

**Requirement:** confirming an order triggers an internal email and sends details to an independent `shipping-service`, which may be offline for several hours.

Implementation steps:

1. In `orders`, emit `OrderConfirmed` inside the transaction; `notifications` handles it internally with `@ApplicationModuleListener`.
2. Select the event via `@Externalized` or configuration; map `OrderConfirmedMessageV1` to topic `orders.confirmed.v1`, keyed by `orderId`.
3. Configure a registry/outbox and resubmission workflow for broker failures; `shipping-service` deduplicates by `eventId` with retries/DLQ.
4. Test commit, rollback, broker outage, replay, old schemas, and backlog recovery.

**Self-check:** What if the broker received the message but the producer missed the ACK? The publication may be resent; the consumer must recognize duplicates via `eventId`. Likewise, a consumer crashing before ACK after saving a delivery plan must not create a second plan.

## 16. Checklist Before Publishing Events Externally

- The event describes **something that occurred** and is meaningful to external systems.
- **Consumers, purpose, access rights, and retention** of outbound data are clearly defined.
- A decision has been made between reusing a domain event or mapping to a versioned **integration DTO**.
- Stable `eventId`, business IDs, timestamps, and required snapshots are included.
- Topic/queue, routing key, and serializer match the chosen broker.
- When the source transaction commits and when externalization begins are well understood.
- Registry/outbox persistence and publication recovery match actual reliability needs.
- Consumers have idempotency, retry/backoff, DLQ, and reconciliation strategies.
- Tests cover rollback, broker outages, duplicate delivery, and reading older message versions.
- Logs/metrics monitor failed publications and backlogs without exposing secrets or sensitive data.

**Conclusion:** External events bridge Spring Modulith application events to independent systems. Spring Modulith helps select, map, and route events eligible for externalization; broker infrastructure handles transport. Integration quality depends on stable data contracts, properly understood transaction boundaries, publication recovery, and idempotent consumers when messages are redelivered.

### References

- [Spring Modulith — Working with Application Events (Externalizing Events)](https://docs.spring.io/spring-modulith/reference/events.html): annotations, selection/mapping/routing mechanisms, broker integrations, registry, and outbox.
- [Spring Modulith — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): externalization mode configuration and version-specific operational options.
