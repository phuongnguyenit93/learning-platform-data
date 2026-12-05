# Coordinating Multiple Systems with Outbox or Compensation When Needed

A tool may initiate a process spanning multiple services: creating an order, reserving inventory, capturing payment, creating a shipment, and sending notifications. Each service owns its own database and can only commit or roll back its own transaction. If an application calls APIs sequentially and hopes everything succeeds, a mid-flow failure can leave partial, inconsistent state.

There are two problems to solve:

- **Reliably emitting events out of a service:** the database commits, yet the application crashes before sending the message; or the message is sent even though the database transaction rolls back. A transactional outbox solves the inconsistency between database writes and message publishing.
- **Orchestrating a business process across multiple services:** a step may fail after earlier steps have already committed. A saga coordinates local transactions and executes compensating actions when needed.

Outbox and saga solve two different problems and are frequently used together. The outbox ensures each service emits messages corresponding to committed changes. The saga decides the next step, when to retry, and which effects must be compensated.

This lesson uses Spring AI 2.1.0, Spring Framework, and Spring Modulith as its integration context. The business example is an order-placement workflow across Order, Inventory, Payment, and Shipping.

## Why Cannot a Single Local Transaction Span Multiple Services?

In a database-per-service architecture, the Order Service manages the orders database, Inventory Service manages stock, Payment Service manages payments, and Shipping Service manages shipments. Order Service's transaction cannot automatically roll back a transaction already committed in Payment Service.

Suppose the application proceeds sequentially:

1. Write the order to the database.
2. Publish an `OrderPlaced` message.
3. Call Inventory Service to reserve stock.
4. Call Payment Service to capture funds.
5. Call Shipping Service to create a shipment.

Each step has its own failure window. For example, the Order database commits successfully while the broker misses the event; or Payment captures funds while the response times out. The application cannot know with certainty from the HTTP connection alone that the target service did not process the request.

### Two Dangerous Dual-Write Patterns

| Order | Possible Failure | Consequence |
|---|---|---|
| Write DB first, publish message second | DB commits, process dies before publishing. | Data changed, yet other services never learn about it. |
| Publish message first, write DB second | Message is sent, DB transaction rolls back. | Other services process a change that never committed. |
| Write DB and publish in parallel | One side succeeds, the other fails. | Impossible to guarantee an atomic outcome from two separate calls. |

Dual writes cannot be solved simply by placing both statements inside a standard `@Transactional` method. The JDBC/JPA transaction manager manages database resources; it does not automatically enlist an HTTP call or message broker into the same local transaction.

## How Does the Transactional Outbox Solve Dual Writes?

An outbox is a table inside the same database as the business data. Within one local transaction, the service updates business state and inserts a record describing the event to publish. If the transaction commits, both persist together. If it rolls back, both disappear together.

A separate relay process reads committed outbox records and sends them to the broker. After the broker acknowledges receipt, the relay marks the record published.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant Service as Order Service
    participant DB as Order Database
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Inventory as Inventory Service

    API->>Service: placeOrder(command)
    Service->>DB: BEGIN
    Service->>DB: INSERT order (PENDING)
    Service->>DB: INSERT outbox (OrderPlaced)
    Service->>DB: COMMIT
    Service-->>API: orderId + PENDING
    Relay->>DB: Read unpublished events
    DB-->>Relay: Committed outbox events
    Relay->>Broker: Publish OrderPlaced
    Broker-->>Relay: Broker ACK
    Relay->>DB: Mark PUBLISHED
    Broker->>Inventory: Deliver OrderPlaced
    Inventory->>Inventory: Local transaction + deduplication
~~~

The key point is that the business service only writes to the database and the outbox in the same transaction. The relay handles delivering messages externally after commit.

## Designing the Outbox Table

A minimal outbox table can include:

