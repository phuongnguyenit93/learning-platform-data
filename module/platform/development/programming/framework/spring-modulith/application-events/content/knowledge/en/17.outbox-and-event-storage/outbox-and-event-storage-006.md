# Locking and Contention in Outbox and Application Event Storage

When an application runs across multiple instances, multiple processing threads may want to read, send, or complete the same event record at the same time. Without coordination, two workers might send the same event simultaneously; a slow worker might overwrite state updated by another worker; or a process dying between sending and marking completion might cause the event to be sent again. This is the problem of **locking and contention** in an Outbox and event publication store.

The goal of coordination is not to serialize every operation. We want multiple workers to process different events in parallel, while each event has at most one active processing owner at a time, state transitions safely, and redelivery does not corrupt business data.

## 1. Identifying the Exact Contention Points

A durable event publishing flow typically involves the following steps:

1. The business transaction updates data and writes the event record to be published.
2. One or more workers look for pending records.
3. A worker claims ownership of a batch of records.
4. The worker sends the event to a broker or invokes the target handler.
5. On success, the worker marks the record completed; on failure, the worker schedules a retry.

Each step has a distinct form of contention:

| Contention point | Scenario | Consequence if uncontrolled |
|---|---|---|
| Writing data | Two transactions concurrently create or update data related to an event | Lost updates, constraint violations, or inconsistent events |
| Claiming work | Multiple workers concurrently read a `PENDING` record | Concurrent duplicate sends |
| Renewing ownership | Old worker stalls, lease expires, and a new worker reclaims the record | Two workers may continue processing simultaneously |
| Completing | Old worker writes status after ownership has moved to another worker | New state is overwritten or record is completed by the wrong owner |
| Receiver processing | Broker or listener receives the same event again after a timeout or retry | Business side effects executed multiple times |

Before selecting a locking technique, agree on these invariants:

- Business data changes and Outbox record creation must lie within the same database transaction.
- A record has at most one valid active processing ownership at any time.
- Processing ownership must expire automatically if a worker dies or loses connectivity.
- Only the worker holding the currently valid ownership may update the status for that claim.
- Sending may be retried. Consumers must handle duplicate events using idempotency mechanisms.
- Database locks must be held only briefly; never hold transactions and row locks while waiting on the network or broker.

These invariants distinguish two things often confused: **exclusive claiming** and **never sending duplicates**. Locking can ensure only one worker claims a task at a time, but it cannot by itself prevent duplicate sends when a process stops right between sending and recording the result.

## 2. Pessimistic Locking with Row Locks

Pessimistic locking fits when multiple workers frequently contend over a pool of pending records. A worker locks the rows it intends to claim, updates their claim state, and commits. Other workers skip locked rows to pick up other available rows.

In PostgreSQL, `FOR UPDATE SKIP LOCKED` is a common way to build a work-claiming queue from an Outbox table. The example below illustrates an application-managed Outbox table; the table name and columns are an illustrative design, not a guarantee of Spring Modulith's internal schema.

```sql
WITH candidates AS (
    SELECT id
    FROM outbox_event
    WHERE available_at <= CURRENT_TIMESTAMP
      AND (
          status = 'PENDING'
          OR (
              status = 'PROCESSING'
              AND locked_until < CURRENT_TIMESTAMP
          )
      )
    ORDER BY occurred_at, id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS event
SET status = 'PROCESSING',
    locked_by = :worker_id,
    locked_until = CURRENT_TIMESTAMP + (:lease_seconds * INTERVAL '1 second'),
    claim_version = event.claim_version + 1,
    attempts = event.attempts + 1
FROM candidates
WHERE event.id = candidates.id
RETURNING event.*;
```

This transaction selects eligible rows, locks them, transitions them to `PROCESSING`, attaches the owning worker, and returns the claimed records. `SKIP LOCKED` lets other workers skip rows held by a prior worker instead of waiting on the same row. Thus, multiple workers can pick up disjoint batches of events in parallel.

Points to keep in mind when applying this:

- `SKIP LOCKED` syntax, interval expressions, and support levels depend on the database engine. Use syntax matching the running database.
- Always bound batch size. An overly large batch can tie up connections, create too many open leases, and increase wait times.
- Ordering by `occurred_at, id` makes claiming more deterministic, but does not by itself guarantee completion order or broker delivery order.
- Reclaiming `PROCESSING` records is allowed only after the lease has expired. The old worker might still be running; therefore, row locks during the claim transaction are not enough to govern the entire send duration.
- Do not open a transaction and hold `FOR UPDATE` while making HTTP calls or sending to a broker. Commit the claim first, then perform I/O.

