# Acknowledging After Processing and Avoiding Message Loss

In Redis Streams, consumer groups track messages that have been delivered but not yet acknowledged. A consumer calls `XACK` to notify the group that it no longer needs to track a record as pending work. The exact placement of this command in the processing flow determines whether an application failure causes reprocessing or missed business work.

The core rule is to acknowledge only after processing responsibility has been completed or durably handed off to the next responsible system. Completing a function call, submitting a task to a thread pool, or sending an HTTP request does not necessarily satisfy that condition. This lesson analyzes acknowledgement boundaries, failure windows, and how to implement them in a Java service using Redis.

## 1. Clearly Identify What Needs to Be Protected

Suppose an `OrderPaid` event must cause the invoice service to record an invoice in the database. The message contains:

```text
eventId: evt-order-815-paid-1
eventType: OrderPaid
orderId: order-815
schemaVersion: 1
payload: data needed to issue the invoice
```

The message is added to the Stream:

```text
msg:{prod|commerce|orders|p07}:stream
```

The invoice service reads using group `invoice-v1`. A consumer in the group is named `invoice-pod-a-worker-1`.

There are at least three distinct types of state:

| State | Where Stored | What It Proves |
|---|---|---|
| Event exists in Stream | Redis Stream | Redis retains a record for reading or re-reading |
| Event is pending | Group PEL | The group delivered the record and has not received the corresponding ack |
| Invoice is committed | Business database | The required side effect completed under a database transaction |

PEL stands for Pending Entries List. It is not an independent copy guaranteeing the payload still exists. The payload lives in the Stream and can be deleted by trimming, record deletion, key deletion, or an expiration policy.

In this example, the goal is to prevent an accepted event from resulting in a missing invoice with no recovery path. At the same time, when an event is redelivered, the system must not create two invoices for the same business action.

Before writing code, define the event's source of truth and the condition under which the producer considers publishing successful. If an event exists only in producer memory and is lost before `XADD`, even a properly written consumer cannot recover it.

## 2. Consumer Group Delivery Lifecycle

Create the group from the start of currently retained history:

```redis
XGROUP CREATE msg:{prod|commerce|orders|p07}:stream invoice-v1 0 MKSTREAM
```

Producer adds an event:

```redis
XADD msg:{prod|commerce|orders|p07}:stream * eventId evt-order-815-paid-1 eventType OrderPaid orderId order-815 schemaVersion 1
```

Consumer receives new messages for the group:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 10 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

In this mode, the record is placed into the PEL when Redis delivers it to the consumer. The `>` symbol denotes messages never delivered in the group. It does not mean re-reading all unacknowledged messages.

After committing the invoice:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

The message ID in the example only illustrates format. The application must acknowledge the actual ID received from the read result, on the exact Stream and group.

`XACK` removes the group's pending entry; it does not delete the record from the Stream. Another group, such as `analytics-v1`, keeps its own progress and PEL. Redis also does not check the invoice database before accepting `XACK`: the acknowledgement is the application's commitment.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Stream and Group
    participant C as Java Consumer
    participant D as Database
    P->>R: XADD stable eventId
    C->>R: XREADGROUP with >
    R-->>C: Message ID and payload, added to PEL
    C->>D: Idempotent transaction
    D-->>C: Commit succeeded
    C->>R: XACK exact message ID
    R-->>C: Acknowledgement result