| Field | Purpose |
|---|---|
| `event_id` | Unique event ID used for deduplication. |
| `aggregate_type` | Aggregate type, e.g., `Order`. |
| `aggregate_id` | ID of the aggregate emitting the event. |
| `aggregate_version` | Version or sequence number to preserve per-aggregate ordering. |
| `event_type` | Event type name, e.g., `OrderPlaced`. |
| `payload` | Serialized event payload adhering to a schema version. |
| `occurred_at` | Timestamp when the business change occurred. |
| `status` | `PENDING`, `IN_FLIGHT`, `PUBLISHED`, `FAILED`. |
| `attempts` | Number of delivery attempts by the relay. |
| `next_attempt_at` | Next timestamp eligible for retry. |
| `locked_until` | Lease expiration so a relay instance can claim the event. |
| `published_at` | Timestamp when the broker acknowledged the event. |

Abbreviated PostgreSQL DDL example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(160) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (next_attempt_at, created_at)
    WHERE status IN ('PENDING', 'FAILED');
~~~

This is an illustrative schema. For other database engines, JSON types, index syntax, and claim mechanisms differ. Large payloads can be offloaded to object storage, provided a durable reference is kept and consumers can read the payload throughout the replay window.

Events should form a stable integration contract—such as `OrderPlacedV1`—rather than serializing raw JPA entities. Exclude passwords, tokens, sensitive payment data, or unnecessary internal fields from the payload. Define explicit schema versions and compatibility rules when adding or changing fields.

## Writing Business State and Outbox in the Same Transaction

An application service performs both writes inside the same transaction:

~~~java
public record PlaceOrderCommand(
        String customerId,
        List<OrderLineCommand> lines,
        String idempotencyKey) {
}

public record OrderLineEvent(String productId, int quantity) {
}

public record OrderPlaced(
        String eventId,
        String orderId,
        String customerId,
        List<OrderLineEvent> lines,
        long aggregateVersion,
        Instant occurredAt) {
}

@Service
class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final EventSerializer eventSerializer;

    OrderApplicationService(
            OrderRepository orderRepository,
            OutboxRepository outboxRepository,
            EventSerializer eventSerializer) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
        this.eventSerializer = eventSerializer;
    }

    @Transactional
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.pending(
                command.customerId(),
                command.lines(),
                command.idempotencyKey()
        );

        orderRepository.save(order);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID().toString(),
                order.getId(),
                order.getCustomerId(),
                order.getLines().stream()
                        .map(line -> new OrderLineEvent(
                                line.getProductId(),
                                line.getQuantity()))
                        .toList(),
                order.getVersion(),
                Instant.now()
        );

        outboxRepository.save(OutboxEvent.pending(
                UUID.fromString(event.eventId()),
                "Order",
                order.getId(),
                event.aggregateVersion(),
                "OrderPlaced",
                1,
                eventSerializer.serialize(event)
        ));

        return new PlaceOrderResult(order.getId(), "PENDING");
    }
}
~~~

In this example, `OrderLineEvent` is an event DTO containing only the product ID and quantity needed by Inventory Service. Never put raw `OrderLine` entities or JPA relationships directly into integration payloads.

If `orderRepository.save` or `outboxRepository.save` fails, the transaction rolls back. There is no scenario where the order commits without its corresponding event being persisted in the outbox, provided both repositories participate in the same transaction manager and database transaction.

Never publish the message directly inside this `@Transactional` method before committing the database. Doing so pulls network/broker latency into the transaction and still fails to solve split outcomes when one side commits and the other fails.

## Outbox Relay: Polling or Change Data Capture

There are two common ways to deliver outbox events to a broker:

| Approach | Mechanism | Best Suited When |
|---|---|---|
| Polling publisher | A worker queries unpublished rows in batches and sends messages. | You want simple deployment with database-managed retries and state. |
| Change Data Capture (CDC) | Reads the database transaction log/WAL/binlog and streams outbox changes as messages. | High throughput, wanting lower polling overhead, with CDC infrastructure like Debezium. |

### Polling Publisher

The relay can run on a schedule or as a continuous worker. With multiple instances, a claim mechanism is needed so every instance does not send the same row. You can use row locking with `FOR UPDATE SKIP LOCKED`, or update a lease/claim token atomically.

