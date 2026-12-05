# Flow from Producer to Consumer

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events are a mechanism for one module to publish business facts and for other modules to react without directly calling each other's internal implementations. To design, implement, and operate them properly, you need to understand the entire path of an event: from when the producer changes domain state, creates and publishes the event, through transactions and the Event Publication Registry, to internal listeners or externalization adapters, brokers, and external consumers.

An event can be processed solely within the same Spring application, or transformed into a message for another system to receive. Both paths share the concept of an event contract, yet they have different delivery boundaries, transactions, retries, and acknowledgments. This lesson describes each stage, the responsibilities of producer and consumer, and the control points required for reliable event delivery.

## 1. The Big Picture

The basic flow consists of these roles:

- **Producer:** the module that owns the domain transition and emits an event describing a fact that occurred.
- **Application event mechanism:** receives the event and dispatches it to registered listeners within the application.
- **Event Publication Registry:** tracks publications to each listener to know which listeners have completed or remain incomplete.
- **Listener:** a consumer module within the same application that handles the event according to its own responsibilities.
- **Externalization adapter:** converts internal events into messages following a transport contract when delivery to another system is needed.
- **Broker:** stores/routes messages according to the semantics of the transport.
- **External consumer:** receives the message, validates the contract, and updates data or performs side effects under its own ownership.

~~~mermaid
flowchart LR
    A[Domain command] --> B[Producer module]
    B --> C[Domain state transition]
    C --> D[Publish application event]
    D --> E[Application event mechanism]
    E --> F[Event Publication Registry]
    E --> G[Internal listener A]
    E --> H[Internal listener B]
    E --> I[Externalization adapter]
    G --> J[Consumer module A]
    H --> K[Consumer module B]
    I --> L[Message broker]
    L --> M[External consumer]
~~~

The diagram shows the conceptual components. The exact ordering among recording publications, invoking listeners, and externalization depends on configuration, the transaction manager, and the adapter in use. Do not infer that every stage resides within a single transaction.

## 2. The Producer Owns Business Truth

The producer is the module authoritative over the domain state that generates the event. For example, Orders owns orders. When an order transitions from PAID to CONFIRMED, Orders decides whether the transition is valid and publishes `OrderConfirmed`.

The producer is responsible for:

- Validating commands and domain invariants.
- Executing the state change within an appropriate transaction.
- Creating an event carrying the business meaning of what happened.
- Providing the identifiers and contract data needed by consumers.
- Publishing the event at the designed point in the application flow.
- Ensuring the intent to emit the event is bound to the domain change according to reliability requirements.

A producer should not emit an event merely because a method was called. The event must reflect a fact accepted by the domain. If the order has not yet committed or the transaction may roll back, documentation must clearly specify which listeners are only allowed to run after commit.

Example domain transition:

~~~java
public OrderConfirmed confirm(Instant now) {
    if (status != OrderStatus.PAID) {
        throw new IllegalStateException("Only paid orders can be confirmed");
    }

    status = OrderStatus.CONFIRMED;
    version++;

    return new OrderConfirmed(
        UUID.randomUUID(),
        id,
        version,
        now,
        items
    );
}
~~~

This example illustrates creating an event from a domain transition. Publishing can be placed in an application service after the aggregate creates the event, or via a domain event mechanism appropriate to the architecture. What matters is that the producer still controls the validity of the transition and the event does not contain implementation details of repositories or ORM entities.

## 3. The Event Contract as the Interface Between Producer and Consumer

The event contract defines what consumers can rely on. A good contract describes its name, semantics, payload, version, and delivery semantics.

Example:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    List<OrderItem> items
) {}
~~~

Fields serve specific purposes:

| Field | Purpose |
|---|---|
| eventId | Identifies a single event publication |
| orderId | Identifies the business aggregate |
| aggregateVersion | Detects stale or out-of-order events |
| occurredAt | Timestamp when the business event occurred |
| items | Data the consumer needs to fulfill its responsibility |

Do not put the entire aggregate or ORM entity into the event. If a consumer only needs the order ID and the list of items, the payload should contain just that information per the agreed contract. Events may be serialized, stored, or replayed after the producer's internal classes have changed.

Event names should describe a fact that has already occurred, usually in the past tense such as `OrderConfirmed`, `PaymentAuthorized`, or `InventoryReserved`. Names like `ProcessOrder` or `UpdateInventory` resemble commands rather than events.

## 4. Producer Publishing Events in the Application

In Spring, a producer typically uses `ApplicationEventPublisher` to publish events:

~~~java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        OrderConfirmed event = order.confirm(Instant.now());

        orders.save(order);
        events.publishEvent(event);
    }
}
~~~

Calling `publishEvent` passes the event into the application event mechanism. With an active transaction, the event may be published before the transaction ends. Therefore, publishing an event does not mean the transaction has committed.

If a listener needs to read committed state, use a transactional event listener in the appropriate phase or `@ApplicationModuleListener` as designed. If an event needs durable externalization, evaluate transactions and the outbox/registry mechanism so there is no gap between domain commit and message dispatch.

## 5. Transaction Boundaries and When Listeners Run

Three points must be kept distinct:

1. The producer calls `publishEvent`.
2. The transaction containing the domain change commits or rolls back.
3. The listener starts and completes processing.

With a standard synchronous listener, the listener may be invoked on the publisher's thread when the event is emitted. With `@TransactionalEventListener`, the listener is bound to a transaction phase. The default phase is AFTER_COMMIT; only when the transaction commits successfully is the callback invoked.

~~~java
@Component
class OrderAuditListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        // The order transaction has committed.
        audit.record(event.orderId(), event.eventId());
    }
}
~~~

Phases include BEFORE_COMMIT, AFTER_COMMIT, AFTER_ROLLBACK, and AFTER_COMPLETION. Choose the phase based on business semantics. If there is no active transaction, a transactional listener is normally not invoked unless fallback execution is intentionally enabled.

For post-commit listeners, a listener error cannot roll back the already-committed business transaction. If the listener needs to write to the database, it requires its own appropriate transaction. Do not treat a post-commit exception as proof that the producer transaction failed.

## 6. @ApplicationModuleListener and Processing in the Consumer Module

Spring Modulith provides `@ApplicationModuleListener` to declare a module listener that is typically processed asynchronously after commit and in its own transaction, according to the annotation's semantics in the corresponding version.

~~~java
@Component
class InventoryEventListener {

    private final InventoryService inventory;

    InventoryEventListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserve(event.orderId(), event.items());
    }
}
~~~

The Inventory consumer is only responsible for reserving stock. It does not need to call internal repositories of Orders or know which listeners Notification/Shipping have. The event contract is the connection point between modules.

Asynchronous does not mean the listener starts immediately after commit. The task may wait on an executor queue, threads, database connections, or external dependencies. Documentation should distinguish between scheduled time, listener start time, and completion time.

## 7. What Does the Event Publication Registry Track?

The Spring Modulith Event Publication Registry tracks the delivery of application events to each listener within the application. When an event is published, the registry records publications for matching listeners. When a listener completes successfully, the corresponding publication is marked completed.

An event with three listeners can create three independent publications:

| Listener | Example Status |
|---|---|
| InventoryListener | COMPLETED |
| NotificationListener | INCOMPLETE |
| AnalyticsListener | COMPLETED |

The status above indicates that Inventory and Analytics have completed their publications; Notification is still incomplete. It does not mean the entire business workflow is finished, nor does it reflect external consumers beyond a broker.

The registry is useful for:
- Knowing which listeners still have incomplete publications.
- Recovering publications after errors or restarts when configured with appropriate persistence.
- Tracking internal delivery per listener.
- Detecting backlogs and aged publications.
- Supporting operational resubmission via APIs supported by the Spring Modulith version.

The registry does not replace a long-term event store, broker, outbox, or process manager. Do not directly access internal schemas if the framework provides an appropriate API.

## 8. Listener Success, Failure, and Incomplete Publications

A publication should only be considered completed when the listener has finished executing its responsibilities according to the contract. If the listener throws an exception, the process stops, or completion cannot be recorded, the publication may remain in an incomplete state.

You must distinguish between:

- Listener has not been executed yet.
- Listener is waiting in the executor.
- Listener is currently processing.
- Listener failed.
- Listener performed the side effect, but the process stopped before recording completion.
- Publication has completed.

In particular, the case where a side effect already occurred but completion was not recorded can lead to the listener being invoked again. This is why consumers need idempotency. Do not assume an incomplete publication guarantees that no side effect occurred.

If recovery across restarts is needed, configure a persistent registry and a controlled resubmission procedure. Resubmission is not a harmless operation: listeners may be invoked again and create side effects if duplicate protection is missing.

## 9. Internal Consumers Fulfilling Their Module's Responsibility

An internal consumer is a listener within the same Spring application. The consumer receives the event and updates data owned by its module.

Examples:

