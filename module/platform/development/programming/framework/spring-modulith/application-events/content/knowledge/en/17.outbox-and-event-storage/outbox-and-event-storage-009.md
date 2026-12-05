# Ensuring Atomic Writes

## Why Are Atomic Writes Needed When Publishing Application Events?

A business operation often must update data and notify the rest of the system. For example, when an order is confirmed, the Orders module saves the order status and emits OrderConfirmed so the Fulfillment module prepares shipment and the Notification module sends a notice.

If these two operations are executed independently, the system faces the **dual write** problem: writing business data to a database and sending an event to another store or broker. The two operations can succeed or fail separately.

| Scenario | Consequence |
|---|---|
| Order write succeeds, event send fails | Data changed, but the receiving module does not know |
| Event send succeeds, order save transaction rolls back | Receiving module processes an operation that was never committed |
| Application stops between the two operations | Outcome depends on which operation finished |
| Listener fails after the business transaction commits | Business change was saved, but downstream work remains incomplete |

Atomic writes solve the write part by placing the business change and **the record representing the intent to publish an event** inside the same transaction. The database commits both together or rolls both back together.

In Spring Modulith, the Event Publication Registry provides publication tracking for transactional event listeners. When an event is published inside a business transaction, the registry records a publication for each matching listener. With a properly configured persistent registry, the publication record joins the same transaction as the business data. This is the foundation allowing the application to recover incomplete publications after failures or restarts.

## Distinguishing Atomic Writes from Post-Commit Listener Execution

These concepts are related but handle different concerns:

- **Atomic write** guarantees that business data and publication records commit or roll back together.
- **After commit** determines when the listener starts processing: only after the event-publishing transaction commits successfully.
- **Persistent publication registry** stores publication state long enough for the application to recognize and reprocess unfinished publications.
- **Retries and idempotency** handle errors during listener execution without producing duplicate business side effects.

Using `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` alone does not create a durable queue. This annotation controls when the listener is invoked. If the process stops after commit but before the listener completes, a listener without durable publication persistence may never be invoked again. A persistent registry adds that durability and recovery capability.

## Atomic Write Flow with Spring Modulith

Suppose the Orders module updates an order and publishes OrderConfirmed. The Fulfillment module registers a listener to create a shipment request.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as Orders module
    participant DB as Database
    participant Registry as Event Publication Registry
    participant Fulfillment as Fulfillment listener

    Client->>Orders: confirmOrder()
    Orders->>DB: BEGIN transaction
    Orders->>DB: UPDATE orders
    Orders->>Registry: publish OrderConfirmed
    Registry->>DB: INSERT publication record
    Orders->>DB: COMMIT
    Note over DB,Registry: Business data and publication commit together
    Orders-->>Fulfillment: Deliver event after commit
    Fulfillment->>Fulfillment: Process event in listener transaction
    Fulfillment-->>Registry: Report processing success
    Registry->>DB: Mark publication completed
~~~

The key lies in the transaction boundary:

1. The business transaction begins.
2. The Orders module persists the order update.
3. The Orders module publishes the application event.
4. The registry records the publication corresponding to transactional listeners.
5. The transaction commits. Order data and the publication record become durable together.
6. The listener is invoked per its configuration, usually after commit. With @ApplicationModuleListener, Spring Modulith supports asynchronous execution and a separate transaction for the listener.
7. When the listener succeeds, the registry updates the publication to completed according to the active storage mechanism.

If the transaction at step 5 rolls back, both the order update and the publication record roll back. The listener will not process an event representing an uncommitted change.

## Writing the Publisher Inside the Business Transaction

The publisher should emit the event directly inside the transaction containing the business change. An event describes something that occurred or a business fact just recorded; it should not force the publishing module to know which listeners will receive it.

Example:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

~~~java
@Service
@RequiredArgsConstructor
public class OrderConfirmationService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void confirmOrder(UUID orderId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();

        // Event is published in the same transaction as the order update.
        events.publishEvent(
            new OrderConfirmed(UUID.randomUUID(), order.getId(), Instant.now())
        );
    }
}
~~~

In this example, @Transactional establishes the transaction boundary for the confirmation operation. When the event is published, Spring Modulith can record publications for registered transactional listeners. The critical requirement is that the publisher and persistent registry participate in the same transaction manager and matching transactional resource.

Do not offload event publishing to an independent thread before the business transaction commits. If an event is dispatched before commit, consumers could observe an unconfirmed change. Likewise, do not publish the event after the transaction finishes via a separate manual call; doing so reintroduces the gap between writing data and recording the event.

