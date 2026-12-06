# Retrying Unsuccessful Portions Without Creating Duplicate Records

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications practice accessing NoSQL storage models including **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). When data is written in batches, an error usually does not mean **the entire batch failed**: some records may have committed, a few items may be explicitly rejected, a few may not have been sent yet, and some may have been sent yet lost their response so their **outcome is unknown**. Resending everything without deduplication can create two documents, two relationships, or execute an irreversible side effect twice.

The core challenge of the **Batch Operations** chapter is:

> **How do we retry only what needs retrying, preserve the operation's identity, distinguish uncertain outcomes, and prove no duplicates appear across multiple workers, timeouts, or restarts?**

A sound solution must design **per-item semantics**, **deduplication locks at the authoritative source**, **a durable progress ledger**, **bounded retries**, **reconciliation for ambiguous cases**, and tests covering **concurrency/failures**. These matter far more than picking an API named `bulkWrite`, `pipeline`, `BATCH`, or `UNWIND`.

Learning objectives:

- Distinguish **confirmed success**, **retryable failure**, **permanent failure**, and **indeterminate outcome** for *each item*.
- Choose **business keys**, `operationId`, `payloadHash`, and uniqueness constraints so replays create no duplicates.
- Know when to retry a **subset** and when to **read and reconcile** before deciding.
- Understand transaction/atomicity boundaries of MongoDB bulk, Redis pipelines, Cassandra batches, and Neo4j transactions.
- Write a **Java batch processor** with bounded attempts, deadlines, backoff/jitter, a progress ledger, and restart-safe recovery.
- Design metrics, dead-letter queues (DLQs), negative tests, and evidence-backed fault injection.

This lesson illustrates Java 17+, corresponding Java drivers, and representative APIs. Real-world configurations, driver/server versions, write concerns, and topologies must be verified per environment. All data-mutating examples run only in an **isolated test database/tenant**. The scope is **correct batch handling at the application layer**, assuming no distributed transaction across MongoDB–Redis–Cassandra–Neo4j.

## 1. Scenario: Importing 1,000 Order Events

A system receives a batch of 1,000 `OrderCreated` events from an ingestion channel. Each event contains:

~~~json
{
  "tenantId": "shop-a",
  "eventId": "event-000123",
  "orderId": "O-101",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "payload": {
    "totalMinor": 1599000,
    "currency": "VND"
  }
}
~~~

Before writing, the pipeline may produce four projections:

~~~text
Input event (stable tenantId + eventId)
              |
              v
    Validate/schema + normalize
              |
              v
      Durable input/operation log
              |
              +---- MongoDB order-events
              +---- Redis projection/cache
              +---- Cassandra history
              +---- Neo4j Order relationships
              |
              v
     Progress + reconciliation
~~~

**Each store has its own write outcome.** Writing MongoDB does not prove Redis, Cassandra, or Neo4j succeeded. Placing all calls inside one Java method does not create a distributed transaction.

### 1.1. A Batch Fails After Partial Writes

Suppose **the batch written to a single store** breaks down as:

| Observed status | Illustrative item count | Meaning |
| --- | ---: | --- |
| `CONFIRMED_APPLIED` | 930 | Succeeded per chosen write concern/rules |
| `PERMANENT_REJECTED` | 20 | Schema/rule violation; do not retry payload as-is |
| `RETRYABLE_FAILED` | 30 | Failure with proof the request was unapplied or replay-safe via idempotency |
| `INDETERMINATE` | 20 | May have committed; response lost/timed out or source unconfirmed |
| **Total** | **1,000** | Exactly one status per item in the ledger |

If the program writes:

~~~java
try {
    bulkInsert(events);
} catch (Exception error) {
    bulkInsert(events); // WRONG: retries all 1,000 items!
}
~~~

then the 930 already-succeeded items may be written again. If `insertOne` generates fresh IDs, duplicates are guaranteed. If using Redis `INCR` or sending emails, repeating also **double-increments counters or duplicates side effects** even if a unique index exists in another store.

### 1.2. Never Equate "HTTP 500" with "0 Items Written"

An upload API may return HTTP 500 due to a socket timeout **after the server committed 970/1,000 items**. Checking only one status code cannot determine per-item state. Expose batch receipt and status lookup endpoints:

~~~text
POST /imports
  Idempotency-Key: import-2026-11-29-01

GET /imports/import-2026-11-29-01/status

=> batchStatus: PARTIAL
   applied: 930
   permanentRejected: 20
   retryableFailed: 30
   indeterminate: 20
~~~

These counts are examples, not a default contract of MongoDB or any driver. A batch may return **accepted** before backend processing finishes; the API must distinguish accepted/processing/finalized.

## 2. Defining an Item and Stable Identity

An item is **a business intent with its own identity**, not "row 15 in a Java array." When a batch is split, reordered, retried, or picked up by another worker, **array indices can change**, yet the operation's identity must stay constant.

~~~java
import java.util.Map;

record BatchItem(
    String tenantId,
    String operationId,
    String aggregateId,
    int schemaVersion,
    String canonicalPayloadHash,
    Map<String, Object> payload
) {}
~~~

An `operationId` should:

- Be assigned **once before the first send**.
- Stay stable across attempts, worker restarts, pagination, queue redeliveries, and recovery.
- Be **scoped by tenant** (e.g., unique key on `(tenantId, operationId)`) to avoid cross-tenant collisions.
- Bind to the **same meaning/payload**. Same ID with a different payload is a conflict, not a valid retry.
- Not depend on the item's position in a particular batch.
- Never be reused to describe a **new business intent** merely because two intents refer to the same Order.

### 2.1. Distinguishing Four Key Types

| Key | Example | Role |
| --- | --- | --- |
| **Business key** | `(tenantId, orderId)` | Identifies a business Order |
| **Operation ID** | `(tenantId, eventId)` | Identifies one event decision/application |
| **Batch ID** | `import-2026-11-29-01` | Groups items for progress tracking |
| **Attempt ID** | `attempt-5c8d` | Tracks one send attempt; never used for dedup |

Never swap `operationId` for `attemptId` on retry. If every attempt generates a new ID and the source uses it as the unique key, every attempt looks like a brand-new command.

### 2.2. Payload Hash: Catching Misused Idempotency Keys

~~~text
op=event-000123
  payload A -> canonicalHash=sha256:AAA -> APPLIED

retry op=event-000123
  payload A -> canonicalHash=sha256:AAA -> ALREADY_APPLIED

new request op=event-000123
  payload B -> canonicalHash=sha256:BBB -> CONFLICT
~~~

The hash must be computed from a **canonical representation of the decisive fields**, covering protected fields such as tenant, action, aggregate ID, quantity, currency, schema version, and normalized values. Never hash raw JSON text with arbitrary property order and conclude payloads differ; nor strip business-significant fields just to force hashes to match. SHA-256 is an example digest; hashing does not replace authentication, ACLs, or validation.

### 2.3. Deduplicate at the Authoritative Store, Not Only in Java Memory

~~~java
Set<String> seenInThisJVM = new HashSet<>();

if (seenInThisJVM.add(item.operationId())) {
    save(item); // Unsafe across 2 workers or restarts.
}
~~~

This `Set` can trim duplicates within an already-normalized batch, yet is **insufficient as an idempotency ledger**: another worker has its own `Set`, a JVM restart wipes state, and a network timeout after commit remains unsolved.

## 3. Classifying Per-Item Outcomes

Every item must be recorded based on **actual available proof**, never guessed from a generic exception:

| Outcome | Required proof | Action |
| --- | --- | --- |
| `CONFIRMED_APPLIED` | ACK meeting chosen write concern + contract; or reconciliation finds matching operation/payload | Do not resend "just to be sure" |
| `ALREADY_APPLIED` | Operation ID already exists **and payload matches** | Treat as successful command dedup |
| `PERMANENT_REJECTED` | Invalid schema, policy violation, misused ID | Record structured error; fix data/process |
| `RETRYABLE_FAILED` | Transient failure with retry budget and replay-safe operation | Retry this item with the same operation ID |
| `INDETERMINATE` | Timeout/lost ACK/unclear commit; insufficient proof | Check ledger/source; do not assert failed |
| `NOT_SENT` | Never sent through the driver or pipeline stage | May send for the first time when budget allows |

`NOT_SENT` and `RETRYABLE_FAILED` are not interchangeable: one item may sit queued **unsent**, while another was **sent and errored**. If a driver omits per-item ACKs, never fabricate a confirmed list by subtracting errors from total count.

### 3.1. Transient Errors Do Not Guarantee the Write Never Applied

A "network timeout" is a recoverable error class, yet the **write outcome** may be undetermined. For instance, the server wrote the data, then the connection dropped while returning the response. Therefore:

~~~text
Transient infrastructure failure
           |
           v
Was a write possibly submitted?
     /                 \
    no                 yes/unknown
    |                       |
 NOT_SENT          INDETERMINATE
    |                       |
 send safely       reconcile or replay
                   only with durable idempotency
~~~

This is especially dangerous for auto-generated-ID `INSERT`s, `INCR`, payments, emails, or constraint-free bulk edge creation. With a source-replay-safe operation, a retry can be valid *even when the first commit succeeded*, because the source recognizes "already applied"; even then, **payload mismatches** must still be detected.

### 3.2. Per-Item Outcomes Differ from Whole-Batch Status

A batch may be in:

~~~text
RUNNING
  -> COMPLETED_ALL_APPLIED
  -> COMPLETED_WITH_REJECTIONS
  -> PARTIAL_NEEDS_RETRY
  -> PARTIAL_INDETERMINATE
  -> ABORTED
~~~

Overall status must be **derived from durably persisted item states**, not merely the HTTP status of the most recent submission. Across multiple target stores, each `(operationId, targetStore)` pair also has its own state.

### 3.3. Avoid Three False Conclusions

~~~text
Wrong #1: bulk API threw => all records failed
Wrong #2: bulk API returned partial result => every other record succeeded
Wrong #3: no record found from stale projection => source did not commit
~~~

To conclude safely, know the exact semantics of **driver, API, acknowledgments, write concern, consistent reads, and source of truth**.

## 4. Idempotency Must Be Designed into the Write Command

An operation is **idempotent with respect to business intent** if executing the same intent again produces no extra side effects beyond that intent. That does not mean the database returns "inserted" twice; subsequent runs may return "already applied" or "matched."

| Operation | Default replay | Replace with |
| --- | --- | --- |
| `INSERT` with fresh `_id` per attempt | **Creates duplicates** | Stable business/operation key + uniqueness |
| `SET status='READY'` by key | Usually idempotent on final value | Add version guard under concurrent state transitions |
| `SET quantity = quantity + 1` | **Not idempotent** | Operation ledger + CAS/conditional write |
| Redis `INCR` | **Not idempotent** | Lua/transaction checking operation ID before increment |
| Cassandra counter increment | **Not idempotent** | Alternative design with durable dedup; never blindly retry |
| Neo4j `CREATE (a)-[:LINK]->(b)` | Can create duplicate edges | `MERGE` + invariant/lock/constraints as needed |
| Email/payment HTTP request | Can repeat external effects | Provider idempotency key or outbox/decision ledger |

### 4.1. Insert-If-Absent Differs from Overwriting Upsert

For a unique event, we want **write exactly once** while preserving the initial payload:

~~~text
createIfAbsent(eventId, payload)
  - no eventId yet -> INSERT
  - exists and payloadHash matches -> ALREADY_APPLIED
  - exists yet payloadHash differs -> ID_REUSE_CONFLICT
~~~

Never use a "full overwrite with latest payload" upsert when semantics require **event immutability**; if a retry brings an older payload after the aggregate has moved on, a blind `$set` can regress data to an older version.

### 4.2. Atomicity Between Dedupe Marker and Business Write

Wrong:

~~~text
WRITE operationId to Redis SET NX -> success
CRASH before write MongoDB Order

Retry:
  Redis says operation already processed
  => silently skip Order (lost write)
~~~

