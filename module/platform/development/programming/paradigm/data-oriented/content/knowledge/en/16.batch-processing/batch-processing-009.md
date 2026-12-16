# Partial Failure, Retries, and Idempotency of Batch Operations

A learning service sends 500 lesson-completion events in a single batch. The server successfully persists 300 events, then the connection drops. The client only receives a timeout error. Should it resend all 500 events, resend only the remaining 200, or halt completely? Without proper retry handling, the system can **double-count progress**, **drop events**, or **record the same action multiple times**.

This is the challenge of **partial failure** and **retries** in batch processing. An API call can fail on the client while already mutating server state; a batch can mix succeeded items, transient failures, and permanently invalid records. Optimizing call counts without designing per-item outcomes and idempotency is insufficient.

In **Data Oriented Programming (DOP)**, **data contracts, processing states, event identifiers, and outcomes** must be modeled explicitly; unowned mutations minimized; transformations separated from storage; and only then batching, SoA, ECS, or memory optimizations applied. This lesson belongs to the **Batch Processing** chapter and focuses on building pipelines that stay correct under failure, not merely fast on the happy path.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish whole-batch failure, partial failure, and **ambiguous commit-status errors**.
2. Explain **at-most-once**, **at-least-once**, **exactly-once effect**, and the limits of "exactly once" promises.
3. Define **idempotency** for an operation and recognize non-idempotent increments/appends.
4. Design **stable per-event/item idempotency keys** and policies detecting key reuse with differing payloads.
5. Model **per-item** outcomes keyed by ID rather than relying on response array indices.
6. Classify errors as **retryable**, **non-retryable**, and **unknown**.
7. Implement a Java 17 simulation demonstrating partial-commit failure and proving retries do not double-count.
8. Design database transaction/dedup boundaries and know when a **transactional outbox** is needed.
9. Preserve ordering, consistency, and memory/queue bounds during large-scale retries.
10. Build fault-injection test suites and benchmark failure paths, not just happy paths.

## 2. Separating Three Steps: Receive, Process, Acknowledge

An item passes through logical steps:

```text
Client creates event with stable eventId
                  |
                  v
             Send request
                  |
                  v
       Server receives & validates
                  |
                  v
     Commit changes to data source
                  |
                  v
      Generate / send acknowledgment
                  |
                  v
       Client records completion
```

These steps are **not a single atomic action across the network**. Connections can fail between any two steps:

- Request lost before server arrival: zero effect.
- Request arrives, validation rejects: zero business effect.
- Server commits, then response drops: effect **occurred**, yet client sees an error.
- Server commits some items in a batch and fails mid-way: **partial success**.
- Client receives acknowledgment but crashes before saving checkpoint: restart may resend committed items.

Hence **a timeout never proves the server did not process the request**. Network errors reflect **observability limits**, not actual commit status.

### 2.1. Distinguishing Item Outcomes from Request Outcomes

Suppose a batch request contains:

```text
Batch request:
  [E101, E102, E103, E104]
```

Possible states:

| Item | True server state | Known with certainty by client? |
| --- | --- | --- |
| E101 | Committed | Yes, if reliable acknowledgment received |
| E102 | Committed | Yes, if reliable acknowledgment received |
| E103 | Not committed | Yes, if server returned deterministic outcome |
| E104 | Unknown | No, if connection dropped mid-flight |

A generic HTTP error response **cannot** reveal every item's true state. Look to the API contract: all-or-nothing, partial success, or ambiguous state.

## 3. Types of Batch Outcomes

Three common models exist.

### 3.1. All-or-Nothing

**Either the whole batch commits or everything rolls back** under a single authoritative transaction.

```text
Batch [A, B, C]
  Validate B fails
       |
       v
Rollback A, B, C
```

Easier to reconcile, at the cost of transaction overhead, size limits, and one bad item blocking the entire batch. "Sending one request" **does not automatically** provide atomicity; the backend must enforce it via transactions or equivalent mechanisms.

### 3.2. Partial Success with Per-Item Outcomes

```text
Batch [A, B, C, D]
  A -> APPLIED
  B -> PERMANENT_REJECTION
  C -> RETRYABLE_FAILURE
  D -> ALREADY_APPLIED
```

The caller retries only retryable items; permanent rejections go to error logs or remediation flows. Results must bind to **each item's unique ID**. Never rely on "the second response matches the second request item" unless the API contract explicitly guarantees positional alignment.

### 3.3. Unknown State from Lost Acknowledgment

```text
Client -> sends [A,B,C,D] -> server
Server -> commits A,B, then network drops
Client <- timeout, no outcome list
```

The client **does not know** which items committed. Resending with the **same event ID/idempotency key** can be safe **if the backend performs commit-bound deduplication**. Without backend dedup, timeouts leave no certainty; reconciliation/checkpoint APIs or manual exception handling may be required.

## 4. What Is Idempotency?

A state transformation \(f\) is **idempotent** if applying it multiple times produces the same result as applying it once:

\[
f(f(x))=f(x)
\]

Examples:

```text
set status = "COMPLETED":
  call 1 -> COMPLETED
  call 2 -> COMPLETED

increase completedCount by 1:
  call 1 -> +1
  call 2 -> +2
```

**Setting the same target value** is typically idempotent regarding **final field value**, yet does not automatically make the whole operation idempotent if every call also sends emails, writes duplicate audit logs, bumps versions, or triggers other side effects.

**Incrementing**, **debiting**, **appending events**, or **sending notifications** are usually non-idempotent under uncontrolled retries.

### 4.1. Inherent Idempotency vs. Idempotent by Key

