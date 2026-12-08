# Coordinating Multi-Step Workflows or Multiple Data Stores Without a Shared Transaction

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning to organize software using layered architecture**, in the **Transactions and Consistency** chapter. A use case may need to coordinate multiple data-write steps, multiple services, or multiple independent databases. When no single shared transaction spans all components, the system needs an organization allowing the workflow to continue, retry, compensate, or be handled manually when a step fails.

This problem frequently surfaces in order fulfillment workflows: reserving inventory, confirming payment, creating a shipment request, and confirming the order. Each service may own its own database and its own transaction. You cannot assume a rollback in the order service will automatically undo a payment charge or stock reservation in another system.

## 1. Limitations of a Local Transaction

A local database transaction typically ensures operations within one boundary commit or roll back as a single unit. With Spring, a `@Transactional` method can group multiple operations sharing the same transaction manager and configured participating resource.

For example, saving an order and its lines in the same database can sit in one transaction:

~~~java
@Transactional
public OrderId createOrder(CreateOrderCommand command) {
    Order order = Order.place(command.customerId(), command.lines());
    orderRepository.save(order);
    orderLineRepository.saveAll(order.lines());
    return order.id();
}
~~~

If one write fails and the exception triggers transaction rollback per configuration, changes within that transaction are undone together. However, this transaction does not automatically include:

- An HTTP request to a payment service.
- A stock reservation command sent to an inventory service.
- A message already delivered by a broker to consumers.
- A record written to an independent database managed by another service.

Each system may commit its own work before the caller receives a response. If calling the payment service succeeds and saving the order then fails, rolling back the order database cannot automatically erase the collected payment. Likewise, a sent message does not disappear if the producer's local transaction subsequently rolls back.

Some platforms support distributed transactions or two-phase commit (2PC), but they require resource managers and participants supporting the protocol, increasing coupling and operational cost. They can also hold resources while waiting on a coordinator. Across diverse HTTP services, message brokers, or databases lacking shared XA support, a global transaction is usually impractical. Designs should assume each participant commits its own local transaction and coordinates outcomes through an application-level protocol.

## 2. Modeling Workflows as a Stateful Sequence of Steps

Instead of treating an entire workflow as one long transaction, model it as clearly bounded business steps:

1. Create the order in a pending state.
2. Ask inventory to reserve the required product quantities.
3. Ask the payment gateway to authorize or capture funds.
4. Create a shipment request.
5. Transition the order to confirmed status.

Each participant applies its own data changes in a local transaction. An orchestrator or events link the steps together. The workflow maintains state so the system knows which steps completed, which are pending, and which need retrying or compensation.

Example order statuses might include:

| Status | Meaning |
|---|---|
| `PENDING` | Request received, coordinating steps |
| `INVENTORY_RESERVED` | Inventory reserved stock |
| `PAYMENT_AUTHORIZED` | Payment confirmed or authorized |
| `CONFIRMED` | Mandatory steps finished; order confirmed |
| `COMPENSATING` | Executing compensating actions |
| `CANCELLED` | Workflow ended by canceling the order |
| `REQUIRES_ATTENTION` | Cannot recover automatically; needs manual handling |

Not every system needs all these statuses. Pick enough states to represent real decisions and recovery actions. Avoid using just a boolean flag because it does not indicate which step the workflow stopped at.

## 3. Sagas: Coordinating Local Transactions

A **Saga** is a sequence of local transactions where each transaction updates data owned by one participant and can trigger the next step. If a step cannot complete, the workflow can run **compensating actions** for prior steps, or proceed along a defined recovery path.

Order placement example:

| Step | Local Transaction | Possible Compensating Action |
|---|---|---|
| 1. Create pending order | Save `PENDING` order | Cancel or mark order failed |
| 2. Reserve stock | Record reservation in inventory | Release reservation |
| 3. Payment | Create authorization or charge | Void authorization or issue refund |
| 4. Create shipment | Create shipment request | Cancel shipment request if carrier still permits |
| 5. Confirm order | Transition order to `CONFIRMED` | If unable to confirm, start compensation workflow |

A happy path can be illustrated as:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    participant S as Shipping Service

    O->>O: Save PENDING order
    O->>I: Reserve inventory
    I-->>O: Reservation confirmed
    O->>P: Authorize payment
    P-->>O: Payment authorized
    O->>S: Create shipment
    S-->>O: Shipment created
    O->>O: Transition order to CONFIRMED
