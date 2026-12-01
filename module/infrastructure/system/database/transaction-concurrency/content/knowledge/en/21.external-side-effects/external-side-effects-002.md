# Risks of Calling External Services Before or After COMMIT

A database transaction can update multiple tables and commit them as an atomic unit. However, when a business workflow must also call an external API, send an email, publish a message, or ask another system to perform an action, the database's atomicity boundary does not automatically extend to that system.

The timing of the external service call creates two groups of risks:

- **Calling before `COMMIT`:** the external service may have already executed the side effect while the database transaction later rolls back. The external system has changed, but the database did not record the corresponding change.
- **Calling after `COMMIT`:** the database has saved successfully, but the process may crash or the external service call may fail before the notification is sent. The database changed state, yet the external system is unaware.

This is the dual-write problem: a business operation needs to write to two independent systems without a single shared atomic transaction. To handle it properly, you must define clearly what must be committed together, how to retry on failure, how to prevent duplicate processing, and how to recover when the outcome of a call is ambiguous.

## 1. The Boundary of a Database Transaction

Suppose an application creates an order. In the database, it needs to write:

- An `orders` row with status `CREATED`.
- `order_item` rows.
- A payment record or payment request.

Then the application must call a shipping service to generate a shipping label or call a payment service to capture funds. A database can guarantee atomicity only for changes within the transaction it manages. It cannot automatically roll back a sent email, funds captured by a payment gateway, or an order accepted by a shipping system.

```text
Database transaction:
  BEGIN
    INSERT orders
    INSERT order_items
    UPDATE inventory
  COMMIT

External systems:
  Payment API
  Shipping API
  Email provider
  Message broker
```

If the application calls an external service between `BEGIN` and `COMMIT`, the two systems can end up in divergent states. If it calls after `COMMIT`, there is still a window between the database commit and the external service receiving the notification.

A successful HTTP call also does not mean the entire business operation is complete. It only indicates the server returned a result according to the API protocol. The application must still account for business states, timeouts, retries, duplicate responses, and looking up outcomes after a connection drop.

## 2. Risks of Calling an External Service Before COMMIT

Error-prone pattern:

```text
BEGIN
  update order data
  call Payment API to capture funds
  record payment_id in the database
COMMIT
```

Suppose the Payment API successfully captures funds, but the database `COMMIT` fails due to a deadlock, constraint violation, connection loss, or process termination. The payment service retains the charge transaction, while the database rolls back all application changes.

### 2.1. Side Effect Already Occurred, but Transaction Rolls Back

Example:

```text
T1: BEGIN
T1: UPDATE orders SET status = 'PAYMENT_PENDING'
T1: call Payment API -> 500,000 VND captured successfully
T1: INSERT payment_record -> error
T1: ROLLBACK

Result:
  Database: order has no committed payment_record
  Payment: 500,000 VND has been charged
```

A database rollback cannot automatically refund the charge at the Payment API. The application must have a compensating operation or reconciliation workflow to find and handle the successful charge.

### 2.2. External Transaction Observes an Unconfirmed Intent

While the database transaction has not committed, the new business state may not yet be visible to other transactions. Nevertheless, the external service has received the request and may execute the side effect immediately. If the database rolls back, the external system acts on an intent that no longer exists in the committed database state.

This is especially dangerous when the external service sends a callback or webhook back to the application before the original transaction commits. The callback may fail to find the corresponding record or may read stale state. Callback handling needs pending states, retries, or a correlation mechanism so it does not depend on an open transaction.

### 2.3. Holding Database Locks While Waiting on the Network

Network calls have unpredictable latency. A Payment API might respond in tens of milliseconds, or it might take several seconds or time out. If you call it while the transaction is still holding row locks or range locks:

- Other transactions must wait longer to update the same data.
- Lock waits and deadlocks can increase.
- Connections and transaction resources are tied up while the application is not executing SQL.
- When the external service slows down, database throughput can drop sharply.
- HTTP timeouts and transaction timeouts may be out of sync; the application might roll back while the external service is still processing.

A database transaction should enclose the reads/writes that require atomicity within the database. Do not keep a transaction open merely waiting for an independent service to respond, unless using a distributed protocol explicitly designed for that purpose.