Two ways to achieve safe retries:

**Inherently idempotent operations:**

```text
SET progress = 100
SET active = false
SET membership contains learnerId
```

Caution: `SET progress = 100` can clobber newer updates (e.g., progress already at 120). Correctness still demands checking **versions**, write ownership, and business ordering; idempotency alone does not guarantee total correctness.

**Non-idempotent operations protected by event keys:**

```text
Event E101: INCREMENT progress by 3
  E101 unseen -> add 3 and store E101 committed
  E101 seen   -> do not add again
```

This second pattern is often called **idempotent processing**, **idempotent effect**, or **deduplication**: replaying the same event yields its business effect only once.

### 4.2. Progress Table Example

Initially:

```text
(learner=7, course=9) -> completedUnits = 12
```

Receiving event `evt-4242` with `delta=3`:

```text
First run:  12 -> 15, store receipt evt-4242
Retry 1:    15 -> 15, recognize evt-4242
Retry 2:    15 -> 15, recognize evt-4242
```

After repeated sends, the result stays **15**, provided **storing the receipt and updating progress occur in the same transaction** or atomic primitive.

If the receipt is written after adding and a crash hits in between, retries will double-add.

## 5. Idempotency Keys Must Be Stable per Logical Action

An idempotency key should identify **a single logical action**, not a single HTTP attempt.

Example:

```text
Business event: completion of lesson attempt 9876
eventId = "completion-9876"

Attempt 1: POST eventId=completion-9876
Attempt 2: POST eventId=completion-9876
Attempt 3: POST eventId=completion-9876
```

Generating a fresh UUID on every retry:

```text
Attempt 1: eventId=random-A
Attempt 2: eventId=random-B
```

causes the backend to treat them as **two distinct valid actions**, defeating event-ID deduplication.

### 5.1. Three Identifiers Not to Confuse

| Identifier | Represents | Changes across retries? |
| --- | --- | --- |
| **Business event ID** | One logical action, one item | **No** |
| **Batch/request ID** | Group of items in one send | May stay or change per contract |
| **Attempt ID** | One specific send attempt | Usually yes |

**Batch-level** idempotency keys are safe only when the server binds the key to **the exact same item set and payload**. Retrying a **subset** under the original batch key can lead the server to treat the subset as a duplicate of the old request and skip remaining items.

For partial failures, **per-item idempotency keys** reconcile much more cleanly, while batch IDs mainly serve tracing.

### 5.2. Key Scope and Lifecycle

`evt-123` in Tenant A is not necessarily the same event as `evt-123` in Tenant B. Scope keys explicitly:

```text
dedupKey = (tenantId, sourceSystem, eventId)
```

Define:

- Uniqueness scope: per-tenant, per-service, or global.
- Retention lifetime of stored keys.
- Behavior when the same key arrives with a different payload.
- Whether keys may ever be reused after expiration.
- Archival and pruning policies to bound storage growth.

**Dedup retention must cover at least the published retry/replay window**, plus any historical replay policy. If receipts expire before an old event replays, the backend can re-apply it.

### 5.3. Same Key, Different Payload

Suppose we previously received:

```text
eventId=E20, learner=7, course=9, delta=3
```

Next time:

```text
eventId=E20, learner=7, course=9, delta=30
```

You cannot silently treat the second payload as a valid retry; the same ID now carries **two conflicting business meanings**.

A clear policy:

- Key exists and payload matches: return `ALREADY_APPLIED`.
- Key exists and payload differs: return `KEY_CONFLICT` or a structured business error.
- Never re-apply in either case.
- Log/trace safely without exposing sensitive fields.

You can store a **fingerprint/hash of the canonicalized payload**, provided canonicalization rules, covered fields, and hash-collision risks are managed. Hashing never replaces authorization checks.

## 6. Per-Item Outcomes Are a Data Contract

A helpful response binds statuses to item identifiers for caller reconciliation:

```json
{
  "batchId": "batch-91",
  "results": [
    {"eventId": "E101", "status": "APPLIED"},
    {"eventId": "E102", "status": "ALREADY_APPLIED"},
    {"eventId": "E103", "status": "RETRYABLE_FAILURE"},
    {"eventId": "E104", "status": "PERMANENT_REJECTION"}
  ]
}
```

Suggested statuses:

| Status | Meaning | Typical action |
| --- | --- | --- |
| `APPLIED` | Effect committed | Do not retry this item |
| `ALREADY_APPLIED` | Matching receipt already exists | Treat goal as achieved |
| `RETRYABLE_FAILURE` | Transient issue permitting retry | Retry with same event ID and payload |
| `PERMANENT_REJECTION` | Unrecoverable by resending unchanged | Fix data / route to error handling |
| `KEY_CONFLICT` | Same ID, differing payload | Stop and investigate |
| `UNKNOWN` | No reliable confirmation | Reconcile or safely retry via dedup |

Status names are not universal standards; APIs must define exact semantics, especially whether `RETRYABLE_FAILURE` guarantees **uncommitted** or means **commit unknown**.

### 6.1. Why Not Rely on Response Array Indices?

If the backend processes in parallel or reorders items, responses can arrive out of request order. Mapping `results[2]` to `input[2]` without a contractual alignment guarantee risks retrying the wrong event.

In DOP, **IDs link records**, whereas array indices are internal positions that shift under partitioning, sorting, compaction, and concurrency.

### 6.2. Clients Must Verify Result Completeness

If a request sent 100 items and the response lists 98 results, clarify whether the missing 2 items are:

- `UNKNOWN`, needing reconciliation or safe deduped retry;
- Unprocessed due to fail-fast contract rules;
- Truncated response rendering the entire response untrustworthy.

