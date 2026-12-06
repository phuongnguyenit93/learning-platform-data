# Sagas over Kafka and Compensation Responsibilities

A Saga is a design pattern for business transactions spanning multiple services. Each service executes a local transaction, emits the outcome for the next step, and provides a compensating action when the workflow cannot complete. Kafka transports commands and events; the application is responsible for persisting state, handling duplicates, timeouts, retries, and compensation.

A Saga does not create an ACID transaction across services. Compensation is a new business operation intended to move the system to an acceptable state; it is not a perfect physical rollback.

## 1. The Multi-Service Transaction Problem

Suppose a customer places an order. The workflow must create the order in Order Service, reserve stock in Inventory Service, authorize payment in Payment Service, and then create a shipment. Each service owns its own database. An SQL transaction inside Order Service cannot automatically commit or roll back transactions in Inventory and Payment. If Payment declines after Inventory reserved stock, the system must release the reserved inventory.

~~~mermaid
sequenceDiagram
    participant API
    participant O as Order/Saga Orchestrator
    participant I as Inventory
    participant P as Payment
    API->>O: Create order
    O->>O: Save order, saga and outbox
    O-->>I: ReserveInventory command
    I->>I: Reserve stock, inbox and outbox
    I-->>O: InventoryReserved event
    O->>O: Advance saga state
    O-->>P: AuthorizePayment command
    P->>P: Authorize payment
    P-->>O: PaymentDeclined event
    O->>O: Start compensation
    O-->>I: ReleaseInventory command
    I->>I: Release reservation
    I-->>O: InventoryReleased event
    O->>O: Mark saga COMPENSATED
~~~

## 2. Orchestration and Choreography

### Orchestration

An orchestrator stores a state machine and sends commands to each service. Each service executes its work and emits a result event. The orchestrator decides the next step or initiates compensation.

~~~mermaid
flowchart TD
    O["Saga Orchestrator + State Store"] -->|ReserveInventory command| I["Inventory Service"]
    I -->|InventoryReserved or InventoryRejected| O
    O -->|AuthorizePayment command| P["Payment Service"]
    P -->|PaymentAuthorized or PaymentDeclined| O
    O -->|CreateShipment command| S["Shipping Service"]
    S -->|ShipmentCreated or ShipmentRejected| O
    O -->|Compensation commands| I
    O -->|Compensation commands| P
~~~

Advantages:

- The business flow and step ordering are visible in one place.
- Current step, timeouts, retries, and compensation are easy to track.
- Deadlines and final states can be managed centrally.
- Participating services only need to handle commands and emit result events.

Limitations:

- The orchestrator is a critical business component that must scale and recover reliably.
- If it absorbs all business rules, it can become a bottleneck and introduce coupling.
- State machine transitions, versioning, and concurrency must be managed when multiple events for the same Saga arrive simultaneously.

An orchestrator should not make synchronous direct calls to every service and hold an HTTP request open for minutes. Instead, it emits commands over Kafka, persists state, and resumes upon receiving events.

### Choreography

There is no central orchestrator. Each service subscribes to the preceding service's event, performs a local transaction, and emits the next event.

~~~mermaid
flowchart LR
    O["Order Service"] -->|"OrderCreated"| I["Inventory Service"]
    I -->|"InventoryReserved"| P["Payment Service"]
    P -->|"PaymentAuthorized"| S["Shipping Service"]
    P -->|"PaymentDeclined"| I
    I -->|"InventoryReleased"| O
~~~

Advantages:

- Services have less dependency on a central coordinator.
- Simple flows can expand by adding subscribers.
- Each service owns its own decisions and data.

Limitations:

- Business flow is scattered across multiple topics and consumers.
- Seeing overall Saga state is difficult without correlation, event history, and state projections.
- Event cycles or implicit dependencies can make flows hard to understand.
- Timeouts, retries, and compensation must be designed explicitly across individual services or a process manager.

Choreography does not eliminate the need for state persistence. Services still require persistence and idempotency if they must remember received events, issued commands, or steps needing compensation after a restart.

### Comparison

| Criterion | Orchestration | Choreography |
|---|---|---|
| Flow control | Orchestrator sends commands | Services react to events |
| Global Saga state | Centralized | Distributed; requires projections/auditing |
| Observability | Steps are centralized | Requires strong correlation and tracing |
| Coupling | Services know command contracts | Services know other services' event contracts |
| Best fit | Long flows, many branches, complex compensation | Short flows, few branches, clear events |
| Risk | Orchestrator grows bloated | Hard to trace and change step ordering |

Choose orchestration when workflows involve multiple branches, deadlines, multi-step compensation, or require a single owner for global state. Choose choreography when reactions are independent and simple, and events form natural domain contracts. Every specific Saga needs one clear source of decisions.

## 3. Distinguishing Commands and Events