~~~

If payment is declined after inventory reserved stock, the workflow can release the reservation and transition the order to `CANCELLED`. If shipment creation fails after funds were captured, voiding authorization or issuing a refund is needed depending on actual payment state.

### Compensation Is Not Rollback

Database rollback reverts uncommitted transaction changes back to pre-transaction state. Compensation is a new business action executed in a separate transaction after a prior step has committed. Consequently, compensation does not guarantee restoring everything identically as if nothing had happened.

For example:

- If a card was only authorized, the authorization can be voided.
- If funds were captured/charged, a refund is required; refunded money may take time to appear.
- If the warehouse has already shipped items, you cannot simply delete the reservation; a returns or delivery-handling workflow is needed.
- If the carrier already picked up the parcel, canceling shipment may require a separate request and could be declined.

Every compensating action must reflect real business capabilities. Some steps cannot be fully compensated; in those cases, the system needs forward recovery, exception workflows, or operator intervention. Do not design compensation merely by re-invoking a method with old data without checking the participant's current state.

## 4. Two Ways to Coordinate Sagas

### Orchestration: Central Coordinator

In orchestration, a saga orchestrator or process manager persists workflow state, decides the next step, and sends commands to participants. Participants execute local work and return results or emit events. The orchestrator updates state and decides whether to continue, retry, or compensate.

~~~mermaid
flowchart TD
    U[Place order request] --> O[Saga orchestrator]
    O -->|Reserve command| I[Inventory service]
    I -->|Reserved / Rejected| O
    O -->|Authorize command| P[Payment service]
    P -->|Authorized / Declined| O
    O -->|Create shipment| S[Shipping service]
    S -->|Created / Failed| O
    O -->|Complete or compensate| R[Update order state]
~~~

The advantage is a centralized flow where state is easy to inspect and the next step is clear. Conversely, the orchestrator can become overly complex if it absorbs too much logic from other domains. It should coordinate progress while participants retain ownership of their own rules and data.

An orchestrator can be an in-process application service, a workflow engine, or a process manager persisting state durably. For workflows spanning minutes or days, state must be persisted so workers can resume after application restarts.

### Choreography: Participants React to Events

In choreography, there is no central coordinator issuing commands for every step. Participants emit events upon finishing work; other participants subscribe to events and decide their next action independently.

~~~mermaid
flowchart LR
    O[Order service] -->|OrderPlaced| B[(Message broker)]
    B --> I[Inventory service]
    I -->|InventoryReserved| B
    B --> P[Payment service]
    P -->|PaymentAuthorized| B
    B --> S[Shipping service]
    S -->|ShipmentCreated| B
    B --> O
~~~

Choreography reduces dependence on a coordinator and works well when service reactions are simple and events form a natural contract between bounded contexts. However, as conditional branches, timeouts, and compensations multiply, the overall flow becomes harder to follow because logic is scattered across consumers. At that point, a process manager or orchestration usually expresses state more clearly.

| Criterion | Orchestration | Choreography |
|---|---|---|
| Who decides the next step? | Orchestrator | Event-receiving participant |
| Workflow state | Usually centralized in process manager | Distributed across participant states and events |
| Tracing the flow | Easy to observe sequence in one place | Requires tracing events across consumers |
| Coupling | Participants know coordinator command/contracts | Participants know event contracts they subscribe to |
| Best suited when | Many steps, branches, timeouts, and compensations | Simple, independent, event-driven reactions |

Neither approach is universally superior. Choose based on workflow complexity, observability needs, service independence, and team operational maturity.

## 5. Ensuring Data Writes and Message Publishing Do Not Diverge

A common mistake is updating the database and publishing a message as two separate operations:

~~~java
@Transactional
public void place(Order order) {
    orderRepository.save(order);
    messageBroker.publish(new OrderPlaced(order.id()));
}
~~~

The transaction annotation only manages resources registered with the configured transaction manager. If the database commits successfully but publishing fails, the system has an order with no event. If the message is published but the database rolls back, consumers may process a nonexistent order.

### Transactional Outbox

The **Outbox pattern** bridges this gap by writing business state and a message record in the same database transaction. A separate relay reads the outbox and sends messages to the broker after the transaction commits.