**Never assume an item missing from a response failed cleanly and resend it under a fresh ID.**

## 7. Classifying Errors Before Retrying

A sound strategy differentiates failure classes.

| Category | Examples | Retry unchanged? |
| --- | --- | --- |
| Transient transport | Connection drop, timeout, gateway glitch | Yes, **same key**, since commit may be unknown |
| Throttling | Rate limit, `429` if API uses it | Follow API backoff/`Retry-After` headers |
| Server overload | `503`, certain `5xx` | Bounded retries with backoff and jitter |
| Validation | Missing required field, out-of-range value | No, fix the payload |
| Authorization | Forbidden, expired token | Do not retry indefinitely; fix auth/permissions |
| Business conflict | Stale version, ID payload mismatch, invalid state | Follow contract: reconcile or fix logic |
| Permanent missing | Entity absent in authoritative source | Do not spin forever absent eventual creation |
| Unknown commit | Lost acknowledgment | Retry with same ID if backend dedups, or query status |

**HTTP status codes alone do not reveal per-item state.** A `200` can still carry item-level errors; a `500` does not prove nothing committed; `409` can mean either duplicate already applied or a business conflict depending on API semantics.

## 8. Backoff, Jitter, and Retry Caps

Immediate retries cause **retry storms** when downstream is already overloaded. A common delay formula:

\[
d_k = \min(d_{\max}, d_0 2^{k})
\]

where `k` is retry count so far. Add **jitter** so clients do not synchronize and hammer the server together.

Illustrative schedule:

```text
Initial delay: 100 ms
Max delay:     5 s

Retry 0 -> 100 ms + jitter
Retry 1 -> 200 ms + jitter
Retry 2 -> 400 ms + jitter
Retry 3 -> 800 ms + jitter
...
```

You need not follow this exact curve; obey `Retry-After` headers and target API policies.

### 8.1. Bound Total Attempts and Item Age

A complete policy defines:

- `maxAttempts`: maximum send attempts.
- `maxElapsedTime`: total time budget for an item.
- `baseDelay`, `maxDelay`, jitter.
- Which error classes are retryable.
- Item/byte caps on retry queues.
- Dead-letter or reconciliation flow once retries exhaust.
- `eventId` preserved across every attempt.

Once retries exhaust, an item is not necessarily "permanently failed in business terms"; its outcome may be **undetermined**. Retain enough metadata to reconcile and never report success without proof.

### 8.2. Retry a Subset or the Entire Batch?

- With **complete, trustworthy per-item outcomes**, retry only items needing retry.
- With **a completely lost acknowledgment**, retrying the whole batch **can** be safe if the backend deduplicates per item.
- If the API supports only batch-level idempotency, preserve **identical batch ID, membership, and payloads**.
- If the backend lacks dedup, query status/reconcile before retrying, or accept documented guarantee limits.

## 9. Atomic Rule: Receipts and Business Effects Must Commit Together

A dedup table works only when the receipt commits **across the same atomic boundary** as the business effect.

**Wrong:**

```text
1. UPDATE completed_units += 3
2. Crash
3. INSERT receipt(eventId)
```

After crash, progress incremented without a receipt. Retries will add it a second time.

**Also wrong:**

```text
1. INSERT receipt(eventId)
2. Crash
3. UPDATE completed_units += 3
```

Retries see the receipt and skip, yet progress never incremented.

**Correct in principle:**

```text
BEGIN TRANSACTION
  check/insert unique receipt
  only if receipt is new:
      apply business effect
COMMIT both changes
```

If the transaction rolls back, both receipt and effect roll back. If it commits, both exist together.

### 9.1. Avoid Non-Atomic Check-Then-Insert

Naive logic:

```text
if not exists(eventId):
    updateProgress()
    insertReceipt(eventId)
```

Two concurrent workers can both observe `not exists` before either inserts a receipt, **double-applying progress**. Enforce unique constraints and transactions/atomic updates rather than a separate leading `SELECT`.

## 10. Illustrative PostgreSQL: Transactional Deduplication

Minimal schema assuming globally unique event IDs:

```sql
CREATE TABLE processed_progress_events (
    event_id      TEXT PRIMARY KEY,
    learner_id    BIGINT NOT NULL,
    course_id     BIGINT NOT NULL,
    delta         BIGINT NOT NULL CHECK (delta > 0),
    payload_hash  TEXT NOT NULL
);

CREATE TABLE course_progress (
    learner_id     BIGINT NOT NULL,
    course_id      BIGINT NOT NULL,
    completed_units BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (learner_id, course_id)
);
```

Applying new events can use `INSERT ... ON CONFLICT DO NOTHING RETURNING` so effects apply only when the receipt inserts:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO processed_progress_events (
        event_id,
        learner_id,
        course_id,
        delta,
        payload_hash
    )
    VALUES (
        :event_id,
        :learner_id,
        :course_id,
        :delta,
        :payload_hash
    )
    ON CONFLICT (event_id) DO NOTHING
    RETURNING learner_id, course_id, delta
)
INSERT INTO course_progress AS cp (
    learner_id, course_id, completed_units
)
SELECT learner_id, course_id, delta
FROM accepted
ON CONFLICT (learner_id, course_id)
DO UPDATE SET
    completed_units =
        cp.completed_units + EXCLUDED.completed_units;

