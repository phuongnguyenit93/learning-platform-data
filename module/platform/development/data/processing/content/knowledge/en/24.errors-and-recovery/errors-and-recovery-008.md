# Handling Partial State Across Multiple Stages

In a DATA_PROCESSING pipeline, a record can traverse many stages: **read → validate → normalize → filter → transform → join → aggregate → write sink → commit progress**. Normally, this sequence looks seamless. Yet if a worker dies, a database times out, a broker redelivers a message, or two workers process the same key, the pipeline can stall in an **incomplete/partial state**: stage A produced a result while B did not, the sink committed while the checkpoint was not saved, or a join buffered the left side without seeing the right side yet.

You cannot solve every case by "restarting from scratch" if reruns create non-idempotent side effects; nor can you "skip what already ran" without proof it persisted durably. This lesson in the **Errors and Recovery** chapter teaches how to define **intermediate states, ownership, and resume/rollback/compensation protocols** so batch, streaming, and distributed pipelines still compute accurate results across failures.

The **DATA_PROCESSING** module covers designing data processing across normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections/Stream API as well as batch, streaming, distributed models, state, windows, backpressure, and verification. Examples focus on **data correctness and recoverability**, not merely a Java `try/catch` pattern.

> **Critical invariant:** at every stage boundary, you must know which work is **durably confirmed**, which is **in flight**, which has **unknown commit outcome**, and which is **unstarted**. Advance source progress only once corresponding results or mandatory error branches are safely resolved. When multiple systems cannot commit atomically, use idempotent replay, durable state orchestration, and/or controlled compensation.

## 1. What Is Partial/Incomplete State?

An unfinished task is not necessarily an error; waiting on an API, join partner, watermark, or sink ACK is normal. **Incompleteness becomes a risk** when the program has not specified what to do if execution interrupts at that exact moment.

| Situation | Current State | Risk on Wrong Recovery |
|---|---|---|
| Record validated yet unnormalized | Input read, no canonical record | Marking processed early loses the record |
| Normalize wrote staging, join has not run | Intermediate output exists, enriched output missing | Rerun duplicates staging or uses a different reference snapshot |
| One side of stream join waiting | Pending left/right state unfinished | Purging state early loses matches; holding forever exhausts RAM |
| Group count incremented before sum | Accumulator may become inconsistent | Wrong KPIs with no exception thrown |
| Chunk uploaded 8/10 part files | Physical output exists partially | Readers see incomplete reports |
| Sink committed, client timed out | **UNKNOWN_COMMIT** on caller | Non-idempotent retry doubles effects |
| Database committed, broker missed event | One target done, other behind | Cross-system state drifts |
| Broker ACKed before outbox marked delivered | Message may redeliver | Consumers lacking dedup re-apply |
| Checkpoint advanced, sink uncommitted | Source believes record finished | Output skipped, data lost |
| Old worker keeps writing after rebalance | Two owners believe they hold authority | Stale write overwrites newer results |

**Identical "unfinished" states require different actions.** Permanent validation errors go to quarantine and close the error branch; sink timeouts with unknown outcomes require commit-marker lookup or stable-key retry; waiting join partners hold pending state until event-time deadlines; multi-system transactions with partial effects may need forward completion or compensating actions.

## 2. Three Progress Layers to Track Separately

A pipeline has at least three types of progress:

1. **Source progress**: offsets/partitions, file cursors, snapshot IDs, chunk ranges, or watermarks—tracking what was read or where replay can start.
2. **Processing progress**: which stages produced intermediate outputs, which logic version ran, which reference snapshot was joined, and what waits or retries.
3. **External effect progress**: which sinks committed, which receipts/transaction IDs reconcile, and which outbox messages delivered.

Never infer one layer from another. Example:

```text
inputOffset=420       // read or buffered by reader
stage=ENRICHED        // enrichment computed in RAM
sinkWrite=IN_FLIGHT   // request dispatched
sinkCommit=UNKNOWN    // timeout, unclear if remote committed
checkpoint=offset 400 // only progress up to 400 confirmed safe
```

These markers **do not contradict**: they measure progress at distinct boundaries. Bugs happen when a dashboard exposes one `lastProcessedOffset=420` variable and assumes "420 is safe everywhere".

### "Processed" Must Be Defined Explicitly

Separate:

| Milestone | Meaning | May Source Checkpoint Advance? |
|---|---|---|
| `READ` | Event read into RAM | No |
| `VALIDATED` | Schema/contract checked | No, unless reject branch is durably confirmed |
| `TRANSFORMED` | Canonical value built | No if only in RAM |
| `STAGED_DURABLY` | Durable, reusable intermediate output exists | Depends on downstream obligations |
| `SINK_REQUESTED` | Write call dispatched | No |
| `SINK_ACKNOWLEDGED` | Target confirmed per contract | Yes, once all mandatory effects resolve |
| `CHECKPOINT_COMMITTED` | Source progress durably saved | Finalized per protocol |

**Stage success != whole workflow success.** Each stage advances state strictly within its scope of responsibility.

## 3. State Machines for Work Items and Individual Effects

A simple *work item* model:

```text
NEW
 |
 v
CLAIMED (owner + lease/epoch)
 |
 v
RUNNING / STAGED
 |                  \
 |                   \-- permanent data error --> QUARANTINED
 v
SINK_REQUESTED
 |           \
 |            \-- timeout/unknown --> RECONCILE_REQUIRED
 v
SINK_COMMITTED
 |
 v
PROGRESS_COMMITTED --> DONE

Transient failure before COMMIT -> RETRYABLE, preserve stable work key
RECONCILE_REQUIRED -> check commit marker -> COMMITTED or RETRYABLE
```

This is an **application model**, not a single mandatory framework enum. Multi-sink workflows often need **a status record per effect**:

```text
workId = run-91/chunk-07
stage NORMALIZE:   COMMITTED (artifact A, schema v3)
stage ENRICH:      COMMITTED (artifact B, catalog v12)
stage AGGREGATE:   COMMITTED (artifact C, window policy v2)
sink POSTGRES:     COMMITTED (receipt r881)
sink WAREHOUSE:    UNKNOWN   (request w244)
sink BROKER:       PENDING   (outbox message m541)
sourceProgress:    offset 200 (not yet raised to 250)
```

Never squeeze all states into a `boolean completed`. Never equate `FAILED_RETRYABLE`, `FAILED_PERMANENT`, and `UNKNOWN_COMMIT`: retrying all three alike causes infinite loops or duplicated effects.

### Monotonic State Transitions

Within an **attempt/generation**, valid states typically advance monotonically; a worker must never overwrite newer state with older state. Enforce `stateVersion`/CAS or owner epochs. Retries use a **new attemptId** while preserving the **business work ID**; never reset an already-`COMMITTED` effect back to `NEW` just because the app restarted.

### A Downstream Failure Need Not Roll Back Upstream Stages

If normalization produced immutable artifact A and enrichment fails, you can **keep A and rerun enrichment**. If A was merely an in-RAM buffer, restarts must re-read from source and re-normalize. If an upstream stage already caused external side effects, use **transactions, idempotency, or compensation** rather than expecting stack unwinding to revert external systems.

## 4. Cross-Stage Example: Order Enrichment and Aggregation

Suppose a pipeline processes orders:

```text
Broker Orders
   |
   v
[1 Validate] -- invalid --> Quarantine (durable)
   |
   v
[2 Normalize] amount -> amountCents, eventTime -> Instant
   |
   v
[3 Enrich] productId -> category per catalogSnapshotId
   |
   v
[4 Aggregate] group=(tenant,category,window)
   |
   v
[5 Sink] UPSERT window result with outputVersion
   |
   v
[6 Progress] commit source offset / checkpoint
```

Record `O17` has `tenant=T1`, `category=BOOK`, `amount=1,500 cents`, read at partition 3 offset 71. After computing, the worker sends an UPSERT for window result v8 to the database. The DB commits, yet the connection drops before returning ACK. The consumer sees only `UNKNOWN_COMMIT` and has not checkpointed offset 71.

**Wrong recovery:**

```text
restart from offset 71
  -> recompute O17
  -> UPDATE total=total+1500 without operation key
  -> amount added a second time
```

