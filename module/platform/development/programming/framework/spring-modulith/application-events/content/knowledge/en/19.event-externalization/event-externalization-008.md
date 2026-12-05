# Forwarding Events Externally

*Delivering application events from Spring Modulith modules to brokers or external systems*

An application event typically begins as an internal message between modules within the same application. When a module needs to notify another service, another process, or an external application, that message must cross the process boundary. Spring Modulith supports this through **event externalization**: marking events to be sent outward, identifying targets, and using an appropriate transport integration to turn events into external messages.

Externalization keeps the publishing module free from knowing details about receiving systems or transport protocols. The business module merely publishes an event describing what occurred; the integration layer translates the event into a message suitable for the broker or target system. As a result, module boundaries stay clear as the application scales across multiple processes.

## 1. When do you need to externalize an event?

Suppose the `orders` module completes an order. Within the same application, the `inventory` module can receive `OrderCompleted` to update internal data. A separately running analytics service also needs to know the order completed to update reports. If the `orders` module called the analytics service's API directly, it would have to know that service's address, protocol, authentication mechanism, and error handling. Those details introduce unnecessary coupling.

Instead, the `orders` module emits an event describing the business occurrence. Spring Modulith processes internal events while externalization converts annotated events into messages sent to the configured target. The analytics service receives the message under an agreed contract without depending on implementation classes in the `orders` module.

| Need | Approach |
|---|---|
| Another module in the same application needs to react to an event | Application events and internal listeners |
| Another service or process needs to receive an event | Externalize the event via a broker or integration adapter |
| Publishing module needs to call a service and get an immediate result to decide next steps | Use an appropriate synchronous API; events do not replace queries or commands needing instant responses |
| A system needs to read current state rather than consume changes | Provide a query API or data projection; do not use events as a queryable datastore |

Externalization suits asynchronous notifications about facts that have happened. It is not an RPC mechanism and does not guarantee the receiving system responds immediately within the publisher's transaction.

## 2. Defining events as external contracts

When an event is used purely internally, its structure often mirrors the publishing module's model. When an event crosses a process boundary, that structure becomes an integration contract. Therefore, design the payload intentionally and include only data the receiver needs.

An event can be defined as an immutable Java record:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant completedAt,
    int schemaVersion
) {}
```

Each field plays a clear role:

- `eventId` is a stable identifier for the event emission, useful for idempotency, reconciliation, and tracing.
- `orderId` identifies the related business object without sending the entire order entity.
- `completedAt` expresses when the event occurred under an agreed time convention, typically UTC.
- `schemaVersion` lets receivers recognize the payload structure version when the contract evolves.

Do not send raw JPA entities, objects with lazy relationships, objects carrying credentials, or full aggregates just because receivers might need a few fields. Small, immutable payloads independent of storage structure are easier to maintain. If receivers need additional data, consider adding compatible fields or offering a query API by business identifier.

## 3. Marking events to forward externally

Spring Modulith provides the `@Externalized` annotation to mark events for externalization and declare a target identifier. Example:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant completedAt,
    int schemaVersion
) {}
```

The value `orders` is the externalization target identifier. The transport integration selected by the application interprets this target according to its configuration, such as mapping to a destination or topic. Agree on target conventions between the event-publishing team and broker operations team; target names in annotations do not automatically create topics or configure broker ACLs.

The business module continues emitting events via Spring's application event mechanism inside its transaction:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCompletionService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderCompletionService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
            UUID.randomUUID(),
            orderId,
            clock.instant(),
            1
        ));
    }
}
```

This example illustrates responsibility boundaries: the business service updates the order and emits the event within the same transaction; it never calls the broker directly. The externalization mechanism picks up the annotated event and forwards it according to the declared target. Types `Order`, `OrderRepository`, and `Clock` represent application components.

## 4. Externalization flow and transactions

Externalization must coordinate with transactions to avoid emitting messages for uncommitted business changes. High-level flow:

1. The business service updates the aggregate inside a transaction.
2. The service publishes an application event annotated with `@Externalized`.
3. Once the transaction commits, the externalization integration picks up the publication and transforms the payload into a message per configuration.
4. The adapter sends the message to the broker or target system.
5. Once delivery is recorded as complete, the corresponding publication status is updated according to the configured publication tracking mechanism.
6. Independent consumers receive the message, decode the payload, and process it per contract.

```mermaid
flowchart LR
    A[Business module] -->|transaction + publish event| B[(Database)]
    A --> C[Event publication]
    C --> D[Externalization adapter]
    D -->|serialize and send| E[(Broker or target system)]
    E --> F[External consumer]
    F --> G[(Consumer datastore)]
