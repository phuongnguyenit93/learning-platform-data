# Workflow Events

In a workflow DSL, steps do not always execute continuously from start to finish. A process may need to wait for customer confirmation, wait for a payment system response, receive a notification from a warehouse, or resume when a specific time arrives. A **workflow event** is a signal indicating that something has happened and can cause a process to start, resume, transition states, or execute the next action.

For example, an order-processing workflow might wait for `PaymentSucceeded`, receive `InventoryReserved`, or stop on `PaymentFailed`. These events can come from the workflow itself, an external service, a user, a scheduler, or a message broker.

To support events reliably, a DSL needs to describe event types, accompanying data, triggering conditions, how events correlate to process instances, processing order, delivery guarantees, retries, timeouts, versioning, and security. The runtime needs to receive events, find the right waiting workflow, check conditions, update states, and record processing outcomes.

## 1. What is a workflow event?

An event is a record or message representing something that happened at a point in time. In a workflow, events typically trigger or supply data for a transition.

Example:

```text
PaymentAuthorized {
    orderId: OrderId
    paymentId: PaymentId
    amount: Money
    occurredAt: Instant
}
```

The `PaymentAuthorized` event indicates that payment has been approved. The workflow can receive this event and transition from `AwaitingPayment` to `PreparingShipment`.

### 1.1. Events describe facts that have occurred

Events are usually named in the past tense or as an occurred state: `OrderSubmitted`, `PaymentCaptured`, `ShipmentDispatched`, `CustomerConfirmed`. This naming convention emphasizes that an event describes something that already happened, not a request for a future action.

### 1.2. Events vs. states

A state describes the current condition of an object or workflow. An event describes a change or occurrence.

| Concept | Example | Meaning |
|---|---|---|
| State | `order.status = PAID` | The order is currently in the paid state |
| Event | `PaymentCaptured` | Payment has just been successfully recorded |
| Command | `CapturePayment` | Request for the system to perform payment capture |
| Query | `GetPaymentStatus` | Request to read payment status |

### 1.3. Events vs. commands

A command requests an action; an event notifies of an outcome or occurrence. A command can be rejected or fail. An event is emitted when the described occurrence actually happens according to the system contract.

Example:

```text
command CapturePayment(orderId)
event PaymentCaptured(orderId, paymentId, amount)
```

Do not use event names like `DoPayment` if it is actually an execution request. Separating commands and events helps workflows clearly represent requests, outcomes, and errors.

## 2. Role of events in workflows

Events can participate at multiple points in a process lifecycle:

- Starting a new workflow when receiving a request or notification.
- Waking up an instance waiting for an event.
- Choosing the next branch based on event type or payload.
- Updating workflow data and variables.
- Completing, canceling, or moving a workflow into an error state.
- Emitting notifications to other workflows or external systems.
- Triggering timers, retries, or escalations.

Order workflow example:

```text
OrderSubmitted
      |
      v
ValidateOrder
      |
      v
RequestPayment
      |
      v
Wait for PaymentCaptured or PaymentFailed
      |                         |
      v                         v
ReserveInventory             CancelOrder
      |
      v
Wait for InventoryReserved
      |
      v
CreateShipment
```

Events allow processes to coordinate independent systems without holding an open synchronous call throughout the wait period.

## 3. Event sources

Events can come from many sources. A DSL should distinguish sources if doing so affects authentication, routing, or semantics.

| Source | Example |
|---|---|
| Users | `CustomerApproved`, `DocumentUploaded` |
| Business applications | `OrderSubmitted`, `InvoiceIssued` |
| External services | `PaymentCaptured`, `CarrierDelivered` |
| Database/CDC | `CustomerRecordChanged` |
| Message brokers | Messages published from a topic or queue |
| Timers/schedulers | `ReviewDeadlineReached`, `DailySettlementDue` |
| Other workflows | `ApprovalCompleted`, `SubprocessFailed` |
| Operational systems | `ServiceUnavailable`, `ManualInterventionRequested` |

### 3.1. External events

External events originate outside the workflow runtime, such as webhooks from a payment gateway. The runtime needs to authenticate the source, validate the schema, and prevent duplicate processing.

### 3.2. Internal events

Internal events are emitted by a step or service within the same application. The runtime can process them immediately or enqueue them to preserve order and decouple steps.