**Correct recovery with an idempotent sink design:**

```text
restart from offset 71
  -> preserve eventId/version + catalogSnapshotId
  -> rebuild O17 contribution or restore from checkpoint
  -> query receipt for resultKey/outputVersion
  -> retry with same stable key if uncertain
  -> database keeps one valid result version
  -> advance offset only after sink commit / error branch confirms
```

**Mandatory precondition:** if "rebuilding contribution" adds deltas into state, deduplicate event identity **before applying deltas**, or execute inbox marker + aggregate inside one transaction. Upserting the final summary table alone does not prevent state itself from double-counting when computing v8.

## 5. Designing Invariants for Progress and Results

A recoverable system needs verifiable invariants:

| Invariant | Concrete Statement | Failure Prevented |
|---|---|---|
| **Never skip inputs** | Never advance source past work with pending mandatory effects | Data loss |
| **Never apply same effect twice** | Identical operation key/payload yields at most one active effect | Duplicate sink effects |
| **Never overwrite with older versions** | Stale owner/revision/output version never replaces newer | Stale overwrite |
| **Never expose partial results** | Readers see only snapshots/chunks/results committed per contract | Incomplete reports |
| **Never treat timeouts as rollbacks** | Unknown outcomes must query/reconcile or retry idempotently | Duplicated side effects |
| **Error branches resolve durably** | Invalid records get durable reject decisions and evidence per contract | Lost error traces and broken checkpoints |
| **Same run, same snapshots** | Retries reuse identical source snapshot, transform version, and reference version for reproducibility | Unintended output drift |
| **Single write-boundary ownership** | Epochs/fencing or transactions block stale workers from writing | Split-brain |
| **Recoverable from durable state** | Stages/cursors/commit receipts suffice to resume after crash | Permanently stuck pending work |

### Distinguish Data from Processing Proof

A progress record `stage=TRANSFORMED` lacking **both an artifact** and any way to reconstruct from a snapshot is insufficient to skip transform on restart. Similarly, an `HTTP 202 Accepted` receipt does not prove the target committed data; rely on the API's **true semantics**.

### Every State Needs a Continuation Rule

Before adding `PENDING`, `RUNNING`, or `UNKNOWN` to a design, ask: "If the process dies right now, which **durable evidence** will the new worker use to proceed?" If the answer is "an in-memory variable in the old worker", the state design is incomplete.

## 6. Failure Points to Inspect One by One

| Failure Boundary | What May Be Durable | Safe Recovery |
|---|---|---|
| Before reading source | Nothing | Read from checkpointed position |
| Read, not yet validated | Uncertain | Replay input; do not ack early |
| Validated, reject unpersisted | No quarantine receipt | Persist reject durably before closing branch |
| After in-RAM normalization | Nothing | Re-normalize from snapshot/event ID |
| Staging artifact half-written | Bytes exist without manifest/checksum | Never read partial as complete; rewrite/cleanup |
| Enrich committed artifact v3 | Artifact reusable | Verify snapshot/schema/version then continue |
| Window state incremented, uncheckpointed | Depends on state backend | Restore consistent state then replay idempotently |
| Sink dispatched then timed out | May have committed | `UNKNOWN_COMMIT`; query receipt or retry with stable key |
| Sink committed, progress uncommitted | Output durable | Replay adds no duplicate; then advance progress |
| One sink succeeded, second failed | Partial multi-sink effect | Outbox/inbox, continue workflow or compensate |
| Progress write timed out | Unclear if checkpoint updated | Read durable progress, CAS/reconcile before continuing |
| Checkpoint durable, worker died | Protocol boundary reached | Restore state/offsets and continue past checkpoint |

Do not test only "exceptions at start and end" while ignoring **windows right before/after commits**. Those are where caller and backend views diverge.

## 7. Two Fundamental Strategies: Atomic Rollback or Idempotent Forward Recovery

### Strategy A: One Transaction Spanning the Consistency Boundary

When **all mandatory effects live inside one transactional database**, write business outputs, inbox/dedup markers, and checkpoints/cursors in **a single transaction**:

```text
BEGIN
  validate preconditions/source snapshot
  insert inbox/operation marker
  apply side effects in DB
  write output records
  update progress with expectedOffset/epoch (CAS)
COMMIT
```

If the transaction rolls back, markers, outputs, and progress **never become visible**. If it commits, all persist atomically per backend contract. Enforce unique keys, isolation, error handling, and row-count checks; transactions do not fix bad math, join fan-outs, or wrong tenants.

PostgreSQL example:

```sql
CREATE TABLE batch_progress (
    run_id TEXT PRIMARY KEY,
    source_snapshot TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    next_offset BIGINT NOT NULL,
    owner_epoch BIGINT NOT NULL,
    CHECK (next_offset >= 0)
);

CREATE TABLE result_rows (
    run_id TEXT NOT NULL,
    result_key TEXT NOT NULL,
    output_version BIGINT NOT NULL,
    payload_hash TEXT NOT NULL,
    total_cents BIGINT NOT NULL,
    PRIMARY KEY (run_id, result_key)
);
```

Write outputs and advance the cursor in **the same transaction**, letting the cursor advance only if owner/offset match:

```sql
UPDATE batch_progress
SET next_offset = :to_offset
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND owner_epoch = :expected_epoch
  AND source_snapshot = :expected_snapshot
  AND transform_version = :expected_transform_version;
```

**Verify affected rows = 1 before COMMIT.** If 0, the task lost its progress/epoch authority: roll back or reconcile, never committing outputs computed by a stale owner.

### Strategy B: Multiple Systems Without Shared Rollback

When a pipeline writes to a DB and sends messages to a broker or external HTTP APIs, **no single shared transaction exists**. Persist **intent and durable progress** to drive forward completion while identifying already-applied effects via operation IDs:

```text
DB transaction:
  save business state
  save outbox(intent to publish message M)
  COMMIT

Outbox publisher:
  publish M with stable messageId
  receive ACK per broker contract
  mark delivered

Downstream:
  may receive M multiple times
  inbox marker + business effect in one transaction
```

**Never call this a distributed transaction across DB and broker.** The DB transaction guarantees state and outbox intent coexist; publisher and consumer provide at-least-once delivery with idempotent effects. Systems may **temporarily diverge**, converging via retries and reconciliation per contract.

### When Is Compensation Needed?

If effect A committed while effect B permanently fails, execute a **compensating action** (a new business operation offsetting A). E.g., inventory reserved yet payment failed: issue an idempotent, audited **release reservation** with its own ID. Compensation **is not a physical rollback** of transaction A; it can itself fail, retry, or be unable to fully undo physical actions (sent emails, shipped goods).

## 8. Stage Output Durability: Artifacts, Versions, and Receipts

To resume mid-pipeline, stages can write **intermediate artifacts**:

```text
workKey=run-2026-11-29/chunk-0007
sourceSnapshot=snapshot-S1
normalizeOutput=staging/S1/chunk-0007/normalized-v3
enrichOutput=staging/S1/chunk-0007/enriched-catalog-v12
manifest=COMMITTED, checksum=...
```

On restart, a worker can:

1. Read the manifest and verify **work key, transform version, schema, source snapshot, reference snapshot, checksum**.
2. If the artifact is valid and COMMITTED, reuse it instead of rerunning earlier stages.
3. If missing or STAGING, rerun the stage under the **stable key**, never treating partial files as success.
4. If the same work key holds differing content, raise **CONFLICT** or open a new version/run per policy; never overwrite silently to hide bugs.

**Cost:** persisting intermediates adds I/O, storage, and cleanup overhead. Skip durable staging between cheap pure `map/filter` functions easily recomputed from snapshots. Place **recovery boundaries** around large datasets, expensive computations, critical side effects, or non-reproducible provenance steps.

### A Written File Is Not Automatically Published

For multi-part batches, use **staging + manifest/commit markers**, having readers consume only parts listed in completed manifests. `flush()` or matching filenames do not prove durability across power loss; object stores and filesystems have distinct semantics. If a crash stops uploads at 7/10 parts, never publish the chunk as complete.

## 9. Persisting Work State with Durable Keys, Versions, and Ownership