### 2.4. Timeouts Do Not Tell You What the External Service Did

If the client times out when calling the Payment API, there are at least two possibilities:

1. The request never reached the server, or the server did not perform the side effect.
2. The server captured the payment, but the response was lost or arrived too late.

If the application treats every timeout as a definite failure, it may fail to record a charge that actually occurred. If it retries with a new request, it may charge twice. A stable idempotency key and a status lookup API by key or transaction ID are needed to resolve ambiguous outcomes.

## 3. Risks of Calling an External Service After COMMIT

Calling after commit lets the database finish the transaction before the application triggers external side effects. However, the following naive pattern still has a failure gap:

```text
BEGIN
  INSERT order
  UPDATE inventory
COMMIT

call Shipping API to create shipment
```

The database has committed, but the process can stop after `COMMIT` and before calling the Shipping API. The order exists and inventory has decreased, yet no shipment has been created.

### 3.1. Process Crashes Between COMMIT and the External Call

```text
1. Database commits the order successfully.
2. Process is killed or the server restarts.
3. The Shipping API call has not been sent.
4. No database transaction can roll back the already committed order.
```

If the application relies solely on an in-memory `afterCommit` callback to call the API, that callback can be lost when the process dies. A post-commit callback helps prevent side effects before commit, but it does not automatically create a durable job that survives a restart.

### 3.2. External Service Fails After Database Commit

Even if the process stays alive, the Shipping API can return a 503 error, time out, reject the request, or be temporarily down. At that moment the database already has the order, while the system has no shipment. Without persisting a state indicating pending work, the application can drop the task.

States should be modeled explicitly, for example:

| Order status | Shipment status | Meaning |
|---|---|---|
| `CREATED` | `PENDING` | Order committed; shipment creation request waiting to be sent |
| `CREATED` | `SUBMITTED` | Request sent and awaiting outcome |
| `CREATED` | `CONFIRMED` | Shipping service confirmed the shipment |
| `CREATED` | `RETRY` | Dispatch failed transiently; needs retry |
| `CANCELLED` | `NOT_REQUIRED` | Order cancelled per business rules |

The `PENDING` state must be durably stored in the database. A worker can find pending jobs and resend them once the system recovers.

### 3.3. External Service Succeeds, but Response Is Lost

After commit, the application calls the external service. The server executes successfully, but the response is lost. The application does not know whether the request succeeded and may resend it.

```text
Application -> Shipping API: create shipment
Shipping API: creates shipment S-100 successfully
Shipping API -> Application: response lost
Application: timeout, retry
Shipping API: may create shipment S-101 if there is no deduplication
```

If the API does not support idempotency or lookup by request code, retries can create multiple shipments for the same order. Sending after commit eliminates the risk of database rollback after an external side effect, but you still must handle duplicate delivery and ambiguous outcomes.

## 4. Comparing Calls Before and After COMMIT

| Call timing | Primary risk | Potential consequence |
|---|---|---|
| Before COMMIT | External service succeeds, database transaction rolls back | External side effect exists without a corresponding database record |
| Before COMMIT | Holding locks while waiting on network | Lock waits, deadlocks, long-held connections |
| Before COMMIT | Ambiguous timeout outcome | Retry may duplicate side effects; rollback may not reverse the side effect |
| After COMMIT | Process crashes before calling external service | Database changed, but external service was never notified |
| After COMMIT | External service has transient error | Work must be persisted and retried durably |
| After COMMIT | Response lost after external service succeeded | Retry may execute the side effect a second time |
| After COMMIT | In-memory callback lost on restart | No mechanism to automatically recover committed work |

No simple call ordering automatically creates an atomic transaction across two systems. You need a design that records intent durably, retries safely, and handles duplicate outcomes.

## 5. Transactional Outbox: Writing Send Intent in the Same Transaction

The **transactional outbox** bridges the gap between database commit and sending notifications. The application writes business data and an outbox record inside the same database transaction. A separate worker reads the outbox and dispatches the notification to a broker or external service.

If the transaction rolls back, both the business data and the outbox record roll back. If the transaction commits, both exist. Thus, even if the process dies immediately after commit, a worker can still find the outbox record and continue sending.