### 3.3. Timer events

Timer events occur when a point in time or duration is reached, such as `PaymentTimeout` after 15 minutes if `PaymentCaptured` has not been received. Timers must be tied to the workflow instance and canceled or invalidated when the wait condition ends.

### 3.4. Error events

Error events represent errors or exceptions that the workflow can catch and handle. Business errors like `PaymentDeclined` must be distinguished from technical errors like timeouts or service unavailability.

## 4. Defining event types

A DSL can allow declaring event types along with typed payloads:

```text
event PaymentCaptured {
    orderId: OrderId
    paymentId: PaymentId
    amount: Money
    occurredAt: Instant
}

event PaymentDeclined {
    orderId: OrderId
    paymentId: PaymentId
    reason: DeclineReason
    occurredAt: Instant
}
```

Declaring event types enables the compiler to check field names, data types, required fields, and compatibility between producers and consumers.

### 4.1. Event name

Event names should describe what occurred and carry stable meaning in the domain. Avoid overly generic names like `Update`, `Message`, or `StatusChanged` without additional type or context.

### 4.2. Payload

The payload carries the data consumers need for processing. Carry only necessary information and avoid sending entire large objects if consumers only need an ID and a few attributes.

### 4.3. Required and optional fields

Event schemas must specify required and optional fields. Consumers must have deterministic behavior when optional fields are absent.

### 4.4. Immutable events

Events are generally treated as immutable once emitted. If information was wrong, the system can emit an adjustment or compensating event rather than silently editing an event already processed by consumers.

### 4.5. Events are not arbitrary snapshots

Payloads can contain data as of when the event occurred. If a consumer needs the latest state, it can query the system of record. Distinguish snapshot payloads from reference IDs so consumers do not mistakenly assume an event always contains current state.

## 5. Event envelope and metadata

Beyond the business payload, messages typically have an envelope containing metadata for routing, correlation, deduplication, and auditing.

Conceptual structure example:

```json
{
  "id": "evt-8f31",
  "type": "PaymentCaptured",
  "schemaVersion": 2,
  "source": "payment-service",
  "subject": "orders/order-42",
  "occurredAt": "2026-11-15T03:00:00Z",
  "correlationId": "wf-order-42",
  "causationId": "cmd-capture-19",
  "payload": {
    "orderId": "order-42",
    "paymentId": "pay-19",
    "amount": 125000
  }
}
```

Common fields:

| Metadata | Purpose |
|---|---|
| `id` | Unique ID to identify the event and prevent duplicate processing |
| `type` | Event type |
| `schemaVersion` | Payload schema version |
| `source` | System emitting the event |
| `subject` | Related object or resource |
| `occurredAt` | Timestamp when the event occurred |
| `publishedAt` | Timestamp when the event was sent |
| `correlationId` | Links messages within the same business flow |
| `causationId` | Message or command that directly caused the event |
| `tenantId` | Tenant scope in multi-tenant systems |
| `traceId` | Links telemetry and distributed traces |

### 5.1. Event ID and deduplication

Producers can resend the same event after a timeout or retry. A stable event ID allows consumers to recognize duplicates and avoid applying the same change multiple times.

### 5.2. Correlation ID

A correlation ID links events, commands, and steps belonging to the same workflow or business transaction. For example, all messages relating to order `order-42` can carry the same `correlationId`.

### 5.3. Causation ID

A causation ID indicates which message directly caused the current event. It helps trace causal chains, such as command `CapturePayment` leading to event `PaymentCaptured`.

### 5.4. Timestamp

`occurredAt` and `publishedAt` have different meanings. An event can occur earlier and be published later. Do not use message-receipt timestamps as an absolute proxy for business ordering.

## 6. Declaring events in a workflow DSL

A DSL can express wait points and transitions using explicit syntax:

```text
workflow fulfillOrder(orderId: OrderId) {
    let order = loadOrder(orderId)
    requestPayment(order)

    wait for PaymentCaptured where event.orderId == orderId
        as payment

    reserveInventory(order, payment)
}
```

Here the workflow dispatches a command or calls a payment service, then pauses until it receives a `PaymentCaptured` event with a matching `orderId`. When the event arrives, the payload is bound to the `payment` variable for the next step.

### 6.1. Wait for event