Both commands and events can travel over Kafka, but their meanings differ:

| Characteristic | Command | Event |
|---|---|---|
| Meaning | Requests an action to be performed | A fact that happened |
| Naming | Imperative: `ReserveInventory` | Past fact: `InventoryReserved` |
| Recipient | One responsible service/owner | Can have multiple subscribers |
| Outcome | Accepted, rejected, or failed | Recorded fact |
| Retry | Same command ID under idempotency policy | Consumer deduplicates by event ID |

For example: `ReserveInventory` is a command sent to Inventory Service; `InventoryReserved` is an event emitted after stock is reserved; `ReleaseInventory` is a compensating command; `InventoryReleased` confirms the reservation has been released.

Never emit `InventoryReserved` before the reservation transaction commits. If emitted early and the database rolls back, other services may act on something that never happened. Commands need an owner, timeout, outcome, and retry policy; events describe immutable facts and do not mean "do this."

## 4. IDs and Message Envelopes

| ID | Purpose |
|---|---|
| `sagaId` | Identifies a Saga instance from start to finish |
| `correlationId` | Links requests/messages belonging to the same business flow or trace |
| `causationId` | Identifies the command/event that directly caused the current message |
| `commandId` | Idempotency key for a command |
| `eventId` | Unique identifier of an event for deduplication |
| `aggregateId` | Business entity such as `orderId` |
| `stepId` | Identifies a step within the Saga |

Do not use `correlationId` in place of `eventId`. One Saga generates multiple events sharing the same `correlationId`; the inbox must deduplicate by a unique `eventId`/`messageId`. Do not use `sagaId` in place of `commandId` if a Saga can send multiple commands of the same type.

Command example:

~~~json
{
  "messageType": "ReserveInventory",
  "schemaVersion": 1,
  "commandId": "cmd-8b2f",
  "sagaId": "saga-7d91",
  "correlationId": "req-92a4",
  "causationId": "evt-order-created-17",
  "stepId": "reserve-inventory",
  "orderId": "order-42",
  "deadlineAt": "2026-11-20T10:15:00Z",
  "items": [{"sku": "SKU-1", "quantity": 2}]
}
~~~

Event example:

~~~json
{
  "messageType": "InventoryReserved",
  "schemaVersion": 1,
  "eventId": "evt-inventory-reserved-51",
  "sagaId": "saga-7d91",
  "correlationId": "req-92a4",
  "causationId": "cmd-8b2f",
  "stepId": "reserve-inventory",
  "orderId": "order-42",
  "reservationId": "reservation-100",
  "occurredAt": "2026-11-20T10:12:15Z"
}
~~~

Envelopes need schema versions, timestamps, and appropriate identifiers. Never place credentials, sensitive payment details, or unnecessary personal data in events.

## 5. Kafka Keys and Ordering

With Saga orchestration, `sagaId` is commonly used as the Kafka key for Saga messages so they land in the same partition within a topic. If state is partitioned by order, `orderId` can be used; the choice must align with state ownership.

Kafka guarantees ordering within one partition, not globally across partitions, topics, independent producers, or between a database commit and Kafka publish.

Do not assume `PaymentAuthorized` always arrives before a timeout event simply because payment occurred earlier in business time. The state machine must verify `stepId`, `sagaVersion`, current state, and valid transitions.

Using the same key across multiple topics does not establish global ordering across topics. Use version/sequence checks to reject stale events or handle late arrivals. Increasing partition counts can alter key-to-partition mappings; if ordering is critical, establish a migration plan.

## 6. State Machine and Persistence

Saga state must be persisted outside consumer memory. After a restart, the service must know what status the Saga is in, which steps succeeded or are waiting, which command IDs were sent, attempt counts, next retry times, deadlines, which steps require compensation, state version, and failure reasons.

Example Saga table:

~~~sql
CREATE TABLE saga_instance (
    saga_id          VARCHAR(100) PRIMARY KEY,
    order_id         VARCHAR(100) NOT NULL,
    correlation_id   VARCHAR(100) NOT NULL,
    saga_type        VARCHAR(80) NOT NULL,
    status           VARCHAR(40) NOT NULL,
    current_step     VARCHAR(80),
    version          BIGINT NOT NULL,
    deadline_at      TIMESTAMP WITH TIME ZONE,
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    failure_code     VARCHAR(100),
    failure_detail   TEXT
);
~~~

Example step table:

~~~sql
CREATE TABLE saga_step (
    saga_id          VARCHAR(100) NOT NULL,
    step_id          VARCHAR(80) NOT NULL,
    status           VARCHAR(40) NOT NULL,
    command_id       VARCHAR(100),
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMP WITH TIME ZONE,
    completed_at     TIMESTAMP WITH TIME ZONE,
    compensation_id  VARCHAR(100),
    last_error       TEXT,
    PRIMARY KEY (saga_id, step_id)
);
~~~