COMMIT;
```

For a new event ID, the `accepted` CTE yields one row and updates progress. For an existing ID, `accepted` yields zero rows, preventing a second increment.

**Mandatory caveat:** the query above **does not detect** same `event_id` with a differing payload; it only blocks duplicate application. Real APIs must inspect and compare stored fingerprints/values to return `ALREADY_APPLIED` when equal or `KEY_CONFLICT` when different—inside a concurrency-safe transaction protocol rather than labeling every conflict a harmless duplicate.

### 10.1. Atomicity Belongs to the Database, Not the HTTP Batch

Processing each event in its own transaction lets a 100-item request commit 40 transactions before failing. That yields **partial success**, even though each item is atomic.

To make all 100 items **all-or-nothing**, wrap the entire batch in one transaction and accept the locking/size trade-offs of large transactions. Reflect each choice in the API response.

### 10.2. Business Constraints Still Apply

The example allows arbitrary non-negative `completed_units` increments. A real learning system might enforce `completed_units <= assigned_units`, check permissions, check lesson versions, or reject non-existent learners.

Enforce those constraints **within the same commit boundary** when required. Idempotency stops *the same event* from repeating, not two distinct event IDs from producing invalid totals.

## 11. Java 17: Simulating Partial Commit and Lost Acknowledgment

This program demonstrates the most dangerous scenario: the first send **commits two items** and throws. The client receives no per-item outcomes and resends **the entire batch with original event IDs**.

Simulated backend `InMemoryLedger`:

- `processedById` stores receipts holding the **full committed event content**.
- `totals` holds completion counts by `(learnerId, courseId)`.
- `apply` checks duplicates and payload conflicts under a simple lock.
- New items add once; retries of the same event return `ALREADY_APPLIED`.

**Warning:** `synchronized` guards one JVM process only; data vanishes on restart and simulates neither durability nor database transactions. Production code must use transactional/constraint-backed storage or a verified commit protocol.

Save as `PartialFailureBatchDemo.java` and run on Java 17 or newer:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class PartialFailureBatchDemo {
    private PartialFailureBatchDemo() {}

    public record ProgressEvent(
            String eventId,
            long learnerId,
            long courseId,
            int delta
    ) {
        public ProgressEvent {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "eventId must not be blank"
                );
            }
            eventId = eventId.strip();

            if (learnerId <= 0 || courseId <= 0 || delta <= 0) {
                throw new IllegalArgumentException(
                        "learnerId, courseId, delta must be positive"
                );
            }
        }
    }

    public record ProgressKey(long learnerId, long courseId) {}

    public enum Outcome {
        APPLIED,
        ALREADY_APPLIED
    }

    public static final class InMemoryLedger {
        private final Map<String, ProgressEvent> processedById =
                new HashMap<>();

        private final Map<ProgressKey, Long> totals =
                new HashMap<>();

        // Single lock protects both receipt and effect.
        // Illustrative only; not durable across restarts.
        public synchronized Outcome apply(ProgressEvent event) {
            ProgressEvent previous =
                    processedById.get(event.eventId());

            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                            "KEY_CONFLICT: " + event.eventId()
                    );
                }
                return Outcome.ALREADY_APPLIED;
            }

            ProgressKey key = new ProgressKey(
                    event.learnerId(), event.courseId()
            );

            long next = Math.addExact(
                    totals.getOrDefault(key, 0L),
                    event.delta()
            );

            totals.put(key, next);
            processedById.put(event.eventId(), event);

            return Outcome.APPLIED;
        }

        public synchronized long total(
                long learnerId, long courseId
        ) {
            return totals.getOrDefault(
                    new ProgressKey(learnerId, courseId),
                    0L
            );
        }

        public synchronized int processedCount() {
            return processedById.size();
        }
    }

    public static final class AmbiguousResponse
            extends RuntimeException {
        public AmbiguousResponse(String message) {
            super(message);
        }
    }

    public static final class UnreliableEndpoint {
        private final InMemoryLedger ledger;

        private boolean loseFirstResponseAfterTwo = true;
        private int requestCount;

        public UnreliableEndpoint(InMemoryLedger ledger) {
            this.ledger = ledger;
        }

        public void send(List<ProgressEvent> batch) {
            requestCount++;
            int acceptedInThisCall = 0;

            for (ProgressEvent event : batch) {
                ledger.apply(event);
                acceptedInThisCall++;

                if (loseFirstResponseAfterTwo
                        && acceptedInThisCall == 2) {
                    loseFirstResponseAfterTwo = false;

                    // 2 events already committed, yet client
                    // receives only a connection error.
                    throw new AmbiguousResponse(
                            "Lost response after two items"
                    );
                }
            }
        }

        public int requestCount() {
            return requestCount;
        }
    }

    public static void main(String[] args) {
        InMemoryLedger ledger = new InMemoryLedger();
        UnreliableEndpoint endpoint =
                new UnreliableEndpoint(ledger);

        List<ProgressEvent> batch = List.of(
                new ProgressEvent("evt-1001", 101, 201, 3),
                new ProgressEvent("evt-1002", 101, 201, 2),
                new ProgressEvent("evt-1003", 102, 201, 4),
                new ProgressEvent("evt-1004", 101, 201, 1)
        );

        boolean acknowledged = false;
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                endpoint.send(batch);
                acknowledged = true;
                break;
            } catch (AmbiguousResponse ex) {
                // Demo retries immediately for deterministic results.
                // Production needs backoff, jitter,
                // deadlines, and a retry budget.
                if (attempt == 3) {
                    throw ex;
                }
            }
        }

        if (!acknowledged) {
            throw new AssertionError("Not acknowledged");
        }

        // Simulate accidental duplicate resend by client.
        endpoint.send(batch);

        if (ledger.processedCount() != 4
                || ledger.total(101, 201) != 6L
                || ledger.total(102, 201) != 4L) {
            throw new AssertionError(
                    "An event was lost or double-counted"
            );
        }

        boolean conflictDetected = false;
        try {
            ledger.apply(
                    new ProgressEvent(
                            "evt-1001", 101, 201, 99
                    )
            );
        } catch (IllegalArgumentException ex) {
            conflictDetected = ex.getMessage()
                    .startsWith("KEY_CONFLICT:");
        }

        if (!conflictDetected) {
            throw new AssertionError(
                    "Must reject same key with different payload"
            );
        }

        System.out.println(
                "Endpoint call count: "
                        + endpoint.requestCount()
        ); // 3

        System.out.println(
                "Unique committed events: "
                        + ledger.processedCount()
        ); // 4

        System.out.println(
                "Learner 101 total: "
                        + ledger.total(101, 201)
        ); // 6

        System.out.println(
                "Learner 102 total: "
                        + ledger.total(102, 201)
        ); // 4
    }
}
```

