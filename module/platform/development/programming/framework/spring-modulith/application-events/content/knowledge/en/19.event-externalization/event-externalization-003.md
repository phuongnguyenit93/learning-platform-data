# Externalizing Events with Spring Modulith

Application events allow modules within the same application to exchange information without calling each other's services directly. However, certain events need to be forwarded to systems outside the application: a message broker, a data processing service, a notification system, or another application. **Event externalization** is the mechanism of moving selected application events across the process boundary so external systems can consume them.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, externalizing events extends the publisher/listener model to inter-system communication. Spring Modulith provides annotations and integration infrastructure to mark events for externalization, track publication delivery, and connect with appropriate messaging technologies. Good design requires keeping event contracts stable, controlling shared data, and handling redelivered messages.

## 1. When should you externalize application events?

An application event typically begins with a business change that has occurred. For example, the order module publishes `OrderCompleted` when an order is finalized. The inventory module and billing module within the same application can register listeners to react to that event. When another system also needs to know that the order is complete, the application can externalize the event to a broker so that system can receive the message independently.

Common scenarios include:

- Forwarding order events to a shipping system to create a shipment request.
- Sending payment events to an analytics system to update reporting.
- Notifying a dedicated search service or cache about customer profile changes.
- Forwarding business events to another application developed and operated by a different team.
- Integrating with notification, auditing, or data processing platforms without coupling the source module directly to their APIs.

Externalization fits when the receiving system can process messages independently and tolerate asynchronous communication. If an operation requires an immediate result to decide whether the current transaction may proceed, a synchronous call with a clear error contract may be more appropriate.

## 2. Distinguishing application events and integration events

Application events describe what happened inside the application. Integration events are contracts the application publishes to external systems. Both concepts may share the same event class in a small application, but you should not assume every internal detail is suitable for sharing externally.

| Event type | Consumer | Purpose | Stability |
| --- | --- | --- | --- |
| Application event | Modules in the same application | Coordinate behavior between modules | Can evolve alongside the codebase, while still accounting for active listeners |
| Integration event | External applications or systems | Publish a business event across system boundaries | Requires compatibility management and contract versioning |

For example, an `Order` entity may contain internal statuses, operational notes, lazy-loading relationships, and data used solely by the order module's workflow. Do not send that raw entity over a broker. Create a small, immutable payload representing only the information consumers are permitted to know.

Integration events should express something that has happened, such as `OrderCompleted`, rather than commanding another system to perform an arbitrary action. Event-style naming helps consumers interpret the message as a published business fact and decide independently how to react.

## 3. The externalization flow

A typical flow consists of the following steps:

1. The source module updates business state inside a transaction.
2. The publisher emits an application event once the business change is established.
3. Spring Modulith infrastructure identifies the event marked for externalization and creates a publication to deliver.
4. Once the appropriate transaction conditions are met, the externalization infrastructure forwards the payload to the configured target via the corresponding integration.
5. The message broker stores or forwards the message according to broker guarantees.
6. The consumer receives the message, validates the contract, and processes it inside its own transaction.

```mermaid
flowchart TD
    A[Business transaction] --> B[Publisher emits application event]
    B --> C[Event marked Externalized]
    C --> D[Registry tracks publication]
    D --> E[Externalization adapter]
    E --> F[Message broker]
    F --> G[External consumer]
    G --> H[Validate and handle idempotently]
    H --> I[Commit consumer data]
```

Using a broker introduces a temporal boundary between publisher and consumer. The publisher does not need to know whether the consumer is running or undergoing maintenance when the event is emitted. The consumer can resume processing upon receiving the message according to broker policies.

This also means the publisher does not receive an immediate business outcome from the consumer. If you need to know whether a consumer completed a task, design a reply event or a dedicated confirmation protocol rather than inferring it from the publisher's ability to send the message.

## 4. Marking events with `@Externalized`