If the dedupe marker lives in Redis while the business write goes to MongoDB, **the two steps share no atomic transaction**. You can end up with a "done" marker and no write, or a committed write and no marker. Keep the **decision record + mutation inside the same atomicity boundary**, or use a `PENDING/APPLIED` state protocol with recovery/reconciliation that only confirms after the side effect completes.

### 4.3. Dedupe Must Last Long Enough

If Redis `SET NX EX 300` keeps the key for 5 minutes, an event redelivered after 10 minutes can process a second time. Choose TTL based on **max redelivery window, recovery SLA, retention, and business risk**, not merely to save RAM. For irreversible money/Order operations, a durable marker/ledger with an appropriate retention policy matters more than a short cache TTL.

## 5. Subset Retry: Architecture-Level Algorithm

Never retry a 1,000-item batch by the rule "batch errored ⇒ resend all 1,000." Maintain a ledger:

~~~text
BatchJob: import-2026-11-29-01

OperationId     State                Attempts   NextAction
event-001       CONFIRMED_APPLIED    1          none
event-002       PERMANENT_REJECTED   1          DLQ
event-003       RETRYABLE_FAILED     2          retry same ID
event-004       INDETERMINATE        1          reconcile
event-005       NOT_SENT             0          send first time
~~~

### 5.1. Flow Before and After Each Send

~~~text
Load durable pending items
       |
       v
Validate identity and canonical payload
       |
       v
Partition / limit batch size and in-flight
       |
       v
Submit idempotent commands
       |
       v
Collect per-item evidence
       |
       +-- applied/already applied -> checkpoint DONE
       +-- permanent rejected     -> DLQ + terminal state
       +-- transient safe retry   -> retry queue with nextAt
       +-- unknown outcome        -> RECONCILE queue
       +-- not submitted          -> NOT_SENT queue
       |
       v
Recover across worker restart, resume pending subset
~~~

If writing the checkpoint fails **after the source committed**, the item will still appear pending on restart. Hence the design must **safely tolerate redelivery at the target**, rather than relying solely on timely progress-marker writes.

### 5.2. Never Compute Subsets Using Unstable Array Indices

Some bulk APIs return errors by **index in that specific call's write model list**. When the batch is reordered/split on retry, `index=7` can become a different operation. Before every attempt, store the mapping:

~~~text
attempt-01:
   index 0 -> event-A
   index 1 -> event-C
   index 2 -> event-B

attempt-02 (retry C/B):
   index 0 -> event-C
   index 1 -> event-B
~~~

Use the index only to **map that call's response** back to the stable `operationId`. Never store `failedIndex=1` across attempts and apply it to another event.

## 6. Retry Budget: Bounding Attempts, Time, and Load

A worker handling `RETRYABLE_FAILED` needs **verified bounds**:

- `maxAttempts`: includes the initial attempt. For example, `maxAttempts=4` means **1 initial + at most 3 retries**, not 4 retries.
- `deadline`: budget expiration timestamp for the **batch or item**; send a new attempt only while time remains.
- `retryablePredicate`: only errors retryable per driver, business semantics, and idempotency guarantees.
- `maxInFlight`, `batchSize`, `pageSize`: prevent workers from firing millions of commands simultaneously.
- `backoff` + **jitter**: prevent all workers from retrying at the exact same instant.
- **Poison/DLQ policy**: once limits are reached, alert operations or hold the item for resolution; never drop data.

### 6.1. Exponential Backoff and Full Jitter

Example with `base=100ms` and `cap=2s`:

\[
d_k = \min(\text{cap},\ \text{base}\cdot 2^{k-1}),
\qquad
\text{wait}_k\sim U(0,d_k)
\]

Here `k` is the **retry number**, starting at 1. `U(0,d_k)` draws a uniform random delay within the interval. Jitter mitigates thundering herds when one outage hits many workers.

| Retry # | Wait upper bound | Example wait with full jitter |
| ---: | ---: | ---: |
| 1 | 100 ms | 47 ms |
| 2 | 200 ms | 133 ms |
| 3 | 400 ms | 298 ms |
| 4 | 800 ms | 402 ms |
| 5 | 1,600 ms | 1,114 ms |
| 6+ | 2,000 ms | From 0 to 2,000 ms |

Wait numbers are **random examples**, not SLAs. If the server returns `Retry-After` or has a quota contract, honor that delay within the overall deadline and adapt backoff policy accordingly.

### 6.2. Safe Java Backoff Calculation

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class Backoff {
    private Backoff() {}

    static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber >= 1");
        }
        long baseMillis = 100L;
        long capMillis = 2_000L;
        // Clamp shift to prevent overflow for large retryNumber.
        int exponent = Math.min(retryNumber - 1, 20);
        long ceiling = Math.min(
            capMillis, baseMillis * (1L << exponent));
        long delay = ThreadLocalRandom.current()
            .nextLong(ceiling + 1L);
        return Duration.ofMillis(delay);
    }
}
~~~

This function only computes delay—**never sleep on an event loop**. In imperative batch workers, use a scheduler/queue with durable `nextAttemptAt` for crash recovery; in Reactor, use appropriate delay operators/schedulers without unbounded buffering.

### 6.3. Retry Per Item or Per Chunk?

If 10 chunks of 100 items are sent and one chunk errors:

~~~text
batch 1000
  chunk A: 100 confirmed
  chunk B: 90 confirmed, 5 permanent, 5 unknown
  chunk C: timeout after send, 100 unknown
  ...

Do not infer:
  chunk C timeout => 100 definitely failed.
~~~

Under a retry-safe storage protocol, **chunk C can be replayed with the same operation IDs** because the target enforces durable deduplication; still **reconcile and throttle down** while the store is degraded. For non-idempotent operations, never replay an ambiguous chunk under a "looks transient" rule.

### 6.4. Which Layer Owns Retries?

A request can pass through HTTP gateway → application service → database driver. If every layer retries 3 times, a single item can generate up to \(3^3=27\) attempts. Designate a **retry owner**, understand driver automatic retries and total limits, and avoid multiplying load on a degraded system. Implicit driver retries must also be accounted for in operations and ambiguous-outcome analysis when exposed.

## 7. Durable Progress Ledger: Recovering After Worker Crashes

The state ledger should support querying by `(tenantId, batchId, operationId, targetStore)` and persist:

~~~json
{
  "tenantId": "shop-a",
  "batchId": "import-2026-11-29-01",
  "operationId": "event-000123",
  "targetStore": "mongodb-order-events",
  "payloadHash": "sha256:AAA",
  "state": "RETRYABLE_FAILED",
  "attempts": 2,
  "nextAttemptAt": "2026-11-29T10:00:12Z",
  "lastErrorCode": "TRANSIENT_NETWORK",
  "leaseOwner": "worker-3",
  "leaseEpoch": 7
}
~~~

`nextAttemptAt`/`leaseOwner` are coordination metadata, **not** proof the store wrote the record. `CONFIRMED_APPLIED` must only be set after a contract-compliant ACK or verified reconciliation.

### 7.1. A Lease Is Not an Immortal Lock

Two workers can race over an item:

~~~text
Worker A claims item, leaseEpoch=7.
A pauses for 30s.
Lease expires; worker B claims epoch=8.
B writes item.
A wakes and also writes item.
~~~

With leases alone, A and B **can both send writes**. Therefore the target store still needs **idempotency keys/unique constraints/CAS**, and the progress ledger needs a **fencing token/`leaseEpoch`** to block A from overwriting B's checkpoint. Leases merely reduce duplicate work during normal operation; they do not replace source deduplication.

### 7.2. Ledger State Transitions

~~~text
PENDING
   |
   +--> CLAIMED (lease epoch)
             |
             +--> CONFIRMED_APPLIED
             +--> ALREADY_APPLIED
             +--> PERMANENT_REJECTED
             +--> RETRYABLE_FAILED -- nextAt --> CLAIMED
             +--> INDETERMINATE -- reconcile --> ...

Expired CLAIMED -- reclaim with higher epoch --> CLAIMED
~~~

Guard transitions—for example, never allow a stale worker to regress `CONFIRMED_APPLIED` back to `RETRYABLE_FAILED`. Never leave an unguarded enum where any worker can overwrite status arbitrarily.

### 7.3. Progress Ledger and Source Ledger Are Not Necessarily One and the Same

A **work queue ledger** coordinates retries; a **source-of-truth decision/operation ledger** deduplicates where the business write commits. When the two do not share a transaction, they can **temporarily disagree**. Design recovery to inspect the source and repair progress rather than treating a progress-table update as proof the side effect committed.

### 7.4. Restart Protocol

When a worker restarts:

1. Load `RETRYABLE_FAILED` items with `nextAttemptAt <= now` and expired leases.
2. Claim atomically by lease epoch; never use an unguarded two-step `SELECT` then `UPDATE`.
3. For `INDETERMINATE`, **read to reconcile** or replay only when proven idempotent.
4. Never select `PERMANENT_REJECTED` or `CONFIRMED_APPLIED` items for retry.
5. Bound batch size and deadlines; route exhausted items to DLQ/review.
6. Emit per-target-store metrics/evidence without losing progress if the process is killed.

## 8. Java: Data Model for Handling Partial Failures

Illustrative coordinator types independent of MongoDB/Redis/Cassandra/Neo4j:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

enum ItemState {
    NOT_SENT,
    CONFIRMED_APPLIED,
    ALREADY_APPLIED,
    PERMANENT_REJECTED,
    RETRYABLE_FAILED,
    INDETERMINATE
}

record ItemOutcome(
    String operationId,
    ItemState state,
    String reasonCode
) {}

record WorkItem(
    BatchItem item,
    ItemState currentState,
    int attempts,
    Instant deadline,
    long leaseEpoch
) {}

interface BatchSink {
    // Contract: return an outcome for each submitted operationId
    // when verifiable. Driver exceptions must be classified as
    // UNKNOWN, not automatically FAILED.
    Map<String, ItemOutcome> apply(List<WorkItem> work);

    // Query source ledger / exact business key with read consistency
    // strong enough for the decision being reconciled.
    ItemOutcome reconcile(WorkItem work);
}

interface WorkLedger {
    // claimReady returns items in NOT_SENT, RETRYABLE_FAILED,
    // or INDETERMINATE due for reconciliation using an atomic lease.
    // If an old worker crashed between send and ACK, work must return
    // as INDETERMINATE rather than assumed unsent.
    List<WorkItem> claimReady(
        String workerId, int maxItems, Instant now);

    // Durably record that the worker is about to send and increment
    // attempts. Returns false if the lease epoch is stale.
    boolean beginAttemptIfLeaseOwner(
        String workerId, long leaseEpoch, String operationId);

    void finishIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome);

    void scheduleRetryIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome, Instant nextAt);

    void scheduleReconciliationIfLeaseOwner(
        String workerId, long leaseEpoch,
        ItemOutcome outcome, Instant nextAt);

    void requireReviewIfLeaseOwner(
        String workerId, long leaseEpoch,
        String operationId, String reasonCode);
}
~~~

`BatchSink.apply(...)` must **always map by operation ID**; if the driver throws a general error with no per-item outcome, return `INDETERMINATE` for items that may have been sent. If `apply` omits outcomes, the coordinator must never treat omitted items as succeeded; route them to unknown/reconcile.