### 11.1. Concrete Timeline

```text
Attempt 1: [1001,1002,1003,1004]
  1001 -> APPLIED (+3 for learner 101)
  1002 -> APPLIED (+2 for learner 101)
  response dropped after second item

Attempt 2: resend same batch, same eventIds
  1001 -> ALREADY_APPLIED (no +3)
  1002 -> ALREADY_APPLIED (no +2)
  1003 -> APPLIED (+4 for learner 102)
  1004 -> APPLIED (+1 for learner 101)

Attempt 3 at end of demo: full replay
  1001..1004 -> all ALREADY_APPLIED

Result:
  learner 101 = 3+2+1 = 6
  learner 102 = 4
  unique receipts = 4
```

If retries minted new event IDs, `InMemoryLedger` could not recognize that two requests represent the same action, and counts would inflate.

### 11.2. Why This Code Is Not a Production Exactly-Once Guarantee

- `HashMap` lives purely in RAM; restarts lose all receipts.
- `synchronized` does not coordinate across multiple server instances.
- Updating `totals` and `processedById` lacks durable transactions against OOM/process crashes.
- Lacks authentication, rate limiting, persistence, and replay policies.
- Lacks retry scheduling; the demo injects one transient error only.
- Lacks per-item rejection handling inside batches.

The example solely proves **the business logic of per-event dedup and same-ID retries**. In production, rely on transactions or atomic primitives in authoritative data stores.

### 11.3. Separating Data from Processing

`ProgressEvent` is an **immutable value** expressing the item contract. `InMemoryLedger` owns mutable state and update invariants. `UnreliableEndpoint` is the fault-prone communication boundary; the client keeps the immutable input batch for resending.

This embodies DOP: events are represented explicitly, application logic stays decoupled from networking, and mutation concentrates in **one owner**. `InMemoryLedger` can be swapped for a transactional store without touching event definitions.

## 12. Partial Responses: Retrying Only What Needs Retrying

When an endpoint returns reliable per-item results, callers build a retry list from statuses:

```java
enum ItemStatus {
    APPLIED,
    ALREADY_APPLIED,
    RETRYABLE_FAILURE,
    PERMANENT_REJECTION,
    KEY_CONFLICT,
    UNKNOWN
}

record ItemAck(
        String eventId,
        ItemStatus status,
        String reason
) {}
```

Workflow:

1. Build `Map<eventId, originalEvent>` from inputs, rejecting conflicting duplicate IDs.
2. Match `ItemAck` by **event ID**, never position.
3. Drop `APPLIED` and `ALREADY_APPLIED` items from the retry queue.
4. Route `PERMANENT_REJECTION` or `KEY_CONFLICT` to error/reconciliation flows; never auto-retry unchanged.
5. Enqueue `RETRYABLE_FAILURE` or `UNKNOWN` for retry with **the original payload and ID**, provided the backend deduplicates.
6. If the response omits or duplicates item results, treat it as a **contract violation or UNKNOWN** rather than misattributing outcomes.
7. Persist checkpoints/state durably if crash recovery is required.

### 12.1. Pseudocode Partitioning Retry Data

```text
ackById = validateAndIndex(response.results)
retry = []
permanent = []

for event in requestBatch:
    ack = ackById.get(event.eventId)

    if ack is APPLIED or ALREADY_APPLIED:
        markDone(event.eventId)
    else if ack is RETRYABLE_FAILURE or UNKNOWN or missing:
        retry.add(event)  // keep original eventId intact
    else:
        permanent.add(event, ack.reason)

persistCheckpoint(retry, permanent, done)
```

**Only do this if response completeness and acknowledgment semantics are clearly specified by the API.** When responses and batch memberships span multiple attempts, include `batchId`, `attemptId`, and versions/tracing for reconciliation.

### 12.2. "Missing from Response" Does Not Mean "Uncommitted"

If the server can commit an item before losing the result, a missing acknowledgment means **unknown**. Queuing it for retry is safe only with per-item dedup or an equivalent status-lookup procedure.

## 13. Retry Queues and Data Lifecycle

Retries are more than a `for` loop. Long-running systems need explicit state lifecycles:

```text
NEW
 |
 v
READY
 |
 v
SENDING
 |----------> ACKED / APPLIED
 |
 +----------> WAITING_RETRY --(deadline)--> READY
 |
 +----------> PERMANENT_REJECTION
 |
 +----------> UNKNOWN_NEEDS_RECONCILIATION
```

A retry record might hold:

```text
eventId
payload / payloadVersion
attemptCount
nextAttemptAt
createdAt
lastErrorClass
partitionKey
state
```

