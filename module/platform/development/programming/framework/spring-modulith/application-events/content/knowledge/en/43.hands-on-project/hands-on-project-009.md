# Externalizing an Event

In this hands-on exercise, we publish an application event from a Spring Modulith application to a message broker so another process can receive and process it. The running example is the Order module publishing `OrderConfirmed` after an order is confirmed; an external consumer receives the event to update the fulfillment system.

The goal is to keep the business contract independent of messaging infrastructure. The Order module only announces the `OrderConfirmed` fact; the externalization adapter is responsible for converting the event into a message and sending it to the configured destination. The external consumer is responsible for deserializing, validating the message, processing it idempotently, and recording its own outcome.

In Spring Modulith, `@Externalized` marks an event for externalization and declares its target. For the event to actually leave the process, the application also needs the corresponding broker integration adapter, serializer, and connection configuration. The annotation does not automatically create topics/queues, grant broker permissions, or guarantee that consumers have succeeded.

## 1. Expected Outcomes

After completing this exercise, you will be able to:

- Design an event contract with clear ID, aggregate version, and schema version.
- Annotate an event with `@Externalized` and specify a destination.
- Publish the event from a use case inside a business transaction.
- Configure an integration adapter to send the event to a broker.
- Verify the actual message produced with the expected payload and metadata.
- Build a consumer that receives messages and handles duplicates safely.
- Observe publish failures, retries, backlog, and deserialization errors.
- Distinguish internal publications, externalization, and successful consumer processing.

Sample flow:

```mermaid
flowchart LR
    A[Order module] --> B[OrderConfirmed event]
    B --> C[Spring Modulith @Externalized]
    C --> D[Externalization adapter]
    D --> E[(Message broker)]
    E --> F[Fulfillment consumer]
    F --> G[(Fulfillment database)]
```

In this example, the broker can be Kafka or RabbitMQ. Choose a broker for which your project has an integration adapter compatible with your Spring Modulith version. Contract design, publisher, and consumer steps are similar; destination, serializer, acknowledgment, and dependency configuration differ by adapter.

## 2. Defining Boundaries and Responsibilities

Before writing code, clarify who owns each part:

| Component | Responsibility |
| --- | --- |
| Order module | Decides when an order is confirmed and publishes the domain event. |
| Event contract | Describes the fact that occurred and the minimal data consumers need. |
| Spring Modulith externalization | Identifies events to send externally and coordinates via the configured integration. |
| Broker adapter | Converts events to messages, resolves destinations, and performs publishing. |
| Broker | Stores/routes messages according to configured retention, routing, and delivery semantics. |
| Fulfillment consumer | Deserializes, validates the contract, deduplicates, and executes its business logic. |
| Observability | Tracks publishing, consumer lag, retries, DLQs, and business status. |

Do not let the Order use case depend directly on `KafkaTemplate`, `RabbitTemplate`, or queue names. Doing so couples the business module to infrastructure details and makes changing brokers harder. The use case simply publishes the event; externalization is declared on the event contract and handled by the adapter.

## 3. Designing the Event Contract