~~~java
@Transactional
public void place(Order order) {
    orderRepository.save(order);
    outboxRepository.append(
            OutboxMessage.of("OrderPlaced", order.id().value()));
}
~~~

Within the same transaction, both the order and the outbox record commit or roll back together. A relay may publish a message multiple times if it sends successfully but crashes before marking the record sent. Therefore, outbox typically ensures at-least-once delivery, not automatic exactly-once processing on the consumer side.

Consumers must handle duplicate messages safely. One technique uses an **inbox** or table storing processed message IDs, recording the marker and updating business data in the same local transaction:

~~~java
@Transactional
public void on(OrderPlaced event) {
    if (inboxRepository.exists(event.messageId())) {
        return;
    }

    inventory.reserve(event.orderId(), event.lines());
    inboxRepository.markProcessed(event.messageId());
}
~~~

The example assumes `inventory.reserve` modifies data within the same transaction used by the inbox. If it calls a remote system, those two operations cross another boundary; use an outbox/command or an idempotency mechanism at the target system. Never mark a message processed before business side effects commit.

The outbox relay needs a claiming or leasing mechanism so multiple workers do not unintentionally publish the same record concurrently, handles bounded retries, and tracks stuck messages. Whether using CDC (change data capture) or polling is an implementation choice; what is essential is writing the outbox record atomically alongside business data.

## 6. Idempotency, Retries, and Indeterminate Outcomes

In distributed systems, a timeout does not necessarily mean a participant did nothing. For instance, the Payment Service may have collected funds and committed, while the response was lost in transit. If the caller treats timeout as definitive failure and sends a new charge request, the customer could be billed twice.

### Idempotency Key

A command can carry a stable idempotency key, such as `paymentAttemptId` or `reservationId`. The participant stores the key alongside its outcome. Upon receiving the same request again, the participant returns the recorded result instead of executing the effect a second time.

~~~java
public PaymentResult authorize(
        PaymentAttemptId attemptId,
        OrderId orderId,
        Money amount) {
    return paymentAttemptRepository.findResult(attemptId)
            .orElseGet(() -> authorizeAndStore(attemptId, orderId, amount));
}
~~~

This snippet only illustrates the idea; checking the key, executing the effect, and saving the outcome must be synchronized via transactions/unique constraints or equivalent mechanisms so two concurrent requests never both execute the charge. With external providers, pass the idempotency key to the provider if supported and keep the key stable across all retries.

### Policy-Driven Retries

Retries help with transient errors like timeouts, network glitches, or HTTP 5xx responses. They are not suited for every error:

- Validation errors or invalid business data generally do not resolve on retry.
- Payment declines are business outcomes, not connectivity errors.
- Timeouts after sending a command can leave indeterminate outcomes; query status by idempotency key before deciding to resend.

Retry policies should specify maximum attempts, increasing wait intervals (exponential backoff), jitter, overall timeouts, and rate limits. Once retries are exhausted, the workflow must transition to waiting, compensation, or manual intervention; never retry infinitely.

### Distinguishing Outcomes

| Outcome | Meaning | Next Action |
|---|---|---|
| Success | Participant completed the step | Record and proceed |
| Business rejection | Participant understood the request but declined it | Branch workflow or compensate |
| Transient failure confirmed uncommitted | Safe to retry per policy | Bounded retry |
| Timeout / indeterminate outcome | Unknown whether participant committed | Query status or retry with the same idempotency key |
| Unrecoverable automatic error | Requires alternative decision or operator | Transition to exception state |

## 7. Eventual Consistency and User Experience

When steps commit at different times, systems typically accept **eventual consistency**: for a period, services may observe out-of-sync states; if messages succeed and no persistent errors occur, state converges toward the desired outcome.

For example, right after a user places an order, Order Service may return `PENDING`. Then inventory reserves stock, payment is confirmed, and shipment is created; only then does the order transition to `CONFIRMED`. Users should be clearly informed that the order is processing rather than showing it as completed immediately upon record creation.

Read screens can fetch from read models or projections updated via events. Since projections can lag behind the source of truth, APIs should expose status or update timestamps so clients know data is awaiting synchronization. For actions requiring immediate confirmation, the system must define precisely which steps must complete before returning success.

