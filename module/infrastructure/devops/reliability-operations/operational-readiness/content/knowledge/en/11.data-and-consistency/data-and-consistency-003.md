# Verifying Transaction Boundaries and Partial Failure Behavior

An order creation request may write data to a database, call a payment service, publish a message, and send a notification. If execution stops after charging money but before recording the order, the system can leave an inconsistent transaction. If the client times out after the database commits, the user may retry the request and create a duplicate order. If a message is delivered twice, a worker may execute the same task multiple times.

These situations do not necessarily stem from a single bug. They commonly occur when a workflow spans multiple components, each with its own storage boundary and confirmation point. Therefore, Operational Readiness reviews must clearly establish **transaction boundaries**, data state after each step, and how the system recovers when processing fails mid-flight.

A sound design must answer: which operations need to be atomic, when data is considered committed, what happens if a response is lost, whether retried requests or redelivered messages cause duplicate side effects, and who can verify and resolve incomplete states.

## 1. What Is a Transaction Boundary?

A **transaction boundary** defines which group of data operations is treated as a single consistent unit of work. Within a database transaction, changes inside the transaction typically commit together or roll back together according to the database management system's guarantees.

For example, when creating an order, a local transaction might:

- Create the order record.
- Create order line items.
- Record the initial status.
- Write an event into an outbox table to publish notifications after commit.

If any operation in the group fails before commit, all changes in the transaction are rolled back. If commit succeeds, the transaction's changes become confirmed data according to the database mechanism.

Transaction boundaries do not automatically encompass external systems. A database transaction cannot automatically roll back a payment already processed by a provider, an email already sent, or a message already consumed. When a workflow spans multiple systems, coordination, intermediate states, and compensating actions must be designed.

### What Should a Transaction Protect?

Start from business invariants: which conditions must always hold true in committed data?

Examples:

- The sum of line item amounts must equal the order total per rounding rules.
- One payment transaction ID must not be attached to two different orders.
- Inventory quantity must not fall below business limits.
- A request must be recorded as successful only once per idempotency key.
- Order state must not transition from Cancelled back to Paid if disallowed by workflow rules.

The transaction boundary must cover the local changes needed to preserve the invariant. If an invariant spans multiple independent databases or services, a single local transaction may be insufficient; an appropriate consistency protocol must be defined.

## 2. ACID and the Limits of Database Transactions

Transactions in relational database management systems are typically described via four ACID properties:

- **Atomicity:** changes in the transaction are applied together or not applied at all.
- **Consistency:** the transaction moves data from one valid state to another valid state per constraints and invariants enforced by the system.
- **Isolation:** concurrent transactions do not see or interfere with one another beyond what the isolation level allows.
- **Durability:** after successful commit, data is persisted durably according to the database and storage configuration.

ACID does not mean all errors are automatically fixed. Constraints only protect declared conditions; a transaction has no knowledge of unmodeled business rules. Durability also depends on database configuration, replication, storage, and recovery policies.

Database transactions typically protect data within a single resource manager. If a workflow also calls a Payment API or sends a message to a broker, committing the database does not commit those systems atomically.

Never keep a transaction open merely to wait for a network call. Holding locks and connections while waiting on dependencies increases contention, risks deadlocks, exhausts connection pools, and causes transactions to fail when dependencies slow down.

## 3. Choosing Appropriate Transaction Boundaries

A transaction should be large enough to protect invariants, yet short enough to minimize lock hold times and resource usage.

When designing, determine:

1. Which records must change together?
2. Which constraints must the database enforce?
3. Can conditions be checked before the transaction yet still require re-verification inside the transaction?
4. Are any network calls or slow operations sitting inside the transaction?
5. If the transaction rolls back, have any external side effects already occurred?
6. If commit succeeds but the response is lost, how will the caller determine the outcome?
7. Can the workflow be split into steps with intermediate states and compensating actions?

For order creation, a local transaction can create the Order in `PendingPayment` state and write `PaymentRequested` to the outbox. After commit, a worker sends the payment request. Once a result returns, another transaction updates the payment and order states.

This split keeps database transactions short and avoids holding locks while waiting on external providers. In return, the workflow introduces intermediate states and must handle duplicate messages, timeouts, and late-arriving results.