Processing flow:

1. Open a short transaction to claim a batch of due events.
2. Set `locked_until`, claim token, and status `IN_FLIGHT`; commit the claim transaction.
3. Send each message to the broker outside any database transaction.
4. Only after receiving the broker ACK, update the row to `PUBLISHED` and store `published_at`.
5. If sending fails or times out, increment `attempts`, compute `next_attempt_at`, and release or let the lease expire.

Pseudocode:

~~~java
public void publishBatch() {
    List<OutboxEvent> batch = outboxService.claimBatch(100);

    for (OutboxEvent event : batch) {
        try {
            brokerPublisher.publish(
                    event.eventType(),
                    event.aggregateId(),
                    event.eventId().toString(),
                    event.payload()
            );
            outboxService.markPublished(event.eventId());
        }
        catch (TransientBrokerException ex) {
            outboxService.scheduleRetry(event.eventId(), ex);
        }
        catch (RuntimeException ex) {
            outboxService.markFailedOrDeadLetter(event.eventId(), ex);
        }
    }
}
~~~

This is pseudocode: `claimBatch`, `markPublished`, and `scheduleRetry` should be separate service transactions, never holding a database transaction open while waiting for a broker ACK.

### The Relay's Duplicate Window

Suppose the broker accepts the message, yet the relay crashes before updating the row to `PUBLISHED`. On restart, the relay sends that message again. Conversely, if the relay marks `PUBLISHED` before sending, a crash after the update and before publishing loses the message.

Therefore, an outbox relay prioritizes never losing events and accepts at-least-once delivery. Consumers must be idempotent. You cannot conclude the whole system has an exactly-once effect merely because a broker or producer offers an exactly-once feature.

### Change Data Capture

With CDC, a connector reads the database transaction log and emits committed outbox rows. This avoids continuous polling and can preserve log ordering. However, you must manage offsets, log retention, schema history, snapshots, connector restarts, and message reprocessing.

CDC can still re-emit messages when a connector recovers or an offset resets. Consumers still require deduplication by event ID.

## Retries, Dead Letters, and Event Ordering

Do not retry every failure the same way:

- Network errors, temporary broker unavailability, or throttling: retry with exponential backoff and jitter.
- Invalid payload schema or missing required fields: mark for remediation; infinite retries cannot fix malformed payloads.
- Permission or configuration errors: move to a state requiring operational intervention.
- Exhausted retry attempts: route to dead-letter/quarantine, keeping payload and error reason for investigation without deleting the event.

Retain `event_id`, `aggregate_id`, `aggregate_version`, correlation ID, attempt count, and error category. Avoid logging sensitive payloads or credentials.

### Ordering

Most domains only require ordering within a single aggregate, not global ordering across the whole system. Use `aggregate_id` as the message/partition key and increment `aggregate_version` on each change. Consumers can reject or defer out-of-order events whose version skips ahead.

When running multiple polling relay instances, ensure two events for the same aggregate are not published out of order if ordering matters. You can claim per aggregate, allow only one in-flight event per aggregate, or use a sequence gate. Never hold a global lock just to serialize the entire system.

## Consumers Must Be Idempotent

Message brokers can redeliver messages. A consumer may process an event successfully and crash before ACKing; the broker will redeliver it. Therefore, the consumer must record processed events in the same transaction as its business update.

Example deduplication table:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer handler:

~~~java
@Service
class InventoryEventHandler {

    private final ProcessedEventRepository processedEventRepository;
    private final InventoryRepository inventoryRepository;

    @Transactional
    public void onOrderPlaced(OrderPlaced event) {
        boolean firstDelivery = processedEventRepository.insertIfAbsent(
                "inventory-order-placed",
                UUID.fromString(event.eventId())
        );

        if (!firstDelivery) {
            return;
        }

        inventoryRepository.reserve(
                event.orderId(),
                event.lines()
        );
    }
}
~~~