Spring Modulith provides the `@Externalized` annotation to indicate which events should be sent externally. You can place the annotation on the published event type. For example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion
) {}
```

The value `orders` is externalization routing/target information used by the integration according to the configured technology's mapping. With Kafka, the target typically maps to a topic; with AMQP, sending may involve an exchange and routing key. Check how the adapter in your Spring Modulith version interprets this value and configure the broker accordingly.

The annotation declares externalization intent directly on the event contract. The publisher still simply emits an application event via Spring's event publisher:

```java
@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderApplicationService(
            ApplicationEventPublisher events,
            OrderRepository orders
    ) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(),
                1
        ));
    }
}
```

The publisher does not need to call a Kafka template, Rabbit template, or consumer HTTP API. It publishes a business event; the externalization configuration handles forwarding selected events outward. As a result, the source module's business logic remains loosely coupled to messaging infrastructure.

Not every application event needs `@Externalized`. Only mark events designated as shared contracts. Internal events used to coordinate between modules can remain inside the application.

## 5. Designing payloads for external systems

The payload is the contract between producer and consumer. A useful contract typically has these characteristics:

- **Immutable:** once published, the meaning of the event does not change.
- **Identifiable:** `eventId` helps consumers recognize a single event when deduplication is needed.
- **Timestamped:** `occurredAt` indicates when the business event occurred, not necessarily when the broker received the message.
- **Versioned:** `schemaVersion` or an equivalent versioning mechanism helps consumers interpret payloads according to the contract.
- **Minimal and sufficient:** contains only the data consumers need, avoiding sending entire entities or object graphs.
- **Implementation-independent:** avoids leaking package names, table names, ORM proxies, or internal data types into public contracts.

For example, `OrderCompleted` might contain `orderId`, completion time, and permitted shipping details. Consumers needing additional information can call a published API or subscribe to a separate event. Do not expand the payload into a full database dump just to save a single query.

### Envelopes and metadata

In systems with many event types, teams can agree on an envelope consisting of metadata and a payload:

```json
{
  "eventId": "d1b2c3d4-1111-4222-8333-123456789abc",
  "eventType": "OrderCompleted",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T09:30:00Z",
  "correlationId": "workflow-72",
  "payload": {
    "orderId": "a1b2c3d4-1111-4222-8333-123456789abc"
  }
}
```

This is an example of an application-defined envelope contract; it is not claiming that Spring Modulith automatically produces this exact JSON structure. Depending on the integration and serializer, the actual message may be packaged or carry metadata differently. Agree on the format between producer and consumer, and verify the actual payload in integration tests.

Never put secrets, tokens, credentials, unnecessary personal data, or internal content into messages. Message brokers often persist messages, replicate them across nodes, and retain copies in logs or observability tools. Broker access controls do not replace data classification and data minimization policies.

## 6. Connecting to a message broker

Spring Modulith offers integrations to externalize events to messaging technologies such as Apache Kafka and AMQP. Artifact names, configuration properties, and auto-configuration levels depend on the Spring Modulith and Spring Boot versions in use. Choose the integration matching your system's broker, manage versions via a compatible BOM, and follow the official configuration for that version.

Example dependencies for commonly used integrations:

```xml
<!-- Kafka integration -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-kafka</artifactId>
</dependency>

<!-- Or AMQP integration when the application uses an AMQP broker -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-amqp</artifactId>
</dependency>
```

These are two broker-specific options; an application should only add the integration it actually uses. Verify the artifact exists in your managed version line and avoid declaring multiple adapters simultaneously just to experiment with configurations.

### Broker configuration

Beyond the Spring Modulith integration, the application must configure the broker client and connection. For Kafka, configuration typically includes bootstrap servers, serializers, authentication mechanisms, TLS, and necessary producer properties. For AMQP, configuration typically includes broker host, credentials, virtual host, exchanges, queues, and bindings matching your system topology.

High-level Kafka connection configuration example:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    producer:
      acks: all
```

This is only illustrative client configuration. Topic names or externalization targets, serializers, security, retries, timeouts, and retention policies must be configured per deployment environment. Never commit passwords, private keys, or tokens into repository configuration files; use a secret manager or securely managed environment variables.

### Choosing a broker based on requirements

| Criterion | Kafka | AMQP broker |
| --- | --- | --- |
| Common model | Topics and partitions, consumer groups | Exchanges, queues, and bindings |
| Well suited for | High-volume event streams, multiple consumers, retention-based replay | Flexible message routing, work queues, and delivery acknowledgements |
| Key considerations | Partition keys, per-partition ordering, retention, consumer offsets | Exchange types, routing keys, queue durability, acknowledgements |
| Features to verify | Producer acknowledgements, idempotence, retries, and DLQ | Publisher confirms, consumer acks, dead-letter exchanges, and retry queues |

No broker solves every event delivery problem automatically. Choose based on throughput, consumer patterns, ordering requirements, operational capability, and platform availability in your organization.

## 7. Transactions and reliability during externalization

A common risk is updating the database successfully while message delivery fails, or sending a message successfully while the business transaction rolls back. If the two operations are not coordinated properly, consumers can observe an event that does not reflect committed state, or miss an event for a committed change.

For events tracked by the Event Publication Registry, Spring Modulith stores publication state so incomplete deliveries can be identified. When using a compatible persistent registry and proper transaction configuration, recording the publication can participate in the business transaction. Externalization then forwards the message to the target system and updates publication state accordingly.