`wait for` represents a wait point. The runtime needs to durably persist the waiting state so the instance can resume after a process or server restart.

### 6.2. Event filter

The `where` condition filters matching events. Filters can rely on payload, metadata, tenant, correlation ID, or workflow state.

### 6.3. Binding payload

`as payment` binds the payload or event object to a variable in workflow scope. The DSL needs to specify whether this variable holds the full envelope or just the business payload.

### 6.4. Multiple event types

A wait point can accept multiple event types:

```text
wait for PaymentCaptured or PaymentDeclined
    where event.orderId == orderId
```

The workflow needs to define separate handling branches for each event type and behavior when competing events arrive nearly simultaneously.

## 7. Event triggers and subscriptions

The workflow runtime needs to know which events can wake up a workflow instance. Subscriptions can be declared:

```text
on PaymentCaptured as payment
    where payment.orderId == context.orderId
    resume fulfillOrder
```

A subscription typically includes:

- Event type or topic being listened to.
- Event filtering predicate.
- Instance or correlation scope.
- Authorization rules.
- Target handler or transition.
- Acknowledgement and retry policies.

### 7.1. Event type subscription

A type-based subscription receives all events of a type and filters further by payload. This is common when brokers route by topic or event type.

### 7.2. Content-based routing

Events can be routed by content, such as `region == "EU"` or `amount > threshold`. Routing predicates need appropriate typing and execution cost; arbitrary expressions with side effects should not be allowed in broker filters.

### 7.3. Subscription scope

Subscriptions can exist at the workflow definition, workflow instance, tenant, or system level. Instance-level subscriptions need to be registered and unregistered with the instance lifecycle to prevent leaks and misrouting.

### 7.4. Correlation

When multiple workflow instances are waiting for `PaymentCaptured`, the event must be matched to the right instance. Typically `correlationId`, `orderId`, or an authenticated business key is used. Do not simply pick the first instance waiting on the same event type.

## 8. Correlation and causation

In an event-driven system, one event type can be produced by many flows. Correlation groups messages belonging to the same process; causation identifies the preceding message that caused the current message.

Example:

```text
OrderSubmitted
    correlationId = wf-42
        |
        v
CapturePayment command
    causationId = evt-order-submitted
        |
        v
PaymentCaptured
    correlationId = wf-42
    causationId = cmd-capture-payment
        |
        v
ReserveInventory command
    correlationId = wf-42
```

### 8.1. Business key and workflow ID

A business key like `orderId` links messages to a business entity. A workflow ID identifies a specific execution. The two are not always identical: a single order may have multiple workflow instances across processing runs or compensations.

### 8.2. Do not trust external correlation

Client-supplied correlation IDs can be spoofed or collide. The runtime must verify tenant, permissions, and the relationship between the event and the workflow instance before resuming.

### 8.3. Distributed tracing

`traceId` links logs, spans, and telemetry across services. It serves technical observability; `correlationId` serves business linking. Both can be propagated, but they should not be used interchangeably.

## 9. Event ordering

Events can arrive out of order, especially with multiple producers, partitions, or retries.

For example, a workflow receives:

```text
1. ShipmentDelivered
2. ShipmentDispatched
```

If `ShipmentDelivered` arrives before `ShipmentDispatched`, the runtime needs to know whether to buffer the event, process it immediately, reject it, or request a state resync.

### 9.1. Ordering by partition

Message brokers usually guarantee ordering only within a partition or a specific key. If ordering per `orderId` is needed, producers can use `orderId` as the partition key.

### 9.2. Sequence number

Events can carry a sequence number per aggregate or workflow instance. Consumers check sequence numbers to detect missing, duplicate, or out-of-order events.

### 9.3. Event time and processing time

Event time is when the event occurred; processing time is when the runtime processes it. The gap between them can be large due to network, broker, or consumer disruptions.

### 9.4. Late events

Late-arriving events may no longer fit the current state. Workflows need to define whether late events are ignored, stored for auditing, trigger compensation, or sent to manual review.

### 9.5. Do not assume global ordering

In distributed systems, a global total order across all events generally does not exist or is prohibitively expensive. Required ordering should be scoped per aggregate, workflow instance, or partition.

## 10. Delivery semantics: at-most-once, at-least-once, and exactly-once