`insertIfAbsent` must use a unique constraint/atomic insert. If the event was already recorded, the consumer skips repeating the side effect. If `reserve` fails and throws an exception rolling back the transaction, the `processed_event` row rolls back too so the message can be retried.

If a consumer updates its database and must emit a follow-up event, it should write to its own outbox inside the same transaction. Every service uses an outbox at its publish boundary and idempotency at its consume boundary.

## Spring Modulith and the Event Publication Registry

Within a Spring Modulith application, application events decouple business modules. `@ApplicationModuleListener` provides an asynchronous, transactional listener; the Event Publication Registry stores a publication entry in the same transaction that publishes the event and tracks listener completion. If a listener fails, incomplete entries can be resubmitted according to recovery policies.

Example:

~~~java
public record OrderPlaced(String orderId, String customerId) {
}

@Service
class OrderManagement {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderManagement(
            ApplicationEventPublisher events,
            OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void placeOrder(Order order) {
        orders.save(order);
        events.publishEvent(new OrderPlaced(
                order.getId(),
                order.getCustomerId()
        ));
    }
}

@Component
class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Process event inside the listener's own transaction.
    }
}
~~~

The Event Publication Registry prevents losing publications on application/listener failures and exposes APIs to inspect and resubmit incomplete publications. It is well suited for event listeners inside a Spring Modulith application. When externalizing events to a broker, configure broker integration and externalization modes matching your Spring Modulith version; never treat a plain `@Async @TransactionalEventListener` as a durable outbox.

Listeners must still be idempotent. A listener may perform a side effect and then crash before the registry records completion; subsequent resubmission can invoke the listener again.

## Saga: Coordinating Local Transactions Across Multiple Services

An outbox guarantees emitted messages match committed changes. However, an outbox does not decide whether a workflow should advance or compensate. When a business process spans multiple databases/services, use a Saga.

A saga is a sequence of local transactions. Each participant commits data in its own database and emits an event/response triggering the next step. When a step cannot proceed, the saga can use:

- **Forward recovery:** retry or resume when the failure is transient.
- **Compensation:** execute a new business operation to counterbalance previously committed steps.

Example:

| Step | Local Transaction | Next Event/Command |
|---|---|---|
| 1. Order | Create `PENDING` order. | `OrderPlaced` |
| 2. Inventory | Reserve stock. | `InventoryReserved` or `InventoryRejected` |
| 3. Payment | Capture payment. | `PaymentCaptured` or `PaymentRejected` |
| 4. Shipping | Create shipment. | `ShipmentCreated` |
| 5. Order | Mark `CONFIRMED`. | `OrderConfirmed` |

If Payment is rejected after Inventory reserved stock, the saga issues `ReleaseInventory`. If Shipping fails after Payment captured funds, the workflow can retry Shipping or trigger a refund and inventory release per policy.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INVENTORY_RESERVED: InventoryReserved
    PENDING --> REJECTED: InventoryRejected
    INVENTORY_RESERVED --> PAYMENT_CAPTURED: PaymentCaptured
    INVENTORY_RESERVED --> COMPENSATING: PaymentRejected
    PAYMENT_CAPTURED --> SHIPPING_CREATED: ShipmentCreated
    PAYMENT_CAPTURED --> COMPENSATING: Shipping permanently failed
    SHIPPING_CREATED --> COMPLETED
    COMPENSATING --> REFUNDING: RefundPayment
    REFUNDING --> RELEASING_INVENTORY: PaymentRefunded
    RELEASING_INVENTORY --> CANCELLED: InventoryReleased
    COMPENSATING --> MANUAL_REVIEW: Compensation failed
    COMPLETED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    MANUAL_REVIEW --> [*]
~~~

## Compensation Is Not Rollback

Database rollback reverts to pre-commit state within the same transaction. Compensation is a brand-new transaction whose business purpose is to reverse or offset an already-committed effect. It may not restore the exact historical state.