- Inventory receives OrderConfirmed and creates a reservation.
- Notification receives OrderConfirmed and creates a notification request.
- Analytics receives OrderConfirmed and updates a projection.

Each consumer should:
- Depend only on the published event contract.
- Execute domain logic within its own module.
- Use a transaction appropriate for the data it owns.
- Guard against duplicate processing.
- Write logs/metrics with identifiers for tracing.
- Emit a resulting event if a new business fact occurs.
- Avoid orchestrating the entire workflow if that responsibility belongs to a process manager.

One event can be processed independently by multiple consumers. The producer does not need to know the count or status of each consumer unless the business requires a coordinated synchronous workflow.

## 10. From Application Event to Broker Message

When another system needs to receive events, the application can externalize events via a Spring Modulith adapter or a corresponding integration mechanism. The adapter converts internal events into messages according to the configured destination and contract.

~~~mermaid
sequenceDiagram
    participant P as Producer module
    participant DB as Application database
    participant R as Publication Registry
    participant L as Internal listener
    participant A as Externalization adapter
    participant B as Broker
    participant C as External consumer

    P->>DB: Update domain in transaction
    P->>R: Publish application event
    Note over P,DB: Transaction boundary must be explicit
    R->>L: Deliver to internal listener
    L->>L: Process module responsibility
    L->>R: Mark publication complete
    R->>A: Externalize event
    A->>B: Publish serialized message
    B-->>A: Confirm/ack according to transport
    B->>C: Deliver message
    C->>C: Validate and process contract
~~~

The diagram is a conceptual view. The exact ordering between the registry, listeners, and the adapter depends on the integration and transaction configuration. Do not assume broker dispatch shares the same transaction as the database unless a mechanism guarantees it.

The adapter must define:
- Which event types are externalized.
- The corresponding destination/queue/topic.
- Payload schema and version.
- Metadata headers such as event ID and correlation ID.
- Serializer and content type.
- Delivery/confirmation semantics.
- Retry and dead-letter behavior.

## 11. The Broker Handles Message Transport

The broker receives messages from the publisher/adapter and delivers them to consumers according to the semantics of the technology in use. RabbitMQ is commonly organized around exchanges, routing keys, and queues; Kafka is organized around topics, partitions, and consumer groups.

| Component | Role |
|---|---|
| Exchange/topic | Routing point or message stream storage |
| Queue/partition | Where messages are held and distributed |
| Routing key/key | Selects the destination or partition |
| Consumer group | Distributes reading across consumer instances |
| Acknowledgement/offset | Confirms processing progress at the transport level |
| Retry/DLQ | Holds and routes failed messages according to policy |

The broker does not understand full domain semantics. It transports bytes and metadata. Consumers still must validate schema, version, event type, and authorization to process.

Broker acceptance also does not mean consumers have finished processing. Separate publisher confirmation, message delivery, consumer acknowledgment, and business effect completion.

## 12. External Consumer Processing Messages

An external consumer typically performs these steps:

1. Receive the message and metadata.
2. Verify event type, schema version, and content type.
3. Deserialize the payload.
4. Inspect event ID, correlation ID, and business keys.
5. Check for duplicates or sequence.
6. Apply domain logic within the consumer's transaction.
7. Write inbox/idempotency state together with domain changes.
8. Acknowledge the message according to transport semantics after appropriate commit.

Pseudo-code example:

~~~java
@Transactional
public void handle(OrderConfirmed event) {
    if (inbox.exists(CONSUMER_NAME, event.eventId())) {
        return;
    }

    inbox.claim(CONSUMER_NAME, event.eventId());
    inventory.reserve(event.orderId(), event.items());
}
~~~

In a real implementation, `exists` and `claim` must be protected against concurrency using a unique constraint or an atomic operation. Do not use a separate check-then-insert if two consumers can process the same event concurrently.

If the domain update and inbox write reside in the same transaction, duplicate deliveries after commit can be detected without repeating side effects. Acknowledgments must be coordinated with transactions to avoid losing messages if the process stops mid-way.

## 13. Idempotency and At-Least-Once Delivery

In distributed systems, messages can be redelivered. A consumer may finish processing successfully and then lose connection before the broker receives the acknowledgment; the broker will redeliver the message.

Therefore, design consumers to be idempotent:
- Use a stable event ID to deduplicate a single event.
- Use a business operation ID if multiple events/messages can represent the same operation.
- Write inbox entries and domain updates in a single transaction.
- Use unique constraints to handle contention.
- Send the same idempotency key when calling external APIs.
- Design state transitions so repeated processing becomes a valid no-op.