Event delivery can face dropped messages, redeliveries, or consumers finishing work before acknowledging.

| Semantics | Characteristics | Consequence |
|---|---|---|
| At-most-once | Message delivered at most once | Messages can be lost |
| At-least-once | Message delivered one or more times | Consumers must tolerate duplicates |
| Exactly-once | Each logical effect counted once within a defined guarantee scope | Requires transactions/protocols and clear boundaries |

### 10.1. At-most-once

Suitable for ignorable signals or telemetry data that do not require reprocessing. Unsuitable if losing an event leaves a workflow stuck or drops a transaction.

### 10.2. At-least-once

This is common because producers or brokers retry until acknowledged. Consumers need idempotency or deduplication.

### 10.3. Exactly-once is not an absolute promise

Exactly-once typically applies only within a specific transaction or system boundary. When events cross multiple services and databases, guaranteeing a single effect requires component coordination. Practical designs typically use at-least-once combined with idempotent processing.

## 11. Idempotency and duplicate prevention

An idempotent handler can be invoked multiple times with the same event without multiplying the business outcome.

Example:

```text
on PaymentCaptured as event {
    if not processed(event.id) {
        markOrderPaid(event.orderId)
        recordProcessed(event.id)
    }
}
```

This illustrative code must be executed atomically: recording the event as processed and updating business state must occur within the same transaction or an equivalent mechanism.

### 11.1. Deduplication key

Event ID is a common deduplication key. For events regenerated by producers, a stable business operation ID may be needed to recognize the same operation even if message IDs differ.

### 11.2. Inbox pattern

Consumers can store received event IDs in an inbox table within the same transaction as the state update. If the event ID already exists, the consumer skips business processing and acknowledges the message.

### 11.3. Idempotent operations

Besides deduplication, business APIs can accept an idempotency key. For example, a shipment creation request carrying the same operation ID will not create two shipments if the client retries.

### 11.4. Do not deduplicate too broadly

Two events with the same payload but different event IDs can represent two genuinely distinct occurrences. Do not use a payload hash as the deduplication key unless the domain guarantees identical payloads always mean the same event.

## 12. Retry, timeout, and dead-letter

Event handlers can fail due to network errors, temporary database unavailability, or invalid payloads.

### 12.1. Retrying transient errors

For transient errors, the runtime can retry after a delay. Exponential backoff and jitter prevent many consumers from retrying in lockstep.

Example policy:

```text
retry {
    maxAttempts = 5
    initialDelay = 1s
    multiplier = 2
    maxDelay = 1m
    jitter = true
}
```

### 12.2. Error classification

Not every error should be retried:

- Transient: timeouts, network resets, service unavailable.
- Permanent: invalid schema, missing required fields, unsupported event type.
- Business rejection: current state does not allow the operation.
- Unknown: needs logging and possibly routing to dead-letter or manual review.

### 12.3. Timeout while waiting for an event

A workflow can wait for an event up to a time limit:

```text
wait for PaymentCaptured
    timeout 15m
    on timeout -> cancelPayment
```

On timeout, the runtime needs to cancel or invalidate the old subscription so a late event does not trigger an unintended transition.

### 12.4. Dead-letter queue

Events that cannot be processed after allowed retries can be moved to a dead-letter queue (DLQ). A DLQ supports investigation, data fixes, or controlled replay.

### 12.5. Replay

Replaying events can restore processing after an incident, but you must know whether handlers are idempotent and whether current workflow states are still applicable. Replay should not automatically re-trigger external side effects without an explicit policy.

## 13. Transactional outbox and inbox

A common bug is updating the database successfully while event publishing fails, or publishing the event while the database transaction rolls back.

### 13.1. Transactional outbox

The outbox records business changes and events to publish in the same database transaction. A dispatcher reads the outbox and sends events to the broker. If the dispatcher resends, consumers handle it idempotently.

```text
Application transaction
    |
    +--> Update business data
    |
    +--> Insert outbox event
             |
             v
         Commit
             |
             v
       Outbox dispatcher
             |
             v
          Message broker
```

### 13.2. Inbox

The inbox stores processed message IDs to prevent duplicates. Saving the inbox marker and updating domain state should occur in the same transaction.

### 13.3. Outbox does not automatically create exactly-once