| Committed Effect | Possible Compensation | Limitations |
|---|---|---|
| Reserve inventory | Release reservation. | May fail if the reservation already expired or goods were already picked. |
| Capture payment | Refund or void payment. | A refund is a new transaction that can be delayed or declined. |
| Create booking | Cancel booking. | Cancellation fees may apply, or cancellation may no longer be allowed. |
| Send email | Send a correction email. | You cannot unsend an email from a recipient's inbox. |
| Grant access | Revoke access. | Protected resources may already have been accessed while permissions were active. |

Every compensation action needs:

- Its own ID and idempotency key.
- A check of current state before reversing.
- Recorded result and execution timestamp.
- Retry/backoff for transient failures.
- A `COMPENSATION_FAILED` state and manual handling path.
- Guards so it never runs if the original step never committed or was already compensated.

Do not design compensation simply by overwriting an old field. For instance, restoring inventory must reference the reservation ID and shipment status; a refund must reference the payment reference and refundable balance.

## Choosing Choreography vs. Orchestration

There are two ways to coordinate a saga:

| Criterion | Choreography | Orchestration |
|---|---|---|
| Control style | Services emit domain events; other services listen and run their steps. | A saga orchestrator sends commands and receives outcomes from participants. |
| Business flow | Distributed across event handlers. | Explicitly modeled in a state machine/workflow. |
| Best suited for | Few participants, short flows, relatively independent steps. | Many participants, complex error branches, timeouts, and compensations. |
| Benefits | No central coordinator; looser direct coupling among participants. | Clear visibility into overall state, retries, deadlines, and compensation branches. |
| Costs | Event flows can be hard to trace and risk cyclic dependencies. | Requires persisting orchestrator state and protecting it from crashes/duplicates. |

Neither option automatically provides a system-wide atomic transaction. Every participant still needs local transactions, an outbox when emitting events, and idempotent consumers when receiving messages.

## Persisting Saga State and Correlation

For long-running workflows, persist saga state durably instead of keeping progress only in memory:

| Field | Purpose |
|---|---|
| `saga_id` | Unique workflow identifier. |
| `business_key` | Root order or business entity ID. |
| `status` | Overall state such as `RUNNING`, `COMPENSATING`, `COMPLETED`, `FAILED`. |
| `current_step` | Step currently awaiting or executing. |
| `version` | Optimistic locking when multiple events update the saga concurrently. |
| `started_at`, `updated_at`, `deadline_at` | Timing and timeout tracking. |
| `last_error_code` | Sanitized error code for orchestration/review. |
| `correlation_id` | Connects logs, traces, and messages across the entire workflow. |

Each step should also record an operation ID, attempt count, status, idempotency key, and outcome. Events must carry `saga_id` or `correlation_id` so participants know which workflow they belong to.

### Handling Duplicate, Out-of-Order, and Late Messages

- Use `event_id` to deduplicate messages.
- Use `saga_id` and `step_id` to deduplicate step execution commands.
- Use aggregate version or expected state to reject out-of-order events.
- If an event arrives after the saga reached a terminal state, classify whether it is a duplicate, a late success needing compensation, or an obsolete event.
- Never apply an event based solely on its name; always inspect the saga's current state.

A saga does not provide isolation like a single ACID transaction. While a saga is running, other requests may observe intermediate states. Use semantic locks, reservations, optimistic versions, or `PENDING` states to prevent conflicting operations.

## Retries and Separating Technical Failures from Business Failures

Not every failure requires compensation:

| Error Type | Typical Handling |
|---|---|
| Network timeout, broker unavailable, HTTP 503 | Retry with backoff and attempt limits. |
| Consumer crashes after commit before ACK | Broker redelivers; deduplication protects the side effect. |
| Business rule rejection (e.g., insufficient stock) | Do not retry indefinitely; branch to rejection/compensation. |
| Incompatible payload/schema | Quarantine/DLQ and resolve versioning; do not blindly retry. |
| Provider timeout with unknown capture outcome | Query status by operation ID before retrying. |
| Compensation fails | Retry per policy or escalate to manual review. |