```

This is the target order. Failures occurring between any two arrows are what must be actively designed for.

## 3. Why Early Acknowledgement Loses Work

A common flawed implementation looks like:

```text
read message
XACK
call service or update database
```

Suppose the process dies after `XACK` and before committing the invoice. Redis no longer has a pending entry for the group's recovery loop to reclaim. The record may still sit in Stream history, but the group's `>` read flow will not automatically redeliver it. Without replay or independent reconciliation, the invoice is missed.

Other variants of early acknowledgement are equally dangerous:

- Acknowledging immediately after JSON parsing succeeds.
- Acknowledging after calling `executor.submit()` because the task was placed into an in-memory queue.
- Acknowledging when a `CompletableFuture` is created, before the future completes.
- Acknowledging after sending an HTTP request without knowing whether the target system saved the result.
- Acknowledging inside a `finally` block, even when processing fails.
- Acknowledging an entire batch when only part of the batch committed.

The common thread is that the group relinquishes responsibility while work can still vanish with no automatic redelivery path.

Handing a message to an in-memory queue is an execution optimization, not a durable handoff. If a consumer wants to acknowledge after handing off to another system, the receiving system must guarantee appropriate durability and take over its own retry responsibility. In that case, the consumer's business boundary is completing the handoff, rather than completing the entire downstream side effect.

## 4. Acknowledging After Commit Leads to Reprocessing

Reordering improves safety:

```text
read message
commit invoice
XACK
```

If the process dies after commit but before `XACK`, Redis still keeps the message in the PEL. Another worker can receive it again and attempt to issue the invoice a second time. This is not a bug in the recovery mechanism: Redis has no way to see inside the database transaction to know the side effect succeeded.

Therefore, standard strategy combines two properties:

1. Acknowledge after processing to reduce the risk of missed work.
2. Process idempotently so redelivery does not apply the side effect a second time.

A single business outcome applied once can be achieved within the scope of the designed transaction and constraints. That does not mean Redis Streams provides a single transaction spanning producer, Stream, consumer, and external databases.

### 4.1. Failure Windows to Anticipate

| Failure Timing | Possible Remaining State | Recovery Approach |
|---|---|---|
| Before Redis receives `XADD` | No record exists | Producer resends from durable source |
| Redis writes `XADD`, response lost | Record exists, producer unaware | Resend with same event ID; consumer deduplicates |
| Redis delivers record, read response lost | Record may already be in PEL | Scan pending and reclaim per policy |
| Consumer dies before business commit | Pending, no side effect yet | Redeliver and execute transaction |
| Consumer dies after commit, before `XACK` | Pending, side effect already exists | Redeliver, recognize already processed, then ack |
| Redis processes `XACK`, response lost | May no longer be pending | Safely retry ack; do not reapply business logic on timeout |
| Redis failover loses unprotected writes | Recent record or ack state may be lost | Persistence, replication, replay source, and idempotency must all participate |
| Payload trimmed while still needed | Pending entry may exist without content | Detect missing data and recover from another source |

A timeout only proves the caller did not receive a result within the wait limit. It does not prove the command was not executed.

## 5. Designing Event IDs to Recognize the Same Work

Redis generates a message ID for each record in a Stream. If a producer calls `XADD *` twice for the same business event, the two records have different message IDs.

Therefore, the envelope should carry an `eventId` that stays stable across retries. A handler's deduplication key typically consists of:

```text
(handler_name, event_id)
```

Example:

```text
(invoice-v1, evt-order-815-paid-1)
```

Including the handler in the key lets the same event be processed independently by the invoice service and the analytics service. Using only `eventId` system-wide can inadvertently block another handler from performing valid work.

The event ID must identify an immutable business payload. If a producer sends two different payloads with the same event ID, the consumer needs to detect it or have an explicit resolution rule. Storing event type, version, or a payload fingerprint alongside the processed marker aids investigation.

Do not change the event ID on each retry. Also do not use the consumer's current timestamp as an ID, because each redelivery would look like new work.

## 6. Recording the Processed Marker in the Same Transaction as Business Logic

When the side effect resides in a relational database, a processed-events table can live in the same database and share a transaction with the business update.

The example below uses PostgreSQL syntax to illustrate the constraint:

```sql
CREATE TABLE processed_event (
    handler_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (handler_name, event_id)
);
```

Flow inside one transaction:

```sql
BEGIN;

INSERT INTO processed_event (handler_name, event_id)
VALUES ('invoice-v1', 'evt-order-815-paid-1')
ON CONFLICT (handler_name, event_id) DO NOTHING;

-- Only when INSERT actually added a new row:
-- check business conditions and write the invoice in this transaction.