## 4. Isolation Levels and Concurrent Transaction Anomalies

When multiple requests read and write data concurrently, outcomes can depend on isolation levels and locking behavior.

Common anomalies:

- **Dirty read:** a transaction reads uncommitted data from another transaction.
- **Non-repeatable read:** the same row is read twice and its value changes because another transaction committed between reads.
- **Phantom read:** querying the same predicate twice returns different row sets because another transaction inserted or deleted matching rows.
- **Lost update:** two transactions read a value, compute changes, and overwrite each other so one update is lost.
- **Write skew:** two transactions update different rows based on the same overall condition, violating an invariant.

Isolation levels and their exact implementations vary across database engines. Never assume identically named isolation levels share identical detailed behavior across every database.

Common protective techniques:

- Constraints, unique indexes, foreign keys, and check constraints.
- Row or range locks when operations must be serialized.
- Optimistic concurrency using version numbers or compare-and-swap.
- Pessimistic locking for high-contention operations requiring update exclusivity.
- Serializable isolation when invariants must be enforced at the transaction level, paired with serialization failure retry handling.

For example, two requests simultaneously order the last item in stock. If both read `quantity = 1` and then write `quantity = 0`, both could create orders despite only one item existing. Conditional updates, appropriate locking, or constraints are needed so only one transaction succeeds.

## 5. Commit, Rollback, and Mid-Flight Failure Points

A workflow must analyze every point where processing can stop:

| Failure point | Possible state | Required handling |
|---|---|---|
| Before transaction starts | No data changes yet | Client may retry per policy |
| Inside transaction, before commit | Some statements ran but uncommitted | Database rolls back when transaction aborts or connection drops per DBMS semantics |
| During commit | Caller does not know whether commit succeeded | Look up by transaction/business key; do not assume rollback |
| After commit, before response returns | Data is persisted, but client may time out | Retries must be idempotent or query previous result |
| After commit, before message emit | Database changed, downstream unaware | Use outbox or recoverable event publishing mechanism |
| After sending message, before marking sent | Message may be sent again | Consumers must be idempotent or deduplicate |
| After external side effect, before recording result | Provider processed it, service not yet updated | Query status, use idempotency keys, or reconcile |

Crucially, **a timeout does not mean rollback**. If a client disconnects right at commit time, the database may have committed successfully even though the caller received no acknowledgment. Similarly, if an HTTP request to a payment provider times out, the provider may have already processed the transaction.

When the outcome is uncertain, the system needs a way to look up status by a stable identifier. Never re-send an operation with side effects merely because a response was not received.

## 6. Idempotency for Handling Retried Requests

**Idempotency** is the property whereby executing the same request multiple times with the same identifier or controlled payload produces a business outcome equivalent to executing it once.

Idempotency is especially critical when:

- Clients retry due to timeouts or dropped connections.
- Gateways or proxies automatically resend requests.
- Workers re-receive messages after visibility timeouts.
- Users click buttons multiple times.
- A process restarts after a side effect occurred but before completion was recorded.

A common pattern is the idempotency key:

1. Client generates a unique key for a logical operation and sends it in the request.
2. Server stores the key alongside processing state and result identifier.
3. If the key is already completed, server returns the stored result.
4. If the key is currently processing, server returns an appropriate status or lets the client poll later.
5. If the key is reused with a different payload, server rejects it to prevent ambiguity.

Keys must be stored with a unique constraint so concurrent requests cannot create two processing records. Persisting the key and result must share an appropriate transaction boundary with the business data.

Do not reuse one key for two distinct business operations. Also define an idempotency record retention period longer than the window during which clients, gateways, or external systems can retry.

## 7. Idempotency Is Not Exactly-Once Delivery

In distributed systems, messages can be redelivered when consumers fail to acknowledge in time, brokers disconnect, or consumers restart. Many systems provide at-least-once delivery: messages may be delivered one or more times, while the system strives not to lose acknowledged messages per contract.

Exactly-once processing across an entire multi-system workflow is difficult to achieve. A broker may guarantee certain semantics within its own scope, but side effects in databases, payment providers, and other services still require coordination mechanisms.

Practical designs typically combine:

- At-least-once delivery.
- Consumer idempotency or an inbox/deduplication table.
- Unique business keys.
- Local transactions recording the outcome and marking the message processed together.
- Bounded retries and dead-letter queues.
- Reconciliation for indeterminate states.