### 8.1. Bounded Single-Slice Coordinator

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class BatchRetryCoordinator {
    private static final int MAX_ATTEMPTS = 4;
    private static final int MAX_CHUNK = 100;

    private final WorkLedger ledger;
    private final BatchSink sink;
    private final Clock clock;

    BatchRetryCoordinator(
            WorkLedger ledger, BatchSink sink, Clock clock) {
        this.ledger = ledger;
        this.sink = sink;
        this.clock = clock;
    }

    void runOneSlice(String workerId) {
        List<WorkItem> claimed = ledger.claimReady(
            workerId, MAX_CHUNK, clock.instant());

        List<WorkItem> toSend = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        Set<String> duplicateIds = new HashSet<>();

        // Check duplicates across the whole slice BEFORE sending
        // any item to avoid writing one ID before spotting the second.
        for (WorkItem work : claimed) {
            String id = work.item().operationId();
            if (!seen.add(id)) duplicateIds.add(id);
        }

        for (WorkItem work : claimed) {
            String id = work.item().operationId();
            if (duplicateIds.contains(id)) {
                // Same operationId in one slice -> invalid input/ledger;
                // prevent sending twice.
                ledger.requireReviewIfLeaseOwner(
                    workerId, work.leaseEpoch(), id,
                    "DUPLICATE_ID_IN_SLICE");
                continue;
            }

            if (work.currentState() == ItemState.INDETERMINATE) {
                if (!clock.instant().isBefore(work.deadline())) {
                    recordExhausted(workerId, work);
                } else {
                    // Never put unknowns into toSend.
                    ItemOutcome resolved;
                    try {
                        resolved = sink.reconcile(work);
                    } catch (RuntimeException evidenceUnavailable) {
                        // Reconciliation outage does not prove
                        // the previous write failed.
                        resolved = new ItemOutcome(
                            id, ItemState.INDETERMINATE,
                            "RECONCILIATION_UNAVAILABLE");
                    }
                    persistOutcome(workerId, work, resolved);
                }
                continue;
            }

            if (work.currentState() != ItemState.NOT_SENT
                    && work.currentState() !=
                       ItemState.RETRYABLE_FAILED) {
                continue;
            }

            if (work.attempts() >= MAX_ATTEMPTS
                    || !clock.instant().isBefore(work.deadline())) {
                recordExhausted(workerId, work);
                continue;
            }

            // Durable marker before send: a crash from here on
            // may require reconciliation.
            if (ledger.beginAttemptIfLeaseOwner(
                    workerId, work.leaseEpoch(), id)) {
                toSend.add(work);
            }
        }

        if (toSend.isEmpty()) return;
        Map<String, ItemOutcome> reported;
        try {
            reported = sink.apply(toSend);
        } catch (RuntimeException uncertainFailure) {
            // Log + alert exception in real implementation.
            // If any write may have been sent, never infer
            // that all items definitely failed.
            reported = Map.of();
        }
        if (reported == null) reported = Map.of();

        for (WorkItem work : toSend) {
            String id = work.item().operationId();
            ItemOutcome outcome = reported.get(id);
            if (outcome == null) {
                outcome = new ItemOutcome(
                    id, ItemState.INDETERMINATE,
                    "NO_PER_ITEM_ACK");
            }
            persistOutcome(workerId, work, outcome);
        }
    }

    private void persistOutcome(
            String workerId, WorkItem work,
            ItemOutcome outcome) {
        switch (outcome.state()) {
            case CONFIRMED_APPLIED, ALREADY_APPLIED,
                 PERMANENT_REJECTED ->
                ledger.finishIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome);
            case INDETERMINATE ->
                ledger.scheduleReconciliationIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome,
                    clock.instant().plus(
                        Backoff.fullJitter(work.attempts() + 1)));
            case RETRYABLE_FAILED, NOT_SENT -> {
                int retryNumber = work.attempts() + 1;
                Instant nextAt = clock.instant()
                    .plus(Backoff.fullJitter(retryNumber));
                ledger.scheduleRetryIfLeaseOwner(
                    workerId, work.leaseEpoch(), outcome, nextAt);
            }
        }
    }

    private void recordExhausted(
            String workerId, WorkItem work) {
        ledger.requireReviewIfLeaseOwner(
            workerId, work.leaseEpoch(),
            work.item().operationId(),
            "ATTEMPTS_OR_DEADLINE_EXHAUSTED");
    }
}
~~~

**Limitations of this illustrative skeleton:** `WorkLedger` and `BatchSink` must have real implementations backed by appropriate transactions/leases/CAS. `claimReady` must recover an attempt that lost its checkpoint as `INDETERMINATE`, not `NOT_SENT`; `sink.reconcile` may return `RETRYABLE_FAILED` or `NOT_SENT` only with proof it is safe to resend (or the target holds valid idempotency guarantees). Ledger callbacks need fencing and durability, and source errors must be logged/alerted rather than ignored. This sketch shows the **right control flow** yet is not a runnable production worker without DB adapters, durable leases, metrics, and per-call deadline enforcement.

### 8.2. A More Complete Scheduler Must Route Unknowns Separately

An essential rule:

~~~java
// Production scheduler pseudocode:
switch (work.currentState()) {
    case INDETERMINATE:
        reconcileOnly(work);       // read decision by stable op ID
        break;
    case NOT_SENT:
    case RETRYABLE_FAILED:
        if (withinBudget(work)) sendIdempotent(work);
        else moveToReviewQueue(work);
        break;
    case CONFIRMED_APPLIED:
    case ALREADY_APPLIED:
    case PERMANENT_REJECTED:
        break;                    // terminal, never resend
}
~~~

Never allow `reconcileOnly(...)` to conclude failure just because a replica or projection has not yet reflected the marker. Choose read sources and consistency levels carefully to prevent false conclusions right after a leader failover.

### 8.3. Never Block an Entire Batch Over One Poison Item

One schema-invalid item (e.g., `currency="???"`) must not force 999 valid items to be resent repeatedly. In unordered/best-effort processing, quarantine permanent failures to the DLQ and process the rest. Conversely, if items belong to **one business transaction that must commit together** (such as transferring money between two accounts), never apply "partial success is fine" logic just because the driver supports batching.

## 9. MongoDB Bulk Writes: Ordered/Unordered and Per-Operation Errors

The MongoDB Java synchronous driver provides `MongoCollection.bulkWrite` taking a list of `WriteModel`s with two execution modes:

- `ordered(true)`: stops on the first error in logical order; subsequent operations may **not have executed**. Requests split across server batches still require understanding driver/version semantics.
- `ordered(false)`: the server/driver may execute operations out of order; an error on one item does not automatically stop others. **Never infer which items applied from returned order.**

**A bulk API is not a MongoDB transaction across all documents.** Unless executed inside an appropriate transaction, individual writes can apply even while others fail.

### 9.1. Establish a Stable Key and Unique Index Before Bulk Retries

The `order_events` collection has uniqueness:

~~~javascript
db.order_events.createIndex(
  { tenantId: 1, eventId: 1 },
  { unique: true, name: "uq_tenant_event" }
);
~~~

This key rejects two event documents with the same tuple, even across different JVMs/workers. Before creating unique indexes on legacy data, inspect existing duplicates and run a migration; never assume index creation succeeds if duplicates already exist.

### 9.2. Upsert by Event Key Using `$setOnInsert`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.setOnInsert;

List<BatchItem> items = loadValidatedBatch();
List<WriteModel<Document>> models = new ArrayList<>();

for (BatchItem item : items) {
    Document source = new Document()
        .append("tenantId", item.tenantId())
        .append("eventId", item.operationId())
        .append("aggregateId", item.aggregateId())
        .append("schemaVersion", item.schemaVersion())
        .append("payloadHash", item.canonicalPayloadHash())
        .append("payload", new Document(item.payload()));

    models.add(new UpdateOneModel<>(
        and(
            eq("tenantId", item.tenantId()),
            eq("eventId", item.operationId())
        ),
        combine(
            setOnInsert("tenantId", source.get("tenantId")),
            setOnInsert("eventId", source.get("eventId")),
            setOnInsert("aggregateId", source.get("aggregateId")),
            setOnInsert("schemaVersion", source.get("schemaVersion")),
            setOnInsert("payloadHash", source.get("payloadHash")),
            setOnInsert("payload", source.get("payload"))
        ),
        new UpdateOptions().upsert(true)
    ));
}

// MongoCollection<Document> events is injected and configured
// with an appropriate writeConcern (e.g., MAJORITY) in the application.
events.bulkWrite(
    models, new BulkWriteOptions().ordered(false));
~~~

`$setOnInsert` assigns fields only when the document **is actually inserted**. If the event already exists, the operation leaves the old payload untouched—essential for retries. However, **matching an existing document does not prove identical payloads**: after the bulk call, read back/reconcile `payloadHash` to distinguish valid replays from same-`eventId`-different-payload conflicts.

### 9.3. When Concurrency Triggers a Duplicate-Key Race

Two workers may both see no event and upsert concurrently:

~~~text
Worker A: upsert (tenant, eventId) -> inserts
Worker B: upsert same key        -> may match existing
                               or may receive duplicate-key
                               race/error depending on query/options
~~~

The unique index is the **data guardrail**, yet the client must classify duplicate-key errors: read back the exact committed key and compare hash and business fields. If identical, mark `ALREADY_APPLIED`; if different, mark `ID_REUSE_CONFLICT`. **Never catch all duplicate-key errors and default to success**, because the collision could be on another index or carry the wrong payload.

### 9.4. Never Use Bulk to Overwrite with an Older Version

Avoid for immutable events:

~~~java
// Wrong if retrying event v5 after v6 was already applied:
new UpdateOneModel<>(
    eq("orderId", orderId),
    new Document("$set", incomingOrder),
    new UpdateOptions().upsert(true));
~~~

For mutable projections, enforce monotonic `sourceVersion` and conditional update guards, or an external versioning mechanism. For immutable event logs, use insert-if-absent keyed by `(tenantId,eventId)`. These are two distinct storage semantics and should not share one generic `upsertAnything` method.

### 9.5. Reading MongoDB `BulkWriteException` Errors in Proper Scope

The MongoDB Java Driver can throw `MongoBulkWriteException` containing **write errors**, a **write concern error**, and partial counts. Example extracting failed indices:

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> errorByIndex = new HashMap<>();

try {
    events.bulkWrite(models,
        new BulkWriteOptions().ordered(false));
    // ACK may confirm the bulk per configured write concern.
    // For idempotent upserts, reconcile payloadHash if needed
    // to distinguish fresh inserts from already-applied.
} catch (MongoBulkWriteException ex) {
    for (BulkWriteError error : ex.getWriteErrors()) {
        int indexInThisAttempt = error.getIndex();
        errorByIndex.put(
            indexInThisAttempt, "MONGO_" + error.getCode());
    }

    if (ex.getWriteConcernError() != null) {
        // Write concern unsatisfied/uncertain per chosen contract:
        // do not mark items without write errors as CONFIRMED_APPLIED.
        markForReconciliation(items);
    } else {
        // Unordered bulk may have applied other writes.
        // Use errorByIndex to classify per-item errors,
        // and exact reads to confirm operation/payload.
        reconcileReportedPartialResult(items, errorByIndex);
    }
}
~~~

`markForReconciliation` and `reconcileReportedPartialResult` are **pseudocode adapter hooks** to implement per source-read/consistency and domain rules; they are not MongoDB driver APIs. The snippet illustrates **evidence extraction**, not full functionality. If the driver throws a general connection error outside `MongoBulkWriteException` after sending the batch, a subset of items may have applied: **mark unknown/reconcile** instead of "all failed."

### 9.6. Three Common Mistakes When Reading Results/Counters

1. **Relying on aggregate counts:** `modifiedCount=0` does not prove an upsert failed. An already-existing document needing no edit can still be an idempotent success.
2. **Inferring success from error count:** in ordered bulks, operations after an error may be **unsent**; on write concern errors, items without write errors cannot be treated as confirmed.
3. **Reusing an index from a previous attempt:** `error.getIndex()` belongs to the current attempt; map `index → operationId` against the exact `models` list sent in that attempt.

### 9.7. Reconciling by Exact Key

~~~java
Document persisted = events.find(and(
    eq("tenantId", item.tenantId()),
    eq("eventId", item.operationId())
)).first();

if (persisted == null) {
    // Not observed on this read path yet;
    // do not rush to conclude unwritten after a lost ACK.
} else if (item.canonicalPayloadHash().equals(
        persisted.getString("payloadHash"))) {
    // ALREADY_APPLIED / CONFIRMED_APPLIED depending on
    // trustworthiness of the source read.
} else {
    // ID_REUSE_CONFLICT: same ID with different data.
}
~~~