Never change `eventId` when incrementing `attemptCount`. Also never include `nextAttemptAt` inside the business payload checked for idempotency; it is transport metadata.

### 13.1. Bounded Queues

If downstream goes dark while producers emit 20,000 events/s, retry queues can swell unboundedly.

Bounds to enforce:

- Max queued items and max queued bytes.
- Max in-flight batches or bytes.
- Rate limits and backpressure.
- Batch size/byte caps matching target APIs.
- Caps on active retries so retries do not starve fresh traffic.
- Explicit overflow rules: block, return errors, spill to disk, or reject per contract.

For critical data, **never silently drop events**. If dropping is permitted by business rules, meter and report losses.

### 13.2. Dead-Letter Queues and Poison Items

An item that consistently breaks batches is a **poison item**. Retrying the entire batch endlessly blocks healthy items.

Strategies:

1. Return per-item statuses to isolate poison items immediately.
2. After bounded attempts, move poison items to a dead-letter queue with reasons.
3. Allow fixing schemas/payloads and emitting **a new event** if the action itself changed.
4. Keep an audit trail of the original item to avoid resolving duplicates erroneously.

Binary-splitting a batch to locate a bad item works **only if backend semantics permit it**; when calls carry non-idempotent side effects, splitting and resending blindly duplicates data.

## 14. Ordering and Idempotency Are Two Separate Problems

Event-ID dedup prevents the same event from applying twice, yet **does not enforce ordering between two distinct events**.

Example:

```text
E1: SET progress = 40
E2: SET progress = 80
```

If E2 commits first and E1 arrives late, state can revert to 40. Applying every event once **is still wrong** when business order requires monotonic progress.

Options:

- Per-entity **sequence numbers/versions**, rejecting stale updates.
- **Compare-and-swap** on expected version inside transactions.
- **Monotonic updates** when valid per contract, e.g., `progress = max(progress, incoming)`.
- **Partition by learner/course** and process serially per key.
- Define commutative/associative operations if free parallelism is desired.

### 14.1. Commutativity Differs from Idempotency

Integer addition over two distinct deltas commutes absent overflow or side effects:

```text
+3 then +5 = +5 then +3
```

Yet it is **not idempotent**:

```text
+3 then retry +3 = +6
```

Conversely, `SET progress = 40` is idempotent on replay yet **does not commute** with `SET progress = 80`.

Hence both **dedup** and **ordering** must be designed explicitly—neither substitutes for the other.

## 15. Warning About Transactions Spanning Databases and External Side Effects

Suppose a single operation must:

1. Write progress to the database.
2. Send a "Lesson completed" email.

If the DB commits and the server crashes before sending the email, the email is lost. If the email sends first and the DB rolls back, the email went out for uncommitted progress. A standard SQL transaction cannot make arbitrary external email APIs atomic with DB commits.

### 15.1. Transactional Outbox

A common pattern:

```text
BEGIN TRANSACTION
  insert event receipt
  update progress
  insert outbox message "course completed"
COMMIT
          |
          v
Outbox relay publishes message to queue/email service
          |
          v
Consumer processes with its own dedup
```

The outbox row and business update commit together. The relay may publish twice if it crashes after publishing before marking sent, so consumers still require **idempotency keys**.

**Outboxes improve forwarding reliability**, not magic cross-system exactly-once delivery. For emails, a dedicated sent-receipt table keyed by notification ID may be needed; email providers also vary in idempotency support.

## 16. Deduplication Has Memory and Storage Costs

Every processed event leaves a receipt or trace for matching. At millions of events/day, dedup tables grow fast.

Manage:

- Retention windows and TTLs.
- Indexes/unique constraints on chosen keys.
- Fingerprint and metadata sizes.
- Partitioning by tenant/time where suitable.
- Archival or compaction jobs.
- Historical replay and audit requirements.
- Receipt lookup impact on read/write latency.

### 16.1. When TTL Is Shorter Than Replay Horizons

Suppose receipts live 7 days while backups can replay 30-day-old events. A replayed 30-day event appears **new** after day 7.

Mitigations include retaining receipts longer, keeping durable ledgers, rebuilding from versioned state, or enforcing a **published bounded-replay contract**. No short TTL is unconditionally safe against unbounded historical replays.

### 16.2. Large Batches Cut Overhead Yet Expand Failure Blast Radius

A 10,000-item batch reduces call counts, yet:

- Retries resend far more bytes when responses drop.
- Large transactions hold locks longer.
- Finding poison items gets harder if APIs report only aggregate errors.
- RAM spikes if many batches sit in-flight.
- Reconciliation and failure-path P99 rise.

Pick batch sizes not just by happy-path throughput, but also by **failure granularity, retry cost, and memory budgets**.

## 17. DOP, SoA, Locality, and Batch State Representation

A batch processor can organize retry metadata in columns:

```text
eventIds[]       : event identifiers
entityIds[]      : business IDs
deltas[]         : update values
attemptCounts[]  : retry counters
nextRetryAt[]    : earliest retry timestamps
statuses[]       : normalized statuses
```

A hot scheduling loop can scan `statuses[]` and `nextRetryAt[]` to pick ready items while keeping heavy payloads separate until actual sending.

Maintain **row alignment**: `eventIds[i]` and `statuses[i]` must belong to the same event. When sorting by `nextRetryAt` or compacting queues, apply a **shared permutation** across all columns or reference by stable index/ID.

### 17.1. Separating Pure Processing from Commit Operations

A DOP pipeline can flow as:

```text
Raw input
   |
   v
parse + validate -> Immutable Command/Event
   |
   v
partition / group by destination
   |
   v
build batch (no business mutation)
   |
   v
transactional apply + dedup
   |
   v
typed item results
   |
   v
classify retry / permanent / done
```

Input validation runs early to stop poison items from failing large batches. Yet constraints depending on **current state** must still enforce at the commit boundary, never solely on the client.

### 17.2. SIMD Does Not Solve Idempotency

SoA and SIMD can speed up parsing, simple validation, status filtering, or numeric batch math. They cannot make receipt persistence atomic with business effects.

Hardware optimization is separate; secure **commit correctness** before tuning throughput.

## 18. ECS and Batched Commands Across Many Entities

In **Entity–Component–System (ECS)**, commands may batch by archetype or system:

```text
MOVE commands   -> Position system
DAMAGE commands -> Health system
```

Yet if one entity receives:

```text
C1: create entity
C2: add Position
C3: update Position
C4: destroy entity
```

ordering matters. Grouping by command type and running C3 before C2 breaks results. Moreover, archetype migrations shift dense slots, making cached slots invalid as durable IDs.

Solutions:

- Give commands unique event IDs, stable entity IDs, and versions where needed.
- Partition by entity or non-conflicting command groups.
- Preserve critical ordering inside partitions.
- Re-resolve entity IDs or generational handles across layout changes.
- Handle duplicates/retries at the command ingestion boundary.

DOP never trades correctness merely to feed a wider SIMD batch.

## 19. Benchmarks Must Include Failure Paths

Benchmarks sending only clean batches miss retry, dedup, and partial-failure overhead.

Test multiple scenarios:

| Scenario | Goal |
| --- | --- |
| 0% errors, no duplicates | Baseline batching and dedup cost |
| 1% duplicates | Measure receipt lookup and `ALREADY_APPLIED` path |
| 10% duplicates | Test realistic source replay traffic |
| Error before commit | Verify clean full-batch retry |
| Error after partial commit | Zero double-counting, zero skips |
| Error after full commit before ACK | Replay triggers zero new effects |
| Single item validation failure | Classified permanent without blocking healthy items |
| `429` throttling / overload | Backoff and bounded queues |
| Worker crash/restart | Durable checkpoints and receipts |
| Out-of-order events | Versioning/ordering preserves invariants |

### 19.1. Crucial Metrics

- **Unique events applied/s**, not just HTTP requests/s.
- Batch size and byte distributions.
- Duplicate detection rate.
- Partial success rate and `UNKNOWN` item counts.
- Retry attempts/item and retry amplification.
- Queue depth/bytes, item age, and time-to-recovery.
- End-to-end P50/P95/P99, especially under errors.
- Same-key payload conflict counts.
- Dead-letter counts and outbox lag.
- DB transaction latency, lock contention, index size.
- Client CPU, RAM, allocations, and GC.

**Higher throughput paired with rising double-counted events is an invalid optimization.**

### 19.2. Measuring Total Cost Instead of Only the Hot Path

Cost model:

```text
TotalCost =
    ValidationCost
  + BatchingCost
  + CommitAndDedupCost
  + RetryCost
  + QueueCost
  + ReconciliationCost
```

Large batches lower `BatchingCost` while inflating `RetryCost` and P99 latency. Small batches shrink blast radius while raising calls/s. Evaluate under realistic failure distributions and loads, not idealized inputs alone.

## 20. Common Mistakes

**1. Treating timeout as proof of non-commit.** A lost response never proves no effect occurred.

**2. Minting new event IDs on each retry.** Backends see distinct actions.

**3. Deduplicating only by batch ID while retrying subsets.** Changing payloads/memberships invalidates batch-level keys.

**4. Writing receipts and business updates in separate transactions.** Crashes between them lose or duplicate effects.

**5. Checking `exists` outside a transaction before incrementing.** Concurrent workers race past the check.

**6. Failing to detect same ID with different payloads.** Masks upstream bugs or corrupts data.

**7. Using response array indices to match IDs.** Parallel backends reorder items.

**8. Retrying every error.** Validation, authorization, and key-conflict errors never heal by resending unchanged.

**9. Retrying without backoff or limits.** Triggers retry storms, fills queues, and crushes struggling sinks.

**10. Assuming `SET x=v` idempotency implies correctness.** Late older events can overwrite newer state.

**11. Assuming dedup preserves ordering.** Distinct event IDs can still commit out of order.

**12. Sending emails inside DB transactions expecting atomicity.** Use outboxes and consumer dedup for external side effects.

**13. Expiring receipts too early.** Historical replays past TTL re-apply old events.

**14. Benchmarking only the happy path.** Hides retry, partial-failure, queue, and conflict overhead.

**15. Calling an in-RAM `HashSet` "exactly-once."** Restarts or multi-instance deployments lose or fail to share dedup history.

**16. Grouping by processing key while forgetting business order.** Reordering corrupts results.

## 21. Practice Exercises

### 21.1. Exercise 1 — Classifying Outcomes

Batch:

```text
E1 -> APPLIED
E2 -> ALREADY_APPLIED
E3 -> RETRYABLE_FAILURE
E4 -> PERMANENT_REJECTION
E5 -> UNKNOWN
```

Group into:

- Completed, do not resend.
- Retry with same ID.
- Route to data fix or dead-letter queue.
- Reconcile commit state.

**Hint:** E1/E2 completed; E3 retries; E4 must not retry unchanged; E5 needs dedup/reconciliation first, or same-ID retry when backend guarantees idempotent effects.

### 21.2. Exercise 2 — Tracing a Partial Commit

Initial progress = 10. Batch:

```text
E101: +2
E102: +3
E103: +5
```

