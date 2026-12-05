# `@Externalized` in Spring Modulith

In a Spring Modulith application, application events allow modules to communicate without calling each other's services directly. When an event needs to be forwarded to an external system or another application, an additional externalization boundary is required: determining which events are published, which destination they are sent to, what data forms the integration contract, and how failures during sending are handled.

Spring Modulith provides the `@Externalized` annotation to mark an event type for externalization. The annotation expresses intent right where the event is declared; the externalization configuration and transport adapter handle mapping the event to an external message. As a result, a business module can publish a domain-meaningful event without knowing about the broker, topic, or connection details of receiving systems.

## 1. What problem does externalization solve?

Suppose the `orders` module completes an order. The `billing` module in the same application can listen to the application event to update payment status. An analytics system or external fulfillment service also needs to know that the order is completed.

If the `orders` module directly invokes an HTTP or Kafka client, business code becomes coupled to transport protocols and infrastructure configuration. If it calls each receiving module's service directly, modules become tightly coupled to one another. Externalization establishes a dedicated path for messages crossing the application boundary:

```mermaid
flowchart LR
    A[orders module] --> B[Application event]
    B --> C[Event Publication Registry]
    C --> D[Externalization]
    D --> E[Transport adapter]
    E --> F[Broker or target system]
    F --> G[Receiving application]
    B --> H[Internal module listener]
```

Application events remain the internal communication mechanism between modules. Externalization selects a subset of those events to forward outside. Both flows can originate from a single event, yet have different lifecycles, data contracts, and operational requirements.

Externalization is useful when you need to:

- Notify other applications about a business event that occurred.
- Integrate with a message broker or data processing platform.
- Keep the publishing module independent of transport details.
- Track publications, recover from delivery errors, and control replay.
- Maintain a stable integration contract even as internal module structure changes.

## 2. Marking events with `@Externalized`

Place `@Externalized` on the event type you want to publish externally. For example:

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

The value in the annotation declares the target that the externalization configuration uses to route the event. The target is a logical destination identifier at the integration layer; how the target maps to an exchange, topic, queue, destination, or endpoint depends on the transport adapter and application configuration. Do not assume the target name is always identical to the physical topic name across all environments.

Only mark events that genuinely belong to the external contract. An event intended solely for internal modules generally does not need externalization. If every event is forwarded outside, the application leaks implementation details, increases traffic, and forces receiving systems to depend on changes that are meaningless to them.

Event names and target names should be stable, clear, and aligned with domain language. For instance, `orders` or `order-completed` is more meaningful than a name derived from a Java package or internal class name. Renaming a target can affect broker configuration, access permissions, and consumers; treat it as an integration contract change.

## 3. Publishing events from a business module

A module publishes events through `ApplicationEventPublisher`. An event should describe something that has happened, such as `OrderCompleted`, rather than requesting an action like `CompleteOrder`. Past-tense events make it clear to consumers that this represents a confirmed state change.

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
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

This example focuses on the event publishing flow; the repository and entity are application components. Publishing the application event inside a transaction allows the event publication infrastructure to coordinate recording the publication with the business transaction according to the configured persistence mechanism. External consumers should only observe the event once the business change has committed successfully.

Do not place an entire JPA entity in the payload simply because it is already available in the service. An entity may hold lazy relationships, internal data, sensitive information, or a structure that changes frequently. Create an integration payload with the fields consumers actually need. The payload should be a self-contained snapshot at the moment the event occurred, rather than forcing consumers to call back to the publishing module to reconstruct prior state.

## 4. Separating internal events from integration contracts

An application event may carry information appropriate for listeners within the same application, yet be too detailed or unstable to publish externally. You can use a dedicated event type for the integration contract, or map an internal event to an external event in the externalization configuration.

For example, an internal event might contain entities or data used across multiple processing steps. An external event only publishes stable fields:

```java
public record OrderCompletedIntegrationEvent(
    UUID eventId,
    UUID orderId,
    String orderNumber,
    Instant completedAt,
    int schemaVersion
) {}
```

When choosing a payload, answer these questions:

- What data does the consumer need to process the event without querying back to the publishing module?
- Which fields are stable identifiers and which are purely for display?
- Which data must not leave the application?
- Can the data types and timestamp formats be read by consumers in other programming languages?
- Is a schema version needed to evolve the contract in the future?

