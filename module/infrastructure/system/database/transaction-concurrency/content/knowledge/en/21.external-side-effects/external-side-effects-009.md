# Distinguishing Intra-Database Concurrency Errors from Cross-System Coordination Errors

An application can fail either when multiple transactions concurrently update data, or when multiple independent services participate in a business workflow. These two groups of issues often appear together, yet their root causes and remedies differ.

**Intra-database concurrency errors** occur when transactions contend over data inside a single DBMS transaction boundary. Examples include lost updates, write skew, deadlocks, lock timeouts, unique violations, or serialization failures. The DBMS can use locks, MVCC, constraints, and isolation levels to coordinate transactions and decide whether to commit or roll back.

**Cross-system coordination errors** occur when a workflow crosses multiple independent commit boundaries—for instance, an application updates an order in a database and then calls a payment gateway, sends a message, or invokes an inventory service. One system may commit successfully while another fails, times out, or never receives the message. A local transaction cannot automatically roll back effects that already occurred in an external service.

Distinguishing the error boundary properly helps you pick the right tool: locks and isolation to protect data inside one database; outbox, inbox, idempotency, sagas, retries, and reconciliation to coordinate independent systems.

## 1. Starting from the Commit Boundary

A database transaction usually groups multiple statements into one atomic unit. If the transaction rolls back, changes belonging to that transaction are not committed. For example, debiting account A and crediting account B in the same database can sit inside a single transaction:

```sql
BEGIN;

UPDATE account
SET balance = balance - 200
WHERE account_id = 1
  AND balance >= 200;

-- Application must verify exactly one row was updated.

UPDATE account
SET balance = balance + 200
WHERE account_id = 2;

-- Application must also verify the destination account exists.

COMMIT;
```

If a step fails a precondition, the application rolls back the transaction so it does not debit without crediting. These statements can still encounter deadlocks or serialization failures when other transactions operate concurrently; the DBMS applies its corresponding concurrency control mechanisms.

However, if the workflow updates an account in database A and calls bank B's API, a `ROLLBACK` in database A cannot automatically undo a transaction already accepted by bank B. The two systems have separate commit states and separate recovery mechanisms.

```text
One database:
  BEGIN
    UPDATE A
    UPDATE B
  COMMIT / ROLLBACK
  -> a single transaction boundary managed by the same DBMS

Two systems:
  COMMIT database A
  call system B API
  -> two independent commit outcomes; only one side may succeed
```

This is the first criterion when classifying an incident: do the failing operations reside inside a single transaction managed by the same DBMS?

## 2. Intra-Database Concurrency Errors

Errors inside one database typically involve transactions, data, locks, versions, or isolation rules.

| Error type | Symptom | Common cause | Initial handling |
|---|---|---|---|
| Lost update | One transaction's change is overwritten by another | Reading the same version and writing without version checks or appropriate locks | Conditional `UPDATE`, version token, or appropriate locking |
| Dirty read | Reading another transaction's uncommitted data | Isolation permits reading uncommitted data | Choose an isolation level protecting business invariants |
| Non-repeatable read | Reading the same row twice yields different values | Another transaction updated/committed between reads | Choose an appropriate isolation level or snapshot |
| Phantom read | Querying the same predicate returns a changed row set | Another transaction inserted/deleted rows matching the predicate | Predicate/range protection or serializable semantics |
| Write skew | Transactions update different rows yet jointly violate a multi-row invariant | Checking a snapshot and locking only the modified row | Constraints, guard row, advisory lock, or `SERIALIZABLE` |
| Deadlock | Transactions form a lock-wait cycle | Acquiring multiple resources in inconsistent orders | Inspect deadlock graph, standardize access order, retry entire transaction |
| Lock timeout | Transaction waits past its time limit | Locks held too long, stalled transactions, or heavy load | Identify blocker, shorten transactions, tune timeout intentionally |
| Serialization failure | DBMS rejects transaction to preserve a valid serial schedule | Read/write dependencies cannot be serialized under chosen isolation | Roll back and retry the entire transaction if safe |
| Constraint violation | Unique, check, or foreign key violated | Two competing operations or invalid data | Treat constraints as guardrails; translate error into business response |
| Optimistic version mismatch | Versioned `UPDATE` affects 0 rows | Entity became stale or was deleted | Reload, merge, or report conflict |