`version` supports optimistic locking. Every transition must verify `version` or acquire a row lock so two consumer instances cannot advance the same Saga concurrently. Consider maintaining an append-only history/audit table to trace transitions rather than merely overwriting the latest state.

Common Saga statuses include `STARTED`, `RUNNING`, `WAITING`, `COMPENSATING`, `COMPLETED`, `COMPENSATED`, and `FAILED_MANUAL_REVIEW`. Step statuses should be more granular: `PENDING`, `COMMAND_SENT`, `SUCCEEDED`, `RETRY_WAIT`, `TIMED_OUT_UNKNOWN`, `COMPENSATING`, `COMPENSATED`, or `FAILED`. Separating Saga status from step status shows where the overall workflow stands and which side effects occurred.

| Current State | Input | Next State | Action |
|---|---|---|---|
| `STARTED` | Saga created | `RUNNING` | Send `ReserveInventory` |
| `RUNNING/RESERVING` | `InventoryReserved` | `RUNNING/PAYING` | Send `AuthorizePayment` |
| `RUNNING/PAYING` | `PaymentAuthorized` | `RUNNING/SHIPPING` | Send `CreateShipment` |
| `RUNNING/PAYING` | `PaymentDeclined` | `COMPENSATING` | Send `ReleaseInventory` |
| `RUNNING/SHIPPING` | `ShipmentCreated` | `COMPLETED` | Confirm order |
| `COMPENSATING` | `InventoryReleased` | `COMPENSATED` | Finish Saga |

An event that does not match current state may be a duplicate, stale, early, late, or a contract error. Never ignore it silently: log, classify, and decide whether to ignore with audit, retry, or route to manual review.

## 7. Transaction Boundaries and Dual-Writes

Each Saga step should be a short local transaction:

1. Check whether the command/event has already been processed.
2. Validate business preconditions.
3. Update the service's database.
4. Write the outbox message in the same database transaction.
5. Commit.

Never hold database locks while waiting on Kafka or another service. Never keep a transaction open while awaiting a payment response or shipment completion.

If code commits to the database and then calls `KafkaTemplate.send()`:

- Database commits, but the process crashes before publishing: state changed, event lost.
- Publish succeeds, but the database rolls back: the event describes an uncommitted change.
- Publish times out: the producer does not know whether the broker accepted the record; retries can create duplicates.

Two separate systems do not form an atomic transaction simply because both calls sit in the same Java method.

## 8. Transactional Outbox

Outbox writes business state and outbound messages in the same database transaction. A relay or CDC connector reads the outbox and publishes to Kafka.

~~~mermaid
flowchart LR
    A["Service handler"] --> T["Local DB transaction"]
    T --> D["Business tables"]
    T --> O["Outbox table"]
    O --> R["Outbox relay or CDC"]
    R --> K["Kafka topic"]
    K --> C["Next service"]
~~~

~~~sql
CREATE TABLE outbox_message (
    message_id       VARCHAR(100) PRIMARY KEY,
    aggregate_id     VARCHAR(100) NOT NULL,
    aggregate_seq    BIGINT,
    message_type     VARCHAR(120) NOT NULL,
    topic_name       VARCHAR(200) NOT NULL,
    message_key      VARCHAR(200) NOT NULL,
    payload          JSONB NOT NULL,
    status           VARCHAR(20) NOT NULL DEFAULT 'NEW',
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at     TIMESTAMP WITH TIME ZONE
);
~~~

The relay reads `NEW` rows, sends records to Kafka, and marks them `PUBLISHED`. If the relay crashes after Kafka accepts the record but before updating status, the record may be sent again. Outbox eliminates message loss from dual-writes, yet does not guarantee consumers receive messages only once. Consumers still require inbox/idempotency.

CDC tools such as Debezium Outbox Event Router can read outbox changes from the database transaction log. A polling relay is simpler but must handle locking, batching, retries, ordering, and row cleanup. Event IDs must remain stable across re-publications.

If event ordering per aggregate must be preserved, store `aggregate_seq` and publish in sequence. The relay must prevent multiple workers from publishing sequence numbers for the same aggregate out of order. Using `aggregate_id` as the Kafka key only helps when the relay emits records in the right order.

## 9. Inbox and Idempotent Consumers

Kafka is usually handled with at-least-once semantics at the application layer: a consumer can reprocess a record if the process crashes after committing the database transaction but before committing the offset. An inbox stores processed message IDs in the same transaction as side effects.

~~~sql
CREATE TABLE inbox_message (
    subscriber_id    VARCHAR(120) NOT NULL,
    message_id       VARCHAR(100) NOT NULL,
    processed_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (subscriber_id, message_id)
);
~~~

Consumer processing flow:

1. Start a DB transaction.
2. Insert subscriber ID and message ID into the inbox.
3. On conflict/already exists, exit without repeating side effects.
4. If new, update business data and write the response/event to the outbox.
5. Commit the DB transaction.
6. Only then complete the listener execution so offsets commit per container configuration.

If the process crashes after step 5 and before step 6, Kafka redelivers the record; the inbox detects the duplicate and prevents repeated side effects.

Idempotency keys must represent one specific command/event. Do not rely on a payload hash if two valid commands share the same payload yet represent two distinct executions.

## 10. Compensation Is a Business Action, Not a Rollback

| Completed Step | Possible Compensation | Limitation |
|---|---|---|
| Reserve inventory | Release reservation | Items may already be packed or transitioned |
| Authorize payment | Void authorization | Authorization may already be captured or expired |
| Capture payment | Refund | Refunds can be slow, incur fees, or be partial |
| Create shipment | Cancel shipment | Cannot cancel once handed over to carrier |
| Apply coupon | Restore coupon quota | Quota rules or expiration may have changed |
| Send email | Send correction email | Cannot unsend an already delivered email |

Compensation does not necessarily undo every impact. A refund does not erase the time a customer waited; cancelling a shipment may incur fees; a sent email cannot be pulled back from an inbox.

Designing compensation requires answering which business state is restored, which side effects are irreversible, whether refunds/credits/customer notices are needed, whether compensation itself can fail or time out, whether running it twice is safe, and how to handle an original step arriving late after the Saga begins compensating.

If steps succeed in order A → B → C and C fails, compensation often runs B⁻¹ → A⁻¹. Yet compensation ordering must follow business dependencies, not blindly reverse a list. Some compensations can run concurrently if independent; others must run sequentially to avoid violating invariants.

Never compensate a step that has not succeeded. If step outcome is unknown due to a timeout, query business state or send an idempotent command to determine the result before deciding to compensate.

## 11. Retries, Timeouts, and Unknown Outcomes

| Error Category | Examples | Action |
|---|---|---|
| Transient | Network reset, broker unavailable, database deadlock | Bounded retry with backoff |
| Overload | Rate limit, quota, downstream throttling | Backoff, reduce concurrency, or wait for quota |
| Business rejection | Insufficient stock, card declined | Do not blindly retry; branch to business/compensation path |
| Invalid data | Bad schema, missing fields | Do not retry infinitely; quarantine/DLQ |
| Unknown outcome | Request timed out after service may have committed | Query by idempotency key or retry with same command ID |
| Permanent error | Missing resource, prohibited by policy | Halt step according to business policy |

Retries use exponential backoff and jitter:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Bound retry attempts, total retry duration, and overall Saga deadline. A retry topic or scheduler can delay subsequent attempts; never block a consumer thread with `Thread.sleep()` while waiting.

### Timeout Does Not Mean Step Failure

A timeout only means the orchestrator has not received a result within the deadline. The target service may already have completed the side effect while the response event was delayed or lost.

On timeout:

1. Mark the step `TIMED_OUT/UNKNOWN`; do not prematurely assume the side effect did not happen.
2. Query the target service by command ID/idempotency key if a lookup API exists.
3. If not processed yet, resend with the same command ID so the service deduplicates.
4. If already succeeded, continue the Saga or trigger compensation per policy.
5. If status cannot be determined, route to manual review instead of compensating blindly.

A timeout event and a success event can arrive concurrently. State transitions must use version/CAS or row locks so only one branch wins. Late-arriving events must be recorded as late events with an audit trail.

### Scheduling Timeouts

Kafka does not provide native per-message timers. You can use a database deadline table with a scheduler/poller, time-bucketed delay topics, retry topics, or an external scheduler that emits timeout commands/events.

Do not stall a partition consumer on a message waiting for several minutes. Timers must survive restarts, be idempotent, and verify the Saga is still on the expected step before firing a timeout.

## 12. Duplicates, Out-of-Order, and Late Events

A Saga can receive the same event multiple times, an event for an old step after the Saga progressed, a timeout after a step succeeded, a success event after compensation started, or two conflicting outcome events due to retries or races.

Rules:

1. Deduplicate by event ID/message ID via the inbox.
2. Verify saga ID, step ID, and command ID.
3. Verify current state and version.
4. Apply only valid transitions.
5. Log late events in an audit record.
6. If a late success proves a side effect happened after compensation began, emit additional compensation or escalate to manual review.

Do not rely solely on Kafka offsets to determine whether an event is new or stale at the business level. Offsets only order records within one partition; they do not establish order across topics or database state.

## 13. Saga Orchestration Example with Java and Spring Kafka

The following example illustrates boundaries between listener, state machine, outbox, and commands. Repositories/DTOs are domain adapters to implement according to your application's database and schema.

### Message Contracts

~~~java
public record ReserveInventory(
    String commandId,
    String sagaId,
    String correlationId,
    String causationId,
    String orderId,
    List<OrderLine> lines
) {}