Never publish passwords, access tokens, credentials, sensitive payment data, or personal data beyond the integration purpose. Masking data in logs is no substitute for restricting the payload from the start.

## 5. Configuring the externalization pipeline

`@Externalized` expresses the event type and target to externalize. For messages to actually reach other systems, the application still needs appropriate externalization and transport configuration. Depending on the Spring Modulith version, dependencies, and chosen infrastructure, this can use a provided integration module or an application-implemented adapter.

When configuring, clearly define these responsibilities:

| Responsibility | Questions to answer |
|---|---|
| Event selection | Which event types are eligible for externalization? Is `@Externalized` used as the selection criterion? |
| Target resolution | Which destination does the annotation's target map to in each environment? |
| Mapping | How is the Java payload converted into the message structure? |
| Serialization | Is JSON, Avro, or another format used? How is the schema managed? |
| Transport | Is delivery over Kafka, AMQP, JMS, or another protocol? |
| Confirmation | When is a publication considered complete? How does the adapter determine send success? |
| Errors | How are exceptions recorded, retried, and escalated to an actionable state? |

Business modules should not instantiate broker clients or choose topics directly. Keep transport configuration in the infrastructure layer. If you change brokers, the publishing module still emits the same event contract; the adapter handles changing how it is sent.

The following diagram illustrates component boundaries, not the concrete API of any specific adapter:

```mermaid
flowchart TD
    A[Event with @Externalized] --> B[Resolve target]
    B --> C[Map to external message]
    C --> D[Serialize payload]
    D --> E[Transport adapter]
    E --> F{Broker acknowledged?}
    F -->|Yes| G[Mark publication complete]
    F -->|No| H[Record error and retry]
```

Specific bean names, dependencies, and configuration APIs must match the Spring Modulith version and adapter in use. Avoid copying configuration from another version without verifying compatibility, especially when upgrading the events module or changing the persistence mechanism.

## 6. Targets and message routing

The target in `@Externalized` decouples publishing intent from physical addresses. A single target can be mapped to environment-specific destinations:

| Environment | Logical target | Illustrative destination |
|---|---|---|
| Local | `orders` | Local topic or queue |
| Staging | `orders` | Staging destination |
| Production | `orders` | Production destination with dedicated ACLs |

The destination names in the table are examples only. Target values must not contain credentials, hostnames, or environment-dependent addresses. Those belong in deployment configuration or secret management.

If you need routing by tenant, order type, or data region, define explicit routing rules and restrict allowed values. Do not concatenate arbitrary payload data into destination names, as that can create an uncontrolled number of topics/queues or open paths to deliver messages to unintended destinations. With brokers that support partition keys or routing keys, use the adapter's corresponding mechanism and verify that ordering is only guaranteed within the exact scope the broker promises.

A stable target also makes access control easier to manage. Each producer should only have permission to send to required destinations; each consumer should only read destinations serving its responsibilities. Do not grant broad permissions just to simplify externalization configuration.

## 7. Designing message contracts and serialization

External messages are contracts between systems. Do not let the contract depend directly on Java package names, class names, Hibernate proxies, or how Jackson happens to serialize an arbitrary object.

An envelope can hold shared metadata alongside the business payload:

```json
{
  "eventId": "b3b2f49d-0f7d-4b8d-a22a-4bfbf93fda10",
  "eventType": "order.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T12:30:00Z",
  "producer": "order-service",
  "correlationId": "a3b5d82e-7f31-4f24-8cc8-9e3bcb9e7b55",
  "payload": {
    "orderId": "1fd6e0ea-3f30-46ca-bf7b-08ed0d8863c0",
    "orderNumber": "ORD-2026-1042"
  }
}
```

This is an example contract structure, not a mandatory envelope format automatically generated by `@Externalized`. The application and consumers must agree on the actual format through the adapter and serializer.

Commonly useful fields:

- `eventId`: unique identifier, stable across retries and replays.
- `eventType`: contract-level event type name, independent of Java class names.
- `schemaVersion`: version of the payload structure.
- `occurredAt`: timestamp when the business event occurred, following a clear timezone convention.
- `producer`: system publishing the event.
- `correlationId` or `traceId`: links processing steps across multiple services.
- `payload`: curated business data.