These errors usually leave DBMS evidence: transaction ID, session ID, lock resource, wait type, constraint name, SQLSTATE, execution plan, or optimistic token. Investigation focuses on which transaction read/wrote which resource and why the DBMS blocked or rejected the commit.

### 2.1. Example of an Intra-Database Deadlock

Transaction A locks account row 1 and then requests account 2. Transaction B locks account row 2 and then requests account 1. The two transactions wait on each other in a cycle.

```text
Transaction A                  Transaction B
  holds Account 1                holds Account 2
  waits Account 2                waits Account 1
       \                          /
        +------- deadlock --------+
```

The DBMS may abort one transaction as the victim. The application receives a deadlock error and can perform bounded retries of the entire transaction. Long-term fixes typically standardize account update ordering, shorten lock hold times, or tune queries/indexes based on the deadlock graph.

### 2.2. Example of Write Skew

A department has two doctors on call. Each transaction reads that two doctors are currently on call, then clears the on-call flag for a different doctor. If each locks only the row it modifies, both can commit and leave zero doctors on call.

This is a failure to protect a multi-row invariant. Adding an individual row lock does not necessarily solve it. Protect the read set via `SERIALIZABLE`, a guard row, or an equivalent mechanism; an appropriate constraint can also help if the data model permits.

## 3. Cross-System Coordination Errors

When a workflow spans multiple systems, each system can commit independently. Common errors include:

| Error type | Example | Why is a local transaction insufficient? |
|---|---|---|
| Dual-write failure | DB saved the order, but publishing the message failed | DB commit and broker publish are two independent operations |
| Partial success | Payment succeeded, but updating the order failed | No automatic rollback across two services |
| Ambiguous timeout | Client timed out calling the payment API | Request may have been processed even though the response was lost |
| Duplicate message delivery | Consumer receives the same event multiple times | Broker may redeliver after timeouts or lost ACKs |
| Out-of-order messages | `OrderPaid` arrives before `OrderCreated` | Networks and brokers can delay, retry, or partition messages |
| Dependent service unavailable | Inventory unresponsive after order was created | Each service has independent uptime and recovery |
| Saga compensation failure | Inventory reserved, but refund operation errored | Compensation is a new business action and can also fail |
| Unsynchronized read data | Order screen does not yet show the new payment status | Read models or replicas may update with lag |
| Lease expires while stale worker keeps running | New worker takes the job, but old worker wakes up | A lease cannot force an old process to stop or block the target system without fencing |

In this category, track correlation IDs, event IDs, idempotency keys, workflow states, outbox/inbox records, retry counts, and results from each service. An HTTP timeout does not prove the external operation failed; the response may have been lost after the operation succeeded.

## 4. Dual Write: Classic Example of a Cross-System Boundary

Suppose Order service needs to save an order in its database and then send `OrderCreated` to a broker so Inventory service reserves stock.

### Unsafe Sequence A: DB Commit First, Publish After

```text
1. INSERT order
2. COMMIT database
3. publish OrderCreated
```

If the process dies after step 2 but before step 3, the order exists without an event. Inventory does not know to reserve stock. Retrying the entire request can create duplicate orders without idempotency.

### Unsafe Sequence B: Publish First, DB Commit After

```text
1. publish OrderCreated
2. INSERT order
3. COMMIT database
```

If publishing succeeds but the database rolls back, Inventory may reserve stock for a nonexistent order.

No ordering of two independent operations completely eliminates failure windows. A DB transaction only protects changes inside that DB.

## 5. Transactional Outbox: Bridging Database Commits and Event Emission

A transactional outbox solves the dual-write gap between a database and a broker by writing business changes alongside an outbox record inside the same database transaction.

Example:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'PENDING');