```

The diagram shows logical components. Exact publication storage and adapter implementations depend on the Spring Modulith version, persistence type, and messaging technology integrated into the application.

Never send messages directly to a broker before the business transaction commits. If the broker receives a message while the database transaction rolls back, external systems observe an event that does not match committed state. Conversely, if the transaction commits but the application stops before sending, the event may not yet reach the broker. The Event Publication Registry and proper externalization configuration help track pending publications so delivery can recover.

## 5. Choosing an adapter and configuring destinations

`@Externalized` identifies which events to forward and their target identifiers. The application still requires the corresponding transport integration. Depending on architecture, the target may be Kafka, an AMQP broker, or another messaging system. Select an integration module compatible with your Spring Modulith version and configure serializers, destinations, connections, authentication, and error policies according to that integration's documentation.

When designing configuration, answer these questions:

- Which topic, exchange, queue, or destination does the target identifier map to?
- Is the event serialized as JSON or a schema-backed format? What are the formatting rules for UUIDs, timestamps, and enums?
- How is the message key or partition key chosen to preserve ordering within the needed business scope?
- Are headers required for event ID, correlation ID, trace context, content type, and schema version?
- What TLS, credentials, ACLs, and message size limits does the broker enforce?
- Are timeouts, retries, dead-letter destinations, and alerts configured on the adapter or broker?

For example, for `OrderCompleted`, the message contract might be represented in JSON as:

```json
{
  "eventId": "6d947d20-5b1c-45c6-a6d6-87c7c96d9f12",
  "orderId": "7b0e0d16-37b1-4b77-9a4d-bc7c7a8d8a01",
  "completedAt": "2026-11-25T10:15:30Z",
  "schemaVersion": 1
}
```

This is an illustrative payload, not a default serializer configuration. Both sides must agree on field names, timestamp formats, nullability rules, and unknown-field handling. Do not assume every adapter adds the same headers or translates targets to topic names using identical rules.

## 6. Reliability: publication registry, retries, and idempotency

Sending messages over a network can encounter timeouts, temporary broker outages, connection drops, or slow consumers. A send attempt may be accepted by the broker before the application records completion. On retry, the same event can appear multiple times on the receiving side.

Spring Modulith's Event Publication Registry tracks delivery status for managed listeners or externalization targets. When integrated with durable publication storage, the application can identify incomplete publications and recover using appropriate retry/resubmission mechanisms. The registry helps detect unfinished work; it does not make broker messaging end-to-end exactly-once.

Consumers must be idempotent. A common implementation pattern is persisting processed event IDs in the same transaction that updates consumer data:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void handle(OrderCompleted event) {
    if (inbox.existsById(event.eventId())) {
        return;
    }

    orderReadModel.markCompleted(
        event.orderId(),
        event.completedAt()
    );
    inbox.save(new ProcessedEvent(event.eventId()));
}
```

A unique constraint on `eventId` in the inbox prevents two concurrent consumer workers from processing the same event simultaneously. Updating the read model and recording the event must reside in the same transaction. If the consumer calls external services, pass an idempotency key or use a separate reconciliation process because the consumer's database transaction cannot span external systems.

Retries should distinguish transient errors from non-recoverable errors. Timeouts or connection failures can retry with backoff and jitter; malformed schemas or business rule violations must move to controlled handling. Set retry limits, monitor overdue publications, and define clearly how messages enter dead-letter flows if the broker or adapter supports them.

## 7. Designing contracts that can evolve

Producers and consumers are often deployed at different times. Therefore, payload changes must preserve cross-version compatibility.