When serializing, verify formatting for UUIDs, enums, decimals, timestamps, nulls, and character encoding. Avoid relying on JSON property order. Consumers should ignore unknown fields when the contract permits, while explicitly handling missing or mistyped required fields.

## 8. Evolving schemas without breaking consumers

Producers and consumers are often deployed at different times. A payload change can reach an older consumer before the consumer is upgraded. Therefore, prefer compatible changes:

- Adding optional fields with sensible defaults is usually more compatible than changing types or removing fields.
- Do not change the meaning of an existing field within the same schema version.
- Keep the event ID and event type stable across retries.
- For incompatible changes, publish a new schema version and plan consumer migration.
- Retain the ability to read old messages during any period when replays or backlogged messages still exist.

Never reuse the same event type for two different business meanings. If an old event needs to change its meaning, create a new event type so consumers can distinguish them.

## 9. Transactions, publication registry, and reliability

When an event is published inside a business transaction, two outcomes must be coordinated: committing the business data and recording the publication. If the application sends a message externally before the transaction commits and the transaction then rolls back, consumers may observe an event describing a change that was never persisted. Conversely, if the data commits but sending is skipped completely, external systems do not receive the required information.

The Spring Modulith Event Publication Registry tracks application event publications to relevant listeners. With appropriate persistence configuration, the registry stores publication status so the application can identify incomplete publications and support recovery. Externalization participates in this event publication mechanism according to the configuration and integration in use.

Key principles to uphold:

- Recording events/publications must coordinate with the business transaction according to the configured persistence mechanism.
- Only treat a publication as complete when the adapter confirms delivery according to the semantics it provides.
- If the process stops after the broker receives the message but before the registry records completion, reprocessing may send the message again.
- Retrying a publication does not equate to exactly-once delivery.
- Consumers must prevent duplicate processing using an event ID or idempotency key.

The registry does not replace every broker mechanism. It tracks publications on the application side; the broker still has its own acknowledgements, retention, partitions, consumer offsets, and delivery semantics. When designing an end-to-end flow, understand both layers and determine which layer owns retries.

## 10. Retries and externalization error handling

Send failures can stem from temporary broker unavailability, network timeouts, authentication errors, missing destinations, unserializable payloads, or incompatible schemas. Classify errors to choose the recovery strategy:

| Error category | Handling approach |
|---|---|
| Transient network or broker error | Retry with backoff and jitter |
| Rate limiting or overloaded broker | Throttle send rate, retry under rate-limit policy |
| Expired credentials or misconfigured ACL | Alert and fix configuration; avoid tight retry loops |
| Invalid payload | Move to quarantine or actionable state; do not retry indefinitely |
| Incompatible schema | Fix contract/serializer or deploy compatible consumer |
| Wrong destination | Fix target mapping and verify send permissions |

Exponential backoff with jitter prevents multiple instances from retrying in lockstep:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
next_attempt_at = now + delay
```

Bound the number of attempts or retry duration per error category. Record the error type, timestamp, attempt count, and event ID for investigation. When a publication cannot recover automatically, establish a controlled intervention or replay procedure; never delete error records just to make a queue look clean.

Avoid creating unbounded retry loops across multiple layers. For example, the application might retry sending, the broker might redeliver, and the consumer might also retry processing. If all three layers retry independently, actual delivery attempts can multiply rapidly. Clearly define retry responsibilities across producer, broker, and consumer.

## 11. Consumer idempotency

Externalization typically must tolerate duplicate message delivery. A classic scenario is when the broker receives a message, but the producer stops before recording publication completion. When the application recovers and resends, the consumer receives the same event a second time.

The consumer should persist processed event IDs in the same transaction as its business state change. For example, an Inbox table with a unique key on consumer and event:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(200) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

High-level processing flow:

```text
BEGIN
  attempt to insert (consumer_name, event_id) into processed_event
  if event ID already exists:
      skip duplicate business side effects
  if insert succeeds:
      apply business state changes