First call commits E101 and E102 then times out. Second call resends all three with original event IDs.

1. What is the correct final progress?
2. Which receipts must the backend store?
3. If the client generates fresh IDs on attempt 2, what can progress become?
4. If E102's receipt failed to commit alongside its increment, what failure occurs?

**Hint:** correct total is 20. With fresh IDs, re-applying all three gives 25; if E101/E102 committed without persisted receipts, those increments double-count.

### 21.3. Exercise 3 — Idempotent Operations and Ordering

Two operations:

```text
A: SET progress = 40
B: SET progress = 80
```

And two others:

```text
C: INCREMENT progress BY 3
D: INCREMENT progress BY 5
```

Analyze:

1. Does replaying A change the value after the first run?
2. Does B then A match A then B?
3. Do C and D commute absent overflow or other side effects?
4. Is replaying C twice idempotent?
5. How do `eventId` and version together keep progress accurate?

### 21.4. Exercise 4 — Extending the Java Program

Starting from `PartialFailureBatchDemo`, add:

1. An `ItemAck` list returning per-event-ID outcomes.
2. One invalid item returning `PERMANENT_REJECTION`.
3. Client retrying only `RETRYABLE_FAILURE` or `UNKNOWN`.
4. A test verifying same event ID with different payload is rejected.
5. A test resending the same batch 10 times with unchanged total progress.
6. A per-item retry counter and final status.

**Hint:** separate per-item outcomes from `List<ProgressEvent>` and never mutate event IDs when incrementing `attemptCount`.

### 21.5. Exercise 5 — Designing a SQL Transaction

Given:

```text
progress_events(event_id PRIMARY KEY, payload_hash, ...)
course_progress(learner_id, course_id, total_units)
```

Write transaction pseudocode to:

1. Insert receipt if new.
2. Apply delta if new.
3. Compare fingerprint if ID already exists.
4. Return conflict if fingerprint differs.
5. Commit atomically.
6. Describe what happens when two workers receive the same event concurrently.

**Hint:** unique constraints are essential; `SELECT` before `INSERT` fails to prevent races.

### 21.6. Exercise 6 — Transactional Outbox

When a learner finishes a course, the system must update the DB and send a notification.

1. Why is sending the email before the transaction error-prone?
2. Why can sending after commit without an outbox still lose the email?
3. What data must commit in the same transaction as the outbox row?
4. Why can the outbox relay deliver a message multiple times?
5. Which ID should the consumer use to stop duplicate emails?

### 21.7. Exercise 7 — Idempotency Key Retention

A system allows event retries for 14 days, yet backups can replay from 90 days ago.

1. Is retaining receipts for 7 days safe?
2. Does 14-day retention cover backup replays?
3. What policies are needed when replaying old events?
4. Can versioned state/snapshots or historical ledgers prevent double-counting?
5. Which metadata helps reconcile an event?

### 21.8. Exercise 8 — Queues and Batch Size Under Sink Failures

A pipeline receives 5,000 events/s while the sink processes only 3,000 events/s for 30 seconds.

1. Without backpressure, roughly how many events back up?
2. Why can larger batches amplify memory under retries?
3. Specify `maxQueuedBytes`, `maxInFlight`, and producer behavior when full.
4. Name metrics tracking recovery time.
5. If one tenant causes 90% of failures, should retry queues isolate by tenant?

**Hint:** at steady rates, a 2,000 events/s deficit accumulates ~60,000 items over 30 seconds before accounting for extra retries.

## 22. Self-Check Questions

1. Why can't a client timeout prove the server did not commit?
2. How do all-or-nothing and partial success differ?
3. When can a client safely retry an entire batch?
4. What does idempotency mean per equation \(f(f(x))=f(x)\)?
5. Is `INCREMENT +1` inherently idempotent?
6. Why must an event ID stay constant across attempts?
7. How can batch IDs and item IDs serve distinct roles?
8. How must same event ID with differing payloads be handled?
9. Why must per-item outcomes attach to IDs?
10. Why must receipts and business effects commit together?
11. Why is `SELECT exists` then increment unsafe under concurrent workers?
12. How do exactly-once delivery and exactly-once effect differ?
13. Which error classes must not be retried automatically unchanged?
14. What problem do backoff and jitter prevent?
15. Why doesn't dedup guarantee ordering across distinct event IDs?
16. What gap between database commits and publishing does a transactional outbox close?
17. Why do outbox consumers still need idempotency?
18. How must receipt TTL relate to replay windows?
19. How does DOP help represent retry state and batch results?
20. Which failure scenarios belong in benchmarks alongside the happy path?

## 23. Summary

**Partial failure and retries** are unavoidable in batch-processing design. A failed request never proves every item failed; the server may have committed some or all items before losing the acknowledgment. Safe client retries require **action-stable IDs**, **per-item outcomes**, clear error classification, and **deduplication atomically bound to business effects**.

Operations may be inherently idempotent or achieve **idempotent effect** via receipts/idempotency keys. Yet dedup alone does not enforce ordering, versioning, authorization, or business limits. For external side effects outside the database, consider a **transactional outbox** paired with consumer dedup.

Following **Data Oriented Programming**, model events, outcomes, and retry state as explicit contract-bound data; separate validation/transformation from commit; curb shared mutations and keep state ownership explicit. Only after handling **partial success, ambiguous acknowledgments, retries, ordering, and crash recovery** should you optimize batch sizes, SoA layouts, SIMD, and throughput. A sound pipeline **never silently loses or duplicates effects outside its contract and remains reconcilable under failure**—not just fast when everything goes right.