`SKIP LOCKED` resolves contention while selecting and claiming records. It does not replace leases, ownership checks when updating results, or consumer idempotency.

## 3. Leases and Time-Bounded Ownership

After the claim transaction commits, row locks are released. The worker needs a durable marker showing it is currently processing the record. A lease typically includes:

| Field | Meaning |
|---|---|
| `locked_by` | ID of the worker claiming the task |
| `locked_until` | Timestamp when processing ownership expires |
| `claim_version` | Claim sequence number incremented on every claim |
| `attempts` | Number of processing attempts made |

Leases allow the system to recover when a worker stops unexpectedly. Once `locked_until` has passed, another worker can reclaim the record. If tasks often run longer than the lease duration, the active worker can periodically renew the lease, provided the record still belongs to that worker and its claim version.

For example, after a successful send, the worker may mark completion only if the worker ID and claim version still match:

```sql
UPDATE outbox_event
SET status = 'PUBLISHED',
    published_at = CURRENT_TIMESTAMP,
    locked_by = NULL,
    locked_until = NULL
WHERE id = :event_id
  AND status = 'PROCESSING'
  AND locked_by = :worker_id
  AND claim_version = :claim_version;
```

The application must check the updated row count. If the result is `0`, ownership expired, moved to another worker, or the status is no longer valid. The old worker must not blindly overwrite the current state.

`claim_version` acts as a claim-session token, sometimes called a fencing token. It prevents a stale worker from updating a record after a new claim version has been granted. However, this token only protects resources that validate the token. If the stale worker already sent a message to the broker before noticing its lease expired, the database cannot recall that message. Therefore, events still need a stable ID and consumers must still be idempotent.

Choose the lease duration based on actual processing time, broker timeouts, and expected latency. Too short a lease increases the chance of two workers sending concurrently during slow tasks; too long a lease slows recovery after a worker dies. For long tasks, provide lease-renewal heartbeats and an upper bound on processing time.

## 4. Optimistic Locking and Conditional Updates

Optimistic locking fits when conflicts are infrequent or when avoiding row locks while reading and computing. Records include a version column, such as `version`. A worker reads the current version and updates conditionally provided the version has not changed:

```sql
UPDATE outbox_event
SET status = 'PROCESSING',
    locked_by = :worker_id,
    version = version + 1
WHERE id = :event_id
  AND status = 'PENDING'
  AND version = :expected_version;
```

If the updated row count is `1`, the worker claimed the record. If `0`, another worker modified it or the record is no longer claimable. The worker must re-read or skip that record.

In JPA, a self-managed entity can use `@Version` to detect concurrent updates. For example:

```java
@Entity
class OutboxEvent {

    @Id
    private UUID id;

    @Version
    private long version;

    private String status;
}
```

`@Version` detects conflicts when writing entities, but does not by itself create a safe claiming queue. The application still must define allowed state transitions, handle optimistic locking exceptions, and have a strategy to reclaim records when a worker dies. For multi-worker polling, a conditional update statement or row lock is usually easier to manage in batches than reading entities and updating row by row.

## 5. Separating Claim, Send, and Acknowledge

An operationally clean design splits processing into three separate transactions or responsibility zones:

```mermaid
flowchart TD
    A[Worker needs events] --> B[Short transaction: claim batch]
    B --> C[Commit lease and claim token]
    C --> D[Send event to broker or target handler]
    D --> E{Send succeeded?}
    E -->|Yes| F[Short transaction: acknowledge]
    E -->|No| G[Short transaction: schedule retry]
    F --> H[Mark PUBLISHED]
    G --> I[PENDING or DEAD]
```

**Claim:** select and mark records in a short transaction. The transaction returns event IDs, payloads, and claim tokens. After commit, the worker holds a lease to process them.

**Send:** send the payload to the broker or invoke the target system outside the claim transaction. The event must carry a stable ID, such as `event_id`, so receivers recognize repeated deliveries. If sending fails or times out, treat the outcome as unknown: the broker may have received the message even though the worker received no response.

**Acknowledge:** after receiving confirmation of success, open a new transaction and update to `PUBLISHED` provided `event_id`, `locked_by`, and `claim_version` still match. If zero rows are updated, the worker lost ownership; do not overwrite another worker's outcome.

The failure path must also verify ownership. If the worker is still the owner, it can move the record back to `PENDING`, set `available_at` to the retry timestamp, and record error information. If the attempt threshold is exceeded, transition to `DEAD` or an intervention-required state. Never let a send failure leave a worker holding a lease indefinitely.