Do not claim exactly-once merely because the broker has acknowledgments or the registry has a publication record. End-to-end exactly-once normally cannot be inferred from a single mechanism. Practical designs combine at-least-once delivery with idempotent processing.

## 14. Ordering and Late-Arriving Events

An event published earlier is not necessarily processed earlier. Async listeners, retries, multiple partitions, or multiple consumer instances can alter the observed order.

If order matters:
- Attach an aggregate version or sequence to the event.
- Choose a partition key by aggregate ID when the transport supports it.
- Check sequence before updating projections.
- Handle duplicates and late-arriving events.
- Define how to buffer events when a sequence gap is detected.
- Do not use wall-clock timestamps as an absolute ordering across multiple machines.

Ordering is typically guaranteed only within a specific scope, such as a queue or a Kafka partition. Contract documentation must state that scope explicitly.

## 15. Retry, Backoff, and Dead-Lettering

Retries recover from transient errors such as network timeouts, database deadlocks, or downstream 503s. A policy should specify:

- Which errors are retryable.
- Timeout per attempt.
- Maximum number of attempts or overall deadline.
- Exponential backoff and jitter.
- Retry-After if provided by downstream.
- Retry owner at the listener, client, registry, or broker level.
- Where to hold messages when the budget is exhausted.
- Who is authorized to resubmit/replay.

Do not blindly retry data errors or business rejections. When the retry budget is exhausted, move to a DLQ/quarantine, record the reason, and preserve the ability to recover after fixing the bug.

With Spring Modulith, incomplete internal publications and broker messages in a DLQ are two different boundaries. The registry tracks internal listeners; the broker/consumer container manages external delivery. Runbooks must specify the tools and owners for each type.

## 16. Outbox and the Gap Between Database and Broker

If a producer updates the database and then sends to the broker as two independent operations, dual-write failures can occur:

- The database commit succeeds, but the process stops before publishing.
- The broker receives the message, but the producer fails to record the confirmation and resends it.
- Events are lost or duplicated if no recovery mechanism exists.

A transactional outbox writes the domain change and the intent to send a message in the same transaction. A relay reads the outbox and publishes messages after commit. If the relay is unsure whether the broker received a message, it can resend; consumers still need idempotency.

~~~mermaid
flowchart TD
    A[Producer transaction] --> B[Update domain state]
    B --> C[Insert outbox record]
    C --> D[Commit]
    D --> E[Outbox relay]
    E --> F[Broker publish]
    F --> G[Consumer]
    E --> H[Retry relay if outcome uncertain]
    H --> E
~~~

An outbox protects the publish intent on the producer side. It does not by itself guarantee that the consumer processes exactly once. Combine an outbox with an inbox/idempotency on the consumer side when end-to-end reliability is required.

The Event Publication Registry and an outbox serve different purposes. The registry tracks publications to listeners within the application; an outbox stores the intent to send messages to external systems. Choose the mechanism based on the boundary being protected rather than treating them as two names for the same component.

## 17. End-to-End Flow Observability

To investigate an event, you need to connect producer, listener, broker, and consumer with consistent metadata.

Recommended metadata:
- eventId: identifies the event.
- correlationId: links messages within the same business flow.
- causationId: the message that directly generated the current event.
- aggregateId and aggregateVersion: identifies the business object and business order.
- eventType and schemaVersion: classifies the contract.
- producerName, listener/consumerName, and destination: identifies the processing stage.

Useful metrics:
- Event published/consumed rate.
- Listener duration and error rate.
- Incomplete publication count and oldest age.
- Executor queue depth.
- Outbox pending count/oldest age.
- Broker queue depth or consumer lag.
- Retry rate, DLQ count, and duplicate rate.
- End-to-end processing latency if measurable.

Use high-cardinality IDs in logs/traces; do not put them into metric labels. Do not log entire payloads or sensitive data solely for tracing.

## 18. Testing the Flow from Producer to Consumer

No single test proves the entire pipeline. Split tests by boundary:

| Test | Verifies |
|---|---|
| Producer unit test | Domain transition creates the right event |
| Application event test | Event is published and received by listeners |
| Transaction test | AFTER_COMMIT/rollback semantics |
| Module test | Module uses only permitted APIs/event contracts |
| Registry test | Publications are recorded and recovered per configuration |
| Serialization/contract test | Payload is schema-compatible |
| Broker integration test | Routing, confirm, ack, retry, and DLQ |
| Consumer integration test | Inbox, idempotency, and domain updates |
| End-to-end scenario | Business flow reaches the expected outcome across stages |