public record InventoryReserved(
    String eventId,
    String sagaId,
    String correlationId,
    String causationId,
    String orderId,
    String reservationId
) {}

public record PaymentDeclined(
    String eventId,
    String sagaId,
    String correlationId,
    String causationId,
    String orderId,
    String reasonCode
) {}

public record ReleaseInventory(
    String commandId,
    String sagaId,
    String correlationId,
    String causationId,
    String orderId,
    String reservationId
) {}
~~~

Commands carry a stable `commandId` so Inventory Service can deduplicate. Events carry their own `eventId` so the orchestrator can deduplicate. `causationId` links responses back to the command that triggered them.

### Starting the Saga in Order Service

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final SagaRepository sagas;
    private final OutboxRepository outbox;

    public OrderApplicationService(
        OrderRepository orders,
        SagaRepository sagas,
        OutboxRepository outbox
    ) {
        this.orders = orders;
        this.sagas = sagas;
        this.outbox = outbox;
    }

    @Transactional
    public String placeOrder(CreateOrder request) {
        String sagaId = UUID.randomUUID().toString();
        String correlationId = request.correlationId();
        String orderId = UUID.randomUUID().toString();
        String commandId = UUID.randomUUID().toString();

        orders.createPending(orderId, request);
        sagas.insertStarted(sagaId, orderId, correlationId, "RESERVING_INVENTORY");

        ReserveInventory command = new ReserveInventory(
            commandId, sagaId, correlationId,
            "order-created:" + orderId, orderId, request.lines()
        );
        outbox.append(
            commandId, "inventory.commands", sagaId,
            "ReserveInventory", command
        );
        return sagaId;
    }
}
~~~

Order row, Saga state, and outbox command are written in the same database transaction. The relay publishes the command after commit. The API can return `202 Accepted` with the order/saga ID; final status is queried via an API or pushed via notification once the Saga finishes.

### Receiving Events and Advancing State

~~~java
@Component
public class SagaEventListener {
    private final SagaApplicationService sagaService;

    public SagaEventListener(SagaApplicationService sagaService) {
        this.sagaService = sagaService;
    }

    @KafkaListener(topics = "saga.events", groupId = "order-saga")
    public void onSagaEvent(SagaEventEnvelope event) {
        sagaService.handle(event);
    }
}
~~~

One listener receiving an envelope and dispatching by message type avoids the bug of declaring multiple listeners on the same group/topic while expecting all listeners to receive the same record. A consumer group distributes records across members; it does not broadcast each record to every listener. Externalize production topic/group configuration via properties.

### Handling Events in Local Transactions

~~~java
@Service
public class SagaApplicationService {
    private final InboxRepository inbox;
    private final SagaRepository sagas;
    private final OutboxRepository outbox;
    private final OrderRepository orders;

    public SagaApplicationService(
        InboxRepository inbox,
        SagaRepository sagas,
        OutboxRepository outbox,
        OrderRepository orders
    ) {
        this.inbox = inbox;
        this.sagas = sagas;
        this.outbox = outbox;
        this.orders = orders;
    }

    @Transactional
    public void onInventoryReserved(InventoryReserved event) {
        if (!inbox.insertIfAbsent("order-saga", event.eventId())) {
            return;
        }
        Saga saga = sagas.findForUpdate(event.sagaId()).orElseThrow();
        if (!saga.isWaitingFor("RESERVING_INVENTORY")) {
            sagas.recordLateOrUnexpectedEvent(event.sagaId(), event.eventId());
            return;
        }

        saga.markStepSucceeded("RESERVING_INVENTORY", event.reservationId());
        saga.moveTo("AUTHORIZING_PAYMENT");
        sagas.save(saga);

        AuthorizePayment command = AuthorizePayment.forSaga(
            saga.id(), saga.orderId(), event.eventId()
        );
        outbox.append(
            command.commandId(), "payment.commands", saga.id(),
            "AuthorizePayment", command
        );
    }

    @Transactional
    public void onPaymentDeclined(PaymentDeclined event) {
        if (!inbox.insertIfAbsent("order-saga", event.eventId())) {
            return;
        }
        Saga saga = sagas.findForUpdate(event.sagaId()).orElseThrow();
        if (!saga.isWaitingFor("AUTHORIZING_PAYMENT")) {
            sagas.recordLateOrUnexpectedEvent(event.sagaId(), event.eventId());
            return;
        }

        saga.markStepFailed("AUTHORIZING_PAYMENT", event.reasonCode());
        saga.moveTo("COMPENSATING_INVENTORY");
        sagas.save(saga);

        ReleaseInventory compensation = ReleaseInventory.forSaga(
            saga.id(), saga.orderId(), saga.reservationId(), event.eventId()
        );
        outbox.append(
            compensation.commandId(), "inventory.commands", saga.id(),
            "ReleaseInventory", compensation
        );
        orders.markPaymentDeclined(saga.orderId(), event.reasonCode());
    }
}
~~~