Consumers should store processed message IDs or business event IDs in the same transaction as business changes. If a message is redelivered, the consumer detects the existing ID and avoids repeating side effects.

## 8. Transactional Outbox to Prevent Lost Events

A common bug is writing to the database successfully and then sending a message separately. If the process stops between the two steps, data is committed but the event is never emitted. If the message is sent first and the database rolls back, consumers receive an event for a change that never occurred.

**Transactional Outbox** closes this gap by writing business data and the event record into the same database transaction.

Workflow:

1. Transaction creates or updates business data.
2. Same transaction inserts an outbox event with a unique event ID.
3. Commit transaction.
4. A publisher reads unsent outbox events and publishes them to the broker.
5. Publisher marks the event as sent only after broker publish acknowledgment; if acknowledgment is lost, the event may be resent and must be handled as a duplicate message.
6. Consumer processes events idempotently.

If the publisher sends the message successfully but crashes before marking it sent, it may resend upon restart. Thus, outbox prevents lost events but does not eliminate duplicate messages; consumers still require idempotency.

Example:

~~~mermaid
flowchart TD
    A[Create order request] --> B[DB transaction]
    B --> C[Insert order]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Idempotent consumer]
    H --> I[Update downstream state]
~~~

Outboxes need retry policies, attempt limits, event age tracking, dead-letter or error states, retention, and procedures for stuck events. Monitor outbox backlog and time elapsed from commit to publish.

## 9. Inbox Pattern and Duplicate Message Handling

The Inbox pattern helps consumers track messages received or processed. Message IDs require a unique constraint within an appropriate scope.

A consumer transaction can:

1. Check or insert the message ID into the inbox.
2. If the ID already exists and is processed, skip duplicate side effects.
3. If new, apply the business change.
4. Record processed status.
5. Commit business changes and the inbox record together.
6. Acknowledge the message to the broker only after the transaction commits successfully.

If the consumer commits to the database but crashes before acknowledging the message, the broker may redeliver it. The inbox lets the redelivery recognize the message was already processed. If acknowledged before commit and the consumer crashes, the message may be lost from processing without data being saved.

Inboxes need defined retention. Deleting deduplication records too early can cause old messages to be reprocessed if the broker or system replays messages later. Retention must align with replay policies and event lifecycles.

## 10. Distributed Transactions and Sagas

When a business process spans multiple independent services, do not assume a single ACID transaction can cover all of them. One option is a **Saga**: splitting the workflow into local transactions, each committing independently with compensating actions when the workflow cannot proceed.

Order creation example:

1. Order Service creates the order in Pending state.
2. Inventory Service reserves stock.
3. Payment Service requests payment.
4. Order Service transitions the order to Confirmed.

If payment fails after reserving stock, the Saga can invoke a compensating action to release stock and move the order to `PaymentFailed` or `Cancelled`.

Compensation is not always a physical rollback. If an email has been sent or a customer has seen a notification, the event cannot be erased. Compensating actions are usually new business operations bringing the system to an acceptable state, such as issuing a refund, releasing a reservation, or sending an adjustment notice.

Sagas can be coordinated in two ways:

- **Orchestration:** a coordinator manages state and invokes each step.
- **Choreography:** services react to each other's events without a central coordinator.

Orchestration makes sequence and overall state easier to observe, though the coordinator becomes an operational component to maintain. Choreography reduces reliance on a coordinator, but event flows can become harder to trace with many branches.

Sagas must handle timeouts, retries, duplicate messages, out-of-order events, failed compensation steps, and manual intervention procedures. Saga state must be durably persisted so workflows can resume after restarts.

## 11. Designing State Machines for Multi-Step Workflows

Do not represent a distributed workflow with a simple success/failed flag. Use states that reflect actual progress.

Order example:

| State | Meaning | Example valid transitions |
|---|---|---|
| Pending | Order received | ReservingInventory |
| ReservingInventory | Reserving stock | PendingPayment or InventoryFailed |
| PendingPayment | Stock reserved, awaiting payment | Confirmed or PaymentFailed |
| Confirmed | Order confirmed | Fulfillment |
| PaymentFailed | Payment failed | ReleasingInventory |
| ReleasingInventory | Releasing stock | Cancelled or CompensationRequired |
| CompensationRequired | Compensation incomplete | Compensating or ManualReview |
| Cancelled | Workflow cancelled per rules | No further transition without a new flow |

