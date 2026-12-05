# Pre-processing state checks

*Using durable state to decide whether an event is permitted to execute or should be skipped, delayed, or retried*

An event listener can receive the same application event multiple times due to retries, resubmissions, broker redelivery, or application restarts. Before executing a side effect, the handler often needs to know whether the event has already been processed, is currently being handled by another worker, or is awaiting retry. A **pre-processing state check** reads persisted idempotency state to choose the appropriate action.

However, a read result only reflects the state at query time. If two workers both read that an event is unprocessed, both could still begin work. Therefore, checking state is only an observation step; processing rights must be acquired via an atomic operation such as an insert with a unique constraint, a conditional update, or a row lock. Only the outcome of that claim determines which worker is allowed to execute the side effect.

## 1. Questions to answer before processing an event

For each received event, the handler must determine:

- Has this event already completed earlier?
- Does another worker currently hold processing rights?
- Did the previous attempt fail and is it eligible for retry?
- Has a `PROCESSING` state expired and does it need reclamation?
- Is the event ID being reused with a different payload?
- Does the current consumer match the consumer that owns this idempotency record?

For example, the payments module receives `PaymentCaptured`. If the event is already recorded as completed, the handler can skip it. If another worker is currently processing the event, the current worker should stop or schedule a retry. If the event failed due to a transient network error and the retry time has arrived, the handler can reclaim it. If the same `eventId` carries a different payload, treat it as a contract or data conflict and route it for investigation.

## 2. Processing state model

An idempotency table can manage an event's lifecycle per consumer. Common statuses:

| Status | Meaning | Action on redelivery |
|---|---|---|
| `RECEIVED` | Event recorded, not yet claimed by any worker | May attempt to claim for processing |
| `PROCESSING` | A worker currently holds processing rights | Do not run concurrently; wait or check lease |
| `COMPLETED` | Side effect has finished and been recorded | Skip duplicate |
| `RETRYABLE` | Previous attempt failed due to a retryable cause | Claim only once `next_attempt_at` is reached |
| `FAILED` | Non-recoverable error or retry limit exhausted | Route to manual handling or dead-letter |

Not every application needs all of these states. A handler updating a read model inside a short transaction may only need to record an atomic completion marker. For long-running tasks or external system calls, `PROCESSING`, leases, and retry schedules make progress tracking much clearer.

Overview state flow:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROCESSING: claim succeeded
    PROCESSING --> COMPLETED: side effect succeeded
    PROCESSING --> RETRYABLE: transient error
    RETRYABLE --> PROCESSING: due and re-claimed
    PROCESSING --> FAILED: permanent error / retries exhausted
    FAILED --> PROCESSING: authorized recovery action
    COMPLETED --> [*]