The dispatcher can still send the same event multiple times if it crashes after the broker accepts the message but before marking the outbox entry as sent. Thus consumers still need deduplication.

### 13.4. Workflow runtime persistence

The runtime can store workflow state, subscriptions, and event receipts in the same transaction to avoid acknowledging an event before the workflow is updated.

## 14. Event-driven workflows and state machines

Workflows typically have states and transitions triggered by events.

State machine example:

```text
Draft
  | OrderSubmitted
  v
AwaitingPayment
  | PaymentCaptured
  v
PreparingShipment
  | ShipmentDispatched
  v
InTransit
  | ShipmentDelivered
  v
Completed
```

Events invalid for the current state need a policy: ignore, buffer, raise an error, or trigger compensation.

### 14.1. Guard conditions

Transitions can have conditions:

```text
on PaymentCaptured
    when event.amount == context.expectedAmount
    -> PreparingShipment
```

Guards should be pure and deterministic. If a guard needs to query an external service, model it as a separate workflow step so results do not change across evaluations.

### 14.2. Can an event trigger multiple transitions?

An event might match multiple handlers. The DSL needs to define whether to fan out or select only one transition. If there are multiple handlers, their ordering and atomicity of updates must be specified.

### 14.3. Events incompatible with state

For example, `ShipmentDelivered` arrives while the workflow is still in `AwaitingPayment`. This could be a wrong event, an out-of-order event, or an out-of-sync workflow state. Diagnostics/audits and handling rules are needed rather than silently transitioning states.

## 15. Event choreography and orchestration

There are two common ways to coordinate multiple services.

### 15.1. Choreography

Each service emits and consumes events according to contracts. There is no central coordinator controlling the entire flow.

```text
Order Service
    | OrderSubmitted
    v
Payment Service
    | PaymentCaptured
    v
Inventory Service
    | InventoryReserved
    v
Shipping Service
```

The advantage is low direct coupling between services. The drawback is that the overall flow can be hard to observe when there are many events and branches.

### 15.2. Orchestration

A workflow engine coordinates steps, dispatches commands, waits for events, and decides the next step.

```text
             Workflow Engine
             /      |      \\
            v       v       v
        Payment  Inventory Shipping
```

Orchestration makes process state, timeouts, and compensation clearly visible, though the engine becomes a critical component that must be operated reliably.

### 15.3. Combining both models

A workflow can orchestrate high-level steps while individual services use event choreography internally. The DSL needs to define responsibility boundaries and event contracts across services.

## 16. Event sourcing and workflow events

Event sourcing stores a sequence of events as the primary data source to reconstruct state. Workflow events are events that trigger or update a process. The two concepts are related but not synonymous.

### 16.1. Event sourcing

For example, an order aggregate has an event log:

```text
OrderCreated
ItemAdded
PaymentCaptured
ShipmentDispatched
```

Current state is built by applying events sequentially.

### 16.2. Workflow events

A workflow can receive `PaymentCaptured` from an aggregate while storing only its own process progress state. It does not necessarily store the full business event log.

### 16.3. Replay and side effects

When replaying events to rebuild state, do not re-send emails, re-run payments, or call external services. Pure state reducers can be separated from side-effect handlers, or a dedicated replay mode can be used.

### 16.4. Snapshot

Long event streams can use snapshots to reduce recovery time. Snapshots must be versioned and reconstructible from the event log if needed.

## 17. Event schema and versioning

Events are often consumed by multiple services with independent deployment lifecycles. Schemas therefore need versioning and compatibility management.

### 17.1. Additive changes

Adding optional fields is usually more compatible than changing types or removing fields. Old consumers can ignore new fields if the format and contract permit.

### 17.2. Breaking changes

Renaming fields, changing types, altering semantics, or changing requiredness can break old consumers. New event types/versions can be emitted, or a schema registry and migration adapters can be used.

### 17.3. Upcasting

Consumers can transform old event versions into a new internal model before processing. Upcasters need to define defaults or ways to derive new fields without fabricating data.

### 17.4. Consumer-driven compatibility

Producers need to know which versions consumers support. Contract tests or schema compatibility checks help catch consumer-breaking changes before publishing.

### 17.5. Event type naming

Event types should carry a namespace or domain prefix to prevent name collisions across bounded contexts, such as `sales.OrderSubmitted` and `billing.InvoiceIssued`.