To recover after a process stops, the application needs an appropriate persistent repository. An in-memory-only repository cannot retain publications across restarts. Confirm that the transaction manager, datasource, and repository used by the registry actually coordinate within the intended transaction boundary.

### Why can duplicate messages still occur?

Suppose the broker has received a message, but the application stops before the registry records publication completion. When the application recovers, the incomplete publication may be resent. The broker or consumer can therefore observe the same event more than once.

This is why stages susceptible to retries should be designed for **at-least-once** delivery and consumers must be idempotent. Do not promise end-to-end exactly-once semantics across the producer's database, broker, and consumer's database merely by using an externalization annotation.

A consumer can use an inbox table to record processed events:

```java
@Transactional
public void handle(OrderCompleted event) {
    if (inboxRepository.existsById(event.eventId())) {
        return;
    }

    shippingService.createShipment(event.orderId());
    inboxRepository.save(new InboxEntry(event.eventId()));
}
```

This illustrative snippet must be adapted to your actual data model. Checking and inserting into the inbox must be guarded by a unique constraint on `eventId` and an appropriate transaction so two concurrent consumers cannot process the same event successfully twice. If `shippingService` calls an external system, an idempotency key or dedicated coordination workflow is required; the consumer's database transaction cannot by itself make an HTTP call atomic.

## 8. Consumers and system boundaries

Consumers should treat messages as contracts arriving from an independent system. Do not assume producer and consumer are deployed simultaneously or always run the same version.

A resilient consumer typically performs these steps:

1. Validate the message structure and verify the contract version is supported.
2. Check the event identifier to detect already-processed messages.
3. Map the payload to the consumer's internal command or model.
4. Apply business changes inside its own transaction.
5. Record the processed event in the same transaction if using an inbox.
6. Acknowledge the message to the broker only after processing satisfies the adapter's success criteria.
7. Route unprocessable messages to an error flow or dead-letter destination according to agreed policy.

Consumers should not depend on the producer's Java classes via a shared library if doing so forces both applications to release together. Schemas or versioned contracts can be shared, yet each system should retain control over deserialization and mapping into its own model.

### Ordering and consistency

Brokers can guarantee ordering within a specific scope, such as within a partition or queue, but do not necessarily guarantee global ordering across all events. If per-order ordering matters, use `orderId` as the partition key or routing key according to broker capabilities and configure consumers to process sequentially within that scope.

Even when a broker preserves order, multiple consumers or retries can cause completion order to differ from receipt order. If a consumer receives `OrderCancelled` before finishing `OrderCompleted`, business logic must define how to handle late-arriving, duplicate, and out-of-order events.

## 9. Versioning and contract compatibility

Integration events can stay in a broker longer than a single deployment. Old consumers may still read messages published by a new producer, or a new consumer may need to replay old messages. Therefore, treat payload changes as contract changes.

Practical guidelines:

- Prefer adding optional fields with sensible defaults over changing types or altering existing field meanings.
- Do not change the meaning of a field while keeping the same name.
- Clearly define how consumers handle unknown fields and missing fields.
- Maintain serializer/deserializer compatibility for as long as old messages remain in flight.
- Use `schemaVersion`, versioned event types, or a platform-standard schema registry if multiple versions must be managed.
- Plan producer and consumer rollouts in an order that allows two versions to coexist.

For example, if `OrderCompleted` initially only contains `orderId`, adding `completedAt` can be compatible if older consumers ignore unknown fields and newer consumers accept older messages lacking that field. Changing `orderId` from a UUID to an object structure or redefining `completedAt` to mean delivery time is a breaking change requiring a migration strategy.

Do not use Java class names or internal package names as the sole versioning contract. Those details can change during module refactoring, whereas external consumers require a stable event identifier.

## 10. Testing externalization

Testing the publisher alone only proves the event is emitted inside the application context. It does not prove the message can be serialized, routed, sent to a broker, and consumed by another system.

Organize tests across multiple layers:

| Test type | What to verify |
| --- | --- |
| Publisher unit test | When business logic finishes, the publisher emits the right event type with accurate data |
| Annotation/selection test | Only events marked for externalization leave the application |
| Serialization test | The payload serializes and deserializes according to the published contract |
| Adapter integration test | The event is routed to the configured topic, exchange, or target |
| Broker integration test | The broker receives the message and a test consumer can read it |
| Transaction test | Rollbacks leave no misleading messages; commits create publications as configured |
| Failure/retry test | When the broker is temporarily unavailable, publications remain tracked and recoverable |
| Consumer idempotency test | Delivering the same event multiple times causes no duplicate business effects |
| Compatibility test | Consumers handle payloads from all still-supported contract versions |

For broker tests, use test containers or a project-provided test broker. Tests should verify the actual configuration of adapters, serializers, and transaction managers; mocking a producer does not replace integration testing.

