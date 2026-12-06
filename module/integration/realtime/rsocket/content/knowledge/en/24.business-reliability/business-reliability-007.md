# Consistency Boundaries When a Data Flow Spans Multiple Services

A business flow often spans multiple services: Order receives an order creation request, Inventory reserves stock, Payment confirms payment, and then Order transitions the order to a confirmed state. Each service has its own database, process, and deployment lifecycle. A database transaction in Order cannot automatically encompass data writes in Inventory and Payment simply because calls are sent over RSocket.

Therefore, you must define explicit **consistency boundaries**: which data must change atomically within a single service, which steps are permitted to complete later, how intermediate states are represented, and how to recover when a service fails or a reply is lost. RSocket provides asynchronous and bidirectional communication models; it does not create distributed transactions or guarantee that a multi-service business chain executes strictly once.

This lesson uses an order-placement flow to analyze local transactions, eventual consistency, transactional outbox/inbox, sagas, idempotency, retries, timeouts, and event ordering. The goal is to design a workflow that can continue or compensate when a step fails, rather than assuming every service always replies successfully.

After this lesson, you will be able to:

- Define transaction boundaries and data ownership for each service.
- Distinguish single-service consistency from cross-service workflow consistency.
- Design intermediate states and eventual consistency for workflows.
- Use transactional outbox to record business changes and events in the same transaction.
- Use inbox/idempotency keys to handle redelivered messages safely.
- Design sagas using choreography or orchestration along with compensating actions.
- Analyze timeouts, retries, duplicates, message ordering, and uncertain outcomes.
- Choose the RSocket interaction fitting confirmation and reliability requirements.
- Test failures step by step to confirm the workflow can recover.

## 1. A Business Flow Crossing Multiple Data Boundaries

Consider an order creation workflow:

1. Order receives the request and creates the order.
2. Inventory reserves item quantities.
3. Payment validates or authorizes the payment.
4. Order confirms the order once required steps complete.
5. If a step fails, the system cancels or compensates previously succeeded steps.

~~~mermaid
flowchart LR
    C[Client] --> O[Order Service]
    O -->|Reserve stock| I[Inventory Service]
    I -->|Reservation result| O
    O -->|Authorize payment| P[Payment Service]
    P -->|Payment result| O
    O -->|Confirm order| C
~~~

Each service owns its own data:

| Service | Owned data | Example local invariant |
|---|---|---|
| Order | Orders, workflow state | One `orderId` has only one order; total matches line items |
| Inventory | Stock, reservations | Cannot reserve beyond available quantity |
| Payment | Payment intent, authorization | One idempotency key never creates multiple charges |
| Shipping | Shipments and delivery state | A shipment attaches only to a valid order |

A service can use a local transaction to protect invariants of data it owns. For instance, Inventory updates available stock and creates a reservation in one transaction. Order cannot open a JPA transaction and expect it to automatically include writes in Inventory and Payment over RSocket.

What must be designed is a business workflow composed of multiple local transactions. Each step commits independently and emits signals so the next step proceeds.

## 2. Where Are the Consistency Boundaries?

A system can be divided into two types of invariants:

**Local invariants** must hold immediately within a single transaction of the data-owning service. For example, a reservation must not drive stock negative. The service must check and update using a transaction, appropriate locking, or a conditional update statement.

**Cross-service invariants** describe the final outcome of a workflow. For example, an order is confirmed only once stock is reserved and payment is authorized. This workflow can span multiple transactions and pass through intermediate states such as `PENDING`, `STOCK_RESERVED`, or `PAYMENT_PENDING`.

~~~mermaid
flowchart TD
    A[Order request] --> B[Order DB transaction]
    B --> C[Order=PENDING + Outbox event]
    C --> D[Inventory local transaction]
    D --> E[Reservation=HELD]
    E --> F[Payment local transaction]
    F --> G[Payment=AUTHORIZED]
    G --> H[Order local transaction]
    H --> I[Order=CONFIRMED]
    D -->|Failure| J[Compensation or reject]
    F -->|Failure| K[Release reservation]
~~~

Do not try to make every table in every service change at the exact same instant. Define:

- Which states are valid while the workflow is running.
- Which service holds authority to decide state transitions.
- Which event proves a step committed.
- Maximum deadline for each step.
- Compensating actions if a subsequent step cannot complete.
- How clients observe pending or failed states.