A worker can be structured into separate services so transaction boundaries stay explicit:

```java
public class OutboxDispatcher {

    private final OutboxClaimer claimer;
    private final EventSender sender;
    private final OutboxAcknowledger acknowledger;

    public void dispatchBatch() {
        var claimedEvents = claimer.claimBatch();

        for (var claimed : claimedEvents) {
            try {
                sender.send(claimed.eventId(), claimed.payload());
                acknowledger.markPublished(
                    claimed.eventId(),
                    claimed.workerId(),
                    claimed.claimVersion()
                );
            } catch (Exception exception) {
                acknowledger.scheduleRetry(claimed, exception);
            }
        }
    }
}
```

This is a skeleton illustrating responsibility boundaries. `claimBatch`, `markPublished`, and `scheduleRetry` should be implemented on appropriate beans or transaction boundaries so each database operation gets its own short transaction. Do not place `@Transactional` around the entire `dispatchBatch()` if that keeps the claim transaction open throughout sending.

## 6. Retries, Expired Leases, and Stale Workers

When a worker fails to finish before the lease expires, the following sequence can occur:

1. Worker A claims an event with `claim_version = 4`.
2. Worker A hangs while waiting on the broker; the lease expires.
3. Worker B reclaims the event with `claim_version = 5`.
4. Worker A resumes and receives a successful send response.
5. Worker A attempts to mark the event completed using claim token `4`.

The condition `claim_version = 4` no longer matches, so A's acknowledge updates `0` rows. This protects database state. However, if both A and B sent the message, the receiver may still see two copies. A stable event ID and idempotent consumer processing are the final line of defense.

When scheduling retries, use exponential backoff with jitter to prevent many workers from retrying at the exact same instant:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
available_at = now + delay
```

Bound the number of attempts and retry duration. Store `last_error`, the latest attempt timestamp, and attempt count to support investigation. Events that cannot be processed past the configured threshold should move to dead-letter or an intervention-pending state, with controlled replay support. When replaying, keep the same event ID if it represents the same business event; generate a new ID only when genuinely creating a new event.

## 7. Receiver-Side Idempotency

Outbox locking cannot eliminate every duplicate send. For example, a worker sends successfully but loses connectivity before writing `PUBLISHED`; after the lease expires, another worker sends again. This is an expected characteristic of at-least-once delivery.

Consumers must recognize already-processed events. A common approach is an Inbox table with a unique constraint per consumer and event:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(200) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

In the same transaction as the consumer's business change, the consumer records `event_id`. If the unique key already exists, the event has been processed and the consumer can skip duplicate side effects. If it does not exist, the consumer performs the business change and commits both the change and the Inbox marker.

```text
BEGIN
  try INSERT (consumer_name, event_id) into processed_event
  if event already exists:
      skip business processing
  if insert succeeds:
      perform business changes