## 18. Event routing and filtering

Event routing determines which handler, workflow, or queue receives an event.

### 18.1. Routing by type

Routing by event type is the most basic approach. For example, topic `payments.captured` holds only payment capture events.

### 18.2. Routing by payload

Events can be filtered by tenant, region, amount, or resource ID. Predicates should be restricted and indexable to avoid scanning every message.

### 18.3. Fan-out

One event can be sent to multiple independent consumers: fulfillment workflow, analytics, and notifications. Each consumer needs its own subscription and should not depend on another consumer's processing order.

### 18.4. Competing consumers

Multiple workers consume from one queue to share load. Each message is usually delivered to one worker at a time, though it can be redelivered after failure. Idempotency is still required.

### 18.5. Tenant routing

In multi-tenant systems, events must carry tenant context and be filtered/authorized properly. Payloads must not be allowed to arbitrarily specify target tenants without permission checks.

## 19. Event time, timers, and deadlines

Workflows often wait for an event to arrive before a deadline. Timers can be modeled as system events.

Example:

```text
wait for CustomerConfirmed
    timeout 48h
    on timeout -> ExpireReservation
```

### 19.1. Durable timers

For long-running workflows, timers must be stored durably so they are not lost when the runtime restarts. When due, the scheduler emits a timer event or marks the subscription expired.

### 19.2. Race between event and timeout

An event can arrive right as a timer expires. The runtime needs a deterministic rule: whether the event is evaluated against the deadline using event time, runtime receipt time, or commit order. The rule must be consistent.

### 19.3. Canceling timers

When a valid event arrives and the workflow resumes, the corresponding timer must be canceled or marked inactive. If the timer fires afterward anyway, the handler must recognize the subscription has ended.

### 19.4. Business calendar

Some deadlines are calculated by business days or business timezones. A DSL can support calendars/timezones rather than simple duration addition. Distinguish a 24-hour duration from a calendar day.

## 20. Compensation and error events

A long-running workflow may have executed several actions before receiving an error event. In that case, compensation may be required to bring the system to a proper business state.

Example:

```text
ReserveInventory
    | InventoryReserved
    v
CapturePayment
    | PaymentDeclined
    v
ReleaseInventory
    | InventoryReleased
    v
CancelOrder
```

### 20.1. Compensation is not database rollback

Transaction rollback only reverses changes within a single database transaction. Compensation is a new business action—such as refunding money or releasing inventory—that can itself fail and require retries.

### 20.2. Error events

Events like `PaymentServiceUnavailable` or `InventoryReservationFailed` can be emitted. Workflows classify errors to retry, compensate, or request operator intervention.

### 20.3. Escalation

If an event does not arrive or retries exceed thresholds, the workflow can emit `ManualReviewRequired` or create an operator task.

### 20.4. Error auditing

Record the error type, failing step, attempt count, related event ID, and compensation action. Do not log sensitive data or full payloads unnecessarily.

## 21. Event security

Events can contain personal information, financial data, or business directives. The system needs to authenticate producers, authorize consumers, and protect payloads.

### 21.1. Authentication and producer identity

The runtime needs to know who emitted the event. Mutual TLS, message signatures, broker ACLs, or service-to-service tokens can be used. Checking only the `source` field in the payload is insufficient because that field can be forged.

### 21.2. Authorization per event and workflow

Not every producer can emit every event. For example, only the payment service may emit `PaymentCaptured`; end users may submit `CustomerConfirmed` for orders they own.

### 21.3. Payload minimization

Send only data needed by consumers. If an event only needs `customerId`, do not attach the entire customer profile.

### 21.4. Encryption

Protect data in transit and at rest in brokers or event stores. Secrets and credentials should be referenced via a secret manager rather than embedded in events.

### 21.5. Replay protection

Attackers may replay captured valid events. Event IDs, timestamps/nonces, signatures, and deduplication windows help mitigate replays. Consumers still need to verify state transitions and authorization.

### 21.6. Tenant isolation

Correlation IDs and business keys must be verified within tenant scope. Never resume another tenant's workflow just because an event supplies a matching or guessed ID.

## 22. Observing and operating event workflows

Event-driven workflows are hard to trace by viewing single-service logs alone. Telemetry linking events, workflow instances, and handlers is needed.