For asynchronous listeners, use wait conditions with timeouts instead of `Thread.sleep`. Tests should match on event ID/business ID to avoid another event causing a false pass. A test timeout does not cancel the listener; use unique IDs and clean up data so late-arriving events do not affect other tests.

## 19. Troubleshooting Stage by Stage

When a consumer does not receive an event, investigate from the start of the flow to the end:

1. **Producer:** was the command accepted and did the domain transition commit?
2. **Publish:** was the event published with the right type/version?
3. **Transaction:** did the listener requiring AFTER_COMMIT have a committed transaction?
4. **Registry:** is the listener's publication completed or still incomplete?
5. **Executor:** is the task waiting in a queue or for a thread?
6. **Adapter:** was the event selected for externalization and serialized successfully?
7. **Broker:** was the message routed to the correct queue/topic?
8. **Consumer:** is the consumer running and reading from the right destination?
9. **Contract:** did deserialization/version validation succeed?
10. **Processing:** did inbox, transaction, and business logic complete?
11. **Acknowledgement:** was the message acked/offset-committed at the right time?

Do not conclude "the event was lost" simply because the consumer has not seen the message yet. It may be waiting for commit, sitting in an executor queue, misrouted, sitting in retry/DLQ, or still being processed by the consumer without an ack.

## 20. Complete OrderConfirmed Flow Example

Suppose Orders confirms an order and Inventory needs to reserve stock, Notification needs to send a notice, and Analytics needs to update a projection.

**Producer**
- Orders checks that the order is in PAID status.
- Orders updates the status to CONFIRMED within a transaction.
- Orders creates OrderConfirmed with event ID, order ID, aggregate version, and occurredAt.
- Orders publishes the event.

**Internal consumers**
- InventoryListener runs after commit and asks Inventory to reserve stock.
- NotificationListener creates a notification operation.
- AnalyticsListener updates the projection.
- The registry tracks a separate publication for each listener.

**Externalization**
- The adapter converts OrderConfirmed into a message following the integration contract if external systems need to know.
- The message is serialized, enriched with metadata, and sent to the broker.
- The broker routes/stores the message according to configuration.

**External consumer**
- The consumer validates the schema version.
- The consumer checks inbox/idempotency.
- The consumer updates data within a transaction.
- The consumer acks the message after processing according to the chosen semantics.

Do not assume the confirm order API must wait for all three listeners and the external consumer to finish. If reserving stock is a mandatory condition to confirm an order, use a workflow with a pending state or appropriate synchronous coordination. If notification and analytics are independent reactions, they can finish after the response.

## 21. Design Checklist for the Producer-to-Consumer Flow

- [ ] The producer owns the domain transition and only emits facts that have occurred.
- [ ] The event contract has a clear name, semantics, ID, version, and payload.
- [ ] The publish point and transaction boundary are documented.
- [ ] Synchronous, AFTER_COMMIT, and async listeners are distinguished.
- [ ] The Event Publication Registry is configured according to recovery requirements.
- [ ] Each listener only executes the responsibility of its owning module.
- [ ] The externalization adapter and destination are clearly defined.
- [ ] Broker routing, retention, acknowledgment, and retry have policies.
- [ ] Consumers validate schema/version and metadata.
- [ ] Consumers are idempotent and use an inbox/unique constraint when needed.
- [ ] Ordering/sequencing is handled per aggregate or partition.
- [ ] An outbox is considered for producer-to-broker dual writes.
- [ ] Retries have timeouts, backoff, jitter, budget, and DLQ.
- [ ] Logs/traces/metrics correlate stages across the flow.
- [ ] Tests cover producer, transaction, listener, registry, broker, and consumer.
- [ ] Runbooks distinguish incomplete publications, outbox backlog, and broker lag.

## 22. Principles for Keeping Event Flows Reliable

The flow from producer to consumer crosses multiple boundaries. The producer owns business truth and the event contract; the application event mechanism dispatches to listeners; the Event Publication Registry tracks internal publications; the externalization adapter converts events into messages; the broker transports them; the consumer validates the contract, guards against duplicates, and updates its own data.

Reliability comes from clarifying transactions, delivery semantics, idempotency, ordering, retries, and observability at each boundary. No single annotation, registry, or broker guarantees the entire workflow. When every stage has a clear owner, contract, state, and recovery mechanism, application events can connect Spring Modulith modules and external systems while preserving business boundaries.