COMMIT;
```

The application must inspect the inserted row count and not apply business changes unconditionally after the statement above. If the event already exists in `processed_event`, the transaction needs no reapplication and can proceed to acknowledging Redis.

If writing the invoice fails, both the processed marker and the business update must roll back. Never catch an exception and commit partially. When a commit times out, the state may be ambiguous; the next attempt must re-check using the event ID and database constraints.

Dedicated business constraints remain valuable. For instance, an invoice for an order can have a unique constraint on `order_id` and invoice type. Event-ID deduplication does not replace business rules when a producer accidentally emits two different event IDs for the same action.

### 6.1. Java Code Expressing the Acknowledgement Boundary

The following snippet is application-layer Java pseudocode. `database.inTransaction` must return only after a successful commit; concrete APIs depend on the data-access library and Redis client in use.

```java
void handle(StreamMessage message) {
    Event event = decodeAndValidate(message.fields());

    database.inTransaction(tx -> {
        int inserted = tx.insertProcessedEventIfAbsent(
                "invoice-v1", event.eventId());

        if (inserted == 1) {
            tx.createInvoiceAccordingToBusinessRules(event);
        }
        return null;
    });

    // Only runs after the transaction committed or confirmed that
    // the same eventId was already completely processed in an earlier transaction.
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

If `decodeAndValidate` fails, follow the invalid-message policy. If the transaction fails, do not acknowledge and do not mark completed outside the transaction. If `ack` fails after commit, retain ack retry capability or let the recovery loop reclaim it; do not recreate the invoice just because the ack command timed out.

Do not write:

```java
try {
    process(message);
} finally {
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

`finally` runs even when `process` throws an exception. It is appropriate for closing resources, not for representing completed business conditions.

## 7. Why a Redis Deduplication Key Alone Is Not Enough

A tempting solution is:

```redis
SET done:evt-order-815-paid-1 1 NX EX 86400
```

If the marker is set before writing the invoice, the process can die after `SET` and before commit. Redelivery sees the marker and skips unfinished work.

If the invoice is written first and the marker set afterward, the process can die in between. Redelivery finds no marker and issues the invoice again.

A one-day TTL creates another boundary: if the event is replayed after two days, the marker is gone. Retention of the marker must match retries and replays, or rely on idempotency in the target system itself.

A `processing` marker or lease key also does not equate to completion. Leases can reduce concurrent processing, but once expired, an old worker can still continue running. Depending on the domain, combine database constraints, fencing, or an idempotency key enforced by the target system.

If all side effects live inside Redis and the keys share a slot, Lua can coordinate deduplication checks, updates, and acknowledgement as one atomic operation relative to other clients. However, validate key types and input preconditions before mutating: Redis does not provide general rollback for writes already executed before a runtime error in a script. Redis atomicity also does not extend to external databases or APIs.

## 8. Side Effect Is an External System Call

Suppose processing `OrderPaid` needs to send a funds-transfer request. The consumer calls the API and times out. At least two possibilities exist:

- The request never reached the target system; no transfer occurred.
- The target system executed the transfer, but the response was lost.

Unconditional retry can transfer money twice. Unconditional acknowledgement can miss the single transfer.

A safer design generally requires:

1. Recording a durable business request with a stable operation ID.
2. Passing that ID as an idempotency key if the target API supports it.
3. Distinguishing success, definite failure, and unknown outcome.
4. For unknown outcomes, querying or reconciling by ID before deciding to retry.
5. Acknowledging once the handler's completion condition is met.

If the handler is only responsible for creating a transfer request in the database and another processor executes it, you can acknowledge once that request commits alongside the deduplication marker. Responsibility has been durably handed off; the downstream processor must have its own retries, monitoring, and reconciliation.

Do not name a status `DONE` for a request that has merely been dispatched if the business still needs to know the actual outcome. Status names and acknowledgement points must reflect each layer's true responsibility.

## 9. Finding and Recovering Unacknowledged Messages

Inspect the group's pending overview:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
```

Inspect specific entries:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

With Redis supporting `XAUTOCLAIM` since 6.2, a recovery worker can claim entries idle long enough:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

In this example, an entry must be idle at least 60 seconds to qualify. The practical threshold must exceed the valid processing time the system wants to protect, including tail latency, JVM pauses, and downstream timeouts. Too short a threshold causes overlapping execution; too long slows recovery.

The scan loop must use the returned cursor to continue and follow the result format of the running Redis and client version. Never assume a single call scanned the entire PEL or that an empty batch always means nothing remains to scan.

A consumer can also re-read pending entries already owned by itself using an ID other than `>` per the `XREADGROUP` protocol. However, that does not replace claiming entries belonging to dead consumers. If consumer names change on every restart, there must be a path to recover pending entries under old names.

The recovery flow mirrors normal processing:

```text
reclaim pending
check and apply business logic idempotently
commit or confirm already completed
XACK
```

Do not delete old consumers or groups just to clear pending counts on monitoring dashboards. Process or transfer ownership of work first. Deleting tracking state turns visible failures into hidden failures.

## 10. Batches and Asynchronous Processing in Java

A consumer reading 20 messages does not mean all 20 complete together. When using a thread pool, each message ID must be tied to its own processing outcome.

Suppose a batch has three records:

```text
A: commit succeeded
B: database error, rolled back
C: commit succeeded
```

Only A and C are eligible for acknowledgement. B must retain a retry path. `XACK` accepts multiple IDs, so successful IDs can be batched to reduce calls, but never acknowledge an entire batch based on one representative task's result.

If the entire batch is processed in a single database transaction, acknowledge only after that transaction commits successfully. When unsure whether a commit occurred, per-event idempotency remains the required recovery mechanism.

In an asynchronous application, the boundary can be expressed as:

```text
read message
    -> future executing transaction
    -> when future succeeds: add ID to ack set
    -> when future fails: record error and keep retry path
```

Key considerations in Java:

- Callbacks must attach to transaction completion, not merely SQL statement creation or dispatch.
- `RejectedExecutionException` when a thread pool is full must never turn into a successful ack.
- Shutdown must stop reading new entries, wait within bounds for in-flight tasks, and acknowledge committed tasks; unfinished items recover via the PEL.
- Never allow unbounded in-memory queues. In-flight message counts must be bounded by downstream capacity.
- If ordering is required, thread pools must not apply events for the same entity in arbitrary completion order.

If the application stops after commit but before flushing a batched `XACK`, those records may be redelivered. Batching acknowledgements is a performance optimization, not a change to idempotency requirements.

## 11. Handling XACK Results and Errors

`XACK` returns the number of pending entries removed. This value is not the count of succeeded business side effects.

If the first ack succeeded but the response was lost, a retry ack may return `0` because the entry is no longer pending. Retrying ack with the same Stream, group, and ID does not automatically reapply business logic.

However, do not infer that every `0` result proves business logic succeeded. The application might have used the wrong group, wrong ID, the group may have been altered, or the pending entry disappeared for another operational reason. To verify whether the side effect completed, check business state or a reliable idempotency marker.

If `XACK` fails with a non-existent group error, investigate rather than recreating the group at the end of the Stream and continuing. Auto-recreating at the wrong start point can skip history that must be processed.

Separate two failure types in logs and metrics:

```text
business_processing_failed
ack_failed_after_business_commit
```

The second indicates business logic may have finished while the message can still be redelivered. Merging both into one generic error that always reruns non-idempotent side effects easily creates duplicate records or repeated API calls.

## 12. Poison Messages and Transferring to a DLQ

Some messages cannot complete via immediate retry: unsupported schema, missing required fields, or invalid business preconditions. Leaving them pending forever is not a complete policy; acknowledging and dropping them loses investigative capability.

They can be moved to a dead-letter stream, abbreviated DLQ, with details:

```text
eventId
sourceStream
sourceMessageId
handlerName
errorCode
attemptCount
firstSeenAt
lastFailedAt
payload or safe payload reference
```

Acknowledge the original only once required information has been durably handed off per policy. If writing to the DLQ fails, the original must retain a recovery path.

Sending `XADD` to the DLQ and `XACK` on the original separately creates a failure window. Writing to the DLQ first and crashing can create duplicate DLQ entries on retry; acknowledging first and crashing can lose the failed record. Lua or Redis transactions can coordinate operations on keys sharing a slot while checking command errors and preventing duplicate DLQ writes.

Example keys sharing a hash tag:

```text
msg:{prod|commerce|orders|p07}:stream
msg:{prod|commerce|orders|p07}:dlq:invoice-v1
```

In Redis Cluster, this is required so multi-key operations can execute on one slot. Redis transactions do not roll back everything when one command fails at runtime, so inspect each command's result and do not treat an `EXEC` reply as proof every command succeeded.

A DLQ is a handoff point for responsibility, not a final guarantee that work has been executed. It requires retention, alerting, ownership, and a replay path. When replaying the same event, keep the same event ID for deduplication; if creating a new corrective event with different business semantics, define a new ID explicitly and link it to the original event.

## 13. Do Not Let Memory Policies Erase the Recovery Path

Acknowledging after processing only helps while data needed for recovery still exists. The following operational choices can break that assumption:

### 13.1. Trimming Too Early

`MAXLEN` or `XTRIM` can delete payloads of records still pending or not yet read by a slow group. Pending status does not force Redis to retain payloads forever.

The retention window must cover expected downtime, peak backlog, retry duration, and replay window. If the application permits a 12-hour outage yet retains only one peak hour of data, the PEL cannot restore deleted payloads.

### 13.2. TTL on the Stream Key

TTL expiration deletes the entire Stream along with its attached group state. Do not use a short TTL on an active Stream as a substitute for a per-record retention policy.

### 13.3. Eviction

If Streams share Redis with cache and the eviction policy permits evicting these keys, memory pressure can drop the entire Stream. Isolate workloads or configure a policy appropriate for data that must be retained.

`noeviction` prevents Redis from picking keys to evict at the memory limit, though writes requiring additional memory may then be rejected. Producers must observe errors and retry from a durable source; never treat a failed command as a published event.

### 13.4. Deleting After One Group Finishes

`XACK` does not delete records because other groups may still need them. Calling `XDEL` right after `invoice-v1` acknowledges can break `analytics-v1`'s work. History cleanup must follow a shared policy covering every protected consumer.

## 14. Persistence and Replication Protect a Different Layer

`XACK` reports that pending state was updated per the Redis command. It is not a guarantee that all recent records and acknowledgements are safely persisted on every device or replica.

With periodic snapshots alone, writes after the latest snapshot can be lost in a corresponding crash. AOF with different sync policies trades off data-loss windows against I/O cost. Roughly one-second sync policies can still lose the most recent writes on failure; it is not equivalent to syncing to disk on every command.

Redis replication is usually asynchronous. A promoted replica may lack writes the old primary already acknowledged. `WAIT` can wait for replication acknowledgements under configured conditions, yet does not turn Redis into a strongly consistent system or eliminate all write loss on failover.

Consider two scenarios separately:

- Lost `XADD`: consumers may no longer have the record to process. Requires a replay source, persistence, and suitable producer confirmation policy.
- Lost `XACK`: the record may reappear as pending or require reprocessing. Idempotent consumers prevent duplicate side effects.

Designs typically favor replayability and duplicate tolerance over assuming duplicates never happen. State the RPO—acceptable data loss—and the recovery source when Redis no longer holds sufficient history.

## 15. Producer Outbox and Its Limits

If the order service both commits `PAID` status in the database and emits a Redis event, two separate operations can be split by a crash:

```text
commit order
producer dies
OrderPaid not yet XADDed
```

A consumer cannot receive a message never published. The transactional outbox pattern closes the gap between business state change and recording publish intent:

1. In the same database transaction, update the order and insert an outbox row with a stable event ID.
2. A publisher reads the outbox and sends to Redis.
3. The publisher tracks send status and retries on ambiguous outcomes.
4. Consumers deduplicate because the publisher may send the same event multiple times.

An outbox does not protect a Redis record from trimming, eviction, or failover loss after the publisher considered sending successful. Outbox retention, replayability, and sent-marking conditions must match the durability promises of the transport.

Retaining a durable event source for reconciliation allows replaying missing events. Deleting outbox rows immediately after an acknowledgment too weak for the desired protection can still leave the system without a recovery path.

## 16. Observe Progress Rather Than Counting Acknowledgements Alone

A healthy pipeline does not just show increasing `XACK` counts. It produces correct business side effects, keeps backlog controlled, and handles failures cleanly.

| Metric | Meaning | Signals Requiring Investigation |
|---|---|---|
| Published events and retries | Is producer sustaining ingress? | Outbox grows while Stream does not grow accordingly |
| Pending count and pending age | Delivered unfinished work | Very old entries with no claim progress |
| Business commits by event ID | Real progress | Acknowledgements rise without business results |
| Deduplicated deliveries | Redelivery or producer retry level | Spikes after connection errors, failover, or overly low claim threshold |
| Ack errors after commit | Gap between business logic and ack | Pending grows while database already holds results |
| DLQ count and item age | Work awaiting intervention | Repeated errors with no owner handling them |
| Missing data on recovery | Retention or data loss breaking contract | Pending entry missing its payload |

Do not use `XLEN` as a group's remaining work. Stream length includes already processed records. Pending also omits undelivered records. Combine group progress, pending state, business metrics, and retention policy.

Logs should include event ID, Stream, message ID, group, and error codes. Avoid logging full payloads containing sensitive data. The same event ID appearing under multiple message IDs indicates producer retries; the same message ID appearing multiple times indicates consumer redelivery or recovery.

## 17. Scenarios to Verify Before Operations

Build boundary failure tests rather than testing only the happy path:

1. Stop consumer before commit: message retains a recovery path and the invoice is eventually created.
2. Stop consumer right after commit, before `XACK`: invoice is not created a second time upon claim.
3. Drop `XACK` response: retrying ack does not duplicate the side effect.
4. Drop `XADD` response: producer reuses the same event ID and consumer deduplicates properly.
5. Let a task run longer than the claim threshold: overlapping execution does not break business constraints.
6. Saturate the thread pool: rejected tasks are not acknowledged as succeeded.
7. Fail part of a batch: only committed messages are acknowledged.
8. Pause consumer longer than normal: enough data remains within the committed retention window.
9. Make Redis reject writes due to memory exhaustion: producer does not lose publish intent.
10. Replay an old event: deduplication retention policy and business constraints yield the defined outcome.

Never conclude zero message loss from a single error-free run. What must be proven is that at every point a process can stop, the system retains a durable holder of responsibility or enough information to recover.

Good acknowledgement design connects a durable producer source, a Stream retaining data, a recoverable PEL, idempotent side effects, and an `XACK` step after the completion condition. Each layer closes a different gap; omitting one can let a seemingly valid acknowledgement hide unexecuted work.