A **work key** must stay stable across retries and pinpoint **one processing unit**:

```text
WorkKey:
  runId = job-2026-11-29
  sourceSnapshot = S1
  sourcePartition = P3
  fromOffset = 100
  toOffsetExclusive = 200
  transformVersion = v4
```

Changing chunk sizes or reloading an event in another run alters `WorkKey`. Therefore **work idempotency** differs from **event/business idempotency**. Money, invoices, and external actions still require `(tenant,operationType,eventId)` or cross-run stable business keys.

### Reference Orchestration Table

```sql
-- PostgreSQL design sample, not portable DDL.
CREATE TABLE pipeline_work (
    work_id              TEXT PRIMARY KEY,
    source_snapshot      TEXT NOT NULL,
    transform_version    TEXT NOT NULL,
    state                TEXT NOT NULL,
    state_version        BIGINT NOT NULL DEFAULT 0,
    owner_epoch          BIGINT NOT NULL DEFAULT 0,
    owner_id             TEXT,
    lease_until          TIMESTAMPTZ,
    staging_uri          TEXT,
    staging_checksum     TEXT,
    sink_commit_ref      TEXT,
    retry_count          INTEGER NOT NULL DEFAULT 0,
    last_error_class     TEXT,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (state IN (
        'NEW', 'RUNNING', 'STAGED', 'SINK_UNKNOWN',
        'SINK_COMMITTED', 'DONE', 'QUARANTINED'
    )),
    CHECK (retry_count >= 0)
);
```

These columns do not replace business logic. Each state needs an **evidence rule**:

| State | Required Evidence | Action When New Worker Takes Over |
|---|---|---|
| `NEW` | Work key, input snapshot still readable | Claim and start |
| `RUNNING` | Lease/owner epoch | If lease expired, claim new epoch; ignore old RAM state |
| `STAGED` | **Committed** artifact + checksum/version | Validate, proceed to sink |
| `SINK_UNKNOWN` | Stable sink operation key and request metadata | Query sink receipt / retry idempotently |
| `SINK_COMMITTED` | Durable receipt/transaction marker | Finish remaining obligations, then close progress |
| `DONE` | Progress/manifest committed | Do not re-apply effects |
| `QUARANTINED` | Durable reject decision/reason per policy | Do not retry permanent failures |

Never trust `state='SINK_COMMITTED'` written by a worker unless the **sink receipt** is stored or verified. When state lives in DB X and the sink is DB Y, two consecutive writes are non-atomic; post-crash, **recover from truth in sink Y**, not just a flag in X.

### CAS for State Transitions

Example guarded transition `RUNNING → STAGED`:

```sql
UPDATE pipeline_work
SET state = 'STAGED',
    state_version = state_version + 1,
    staging_uri = :committed_uri,
    staging_checksum = :checksum,
    updated_at = now()
WHERE work_id = :work_id
  AND state = 'RUNNING'
  AND state_version = :expected_state_version
  AND owner_epoch = :expected_owner_epoch;
```

Check **affected rows = 1**. If 0, ownership expired, state moved, or another worker resolved the item; never force an unguarded `UPDATE`. **Correct order:** durably publish the staging artifact per protocol first, then mark `STAGED`; marking first and crashing leaves a marker pointing to a missing artifact.

### Leases and Fencing Are Not Identical

A lease can expire during a long GC pause on worker A; the coordinator grants a new epoch to B. Worker A wakes up and continues dispatching outputs. Checking `lease_until` inside A **cannot stop** requests already in flight to the sink. For strict stale-write protection, sinks/state stores must validate **ownerEpoch/fencing tokens** on commit or enforce sufficiently strong output versioning/idempotency.

## 10. Java 17: Simulating Recovery After Commit Without Checkpoint

This example **fits in a single file `PartialPipelineRecoveryDemo.java` and runs on Java 17**. It models three logical stores:

- `StageStore` holds intermediate computation outputs keyed by `WorkKey`.
- `ResultSink` keeps one output effect per `WorkKey`, returning the old receipt on identical replay.
- `ProgressStore` records completed work progress.

They use in-memory `HashMap`s to keep tests simple; **they are not real durable stores**. Restarts are simulated by creating a **new worker referencing the same store objects**. Production must back these with durable databases/object stores/checkpoint backends enforcing atomic/conditional writes.