Not every rule tolerates eventual consistency. For instance, balances not exceeding credit limits or stock not being over-allocated may require atomic enforcement directly within the service owning that data, such as conditional updates, optimistic locking, or database constraints. Sagas do not replace local invariants within each participant.

## 8. Recovery, Compensation, and Workflow Operations

A long-running workflow must persist enough state to resume after process or server restarts. Saga state typically needs:

- Saga ID and correlation ID linking to the original request.
- Current state and completed steps.
- IDs of sent commands/messages and participant responses.
- Idempotency keys for repeatable side effects.
- Start timestamp, deadline, retry counts, and error history.
- Data needed to run compensation or forward recovery.

Do not keep saga state solely in the memory of one instance. If a process restarts, the system must recover in-flight work from durable storage.

When a step fails, determine the strategy:

1. **Retry:** use when errors are likely transient and operations are safe to repeat.
2. **Forward recovery:** continue via an alternative action or new request to reach the goal.
3. **Compensation:** execute opposite business actions for already-committed steps.
4. **Manual intervention:** route to an exception queue or operations console when automated resolution is impossible.

Metrics and logs should answer: which sagas have been waiting too long; which participant fails most often; which outbox messages remain unpublished; which messages retry repeatedly; which compensations fail; and which workflows need operator attention. Propagate correlation IDs and saga IDs across logs, traces, and events to follow a request across services. Never log sensitive data or full payment details.

## 9. Testing Multi-Step Workflows

Testing must not focus solely on the happy path. Verify failure points between commits:

1. Stock reserved successfully, payment declined: reservation is released and order is canceled.
2. Payment succeeds but response times out: retrying with the same idempotency key does not charge twice.
3. Shipment creation fails after payment: workflow performs void/refund appropriate to payment status.
4. Consumer receives the same event multiple times: business effect applies only once per idempotency key.
5. Relay publishes message then stops before marking outbox: message may be resent, yet consumers handle it safely.
6. Compensation fails: saga transitions to intervention-needed state and retains sufficient data for operations.
7. Worker restarts mid-workflow: persisted state allows resuming at the right step.

Combine:

- Unit tests for state machines or orchestration logic.
- Integration tests for local transactions, outbox/inbox, and unique constraints.
- Contract tests for commands/events between participants.
- End-to-end tests for critical flows.
- Fault injection or simulation of timeouts, duplicates, delayed messages, and broker failures to verify resilience.

Mocking a participant tests orchestrator decisions, yet does not prove brokers, databases, and adapters behave correctly under real faults.

## 10. When to Choose Which Mechanism?

| Scenario | Mechanism to Consider |
|---|---|
| Multiple changes in the same database and transaction manager | Local transaction |
| Data writes and event emission must stay consistent | Transactional outbox |
| Consumers may receive duplicate messages | Idempotent handlers and inbox/deduplication |
| Multiple services executing an ordered, branching workflow | Saga orchestration |
| Services reacting independently to simple events | Choreography |
| A committed step must be reversed in business terms | Compensation |
| Timeout leaves uncertainty about whether participant committed | Status lookup and idempotency key |
| Workflow cannot recover automatically | Exception queue and manual intervention |

Do not apply a saga just because a use case has multiple methods or tables. If all changes live in the same database and transaction, a local transaction is usually simpler and more reliable. Sagas are useful when a workflow genuinely crosses independent transaction boundaries.

## 11. Design Checklist

Before implementing a multi-step workflow, answer:

- Which data is owned by which service or database?
- Does each step have a clear local transaction and outcome state?
- Which steps can fail after an earlier step has already committed?
- On failure, should the system retry, perform forward recovery, compensate, or require manual handling?
- Is compensation feasible in business terms, and can compensation itself fail?
- Can messages be duplicated or arrive out of order; how do participants handle that?
- Do commands carry stable idempotency keys, and is status queryable?
- Are database writes and message publishing bridged with an outbox?
- Does the workflow persist durable state, deadlines, and history for recovery?
- Do users and downstream systems accurately see pending states?

Without a single shared transaction, consistency is built from local transactions, workflow state, message contracts, idempotency, and recovery actions. Sagas coordinate steps; outbox/inbox bridge gaps between databases and message brokers; retries and compensations handle failures according to business semantics. A design is solid when the system can explain which step it is on, what has committed, what will be retried or compensated, and when human intervention is needed.