INSERT INTO outbox_event (event_id, aggregate_id, event_type, payload, created_at)
VALUES (
    :event_id,
    :order_id,
    'OrderCreated',
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

If the transaction commits, both the order and the outbox event exist. If it rolls back, neither exists. A separate publisher reads the outbox, dispatches the event to the broker, and marks it sent.

```text
Order service transaction:
  INSERT order
  INSERT outbox event
  COMMIT

Publisher:
  read unsent event
  publish event_id + payload
  mark published
```

The outbox eliminates the "DB committed, but event was never persisted for emission" window. Yet the publisher can still send duplicates if the broker receives the event and the publisher dies before marking `published`. Thus, an outbox generally yields at-least-once emission semantics; consumers need idempotency.

### 5.1. Safe Outbox Claiming

When multiple publishers exist, atomically claim batches of events so two publishers do not process the same row simultaneously. You can use row locks with `SKIP LOCKED`, lease states, or your DBMS's corresponding claim mechanism. Do not keep a DB transaction open while calling the broker; claim quickly, commit, publish, and then record the outcome using a token/lease or conditional status update.

If a publisher dies after sending but before marking success, the lease expires and the event is re-sent. This is why consumers must identify events via a stable ID.

### 5.2. Consumer Inbox and Idempotency

A consumer can record processed events in an inbox table with a unique key:

```sql
CREATE TABLE inbox_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the same transaction as the consumer's business changes:

```text
BEGIN
  INSERT inbox_event(consumer_name, event_id)
  if unique conflict: event already processed, do not reapply
  if insert succeeds:
      apply business changes
COMMIT
ACK message
```

Persisting the inbox and business changes must share the same database transaction. If the consumer commits business changes and dies before ACK, the broker can redeliver the event; the unique key in the inbox recognizes the event was already processed. If you only write the inbox first and change business data in a different transaction, an error between steps can lose the effect.

## 6. Idempotency When Request Outcomes Are Ambiguous

In distributed systems, a timeout does not prove an operation failed. Example:

1. Order service sends a payment request.
2. Payment service processes and records a successful payment.
3. The response is lost on the network.
4. Order service times out and does not know whether payment succeeded.

If it sends a new request with a different ID, the customer could be charged twice. Use a stable **idempotency key** for the same business intent, such as `payment:order-123`.

Payment service stores the key along with its result. When receiving the same key again, it returns the stored result instead of creating a new payment. The same key with a different payload should be rejected or handled per an explicit contract; never silently reuse a key for a different intent.

Idempotency must be enforced where the side effect happens. Storing a key only in Order service without Payment service checking it still allows repeated requests to create new payment transactions.

### Distinguishing Retries from Repeating Effects

Retrying is resending a request after a transient error. Idempotency ensures resending the same intent does not duplicate the effect. The two concepts complement each other:

- Retrying without idempotency can cause duplicates.
- Idempotency without retries can leave work permanently unfinished.
- Bounded retries with a stable idempotency key enable recovery after timeouts without duplicating effects.

## 7. Sagas: Coordinating Workflows Across Multiple Transactions

When a workflow involves multiple services, each step usually commits in that service's database. A **Saga** models the workflow as a sequence of local transactions. If a later step fails, the system runs compensating actions for already-completed steps.

Order placement example:

```text
Create order (Order service)
        |
        v
Reserve inventory (Inventory service)
        |
        v
Authorize payment (Payment service)
        |
        v
Confirm order (Order service)
```

If Payment fails after Inventory reserved stock, the saga can run `Release inventory` and transition the order to `CANCELLED` or `PAYMENT_FAILED`.

```text
Create order
     |
     v
Reserve inventory
     |
     v
Authorize payment -- fails
     |
     v
Release inventory (compensation)
     |
     v
Mark order as failed
```

### 7.1. Compensation Is Not a Database Rollback

A rollback erases uncommitted changes inside a local transaction. Compensation is a new business action executed after a prior step has already committed.

Examples:

- `Reserve inventory` committed; compensation is `Release inventory`.
- `Charge payment` completed; compensation may be `Refund payment`.
- `Send notification` was sent; usually an email already delivered cannot be recalled; a correction notice can be sent.

Compensation does not necessarily physically reverse every effect. Refunds can take time, get rejected, or incur fees. Hence, sagas need intermediate states, compensation retries, timeouts, and operational procedures when compensation fails.

### 7.2. Orchestration and Choreography

| Style | How it works | Pros | Trade-offs |
|---|---|---|---|
| Orchestration | A coordinator directs the next step and compensations | Clear overall state, easy progress tracking | Coordinator must be durable and not become a single point of failure |
| Choreography | Services emit/consume events and trigger subsequent steps | Reduces dependency on a central coordinator | Distributed business flow, harder to observe event chains and cycles |

Whichever style you choose, saga state must be durably persisted. Do not hold progress solely in the memory of an in-flight request; a process restart must never lose track of committed steps or pending compensations.

## 8. Distributed Transactions and Two-Phase Commit

Some technologies support distributed transactions such as XA/Two-Phase Commit (2PC). A coordinator asks participants to prepare to commit, then decides globally to commit or roll back.

```text
Phase 1: PREPARE
  Coordinator -> DB A: prepare
  Coordinator -> DB B: prepare
  Participants hold resources and record prepared state

Phase 2: DECISION
  If all prepares succeed: decide COMMIT
  If any participant fails: decide ROLLBACK
```

2PC can provide atomic commit across participants supporting the protocol, with costs and limits:

- Participants can hold locks/resources while waiting for the decision.
- Coordinator or network failures can leave transactions in an in-doubt state.
- Every participant must support the protocol and be properly configured.
- You cannot turn an arbitrary HTTP API, email server, or external system into an XA participant merely by calling it inside a transaction.
- Operations and recovery are more complex than local transactions.

Therefore, 2PC fits certain systems with explicit distributed transaction infrastructure support. For long microservice workflows, multiple external side effects, or requirements to keep operating when a service temporarily disconnects, sagas/outbox/idempotency are usually more suitable.

## 9. Why Should You Not Hold a Database Transaction Open While Calling External Services?

A failure-prone pattern:

```java
@Transactional
public void placeOrder(OrderRequest request) {
    Order order = orderRepository.save(createOrder(request));

    paymentClient.charge(request.paymentDetails());

    order.markPaid();
}
```

In this example, the DB transaction can hold locks and connections for the entire duration waiting on the Payment API. If the API is slow or times out:

- The transaction holds locks longer, increasing lock waits and deadlocks in the database.
- The connection pool is occupied during network waits.
- Payment may have succeeded even though the application received a timeout.
- A database rollback does not undo the charge at the Payment service.

A better design separates boundaries:

1. A short transaction creates the order in `PENDING` state and writes an outbox event/command.
2. A publisher sends the payment request with an idempotency key.
3. Payment service processes and emits the outcome.
4. A consumer updates the order status in a local transaction.
5. On failure, the saga runs compensation or transitions to an attention-required state.

This shortens database resource hold times and clarifies workflow state. It does not eliminate latency or partial failure; instead, the system persists state so it can resume and recover.

## 10. Distinguishing Errors by Evidence and Observation Point

When encountering an error, determine where it occurred and which boundaries had already committed.

| Evidence | Points toward intra-database error | Points toward cross-system coordination error |
|---|---|---|
| SQLSTATE, unique/check/FK violation | Yes | May be a local error inside one participant |
| Deadlock graph, lock wait, blocker session | Yes | Can occur inside one service, but does not describe the whole saga |
| Serialization failure / optimistic lock exception | Yes | One local transaction step of the workflow was rejected |
| HTTP timeout or connection reset calling a service | Not directly | Yes; remote outcome may be undetermined |
| Message redelivery, duplicate event ID | Not directly | Yes |
| Unpublished outbox event | Local DB may have committed | Yes; inspect publisher/broker |
| Saga waiting on compensation | Not a DB deadlock | Yes; a business step or compensation is incomplete |
| Replica / read model lag | Not necessarily a transaction error | May be sync/eventual consistency lag |

Do not draw conclusions from a single log line. For instance, a unique violation in a consumer might be a symptom of a redelivered event; the root cause lies in message delivery semantics or idempotency rather than a broken index.

### 10.1. Identifiers for Linking Logs

A cross-system workflow needs different IDs for different purposes:

- `request_id`: a single API call from a client.
- `correlation_id`: identifier spanning an entire business workflow.
- `causation_id`: the event or command that directly caused the current event.
- `event_id`: unique identifier of a message.
- `idempotency_key`: stable identifier of an intent that may be re-sent.
- `transaction_id`: identifier of a local transaction inside a database.
- `saga_id`/`workflow_id`: identifier of a multi-step process.

Do not use one ID to replace all others. A single request can spawn multiple transactions, a transaction can write multiple events, and an event can be handled by multiple consumers. Structured logs should carry correlation IDs along with the relevant event/transaction IDs to link steps together.

## 11. Decision Matrix: Which Tool to Use?

| Problem to solve | Suitable tool to consider | Insufficient on its own |
|---|---|---|
| Two transactions updating the same row | Version check, atomic `UPDATE`, row lock | UI-only checks |
| Multiple transactions creating the same business key | `UNIQUE` constraint, `UPSERT` | Unprotected `SELECT` then `INSERT` |
| Deadlock inside one DB | Deadlock graph, consistent lock order, retries | Broker idempotency key |
| Multi-row invariant | `SERIALIZABLE`, guard row, predicate/range protection, appropriate constraint | Version token on a single isolated row |
| DB commit and event publish must be recorded together | Transactional outbox | Two independent DB commit and broker publish calls |
| Consumer may receive messages multiple times | Inbox / unique event ID, idempotent handler | ACKing after processing without storing dedup state |
| Remote API timeout with unknown outcome | Idempotency key and status lookup | Retrying with a new key |
| Multi-service workflow needing compensation | Saga with durable state and compensation | Local DB rollback |
| Atomic commit across XA-capable DBs needed | 2PC/XA if infrastructure fits | Calling HTTP APIs inside `@Transactional` |
| Worker can crash mid-job | Leases, heartbeats, fencing, and idempotency | A `PROCESSING` column with no expiry |

## 12. Comprehensive Example: Ordering, Inventory Reservation, and Payment

Suppose a customer orders a product. The workflow spans Order service, Inventory service, and Payment service. Each service owns its own database.

### Business States

| Component | Example states |
|---|---|
| Order | `PENDING`, `CONFIRMED`, `CANCELLED`, `PAYMENT_FAILED` |
| Inventory reservation | `NOT_RESERVED`, `RESERVED`, `RELEASED`, `COMMITTED` |
| Payment | `NOT_REQUESTED`, `AUTHORIZED`, `CAPTURED`, `REFUNDED`, `FAILED` |

### Happy Path

1. Order service creates a `PENDING` order and an `OrderCreated` outbox event in the same transaction.
2. Inventory receives the event with inbox/idempotency, reserves stock, and emits `InventoryReserved`.
3. Order workflow receives `InventoryReserved` and sends a payment authorization command with stable key `payment:order-123`.
4. Payment service processes idempotently and emits `PaymentAuthorized`.
5. Order service receives the event and updates the order to `CONFIRMED` in a local transaction.
6. Inventory receives a commit-reservation command if the business requires a final confirmation step.

### Failure Path

If Payment fails after Inventory already reserved stock:

1. The Saga records `PaymentFailed`.
2. Order transitions to `PAYMENT_FAILED` or `CANCELLED` per rules.
3. The Saga emits `ReleaseInventory`.
4. Inventory idempotently releases the reservation and emits the outcome.
5. If release fails transiently, the saga retries; if errors persist, route to an error queue and alert operations.

Each step is a local transaction. There is no single database transaction spanning all three services. The system reaches a final business state through events, idempotency, retries, and compensation.

### What If the Payment Response Times Out?

Order service must not create a new payment request with a different key. It should query status by the idempotency key or resend with the same key. Payment service must return the previously stored result if the earlier request succeeded.

### What If a Consumer Processes an Event Twice?

The consumer uses `(consumer_name, event_id)` as a unique key in the inbox. Applying business changes and writing the inbox in the same transaction ensures an already-processed event is not reapplied when the broker redelivers.

## 13. Reconciliation: Detecting and Repairing Remaining Drift

Outbox, inbox, idempotency, and sagas reduce risk, yet do not make all failures vanish. Misconfigured messages, prolonged compensation errors, stale data from external systems, or code bugs can still occur.

**Reconciliation** is a periodic comparison across data sources to detect inconsistent states and generate controlled repair tasks.

Examples:

- Order `PENDING` too long while Payment is already `AUTHORIZED`.
- Payment `CAPTURED` while Order remains `PAYMENT_FAILED`.
- Inventory reservation exists while the order is already `CANCELLED`.
- Outbox event unpublished past a time threshold.
- Saga started compensation but has no result after multiple attempts.

Reconciliation should:

1. Define cross-system invariants and the authoritative source for each state.
2. Find mismatched records by correlation ID / order ID / event ID.
3. Separate mismatches that can auto-heal from those requiring human review.
4. Generate idempotent, audited, retry-bounded repair commands.
5. Record reconciliation outcomes so repairs do not repeat and cause new side effects.

Do not directly patch one side's state merely to make two screens look alike. Understand which events occurred and which compensating actions are valid under business rules.

## 14. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Assuming `@Transactional` covers external APIs | DB rolls back while external service stays committed | Use sagas/outbox/idempotency, or XA if all participants truly support it |
| Keeping transactions open during slow API calls | Holds locks and connections, increases lock waits | Split transactions into short local steps |
| Committing DB then publishing message separately | Events can be lost when processes crash | Write outbox inside the same DB transaction |
| Publishing before committing DB | Consumers may act on uncommitted data | Outbox or supported distributed transactions |
| Consumer assuming messages arrive once | Side effects duplicate on redelivery | Inbox, unique event IDs, and idempotent handlers |
| Retrying APIs with a new idempotency key | May trigger new side effects even if prior request succeeded | Use a stable key per business intent |
| Calling compensation once and ignoring errors | Saga state gets stuck | Persist state, retry compensation, and alert |
| Treating timeouts as definite failures | May repeat an already-successful side effect | Query outcomes or resend with the same idempotency key |
| Using distributed locks instead of transactions | Grants execution exclusivity, yet systems still commit independently | Combine leases/fencing with workflows and idempotency |
| Having no reconciliation | Drift persists undetected for a long time | Reconcile periodically with defined repair procedures |

## 15. Incident Triage Procedure

When a business workflow fails, answer in order:

1. **Which boundary is failing?** A single transaction inside one DB, or multiple services/databases/brokers?
2. **Where did commits happen?** Determine for each participant whether it committed, rolled back, timed out, or has an unknown outcome.
3. **Is there a specific transaction error?** Read SQLSTATE, constraints, deadlock graphs, lock waits, serialization failures, or optimistic version mismatches.
4. **Is there a communication error?** Check timeouts, retries, broker redeliveries, event order, and lost responses.
5. **Could duplicates have occurred?** Check idempotency keys, event IDs, inboxes, and unique constraints.
6. **What is the current workflow state?** Inspect saga state, pending outbox rows, reservations, and payment status.
7. **Is a compensation pending?** Check retry count, last error, and next step.
8. **Does data need repair or just a retry?** Retry only transient errors; use reconciliation/compensation for partially committed states.
9. **How do you prove it is fixed?** Verify local invariants, cross-system invariants, duplicate rates, event lag, and workflow age.

An incident can involve both categories. For example, Inventory consumer hits a database deadlock while processing `OrderCreated`, and then the broker redelivers the event. The deadlock is a local Inventory DB error, whereas redelivery is cross-system message coordination. You need local transaction retries while ensuring the consumer is idempotent so repeated deliveries do not reserve stock twice.

## 16. Design Principles

- Use database transactions to protect changes within the same DB boundary.
- Write down invariants before choosing isolation levels, locks, or retry policies.
- Use constraints and atomic DML whenever rules can be enforced directly.
- Keep transactions short; avoid waiting on networks or users while holding locks.
- For DB commits plus event emission, use a transactional outbox.
- For consumers that may receive messages again, use an inbox or idempotent handlers.
- For remote requests with unknown outcomes, use stable idempotency keys and status lookup capabilities.
- For multi-service workflows, use sagas and compensations with durable state.
- Use leases/fencing to guard against stale workers; a lease alone does not stop an old process.
- Implement bounded retries, backoff, dead-lettering, and reconciliation.
- Use correlation IDs and event/transaction IDs to link evidence across the workflow.

Intra-database concurrency control protects competing transactions over shared data and a single commit boundary. Cross-system coordination handles business steps that can succeed or fail independently. A reliable application needs both layers: transactions, constraints, and isolation within each database; outbox, inbox, idempotency, sagas, and reconciliation across systems. Identifying exactly where commits occur and where failures arise is the decisive step in choosing the right recovery mechanism.