This is an illustrative skeleton. The inbox insert requires a DB unique constraint; `findForUpdate` or optimistic versioning must protect concurrent transitions; outbox append must participate in the same transaction. Events not matching current state should be classified as late/duplicate/unexpected rather than silently ignored without logging.

### Inventory Service Consumer

~~~java
@KafkaListener(topics = "inventory.commands", groupId = "inventory")
public void reserveInventory(ReserveInventory command) {
    inventoryApplicationService.reserve(command);
}

@Service
public class InventoryApplicationService {
    private final InboxRepository inbox;
    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final OutboxRepository outbox;

    @Transactional
    public void reserve(ReserveInventory command) {
        if (!inbox.insertIfAbsent("inventory-reserve", command.commandId())) {
            return;
        }
        ReservationResult result =
            inventory.reserveAtomically(command.orderId(), command.lines());

        if (result.success()) {
            reservations.save(result.reservation());
            outbox.append(
                "evt-" + command.commandId(), "saga.events", command.sagaId(),
                "InventoryReserved",
                InventoryReserved.from(command, result.reservation())
            );
        } else {
            outbox.append(
                "evt-rejected-" + command.commandId(), "saga.events",
                command.sagaId(), "InventoryRejected",
                InventoryRejected.from(command, result.reason())
            );
        }
    }
}
~~~

This example assumes `reserveAtomically` prevents overselling stock, such as via a conditional update or row lock checking affected rows. Never read inventory first and then update unconditionally, because two concurrent Sagas could reserve the same stock.

## 14. Compensation in Java/Spring Kafka

Inventory Service handles compensating commands using the same idempotency rules:

~~~java
@Transactional
public void release(ReleaseInventory command) {
    if (!inbox.insertIfAbsent("inventory-release", command.commandId())) {
        return;
    }

    Reservation reservation =
        reservations.findByIdForUpdate(command.reservationId()).orElseThrow();

    if (reservation.isReleased()) {
        return;
    }
    if (!reservation.canBeReleased()) {
        outbox.append(
            "evt-release-blocked-" + command.commandId(), "saga.events",
            command.sagaId(), "InventoryReleaseBlocked",
            InventoryReleaseBlocked.from(command, reservation.status())
        );
        return;
    }

    inventory.release(reservation);
    reservation.markReleased();
    outbox.append(
        "evt-released-" + command.commandId(), "saga.events",
        command.sagaId(), "InventoryReleased",
        InventoryReleased.from(command, reservation)
    );
}
~~~

This is an abbreviated service method; the listener should invoke a separate Spring bean so `@Transactional` proxying applies cleanly. Production code must handle missing reservations, already-shipped items, or already-released reservations, emitting explicit domain outcomes for each state.

If a reservation cannot be released because goods moved to fulfillment, never pretend compensation succeeded. Emit an appropriate outcome event so the orchestrator can cancel the shipment, initiate a return, issue a refund, or route to manual review.

## 15. Spring Transactions and Kafka Offsets

`@Transactional` does not by default create a distributed transaction across a database and Kafka.

For listeners updating a database:

- The DB transaction commits business state + inbox + outbox.
- After the listener finishes successfully, the container commits the Kafka offset according to ack mode/container configuration.
- If the process crashes between DB commit and offset commit, the record is redelivered; the inbox rejects duplicates.
- If the DB transaction rolls back, the listener throws an exception for the error handler/retry policy to handle; never ack the record as succeeded.

A Kafka producer transaction can atomically write output records and consumer offsets inside Kafka, but does not span arbitrary database transactions. Kafka EOS does not automatically protect side effects in PostgreSQL, REST APIs, payment gateways, or systems external to Kafka.

Never assume two `@Transactional` annotations imply atomicity across DB and Kafka. Design outbox/inbox explicitly and clarify which commits first, where retries occur, and which key deduplicates.

## 16. Timeouts and Retries in Spring

Deadlines can be stored in step state and polled by a scheduler that emits timeout commands. The scheduler must claim rows with a lock/lease so multiple instances do not emit duplicate timeouts indefinitely.

~~~java
@Scheduled(fixedDelay = 1000)
public void publishDueTimeouts() {
    List<SagaStep> dueSteps =
        stepRepository.claimExpiredSteps(Instant.now(), 100);

    for (SagaStep step : dueSteps) {
        outboxRepository.appendTimeoutIfAbsent(
            step.sagaId(), step.stepId(), step.timeoutGeneration()
        );
    }
}
~~~

`claimExpiredSteps` requires atomic claim/lease semantics and `appendTimeoutIfAbsent` requires a unique key. Timeout events should carry saga ID, step ID, and generation or expected version; handlers apply them only if the Saga is still waiting on that exact generation.