Useful metrics:

- Events received, processed, retried, and dead-lettered.
- Time from `occurredAt` to processing time.
- Latency from event arrival to workflow resumption.
- Workflows waiting by event type.
- Expired subscriptions or overdue timers.
- Handler failure and duplicate rates.
- Events rejected due to schema or authorization.

### 22.1. Correlated logs

Logs should carry `eventId`, `correlationId`, `workflowId`, `stepId`, and `traceId` to trace a flow across multiple services.

### 22.2. Event trace

A timeline can be displayed:

```text
10:00:00 OrderSubmitted
10:00:01 CapturePayment requested
10:00:04 PaymentCaptured received
10:00:04 Workflow resumed
10:00:06 InventoryReserved received
10:00:07 Shipment created
```

Timelines help spot late events, prolonged retries, or workflows stuck in waiting states.

### 22.3. PII and log redaction

Do not log full payloads by default. Metadata, event types, and IDs can be logged; sensitive fields must be redacted or omitted.

## 23. Testing event-driven workflows

Testing must cover normal flows as well as non-ideal delivery scenarios.

Important cases:

1. A valid event resumes the right workflow instance.
2. An event with non-matching correlation does not mutate other instances.
3. Invalid-schema events are rejected with clear diagnostics.
4. Duplicate events do not create duplicate side effects.
5. Out-of-order events are handled per policy.
6. Events arriving after timeout do not trigger expired transitions.
7. Transient errors retry according to configured backoff.
8. Permanent errors do not retry indefinitely.
9. The DLQ preserves messages and metadata needed for investigation.
10. Workflow persistence recovers properly after restarts.
11. Outbox/inbox prevent unintended drops or duplicate processing.
12. Old schema versions are upcast or handled compatibly.
13. Authorization blocks invalid producers/consumers.
14. Tenant isolation cannot be bypassed via correlation IDs.
15. Compensation is triggered when a later step fails.
16. Replay does not repeat unintended side effects.
17. Timer/event races produce deterministic outcomes.
18. Traces and audits connect the entire flow.

### 23.1. Contract tests

Producers and consumers must agree on event schemas. Contract tests verify producers emit valid structures and consumers can read supported versions.

### 23.2. Integration tests with brokers

Test acknowledgement, retry, redelivery, partition ordering, and dead-lettering against a broker or compatible test harness.

### 23.3. Deterministic workflow tests

Use fake clocks, event fixtures, and mock schedulers to test timers without waiting in real time. Event inputs and expected transitions should be fixed so tests are repeatable.

### 23.4. Chaos/failure tests

Simulate broker unavailability, post-commit consumer crashes, duplicate deliveries, event delays, and network partitions to verify workflows recover properly.

## 24. Comprehensive example: order processing workflow

Suppose a DSL describes a process:

```text
event OrderSubmitted {
    orderId: OrderId
    customerId: CustomerId
    occurredAt: Instant
}

event PaymentCaptured {
    orderId: OrderId
    paymentId: PaymentId
    amount: Money
}

event PaymentDeclined {
    orderId: OrderId
    reason: String
}

event InventoryReserved {
    orderId: OrderId
    reservationId: ReservationId
}

event ShipmentDispatched {
    orderId: OrderId
    trackingCode: String
}

workflow fulfillOrder(orderId: OrderId) {
    let order = loadOrder(orderId)
    requestPayment(order)

    wait for PaymentCaptured
        where event.orderId == orderId
        timeout 15m
        as payment

    reserveInventory(order)

    wait for InventoryReserved
        where event.orderId == orderId
        timeout 30m
        as reservation

    createShipment(order, reservation)

    wait for ShipmentDispatched
        where event.orderId == orderId
        as shipment

    markOrderShipped(order, shipment.trackingCode)
}
```

### 24.1. Success flow

1. `OrderSubmitted` creates or triggers the workflow instance.
2. The workflow calls `requestPayment` and persists a wait state for `PaymentCaptured`.
3. The payment service emits `PaymentCaptured` with the matching `orderId`.
4. The runtime authenticates the event, checks correlation, deduplicates, and resumes the workflow.
5. The workflow requests inventory reservation, waits for `InventoryReserved`, and then creates a shipment.
6. `ShipmentDispatched` arrives and the workflow updates the order as shipped.