With a MongoDB replica set, reading right after an ambiguous write requires understanding **read/write concerns, primary/secondary routing, causal sessions**, and failovers. A `null` read from a lagging secondary **does not prove the write does not exist**. Source investigation must use adequate consistency/freshness to confirm outcomes.

### 9.8. MongoDB Retryable Writes and Multi-Document Transactions

The MongoDB driver/server supports **retryable writes** for eligible operations under specific version/topology/session/feature conditions; never assume every bulk operation is transparently retried safely in all cases. Check your driver version's docs and logs. Application-layer retries **stacked** atop automatic retries can produce more attempts than expected.

A `bulkWrite` outside a transaction can partially succeed. If an entire chunk truly must commit or roll back together, consider a MongoDB multi-document transaction **when topology and business rules fit**, keeping in mind transactions carry time/size/contention limits and still exclude Redis/Cassandra/Neo4j. After a commit timeout, you must still handle **unknown commit outcomes** and operation IDs.

### 9.9. Never Build Overly Large Batches

The driver may auto-split write models along server limits on operation count and message size; this **does not create an atomic transaction**. Chunk by count, BSON size, latency budget, write concern, and concurrency. When item sizes vary widely, chunking by `count=100` can still blow up total payload size; check bytes too.

## 10. Redis Pipeline: Saves Round Trips, Gives No Atomic Batch Guarantee

Redis `pipeline` sends multiple commands without waiting for each round trip. Its primary purpose is **transport efficiency**, not transactions:

~~~text
Java client sends:
   SET cache:A valueA
   SET cache:B valueB
   INCR counter:C
   SET cache:D valueD

connection lost before all replies arrive

Server may have executed:
   A, B, C
and not D, or more.
~~~

Never treat flushing a pipeline like `COMMIT` for all commands. Redis offers `MULTI/EXEC` and Lua scripts for supported operation groups with distinct semantics, yet **neither creates a transaction across Redis and other stores**.

### 10.1. Lettuce Async Pipelining Example

~~~java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.ArrayList;
import java.util.List;

// Dedicated connection for this pipeline.
StatefulRedisConnection<String, String> connection =
    redisClient.connect();

try {
    connection.setAutoFlushCommands(false);
    List<RedisFuture<String>> replies = new ArrayList<>();

    for (BatchItem item : items) {
        String key = item.tenantId() + ":event:"
                   + item.operationId();
        replies.add(connection.async().set(key,
            item.canonicalPayloadHash()));
    }
    connection.flushCommands();

    // In practice: await futures with an overall deadline,
    // inspect each reply/error. Never call get() on the event loop.
    // Lost reply after flush -> outcome may be UNKNOWN.
} finally {
    // Prevent a shared connection from letting other commands
    // stall while autoFlush is disabled.
    connection.close();
}
~~~

This example demonstrates **dispatching multiple commands**, not duplicate-safe event writing: `SET` without `NX` overwrites the same key. Use a **dedicated connection** when toggling `autoFlush`; never turn off auto-flush on a connection shared by other requests, as it stalls them. When a connection breaks, future errors/cancellations do not prove the server never executed the commands.

### 10.2. Redis `SET NX`: Guarding a Single Key, with Limits

~~~text
SET shop-a:event:event-001 payloadHash NX

OK    -> key did not exist yet on the handling primary
nil   -> key already existed; must GET to inspect payload
~~~

`SET NX` can act as a dedupe gate for data **living solely in Redis**, yet:

- Key expiration via TTL → late retries look like new operations.
- Redis failover/durability configuration → recently written markers might be lost under failure models.
- If the business write is in MongoDB and the `SET NX` marker is in Redis, the two systems share no atomic transaction.
- To update **both counter and marker** atomically in Redis, a standalone `SET NX` is insufficient; use Lua/transactions/dedicated designs.

### 10.3. Atomic Lua for Dedupe + Increment on One Redis Primary

Example business logic **entirely within Redis**: an operation incrementing a counter exactly once. The script checks a marker inside a hash and increments the counter if unapplied:

~~~lua
-- KEYS[1]: operation-hash key (scoped to entity/tenant)
-- KEYS[2]: counter key
-- ARGV[1]: operationId
-- ARGV[2]: payloadHash
-- ARGV[3]: delta (integer validated by Java)

local old = redis.call('HGET', KEYS[1], ARGV[1])
if old then
    if old == ARGV[2] then
        return 'ALREADY_APPLIED'
    end
    return 'ID_REUSE_CONFLICT'
end

local delta = tonumber(ARGV[3])
if not delta or delta <= 0 or delta % 1 ~= 0 then
    return 'INVALID_DELTA'
end

-- Only changes that must commit atomically within Redis.
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('INCRBY', KEYS[2], delta)
return 'APPLIED'
~~~

Within a Redis instance/shard, Lua scripts execute atomically with respect to other commands while running without yielding under Redis's model, yet **there is no SQL-style transaction rollback if the script executes some writes and then hits a runtime error later**. Therefore validate inputs before any mutations, guarantee key/counter types are valid, and test failure paths. For example, `INCRBY` fails if the counter key holds a non-numeric string; if `HSET` ran beforehand, the marker stays behind while the counter did not increment—**a hazard that must be fixed**.

### 10.4. Pre-Validate Everything Before Mutations to Avoid Partial Scripts

A safer version verifies the existing counter and prevents integer overflow (within Redis 64-bit bounds):

~~~lua
local opHash = KEYS[1]
local countKey = KEYS[2]
local opId = ARGV[1]
local digest = ARGV[2]
local delta = tonumber(ARGV[3])

local old = redis.call('HGET', opHash, opId)
if old then
    if old == digest then return 'ALREADY_APPLIED' end
    return 'ID_REUSE_CONFLICT'
end

if not delta or delta ~= math.floor(delta) or delta <= 0 then
    return 'INVALID_DELTA'
end

local currentText = redis.call('GET', countKey)
local current = tonumber(currentText or '0')
if not current or current ~= math.floor(current) then
    return 'INVALID_COUNTER'
end

-- For counters near integer limits, enforce Java-side
-- validation and explicit business caps.
-- Lua numbers have precision limits for large integers:
-- illustrative script is NOT for monetary/large-balance ledgers.
if current + delta > 1000000000 then
    return 'LIMIT_EXCEEDED'
end

redis.call('HSET', opHash, opId, digest)
redis.call('INCRBY', countKey, delta)
return 'APPLIED'
~~~

**Never use this script as a real payment ledger:** you still need per-key type bounds, durability/recovery, concurrency topology, hash marker memory caps, retention, and access control. If something unexpectedly changes a key's type between requests on the same shard, Lua serialization avoids intra-script races yet Redis key schema governance is still required.

### 10.5. Redis Cluster: Multi-Key Scripts Must Share a Hash Slot

In Redis Cluster, all keys in a multi-key Lua script must map to the same hash slot. For instance, attach a shared hash tag:

~~~text
shop-a:{order-O-101}:op-ledger
shop-a:{order-O-101}:counter
~~~

The substring inside `{...}` determines the slot (per Redis Cluster hashing). Scope properly by tenant/entity, avoid routing all orders to **one** hot slot, and never allow clients to supply arbitrary hash tags that mix tenants. Sharing a slot **does not** make writes to MongoDB or Cassandra atomic with Redis.

### 10.6. Redis Streams and Redelivery

With Redis Streams:

~~~text
XADD events * operationId event-001 payloadHash AAA
~~~

Resending `XADD ... *` creates **a brand-new entry ID** even if `operationId` stays the same, unless a dedupe guard is designed. Consumer groups track pending entries and `XACK` by stream entry ID; committing at the destination and crashing before `XACK` triggers redelivery. Consumers must therefore have **idempotency at the destination** (e.g., unique event ID in MongoDB/Neo4j) and checkpoint/ack after confirming outcomes; `XACK` does not commit destination writes.

### 10.7. Pipeline Failover: ACK Does Not Equal Business Durability

An `OK` reply or Lua `APPLIED` proves the operation was processed by the Redis server/connection at that instant, whereas survival across failovers depends on Redis persistence, replication, and durability requirements. Never infer from `OK` that data committed across other stores or survives every catastrophe; document RPO, recovery strategy, and whether Redis is a cache or an authority.

## 11. Cassandra Batches: Network Efficiency Does Not Equal Arbitrary Transactions

In Cassandra, `BEGIN BATCH ... APPLY BATCH` writes a group of mutations with logged/unlogged/counter options and specific semantics. **Never assume a Cassandra batch is an SQL transaction with isolation, rollback, and global uniqueness across partitions.**

### 11.1. Cassandra Logged vs. Unlogged Batches

| Batch type | Role | Misconception to avoid |
| --- | --- | --- |
| **Logged batch** (default for multi-partition non-counter) | Batchlog aids eventual application of batch mutations across coordinator failures | Does not guarantee readers observe all changes **simultaneously**; not an isolated transaction |
| **Unlogged batch** | Useful for multiple writes within the same partition/fitting access pattern | Adds no cross-partition atomicity guarantee; do not use as a general bulk-ingest tool |
| **Counter batch** | Groups counter mutations per counter rules | Counter retries are not idempotent; never mix counter and non-counter mutations carelessly |
| **LWT/conditional operations** | Uses Paxos/serial consistency when `IF` conditions are needed | Does not turn regular batches into cross-partition global CAS |

Overly large batches spanning many partitions cause coordinator pressure, batchlog overhead, and timeouts. To ingest many **unrelated** records, prefer prepared asynchronous writes with **bounded concurrency** rather than stuffing everything into one logged batch for "speed."

### 11.2. Immutable Records Keyed by Primary Key Can Replay

Define an order-events table:

~~~sql
CREATE TABLE commerce.order_events_by_order (
    tenant_id text,
    order_id text,
    event_id text,
    event_type text,
    payload_hash text,
    payload_json text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id), event_id)
);
~~~

Here the partition key is `(tenant_id, order_id)` and clustering key is `event_id`. An event must preserve **the same primary key** across retries. If every attempt generates `event_id = now()` or a fresh `timeuuid`, each retry inserts another row. For time-ordered event history, design clustering/time bucketing and query access patterns separately; never switch to a freshly generated `timeuuid` on each retry.

Note: Cassandra `INSERT` on the same primary key is essentially an **upsert**. It can overwrite columns per timestamp/tombstone rules, not enforce `insert-if-absent`. If payloads for the same event ID differ, retries must not rewrite history; enforce **LWT/ownership or strong validation**.

### 11.3. Conditional Insert via `IF NOT EXISTS`