An event must describe an event that has occurred, not a request for the consumer to execute. `OrderConfirmed` states that an order has been confirmed; it is not a `ConfirmOrder` command sent to another system.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        BigDecimal totalAmount,
        String currency,
        Instant occurredAt,
        int schemaVersion
) {
    public OrderConfirmed {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Event identity and time are required");
        }
        if (aggregateVersion < 1 || schemaVersion < 1) {
            throw new IllegalArgumentException("Versions must be positive");
        }
        if (totalAmount == null || totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Total amount must be non-negative");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }
}
```

Each field has a specific purpose:

- `eventId`: unique identifier of the event emission; preserved across retries/redeliveries.
- `orderId`: identifier of the source aggregate.
- `aggregateVersion`: version of the Order state at emission time.
- `totalAmount` and `currency`: snapshot required if the consumer needs the exact confirmed amounts.
- `occurredAt`: business timestamp when the fact occurred, in UTC.
- `schemaVersion`: version of the wire contract.

Do not include JPA entities, full customer profiles, access tokens, payment credentials, or object graphs in the payload. If Fulfillment needs a shipping address, decide explicitly whether a snapshot at confirmation time is needed or whether it can be retrieved via an API protected by `orderId`/reference. Do not let consumers infer historical values by querying mutable current state.

## 4. Marking the Event for Externalization

Mark the event with Spring Modulith's annotation:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        BigDecimal totalAmount,
        String currency,
        Instant occurredAt,
        int schemaVersion
) {
    // Constructor validation like the example above.
}
```

`orders` is the logical target/destination used by the adapter according to the broker integration. Target names must align with topic, exchange, or destination mapping configuration. Do not assume this string automatically creates a topic/queue on the broker.

Some integrations support expressions or dynamic target mappings. Use them only when there is a clear routing need; dynamic destinations require an allowlist so payload data cannot create arbitrary topics/queues. For a first hands-on project, a fixed target keeps observation and testing simple.

## 5. Publishing the Event from the Use Case

The publisher uses `ApplicationEventPublisher`. It does not call the broker directly and does not need to know which adapter will externalize the event.

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion(),
                order.getTotalAmount(),
                order.getCurrency(),
                clock.instant(),
                1
        ));
    }
}
```

The event is published within the use case's transaction. When externalization must reflect a committed business change, configure and test the integration so recording the publication does not produce messages for rolled-back transactions. Spring Modulith and the persistence/externalization adapters must be configured according to supported transaction semantics; never assume every broker publish automatically participates in a database transaction.

If the order does not exist, is invalid, or the transaction rolls back, the event must not be treated as a fact that occurred. Do not publish events before validating business state and establishing the transaction boundary.

## 6. Adding the Broker Integration Adapter

Select an integration supported by Spring Modulith for your broker and project dependency version. Manage versions via compatible Spring Boot/Spring Modulith BOMs; do not mix adapter modules from incompatible releases.

General configuration steps:

1. Add the appropriate externalization/broker integration dependency.
2. Configure bootstrap/server endpoints, authentication, and TLS.
3. Configure the serializer for the event contract and metadata.
4. Map the `orders` target to the desired topic/queue/exchange.
5. Provision destinations and producer/consumer permissions on the broker infrastructure.
6. Configure timeouts, retries, and publish confirmations per adapter.
7. Start the application and confirm the adapter is activated by auto-configuration/bean configuration.

Artifact names, property prefixes, and destination declarations depend on the Spring Modulith version and broker type. Consult the reference documentation for the chosen adapter and match the application's version line. Do not copy properties from a Kafka adapter to RabbitMQ or vice versa.

Examples of configuration values needed (names below are conceptual descriptions, not literal property keys):

| Configuration Group | Example Value to Define |
| --- | --- |
| Broker endpoint | `localhost:9092` for local Kafka |
| Destination | `orders` |
| Serialization | JSON or agreed schema format |
| Producer identity | Dedicated service account for the Order application |
| Security | TLS, broker ACLs, and secrets from a secret manager |
| Publish timeout | Time limit waiting for broker acknowledgment |
| Retry | Attempts, backoff, jitter, and exhaustion handling |

Do not commit passwords, SASL secrets, certificate private keys, or credentials to the repository. For local environments, use dedicated profiles and mock credentials.

## 7. Mapping the Target to a Broker Destination

The externalization target is a logical name on the event contract. The adapter maps that target to an actual destination.

Expected mapping example:

| Event Contract | Target | Broker Destination |
| --- | --- | --- |
| `OrderConfirmed` | `orders` | Topic `orders` or queue/exchange binding per adapter |

For Kafka, define topic, partition count, replication factor, retention, key, and consumer group. For RabbitMQ, define exchange type, routing key, queue, binding, durability, and dead-letter exchange. Do not apply a single routing model across both brokers.

Message keys should preserve per-aggregate ordering when required by business rules. In Kafka, using `orderId` as the key typically routes events for the same order to the same partition. This does not provide global ordering across all orders. In RabbitMQ, ordering depends on queues, consumer concurrency, requeuing, and routing configuration.

## 8. Choosing a Serializer and Wire Format

Out-of-process consumers should not depend on Java class names or internal packages of the Order module. The wire format is an independent contract.

An illustrative JSON payload:

```json
{
  "eventId": "8b5e6c6d-8a2e-4d44-9b3f-41c7b8f7a2b1",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "orderId": "2a7a3d42-17d4-4f52-93b8-0a4a0a0f1234",
  "aggregateVersion": 7,
  "totalAmount": 125000.00,
  "currency": "VND",
  "occurredAt": "2026-11-25T08:30:00Z"
}
```

This is an example wire contract; the adapter may wrap events in an envelope or put metadata in message headers. Producer and consumer must agree precisely on where `eventType`, `schemaVersion`, content type, correlation ID, and event ID live.

Serialization rules:

- Use timestamps with timezone/UTC and a consistent format.
- Represent money as decimal with currency; do not use floating-point for financial calculations.
- Include a schema version and compatibility policy.
- Handle optional fields and unknown enums intentionally.
- Never serialize lazy entities, proxies, or internal implementation classes.
- Maintain contract fixtures so consumers can test payloads emitted by the producer.

## 9. Choosing Message Keys and Metadata

Metadata helps consumers deduplicate, trace, and control ordering:

| Metadata | Purpose |
| --- | --- |
| `eventId` | Inbox/deduplication and identifying the same event across redeliveries. |
| `eventType` | Selecting the appropriate handler. |
| `schemaVersion` | Selecting the deserializer/mapper matching the contract. |
| `aggregateId` | Partitioning or routing by aggregate. |
| `aggregateVersion` | Detecting stale events, duplicates, or gaps. |
| `correlationId` | Linking steps across a workflow. |
| `causationId` | Identifying the event/command that caused the current event. |

Do not place tokens, credentials, or personal data in headers assuming headers are less sensitive than payloads. Both headers and payloads can be persisted by brokers, connectors, tracing systems, or admin tools.

## 10. External Consumer

The consumer must validate the message, check schema version, deduplicate, and record its business effect within its own transaction.

An illustrative handler:

```java
@Service
public class OrderConfirmedHandler {