Every retry needs a stable idempotency key. Never generate a new key for the same logical operation upon redelivery, or consumers may perform the side effect twice.

## Combining Outbox and Saga in Spring AI Tool Calling

The model should invoke one tool to initiate the business use case. The application service creates the saga, persists initial state, and writes the outbox command/event in the same transaction. Downstream services advance the saga asynchronously.

Avoid letting the model sequentially call `reserveInventory`, `capturePayment`, and `createShipment` as three independent tools if the business requires coordination and compensation. The model can stop midway, call them out of order, or repeat a step after failing to receive an answer.

### Tool Only Initiates the Workflow

~~~java
public record StartOrderResult(
        String orderId,
        String sagaId,
        String status,
        String statusUrl) {
}

@Component
class OrderWorkflowTools {

    private final OrderWorkflowService workflowService;

    OrderWorkflowTools(OrderWorkflowService workflowService) {
        this.workflowService = workflowService;
    }

    @Tool(description = "Start the order placement workflow and return a tracking ID")
    public StartOrderResult placeOrder(
            String cartId,
            ToolContext toolContext) {

        String tenantId = trustedContextValue(toolContext, "tenantId");
        String actorId = trustedContextValue(toolContext, "actorId");

        return workflowService.start(cartId, tenantId, actorId);
    }

    @Tool(description = "Look up order workflow status by saga ID")
    public OrderWorkflowStatus getOrderWorkflowStatus(
            String sagaId,
            ToolContext toolContext) {

        String tenantId = trustedContextValue(toolContext, "tenantId");
        return workflowService.status(sagaId, tenantId);
    }
}
~~~

The `start` service executes one local transaction:

~~~java
@Transactional
public StartOrderResult start(
        String cartId,
        String tenantId,
        String actorId) {

    Order order = orderService.createPending(cartId, tenantId, actorId);
    OrderSaga saga = sagaRepository.create(order.getId(), tenantId);

    outboxRepository.save(OutboxEvent.forCommand(
            UUID.randomUUID(),
            saga.getId(),
            "ReserveInventory",
            new ReserveInventoryCommand(saga.getId(), order.getId())
    ));

    return new StartOrderResult(
            order.getId(),
            saga.getId(),
            "RUNNING",
            "/orders/workflows/" + saga.getId()
    );
}
~~~

This is an architectural illustration; services, repositories, and event types are application components. The outbox relay dispatches the command after transaction commit. The orchestrator updates saga state as participant outcomes arrive.

### Returning Honest Outcomes to the Model

When the tool returns `RUNNING`, the model should only inform the user that the workflow has been accepted and provide the tracking ID. Never claim the order is confirmed or payment succeeded before the saga reaches `COMPLETED`.

You can expose a read tool `getOrderWorkflowStatus(sagaId)` so the model can answer progress questions. That tool must verify tenant/user from `ToolContext`; never let the model supply tenant IDs or access another user's saga.

For sensitive actions such as payment capture or order cancellation, use application/Spring AI confirmation before starting side effects. The model only proposes actions; authorization, confirmation, idempotency, and saga state remain under application control.

## Testing Outbox and Saga

Test every failure boundary, especially points where a process can crash after one side succeeds.

| Scenario | What to Verify |
|---|---|
| DB transaction rolls back | Neither business row nor outbox event exists. |
| DB commits, relay has not run yet | Outbox row remains pending and is sent later. |
| Broker ACK, relay dies before marking published | Message may resend; consumer applies side effect only once. |
| Broker unavailable | Event retries with backoff; no rows lost. |
| Multiple relay instances | Claim/lease prevents lost events; per-aggregate order preserved when needed. |
| Consumer receives the same event twice | Processed-event unique key blocks duplicate side effects. |
| Consumer commits but ACK fails | Redelivery does not apply the business update again. |
| Out-of-order event arrives | Version/state guard rejects or defers the event. |
| Payment fails due to business rule | Saga runs the appropriate compensation branch. |
| Payment timeout with unknown outcome | Queries provider by operation ID before retrying. |
| Compensation fails | Saga moves to `COMPENSATION_FAILED`/manual review and can resume later. |
| Duplicate command from model/tool retry | Idempotency key returns the existing saga/operation. |
| Server restarts mid-saga | Saga state, outbox, and step logs recover cleanly. |
| Older event schema version | Consumer handles compatibly or quarantines with reason. |
| Two sagas update the same resource concurrently | Reservation, version, or semantic lock protects invariants. |