~~~sql
INSERT INTO commerce.order_events_by_order (
    tenant_id, order_id, event_id,
    event_type, payload_hash, payload_json, created_at
) VALUES (?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

If `[applied]=true`, Cassandra accepted the conditional insert under the operation's consistency/serial policy. If `[applied]=false`, the row already exists; **compare payload hash and critical fields** before marking dedupe success.

Java Driver 4.x example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

PreparedStatement insertIfAbsent = session.prepare("""
    INSERT INTO commerce.order_events_by_order (
      tenant_id, order_id, event_id, event_type,
      payload_hash, payload_json, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS
    """);

BoundStatement bound = insertIfAbsent.bind(
    item.tenantId(), item.aggregateId(),
    item.operationId(), "OrderCreated",
    item.canonicalPayloadHash(),
    canonicalJson(item.payload()), Instant.now());

Row result = session.execute(bound).one();
if (result == null) {
    throw new IllegalStateException("No LWT outcome returned");
}

boolean applied = result.getBoolean("[applied]");
if (applied) {
    // Conditional insert succeeded per contract.
} else {
    // Exact read by full primary key (or inspect returned data
    // if available by driver/schema); compare payloadHash.
    reconcileExistingRow(item);
}
~~~

`session` is an application-managed `CqlSession`; `canonicalJson`/`reconcileExistingRow` are domain helpers to implement. `Instant.now()` in this example creates a per-attempt timestamp; if you need **bitwise-stable payloads/dedup**, generate canonical timestamp/JSON **before the first send**, persist it with the item, and reuse it on replay. If an existing row was inserted with a different timestamp, compare the `hash` of **semantic payload fields**, not necessarily the attempt timestamp.

### 11.4. LWT `[applied]=false` Is Not an Error

Possible outcomes:

~~~text
Attempt 1:
  IF NOT EXISTS -> [applied]=true

Attempt 2, same event ID:
  IF NOT EXISTS -> [applied]=false
  existing.payloadHash == expected
  => ALREADY_APPLIED

Attempt 3, same ID but altered amount:
  IF NOT EXISTS -> [applied]=false
  existing.payloadHash != expected
  => ID_REUSE_CONFLICT
~~~

Never treat `[applied]=false` as a transient error to retry forever. When immutable data is sent with a different payload, it is typically a **permanent rejection** requiring investigation.

### 11.5. Reading After LWT

Consistency level and serial consistency govern how Cassandra executes conditional writes and reads data. After a network timeout, an insufficient read source or unconverged cluster may miss a row even though the write applied. Configure **serial/regular consistency required for LWTs and reads**, set explicit driver settings, bound retries, and test coordinator loss. Never use a Cassandra `ONE` read from an arbitrary replica to conclude a timed-out LWT "did not commit."

### 11.6. Driver Idempotence Flag Must Reflect Semantics

Java Driver 4.x tracks an `idempotent` statement flag to control retries/speculative executions on eligible operations. Never mark all CQL writes idempotent just to enable automatic retries:

- Rewriting the same stable key with deterministic values can fit idempotency once timestamp/TTL rules are checked.
- `UPDATE counter = counter + 1` and Cassandra counter mutations are **not** idempotent.
- An `IF NOT EXISTS` LWT is conditional; retries may return `[applied]=false` because an earlier attempt succeeded, requiring reconciliation.
- Client timestamps, TTL resets, and trigger/consumer side effects can make replays non-equivalent.

In particular, CQL `USING TTL` on writes can extend expiration on retries unless time semantics are fixed. Never let "already processed" markers expire too early and allow re-application.

### 11.7. Cassandra Batches Do Not Solve Multi-Store Writes

~~~text
BEGIN LOGGED BATCH
  INSERT INTO Cassandra table A ...
  INSERT INTO Cassandra table B ...
APPLY BATCH;

MongoDB Order source: still outside this batch.
Neo4j relationship: still outside this batch.
Redis cache: still outside this batch.
~~~

A Cassandra batchlog is not an outbox transaction for MongoDB, nor does it execute compensations. When Cassandra is a history projection, use an authoritative event source and idempotent consumers keyed by stable event IDs.

## 12. Neo4j: Using `UNWIND` and `MERGE` for Batch Imports

Neo4j can process multiple input items in one Cypher `UNWIND` statement. In a standard transaction, all writes inside that transaction **commit or roll back together**, yet a bulk request does not yield **per-item partial outcomes** if an error inside the transaction rolls back the whole chunk.

### 12.1. Unique Constraint for Operation Identity

~~~cypher
CREATE CONSTRAINT imported_event_identity IF NOT EXISTS
FOR (e:ImportedEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
~~~

If an event in another tenant's namespace shares the same `eventId`, the composite key still distinguishes them. Node constraints do not protect all relationship cardinalities or tenant authorization; this protects **event identity**.

### 12.2. Importing Nodes via `UNWIND` + `MERGE`

~~~cypher
UNWIND $items AS item
MERGE (e:ImportedEvent {
  tenantId: item.tenantId,
  eventId: item.eventId
})
ON CREATE SET
  e.orderId = item.orderId,
  e.eventType = item.eventType,
  e.payloadHash = item.payloadHash,
  e.importedAt = datetime()
RETURN
  e.tenantId AS tenantId,
  e.eventId AS eventId,
  e.payloadHash AS storedHash,
  item.payloadHash AS incomingHash;
~~~

`MERGE` matches on the stable business identity tuple; `ON CREATE SET` stores the immutable payload only on initial creation. On replay, if the node already exists, **compare `storedHash` against `incomingHash`** before accepting the operation as succeeded. On mismatch inside a batch, throw an exception inside the same transaction to roll back earlier changes in that transaction, or separate bad inputs prior to the transaction depending on atomicity rules.

### 12.3. Java Neo4j Driver: Verify All Rows Before Committing

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.List;
import java.util.Map;

void ingestEventNodes(
        Driver driver,
        List<Map<String, Object>> normalizedItems) {
    String cypher = """
        UNWIND $items AS item
        MERGE (e:ImportedEvent {
          tenantId: item.tenantId, eventId: item.eventId
        })
        ON CREATE SET
          e.orderId = item.orderId,
          e.eventType = item.eventType,
          e.payloadHash = item.payloadHash,
          e.importedAt = datetime()
        RETURN e.eventId AS eventId,
               e.payloadHash AS storedHash,
               item.payloadHash AS incomingHash
        """;

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        session.executeWrite(tx -> {
            var result = tx.run(cypher,
                Map.of("items", normalizedItems));
            List<Record> rows = result.list();

            // Reject transaction if query returns mismatched row count.
            // Input already deduplicated operationIds within this chunk.
            if (rows.size() != normalizedItems.size()) {
                throw new IllegalStateException("ITEM_COUNT_MISMATCH");
            }
            for (Record row : rows) {
                if (!row.get("storedHash").asString()
                    .equals(row.get("incomingHash").asString())) {
                    throw new IllegalStateException(
                        "OPERATION_ID_REUSE_CONFLICT");
                }
            }
            return null; // callback finishes so driver commits.
        });
    }
}
~~~

**Preconditions:** inputs are validated with no duplicate operation IDs or missing hashes; node identity has a unique constraint; chunks are small; the callback sends no external side effects; and other writers respect the identity protocol. `executeWrite` may retry the callback on driver-classified transient errors; on retry, it reruns `MERGE` with the same IDs and payload hashes. If another writer tries to reuse an ID with a different hash, **detect the conflict** as shown.

### 12.4. Relationship Creation Needs Its Own Invariant

After importing event nodes, the application may link Orders to events:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (e:ImportedEvent {
  tenantId: $tenantId, eventId: $eventId
})
MERGE (o)-[r:HAS_EVENT]->(e)
RETURN type(r) AS relationshipType;
~~~

`MERGE` reuses patterns in normal cases, yet an invariant like "an Order has at most one `CURRENT_ASSIGNMENT`" **is not enforced merely by `MERGE`ing an edge between endpoints**. When multiple workers create/swap relationships concurrently, use a version/lock protocol and matching unique constraints; never silently create missing Orders via a broad `MERGE` pattern disallowed by business rules.

### 12.5. Single-Chunk Transaction vs. `CALL ... IN TRANSACTIONS`

When a chunk of 100 events writes in **one** managed transaction, any error before commit rolls back the whole chunk. That differs from:

~~~cypher
UNWIND $items AS item
CALL (item) {
  MERGE (e:ImportedEvent {
    tenantId: item.tenantId, eventId: item.eventId
  })
  ON CREATE SET e.payloadHash = item.payloadHash
} IN TRANSACTIONS OF 50 ROWS;
~~~

`CALL (item) { ... } IN TRANSACTIONS` illustrates subquery transaction batching in Cypher versions supporting this syntax. It can **commit each subtransaction independently**; a failure in a later chunk does not roll back earlier committed chunks. Never execute this query inside an explicit managed transaction when unsupported by server/version; use **implicit transaction execution** and consult version-specific docs/`ON ERROR` behavior. Each chunk still needs idempotency/reconciliation—never assume an error means all inputs rolled back.

### 12.6. Never Rely on `single()` for a Multi-Row Query

An `UNWIND` over N items can return N rows. Calling `result.single()` in Java cannot verify the whole batch. Use `list()` on **small chunks**, or bounded iteration/streaming, verifying row counts and every `eventId`/hash. Never `collectList()` millions of graph records in the JVM.

### 12.7. Ambiguous Commit After a Neo4j Transaction

If the server commits yet the ACK back to Java is lost, `executeWrite` may throw an error; read exact event IDs and hashes from the graph via an appropriate read path before deciding to replay. Retries with the same event IDs can be protected by unique node constraints/`MERGE`, yet **cannot** deduplicate external side effects like sending emails or writing MongoDB.

## 13. One Event to Four Stores: No Atomic Commit Across Storage Systems

Suppose MongoDB is the authoritative Order store and updating Redis, Cassandra, and Neo4j serves read performance. A naive, unsafe approach:

~~~java
mongoOrders.apply(event);
redisCache.update(event);
cassandraHistory.insert(event);
neo4jGraph.linkOrder(event);
markBatchItemDone(event.operationId());
~~~

If Redis fails, MongoDB may have already committed. If Neo4j times out after commit, you cannot tell whether to retry when statements carry side effects. If the JVM crashes before `markBatchItemDone`, the scheduler may resend all four calls.

### 13.1. Decouple Decision from Projections

~~~text
Authoritative MongoDB transaction
    |- Apply/confirm Order command by operationId
    |- Write outbox event (same transaction)
    |
    v
  durable decision + outbox
    |
    v
  outbox publisher (at-least-once delivery)
    |
    +--> Redis projector (idempotent)
    +--> Cassandra projector (idempotent)
    +--> Neo4j projector (idempotent)
    |
    v
 per-target durable progress + reconciliation
~~~

This works only if MongoDB supports a transaction matching your schema/topology and the code writes **Order mutation + outbox record in the same transaction**. If Cassandra/Neo4j is the event source instead of MongoDB, apply the same principle using that source's atomicity boundary. Outbox is a pattern, not magic turning all writes into exactly-once.

### 13.2. Each Target Has Its Own State

~~~text
operationId=event-001
  authoritativeOrder: APPLIED(version=17)
  redisCache:          APPLIED
  cassandraHistory:    INDETERMINATE
  neo4jGraph:          RETRYABLE_FAILED
~~~

**Never** mark the whole system's event `FAILED` just because Neo4j errored; the Order decision succeeded. Nor should you report `ALL_PROJECTIONS_READY` while Cassandra is indeterminate. APIs and job statuses can distinguish `DECISION_APPLIED` from `PROJECTIONS_PENDING`.

### 13.3. At-Least-Once Delivery + Idempotent Consumers

A projector can:

1. Receive event `(tenantId, operationId, payloadHash)` from outbox/stream.
2. Check source version/order key and target projection.
3. Write the target via replay-safe operations (stable keys/conditional updates/`MERGE`).
4. Persist checkpoint/ACK **only after sufficient proof the target applied**.
5. If crashing before ACK, the event is redelivered and the target **recognizes it as already applied**.

This does not guarantee "exactly-once delivery." Network/brokers may deliver data **multiple times**, while the design aims to keep **the business effect occurring once** within the defined scope. Never claim end-to-end exactly-once if unprotected external side effects exist outside transactions.

### 13.4. "Mark Done Before Writing" Is Dangerous

~~~text
Consumer marks event DONE in work ledger
     |
     v
Crash before Neo4j MERGE
     |
     v
Next worker sees DONE => skips forever
~~~

Writing the target first and checkpointing afterward risks **duplicate attempts**, which with a properly idempotent target is far safer than checkpointing early and losing writes. Still, if the target write is not replay-safe, both orders are dangerous; redesign the operation/ledger around a valid atomicity boundary.

### 13.5. Projections Never Decide Whether an Order Exists

Neo4j lacking `(Customer)-[:PLACED]->(Order)` immediately after a MongoDB commit may simply be consumer lag. Redis missing a cache key may be eviction. Cassandra missing a history row may be a pending event. Never retry creating a **new Order** in MongoDB just because a projection lacks the record; always read the authoritative source by business key/version.

## 14. Choosing Atomicity Scope by Business Requirement

Batches generally fall into two types:

**Type A — Item-independent:** 1,000 events across many Orders, each with its own operation ID. Item A succeeding does not require item B to succeed. Subsets can retry, invalid items move to DLQ, and processing continues.

**Type B — Group-coupled:** two legs of a money transfer, or an Order mutation spanning multiple records that must **commit together**. "Leg A succeeded, leg B failed" is unacceptable even if the driver gives per-item results; use a suitable transaction boundary, or a stateful saga/compensation design.

| Level | Atomicity unit | Can retry independent subsets? |
| --- | --- | --- |
| HTTP upload API | One request carrying many items | Only if upload contract allows |
| Job/chunk | Group of items for transport | Depends on target API/transactions |
| MongoDB individual write | One document operation | Yes with stable keys |
| MongoDB multi-doc transaction | Writes inside the transaction | Never assume partial commits inside a transaction |
| Redis Lua script | One script on a supported slot/node | No SQL rollback; account for script errors/durability |
| Cassandra logged batch | Batch mutations per batchlog semantics | No SQL isolation/rollback; account for coordinator/timeouts |
| Neo4j managed transaction | Graph writes in the transaction | Whole chunk may roll back prior to commit |
| Cross-store workflow | No default global atomicity | Needs outbox/saga/idempotent projections |

### 14.1. Never "Split" an Indivisible Transaction

If 100 items represent **one unified decision**, splitting them into ten chunks and retrying one chunk can violate the invariant. Conversely, cramming 1,000 independent items into one giant transaction lets one poison item roll back everything, spikes lock contention, and complicates recovery. Design the **business unit** first, then decide chunking.

### 14.2. Batch Size Is an Operational Parameter

Pick chunk sizes based on:

- Driver/server limits on count/bytes, payload size, and connection pools.
- p95/p99 latency, timeout budgets, lock waits, and retry cost.
- Same-partition/aggregate concentration and contention risk.
- Request/response/Java object memory footprint.
- Checkpoint size and reconciliation cost.
- SLOs of sibling services sharing the cluster.

If 1,000-item chunks regularly time out while 100-item chunks succeed cleanly, reduce chunk size. Yet **adjusting batch size never fixes a non-idempotent operation**; establish stable keys/ledgers first.

### 14.3. Grouping by Aggregate to Prevent Races

If multiple events for the same Order require strict ordering, the batch worker can partition by `(tenantId, orderId)`, keeping a single processing lane per aggregate alongside version checks. Events for different Orders run in parallel; events for the same Order enforce ordering/compare-and-set. Partitioning cuts contention, yet does not replace uniqueness checks across worker restarts or lease expirations.

## 15. Reconciling `INDETERMINATE`: Never Guess from Silence

When the client knows a write was sent yet got no clear outcome, **never automatically classify it as FAILED**. Reconciliation depends on the store:

| Store | Exact evidence readable | Note |
| --- | --- | --- |
| MongoDB | Document by `(tenantId,eventId)`, `payloadHash`/version | Pick read/write concern and session/failover semantics; secondary lag causes false misses |
| Redis | Operation marker/hash and target state in same atomic script | TTL/eviction/failover/persistence can lose markers; do not rely on cache markers as durable truth outside contract |
| Cassandra | Row by full primary key, `payload_hash`, LWT result | Consistency/serial policy governs post-timeout reads; counters are not replay-safe |
| Neo4j | Unique `ImportedEvent` node, `payloadHash`, or decision node/relationship version | Cluster/bookmarks, commit ambiguity, graph projection lag |

### 15.1. Reconciliation Distinguishes Three Results

~~~text
lookup(operationId, tenantId)
           |
           +-- found + same payload -> ALREADY_APPLIED
           |
           +-- found + different    -> PERMANENT_CONFLICT
           |
           +-- missing/uncertain    -> INDETERMINATE
                    |
                    +-- if target replay-safe: retry within budget
                    +-- if not safe yet: wait/re-read/manual review
~~~

A single missing lookup from a **weak-consistency source** only proves "not observed on that read path," not "does not exist." Where the source proves a request was rejected pre-send or cleanly rolled back, it can transition to safe retry; record that proof per driver/transaction semantics.

### 15.2. A Dedupe Receipt May Not Reflect Current State

Event `set status=READY` applied at version 5, then a newer event moved status=`SHIPPED` at version 6. Replaying the old event may be recognized as `ALREADY_APPLIED(v5)`, **yet the current Order state is v6**. Never use the v5 receipt to overwrite `READY`. The operation ledger answers "was this command applied," not "what is the current state."

### 15.3. Prolonged Unknowns Need Their Own Operational State

Never leave items stuck in `RETRYABLE_FAILED` when every retry is a risky mutation. After a time/attempt threshold:

~~~text
INDETERMINATE
    -> RECONCILING
    -> RECONCILED_APPLIED
    -> CONFLICT
    -> REQUIRES_MANUAL_REVIEW
~~~

An item in `REQUIRES_MANUAL_REVIEW` must still have an owner, SLA, `operationId`, evidence, and resolution path—never dropped from the queue just because it "expired retries."

## 16. HTTP API Design and Job Status

Batch ingestion APIs usually fit an **asynchronous job** model when spanning multiple stores or facing tight SLOs:

~~~http
POST /v1/imports
Idempotency-Key: batch-2026-11-29-01
Content-Type: application/json

{
  "items": [
    {
      "operationId": "event-001",
      "aggregateId": "O-101",
      "payloadHash": "sha256:AAA"
    },
    {
      "operationId": "event-002",
      "aggregateId": "O-102",
      "payloadHash": "sha256:BBB"
    }
  ]
}
~~~

A `202 Accepted` only means the server **accepted the job per contract**; it does not prove all items committed across all stores.

~~~json
{
  "batchId": "batch-2026-11-29-01",
  "state": "PARTIAL_NEEDS_RECONCILIATION",
  "totals": {
    "accepted": 2,
    "confirmedApplied": 1,
    "alreadyApplied": 0,
    "permanentRejected": 0,
    "retryableFailed": 0,
    "indeterminate": 1
  },
  "items": [
    {
      "operationId": "event-001",
      "state": "CONFIRMED_APPLIED"
    },
    {
      "operationId": "event-002",
      "state": "INDETERMINATE",
      "nextAction": "RECONCILE"
    }
  ]
}
~~~

### 16.1. Same Batch ID with Different Payload Is Not a Retry

If a client resends `Idempotency-Key: batch-2026-11-29-01` yet changes the item list, operation IDs, or payloads in a business-meaningful way, the server must return **ID_REUSE_CONFLICT** rather than merging a new batch into the old state. Use a **batch-level canonical hash** alongside item-level hashes.

### 16.2. Never Leak Cross-Tenant Info Through Batch Status

The status endpoint must verify tenant/actor authorization before reading receipts, not rely solely on unguessable Batch IDs. Per-item errors can contain keys, sensitive data, or driver messages; return **normalized error codes**, keep raw details in access-controlled logs, and never return connection strings, SQL/CQL/Cypher, or stack traces to clients.

### 16.3. Error Code Mapping Policy

| Scenario | Suggested code/response |
| --- | --- |
| Batch accepted and processing | `202 Accepted` + status URL |
| Upload fails overall schema | `400/422` per API contract |
| Batch ID reused with different payload | `409 Conflict` or equivalent domain error |
| One item permanently rejected | Item-level `PERMANENT_REJECTED`; do not hide succeeded items |
| Backend temporarily unavailable | `503` or job pending-retry status |
| Commit of an item undetermined | Item-level `INDETERMINATE`; never claim success/failure |
| Retry after completion | Return existing receipt; do not create a new job |

In batch jobs, **per-item status** matters far more than forcing a single HTTP status code to summarize mixed outcomes.

## 17. DLQ and Permanent Errors: Preserving Bad Data for Remediation

A failing item:

~~~text
tenantId=shop-a
operationId=event-015
errorCode=UNSUPPORTED_SCHEMA_VERSION
errorField=schemaVersion
sourceMessageId=stream-19002-0
attempts=1
~~~

A schema version error cannot be fixed by retrying the same payload 100 times. Route it to a **DLQ/review queue** storing the protected original payload, reason code, schema version, lineage, and timestamp. Never dump raw PII/secrets into an unprotected DLQ.

### 17.1. When Is Redrive Permitted?

- Input corrected with **new business intent**: assign a new operation ID or link back to the old ID per domain policy, rather than "changing content under the same ID" and calling it a retry.
- Transient issue resolved: redrive with the same stable operation ID and an idempotent target.
- Unreconciled unknown: redrive only when the target has replay-safe semantics or proof the prior attempt never applied.
- Duplicate detected with differing hash: requires source/data integrity review—never force-overwrite an old receipt.

### 17.2. Never Break Event Ordering When Skipping a Poison Item

If an Order must process `CREATED(v1)` → `PAID(v2)` → `SHIPPED(v3)`, a permanently failing v2 while the worker applies v3 breaks the state machine. For ordered aggregate streams, **pause that aggregate's lane**, send to DLQ with an owner, and decide fix/skip under control—while independent Orders proceed freely.

### 17.3. Ledger TTL/Retention

If operation receipts expire after 7 days while the producer can redeliver for 30 days, deduplication disappears on day 20. Size **dedupe windows** and retention around max source message age, retry/recovery SLAs, audit/legal mandates, and side-effect risk. Expired receipts on workflows still open to replay must rely on long-lived source identity/uniqueness or policies rejecting stale replays.

## 18. Observability and Alerting: Retry Success Alone Is Not Enough

A batch worker can show "99.9% eventual success" while still creating duplicate rows/charges because every item ran multiple times before recording a receipt. Metrics must separate **correctness** from **performance**.

| Recommended metric | Meaning |
| --- | --- |
| `batch_items_received_total` | Accepted normalized operations |
| `batch_items_confirmed_applied_total` | Items with ACK/confirmed source proof |
| `batch_items_already_applied_total` | Hash-verified dedupe hits |
| `batch_items_permanent_rejected_total` | Non-retryable validation/business failures |
| `batch_items_retryable_failed_total` | Transient retryable failures |
| `batch_items_indeterminate_total` | Undetermined commits |
| `batch_retry_attempts_total` | Attempt counts split by target/error class |
| `batch_retry_budget_exhausted_total` | Attempts/deadline exhausted needing review |
| `batch_id_reuse_conflict_total` | Same op ID with different payload |
| `batch_duplicate_detected_total` | Duplicate effects/rows needing resolution |
| `batch_reconciliation_latency_ms` | Time from unknown to resolution |
| `batch_oldest_pending_age_seconds` | Age of oldest unresolved item |
| `batch_progress_lease_conflicts_total` | Stale worker/lease fencing races |
| `batch_dlq_depth` | Failing items awaiting manual review |
| `batch_source_version_lag` | Source → projection lag |
| `batch_db_pool_wait_ms` | Pool contention; chunk/concurrency exceeding capacity |

These metric names are **application suggestions**, not guaranteed built-in driver exporters. Never use `operationId`, `orderId`, or `userId` as unbounded-cardinality labels. Use access-controlled traces/logs to look up details by stable ID.

### 18.1. Batch Latency Is More Than Send Duration

Measure separately:

~~~text
ingest -> validation
       -> queue wait
       -> first DB attempt
       -> transient retry delay
       -> reconciliation
       -> all targets ready
~~~

A `bulkWrite` taking 150 ms followed by 20 minutes of reconciliation cannot be reported as "batch completed in 150 ms." For SLA-bound data, track **end-to-end time-to-fully-applied** and time-to-authoritative-decision.

### 18.2. Alerting by Business Risk

Critical alert thresholds:

- Rising or overdue `INDETERMINATE` past the reconciliation deadline.
- Duplicate effects > 0 for Orders/payments/unique commands.
- Aged DLQ items lacking an owner.
- Event/projection lag breaching freshness contracts.
- Rising bulk write concern errors after topology changes.
- Spiking transient retry rates overloading backends.
- Cross-tenant/ID-reuse conflicts requiring security/data review.

A high "retry succeeded" rate **is insufficient** proof of system health if unknowns, duplicates, or p99 latency keep climbing.

## 19. Testing Per-Item Outcomes and Retrying the Exact Subset

A unit test can validate subset selection by **operation ID**, independent of input order. This is the minimum logic before wiring MongoDB/Cassandra/Redis/Neo4j:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record ItemReceipt(String operationId, ItemState state) {}

final class RetrySelection {
    static Set<String> itemsSafeToSend(
            List<ItemReceipt> receipts) {
        return receipts.stream()
            .filter(r ->
                r.state() == ItemState.NOT_SENT ||
                r.state() == ItemState.RETRYABLE_FAILED)
            .map(ItemReceipt::operationId)
            .collect(Collectors.toSet());
    }

    static Set<String> itemsToReconcile(
            List<ItemReceipt> receipts) {
        return receipts.stream()
            .filter(r -> r.state() == ItemState.INDETERMINATE)
            .map(ItemReceipt::operationId)
            .collect(Collectors.toSet());
    }
}
~~~

With JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Set;

class RetrySelectionTest {
    @Test
    void sendsOnlyKnownRetryableAndNotSent() {
        List<ItemReceipt> receipts = List.of(
            new ItemReceipt("event-1",
                ItemState.CONFIRMED_APPLIED),
            new ItemReceipt("event-2",
                ItemState.PERMANENT_REJECTED),
            new ItemReceipt("event-3",
                ItemState.RETRYABLE_FAILED),
            new ItemReceipt("event-4",
                ItemState.INDETERMINATE),
            new ItemReceipt("event-5",
                ItemState.NOT_SENT)
        );

        assertEquals(
            Set.of("event-3", "event-5"),
            RetrySelection.itemsSafeToSend(receipts));
        assertEquals(
            Set.of("event-4"),
            RetrySelection.itemsToReconcile(receipts));
    }
}
~~~

This tests **state classification**, not database idempotency. Production adds `attempts`, deadlines, lease/fencing, stable payloads, and unknown reconciliation. Still, if even this test fails (e.g., routing `event-4` into retries), the worker is definitely **violating the unknown rule**.

### 19.1. Testing MongoDB Bulk Index Mapping

Simulate an attempt:

~~~text
input to bulkWrite(ordered=false):
  index 0 = op-A
  index 1 = op-C
  index 2 = op-B
  index 3 = op-D

bulk write errors:
  index 2 = duplicate key
  index 3 = validation error
~~~

Requirements:

1. Map `index 2` to `op-B` and `index 3` to `op-D`.
2. On duplicate key B, exact-read `(tenantId,op-B)` and compare `payloadHash`.
3. D has a permanent schema error → DLQ.
4. A/C are marked confirmed only per actual evidence/ACK/write concern; if commit ambiguity exists, mark unknown.
5. Retry subsets with stable IDs; never use a later attempt's index to confirm an older item.

Switching to `ordered=true`, the error at index 2 can leave index 3 **unsent**, so never assign a validation error to D unless the driver actually executed D. This test cleanly validates ordered vs. unordered differences.

### 19.2. Testing Duplicate Payload Mismatch

~~~text
Attempt 1:
  op-A, hash=AAA -> APPLIED

Attempt 2:
  op-A, hash=AAA -> ALREADY_APPLIED

Attempt 3:
  op-A, hash=BBB -> PERMANENT_CONFLICT
~~~

All target stores must distinguish valid replays from ID reuse conflicts. If an implementation only checks "ID exists" and returns `SUCCESS` for hash BBB, the test must fail. For stateful status transitions, also validate versions/expected state so stale updates never overwrite newer ones.

## 20. Concurrency Tests: Two Workers Sending the Same Event

A bug that only surfaces when **two workers run concurrently**:

~~~text
Worker A                   Worker B
--------                   --------
claim event-X             claim event-X
check not exists          check not exists
insert event-X            insert event-X
commit                    commit
~~~

A split "check then insert" has a race window. A source-level unique constraint/conditional insert/atomic script is the final guardrail; work leases only reduce race frequency.

### 20.1. Concurrency Scenarios to Test

| Scenario | Postcondition to prove |
| --- | --- |
| Two workers upsert same Mongo event ID | Exactly one document per unique tuple; `payloadHash` unchanged |
| Two workers call Cassandra `IF NOT EXISTS` | One `[applied]=true` (when fully observed); the other reconciles to already applied |
| Two workers run Redis Lua dedupe | Counter increments once per operation ID; marker/hash preserved |
| Two workers `MERGE` Neo4j event node | One event node per constraint; no duplicate side effects/relations |
| Worker A's lease expires; B claims | Stale A does not overwrite B's progress; target remains idempotent |
| Same operation ID, different payload | One valid outcome; conflict recorded, no overwrite |
| Retry after aggregate changed version | Old replay does not regress source state version |
| Two events for same Order out of order | Version/state machine rejects invalid transition order |

### 20.2. JUnit Stress Skeleton with `CountDownLatch`

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

class SameOperationConcurrencyTest {
    private EventSink sink;    // Injected from integration test harness.
    private EventSource source; // Queries source by exact key.

    @Test
    void concurrentSameOperationDoesNotDuplicate() throws Exception {
        String tenant = "shop-a";
        String opId = "event-race-001";
        CountDownLatch start = new CountDownLatch(1);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            var first = pool.submit(() -> {
                start.await();
                return sink.writeIfAbsent(tenant, opId, "sha256:AAA");
            });
            var second = pool.submit(() -> {
                start.await();
                return sink.writeIfAbsent(tenant, opId, "sha256:AAA");
            });
            start.countDown();

            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
        }

        assertEquals(1, source.countByExactKey(tenant, opId));
        assertEquals("sha256:AAA",
            source.readPayloadHash(tenant, opId));
    }
}
~~~