    private final InboxRepository inbox;
    private final FulfillmentService fulfillment;

    @Transactional
    public void handle(OrderConfirmedMessage message) {
        boolean firstDelivery = inbox.insertIfAbsent(
                "fulfillment",
                message.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        fulfillment.createShipmentRequest(
                message.orderId(),
                message.aggregateVersion()
        );
    }
}
```

`insertIfAbsent` must be backed by a unique constraint on `(consumer_name, event_id)`. Recording the inbox row and updating Fulfillment data must share a transaction so duplicates do not trigger a second side effect. If the side effect calls an external API, use an outbox or target-system idempotency key; do not invoke an API expecting a database rollback to undo the request.

Acknowledgment/offset should be committed only after consumer effects are durably persisted according to your chosen delivery semantics. If you ack before database commit, a crash can lose the effect; if database commits before ack, the message may be redelivered and the inbox must handle the duplicate.

## 11. Event Publication Registry and Externalization

The Event Publication Registry tracks publications to internal transactional listeners. Externalization is a step that delivers an event out of process. Depending on the integration and Spring Modulith version, externalization can be coordinated through the appropriate publication mechanism; verify which states are tracked by the registry and which belong to the broker/consumer.

Do not infer from a completed internal publication that an external consumer has committed. Track these milestones separately:

1. Source domain transaction commits.
2. Externalization adapter processes the event.
3. Broker acknowledges receipt per producer configuration.
4. Consumer receives the message.
5. Consumer commits its business transaction.
6. Consumer commits its acknowledgment/offset.

The registry does not replace broker offsets, consumer inboxes, or event stores. Never modify internal registry tables directly to mark events as externalized.

## 12. Retries and Failure Handling

Publishing can fail due to broker unavailability, timeouts, invalid authentication/ACLs, missing destinations, or serializer errors.

Error classification:

| Error | Handling Strategy |
| --- | --- |
| Broker temporarily unavailable | Bounded retry with exponential backoff and jitter. |
| Timeout/connection reset | Check network, broker health, and publish confirmation; retry idempotently. |
| Authentication/ACL | Fix credentials/permissions; do not keep retrying on misconfiguration. |
| Invalid or missing destination | Fix mapping/topic/queue and verify destination creation policy. |
| Serialization/schema | Quarantine and fix contract/mapper; do not blindly retry. |
| Payload exceeds size limit | Shrink payload or move files to object storage. |

The producer may not know whether the broker received a message when a timeout happens after the broker wrote the message but before the acknowledgment reached the application. Retries can create duplicates. Therefore, `eventId` must remain stable and consumers must be idempotent.

Do not swallow exceptions to make a publication look successful. If the adapter provides retries/recovery via the Event Publication Registry or its own mechanism, use the supported APIs and monitor retry exhaustion. A dead-letter queue is a broker/integration capability—it does not appear automatically just because an event has `@Externalized`.

## 13. Security and Access Control

Externalizing an event means data leaves the process and can be stored across brokers, replicas, consumer buffers, retry topics, DLQs, and backups.

- Use TLS between producer, broker, and consumer.
- Grant least-privilege ACLs: producers only publish to needed destinations; consumers only read granted destinations.
- Use dedicated service accounts per workload.
- Never put passwords, tokens, private keys, session cookies, or CVVs in events.
- Minimize personal data; use references and protected APIs where appropriate.
- Encrypt at rest and secure backups per platform policy.
- Restrict permissions to read, export, or replay DLQs.
- Never log full payloads or secrets in headers.

If a consumer needs sensitive data, authenticate the consumer at an API or grant dedicated decryption permissions. Knowing an `orderId` does not grant permission to read an entire customer profile.

## 14. Observability After Externalization

Track metrics across producer, broker, and consumer:

| Metric | Where Measured | Meaning |
| --- | --- | --- |
| Externalization attempts/success/failure | Producer adapter | Is the adapter successfully sending messages? |
| Publish latency | Producer adapter | Time from publish request to broker acknowledgment. |
| Broker topic/queue depth | Broker | How many messages are queued? |
| Consumer lag | Consumer/broker | How far behind the producer is the consumer? |
| Processing success/failure | Consumer | Is the receiving business logic completing? |
| Duplicate detected | Consumer inbox | Are redeliveries/retries repeating? |
| DLQ depth | Broker | How many messages need intervention? |
| Schema error | Producer/consumer | Are there incompatible versions? |

Metric labels should have low cardinality such as event type, destination, consumer, and outcome. Do not use event IDs, order IDs, or exception messages as metric tags. Use specific identifiers in controlled logs and traces.

Logs should include `eventId`, `eventType`, `schemaVersion`, `orderId` if policy permits, correlation ID, destination, publish outcome, and consumer name. Do not log full payloads when sensitive data is present.

## 15. Testing Externalization

Organize tests by boundary:

### Publisher Unit Tests

- Valid use case invocation emits exactly one `OrderConfirmed`.
- The event has valid event ID, order ID, aggregate version, amount, currency, and timestamp.
- Validation failures emit no event.
- No entities or secrets appear in the payload.

### Spring Modulith Integration Tests

- Event is marked externalized and target is recognized per configuration.
- Source transaction rollback produces no externalized message describing uncommitted changes.
- Publication state/recovery operates per the configured persistence adapter.
- Serializer produces a wire payload matching the schema.

### Broker Integration Tests

- Message appears on the right topic/queue/destination.
- Key, headers, content type, and schema version are accurate.
- Publish failures are observed and handled per retry policy.
- Consumer reads the message, writes the inbox row, and updates data.
- Redelivering the same event ID produces no duplicate side effects.
- Ack/offset is committed according to the chosen transaction semantics.

### Contract Tests

- Consumer reads payload fixtures of supported schema versions.
- Optional fields, new enums, and unknown versions are handled intentionally.
- Producer payload conforms to the published contract.

Do not rely on mocked `KafkaTemplate`/`RabbitTemplate` to conclude a real broker received messages. When verifying routing, serialization, acknowledgments, and restarts, use a test broker instance or an appropriate integration environment.

## 16. End-to-End Walkthrough Procedure

Follow this order so errors can be isolated to the right stage:

1. Create the `OrderConfirmed` event record with `eventId`, `orderId`, version, amount, currency, timestamp, and schema version.
2. Annotate the event with `@Externalized("orders")`.
3. Update the order confirmation use case to publish the event inside its transaction.
4. Add the externalization adapter compatible with your chosen Spring Modulith version and broker.
5. Configure endpoints, destinations, serializer, authentication, and TLS for local/test environments.
6. Start the broker and application; confirm the adapter is active.
7. Invoke the confirmation use case for a test order.
8. Inspect the broker to verify the message arrived at the right destination with expected event ID, schema version, and payload.
9. Run the test consumer; confirm the inbox and Fulfillment data updated.
10. Resend the same message to verify duplicates do not create a second side effect.
11. Make the broker temporarily unavailable in the test environment to observe failure/recovery.
12. Restore the broker, watch retries/backlog, and verify delivery succeeds.
13. Verify logs and metrics do not expose sensitive payloads.
14. Document the event contract, destination, owner, retry policy, retention, and incident runbook.

Never perform failure-injection steps in production. Use a local/test broker and synthetic event data.

## 17. Completion Checklist

- [ ] Event expresses a business fact that occurred.
- [ ] Payload is small, immutable, and free of entity graphs or credentials.
- [ ] Event ID, aggregate version, and schema version are present.
- [ ] Event is annotated with `@Externalized` and an explicit target.
- [ ] Version-compatible broker integration adapter is configured.
- [ ] Destination/topic/queue exists with accurate ACLs.
- [ ] Serializer and wire contract are understood by consumers.
- [ ] Transaction rollback does not externalize uncommitted facts.
- [ ] Consumer uses inbox/unique key or equivalent idempotency mechanism.
- [ ] Ack/offset commits only after durable consumer side effects.
- [ ] Retries are bounded with backoff and exhaustion handling.
- [ ] Observability covers publishing, broker lag, consumer failures, and DLQ.
- [ ] Tests cover publisher, Spring Modulith integration, broker integration, and contracts.
- [ ] TLS, secret management, retention, and payload privacy are configured.
- [ ] Runbook lists owners and instructions for publish failures and redeliveries.

## 18. Common Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No message in broker | Missing adapter, event not externalized, transaction rolled back, or wrong target mapping | Check dependencies/auto-configuration, event annotations, transaction outcome, and adapter logs. |
| Message lands in wrong destination | Incorrect target mapping or routing key | Compare `@Externalized` target with adapter/broker configuration. |
| Consumer deserialization fails | Schema version, content type, or serializer mismatch | Capture a safe fixture and check headers and contract version. |
| Message delivered multiple times | Producer timeout/ack ambiguity, consumer crash before ack, or retries | Cross-check event ID, inbox, and broker delivery metadata. |
| Consumer lag increases | Slow consumer, failing dependencies, or low concurrency | Check processing latency, queue depth, database pools, and dependencies. |
| DLQ grows | Poison messages, schema errors, or exhausted retries | Classify failures before redriving; do not blindly replay the entire DLQ. |
| Publish rejected | Authentication, ACLs, quotas, or destination policy | Check service account, broker audit logs, and destination configuration. |

When investigating, distinguish between the producer publishing the event, the adapter sending it, the broker accepting it, and the consumer committing. These milestones are not equivalent. Use event IDs and correlation IDs to connect logs and traces across processes.

## 19. Results to Record After the Exercise

After running the exercise, record the following in project documentation or your pull request:

| Item | Value to Record |
| --- | --- |
| Event type | `OrderConfirmed` |
| Externalization target | `orders` |
| Broker/destination | Chosen broker and actual topic/queue |
| Schema version | Wire contract version |
| Producer module | Order |
| Consumer | Fulfillment |
| Message key | `orderId` if per-aggregate ordering is needed |
| Delivery semantics | Actual at-least-once/ack behavior per configuration |
| Idempotency | Inbox key `(consumer, eventId)` or equivalent solution |
| Retry/DLQ | Limits, backoff, quarantine location, and owner |
| Security | TLS, ACLs, service identity, and secret location |
| Observability | Metrics, dashboards, and correlation fields |

Do not record secrets or real payloads in documentation. Environment-dependent values must come from approved deployment configurations.

Externalizing an event carries a business contract across process boundaries. In Spring Modulith, the publisher simply emits a fact via an application event and `@Externalized` declares the intent to send it out; the integration adapter handles serialization and publishing to the broker. End-to-end reliability still depends on transaction boundaries, broker acknowledgments, retries, consumer idempotency, schema compatibility, and observability. By cleanly separating responsibilities across the source module, adapter, broker, and consumer, events can cross process boundaries without pulling infrastructure details into domain logic.