For integration tests, use a real test database and broker or appropriate containers. Inject faults at these points: after DB commit, after broker ACK, and after consumer DB commit before ACK. Do not mock only the happy path, because the hardest parts of outbox/saga lie in crash windows and redelivery.

## Hands-On Exercise

Build an order-placement workflow involving inventory, payment, and shipping:

1. Order Service creates a `PENDING` order and an `OrderPlaced` outbox event in one transaction.
2. Relay sends the event to the broker; simulate broker unavailability and a process crash right after ACK.
3. Inventory Service consumes the event idempotently, reserves stock, and writes an `InventoryReserved` outbox event.
4. Payment Service captures payment using a provider idempotency key and emits `PaymentCaptured` or `PaymentRejected`.
5. Orchestrator persists saga state and decides whether to create a shipment or trigger compensation.
6. If payment is rejected, release inventory and move the order to `CANCELLED`.
7. If shipping fails transiently, retry forward; if it fails permanently after payment capture, issue a refund and then release inventory.
8. Test duplicate events, out-of-order events, unknown-outcome timeouts, and failed compensations.
9. Create one `@Tool` to start the saga and one read tool to check status; both read tenant/user from `ToolContext`.
10. Verify the model's response never claims completion while the saga is still `RUNNING` or `COMPENSATION_PENDING`.

You are finished when you can explain which event is written with which business transaction, who relays events, how consumers deduplicate, how the saga transitions when a step fails, and which compensations must run.

## Pre-Deployment Checklist

- [ ] Clearly defined which operations belong in each service's local transaction.
- [ ] Business state and outbox events are written in the same transaction.
- [ ] Relay marks `PUBLISHED` only after broker ACK.
- [ ] At-least-once delivery is accepted and consumers are designed to be idempotent.
- [ ] Events include event ID, aggregate ID, sequence/version, schema version, and correlation ID.
- [ ] Leases/claims prevent multiple relay instances from unintentionally processing the same row.
- [ ] Retry/backoff, dead-letter/quarantine, and resubmission tooling are in place.
- [ ] Per-aggregate ordering is preserved where business logic requires it.
- [ ] Consumers write deduplication markers in the same transaction as business updates.
- [ ] Consumers emit follow-up events using their own service outbox.
- [ ] Sagas persist state and step logs durably.
- [ ] Choreography vs. orchestration is chosen based on step count and error-branch complexity.
- [ ] Transient errors needing forward recovery are distinguished from business failures needing compensation.
- [ ] Compensations have idempotency, current-state checks, and failure-handling paths.
- [ ] Semantic locks/versions/reservations handle concurrent sagas.
- [ ] Spring AI tools initiate or query workflows; application services/orchestrators own business sequencing.
- [ ] `ToolContext` supplies trusted tenant/user; authorization is enforced in services.
- [ ] Models only report verified saga statuses.
- [ ] Fault-injection tests cover crash windows, duplicates, ordering, and compensation.

The transactional outbox guarantees data changes and event-emission intent commit together within one service. Sagas coordinate local transactions across services and use forward recovery or compensation to reach a consistent business state. Combining both patterns allows each step to retry and recover from crashes without assuming a single ACID transaction spans the entire system.

## References

- [Spring Modulith – Working with Application Events and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith – Event Publication Registry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublicationRegistry.html)
- [AWS Prescriptive Guidance – Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- [microservices.io – Saga Pattern](https://microservices.io/patterns/data/saga.html)
- [AWS Prescriptive Guidance – Saga Patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html)
- [Spring AI 2.1.0 – Tool Calling and Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools.html)