When testing retries, create observable failure conditions: broker rejects connection, consumer throws an exception, or the process stops at a defined point. After recovery, verify the message is eventually processed without duplicate side effects. Avoid merely asserting that a send method was invoked.

## 11. Observability and operations

Externalization extends processing flows across multiple processes. To diagnose issues, correlate logs from publisher, broker, and consumer using shared identifiers.

Signals to monitor:

- Count of incomplete publications and age of the oldest publication.
- Externalization success, failure, and retry rates by destination or event type.
- Latency from when the event occurred to when the broker received the message.
- Latency from broker receipt to consumer completion.
- Queue depth or consumer lag according to broker observability features.
- Count of messages routed to dead-letter queues and their causes.
- Rate of duplicate messages or schema-incompatible messages.

Every log should include helpful fields such as `eventId`, event type, destination, `correlationId`, publication ID if available, and consumer name. Avoid logging full payloads when payloads contain sensitive data. Metrics should use labels with controlled cardinality; do not use per-event UUIDs as metric labels, as that creates excessive time-series cardinality.

When a publication gets stuck, operators need to determine whether the fault lies in the producer, broker connection, routing configuration, or consumer. Only retry after understanding the failure condition and evaluating duplicate-processing impact. For invalid or schema-incompatible messages, establish controlled quarantine, consumer remediation, or message transformation workflows.

## 12. Security when publishing events

When an event leaves the application, data crosses a new trust boundary. Externalization design must account for:

- **Connection authentication:** producers and consumers use distinct identities rather than sharing broad credentials across applications.
- **Authorization:** producers only have write access to required targets; consumers only have read access to the topics or queues they need.
- **Transport encryption:** enable TLS according to broker and deployment environment standards.
- **Secret management:** store credentials in a secret manager or secure configuration mechanism.
- **Data minimization:** emit only fields needed for the integration purpose.
- **Retention:** define message retention periods and deletion procedures per business, legal, and operational requirements.
- **Auditing:** record producer, consumer, and broker administration operations per platform capabilities.

An externalized event may be received by multiple consumers. Before adding a new field, verify who is authorized to read that data and whether sharing it fits the integration purpose.

## 13. Common design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Externalizing every application event | Leaks internal details and creates unnecessary external contracts | Only mark events selected as integration contracts |
| Sending raw entities or object graphs | Large payloads, hard serialization, and data leakage | Create immutable, minimal event DTOs |
| Treating message send success as consumer completion | Producer misinterprets business state in receiving system | Use reply events or separate confirmation mechanisms when needed |
| Assuming exactly-once delivery | Consumers may produce duplicate side effects | Idempotency keys, inbox tables, and unique constraints |
| Neglecting schema management | Version skew across deployments causes deserialization errors | Versioning and compatibility testing |
| Testing solely with mocks | Misses adapter, serializer, broker, or transaction bugs | Add integration tests |
| Using one routing key for all event types without convention | Consumers receive wrong streams or ACLs become hard to manage | Design destinations and routing by bounded context |
| Logging entire payloads | Increases data exposure risk and log volume | Log required metadata and identifiers |
| Retrying invalid messages infinitely | Creates error loops and wastes resources | Classify errors, bound retries, and use dead-letter queues |

Another mistake is letting consumers depend on the producer's transactions or database. Once an event passes through a broker, consumers must process based on the message contract and data they own. If additional information is needed, consumers use published APIs or receive supplementary events rather than directly accessing the producer's internal database.

## 14. Adoption workflow in a module

When introducing externalization into a business flow, proceed in the following order:

1. Identify which systems need to know about the event and why asynchronous communication is appropriate.
2. Select the business event that occurred, and identify the bounded context owning the event and intended consumers.
3. Design an immutable integration event with an identifier, timestamp, and contract version.
4. Annotate events to externalize with `@Externalized` and an appropriate routing target.
5. Add the corresponding broker integration and configure connections, security, serializers, and destinations.
6. Use a persistent Event Publication Registry and appropriate transaction manager to track pending publications.
7. Design consumers with schema validation, idempotency, retries, and dead-letter handling.
8. Test serialization, routing, commit/rollback, broker failures, and duplicate message delivery.
9. Set up metrics, logs, traces, alerts, and recovery workflows for failed publications/messages.
10. Manage versions and retention so producer, broker, and consumer can be deployed independently.

Spring Modulith helps mark and externalize application events in a way aligned with modular architecture, while broker integrations handle communicating with messaging infrastructure. When events are designed as public contracts, publications are durably tracked, and consumers safely handle duplicate deliveries, systems can coordinate asynchronously while preserving data ownership and business boundaries.