```

States must be stored durably with explicit transition rules. Do not use a single boolean `processed` flag if the system needs to distinguish in-progress, retryable, and permanently failed work.

## 3. Storing state per consumer and event ID

A single event can be handled by multiple independent listeners. Thus, idempotency state typically must be keyed by both consumer and event ID, not event ID alone.

```sql
CREATE TABLE event_processing_state (
    consumer_name   VARCHAR(120) NOT NULL,
    event_id        UUID NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(24) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP NULL,
    lease_until     TIMESTAMP NULL,
    lease_token     BIGINT NOT NULL DEFAULT 0,
    last_error      VARCHAR(1000) NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    completed_at    TIMESTAMP NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Key columns:

- `consumer_name` separates progress across independent projections/listeners.
- `event_id` identifies a single event emission and must stay unchanged across all redeliveries.
- `payload_hash` detects cases where the same event ID appears with a changed payload.
- `status` represents the current processing state.
- `attempt_count` and `next_attempt_at` control retries.
- `lease_until` specifies when processing rights can be reclaimed if a worker disappears.
- `lease_token` is a monotonically increasing version number supporting fencing of stale workers when a lease is reassigned.
- `completed_at` records when processing succeeded.

The hash is purely a content verification fingerprint; choose a consistent hashing algorithm and canonicalization scheme. If JSON documents have different field ordering yet identical meaning, hashing raw bytes can produce different hashes. Hash canonicalized data or key business fields defined by the contract.

## 4. Reading state first to select an action

A read query can classify the situation before the handler attempts to claim:

```java
public ProcessingDecision inspect(
        String consumerName,
        UUID eventId,
        String payloadHash) {

    return states.find(consumerName, eventId)
        .map(state -> {
            if (!state.payloadHash().equals(payloadHash)) {
                return ProcessingDecision.PAYLOAD_CONFLICT;
            }

            return switch (state.status()) {
                case COMPLETED -> ProcessingDecision.SKIP_COMPLETED;
                case PROCESSING -> ProcessingDecision.CHECK_LEASE;
                case RETRYABLE -> ProcessingDecision.CHECK_RETRY_TIME;
                case FAILED -> ProcessingDecision.MANUAL_REVIEW;
                case RECEIVED -> ProcessingDecision.TRY_CLAIM;
            };
        })
        .orElse(ProcessingDecision.REGISTER_AND_CLAIM);
}
```

This is an example of classification, not an operation that acquires processing rights. After `inspect`, another worker can change the state. Consequently, the handler must always perform an atomic claim before executing side effects. Never rely solely on `SKIP_COMPLETED` or `TRY_CLAIM` when consistency under concurrent load is required; the final decision must be confirmed inside a transaction or conditional update.

## 5. Why checking before writing has a race condition

Suppose two workers A and B receive the same event almost simultaneously:

1. A reads the state and finds no record for the event.
2. B also reads the state and finds no record for the event.
3. A begins generating an invoice.
4. B also begins generating an invoice.
5. Both record the completed state.

The result is two side effects even though both workers checked state before processing. This is a *time-of-check to time-of-use* (TOCTOU) bug: the condition can change between checking and acting.

`existsById()` followed by `save()` does not eliminate this race if the two statements are not protected by a unique constraint or appropriate lock. Combine checking and claiming into a single atomic database operation. A worker is permitted to process only when the claim succeeds.

## 6. Atomic claim via insert and unique constraint

For single-pass processing in a short transaction, you can use insert-if-absent. The unique key `(consumer_name, event_id)` ensures only one transaction creates the initial processing record.

PostgreSQL SQL example:

```sql
INSERT INTO event_processing_state (
    consumer_name, event_id, payload_hash, status,
    attempt_count, lease_token, created_at, updated_at
)
VALUES (
    :consumer, :eventId, :payloadHash, 'PROCESSING',
    1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

The application checks the number of inserted rows. If one row was inserted, the current transaction claimed the new event. If zero rows were inserted, state already exists for the event; read the latest state to decide whether to skip, wait, or retry. For other database engines, use equivalent insert-if-absent syntax and verify the database's concurrency semantics.

If claiming and updating the read model occur in the same transaction, committing persists both atomically. If updating the read model fails, the transaction rolls back the claim as well, allowing redelivery to try again. This model fits side effects contained within the same database.

## 7. Claiming via conditional update for retries

When a state record already exists, a worker can reclaim it if the event is `RETRYABLE` and due, or `PROCESSING` with an expired lease. Use a conditional update so only one worker wins:

```sql
UPDATE event_processing_state
SET status = 'PROCESSING',
    attempt_count = attempt_count + 1,
    lease_until = :newLeaseUntil,
    lease_token = lease_token + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE consumer_name = :consumer
  AND event_id = :eventId
  AND (
      (status = 'RETRYABLE' AND next_attempt_at <= CURRENT_TIMESTAMP)
      OR
      (status = 'PROCESSING' AND lease_until < CURRENT_TIMESTAMP)
  );
```

If the updated row count is one, the worker claimed successfully and must read the new `lease_token` to identify this processing attempt. If zero, the state is no longer eligible or another worker claimed it first. In that case, the worker must not execute the side effect.

Time conditions should be evaluated against a consistent database clock or a controlled time source. Do not compare `lease_until` against clocks on different worker machines if clock skew could make two workers simultaneously believe a lease has expired.

## 8. Using row locks or optimistic locking when appropriate

Another option is reading the row with `SELECT ... FOR UPDATE` inside a transaction, checking the status, and transitioning to `PROCESSING`. Row locks serialize transactions operating on the same record. This is straightforward for short transactions, but holding locks during network calls or long tasks increases contention and risks timeouts.

Optimistic locking uses a `version` column to detect two workers updating the same state concurrently. Each update requires the prior version; only one transaction succeeds, while the other hits a conflict and must re-read the state. This works well when contention is low and operations are short.

| Mechanism | Best suited when | Key caveat |
|---|---|---|
| Insert + unique constraint | Registering an event for the first time with side effects in one transaction | Must handle conflict based on insert result |
| Conditional update | Claiming retryable states or expired leases | Conditions must reside inside the atomic update statement |
| Pessimistic row lock | Needing to read and transition state in a short transaction | Never hold locks while calling external services |
| Optimistic version | Low conflict rates, detecting concurrent updates | Must handle version conflicts and re-read |

No single mechanism is optimal for every scenario. Choose based on processing duration, contention level, database capabilities, and whether side effects share the same transaction.

## 9. Handling stalled PROCESSING states with leases

If a worker claims an event and crashes abruptly, the `PROCESSING` state can linger forever. A lease sets an expiration time on processing rights. Once `lease_until` has passed, another worker can reclaim the event via conditional update.

The lease must be longer than typical processing duration or renewed while work remains active. For tasks of unpredictable duration, workers need heartbeats to extend the lease. Do not set the lease too short, or healthy running workers may lose ownership; do not set it too long, or crash recovery becomes slow.

Checking the lease alone is not enough to stop an old worker from continuing after ownership was reassigned. Use an incrementing `lease_token` as a fencing token. Every final state update must require the current token:

```sql
UPDATE event_processing_state
SET status = 'COMPLETED',
    completed_at = CURRENT_TIMESTAMP,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE consumer_name = :consumer
  AND event_id = :eventId
  AND status = 'PROCESSING'
  AND lease_token = :leaseToken;
```

If an old worker uses a stale token, the update modifies zero rows. For external side effects, the target system must also support fencing/idempotency if you need to prevent an old worker from applying effects after lease revocation; a database token cannot cancel an HTTP request that was already dispatched.

## 10. Recording completion and handling errors

Transition to `COMPLETED` only after the protected side effect has been durably confirmed. For changes in the same database, update business data and completion status in a single transaction. For external calls, record reconcilable outcomes and pass an idempotency key to the target system.

When errors occur, classify them clearly:

- Transient errors: transition to `RETRYABLE`, calculate `next_attempt_at` with backoff, and increment attempt count.
- Data or contract errors: transition to `FAILED` or a status awaiting data correction to avoid infinite retries.
- Non-recoverable business errors: record the reason and route to a manual handling workflow.
- Ambiguous external call outcomes due to timeouts: query status by request/idempotency key before resending.

Never mark `COMPLETED` merely because the handler received the event or caught an exception. Status must reflect actual completion of the side effect. Likewise, do not delete the state record when transitioning to `FAILED`; retain the history needed for investigation and controlled replays.

## 11. Integrating with Spring Modulith

In Spring Modulith, `@ApplicationModuleListener` is typically used for asynchronous listeners running after commit in a dedicated transaction. The Event Publication Registry tracks publications per listener and retains incomplete publication info for recovery per configuration.

A listener can inspect idempotency state and call a claiming service before processing:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentCapturedListener {

    private final PaymentEventHandler handler;

    PaymentCapturedListener(PaymentEventHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        handler.handle(event);
    }
}
```

`handler.handle` is responsible for checking state, atomically claiming, executing side effects, and updating the outcome. If the event is already `COMPLETED`, the handler exits safely. If the event is currently processing or not yet due for retry, the handler does not run the side effect again. On transient errors, the handler must let the error or retry state be handled according to the configured policy.

The publication registry and the idempotency state table serve different purposes. The registry tracks event delivery to listeners; the application-managed state table tracks business progress and execution ownership. A publication may still be incomplete in the registry even though the side effect already occurred, so the idempotency table prevents resubmissions from duplicating effects.

## 12. Separating the claim transaction from long-running work

For long-running tasks or external system calls, do not hold a database transaction open for the entire execution duration. A common workflow is:

1. A short transaction checks state and claims the event, setting `PROCESSING`, lease, and token.
2. Commit the claim so other workers see ownership.
3. Perform the external work using a stable idempotency key.
4. A short transaction records `COMPLETED` or `RETRYABLE`, conditional on the lease token still matching.

This pattern requires handling crashes between steps. If a worker stops after the external side effect succeeds but before recording `COMPLETED`, a reclaim may invoke the target system again. Thus, the external call still needs an idempotency key or status lookup capability. Leases reclaim stalled work, while target-system idempotency prevents duplicate side effects.

If multiple steps must be coordinated, use an outbox or process manager to record task intent and step-by-step state. Never try to span one database transaction across multiple independent systems.

## 13. Testing pre-processing state checks

Tests must verify state-driven decisions and ensure claiming is safe under contention:

1. **Non-existent event:** state is created and only one worker claims successfully.
2. **Already COMPLETED:** event is skipped and the side effect does not re-run.
3. **Currently PROCESSING:** a second worker is blocked from executing the side effect.
4. **RETRYABLE before due time:** claiming is denied; after retry time, one worker can claim.
5. **Expired lease:** a new worker claims successfully and the lease token increments.
6. **Stale worker returns:** completion update with the old token is rejected.
7. **Payload conflict:** same event ID with a differing payload hash is detected and routed for investigation.
8. **Two concurrent workers:** unique constraint or conditional update guarantees only one worker wins.
9. **Crash between side effect and COMPLETED:** retry does not duplicate impact thanks to target-system idempotency keys.
10. **Transaction rollback:** claim and read-model changes roll back together when sharing a transaction.

Concurrency tests must use a real database or integration environment with unique constraints, isolation, and locking matching production. Mocking repositories cannot prove claiming is atomic. Also test timeouts, lease expiration, and returning stale workers.

## 14. Observability and operations

Tracking state helps detect stuck events and distinguish normal duplicates from incidents:

- Event counts by `RECEIVED`, `PROCESSING`, `RETRYABLE`, `COMPLETED`, and `FAILED`.
- Maximum age of `PROCESSING` records and count of expired leases.
- Claim success rate, rejected claims, and payload hash conflicts.
- Attempt counts, retry wait times, and post-retry success rates.
- Events skipped as already completed and external side-effect invocation counts.
- Incomplete publications in the Event Publication Registry.

Logs should include `consumerName`, `eventId`, `payloadHash`, before/after statuses, `leaseToken`, attempt count, correlation ID, and error code. Do not log full payloads or secrets. Alert when events stay `PROCESSING` too long, retries spike unexpectedly, or `FAILED` counts exceed thresholds.

In operations, allow replays or state resets only after verifying how far side effects have progressed. Arbitrarily resetting `COMPLETED` back to `RECEIVED` can cause duplicate impacts. Any manual state correction should record the operator, reason, event ID, and an audit trail.

## 15. Key takeaways

- Reading state before processing guides action selection, yet a read alone does not grant ownership and does not prevent race conditions.
- Use a stable `eventId` scoped by `consumerName` to track idempotency state.
- Claiming must be atomic via unique constraints, conditional updates, or appropriate locks/versions.
- Distinguish `COMPLETED`, `PROCESSING`, `RETRYABLE`, and `FAILED`; mark completion only after side effects are durable.
- Leases and fencing tokens support recovering stalled workers, yet external side effects still require target-system idempotency.
- Spring Modulith's publication registry tracks listener delivery; application-managed idempotency state protects business effects.
- Test duplicates, concurrency, lease expiry, mid-flight crashes, and payload conflicts.

When handlers inspect state to understand progress, claim execution rights atomically, and record `COMPLETED` only after side effects are confirmed, applications can handle repeated events safely. Combining idempotency state with the Event Publication Registry, retries, and operational observability makes communication across Spring Modulith modules far more reliable.