A state machine should define:

- Initial and terminal states.
- Events permitted to trigger transitions.
- Conditions and authority to execute transitions.
- Timeouts for waiting states.
- Retry policies and attempt limits.
- Compensating actions for each step with side effects.
- Handling for late-arriving or duplicate events.
- States requiring manual intervention.

Use constraints or optimistic concurrency to prevent two workers from transitioning state based on the same stale version. For example, an update succeeds only when `current_state = PendingPayment` and `version = 4`; if another worker already updated it, the operation must re-read the new state.

## 12. Ordering and Event Consistency

Some workflows require events to be processed in order. For example, `OrderCreated` must be processed before `PaymentCompleted`. If events arrive out of order, consumers could apply invalid state updates.

Control mechanisms:

- Use aggregate ID or partition key to preserve ordering within a single entity.
- Attach sequence numbers or versions to events.
- Have consumers check versions before applying changes.
- Park early-arriving events in a pending state if prerequisite events have not arrived.
- Discard stale or duplicate events per defined rules.
- Provide replay or reconciliation mechanisms when events are missing.

Never assume a broker guarantees global ordering if its contract only guarantees ordering within a partition or session. Understand the exact ordering scope of the platform.

If two independent events can be processed in parallel, do not serialize the entire system. Enforce ordering only at the aggregate or business key scope needed to avoid unnecessary throughput loss.

## 13. Eventual Consistency and Read-After-Write

In multi-service architectures, a change may commit at the source yet take time to propagate to read models or downstream systems. This is **eventual consistency**: if no further updates occur and event delivery completes, copies eventually converge.

Eventual consistency does not mean users must accept wrong data without notice. Define:

- Acceptable synchronization delay.
- How screens or APIs display Pending/Processing states.
- When reads can fall back to the primary source for confirmation.
- How missing or late events are handled.
- Whether versions, watermarks, or sequences can identify the latest data.

For read-after-write, if a user creates an order and immediately queries it, decide whether to read from the primary source, wait for the projection to catch up, or return a synchronizing status. Never show "not found" as if order creation failed when the write committed but the read model has not updated yet.

## 14. Deadlocks, Serialization Failures, and Transaction Retries

Databases may reject transactions due to deadlocks, serialization conflicts, lock timeouts, or dropped connections. Some errors can be safely retried if the transaction is properly designed.

Principles:

- Retry the entire transaction from the beginning when the database returns a retryable serialization failure or deadlock.
- Do not retry only the last statement if earlier statements depend on snapshots or previously read data.
- Limit retry attempts and apply backoff to avoid repeated collisions across concurrent transactions.
- Keep transactions short and access resources in a consistent order to reduce deadlocks.
- Do not retry unrecoverable constraint or validation errors.
- If commit outcome is unknown due to connection loss, query status by business key before re-executing.

Transaction retries must not trigger external side effects before commit. When external service calls are needed, use an outbox or Saga rather than calling inside the transaction and expecting database rollback to undo external calls.

## 15. Reconciliation and Handling Indeterminate States

In practice, records may remain Pending too long, outbox events may stay unpublished, a payment provider may succeed while internal records remain unupdated, or a consumer may commit data without acknowledging the message.

**Reconciliation** is the process of comparing states across systems to detect discrepancies and bring them to an acceptable business state.

A reconciliation job can:

1. Find transactions stuck in intermediate states past their timeout.
2. Query status at the authoritative system, such as the payment provider.
3. Match business ID, idempotency key, amount, and currency.
4. Determine actual status: succeeded, failed, unprocessed, or unknown.
5. Update internal state or schedule compensating tasks per rules.
6. Route undecidable cases to a manual review queue.
7. Record audit logs and reconciliation results.

Reconciliation must be idempotent and permission-bounded. Never automatically refund or cancel orders based on a single uncertain signal. Financial actions require strong data verification and appropriate approval processes.

## 16. Example: Mid-Flight Failure in an Order Placement Flow