`EventSink` and `EventSource` are interfaces from an **integration test harness** backed by real stores; the code will not run standalone without fixtures/DI. It uses `shutdownNow()` inside `finally` for Java 17 compatibility rather than relying on newer JDK `ExecutorService.close()`. In a real test, capture both futures' outcomes and verify one success/one already-applied or conflict/race outcome per backend, reconciling any transient errors.

**`CountDownLatch` does not guarantee two writes collide at the exact commit instant**; repeat across many iterations, use synchronization/fault injection at targeted points, and allocate fresh tenant/ID fixtures per run. Two requests can still reach the DB sequentially despite starting together.

### 20.3. Prove No Duplicate Side Effects, Not Just No Duplicate Rows

If `OrderCreated` also sends an email, checking "MongoDB has only one event document" **is insufficient**. Two workers could both send emails before one gets rejected by the unique constraint. Verify the **outbox/notification ledger**, downstream deduplication, and **when emails are allowed to be sent**.

### 20.4. Negative Test: Dropping the Unique Index

In an isolated lab database, temporarily disable/drop the unique constraint and run two workers doing `check-then-insert`. You can observe duplicate records or races. The goal is not deterministic duplication every run, but proving **application-level checks are insufficient protection**. Restore the constraint and verify zero violations afterward.