For transient errors, use Spring Kafka retry topics/backoff or an outbox scheduler. Retry with the same `commandId` so consumers deduplicate side effects. If initiating a fresh business attempt, generate a new `commandId` while preserving `sagaId` and `causationId`.

Do not retry business rejections such as "insufficient stock" infinitely. That is a domain outcome, not an infrastructure failure.

## 17. Failed Compensation and Manual Recovery

Compensation is itself a distributed step: it has commands, timeouts, retries, idempotency, and result events. It can fail due to service unavailability, changed business state, or external systems that do not support reversal.

Recommended policy:

1. Retry transient failures with bounded attempts and backoff.
2. Query status before retrying if the previous outcome was unknown.
3. Do not issue a new compensation with a new ID merely because of a producer timeout; keep the idempotency key for the same compensating action.
4. If compensation is rejected due to business constraints, record a failure code and escalate to manual review.
5. Alert based on age, amount, and criticality of compensating Sagas.
6. Provide audited operator tools to retry, skip per policy, or manually complete steps.

Never mark a Saga `COMPENSATED` simply because a compensation command was sent. Mark it complete only after receiving a successful compensation outcome or an approved business resolution.

## 18. Choosing the Right Boundary: Outbox/Inbox vs. Kafka Transactions

| Scenario | Appropriate Mechanism | What Is Guaranteed |
|---|---|---|
| DB update needing a Kafka event | Transactional Outbox | DB state and outbox row commit together |
| Consumer updating DB with possible redelivery | Inbox + DB transaction | DB side effects do not repeat per message ID |
| Pure Kafka consume-transform-produce | Kafka transactions/EOS | Kafka outputs and input offsets commit atomically inside Kafka |
| Calling external API/payment | Idempotency key + request state + reconciliation | Reduces duplicates; requires API idempotency or status lookup |
| Sending email/notification | Outbox + delivery state + deduplication | Controlled retries; already-sent side effects cannot be recalled |

Outbox/inbox do not turn external side effects into exactly-once operations. They build a safer at-least-once foundation through stable IDs and deduplication. For payment gateways, pass a stable payment request ID and query transaction status by ID before retrying or refunding.

## 19. Observability for Sagas

Minimum structured log fields:

- Saga ID, correlation ID, order ID.
- Event ID/command ID, causation ID, step ID.
- Previous/next state and Saga version.
- Attempt count, retry delay, deadline, and timeout generation.
- Compensation action/result.
- Failure code and owning step service.

Do not merely log "Kafka message processed." You need to see which message moved which Saga from which state to which state.

Recommended metrics:

| Metric | Meaning |
|---|---|
| `saga_started_total` | Number of Sagas started |
| `saga_completed_total` | Number of Sagas completed |
| `saga_compensated_total` | Number of Sagas compensated successfully |
| `saga_manual_review_total` | Sagas requiring intervention |
| `saga_step_duration_seconds` | Duration of each step |
| `saga_age_seconds` | Age of incomplete Sagas |
| `saga_retry_total` | Number of retries |
| `saga_compensation_failure_total` | Compensation failures |
| `outbox_oldest_unpublished_seconds` | Age of oldest unpublished outbox message |
| `inbox_duplicate_total` | Number of deduplicated messages |

Never use `sagaId`, `orderId`, or `eventId` as metric labels because cardinality grows unboundedly. Keep those IDs in logs and traces; use bounded-cardinality metric labels such as step type, service, outcome, and error class.

Propagate trace context in Kafka headers. `correlationId` locates an entire Saga; trace/span IDs connect technical executions. Because Sagas can run for hours or days—outliving a single distributed trace—start new traces per step linked via span links or `correlationId`.

Dashboards should track Saga counts by state and age, longest-waiting steps, retries/DLQ by service and error class, active/failed compensations, outbox backlog and oldest row age, inbox duplicate rates, and consumer lag on Saga topics.

## 20. Saga Operational Runbook

When a Saga stops progressing:

1. Locate the `sagaId` or `correlationId` in APIs or logs.
2. Read the Saga state and version from the state store.
3. Inspect the pending step, command ID, attempt count, and deadline.
4. Check whether the outbox row was published; if not, inspect the relay/CDC.
5. Check topic/partition/offset and consumer lag on the target service.
6. Search events by `causationId`/`commandId` to verify whether the target service executed the side effect.
7. Check the inbox to see whether the message was processed in the DB.
8. On timeout, query the step's owning service by idempotency key before retrying.
9. If compensation is required, confirm the original side effect occurred and compensation remains valid.
10. If compensation fails or status is unknown, transition to `FAILED_MANUAL_REVIEW`, open an incident/audit ticket, and stop infinite retries.
11. After remediation, log the operator ID, reason, command/event ID, and new state transition.

### Payment Timeout