Suppose a customer submits an order request. Order Service writes the order and an outbox event in one transaction. The publisher sends `PaymentRequested`. Payment Service calls the payment provider. The provider processes the payment successfully, but the response times out before Payment Service receives confirmation.

If Payment Service sends a new payment request without an idempotency key, the customer could be charged twice. If Payment Service marks the transaction failed merely because of the timeout, the order could be cancelled even though payment succeeded.

A sound design handles this as follows:

- Each payment operation has a stable payment operation ID and an idempotency key sent to the provider if supported by the contract.
- Upon timeout, Payment Service transitions state to `Unknown` or `PendingConfirmation` instead of concluding failure.
- A worker polls provider status using the operation ID or merchant reference.
- Once success is confirmed, the service emits `PaymentCompleted` via the outbox.
- Order Service processes the event idempotently and moves the order to `Confirmed`.
- If the provider confirms failure, the Saga releases inventory and transitions the order per business rules.
- If status cannot be determined within the defined window, reconciliation creates a case for operator review.

Thus, timeouts are treated as indeterminate states. The system avoids duplicate side effects and converges on the final outcome.

## 17. Testing Transaction Boundaries and Partial Failures

Happy-path testing is insufficient. Deliberately inject failures at state transition points to verify invariants hold.

Scenarios to test:

1. Failure before transaction starts: no partial data created.
2. Failure after several statements but before commit: transaction rolls back properly.
3. Commit succeeds but response is lost: request retry creates no duplicate records.
4. Deadlock or serialization failure: transaction retries from start without duplicate side effects.
5. Publisher stops after publishing but before marking outbox sent: event can be resent and consumer remains idempotent.
6. Consumer commits but crashes before ack: message redelivery causes no duplicate side effects.
7. Out-of-order event arrival: state machine rejects or parks events per rules.
8. Dependency timeout after possible side effect: state moves to Unknown/Pending and gets reconciled.
9. Compensation failure: Saga retains state needing intervention and alerts owner.
10. Two concurrent requests updating the same aggregate: constraints or concurrency controls protect invariants.
11. Repeated reconciliation runs: no duplicate refunds, updates, or notifications.
12. Backup/restore or event replay: data and deduplication state remain consistent per design.

Test process crashes, network partitions, timeouts, broker redeliveries, and database failovers in appropriate environments. Tests must include data and assertions verifying final state, not just HTTP status codes.

## 18. Observability for Transactions and Consistency

Operators need visibility into which step workflows are at, which transactions failed, and which data awaits reconciliation.

Useful metrics:

- Transaction commit/rollback rates and latency.
- Deadlock, lock wait, and serialization failure counts.
- Request retry counts and idempotency duplicate hits.
- Pending outbox event counts, oldest event age, and publish failures.
- Consumer lag, redeliveries, dead-letter counts, and inbox duplicate counts.
- Saga counts per state and age of intermediate states.
- Compensation success/failure counts.
- `Unknown`/`PendingConfirmation` transaction counts.
- Reconciliation backlog, auto-resolved cases, and manual-review cases.
- Latency from source commit to read models or downstream systems.

Logs and traces should include correlation ID, business ID, transaction ID, event ID, Saga ID, and version where appropriate. Do not log unnecessary payment details, tokens, or personal information. IDs must suffice for cross-service correlation without bypassing access controls.

Dashboards should distinguish new errors from accumulated backlog. A low error rate can still hide thousands of overdue Pending transactions. Track both the count and age of intermediate states.

## 19. Runbook for Incomplete Transactions

Runbooks must guide on-call engineers to verify true state before applying repairs.

A basic runbook should include:

- How to look up records by business ID, transaction ID, idempotency key, or event ID.
- Authoritative data sources for each status type.
- How to distinguish unprocessed, in-flight, committed, externally sent, and indeterminate outcomes.
- Dashboards and queries to inspect outbox, inbox, Sagas, queues, and providers.
- Conditions for safe retries versus when retries are forbidden.
- How to execute approved reconciliation or compensation.
- Criteria for escalating a case to manual review.
- How to verify invariants after remediation.
- How to record audit trails and notify Support Contacts or Business Owners.

Do not instruct on-call engineers to directly edit multiple tables to "make status green" without a controlled procedure. Data fixes must have an owner, reason, before/after records, approval, and verification method.

## 20. Bringing Transaction Boundaries into Operational Readiness Review