- Prefer adding optional fields with sensible defaults instead of changing the meaning of existing fields.
- Never change data types, units of measure, or business meaning of a field without a migration plan.
- Keep consumers capable of ignoring unknown fields when format and serializer allow.
- When incompatible changes are required, release a new schema or event version with a transition period.
- Maintain example payloads and contract tests so producers and consumers verify shared interpretation.

Do not use Java class names or internal packages as long-term contracts. Consumers in other languages need to understand messages through schemas and data conventions independent of the producer's classpath.

## 8. Security and observability

External events can cross outside the application's trust zone. Send only fields required by consumers, strip secrets and unnecessary personal data, encrypt connections, and restrict publish/subscribe permissions per target. If a payload requires sensitive data, consider sending a reference identifier so consumers query via a controlled API.

To operate effectively, observe producer, broker, and consumer sides alike. Useful indicators include:

- Count of publications awaiting externalization, age of the oldest publication, and retry counts.
- Send success rate, errors per target, timeouts, and publish latency.
- End-to-end latency from when the event occurred to when the consumer finishes processing.
- Consumer lag, retry or dead-letter message counts, and duplicate event rate.
- Event ID, correlation ID, and trace ID to link logs between producer and consumer.

Do not log full payloads by default. Logging identifiers, target, status, and error reasons usually suffices for investigation with lower exposure risk. Clocks across systems should be synchronized; event occurrence time and message receipt time are distinct concepts.

## 9. Testing externalization

Tests must cover contracts, emission timing, transport failures, and consumer behavior. Organize the following test cases:

1. **Annotated events:** verify `@Externalized` events route to the desired target and unmarked internal events are not emitted externally.
2. **Transaction rollback:** fail the publisher transaction and verify no message representing uncommitted changes is emitted.
3. **Serialization:** verify JSON or wire format has expected fields, data types, timestamps, and schema version per contract.
4. **Temporary broker outage:** simulate connection errors, confirm publications remain recoverable, and verify retries follow policy.
5. **Duplicate consumer receipt:** send the same event ID multiple times and verify business side effects apply only once.
6. **Schema compatibility:** verify current consumers process new-version payloads according to agreed compatibility rules.
7. **Observability:** verify logs, metrics, and traces carry sufficient identifiers to follow events across processes.

Integration tests should use a test broker or simulation environment compatible with the real adapter. Mocking a publisher can verify event selection logic, yet does not prove serializers, connections, permissions, retries, or broker routing work properly.

## 10. Deployment and incident handling workflow

Before enabling externalization in production, publishing and receiving teams must align on schemas, targets, permissions, retention policies, retries, and dead-letter ownership. Deploy schema-compatible consumers first, then enable producer emission; monitor pending publications and latency to catch misconfigurations early.

When messages do not reach consumers, inspect in order: did the publisher transaction commit; is the event marked externalized; did the registry record the publication; does the target map properly; can the adapter connect with publish permissions; did the broker receive the message; and are consumers subscribed and processing successfully. Use event IDs and correlation IDs to distinguish unsent messages, failed sends, and sent messages awaiting consumer processing.

Do not replay an event by generating a brand-new event merely to work around a transport failure. If the original publication is still stored and resubmittable, use the publication registry's recovery mechanism or designed operational procedure. If business data must be replayed manually, preserve the idempotency identifier and document reconciliation clearly so consumers do not apply side effects twice.

## 11. Key takeaways

- Application events represent business facts; `@Externalized` marks events to cross process boundaries and declares a target identifier.
- Business modules emit events inside transactions; externalization adapters handle delivering messages to external systems.
- External payloads are integration contracts: small, immutable, identifiable, and backed by a schema evolution strategy.
- The publication registry supports tracking and delivery recovery; retries can still produce duplicate messages, so consumers must be idempotent.
- Security, routing, serialization, observability, and broker testing are integral parts of externalization design.

By separating event contracts from persistence models, using `@Externalized` to declare outbound intent, and operating adapters alongside a controlled publication registry, Spring Modulith lets applications extend communication from internal modules to independent systems while keeping business boundaries clear.