### 10.1. Immutable Data Model and Stage Persistence

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class PartialPipelineRecoveryDemo {
    record WorkKey(String runId, String chunkId) {}
    record Payment(String eventId, long amountCents) {}

    record Batch(
        WorkKey key,
        String sourceSnapshot,
        String transformVersion,
        List<Payment> payments
    ) {
        Batch {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(sourceSnapshot, "snapshot");
            Objects.requireNonNull(transformVersion, "transform");
            payments = List.copyOf(payments);
        }
    }

    record Prepared(
        WorkKey key,
        String sourceSnapshot,
        String transformVersion,
        List<Payment> canonicalEvents,
        long count,
        long totalCents
    ) {
        Prepared {
            canonicalEvents = List.copyOf(canonicalEvents);
        }
    }

    record Receipt(WorkKey key, String commitReference) {}

    static Prepared prepare(Batch batch) {
        List<Payment> canonical = new ArrayList<>(batch.payments());
        // Validate before sorting so null eventId won't crash comparator.
        for (Payment p : canonical) {
            if (p == null || p.eventId() == null
                    || p.eventId().isBlank() || p.amountCents() <= 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
        canonical.sort(Comparator.comparing(Payment::eventId));

        Set<String> eventIds = new HashSet<>();
        long count = 0L;
        long total = 0L;
        for (Payment p : canonical) {
            if (!eventIds.add(p.eventId())) {
                throw new IllegalStateException(
                    "Duplicate business event within this batch"
                );
            }
            count = Math.addExact(count, 1L);
            total = Math.addExact(total, p.amountCents());
        }
        return new Prepared(
            batch.key(), batch.sourceSnapshot(),
            batch.transformVersion(), canonical, count, total
        );
    }

    static final class StageStore {
        private final Map<WorkKey, Prepared> staged = new HashMap<>();

        synchronized Prepared stage(Prepared value) {
            Prepared old = staged.putIfAbsent(value.key(), value);
            if (old != null && !old.equals(value)) {
                throw new IllegalStateException(
                    "STAGING_CONFLICT: same key, different content"
                );
            }
            return old == null ? value : old;
        }

        synchronized int size() {
            return staged.size();
        }
    }

    static final class ResultSink {
        private final Map<WorkKey, Prepared> committed = new HashMap<>();
        private final Map<WorkKey, Receipt> receipts = new HashMap<>();

        synchronized Receipt commit(Prepared value) {
            Prepared old = committed.get(value.key());
            if (old != null) {
                if (!old.equals(value)) {
                    throw new IllegalStateException(
                        "SINK_CONFLICT: key was committed differently"
                    );
                }
                return receipts.get(value.key()); // Replay -> stable receipt
            }
            Receipt receipt = new Receipt(
                value.key(),
                "commit/" + value.key().runId()
                    + "/" + value.key().chunkId()
            );
            committed.put(value.key(), value);
            receipts.put(value.key(), receipt);
            return receipt;
        }

        synchronized Prepared result(WorkKey key) {
            return committed.get(key);
        }

        synchronized int committedCount() {
            return committed.size();
        }
    }

    static final class ProgressStore {
        private final Map<WorkKey, Receipt> acknowledged =
            new HashMap<>();

        synchronized void markDone(WorkKey key, Receipt receipt) {
            if (!key.equals(receipt.key())) {
                throw new IllegalArgumentException("Receipt key mismatch");
            }
            Receipt old = acknowledged.putIfAbsent(key, receipt);
            if (old != null && !old.equals(receipt)) {
                throw new IllegalStateException(
                    "PROGRESS_CONFLICT"
                );
            }
        }

        synchronized boolean isDone(WorkKey key) {
            return acknowledged.containsKey(key);
        }

        synchronized int doneCount() {
            return acknowledged.size();
        }
    }

    enum Fault { NONE, AFTER_STAGE, AFTER_SINK_COMMIT }

    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(String stage) {
            super("Simulated crash " + stage);
        }
    }

    static final class Worker {
        private final StageStore stages;
        private final ResultSink sink;
        private final ProgressStore progress;

        Worker(StageStore stages, ResultSink sink,
               ProgressStore progress) {
            this.stages = stages;
            this.sink = sink;
            this.progress = progress;
        }

        void execute(Batch batch, Fault fault) {
            // Example assumes one owner per WorkKey per run.
            // Progress status alone is not an output receipt.
            // Check canonical content EVEN when work is DONE:
            // same key with differing payload/version is conflict, not skipped.
            Prepared value = stages.stage(prepare(batch));
            if (progress.isDone(batch.key())) {
                return;
            }

            if (fault == Fault.AFTER_STAGE) {
                throw new SimulatedCrash("AFTER_STAGE");
            }

            Receipt receipt = sink.commit(value);
            if (fault == Fault.AFTER_SINK_COMMIT) {
                // Simulate server commit where caller loses ACK.
                throw new SimulatedCrash("AFTER_SINK_COMMIT");
            }

            progress.markDone(batch.key(), receipt);
        }
    }

    public static void main(String[] args) {
        WorkKey key = new WorkKey("run-91", "chunk-07");
        Batch batch = new Batch(
            key, "source-S1", "transform-v4",
            List.of(new Payment("e1", 1000L),
                    new Payment("e2", 2000L))
        );

        StageStore stages = new StageStore();
        ResultSink sink = new ResultSink();
        ProgressStore progress = new ProgressStore();

        Worker first = new Worker(stages, sink, progress);
        try {
            first.execute(batch, Fault.AFTER_SINK_COMMIT);
            throw new AssertionError("Expected injected crash");
        } catch (SimulatedCrash expected) {
            // Sink committed yet progress still lacks marker.
        }
        if (sink.committedCount() != 1 || progress.doneCount() != 0) {
            throw new AssertionError("Bad failure injection");
        }

        // New worker reuses persisted logical stores.
        Worker recovered = new Worker(stages, sink, progress);
        recovered.execute(batch, Fault.NONE);
        recovered.execute(batch, Fault.NONE); // Replay even after DONE.

        Prepared result = sink.result(key);
        if (!progress.isDone(key)
                || stages.size() != 1
                || sink.committedCount() != 1
                || progress.doneCount() != 1
                || result.count() != 2L
                || result.totalCents() != 3000L) {
            throw new AssertionError("Recovery duplicated or lost data");
        }

        // Same WorkKey with altered content is conflict, even after DONE.
        Batch conflicting = new Batch(
            key, "source-S1", "transform-v4",
            List.of(new Payment("e1", 1000L),
                    new Payment("e2", 2500L))
        );
        try {
            recovered.execute(conflicting, Fault.NONE);
            throw new AssertionError("Expected STAGING_CONFLICT");
        } catch (IllegalStateException expected) {
            // Do not replace finalized work output.
        }
        System.out.println("Recovered exactly one committed chunk.");
    }
}
```

### 10.2. Explaining Outcomes and Limitations

During the first run:

```text
StageStore:    chunk-07 -> Prepared(2 events, 3000 cents)
ResultSink:    chunk-07 -> COMMITTED
ProgressStore: not yet DONE (crashed after sink)
```

The new worker reads the same batch and builds an identical `Prepared`. `StageStore.stage` matches identical content; `ResultSink.commit` returns **the old receipt** without incrementing committed chunk counts. Then `ProgressStore.markDone` runs; a second replay sees DONE and produces no side effect.

What the example **proves algorithmically**: given stores that preserve state across calls and matching work keys/payloads, **repeating the same work emits no extra output**. What it **does not prove**:

1. Durability across process crashes, power loss, or network partitions: all three stores reside in RAM.
2. Cross-system atomicity: `sink.commit` and `progress.markDone` remain two separate steps. Correctness relies on replay/idempotency.
3. Exactly-once for **business events across multiple chunks/runs**: sink keys by `WorkKey`, so placing the same event in two different chunks could count it twice. Production needs event-level idempotency when business rules require it.
4. Network receipt delivery: single-JVM `synchronized` does not resolve real HTTP timeouts or stale writers after rebalances.
5. Irreversible side effects like sending emails or debiting cards: `ResultSink` stores snapshots rather than performing non-rollbackable external calls.
6. Changing inputs: `Batch` records snapshot ID and transform version without reference versions, CDC revisions, or event-time windows; expand keys/provenance for real problems.
7. Validation semantics: the demo rejects duplicate `eventId` within a batch; if duplicate inputs are meant to be deduped, classify instead of failing.
8. Concurrent owner protection on progress: `markDone` verifies receipt matches yet ignores owner epochs; production needs fencing/CAS or scheduler single-owner guarantees.

**Key takeaway:** never place `progress.markDone` before `sink.commit`, because crashing in between skips the record. If the sink runs non-idempotent additions, store dedup markers/business operation keys in the same transaction; keying solely by `chunk-07` is insufficient for every side effect.

## 11. Managing the Same Work Across Multiple Workers

In a cluster, a work item can retry, rebalance, or get reassigned upon lease expiry. Never rely on an in-memory `currentOwner="A"` variable.

```text
T=0:   worker A claims work W, epoch=7
T=20:  A pauses long, lease expires
T=30:  coordinator grants W to B, epoch=8
T=35:  B finishes and writes output v4
T=40:  A wakes up, tries to write output v3
```

Without **fencing at the write boundary**, A overwrites B despite losing authority. Contracts should enforce:

- **Unique work ID** and durable status.
- **Monotonic owner epoch/generation** incremented on reclaim.
- **Leases** or heartbeats detecting stalled owners.
- **CAS/conditional state transitions** guarding epoch validity.
- **Sink fencing/version guards** rejecting late mutations from expired leases.
- **Artifact commit keys/checksums** preventing two staging attempts from looking like independent results.
- **Checkpoints/offsets** aligned with ownership and output receipts.

### Reassigning Work Differs from Retrying the Same Request

Retrying **the same operation** keeps a stable idempotency key. Reclaiming work may bump `attemptId`/`ownerEpoch`, while **business work ID stays unchanged**. Changing the business operation ID on worker reassignment tricks idempotent sinks into doubling effects.

### An Internal Transaction Does Not Prove Remote State

The coordinator may CAS `ownerEpoch=8` in its coordination DB while A's request is already flying to an external service **unaware of epochs**. Unless that service enforces conditional versions/fencing or idempotency, an internal DB CAS alone cannot stop A's in-flight side effect. Design around target limits: provider idempotency, status queries, serial owner gateways, or documented compensation/reconciliation.

## 12. Inter-Stage Communication Contracts

Each stage should receive an **immutable envelope** carrying provenance rather than a mutable `Map<String,Object>` with unclear mutators:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

record StageEnvelope<T>(
    String workId,
    String eventId,
    String sourceSnapshot,
    String transformVersion,
    String referenceVersion,
    long ownerEpoch,
    Instant eventTime,
    T payload,
    Map<String, String> attributes
) {
    StageEnvelope {
        Objects.requireNonNull(workId, "workId");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(sourceSnapshot, "snapshot");
        Objects.requireNonNull(transformVersion, "transform");
        Objects.requireNonNull(eventTime, "eventTime");
        Objects.requireNonNull(payload, "payload");
        attributes = Map.copyOf(attributes);
    }
}
```

**Immutability note:** `Map.copyOf` makes the map structure unmodifiable without deep-copying mutable entries; `T` itself can also be mutable. With Java records and generics, ensure payloads are normalized into immutable types or defensively copied before crossing queues, threads, or networks.

A stage protocol can return:

```text
StageReceipt {
  workId
  stageName
  operationId
  sourceSnapshot
  transformVersion
  referenceVersion
  outputKey
  outputVersion
  commitReference
  checksum
  status = COMMITTED | REJECTED | UNKNOWN
}
```

Never mark `COMMITTED` merely because a handler returned an in-RAM completed `CompletableFuture`. Receipts must be backed by the real target: manifests for pure staging, transaction markers for DBs, producer ACKs per broker delivery contract, and knowing whether HTTP `202 Accepted` means queued or actually executed.

## 13. Multiple Write Targets: Track Each Effect Instead of One Completed Flag

Suppose an order requires:

1. Writing the order row to PostgreSQL.
2. Reserving inventory via another service.
3. Publishing `OrderConfirmed` to a broker.
4. Enriching/generating revenue-window reports in a warehouse.

Not all targets participate in one shared transaction. A single `order.done=true` flag hides whether the warehouse missed it or inventory sits unknown. Maintain an **effect ledger** per obligation:

| Effect key | Target System | State | Evidence | Next Action |
|---|---|---|---|---|
| `O7/DB-ORDER/v3` | PostgreSQL | COMMITTED | DB transaction 921 | Do not write again |
| `O7/RESERVE/v3` | Inventory API | UNKNOWN | request key reserve-O7-v3 | Query status or idempotent retry |
| `O7/PUBLISH/v3` | Broker | PENDING | outbox message m883 | Publisher retry |
| `O7/WAREHOUSE/v3` | Warehouse | NOT_STARTED | snapshot key W7 | Wait for dependency per contract |

Orchestration rule:

```text
for effect in requiredEffects:
  if COMMITTED:
      verify receipt/version; skip applying again
  if NOT_STARTED or RETRYABLE:
      dispatch with stable effect key
  if UNKNOWN:
      query remote status / retry idempotent
  if PERMANENT_FAILURE:
      reject, compensate, or manual reconciliation

workflow DONE only when every required effect
has the documented safe terminal state
```

**Independent effects can run concurrently** when ordering and invariants allow; dependent effects need barriers. Do not emit `OrderConfirmed` before inventory reservation succeeds if business rules forbid it. Conversely, an optional analytics projection need not block order confirmation and can run with **eventual consistency**, provided latency SLAs are disclosed.

### Each Effect Key Must Be Sufficiently Identifying

One event can trigger multiple valid side effects. Sharing key `O7` across both `RESERVE` and `NOTIFY` causes dedup to wrongly drop the second stage. Key by `(namespace,entityId,operationType,entityRevision)` or a contract-assigned ID.

When retrying the same effect, **never change the key just because the attempt changed**. If payload differs under the same key, raise a conflict or create a valid new operation revision rather than blindly overwriting receipts.

## 14. Outbox and Inbox to Bridge Non-Shared Transactions

When a database writes state and must emit a broker message, **transactional outbox** stores the publish intent **in the same transaction as the business data**:

```text
BEGIN DATABASE TRANSACTION
  insert/update business state
  insert outbox(messageId, payload, aggregateVersion)
COMMIT

Publisher:
  load undelivered outbox records
  publish messageId to broker
  broker ACK
  mark outbox delivered in database
```

If a crash hits **after broker ACK yet before marking delivered**, the publisher resends the same message. That is normal for **at-least-once publication**. Consumers pair **inbox/dedup markers** with business effects **in one transaction**:

```text
BEGIN CONSUMER DATABASE TRANSACTION
  insert inbox(consumerId,messageId) unique
  if marker inserted:
      apply projection / aggregate delta
  else:
      verify canonical payload; no-op replay
COMMIT
ACK broker / commit offset after DB commit
```

This does not merge the DB and broker into a single transaction. It achieves proper semantics within **downstream DB scope** when replay, marker retention, payload conflict checks, and source progress hold.

### Suggested DDL

```sql
CREATE TABLE outbox_messages (
    message_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    payload_json JSONB NOT NULL,
    delivered_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    canonical_hash TEXT NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
```

**One consumer receiving the same message twice** must apply the delta only once. Yet **two distinct consumers** may both need to process that message; hence `consumer_name` namespaces the inbox key. If the same `message_id` arrives with a differing payload, detect the conflict and investigate upstream rather than ignoring it as a valid replay.

### Deadlines and UNKNOWN State Management

A publisher hitting a timeout does not know whether the broker persisted M. It **must not mint a new message ID** on retry. Use broker transactions/producer idempotence within their supported bounds if available; otherwise accept possible duplicates and keep consumers idempotent. Outbox does not prove the recipient finished business processing; `delivered_at` only reflects broker receipt per contract.

## 15. Saga: Compensating When Committed Stages Cannot Roll Back

For long multi-system workflows, use a **Saga** tracking step statuses and compensations:

```text
S1 Reserve inventory (RESERVED)
  |
  v
S2 Authorize payment (AUTHORIZED)
  |
  v
S3 Confirm order (FAILED_PERMANENT)
  |
  v
C2 Void/reverse authorization (COMPENSATE_PAYMENT)
  |
  v
C1 Release inventory (COMPENSATE_RESERVATION)
  |
  v
COMPENSATED (all compensations recorded and reconciled)
```

### Never Call Compensation a Rollback

- Committed reservations may have been observed by external systems; releasing later is **a new operation**.
- Payment voids/refunds can incur fees, time out, or hit deadlines.
- Sent emails or shipped goods **cannot be "unsent"** by a transaction.
- Compensations themselves can replay; require **stable compensation operation IDs**, markers/receipts, and `UNKNOWN_COMPENSATION` handling.
- A compensation step can fail transiently or permanently; workflows need a **compensation ledger** and alerts/manual recovery rather than `catch { compensate(); }`.

### When Is a Workflow Finished?

A workflow can end in distinct terminal outcomes:

| Outcome | Meaning |
|---|---|
| `SUCCEEDED` | Mandatory effects completed per contract |
| `REJECTED` | Invalid input and reject/quarantine branch durably stored |
| `COMPENSATED` | Committed effects compensated per policy; audit retained |
| `PARTIALLY_COMPENSATED` | Some compensation obligations remain unfinished; **not** considered success |
| `NEEDS_MANUAL_REVIEW` | Cannot automatically verify or reverse effects |

Never pretend `COMPENSATED` means "nothing ever happened"; reports/audits often keep both original events and compensating actions. In financial aggregations, compensation is usually a **new delta event** linked to the original operation rather than silently deleting historical logs.

## 16. Parallel Batch: Confirmed Contiguous Frontier

In batch or chunked incremental processing, tasks can **finish out of order**:

```text
Chunk [0,100)    COMMITTED
Chunk [100,200)  RUNNING
Chunk [200,300)  COMMITTED
Chunk [300,400)  COMMITTED

Disjointly confirmed: 0-100, 200-300, 300-400.
Contiguous confirmed frontier = 100, NOT 400.
```

Saving only `maxCompletedOffset=400` causes crash recovery from 400 to **skip `[100,200)`**. Two options:

1. Durably store the **set/ranges completed**, replaying missing chunks by exact range; or
2. Advance the **contiguous frontier** only when all chunks from the old boundary to the new point committed, while retaining ahead-of-frontier completions so once gaps fill, the frontier jumps cleanly.

### Java 17: Computing the Frontier from Committed Chunks

```java
import java.util.HashMap;
import java.util.Map;

record Chunk(long from, long to) {
    Chunk {
        if (from < 0 || to <= from) {
            throw new IllegalArgumentException("Invalid chunk range");
        }
    }
}

final class ConfirmedFrontier {
    private long nextOffset;
    private final Map<Long, Long> confirmedRanges = new HashMap<>();

    ConfirmedFrontier(long startOffset) {
        if (startOffset < 0) {
            throw new IllegalArgumentException("Negative start");
        }
        nextOffset = startOffset;
    }

    synchronized long confirm(Chunk chunk) {
        if (chunk.to() <= nextOffset) {
            // Range already covered by frontier; retry does not rewind.
            return nextOffset;
        }
        if (chunk.from() < nextOffset) {
            throw new IllegalArgumentException("Overlapping range");
        }
        Long old = confirmedRanges.putIfAbsent(
            chunk.from(), chunk.to()
        );
        if (old != null && old.longValue() != chunk.to()) {
            throw new IllegalStateException("Conflicting range boundary");
        }
        // Advance strictly from current frontier, never disjoint max.
        while (true) {
            Long end = confirmedRanges.remove(nextOffset);
            if (end == null) {
                break;
            }
            nextOffset = end;
        }
        return nextOffset;
    }

    synchronized long frontier() {
        return nextOffset;
    }
}
```

Test:

```java
ConfirmedFrontier f = new ConfirmedFrontier(0L);
if (f.confirm(new Chunk(200, 300)) != 0L
        || f.confirm(new Chunk(300, 400)) != 0L
        || f.confirm(new Chunk(0, 100)) != 100L
        || f.confirm(new Chunk(100, 200)) != 400L
        || f.confirm(new Chunk(200, 300)) != 400L) {
    throw new AssertionError("Skipped an unconfirmed chunk");
}
```

**Demo limitations:** `HashMap` lives only in RAM, handles only known non-overlapping ranges, and verifies no sink receipts. Production must durably persist **confirmed ranges and frontier**, use transactions/CAS across concurrent workers, validate input snapshots and chunk definitions, and **call `confirm` only after outputs plus mandatory error branches commit**. If chunk sizes change, overlap, or rows fall outside ranges, enforce stricter snapshot/range ownership protocols.

### Versioning Outputs per Chunk

A sink storing partial aggregates can key stably by `(runId,chunkId,groupKey)`. Retrying the same chunk must **replace/no-op** by version/content rather than appending and merging like two independent chunks. When grouping by `customerId`, many chunks contribute to one customer; the final merge must include **each chunk once**, handling overflow, distinct counts, and snapshot alignment.

## 17. Streaming: Keyed State, Watermarks, Timers, and Checkpoints

In streaming, "incomplete" is not just I/O requests; operators hold **state spanning many events**:

| State | Example | Why Not Immediately Final? |
|---|---|---|
| **Dedup set** | Saw `eventId=e1` | Must block replays within retention horizon |
| **Window accumulator** | Sum for `[10:00,10:05)` | Must wait for watermark/allowed lateness |
| **Pending join** | Payment arrived, Order hasn't | May match a late-arriving partner event |
| **Session state** | Two separate activity sessions | Late event may bridge/merge sessions |
| **CDC revision state** | Saw entity revision 5 | Must block stale overwrites and handle gaps/DELETEs |
| **Output changelog version** | INITIAL v1, UPDATE v2 | Retry/replay must never sum both totals |

### Restores Must Recover a Consistent State Set

If a checkpoint holds `source offset` yet lacks matching accumulators or dedup markers, replay/skip loses or duplicates data. A usable checkpoint coordinates:

- Per-partition source offsets/positions.
- Keyed/window state, seen IDs, entity revisions/tombstones.
- Event-time watermarks/timers and pending joins/sessions.
- Changelog emission sequences/output versions.
- Sink transaction/idempotency context per protocol.

Depending on the engine, checkpoints snapshot operators cooperatively; never assume every framework automatically covers external HTTP/DB sinks. Verify the **true exactly-once scope** across participating source–state–sink components.

### Window Emitted INITIAL Yet Not FINAL

```text
window [10:00,10:05), lateness=2 min
watermark=10:05 -> INITIAL total=5000
eventTime=10:03 arrives late, within limit -> UPDATE total=8000
watermark=10:07 -> FINAL total=8000
```

These are **three versions of the same window result**, not three revenue amounts to sum. If a crash hits after UPDATE v2 before checkpoint, the engine may re-emit v2; sinks must UPSERT by `(groupKey,windowStart,windowEnd,outputVersion)` or use consistent changelogs/retractions rather than appending totals and `SUM`ing them.

If an event arrives after window closure, route to **TOO_LATE/reconciliation/backfill** per contract. **Never** spin up a fresh empty accumulator under the same key and emit a second split window total.

### Stream–Stream Joins and Long-Lived Pending State

If Order 10:02 arrives after Payment 10:03 in **processing time**, do not drop the match simply because Order arrived later. Operators must buffer pending state on both sides until watermarks and interval-join bounds permit concluding. In outer joins, an early unmatched emission may require retraction/updating when its partner arrives. **State cleanup deadlines must follow event-time policies**, not arbitrary wall-clock timers.

### Revision Order Is Not Watermark

CDC full after-image revision 7 followed later by revision 6: never overwrite backward. For deltas/patches, buffer missing revisions or restore snapshots; event-time watermarks do not prove revision sequences are gap-free. Likewise, re-sending the same `eventId` is not two valid updates. **Dedup, version guards, and lateness** are three distinct rules.

## 18. Partial Aggregates and Group Changes: Consistent Compensation

For append-only data, a new event contributes to `COUNT`/`SUM` once. Yet when sources emit `UPSERT` or `DELETE`, outputs may need to **retract the old contribution** and add the new one. This is an easily overlooked source of partial state when grouping/aggregation spans stages.

Example: order O9 moves from BOOK to MEDIA:

```text
Before:
  O9 revision=4, category=BOOK, amount=1000 cents
  sum[BOOK] includes +1000 from O9

After:
  O9 revision=5, category=MEDIA, amount=1500 cents

Correct transition:
  sum[BOOK]  -= 1000
  sum[MEDIA] += 1500
  entityState[O9] = revision 5 + new after-image
```

If a worker **subtracts BOOK then crashes before adding MEDIA**, the report undercounts by 1,500 cents. If it **adds MEDIA then crashes before subtracting BOOK**, the report temporarily double-counts. If `entityState` already shows `revision=5` while only one side updated, replay may **skip v5**, locking in the partial state forever.

### Two Safer Models

**Model A — single transaction / atomic keyed state boundary:**

```text
BEGIN TRANSACTION / atomic keyed state transition
  verify entity revision=4
  subtract old contribution
  add new contribution
  set entity revision=5
  write output changelog/outbox intent
COMMIT
```

**Model B — effect changelog with idempotent consumers:** emit identified effects:

```text
Effect (O9,revision=5,REMOVE_OLD) -> BOOK -1000
Effect (O9,revision=5,ADD_NEW)    -> MEDIA +1500
```

Each effect persists and applies idempotently by key, and the workflow closes the revision only once **both** have receipts; consumers/reports must understand `TRANSITIONING` states if intermediate views are visible. If readers must **never** see BOOK and MEDIA out of sync, use an atomic visibility boundary/snapshot publication; compensating ledgers alone do not provide cross-location atomic snapshots.

### Pre-Aggregation Before Join Can Hide Broken State

Finishing local pre-aggregation does not mean reference joining succeeded. If a group key joins to two dimension rows due to duplicate references, output multiplies despite valid checkpoints. Recovery preserves **computed state as-is**, never fixing algorithmic bugs or broken data contracts. Recovery tests must reconcile **cardinality, source identity, and snapshot versions**, not just `status=DONE`.

## 19. Error Classification: Retry, Reject, Reconcile, or Compensate

Sound error policies start from **semantics**, not Java exception names:

| Error Group | Example | Typically Appropriate Action |
|---|---|---|
| **Permanently invalid input** | Broken schema, missing tenant, out-of-range amount | Quarantine with receipt; no infinite retries |
| **Data conflict** | Same `eventId` differing payload, duplicate dimension key breaking contract | Emit conflict, investigate, or fail chunk |
| **Transient error before side effect** | Unopened connection, DB overload clearly rejecting request | Bounded retry/backoff, hold source position |
| **Uncertain commit outcome** | Connection drops mid-COMMIT or HTTP timeout | `UNKNOWN` → query marker/idempotent retry |
| **Temporarily missing dependency** | Reference delayed, pending stream join within window | Hold pending state with TTL/quotas, watermark/timeout |
| **Expired dependency wait** | Past match deadline or SLA | Side output, unmatched/correction per contract |
| **Resource exhaustion** | Full queue, disk full, state bytes over quota | Backpressure/spill/fail safely, never ACK and drop |
| **Ownership conflict** | Stale epoch, CAS failure | Halt old worker, reload state, never force writes |
| **State corruption** | Checksum mismatch, corrupt checkpoint | Halt, restore valid snapshot/rebuild from source, audit |
| **Business compensation** | Inventory reserved, payment ultimately failed | Saga compensation with its own ID/receipt |

### Never Retry Every `Exception` Identically

Example:

```java
try {
    sink.commit(result);
} catch (Exception error) {
    // WRONG without classification:
    // 1. Post-commit timeout duplicates on blind retry.
    // 2. Schema conflict is permanent; retrying forever wastes load.
    // 3. InterruptedException must handle shutdown/replay rights.
    retryWithNewOperationId(result); // DO NOT DO THIS!
}
```

This is **broken-design sample code**, not something to copy. Generating a new operation ID to retry the same effect makes idempotent sinks treat it as a brand-new effect.

An error-handling API should return semantic outcomes, such as:

```text
SUCCESS_COMMITTED(receipt)
RETRYABLE_NO_EFFECT(reason)
UNKNOWN_COMMIT(operationKey,remoteRequestRef)
PERMANENT_REJECT(reason)
CONFLICT(existingVersion,attemptedVersion)
COMPENSATION_REQUIRED(effectLedger)
```

If a backend cannot distinguish `RETRYABLE_NO_EFFECT` from `UNKNOWN_COMMIT`, **default conservatively** per backend contract rather than guessing.

### Dead-Letter Queues Are Not Data Erasure

When routing permanently invalid messages to a DLQ/quarantine, confirm **durable DLQ storage** before ACKing the source if policy mandates error retention. Persist:

- Source position, allowed event ID/tenant.
- Error type/validation code, transform/schema version.
- Original payload or encrypted/permissioned reference.
- Retry count and DLQ routing reason.
- Correlation ID for reconciliation.

Keep sensitive data out of public logs and never use individual event IDs as metric labels. DLQs do not mean "business finished" if repair/re-ingestion workflows exist; support **versioned, deduplicated reprocessing**.

## 20. Backpressure, Quotas, and Pending State

Incomplete states cannot live unboundedly in RAM:

| Resource | Bounds to Consider | Under Overload |
|---|---|---|
| `queuedWorkCount`, `queuedBytes` | Queued items/bytes | Pause source, reject admission safely |
| `inFlightSinkWrites` | Requests awaiting outcome | Cap concurrency and retries |
| `unknownCommitCount` | Effects with uncertain commit | Reconcile, throttle new sends, alert |
| `pendingJoinPerKey` | Records awaiting partner | Watermark/TTL/spill per contract |
| `windowStateBytes` | Open window state/bytes | Clean after close, checkpoint; never purge early |
| `outboxBacklogAge` | Unpublished/un-ACKed messages | Increase safe drain, prioritize backlog |
| `stagingDiskBytes` | Intermediate artifacts/chunk attempts | Cleanup post-manifest, quotas, spill |
| `retryAttempts` / `retryAge` | Retry storms | Budgets/backoff/jitter, escalate manual |
| `leasesInTransition` | Work with unclear owner | Coordinator/fencing; never let two owners write |

### A Semaphore Protects Only the Resource It Wraps

Wrapping `writeAsync()` in `Semaphore(8)` and releasing immediately upon future creation **does not cap 8 active remote writes**. Hold permits until completion per protocol. Yet if client futures time out while remote execution continues, releasing permits on timeout lets **actual remote in-flight calls exceed 8**. Hard caps require confirmed cancellation or tracking unknown remote calls with proper idempotency/leases.

### Sources Must Receive Throttling Signals

```text
Source (replayable) -> bounded work queue -> stages
          ^                                |
          |                                v
          +------ PAUSE / reduce demand <- sink full
```

When downstream fills, never record progress/ACKs for records lacking durable intake or resolution. In finite batch, bound **outstanding chunks** via bounded queues/completion services; in streaming, use runtime partition pause/demand/backpressure instead of spawning unbounded `CompletableFuture`s.

### Retention Must Cover Replay Horizons

Purging dedup markers, tombstones, or output receipts before producer/broker retries cease turns replays into fresh events. Retention must cover log retention, long outages, backfills, snapshot replays, and dispute SLAs. When pruning is necessary, implement **cutoff/snapshot-based archival** or separate proof stores—never claim infinite idempotency when markers expire in minutes.

## 21. Monitoring and Reconciling Partial State

A dashboard counting only `processedRows` hides broken work. Measure by stage, source, partition, owner, and sink (without putting high-cardinality eventIds/PII into metric labels):

| Metric | Interpretation |
|---|---|
| `work_new_count` / `work_running_count` | Unclaimed / active work items |
| `work_staged_count` | Artifacts ready yet sink uncommitted |
| `sink_unknown_count` / `unknown_oldest_age` | Effects with uncertain commit outcomes |
| `sink_committed_count` | Effects with durable receipts at grain |
| `progress_committed_count` | Safely finalized chunks/offsets |
| `replay_attempts` / `idempotency_hits` | Whether retries suppress duplicate effects |
| `payload_conflicts` / `state_version_conflicts` | Bad keys/payloads or CAS failures |
| `stale_owner_fenced_writes` | Old workers rejected at write boundaries |
| `outbox_pending_count` / `outbox_age_p95` | DB → broker convergence speed |
| `compensation_pending_count` | Sagas with incomplete compensation |
| `dlq_durable_count` / `reject_ack_lag` | Durably resolved error branches |
| `checkpoint_lag` / `restore_duration` | Recoverability |
| `unmatched_join_age` / `late_events` | Pending joins/windows and overdue data |
| `queue_bytes` / `backpressure_time` | Resource bottlenecks building backlog |
| `reconciliation_mismatches` | Discrepancy vs. recomputation over same snapshot |

### Checking Quantity Invariants

For **delivery attempts** partitioned cleanly at one cutoff:

\[
\text{attempts}=
\text{accepted}+\text{rejectedBeforeAdmission}
\]

This covers **admission**, not commits. For a snapshot of admitted work items, partition across `QUEUED/RUNNING/STAGED/SINK_UNKNOWN/SINK_COMMITTED/DONE` when each item **counts once in one state**, handling multi-sink workflows separately where effect states overlap.

**One DONE item can span multiple delivery attempts**, and one join can emit multiple outputs. Never force `inputRows = outputRows` across filters/groups/N:M joins. Reconcile by **business event identity, output grain, and version**, not raw message counts.

### Recomputation as Verification Truth

Given a finalized snapshot and deterministic normalize/filter/join/aggregate contract, build a **batch reference** and verify:

1. Accepted unique source events.
2. Durably persisted rejected records per policy.
3. Reference snapshot ID, transform version, window/cutoff.
4. Match counts, output counts, total cents, and overflow/conflicts.
5. Active result version, never summing INITIAL/UPDATE/FINAL as three transactions.
6. Items still `UNKNOWN`, unsent outboxes, or unfinished compensations.

Compare only at **identical logical points and snapshots**. Streaming allowed lateness and late policies can differ from full historical batch recomputations; explain any delta via policy/correction paths rather than guessing which side is broken without aligning cutoffs.

## 22. Test Matrix: Injecting Faults at Every Boundary

Fault tests must **separate computation, staging, sink commits, progress, and recovery**, using deterministic pauses via latches/injectors. Random `Thread.sleep` never proves failure windows are covered.

| Case | Condition / Fault Injection | Expected Outcome |
|---|---|---|
| Failure before validate | Crash right after read | Replay; no input lost |
| Permanent validation failure | Missing tenant or invalid amount | Durable quarantine before closing error branch |
| Crash after in-RAM normalize | Before staging/commit | Recompute from input; never treated as done |
| Half-written stage artifact | 7/10 parts uploaded, no manifest | Readers see no partial output |
| Stage artifact committed | Crash before enrichment | Restore/reuse exact version or recompute safely |
| Two attempts same work key | Identical content, differing attempt ID | One active staged artifact/effect |
| Same work key, differing payload | Inconsistent source snapshot/version | Conflict, no silent overwrite |
| Sink commit before ACK | Drop connection after remote commit | `UNKNOWN_COMMIT` → retry/query with same operation key; no double effect |
| Sink commit before checkpoint | Crash right after commit | Safe replay; progress advances |
| Checkpoint before sink | Intentionally flawed design + crash | Test catches data-loss risk; design rejected |
| Progress write timeout | DB may have raised offset | Readback/CAS; never skip or rewind |
| DB transaction fails between marker and effect | Inject exception before COMMIT | Both marker and effect roll back |
| Partial multi-sink | DB commits, broker fails | Outbox holds intent; whole workflow not DONE |
| Outbox crash after broker ACK | Not yet marked delivered | May resend M; consumer inbox avoids double-apply |
| Inbox crash after DB commit | Broker un-ACKed | Redelivery does not duplicate projection |
| Mid-way Saga failure | Inventory held, payment fails | Compensation enqueued and tracked to terminal |
| Compensation timeout | Remote release may have committed | Retry with same compensation ID, no double release |
| Parallel chunks out of order | Chunks 0,2,3 done; 1 slow | Frontier stops past chunk 0 |
| Parallel chunk gap filled | Chunk 1 commits later | Frontier jumps across confirmed 1,2,3 |
| Join pending loses worker | One side arrived, other hasn't | Restore pending state from checkpoint; no lost matches |
| Window INITIAL before crash | Late event triggers UPDATE post-restore | v2 replaces v1, never appends doubled totals |
| Late after cleanup | Event arrives past event-time deadline | Side output/reconcile, never starts fresh accumulator from 0 |
| CDC v7 before v6 | Stale version arrives late | Never overwrites entity backward; tombstones hold |
| Partially applied group move | Subtracted BOOK, missed adding MEDIA | Transaction/replay/compensation restores consistency |
| Full queue | Slow downstream, fast producer | Backpressure, never ACKs unsafe records |
| State/disk quota full | Growing pending joins/windows or staging | Fail safely, never deletes owed state |
| Old worker after rescale | Epoch 7 writes after epoch 8 | Stale write fenced |
| Data corruption | Staging checksum mismatch | Never reuse artifact; rebuild/quarantine |
| Replay past marker TTL | Retention too short | Detects idempotency hole; enforce longer retention |
| Full job restart | Old source offsets alongside committed sink outputs | Final reconciliation shows zero drops/duplicates |

### Concrete Test Based on Section 10's Java 17 Code

In `PartialPipelineRecoveryDemo.main`, add a crash **after staging**:

```java
WorkKey secondKey = new WorkKey("run-91", "chunk-08");
Batch secondBatch = new Batch(
    secondKey, "source-S1", "transform-v4",
    List.of(new Payment("e3", 500L))
);
try {
    recovered.execute(secondBatch, Fault.AFTER_STAGE);
    throw new AssertionError("Expected stage crash");
} catch (SimulatedCrash expected) {
    // Artifact staged yet sink not committed.
}

if (stages.size() != 2
        || sink.committedCount() != 1
        || progress.doneCount() != 1) {
    throw new AssertionError("Crash stage mutated later phases");
}

recovered.execute(secondBatch, Fault.NONE);
if (sink.committedCount() != 2
        || progress.doneCount() != 2
        || sink.result(secondKey).totalCents() != 500L) {
    throw new AssertionError("Retry did not finish staging");
}
```

With **same work key and differing payload**, tests must catch `STAGING_CONFLICT` or `SINK_CONFLICT` in check order. If code sees `DONE` and skips all matching-key requests without verifying canonical content/version, buggy callers mask conflicts. In real systems, conflict detection lives at the durable sink/marker layer rather than expecting callers to remember payloads.

### Fault Injection Must Observe Real Backends

The Java demo cannot test:

- Power loss losing un-fsynced disk writes.
- DB transaction commit where TCP drops before ACK.
- HTTP calls still executing remotely after client timeout.
- Old workers holding in-flight requests after lease expiry.
- Kafka/broker rebalances or producer fencing.
- Real post-restore checkpoint timers/watermarks.
- Multi-part object-storage manifest publication.

To certify production guarantees, run **integration tests against real backends**, inject network/process faults at boundaries, read back commit markers, and reconcile source-to-sink post-recovery. Never claim "end-to-end exactly-once" from an in-RAM simulation.

## 23. Investigation Procedure for Work Stuck in Partial State

When dashboards flag work overdue in `RUNNING`, `STAGED`, or `SINK_UNKNOWN`, investigate using **durable evidence** rather than directly editing status to make dashboards green:

1. **Identify the work:** pull `workId`, source snapshot/partition/offset, schema/transform/reference versions, and owner epoch.
2. **Verify ownership:** who owns it currently? Has the lease expired? Are stale workers/requests running that need fencing?
3. **Inspect artifacts:** staging URI, manifest, checksum, and whether it can reconstruct from source snapshots.
4. **Inspect sinks:** stable operation key, receipt/transaction marker, and actual backend commit state.
5. **Inspect dependencies:** outbox/inbox, pending joins, late-event/window timers, or unfinished compensations.
6. **Classify failure:** retryable with no effect, unknown commit, permanent conflict, bad data, or broken policy.
7. **Pick action:** retry with same key/version, resume from committed stage, compensate, rebuild from snapshot, or escalate for manual review.
8. **Final verification:** compare committed outputs, progress, and reconciliation numbers; mark `DONE` only once all mandatory obligations conclude safely.

### Never Manually Edit Progress Without Understanding Impact

Suppose an operator "fixes" stuck work by advancing offset from 100 to 200. If the sink never committed `[100,200)`, that loses results with no automatic recovery path. When emergency manual intervention is needed, create an **audited decision record**, preserve old snapshots/offsets for replay, and run before/after reconciliation. Handle unknown remote commits via idempotency/reconciliation—never by flipping `state='DONE'`.

## 24. Pre-Production Design Checklist

1. **Are work keys and business operation keys properly separated?** Does an event replayed across runs/chunks stay protected?
2. **Which stages cause side effects?** Which recompute purely from input snapshots, and which require durable receipts?
3. **Does every partial state** define required evidence and rules to resume, retry, reject, or compensate?
4. **Can source positions** ever advance before mandatory outputs/error branches confirm safely?
5. **Is `UNKNOWN_COMMIT`** handled via stable keys and query/conditional retries rather than assuming timeouts roll back?
6. **Does one transaction** cover its true consistency boundary without falsely claiming DB transactions span brokers/HTTP?
7. **Does a multi-sink effect ledger** track each effect, dependency, and terminal outcome independently?
8. **Do outbox/inbox tables** enforce unique markers, canonical payloads/versions, retention, and idempotent replay?
9. **Do compensations** carry operation IDs, receipts, retry/reconciliation, and audits while accounting for irreversible actions?
10. **Do stage artifacts** use immutable versions/manifests/checksums and read only once committed?
11. **Does parallel progress** store confirmed ranges or advance only the contiguous frontier instead of arbitrary max offsets?
12. **Does stateful streaming** restore keyed/window/join/seen state, watermarks/timers, and emission versions aligned with source progress?
13. **Do late events/CDC** handle updates/retractions, version guards, tombstones, and post-final corrections?
14. **Do group-key moves** perform atomic old-removal + new-addition or use idempotent effect ledgers?
15. **Does fencing** block stale workers at sinks/state stores, including requests dispatched before lease expiry?
16. **Does backpressure** cap tasks, bytes, in-flight sink calls, pending joins, and retries/unknowns without silent drops?
17. **Do quarantines/DLQs** obtain durable receipts before source ACKs and follow identity/versioned reprocessing?
18. **Does retention** of markers, tombstones, receipts, and snapshots cover real replay/backfill horizons?
19. **Do metrics/reconciliation** separate attempts, staged, committed, checkpointed, compensated, and unknown at matching cutoffs?
20. **Does fault injection** test cuts after staging, before/after sink commit, before/after checkpoint, cross-sink, rescale, and network timeouts?
21. **Are guarantees** (at-least-once / idempotent effect / exactly-once) stated accurately per source–state–sink?

**Conclusion:** Handling partial state across stages is a problem of **ownership, commit evidence, and recovery orchestration**. Finishing computation in RAM does not mean persistence; an HTTP timeout does not mean rollback; partial chunk outputs cannot advance whole-batch checkpoints. Separate **stage state, effect state, and source progress**, use transactions where resources truly commit atomically, and bridge cross-system boundaries with stable operation keys, idempotent sinks, outbox/inbox, reconciliation, and compensation where needed. Combined with **consistent checkpoints, contiguous frontiers, fencing, watermark/state retention, backpressure, and fault-injection tests**, DATA_PROCESSING pipelines recover from failures **without silently dropping data, duplicating effects, or publishing unfinished results as complete**.