ORR must confirm that critical operations have clear transaction boundaries, mid-flight failures do not violate invariants, and indeterminate states can be resolved.

| Review area | Questions to answer | Appropriate evidence |
|---|---|---|
| Invariants | Which data conditions must always hold? | Business rules, database constraints, and tests |
| Transaction boundary | Which local changes commit together? | Transaction design, code paths, and integration tests |
| Isolation/concurrency | Can concurrent requests cause lost updates or violate invariants? | Isolation settings, locking/version strategy, and concurrency tests |
| Partial failure | What happens at each point before/after commit? | Failure matrix, fault injection results |
| Idempotency | Do retries create duplicate side effects? | Idempotency key design, unique constraints, and duplicate tests |
| Messaging | How are outbox/inbox, acks, and redelivery handled? | Schemas, publisher/consumer logic, and replay tests |
| Distributed workflow | Do Sagas have states, timeouts, and compensation? | State machines, Saga records, and compensation tests |
| Consistency | How long do read models and downstream lag, and what do users see? | Freshness SLIs, projection lag, and UX behavior |
| Reconciliation | How are Unknown/Pending states reconciled? | Job schedules, runbooks, audit records, and tests |
| Operations | Who handles incomplete transactions and with what tools? | On-call owners, dashboards, alerts, and runbooks |

Before the review, the Technical Owner should prepare data flow diagrams, invariants, transaction boundaries, failure matrices, and partial-failure test results. For financial workflows or operations with external side effects, provide evidence of idempotency, status lookup, and reconciliation.

If an intermediate state lacks a timeout or has no owner, ORR must log it as a risk with a remediation deadline. Never declare readiness merely because the happy path passed.

## 21. Common Pitfalls

- **Bundling all operations into one long transaction:** holds locks while waiting on networks and increases contention.
- **Assuming database rollback undoes external APIs:** side effects in external systems require idempotency or compensation.
- **Treating timeouts as definite failures:** operations may have committed or providers may have already processed them.
- **Retrying without idempotency:** creates duplicate orders, charges, or messages.
- **Publishing events after commit without an outbox:** crashing between the two operations loses events.
- **Acknowledging messages before committing data:** consumers can lose messages when processing is incomplete.
- **Assuming exactly-once delivery solves all side effects:** broker semantics do not automatically protect databases and external providers.
- **Not controlling ordering:** late-arriving events can overwrite newer states.
- **Lacking intermediate states:** systems cannot distinguish in-flight work from failed or indeterminate results.
- **Treating compensation as absolute rollback:** external actions may be irreversible.
- **Lacking reconciliation:** Pending or Unknown transactions linger indefinitely.
- **Manual data-fix runbooks lacking audit:** hard to explain and recover when fixes go wrong.

## 22. Pre-Production Checklist

1. Business invariants and data protection constraints are defined.
2. Transaction boundaries are clear, concise, and avoid holding locks while waiting on unnecessary dependencies.
3. Isolation levels and concurrency controls match competing operations.
4. A failure matrix exists for pre-commit, mid-commit, and post-commit points.
5. Timeouts are handled as indeterminate states when outcomes cannot be known.
6. Operations with side effects support idempotency or result-lookup mechanisms.
7. Message publishers use an outbox or equivalent mechanism preventing post-commit event loss.
8. Consumers handle duplicate messages via inbox/deduplication and ack only after commit.
9. Ordering, versioning, and late-arriving events follow clear rules.
10. Distributed workflows have state machines, timeouts, retries, and compensation.
11. Reconciliation handles Pending/Unknown states and includes manual review when needed.
12. Deadlocks, concurrency, timeouts, redelivery, partial failures, and compensation failures have been tested.
13. Dashboards monitor transactions, outbox, consumer lag, Sagas, and reconciliation backlog.
14. Runbooks include lookup methods, safe retries, reconciliation, and invariant verification.
15. Owners and escalation paths for incomplete transactions are confirmed in the service profile.

Clear transaction boundaries ensure the system knows which pieces of data must change together. Idempotency, outbox/inbox, state machines, Sagas, and reconciliation bridge the gaps that arise when workflows cross multiple systems. When these behaviors are tested and owned, services can recover from mid-flight failures while protecting data correctness and business outcomes.