A `PENDING` order is not invalid data. It is a legitimate business state provided the API and UI communicate clearly that confirmation is not yet complete.

## 3. Why Not Hold a Transaction Open Across RSocket Calls?

An intuitive approach is opening a transaction in Order, calling Inventory and Payment, and committing Order if all succeed. This stretches the transaction across network waits and still fails to achieve an atomic commit across databases.

Example flow that should not be used as a consistency boundary:

~~~java
@Transactional
public Order confirmOrder(CreateOrder command) {
    Order order = orderRepository.save(Order.pending(command));

    inventoryClient.reserve(command.items()).block();
    paymentClient.authorize(command.payment()).block();

    order.confirm();
    return order;
}
~~~

Several issues arise:

- The Order transaction holds connections, locks, or snapshots throughout the network calls.
- Inventory may commit successfully yet its response is lost.
- Payment may commit before Order rolls back.
- Order rolling back does not automatically undo the reservation or payment.
- Calling `.block()` in a reactive flow can tie up threads and degrade availability.
- Retrying the entire method can repeat operations that already succeeded in other services.

Even when calls use request-response and all return success, they remain independent transactions. RSocket request-response is not a two-phase commit protocol.

### Splitting into short commit steps

Order should commit its initial state and intent to emit an event in a local transaction. A worker dispatches the event after commit. Inventory processes it in its own transaction and returns or emits the result; Order continues the workflow upon receiving the outcome.

~~~java
@Transactional
public Order createOrder(CreateOrder command) {
    Order order = orderRepository.save(
        Order.pending(command)
    );

    outboxRepository.save(
        OutboxEvent.orderCreated(order)
    );

    return order;
}
~~~

The order and the outbox event are written in the same database transaction. If the transaction rolls back, both changes roll back. If it commits, the worker can send the event afterward, even after a process restart.

## 4. Eventual Consistency and Intermediate States

Eventual consistency means records or projections across services may temporarily reflect different states, while the workflow has mechanisms to converge toward a final state once steps complete.

Example:

| Time | Order | Inventory | Payment |
|---|---|---|---|
| T0 | PENDING | Not reserved yet | Not authorized |
| T1 | PENDING | HELD | Not authorized |
| T2 | PENDING | HELD | AUTHORIZED |
| T3 | CONFIRMED | HELD | AUTHORIZED |

Between T1 and T2, Order is not yet `CONFIRMED` even though Inventory already reserved stock. This is an intentional intermediate state.

If Payment declines:

| Service | Action |
|---|---|
| Payment | Records DECLINED |
| Order | Transitions to PAYMENT_FAILED or CANCELLING |
| Inventory | Receives RELEASE_RESERVATION command |
| Order | Transitions to REJECTED/CANCELLED once compensation finishes |

Clients need a way to read state. You can return `orderId` with `PENDING`, then have the client subscribe to an RSocket request-stream route for updates or poll status via request-response.

Never return `CONFIRMED` immediately after only writing a `PENDING` order. The API contract must accurately reflect the true completion level.

## 5. Transactional Outbox: Writing Data and Events in the Same Transaction

A common mistake is saving an order to the database and publishing an event in a separate call:

~~~java
@Transactional
public Order create(CreateOrder command) {
    Order order = orderRepository.save(Order.pending(command));

    eventPublisher.publish(
        new OrderCreated(order.id())
    );

    return order;
}
~~~

If the database commits yet publishing fails, the order exists without an event for Inventory to process. If publishing succeeds yet the database rolls back, Inventory can receive an event for a non-existent order.

Transactional Outbox closes this gap by writing the event to an outbox table in the same transaction as the business data.

~~~mermaid
flowchart TD
    A[Create order] --> B[Single local DB transaction]
    B --> C[Save Order]
    B --> D[Insert OutboxEvent]
    C --> E[Commit]
    D --> E
    E --> F[Outbox relay]
    F --> G[RSocket or message broker]
    G --> H[Consumer service]
~~~

Example outbox table:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    sequence_no BIGINT NOT NULL,
    payload JSON NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
~~~

Within the same transaction:

~~~java
@Transactional
public Order createOrder(CreateOrder command) {
    Order order = orderRepository.save(
        Order.pending(command)
    );

    outboxRepository.insert(
        OutboxEvent.create(
            UUID.randomUUID(),
            "Order",
            order.id(),
            "OrderCreated",
            order.version(),
            serialize(new OrderCreated(order.id(), order.items()))
        )
    );

    return order;
}
~~~