## Registering Listeners and Tracking Publications

A listener in a receiving module can use @ApplicationModuleListener:

~~~java
@Component
@RequiredArgsConstructor
public class OrderConfirmedListener {

    private final ShipmentService shipmentService;

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        shipmentService.prepareShipment(event.orderId());
    }
}
~~~

This annotation is Spring Modulith's convenient choice for listeners that should run after the publishing transaction, asynchronously, and in their own transaction. The listener's transaction is distinct from the publisher's transaction. Consequently:

- Errors inside the listener cannot roll back the already-committed order transaction.
- Incomplete publications can be retained by the registry for recovery.
- Listeners must tolerate receiving the same event again.
- If the listener calls an external service, the outcome of that call can still get out of sync with the state saved in the listener's database.

The registry requires a durable storage implementation suited to the application's architecture, such as the integration for the relational database or MongoDB used by the system. Enabling async listeners or adding the annotation alone is not enough to claim publications are durably stored. Verify that the actual registry implementation is configured and joins the right transaction.

## Illustrating Publication Data

Conceptually, the registry must store information along these lines:

| Information | Purpose |
|---|---|
| Serialized event or payload | Data needed so the listener can receive it again |
| Event type | Identifies the event kind |
| Listener identifier | Identifies the target consumer |
| Publication time | Shows when the publication was created |
| Completion state/time | Shows whether the listener completed or remains unfinished |

This is a conceptual model explaining the publication lifecycle, not a guarantee of table names or internal schema layout for specific persistence implementations. In production, use the schema and migrations provided by your Spring Modulith implementation; do not manually create a table with a guessed name assuming the registry will recognize it.

Durably stored event payloads can persist across multiple deployments. Therefore, prefer small, structurally stable payloads carrying essential business identifiers. Avoid putting secrets, sensitive data, or full persistence objects into events. When changing event structure, consider backward compatibility for reading lingering older publications.

## When Are Atomic Writes Truly Guaranteed?

Atomic writes hold only when all transaction conditions are satisfied simultaneously.

| Condition | Meaning |
|---|---|
| An active business transaction exists | Data changes and event publishing occur inside the same transaction boundary |
| The registry is persistent | Publication records are stored durably, not merely in memory |
| The registry joins the same transaction | Business data writes and publication records commit/roll back together |
| Transaction manager is configured properly | Repositories and registry share a transaction resource or an equivalent coordinated transaction guarantee |
| Listener is a registry-tracked transactional listener | The registry knows which publications must reach completion |

If business data resides in database A while the registry writes to database B in an independent transaction, a plain @Transactional annotation cannot guarantee atomicity across the two databases. Choose an appropriate distributed transaction architecture or switch to a transactional outbox located in the same database as the business data.

Similarly, if the publisher does not run inside a transaction, or the registry uses only an in-memory implementation, you cannot rely on this mechanism to recover after process stops.

## When Events Must Go to a Message Broker

Application events in Spring Modulith primarily express in-application communication. When business logic requires sending messages to Kafka, RabbitMQ, or an external system, clearly define where outbox records are stored and where sending occurs.

The transactional outbox pattern typically follows this flow:

1. The business transaction updates data and inserts an outbox record in the same database transaction.
2. A relay reads unsent records.
3. The relay sends messages to the broker.
4. After broker acknowledgement, the relay marks the record as sent.
5. If the relay stops after the broker receives the message but before marking the record, the message may be sent again.

Condensed example of the outbox write part:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new OrderNotFoundException(orderId));

    order.confirm();

    outboxRepository.save(
        OutboxMessage.pending(
            UUID.randomUUID(),
            "OrderConfirmed",
            serialize(new OrderConfirmed(UUID.randomUUID(), order.getId(), Instant.now()))
        )
    );
}
~~~

The snippet above only illustrates the write boundary. The relay, broker acknowledgements, retries, batched claim locking, and cleanup policies must be designed for your actual broker and load. Do not mark a message as sent before receiving an appropriate acknowledgement from the broker.

You can use the Event Publication Registry for transactional listener lifecycles inside the application. When broker integration is needed, explicitly verify the externalization and persistence capabilities of your Spring Modulith configuration, or implement a dedicated outbox relay. Never assume that storing an application event in the registry automatically means the message was received by the broker.

## Retries Do Not Mean Exactly-Once

An incomplete publication may be redelivered after a failure or during application recovery. This prioritizes reliable event delivery, but means a listener can receive the same event multiple times.