### 24.2. Payment failure flow

If `PaymentDeclined` is received, the workflow can transition to `PaymentRejected`, notify the customer, and finish. It should not wait for `PaymentCaptured` indefinitely.

### 24.3. Timeout

If `PaymentCaptured` does not arrive within 15 minutes, a timer event triggers `cancelPayment` or moves the order to a review state. The payment wait subscription must be invalidated so a late event does not execute the next step.

### 24.4. Duplicate delivery

If the broker redelivers `PaymentCaptured`, the event ID and inbox record let the runtime recognize the message was already handled. `reserveInventory` is not executed a second time just because the event was resent.

### 24.5. Trace

All events and commands should carry the workflow instance's `correlationId` and appropriate `causationId` so operators can reconstruct the timeline.

## 25. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating commands and events identically | Unclear whether a request or an occurred fact | Separate commands, events, and queries |
| Event payload lacks identity/correlation | Cannot tell which workflow instance to resume | Use event IDs and correlation/business keys |
| Assuming events arrive strictly once | Side effects repeat on broker redelivery | Idempotency and inbox/dedup |
| Assuming global ordering | Workflows transition into wrong states on out-of-order events | Sequences/versions and clear ordering scopes |
| Waiting for events without timeouts | Instances can hang indefinitely | Durable timers and timeout policies |
| Not canceling subscriptions after timeout | Late events trigger stale transitions | Manage subscription lifecycles |
| Publishing after database commit without outbox | Database commits but events are lost | Transactional outbox |
| Retrying all errors | Permanent errors create infinite load and duplicates | Classify transient/permanent/business errors |
| Trusting source/correlation in payloads | Producers or workflows can be spoofed | Authentication, authorization, and tenant checks |
| Breaking consumers with schema changes | Independently deployed services fail | Versioning and contract tests |
| Re-running side effects during replay | Double charging, emailing, or ordering | Separate state replay from side-effect handling |
| Not observing workflow timelines | Hard to locate stalls or dropped events | Correlated logs, metrics, and traces |

## 26. Principles for designing workflow events

When building an event model and workflow runtime, the following principles apply:

1. **Name events after facts that occurred.** Distinguish events from commands and queries.
2. **Define typed schemas.** Payloads, required fields, and versions must be clear.
3. **Use event envelopes.** Include ID, type, source, timestamp, correlation, and causation where needed.
4. **Correlate to the exact instance.** Never resume workflows based solely on event type.
5. **Specify ordering scope.** Per aggregate, workflow, or partition; never assume global order.
6. **Choose realistic delivery semantics.** Typically at-least-once with idempotent consumers.
7. **Design deduplication.** Event IDs or operation IDs must be stable.
8. **Enforce finite retries and timeouts.** Classify errors, use backoff, and use DLQs.
9. **Use outbox/inbox when consistency is needed.** Bind publishing/consuming with data transactions.
10. **Manage subscription lifecycles.** Clear registration, resumption, timeout, cancellation, and cleanup.
11. **Version event contracts.** Check compatibility between producers and consumers.
12. **Secure events.** Authenticate producers, authorize consumers, minimize payloads, and isolate tenants.
13. **Separate replay from side effects.** Do not repeat external actions when reconstructing state.
14. **Observe the entire flow.** Use correlation, traces, metrics, and audits.
15. **Test distributed failures.** Duplicates, delays, out-of-order delivery, crashes, retries, and restarts must have tests.

## 27. Conclusion

A workflow event is a signal indicating something has happened that can start, resume, or transition a workflow. Events differ from commands and states: commands request actions, states describe current conditions, while events record facts that occurred. In a DSL, typed event types and payloads enable the compiler to verify contracts across producers, consumers, and workflows.

A reliable event-driven workflow needs correlation to locate the right instance, ordering policies to handle out-of-order messages, idempotency to withstand duplicates, retries/timeouts for recovery, and outbox/inbox for transaction coordination. Schema versioning, authorization, tenant isolation, and telemetry keep the system secure and operable.

When a DSL clearly describes events, subscriptions, guards, timeouts, and error behavior, the runtime can orchestrate long-running processes without holding continuous synchronous calls. That enables connecting independent services, reacting to business changes, and tracking overall progress in a controlled manner.