COMMIT
```

Writing to the Inbox and updating business state must be atomic. If the Inbox write commits first while business processing fails in another transaction, a later retry might mistakenly treat it as already processed. Conversely, if business side effects commit before writing to the Inbox, redelivery might execute the side effect a second time.

For side effects that cannot join the same database transaction—such as calling a payment API or sending an email—pass an idempotency key if supported by the target system and store results by event ID. If the target system does not support idempotency, design appropriate reconciliation or compensation workflows; local database locks cannot establish an exactly-once guarantee for an external system.

## 8. Processing Order and Key Partitioning

`SKIP LOCKED` prioritizes throughput, so a worker may skip a locked older event and process a newer event first. Multiple workers may also finish events in a different order than creation order. If business logic requires ordering per aggregate—such as applying every change to the same order sequentially—express that constraint explicitly.

Common approaches include:

- Attaching `aggregate_id` and `aggregate_sequence` to events. Consumers apply only the next expected sequence, or hold out-of-order arrivals in a pending state.
- Partitioning by `aggregate_id` so events for the same aggregate pass through the same processing stream.
- Claiming by aggregate group and allowing only one worker to process a given aggregate at a time.
- Using unique constraints or conditional updates to prevent applying an already-processed or out-of-sequence version.

Avoid locking the entire table just to preserve ordering for one aggregate. Overly broad locks reduce parallelism and let one slow event block unrelated events. Choose the narrowest locking scope that satisfies business rules.

## 9. Applying with Spring Modulith

Spring Modulith provides the Event Publication Registry to track application event publications to each listener. With a persistent registry, the application can tell which publications completed and which remain unfinished for recovery or resubmission. This is essential when a listener fails or the application stops mid-processing.

`@ApplicationModuleListener` supports running module listeners asynchronously in their own transactions. Asynchronous listener execution increases the likelihood of multiple tasks running concurrently, so handlers still need to be designed safely for retries and duplicate events. Do not infer that using this annotation automatically creates a distributed Outbox queue with exclusive claiming across every replica.

When using Spring Modulith, clearly distinguish two layers:

1. **Event Publication Registry:** tracks publication status of application events to in-application listeners. The registry helps detect incomplete publications and supports reprocessing via mechanisms provided by your current version and implementation.
2. **Outbox dispatcher to external systems:** if the application builds its own polling worker to send events to a broker or external service, the worker needs claiming, leases, fencing tokens, retries, and idempotency as described above. Do not assume the registry's internal schema or API is the application's custom Outbox table.

The registry and storage configuration can vary by Spring Modulith version and chosen persistence type. Verify your exact version before relying on schema details, transaction behavior, or multi-instance coordination capabilities. When using the standard registry, prefer its public API instead of updating internal tables directly. If using a separate Outbox worker, keep its table and locking rules in application-owned infrastructure.

A listener should remain idempotent even when the registry persists incomplete publications. When a listener calls an external system, timeouts can leave outcomes ambiguous; when the publication is resubmitted, the same action may be requested again. Use the event ID as a deduplication key, or write an Inbox record in the same transaction as the listener's business updates.

## 10. Concurrency Testing

Locking tests must run against the actual database engine used by the application, because locking syntax, isolation levels, and `SKIP LOCKED` behavior differ across databases. Tests relying solely on mock repositories usually miss real transaction contention.

Scenarios to verify:

| Scenario | What to verify |
|---|---|
| Two workers claim concurrently | An event is granted to only one active claim version |
| Batch size larger than claimable events | Workers do not double-claim and do not hold unnecessary locks |
| Worker dies after claiming | Event can be reclaimed after lease expiration |
| Old worker resumes after reclaim | Old token cannot acknowledge or renew the new claim's lease |
| Send succeeds but acknowledge fails | Event can be re-sent and consumer does not repeat business side effects |
| Repeated send failures | `available_at`, attempt count, and dead-letter status are updated properly |
| Two events for the same aggregate | Ordering rules are preserved if required by the business |
| Database rolls back when creating event | No orphaned Outbox event exists when business changes roll back |

A concurrency test can open two independent transactions or two workers, synchronize them with a latch/barrier to claim a shared set of events concurrently, and verify the granted ID sets do not overlap. For leases, also test lease expiration and an old worker attempting to acknowledge with a stale token. Avoid arbitrary `sleep` calls as the primary synchronization mechanism because they easily create flaky tests.

## 11. Runtime Observability

Locks and leases are only useful when their state is observable. Monitor at least:

- Event counts by status: `PENDING`, `PROCESSING`, `PUBLISHED`, and `DEAD`.
- Age of the oldest `PENDING` event and elapsed time from creation to publication.
- Expired lease count, reclaim count, and retry counts grouped by error category.
- Claim duration, claim failure rate due to contention, and database lock wait time.
- Redelivered event count, events dropped by consumers as duplicates, and idempotency errors.
- Dead-letter event count and how long they remain there.

Logs should include `event_id`, `aggregate_id` if applicable, `worker_id`, `claim_version`, `attempts`, and correlation/trace ID. Do not log sensitive payloads merely to investigate contention. When an event is processed slowly, these fields correlate creation, claim, send, and acknowledge steps.

## 12. Design Checklist

Before running an Outbox worker across multiple instances, confirm:

- [ ] Event records are created in the same transaction as business changes.
- [ ] Claim queries are atomic and tailored to the database engine.
- [ ] Batches are bounded and the claim transaction commits before sending.
- [ ] Leases are time-bounded, recoverable after worker death, and have renewal rules.
- [ ] Every claim has a version token; every acknowledge/retry operation checks ownership.
- [ ] Stale workers cannot overwrite state owned by a newer claim version.
- [ ] Consumers deduplicate using an Inbox or stable idempotency keys.
- [ ] Ordering rules are defined per aggregate if required by business logic.
- [ ] Retries have backoff, jitter, caps, and dead-letter states.
- [ ] Metrics and logs exist to spot stuck events, expired leases, and contention.
- [ ] Concurrency tests run against a database matching the deployment environment.

Pessimistic locking helps multiple workers partition records efficiently; leases enable recovery when workers fail; fencing tokens stop stale workers from overwriting newer state; and idempotency protects business correctness when deliveries repeat. Combining these layers creates an event-processing pipeline that scales concurrently while preserving required consistency.