For example, a listener may call a shipping service successfully, then stop before the registry records listener completion. During recovery, the publication may be reprocessed and create a second shipping request if the listener lacks deduplication safeguards.

A listener should adopt an idempotency strategy:

- Use a stable event ID to identify a single event emission.
- Persist a processed marker in the same transaction as the consumer's business changes.
- Place a unique constraint on the idempotency key where appropriate.
- For calls to external systems, pass an idempotency key if the target API supports one.
- Mark completion only after the listener's required changes have committed.

Illustrative example of persisting a processed marker:

~~~java
@Transactional
public void handle(OrderConfirmed event) {
    if (processedEventRepository.existsByEventId(event.eventId())) {
        return;
    }

    shipmentService.prepareShipment(event.orderId());
    processedEventRepository.save(
        ProcessedEvent.of(event.eventId())
    );
}
~~~

The example assumes the event carries a stable eventId and that checking, recording the marker, and updating consumer data participate in one transaction. If shipmentService calls an external system, a database transaction cannot roll back external side effects; idempotency at the target system or an appropriate compensation workflow is required.

## Testing Atomic Writes

Tests must verify transaction behavior rather than merely checking that the publisher called publishEvent.

Scenarios to include:

| Scenario | What to verify |
|---|---|
| Publisher succeeds | Both business data and the publication record are committed |
| Publisher throws exception before commit | Neither business data nor the publication record exists after rollback |
| Listener runs after commit | Listener does not process events from rolled-back transactions |
| Listener succeeds | Publication is recorded as completed by the registry |
| Listener fails | Publication remains recoverable according to registry configuration |
| Listener receives the same event again | Idempotency prevents duplicate business side effects |

For rollback tests, build a business flow that writes an entity, publishes an event, and deliberately throws an exception inside the same transaction. After the call finishes, verify business data rolled back and no committed publication exists in the registry for that event. Exact publication inspection depends on your application's persistence implementation.

For asynchronous listeners, verify eventual conditions using bounded waiting mechanisms or synchronization utilities designed for tests. Avoid fixed sleeps because tests become slow and flaky. Also distinguish the test's transaction from the service's transaction: an uncommitted test transaction can prevent after-commit listeners from firing as expected.

## Observability and Operations for Incomplete Publications

A persistent registry enables recovery, yet operations teams still need visibility into publications that are waiting or failing abnormally long. Monitor at a minimum:

- Number of incomplete publications.
- Age of the oldest publication.
- Listener failure rates and retry counts if provided by the implementation.
- Processing latency from event emission to completion.
- Event types and listeners frequently producing errors.

When incomplete publications rise, inspect listener errors, database health, schema or event payload changes, and services that listeners depend on. Avoid bulk-deleting incomplete publications just to clean up dashboards; doing so can erase unprocessed business work. Retention policies for completed publications should balance storage capacity, investigation windows, and audit requirements.

Retries need caps or appropriate backoff so a continuously failing listener does not exhaust system resources. For unrecoverable data errors, establish manual handling procedures and preserve the root cause. When deploying new versions, retain the ability to read lingering old events or have a clear migration strategy.

## Common Design Mistakes

- **Assuming after-commit alone guarantees durable delivery:** after-commit only decides when a listener runs; a persistent registry or outbox is needed to track work across process stops.
- **Using a registry outside the business data transaction:** the two records can diverge when one side commits and the other rolls back.
- **Sending broker messages directly before commit:** consumers may act on a business change that ultimately rolls back.
- **Treating retries as exactly-once:** retries can create duplicate deliveries; listeners must be idempotent.
- **Marking completion too early:** if completion is recorded before listener changes commit, failures can lose work.
- **Changing event payloads without accounting for pending publications:** old data may fail to deserialize or become incompatible with new listeners.
- **Deleting incomplete publications to lower metrics:** doing so can lose track of unfinished work.

## Recommended Design Workflow

When adding an event to a Spring Modulith module, work through these questions in order:

1. Which business changes must commit together with the event?
2. Does the publisher have a transaction enclosing both the write and event publication?
3. Which listeners need to be tracked by the registry?
4. Which persistent Event Publication Registry is configured, and does it join the same transaction?
5. Can listeners be re-executed safely?
6. If the event must go to a broker, which outbox or externalization mechanism guarantees forwarding?
7. How will the operations team detect, investigate, and resolve stuck publications?

When these questions have clear answers, boundaries between business data, event publications, and listener work become much easier to manage. When a persistent registry joins the same transaction, atomic writes ensure committed business changes carry the required publication trail; retries and idempotency complete reliable post-commit processing.