- Never conclude payment failed solely because no response arrived.
- Query Payment Service/gateway using the payment request ID.
- If already authorized, proceed to the next step or void per policy.
- If not yet processed, retry using the same idempotency key.
- If gateway status is unknown, halt automation and escalate to manual review to avoid double charging.

### Inventory Release Compensation Timeout

- Query the reservation by reservation ID.
- If already released, record the outcome and advance the Saga even if the reply event was lost.
- If not released and still eligible, retry with the same compensation ID.
- If inventory already moved to fulfillment, do not force-adjust stock; transition to shipment cancellation/return or manual review.

## 21. Common Design Mistakes

- **Treating Sagas as distributed rollbacks:** compensation is a new business action, not an erasure of every side effect.
- **Not persisting state:** restarts lose in-flight steps and leave recovery ambiguous.
- **Skipping an inbox:** redeliveries cause duplicate reservations, charges, or refunds.
- **Publishing after DB commit without outbox:** crashes between operations lose events.
- **Using correlation ID as event ID:** mistakenly deduplicates multiple valid events within the same Saga.
- **Retrying timeouts with a new command ID:** the earlier attempt may have succeeded, causing double execution.
- **Equating timeout with failure:** risks compensating an unverified side effect.
- **Ignoring late events:** risks missing side effects that require compensation.
- **Committing offsets before DB transactions:** crashes can lose processing.
- **Holding DB transactions open while waiting for another service:** causes long locks, deadlocks, and coupling.
- **Omitting global Saga deadlines:** Sagas can stay `RUNNING` indefinitely.
- **Lacking manual recovery:** failed compensation leaves business state stuck.
- **Using `sagaId` as a metric label:** causes unbounded cardinality explosion.

## 22. Production Design Checklist

- [ ] Choose orchestration or choreography and assign flow ownership.
- [ ] Map steps, success/failure conditions, and compensation for every side effect.
- [ ] Distinguish commands from events; commands have owners and idempotency keys.
- [ ] Define `sagaId`, `correlationId`, `causationId`, `commandId`, `eventId`, and `stepId`.
- [ ] Pick Kafka keys that preserve ordering within partitions.
- [ ] Persist Saga state, step state, attempt count, deadlines, and version.
- [ ] Use optimistic locking or row locks against concurrent transitions.
- [ ] Use Outbox for DB updates + Kafka publishing.
- [ ] Use Inbox/unique constraints for consumer deduplication.
- [ ] Keep every local transaction short; never hold transactions while waiting on other services.
- [ ] Retry transient errors with backoff/jitter, max attempts, and deadlines.
- [ ] Never treat timeouts as proof a side effect did not occur.
- [ ] Make compensations idempotent with their own timeouts, retries, and outcomes.
- [ ] Handle late/out-of-order events and timeout/success races.
- [ ] Set up DLQs/quarantine and controlled replay procedures.
- [ ] Provide manual review/repair for compensations that cannot auto-complete.
- [ ] Track metrics for Saga age, step duration, outbox backlog, and compensation failures.
- [ ] Include `correlationId` in logs/traces while keeping high-cardinality IDs out of metric labels.
- [ ] Ensure runbooks support queries by saga, command, reservation, and payment ID.
- [ ] Test crashes between DB commit and Kafka offset commit, duplicates, timeouts, late events, and compensation failures.

## 23. Practice Exercises

1. Design an order placement Saga involving inventory reservation, payment authorization, and shipment creation. Diagram both orchestration and choreography.
2. Define command/event envelopes carrying `sagaId`, `correlationId`, `causationId`, `commandId`, and `eventId`.
3. Create Saga, step, outbox, and inbox tables in PostgreSQL and implement state transitions with optimistic locking.
4. Build a Spring Kafka listener receiving `InventoryReserved`, writing to the inbox, updating the Saga, and appending `AuthorizePayment` to the outbox in one transaction.
5. Intentionally crash after DB commit but before Kafka offset commit; verify the inbox prevents duplicate side effects.
6. Intentionally time out Payment Service after payment is authorized; query by idempotency key and decide whether to proceed or void.
7. Deliver `ReleaseInventory` twice; verify compensation is idempotent.
8. Send a late event after the Saga starts compensating; determine the right transition and manual recovery behavior.
9. Force compensation to fail repeatedly; verify the Saga enters manual review and triggers an alert.
10. Build a dashboard for Saga age, step latency, retries, outbox backlog, and compensation failures.

A Saga over Kafka is a business state machine running atop local transactions. Kafka transports commands and events; each service's database holds the truth about its own side effects. Outbox/inbox, idempotency, bounded timeouts, and persistent compensation make the workflow resilient to crashes, redeliveries, and ambiguous outcomes. A design is complete only when it covers the happy path, compensation path, manual recovery path, and an operational runbook for verifying state before intervening.