COMMIT
```

If recording the Inbox entry and updating business state happen in separate transactions, the consumer could mark an event as processed even though the business update failed, or apply the change twice upon redelivery. For side effects outside the database, such as calling a payment API, use an idempotency key supported by the target system or persist request state for reconciliation.

Do not use timestamps or payload content as deduplication keys if they are not unique. The event ID must be generated once for the business event and remain unchanged across every retry, redelivery, and replay of that event.

## 12. Keeping module boundaries and contracts stable

Externalization should not turn a business module into a place that manages external system details. The publishing module only needs to know that an integration event occurred. The adapter handles protocols, serialization, authentication, transport retries, and destination mapping.

Design rules:

- Use domain-meaningful event contracts; do not publish entities or repository models directly.
- Only externalize events that external consumers genuinely need.
- Do not let publishing modules import Kafka, AMQP, or target-system clients just to send events.
- Manage targets and mappings centrally in integration configuration.
- Preserve backward compatibility for consumers during rolling deployments or replays.
- Assign an owner for each event contract and a notification process for changes.

If multiple consumers need the same event, the producer does not need to know the list of consumers. Let the broker or integration layer distribute via subscriptions. This reduces coupling between the producer and each consumer's deployment lifecycle.

## 13. Security and operations

External events may traverse shared brokers or leave the application's trust boundary. Use TLS, service-to-service authentication, per-target ACLs, and secret management for credentials. Grant send and receive permissions following the principle of least privilege.

For sensitive data, explicitly decide whether it may be sent externally, which consumers are authorized to receive it, and how long messages are retained. Broker retention, dead-letter copies, and logs can all extend data lifetime. Account for data deletion or redaction according to system policy.

Observe the externalization pipeline with metrics such as:

- Count of pending publications and completed publications.
- Age of the oldest pending publication.
- Send success, timeout, and error rates by target.
- Retry counts, publications requiring manual intervention, and recovery duration.
- Latency from `occurredAt` to consumer receipt or processing.
- Count of duplicate messages detected and skipped by consumers.

Logs should include `eventId`, event type, target, producer, correlation/trace ID, attempt number, and error type. Do not log the full payload if it contains sensitive data. Use metrics with bounded labels; avoid putting order IDs or user IDs into high-cardinality metric labels.

## 14. Testing externalization

Tests should verify both the intent to externalize and the outcome at the transport boundary. Do not only assert that an application event was published internally.

Scenarios to cover:

| Scenario | What to verify |
|---|---|
| Event with `@Externalized` | Event is selected by externalization configuration |
| Unmarked event | Event does not inadvertently leave the application |
| Different targets | Messages map to the correct destinations |
| Transaction commit | Publication is processed after commit as configured |
| Transaction rollback | No message is published for rolled-back changes |
| Transport error | Publication records failure and retries per policy |
| Broker receives but producer loses response | Resending does not cause duplicate business effects in consumer |
| Payload changes | Consumer is compatible with the published schema version |
| Invalid permissions | Auth/ACL errors are observed and handled appropriately |

In unit tests, you can verify event types, targets, and mappings with a fake adapter. In integration tests, use a test broker or corresponding container to verify actual serialization, routing, and acknowledgements. Transaction tests should use an appropriate database/persistence setup to confirm the publication registry records entries accurately. Do not rely on mocks to draw conclusions about broker or transaction semantics.

## 15. Production readiness checklist

- [ ] Only events required for integration are annotated with `@Externalized`.
- [ ] Targets have stable names and map to environment-specific destinations.
- [ ] Payloads are integration contracts independent of internal entities and packages.
- [ ] Events include stable event IDs, event types, and schema versions.
- [ ] Serialization is verified with corresponding consumers or schema registries.
- [ ] Externalization only publishes committed business changes.
- [ ] Persistence and Event Publication Registry are properly configured.
- [ ] Transport adapters clearly define send success conditions and retries.
- [ ] Consumers implement idempotency to handle redelivery and replay.
- [ ] Retry limits, backoff, jitter, and handling procedures for persistent failures are in place.
- [ ] TLS, authentication, ACLs, and secret management are configured per target.
- [ ] Metrics, logs, and alerts exist for stuck or continuously failing publications.
- [ ] Tests cover transactions, routing, serialization, and transport failures.

`@Externalized` clearly declares which events cross the application boundary and their logical targets. For externalization to be reliable, pair the annotation with stable message contracts, version-appropriate adapter configuration, publication persistence, bounded retries, and idempotent consumers. When these responsibilities sit in the right layers, business modules can publish events without becoming tightly coupled to brokers or receiving systems.