```text
Application
   |
   v
BEGIN DATABASE TRANSACTION
   - create order
   - update inventory
   - INSERT outbox_event
COMMIT
   |
   v
Outbox worker reads committed event
   |
   v
Send event to broker / external API
   |
   v
Mark event as sent or save retry state
```

### 5.1. Illustrative Outbox Schema

```sql
CREATE TABLE outbox_event (
    event_id       VARCHAR(100) PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id   VARCHAR(100) NOT NULL,
    event_type     VARCHAR(120) NOT NULL,
    aggregate_seq  BIGINT,
    payload        TEXT NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP,
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    last_error     TEXT
);

CREATE INDEX ix_outbox_pending
    ON outbox_event (published_at, next_attempt_at, created_at);
```

Columns and data types are general examples; real systems may add `status`, `locked_until`, `worker_id`, a partition key, or use a JSON type. `event_id` is a stable identifier so consumers can prevent duplicate processing. `aggregate_id` identifies the business entity; `aggregate_seq` can be used to maintain event ordering for the same aggregate.

### 5.2. Writing the Outbox Alongside Business Data

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status, created_at)
VALUES (:order_id, :customer_id, 'CREATED', CURRENT_TIMESTAMP);

UPDATE inventory
SET available_qty = available_qty - :quantity
WHERE product_id = :product_id
  AND available_qty >= :quantity;

-- Application verifies exactly 1 row was updated; otherwise ROLLBACK.

INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id,
    event_type, aggregate_seq, payload, created_at
)
VALUES (
    :event_id, 'Order', :order_id,
    'OrderCreated', :sequence, :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

The outbox insert is in the same transaction as `orders` and `inventory`. If the inventory update fails, the transaction rolls back so no `OrderCreated` event is mistakenly emitted. If the commit succeeds, the outbox record is durable and can be processed by a worker afterward.

### 5.3. Worker Dispatching Events

A worker can fetch unsent events, send them to the broker, and mark them as sent. Pseudocode:

```text
loop:
    events = claim_pending_events(batch_size)

    for event in events:
        try:
            publish(event.event_id, event.payload)
            mark_published(event.event_id)
        catch transient_error:
            schedule_retry(event.event_id, backoff)
```

Claiming events must be safe when multiple workers are running. You can use row locks like `FOR UPDATE SKIP LOCKED`, per-event leases, or an atomic claim mechanism suitable for your DBMS. Two workers should not process the same pending row without coordination.

Important: publishing an event and marking `published_at` are typically not inside the same atomic transaction with the broker. If the broker receives the event and the worker crashes before marking it published, another worker will resend the event. Therefore, a transactional outbox usually provides **at-least-once delivery**; consumers must be idempotent.

## 6. Why Can an Outbox Still Send Duplicates?

Consider the sequence:

```text
1. Worker reads event E-10.
2. Worker publishes E-10 to the broker.
3. Broker acknowledges receipt.
4. Worker crashes before updating published_at.
5. New worker reads E-10 because it is still considered pending.
6. New worker publishes E-10 again.
```

There was no error in the business transaction: the order and outbox committed properly. Duplicate delivery occurs because the database and the broker do not share a single atomic commit. Instead of trying to eliminate every possibility of duplicate delivery, systems are usually designed so consumers handle duplicates safely.

If the broker supports producer idempotence or transactions, that feature can reduce duplicates within the scope of the broker and producer session. However, it does not automatically make side effects in downstream databases or services end-to-end exactly-once.

## 7. Inbox and Idempotent Consumers

A consumer should store processed event IDs with a unique constraint. Recording the event and updating business data must happen in the same consumer transaction.

```sql
CREATE TABLE inbox_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing flow:

```text
BEGIN CONSUMER TRANSACTION
  attempt INSERT inbox_message(consumer_name, event_id)

  if insert succeeds:
      apply business changes
      COMMIT
      ACK message

  if event_id already exists:
      do not apply side effect again
      COMMIT / finish processing
      ACK message
```

PostgreSQL example:

```sql
BEGIN;

INSERT INTO inbox_message (consumer_name, event_id, processed_at)
VALUES (:consumer, :event_id, CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;

-- If RETURNING yields a row, apply business changes.
-- If no row is returned, the event was already processed; skip duplicate change.

COMMIT;
```

The consumer acknowledges the message only after the database transaction commits. If the consumer crashes before commit, the inbox record and business changes roll back together, and the message can be redelivered. If it crashes after commit but before ack, the message is redelivered, yet the unique key in the inbox causes the consumer to skip the second side effect.

Idempotency must cover all side effects the consumer performs. If the consumer updates a database and then calls another API, writing to the inbox in the same database does not protect that API; the consumer may need its own outbox or an idempotency key on the target API.

## 8. Idempotency Keys When Calling External APIs

When an API can execute side effects such as charging money, creating a shipment, or issuing a refund request, the client should send a stable idempotency key for the same business intent.

Example:

```http
POST /payments
Idempotency-Key: payment-for-order-123
Content-Type: application/json

{
  "orderId": "123",
  "amount": "500000",
  "currency": "VND"
}
```

If the request times out and the application resends the same key with the same payload, the external service can return the result of the first execution instead of charging twice. The key must be derived from a stable business identifier, not by generating a new UUID on each retry.

A well-designed idempotent API typically:

- Stores the key alongside the request's result or status.
- Ensures only one business operation is executed per key.
- Returns the prior result when receiving the same key with a matching payload.
- Rejects requests if the same key is reused with a different payload.
- Retains keys long enough to cover the client's retry and reconciliation window.
- Provides a status lookup API if a request can remain in an undetermined processing state.

An idempotency key does not by itself enforce ordering between two requests with different keys. If two commands modify the same entity in a mandatory order, you need versions, sequences, conditional updates, or a separate coordination mechanism.

## 9. Post-COMMIT Callbacks Are Not the Same as a Transactional Outbox

Many frameworks provide hooks such as `afterCommit`, transaction synchronization, or callbacks that run after a transaction commits. These hooks are useful for avoiding external calls before commit, but if the callback exists only in process memory, it does not survive a crash.

```text
BEGIN
  write order
  register in-memory afterCommit callback
COMMIT
  process crashes before callback

Result: order committed, callback lost.
```

A transactional outbox writes an event row to the database inside the transaction. A worker can find that row again after a restart. Therefore:

| Mechanism | When does it run? | Durable across process crash after commit? |
|---|---|---|
| Call API before commit | Inside transaction | Does not protect side effect from rollback |
| In-memory `afterCommit` callback | After commit | No, if the process dies before the callback |
| Transactional outbox | Event written before commit; worker sends after commit | Yes, because the event resides in the committed database |
| Separate job queue enqueued after commit | After commit | Has a gap if the process dies before enqueueing |

If a job queue uses the same database and the enqueue record is written inside the same transaction as business data, it is essentially a form of outbox. If the queue lives in a different system, enqueueing after commit still has a dual-write gap unless backed by a reliable integration protocol.

## 10. Sagas and Compensating Actions

A transactional outbox ensures notifications are persisted with the local transaction. However, if a business process spans multiple independent services—each with its own transaction—you cannot roll everything back with a single SQL command.

A **saga** breaks the workflow into local transaction steps. Each step can have a compensating action to bring the business back to an acceptable state when a subsequent step fails.

Order placement example:

| Step | Local action | Possible compensating action |
|---|---|---|
| 1 | Reserve inventory | Cancel reservation, return inventory |
| 2 | Capture or authorize payment | Void authorization or refund if already captured |
| 3 | Create shipment | Cancel shipment if carrier permits |
| 4 | Confirm order | Transition status to `CANCELLED` or `COMPENSATION_REQUIRED` |

A saga can run via orchestration (a coordinator manages steps) or choreography (services react to events). Every step needs durable state, timeouts, retries, idempotency, and the ability to resume after a restart.

Compensation is not a perfect physical rollback. If an email was sent, you cannot make the recipient forget it. If a payment was captured, the compensating action is typically creating a new refund with its own history and timestamp. Hence, the final state may be `COMPENSATED` or `MANUAL_REVIEW`, rather than appearing as if nothing ever happened.

## 11. When to Use Two-Phase Commit?

Two-phase commit (2PC) is a protocol for coordinating transactions across multiple resource managers that support XA or distributed transactions. A coordinator asks participants to prepare first; if all are ready, the coordinator decides to commit, otherwise to roll back.

```text
Coordinator       Database A       Database B
     |                 |                |
     |---- PREPARE --->|                |
     |---------------- PREPARE ------->|
     |<--- READY ------|                |
     |<---------------- READY ---------|
     |                                  |
     |---- COMMIT ---->|                |
     |---------------- COMMIT -------->|
```

2PC can guarantee an atomic commit across resource managers that properly participate in the protocol. However:

- Typical HTTP services, email providers, or payment APIs are not XA participants.
- Participants may hold prepared transactions and locks while waiting for the coordinator's decision.
- Coordinator or network failures can leave participants in an in-doubt state.
- Operations, timeouts, recovery logs, and distributed transaction configuration are complex.
- Round-trip overhead and resource hold times can reduce scalability.

Therefore, do not default to 2PC for every HTTP call. It fits when the resource managers genuinely support distributed transactions and the atomic commit requirement is strong enough to justify the operational cost. For external APIs that do not support 2PC, outbox, idempotency, and sagas are usually more appropriate.

## 12. Handling Ambiguous COMMIT Outcomes

A tricky case is when the application sends `COMMIT` and then loses the connection before receiving the response. You cannot conclude the transaction rolled back just because the client received an exception. The database may have committed successfully while the response was lost.

If the application calls an external service immediately afterward, it might trigger a side effect for a transaction that did not actually commit, or skip a side effect for a transaction that did commit.

How to handle it:

1. Attach a stable request ID or idempotency key to the business record.
2. When the commit outcome is unknown, open a new connection/transaction and query the state by that key.
3. If the transaction committed, continue from the persisted state or let the outbox worker process it.
4. If no committed record exists, reprocess according to business rules using the same key.
5. If the state cannot yet be determined because the database is recovering or unreachable, keep the state pending and retry the lookup; do not create a new business request with a different key.

An outbox simplifies this: the application does not need to guess whether a post-commit callback ran. If the commit succeeded, the outbox event exists; if it rolled back, the event does not exist. The worker relies on that durable state to proceed.

## 13. Designing Retries and Backoff

Errors from calling external services are typically categorized as:

| Error type | Generally appropriate action |
|---|---|
| Timeout or connection drop | Outcome may be unknown; retry with the same idempotency key or query status |
| HTTP 429 / rate limit | Honor `Retry-After` if present, apply backoff |
| Transient HTTP 5xx | Bounded retries with the same request identity |
| HTTP 4xx due to invalid data | Usually do not retry automatically; transition to business error state |
| Authentication/authorization failure | Fix configuration or credentials; avoid continuous retries |
| Serialization/deadlock in consumer database | Retry the entire local transaction per policy |
| Business-level rejection | Record the outcome and transition the saga/state machine down the appropriate branch |

Exponential backoff with jitter helps avoid many workers retrying at the same time:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

There must be a limit on retry attempts or retry duration, after which the item moves to a dead-letter queue, an intervention-required state, or a reconciliation workflow. Do not retry a permanent data error indefinitely.

Every retry must preserve the same idempotency key and event ID. Generating a new key on each attempt destroys the ability to recognize that it represents the same business intent.

## 14. Preserving Event Order and Preventing Stale Events from Overwriting Newer Ones

The outbox can contain multiple events for the same aggregate, such as `OrderCreated`, `PaymentAuthorized`, and `OrderCancelled`. If workers dispatch them out of order, a consumer may receive `OrderCancelled` before `PaymentAuthorized`.

When ordering matters:

- Assign a monotonically increasing sequence per aggregate.
- Send events for the same aggregate to the same broker partition/key if the broker guarantees per-partition ordering.
- Have the consumer check the sequence/version and reject or defer late out-of-order events.
- Do not process events for the same aggregate concurrently if the business requires sequential execution.
- Design conditional state transitions, such as allowing `PENDING -> AUTHORIZED` only when the current version matches.

Example versioned state update:

```sql
UPDATE order_projection
SET status = :new_status,
    last_event_seq = :event_seq
WHERE order_id = :order_id
  AND last_event_seq = :event_seq - 1;
```

If zero rows are updated, the event may be a duplicate, out of order, or the projection may be missing a prior event. The consumer must classify and handle each case instead of ignoring all failures uniformly.

## 15. Choosing Patterns by Requirement

| Requirement | Suitable approach |
|---|---|
| Updating only multiple tables in the same database | A single database transaction |
| Sending events after data commits, without losing notifications | Transactional outbox |
| Consumer may receive events multiple times | Inbox table / unique event ID and idempotent processing |
| Calling a payment API that may time out and retry | Idempotency key, status lookup, and reconciliation |
| Workflow across multiple services with local transactions | Saga with state machine and compensating actions |
| Multiple databases/resource managers supporting XA needing atomic commit | Consider 2PC with an operations/recovery plan |
| Simply running a post-commit callback in a simple app | `afterCommit` can be useful, but does not replace an outbox if crash recovery is needed |

No single pattern solves every problem. Choose based on data-loss tolerance, duplicate tolerance, completion latency, compensability, and the level of coordination supported by participating systems.

## 16. Common Mistakes

**Calling an API before commit because you want "everything in one transaction."** An external API does not automatically join a database transaction. It can succeed even if the database rolls back.

**Calling an API after commit and assuming there is no longer any risk.** The process can die before the call; the API can fail, or the response can be lost after the side effect has already occurred.

**Using `afterCommit` instead of an outbox for critical workflows.** In-memory callbacks do not survive a crash after commit.

**Writing to the outbox after commit in a separate transaction.** A gap still exists between the business commit and writing the event. The outbox must be written in the same transaction as the business data.

**Assuming an outbox guarantees exactly-once delivery.** A relay can publish successfully and crash before marking sent; the event can be re-sent. Consumers need idempotency.

**Generating a new idempotency key on every retry.** The external service will treat them as distinct requests and may repeat the side effect.

**Marking an event as sent before publishing.** If the process dies after marking it but before the broker receives it, the event can be lost. Accept at-least-once delivery and handle duplicates.

**Acking the queue before the local transaction commits.** If the consumer crashes after acking but before committing, the message can be lost while the side effect has not been saved.

**Keeping a database transaction open while waiting on HTTP.** This prolongs lock and connection hold times, increasing contention and timeout risk.

**Treating compensation as if it were a rollback.** Refunding, cancelling a shipment, or sending a correction notice are new actions that can fail and must be tracked like a saga step.

## 17. How to Audit an Integration Flow

When reviewing code that creates data and then calls an external service, trace these questions:

1. Where does the database transaction begin and end?
2. Which changes must commit together inside the database?
3. Does the external service call run before or after commit?
4. If the process dies immediately after commit, is the notification task still durably persisted?
5. If the API succeeds but the response is lost, will a retry cause a duplicate side effect?
6. Is the idempotency key stable across all retries and supported by the target service?
7. Is the outbox record written in the same transaction as the business data?
8. Does the relay handle multiple workers, claim leases, retries, and dead-lettering?
9. Does the consumer have an inbox / unique event ID and commit side effects alongside the inbox record?
10. Do events need ordering per aggregate or version?
11. Does a multi-service workflow have an explicit state machine and compensation?
12. How are ambiguous COMMIT outcomes looked up by request ID / idempotency key?
13. Are there dashboards for pending age, retry count, dead-letter count, duplicates, and compensation failures?

A helpful fault-injection test is intentionally stopping the process at these points: after external success but before database commit; immediately after database commit but before publish; after publish but before marking sent; after consumer commit but before ack. Each point must have a deterministic recovery outcome and must not produce unintended business side effects.

## 18. Conclusion

Calling an external service before `COMMIT` can produce side effects that the database cannot roll back, while holding locks during network waits. Calling after `COMMIT` avoids running external services before local data is confirmed, yet still leaves a gap if the process crashes or the API fails before receiving notification.

For integrations requiring reliability, write business data and the outbox event in the same transaction; have a worker dispatch events after commit; have consumers use an inbox or idempotency key to handle duplicates; and pass the same idempotency key to external APIs across all retries. When a workflow spans multiple services with their own state, use sagas and compensating actions. 2PC is suitable only when participants support distributed transactions and the system accepts its operational overhead.

The practical goal is not assuming the network never fails or that messages arrive strictly once. The goal is to persist the intent to execute, be able to retry after failures, recognize duplicate requests, and bring the entire workflow to a business state that can be explained and reconciled.