## 21. Fault Injection: Inject Failures at the Exact Right Moments

Testing "server down before receiving request" proves nothing about **lost ACK after commit**. Distinguish these points in time:

~~~text
T0: claim item
T1: build request
T2: send attempt over network
T3: server executes item
T4: server commits / applies write
T5: server sends ACK
T6: client receives ACK
T7: persist progress checkpoint
T8: acknowledge broker message
~~~

### 21.1. Failure Matrix by Timestamp

| Failure point | Example | What to verify |
| --- | --- | --- |
| Before T2 | Worker crashes before send | Item is `NOT_SENT`; restart sends cleanly |
| T2–T3 | Network drops mid-send | Possibly unknown unless proof shows request never reached server |
| T3–T4 | Server rejects/transaction rolls back | Per-item failure; zero side effects once rollback confirmed |
| T4–T6 | **ACK lost after commit** | Marked `INDETERMINATE`; source reconciled by stable ID |
| T6–T7 | Client gets ACK then crashes before checkpoint | Replay on restart creates no duplicate |
| T7–T8 | Ledger DONE yet broker un-ACKed | Redelivery skips/dedupes safely |
| Between targets | Mongo succeeds, Cassandra fails | Independent per-target states; no fake Mongo rollback |
| Lease timeout | Old worker still running | Fencing on progress, idempotency at target |
| Refresh/reindex lag | Projection lags behind | Never treat projection miss as business source `NotFound` |
| Failover | New replica/leader hasn't seen write | Never take a stale read as proof write never applied |

### 21.2. Simulating Failure Immediately After Source Commit

~~~text
1. Create event with operationId=event-X.
2. Let authoritative DB commit the event.
3. Intentionally drop ACK/connection before worker saves progress.
4. Restart worker; ledger still shows PENDING/INDETERMINATE.
5. Worker reads source by exact key/event ID.
6. Matching payload => ALREADY_APPLIED.
7. Assert no second document/edge/counter increment/notification.
~~~

If a test only restarts the worker at T1 before sending, it skips the hardest failure mode. With MongoDB/Cassandra/Neo4j, understand how to inject client/server network faults without corrupting test state; for Redis, also test persistence/failover separately.

### 21.3. Testing Slow Servers and Retry Storms

Hold 1,000 items in the queue, artificially spike DB p99 latency, and have 10 workers retry concurrently. Measure:

- Attempts per item and total DB QPS.
- Whether `nextAttemptAt`/jitter spreads out or clusters.
- Latency of other requests sharing the cluster.
- Connection pool wait queues, memory, and CPU.
- Whether deadline-exhausted items land in DLQ/review instead of silently vanishing.

Never just assert "all items eventually succeeded" if the retry process caused duplicates or breached cluster SLAs.

### 21.4. Testing Partial ACKs and Truncated Responses

When transport/driver returns only part of a response or closes mid-batch, **never fabricate completion receipts for items lacking proof**. Design the adapter so:

~~~text
returned index 0 -> confirmed
returned index 1 -> permanent error
no response for index 2..99 -> UNKNOWN/NOT_SENT by evidence
~~~

Never treat "absence from errors" as success when a write concern error occurred or the source has not confirmed adequately.

### 21.5. Testing Recovery After One Week

Do not test only 100 ms retries. Simulate redeliveries 7 days or 30 days later per retention contracts; verify markers/unique keys still block duplicates. If policy guarantees deduplication only for a short window, the API must **publish and enforce that window**, rejecting overdue replays or checking a more durable source.

## 22. Capstone Lab: Importing 10,000 Events with Exact Recovery

Build a Java program ingesting **10,000 `OrderCreated`/`OrderPaid` events** across multiple tenants. Each event carries `operationId`, `orderId`, `schemaVersion`, canonical payload, and `payloadHash`. End goal:

~~~text
10,000 input items
   |
   +-- exact number of unique valid source events
   +-- no duplicate business effects
   +-- invalid payloads visible in DLQ
   +-- all unknown outcomes reconciled or reviewed
   +-- independent projections converge
~~~

### 22.1. Phase A — Preparation and Classification

1. Define **business key** and **operation ID**. Explain why `batchId + index` fails across reordering/retries.
2. Write a canonical payload serializer, hash fields affecting business meaning, and distinguish identical-hash replays from different-hash ID reuse.
3. Design a progress ledger with `PENDING, CLAIMED, RETRYABLE_FAILED, INDETERMINATE, DONE, PERMANENT_REJECTED`, plus `attempts, deadline, leaseEpoch`.
4. Build fixtures with 200 schema-invalid events, 100 redelivered events sharing operation IDs, 20 duplicate-ID-different-payload events, and multiple events per Order.
5. Batch by bytes/count and aggregate; guarantee no duplicate op ID **within the same submitted chunk**.
6. Write pure Java functions selecting retry subsets, routing unknowns to reconciliation, and DLQing bad items.

**Criteria:** state counts sum to the total **valid unique operations per input definition**; duplicate submissions are recorded without inflating decision counts. Never use `events.size()` as business decision count if input includes redeliveries.

### 22.2. Phase B — MongoDB

1. Create a unique index on `(tenantId,eventId)`.
2. Write bounded `bulkWrite` using `UpdateOneModel + $setOnInsert + upsert(true)`.
3. Compare `ordered(true)` and `ordered(false)` when one operation fails validation.
4. Catch `MongoBulkWriteException` and map error indices back to the attempt's `operationId`s.
5. On duplicate key, exact-read and compare hashes rather than blanket success.
6. Simulate response loss after partial commits; verify replays with the same ID create no second document.
7. Send an older event after a newer one; prove immutable event upsert does not overwrite current Order state.