A relay reads unpublished rows, sends them to consumers, and marks them sent after receiving appropriate confirmation. If the relay crashes after the consumer processed the event but before updating `published_at`, the event will be resent. This is normal at-least-once delivery behavior; consumers must be idempotent.

### Why not mark sent before sending?

If the relay marks an event published and then sends it, crashing in between loses the event permanently. Sending first and marking afterward can produce duplicates, but never loses events in that gap. Duplicates can be handled via inbox/idempotency.

With multiple relays, claim outbox rows safely so multiple workers do not send the same event simultaneously. Use a `CLAIMED` state with a lease timeout, row locking, or database-appropriate claiming. Never hold a database transaction open across the network call; claim in a short transaction, send outside the transaction, then update status.

## 6. Inbox and Idempotent Consumer

When the relay resends an event, the consumer may receive the same event multiple times. The consumer must recognize already-processed events so it does not repeat side effects.

An inbox table stores accepted event IDs:

~~~sql
CREATE TABLE inbox_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer processes within a local transaction:

~~~java
@Transactional
public ProcessingResult handle(OrderCreated event) {
    boolean firstDelivery = inboxRepository.insertIfAbsent(
        "inventory",
        event.eventId()
    );

    if (!firstDelivery) {
        return ProcessingResult.duplicate();
    }

    inventoryService.reserve(
        event.orderId(),
        event.items()
    );

    return ProcessingResult.accepted();
}
~~~

`insertIfAbsent` must rely on a unique constraint to guard against two copies arriving concurrently. Never simply call `exists` then `insert`, as two transactions could both observe absence. On insert conflict, the consumer treats it as a duplicate per policy.

Writing the inbox and updating business data must belong to the same transaction. If inbox commits yet the inventory update rolls back, subsequent redeliveries will be treated as duplicates and reservation never runs. If inventory commits yet inbox rolls back, the event may be processed again. Sharing one transaction ensures both share the same commit/rollback outcome.

For reactive async processing with R2DBC, use `TransactionalOperator` to bind the inbox and side effects to the same reactive transaction.

### Idempotency keys for commands

Events are not the only messages needing deduplication. A client may retry an order creation command on timeout and accidentally create two orders. Use a caller-generated idempotency key:

~~~java
public record CreateOrderCommand(
    String idempotencyKey,
    List<OrderItem> items,
    PaymentDetails payment
) {}
~~~

Order persists the unique key along with the processing outcome. Upon receiving the same key again, it returns the stored outcome instead of creating a new order.

Idempotency keys must stay stable across retries of the same operation. Never generate a fresh UUID on each retry, or the server will treat it as a new command.

## 7. Can RSocket Request-Response Serve as an Acknowledgement?

RSocket supports different interactions, each with distinct semantics:

| Interaction | Has response? | Suitable for |
|---|---|---|
| REQUEST_RESPONSE | One response | Commands needing confirmation of processing/acceptance |
| REQUEST_FNF | No response payload | Telemetry or notifications needing no ACK |
| REQUEST_STREAM | One request, multiple responses | Tracking status or event streams |
| REQUEST_CHANNEL | Two payload streams | Continuous bidirectional data exchange |

For critical commands, request-response makes defining an ACK easier than fire-and-forget. However, an ACK is meaningful only if the server returns it after committing the promised condition.

Example of Inventory receiving a reserve command:

~~~java
@MessageMapping("inventory.reserve")
public Mono<ReservationAck> reserve(ReserveCommand command) {
    return reservationService.reserveAndCommit(command)
        .map(reservation ->
            new ReservationAck(
                command.eventId(),
                reservation.id(),
                "HELD"
            )
        );
}
~~~

If the service uses reactive transactions, emit the response after the transaction commits. If using imperative transactions, invoke the service on `boundedElastic` and emit the ACK only after the transactional method returns:

~~~java
@MessageMapping("inventory.reserve")
public Mono<ReservationAck> reserve(ReserveCommand command) {
    return Mono.fromCallable(() ->
            reservationService.reserveAndCommit(command)
        )
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

This example assumes `reserveAndCommit` is an imperative method with a local transaction that returns after commit. With R2DBC, use reactive transactions instead of offloading to `boundedElastic`.

An ACK can be lost after the server commits. The client then does not know whether the operation finished. The client must retry with the same event ID/idempotency key or query status; the consumer must be idempotent so resends do not create a second reservation.

Fire-and-forget returns no response payload, so the requester cannot know whether the consumer committed. Never use FNF as proof that a critical business step completed.

## 8. Saga: Coordinating Multiple Local Transactions

A saga is a workflow composed of multiple local transactions. Each step commits in the data-owning service. If a later step fails, the saga runs compensating actions for preceding steps that succeeded.

Order-placement example:

| Step | Transaction | Compensating action |
|---|---|---|
| 1 | Order creates PENDING | Cancel order |
| 2 | Inventory reserves stock | Release reservation |
| 3 | Payment authorizes | Void authorization |
| 4 | Order confirms | If already confirmed, run dedicated cancellation flow |

Compensation is not a physical rollback of the previous transaction. It is a new business action that can fail and require retries. For example, if goods were already packed, you cannot simply "rollback" packing; a shipment cancellation or return workflow is required.

A saga must persist its state durably:

~~~java
public enum OrderSagaState {
    STARTED,
    STOCK_RESERVED,
    PAYMENT_AUTHORIZED,
    COMPLETED,
    COMPENSATING,
    COMPENSATED,
    FAILED
}
~~~

Never keep state solely in a controller's memory. If the process restarts, the workflow must resume from its committed state.

## 9. Choreography and Orchestration

There are two common ways to coordinate a saga.

### Choreography: services react to events

Each service emits an event after completing its transaction. The next service subscribes to the event and executes the next step.

~~~mermaid
flowchart LR
    O[OrderCreated] --> I[Inventory Service]
    I -->|StockReserved| P[Payment Service]
    P -->|PaymentAuthorized| C[Order Service]
    I -->|StockRejected| F[Order Service]
    P -->|PaymentDeclined| R[Inventory Release]
    R --> F
~~~

Advantages:

- Services have minimal direct coupling to a coordinator.
- Consumers can scale independently per event.
- Fits simple workflows with few steps.

Limitations:

- Hard to visualize the entire workflow as events and branches grow.
- Service dependencies can become hard to trace.
- Easy to introduce event loops or scattered compensation logic without clear contracts.

### Orchestration: a coordinator manages state

A saga orchestrator stores state and sends commands to each service. Upon receiving outcomes, it decides the next step or compensating action.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Order Saga
    participant I as Inventory
    participant P as Payment
    C->>S: Create order
    S->>I: Reserve stock
    I-->>S: Stock reserved
    S->>P: Authorize payment
    P-->>S: Payment authorized
    S->>S: Commit saga state
    S-->>C: Order confirmed
    Note over S: If Payment declines,<br/>orchestrator requests stock release
~~~

Orchestration fits workflows with many steps, timeouts, deadlines, conditional branches, and compensating actions. Since the coordinator is critical, its state and outgoing commands also need outbox/inbox to avoid losing steps across restarts.

Neither choice is universally right. Choose choreography when the workflow is simple and event relationships are clear; choose orchestration when visibility and control over a multi-branch workflow are required.

## 10. Compensating Actions Must Be Idempotent

Suppose Payment authorizes successfully, yet Order never receives the response. The orchestrator may time out and resend the authorize command. If Payment creates a new authorization every time, the customer could have funds held multiple times.

Use a stable operation ID:

~~~java
public record AuthorizePayment(
    UUID sagaId,
    UUID operationId,
    String orderId,
    BigDecimal amount
) {}
~~~

Payment stores `operationId` with its result. Subsequent deliveries with the same `operationId` return the stored result. Likewise, `release reservation` commands need an `operationId` or `reservationId` and must be safe to call repeatedly.

Compensating actions should have their own statuses:

- `REQUESTED`: compensation requested.
- `IN_PROGRESS`: currently executing.
- `COMPLETED`: compensation succeeded.
- `RETRYABLE_FAILURE`: temporary failure, eligible for retry.
- `MANUAL_REVIEW`: cannot safely compensate automatically.

If compensation fails permanently, never mark the saga completed. Keep it in a state needing intervention and provide operational tooling to resolve it.

## 11. Timeouts and Unknown Outcomes

A timeout does not prove the server did not process the request. Any of these may occur:

1. Request never reached the server.
2. Request reached the server, but processing has not started.
3. Server committed, yet the response was lost.
4. Server is processing, and the client timed out before completion.
5. Server returned the response, yet the network broke before the client received it.

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as Service
    participant DB as Service database
    C->>S: REQUEST_RESPONSE (operationId)
    S->>DB: Commit local transaction
    DB-->>S: Commit OK
    S--xC: Response lost / timeout
    Note over C: Client does not know whether server committed
    C->>S: Retry same operationId
    S->>DB: Check idempotency/inbox
    DB-->>S: Existing result
    S-->>C: Return original result
~~~

Therefore:

- Retry with the exact same command/event ID.
- Consumer looks up the processed result.
- Never generate a new operation ID solely because a timeout happened.
- Provide a status query API if outcomes must be determined later.
- Set a deadline for the entire saga, not just individual requests.
- Have a policy for handling expired workflows.

Do not retry every error. Validation errors, authentication failures, and business conflicts rarely resolve on resend. Retry transient errors such as network resets, service unavailable, or throttling using backoff, jitter, and attempt caps.

## 12. Event Ordering and Concurrent Updates

An event can arrive late or out of order due to retries, multiple relays, multiple partitions, or parallel requests. Never rely purely on arrival timestamp at the consumer.

Attach a per-aggregate sequence number:

~~~java
public record OrderEvent(
    UUID eventId,
    String orderId,
    long sequence,
    String eventType,
    Instant occurredAt,
    Object payload
) {}
~~~

The consumer stores the last applied sequence. If a sequence less than or equal to the current sequence arrives, treat it as duplicate/stale per contract. If the sequence jumps leaving a gap, defer processing, query missing events, or mark the workflow for recovery.

Safeguards:

- Partition events by `aggregateId` to preserve ordering within each partition.
- Use optimistic locking/versioning on aggregates.
- Check sequence numbers on the consumer.
- Design idempotent handlers.
- Never assume wall clocks across machines are tightly synchronized.

If two commands concurrently update a reservation, Inventory must protect its invariant using local transactions and concurrency control. Transport-level event ordering does not replace database concurrency control.

## 13. Reading Data While a Workflow Is Incomplete

In an eventually consistent workflow, clients may read state before every service finishes updating. The API should expose sufficiently descriptive statuses:

~~~json
{
  "orderId": "order-42",
  "status": "PAYMENT_PENDING",
  "updatedAt": "2026-11-22T10:15:30Z"
}
~~~

The client can:

- Receive `orderId` and `PENDING` status from request-response.
- Call route `orders.status` to query status.
- Subscribe to route `orders.watch` to receive state changes.
- Display a processing indicator instead of claiming the order is confirmed.

If the client requires read-your-writes, serve status from the order-owning service or use a versioned projection ensuring results are no older than the command just sent. Never read an eventually consistent read model and assert that a brand-new transaction is already reflected.

## 14. Choosing RSocket Interactions Per Step

RSocket offers multiple interactions, none of which replaces a transaction boundary.

| Need | Suggested interaction | Things to note |
|---|---|---|
| Send command and need acceptance result | Request-response | ACK is reliable only when returned after the promised commit condition |
| Send droppable telemetry | Fire-and-forget | No response to confirm |
| Monitor saga status | Request-stream | Canceling subscription does not cancel saga unless business rules define it |
| Send data stream and receive progress | Request-channel | Must manage cancellation, sequences, and buffers |
| Send durable events | Outbox relay to broker or ACKed RSocket endpoint | Requires deduplication and retries |

Request-stream can report workflow status, but client subscription must not be the sole condition driving saga progression. Workflows must advance independently of UI or client connection lifecycles.

If using RSocket directly as the outbox transport, define ACKs, timeouts, retries, deduplication, and dispatch state persistence. When replay, retention, consumer groups, or multi-instance fan-out are needed, a message broker may fit better. RSocket can serve as the service-to-service API while a broker handles event retention and distribution.

## 15. Common Design Mistakes

| Anti-pattern | Consequence | Redesign |
|---|---|---|
| Holding DB transaction open across multiple service calls | Long locks, pool exhaustion, still non-atomic | Commit local state and continue via workflow |
| Writing DB then publishing separately | DB commits while event is lost | Transactional outbox |
| Publishing event before DB commits | Consumer sees event for non-existent data | Write outbox in same transaction |
| Marking outbox sent before sending | Crash loses event | Send first, mark later; consumer dedupes |
| Consumer checking `exists` then inserting | Race condition on concurrent duplicates | Unique constraint and insert-if-absent |
| Retrying with a new ID | Duplicate orders, charges, or reservations | Keep idempotency key stable |
| Treating timeout as guaranteed failure | Repeats already-committed side effects | Query outcome or idempotent retry |
| Using FNF for commands needing ACK | Unknown whether command processed | Request-response or durable broker ACK |
| Using in-memory `Sinks` as outbox | Restarts lose events | Persist events durably in DB/broker |
| Treating compensation as automatic rollback | Compensation can fail or need new business steps | State machine, retries, and manual review |

## 16. Testing Consistency Boundaries

Happy-path tests only prove services work when nothing fails. Reliability must be verified by deliberately disrupting every boundary.

| Test scenario | Verification needed |
|---|---|
| Order commits, relay has not run | Outbox stays pending and sends after restart |
| Relay sends successfully, crashes before marking published | Event may resend, yet consumer does not apply side effect twice |
| Consumer commits, ACK is lost | Retry with same `eventId` returns stored result |
| Inventory holds stock, Payment declines | Saga requests reservation release |
| Compensation times out | Compensation status stays pending and retries |
| Client times out after server commit | Retry with same idempotency key creates no duplicate |
| Two events for same aggregate arrive out of order | Sequence/version detects stale or gap |
| Consumer receives two concurrent duplicates | Unique constraint protects inbox |
| A service is unavailable long-term | Saga moves to failed or manual review per deadline |
| Client cancels monitoring request-stream | Saga continues; only the subscription cancels |

### Testing duplicate delivery

You can invoke the consumer twice with the same event ID:

~~~java
@Test
void duplicateEventDoesNotReserveTwice() {
    OrderCreated event = sampleOrderCreated("event-42");

    ProcessingResult first = consumer.handle(event);
    ProcessingResult second = consumer.handle(event);

    assertThat(first).isEqualTo(ProcessingResult.ACCEPTED);
    assertThat(second).isEqualTo(ProcessingResult.DUPLICATE);

    assertThat(reservationRepository.countByOrderId(event.orderId()))
        .isEqualTo(1);
}
~~~

This test should run against a real test database or Testcontainers to confirm unique constraints and transactions truly work. A plain mocked repository cannot prove database race conditions are prevented.

### Testing saga recovery

Write a step-controlled test simulating a Payment timeout after commit, then resending with the same `operationId`. Confirm Payment returns the old result, Saga does not create a second authorization, and Order eventually reaches the right state.

## 17. Consistency Boundary Design Process

When designing a multi-service flow, answer in order:

1. Which service owns each piece of data and invariant?
2. Which steps require local transactions?
3. Which intermediate states are valid and exposed to clients?
4. How are database changes and events written atomically via outbox?
5. How do consumers deduplicate via inbox/event ID?
6. Is the workflow coordinated via choreography or orchestration?
7. What are each step's timeout, retry policy, and idempotency key?
8. When a step fails, what compensation must run?
9. How are event ordering and versions controlled?
10. If compensation cannot self-recover, who handles manual review?
11. Does the client observe progress via request-response, request-stream, or status query?
12. Do tests cover crashes, duplicates, timeouts, reordering, and restarts?

Well-defined consistency boundaries clarify what must be atomic, what can complete eventually, and how the system self-recovers. Local transactions protect each service's owned data; outbox/inbox protect event exchange; sagas coordinate business steps; idempotency makes retries safe. RSocket is the communication channel between peers, while ultimate reliability comes from the data rules and workflows enforced by the application.

## Key Takeaways

- A local transaction does not automatically span services called over RSocket.
- Protect invariants inside the data-owning service with local transactions.
- Cross-service workflows typically require intermediate states and eventual consistency.
- Transactional outbox writes business data and events in the same transaction.
- Outbox relays can send duplicates; consumers need inbox/idempotency.
- Persist inbox and side effects in the same local transaction.
- Sagas consist of local transactions and compensating actions; compensation is not automatic rollback.
- Timeouts create unknown outcomes; retries must preserve the same operation ID.
- RSocket request-response can carry an application ACK if the server responds only after commit; FNF has no response payload.
- A status-monitoring request-stream is not a transaction and should not drive the saga lifecycle.
- Test crashes, duplicates, timeouts, reordering, compensation, and restarts.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Reactive Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html)
- [Microservices.io — Saga Pattern](https://microservices.io/patterns/data/saga.html)
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html)
- [Martin Fowler — Eventual Consistency](https://martinfowler.com/articles/patterns-of-distributed-systems/eventual-consistency.html)