**Criteria:** each `(tenantId,eventId)` has at most one immutable event; ID reuse with a different payload is rejected, and source state never regresses versions.

### 22.3. Phase C — Redis

1. Write a simple Lettuce `GET`/`SET` cache pipeline; observe per-command futures and errors.
2. Drop the connection after `flushCommands`; never assume zero commands executed.
3. Use `SET NX` to dedupe a test key and explain TTL/durability limits.
4. Write a Lua script **pre-validating** keys/values/delta, checking operation markers, and updating a counter; race two workers with the same ID.
5. On Redis Cluster, ensure multi-key scripts share a hash slot while avoiding a tenant-wide hot slot.
6. Have Redis Streams redeliver a message before/after `XACK`; ensure the consumer creates no MongoDB duplicates.
7. Simulate a restart past TTL and evaluate whether markers still cover the advertised dedupe window.

**Criteria:** Redis cache can be rebuilt; business events are never lost due to writing Redis markers before MongoDB source writes. If Redis owns a specific invariant, specify exact persistence/failover guarantees.

### 22.4. Phase D — Cassandra

1. Design `order_events_by_order` with partition key and stable event ID.
2. Write the same event twice with normal CQL `INSERT` and observe upsert semantics.
3. Test `IF NOT EXISTS`, distinguishing `[applied]=false` from network errors.
4. Inspect `payload_hash` of existing rows; detect ID reuse with differing hashes.
5. Compare logged/unlogged batches on same/different partitions under real constraints; never use multi-partition batches to "benchmark SQL transactions."
6. Inject coordinator timeouts and retries; use proper read consistency for reconciliation.
7. Test retried counter increments: prove lack of default idempotency and design an alternative.

**Criteria:** projections/history rows never duplicate by chosen key, and logged batches are never mistaken for SQL rollback/serializable transactions.

### 22.5. Phase E — Neo4j

1. Create a composite unique constraint on `ImportedEvent(tenantId,eventId)`.
2. Import a chunk with `UNWIND + MERGE + ON CREATE SET`.
3. Validate row counts and `storedHash`, throwing to roll back the transaction on mismatch.
4. Link event nodes to Orders by tenant and business key; never auto-create missing Orders.
5. Race two workers with the same event ID; verify only one event node exists.
6. Compare one chunk in a managed transaction vs. multiple chunks in `CALL ... IN TRANSACTIONS` (where supported), explaining partial commit differences.
7. Intentionally inject duplicate relationships in a broken fixture to prove unique node constraints do not guard all edge cardinalities.

**Criteria:** graph contains no duplicate imported event nodes; relationships obey domain invariants and transaction outcomes reconcile after lost ACKs.

### 22.6. Phase F — End-to-End Recovery

Designate MongoDB as source of truth. Once `OrderEvent` commits, outbox publishes to Redis, Cassandra, and Neo4j. Trigger these cases:

~~~text
case 1: Mongo committed, app crashed before outbox publish
case 2: Redis projector applied, worker crashed before ACK
case 3: Cassandra coordinator timeout after LWT may have applied
case 4: Neo4j managed transaction committed but ACK lost
case 5: two workers reclaimed same leased job
case 6: one event rejected permanently for invalid schema
case 7: payload changed under same operationId
case 8: same Order receives events out of version order
~~~

For each case, submit:

- Sequence diagram/timeline covering request, database, broker, and progress ledger.
- State before, immediately after failure, and after reconciliation.
- Total **unique effects**, total attempted writes, and retries.
- Evidence proving which items applied and which remain unknown.
- Mechanism preventing stale worker checkpoints from overwriting newer state.
- Notes on **untested failure modes**.

### 22.7. Grading Rubric

| Criterion | Passing bar |
| --- | --- |
| Stable identity | `operationId`/`payloadHash` invariant across retries |
| Source-side uniqueness | Constraint/CAS/script in proper scope, not just an in-JVM `Set` |
| Per-item classification | Bulk exceptions never collapsed to all-failed |
| Unknown handling | Reconcile/indeterminate present; no blind non-idempotent retries |
| Durable progress | Worker restarts recover cleanly; leases fenced |
| Backend semantics | Distinguishes Mongo bulk, Redis pipeline/Lua, Cassandra batch/LWT, Neo4j tx |
| Bounded retries | Bounded attempts/deadlines/concurrency with jitter |
| DLQ | Poison items retained with owner and redrive rules |
| Cross-store workflow | Clear authority/outbox/projection lag; no false distributed-atomicity claims |
| Security | Tenant scope and authorization on batch receipts/operations |
| Test evidence | Covers concurrent writers + lost ACK + post-commit restart + hash mismatch |
| Observability | Tracks duplicate count, unknown age, retry amplification, and projection lag |

## 23. Approaches That Sound Reasonable Yet Fail

### 23.1. "BulkWriteException Means the Whole Batch Failed"

False because unordered writes may have processed many items, ordered writes may have stopped early, and write concern/network errors leave outcomes uncertain. **Fix:** retain per-attempt mappings, classify errors by index, and reconcile unknowns.

### 23.2. "Just Re-Insert, the Unique Index Will Handle It"

A unique index blocks key collisions, yet:

- If the client generates a **new ID** per retry, uniqueness does not help.
- If the same key has a different payload, you must catch **ID reuse conflicts**.
- A MongoDB index does not deduplicate an **email/payment** in another system.
- For `$inc` mutations, a unique document ID does not prevent double-counting.

**Fix:** stable `operationId` + canonical hash + source atomic idempotency + domain-specific conditional writes.

### 23.3. "Mark Progress DONE First to Avoid Retries"

If the worker crashes after `DONE` yet before the source write, data is lost. **Fix:** source commit/decision evidence first, checkpoint afterward, and safely absorb redeliveries with idempotency. Across separate transactions, recovery must reconcile.

### 23.4. "One Missing GET Means the Write Never Committed"

Stale replica reads, cache misses, or projection lag cause false misses. **Fix:** query the authoritative source/identity under the proper consistency/freshness contract; without sufficient proof, keep unknown.

### 23.5. "Pipeline/Lua/Batch Are All the Same Because They Batch"

False: Redis pipelining optimizes round trips; Lua executes commands atomically inside Redis yet offers no SQL rollback after mutations on error; Cassandra logged batches use batchlogs for eventual completion without SQL isolation; Neo4j transactions commit/roll back inside one graph DB; MongoDB bulk outside transactions performs partial writes. **Fix:** design per target using actual semantics.

### 23.6. "Retry Succeeded Means Zero Duplicates"

A worker can send duplicate emails before the DB reports `AlreadyApplied`. Verify **business effects**, outbox/consumer dedup, and downstream effect counts. Retry-success rate is an operational metric, **not proof of uniqueness**.

### 23.7. "`maxAttempts=3`, So Every Layer Retries Three Times"

If gateway, service, and driver all retry, actual attempts multiply dramatically. **Fix:** assign one retry owner, account for driver-level retries, enforce one total budget, and prevent retry storms.

### 23.8. "Drop the Item After Max Attempts"

Exhausting attempts means routing to DLQ/manual review or another policy—**never** dropping data. For critical unknown writes, keep the operation ID/source evidence for long-term reconciliation.

### 23.9. "Partial Retry Means Any Group Can Be Split"

Items sharing an all-or-nothing invariant (like two payment legs) cannot be arbitrarily split into independent ops. **Fix:** define business atomicity boundaries or sagas before chunking.

### 23.10. "Once Written, Emit Completed Immediately"

When multiple stores act as projections, `MongoDB applied` does not mean `Redis/Cassandra/Neo4j ready`. **Fix:** report decision status separately from projection status; declare complete only as each target meets its SLA evidence.

## 24. Pre-Production Verification Checklist

- [ ] Every item has a **stable `operationId` + tenant scope + canonical payload hash**.
- [ ] Uniqueness/conditional writes/deduplication enforced at **the authoritative data source**.
- [ ] Non-idempotent commands (`INCR`, counters, payments) are never blindly retried.
- [ ] Adapters distinguish **confirmed/retryable/permanent/indeterminate/not sent**.
- [ ] Bulk error indices are resolved only against **the current attempt's mapping**.
- [ ] Bounded attempts, deadlines, jitter, and batch size/byte/in-flight caps are enforced.
- [ ] Durable progress ledger, lease/fencing, and restart recovery exist.
- [ ] Reconciliation path handles lost ACKs/unknown commits without trusting stale replicas.
- [ ] DLQ and redrive policies respect operation ID/schema/version.
- [ ] Outbox/projection consumers handle redeliveries with **per-target idempotency**.
- [ ] Order/source-of-truth status is separated from Redis/Cassandra/Neo4j projections.
- [ ] Tenant/ACL enforcement covers write paths, logs, and batch status endpoints.
- [ ] Tests cover concurrent same-ID writers, hash mismatches, and post-commit faults.
- [ ] Metrics track unknown age, duplicate effects, source lag, retries, and lease conflicts.
- [ ] Receipt backups/retention outlast redelivery and operation replay windows.
- [ ] Authoritative-decision SLO and all-projections-ready SLO are published separately.

## 25. Summary and References

**Retrying only the failed subset** is far more than filtering a list by `error.getIndex()`. Avoiding duplicates requires end-to-end design from when an intent receives its ID until the source commits and every worker/projection can reconcile:

1. **Assign stable identities:** `(tenantId, operationId)` and canonical payload hash; never regenerate IDs on retry.
2. **Enforce guardrails at the source:** unique constraints, conditional writes, atomic scripts, or proper transactions/locks. In-memory sets or queue statuses are insufficient.
3. **Classify per item:** confirmed, already applied, permanent reject, retryable failure, unknown, and not sent; never infer all-failed from a bulk exception.
4. **Retry within bounds:** only eligible subsets, same operation IDs, bounded attempts/deadlines/concurrency, and jitter; never repeat non-idempotent side effects.
5. **Reconcile unknowns:** commits can succeed even when the client loses ACKs; read exact operation/payload at sufficient consistency before concluding.
6. **Recover durably:** durable progress, fencing, DLQs, outboxes, and per-target receipts; failures between source write and progress ACK are normal scenarios to test.
7. **Measure what matters:** duplicate-effect counts and unknown/reconciliation latency matter as much as throughput/batch latency.

### Official References for Driver and Version Verification

- [MongoDB Java Driver — Bulk Write Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/): `bulkWrite`, ordered/unordered, write models, and errors.
- [MongoDB Manual — Retryable Writes](https://www.mongodb.com/docs/manual/core/retryable-writes/): automatic retry conditions and limitations.
- [MongoDB Manual — Unique Indexes](https://www.mongodb.com/docs/manual/core/index-unique/): uniqueness and duplicate data.
- [MongoDB Manual — Transactions](https://www.mongodb.com/docs/manual/core/transactions/): atomicity/commits and error handling.
- [Redis Documentation — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/): round-trip optimization, not atomic transactions.
- [Redis Documentation — Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/): atomic execution and script limitations.
- [Redis Documentation — Streams](https://redis.io/docs/latest/develop/data-types/streams/): message IDs, consumer groups, pending entries, and ACK.
- [Apache Cassandra — BATCH CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): batch semantics, isolation, and consistency.
- [Apache Cassandra Java Driver 4.x — Idempotence](https://apache.github.io/cassandra-java-driver/4.19.0/manual/core/idempotence/): per-statement retries/speculative execution.
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/): match-or-create and limitations.
- [Neo4j Cypher Manual — UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/): batching rows.
- [Neo4j Java Driver Manual — Transactions](https://neo4j.com/docs/java-manual/current/transactions/): managed transactions, retries, and commits.

**Final Note:** *You cannot eliminate duplicate deliveries in distributed systems; what you can engineer is a business intent carrying a durable ID, applied once within its guaranteed scope, with verifiable evidence to determine what truly happened when a batch partially fails.*
