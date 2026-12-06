# Saving Progress Only After Corresponding Results Are Confirmed

A *batch processing* program typically reads data page by page or chunk by chunk, validates, normalizes, filters, transforms, groups, joins, and writes outputs. To avoid rereading from the start after an interruption, it saves **progress** (*progress/checkpoint*). However, marking "processed up to row 2,000" **before those rows' outputs are durably persisted** risks skipping data on rerun that never reached the output. Conversely, writing output first and saving progress afterward creates a crash window between the two steps where data gets reprocessed and risks **duplicating side effects**.

In the **Batch Processing** chapter of **DATA_PROCESSING**, this lesson focuses on the principle of **advancing checkpoints only past data whose corresponding output has been confirmed per contract**. Learners will distinguish temporary acknowledgments from durable confirmations, design sources with stable snapshots, idempotently keyed chunks, commit ordering, error handling, and recovery—bridging Java Collections/Stream API with batch, streaming, distributed execution, state, load throttling, and reconciliation.

> **Critical invariant:** never save progress past an input range without durable evidence that the output (or recorded rejection decisions) for the **entire range** was handled per contract. Writing outputs before checkpointing is a **necessary condition**, yet avoiding duplicate effects on replay also requires idempotency, transactions, or an equivalent combined mechanism.

## 1. What Are "Progress" and "Confirmed Results"?

First distinguish these milestones:

| Concept | Meaning | Sufficient to Save Checkpoint? |
|---|---|---|
| **Read position** | How far the source has been read | **No**; may still be in processing or unwritten |
| **Processed in memory** | Mapped/filtered/grouped in RAM | **No**; crash loses data |
| **Enqueued** | Output pushed into RAM queue or SDK buffer | Usually **no**; queue may not be durable |
| **Submitted write** | Write API called without final outcome yet | **No**; unknown whether write succeeded or failed |
| **Durably acknowledged output** | Target confirmed commit per promised durability level | Can qualify as condition to advance checkpoint |
| **Durably saved progress** | Safe input mark written and readable on restart | Allows resuming from new mark |

For instance, a batch reads indexes `[100,200)`, meaning records 100 through 199; `200` is the **first index not yet safely handled** once the whole chunk completes. The program can maintain this cursor:

```text
nextOffset = 100
read [100, 200)
  -> validate/transform
  -> commit output of [100, 200)
  -> receive durable acknowledgment
  -> persist nextOffset = 200
  -> start [200, 300)
```

**Distinction:** `nextOffset=200` does not mean "read up to 200," but rather by contract "every index below 200 in the snapshot has been safely resolved." Filtered or rejected records must also be **accounted for in completion decisions**: they may produce no main output rows, yet filter policies or rejected branches must be verified and stored/reconciled as required before advancing the checkpoint.

## 2. Wrong Write Order vs. Right Write Order

### 2.1. Wrong: Saving Progress Before Output Commits

```text
Read chunk C
    |
    v
Save checkpoint marking C done
    |
    +--- CRASH ---
    |
    v
Write output C (never executed)

Restart -> read checkpoint -> skip C -> LOST OUTPUT.
```

When output and checkpoint reside in independent systems, a successful checkpoint write **does not imply** the output exists in the sink. Never use `lastReadRow`, `lastFetchedPage`, or "future created" as a safe checkpoint.

### 2.2. Right Order, Yet Still Needs Deduplication

```text
Read chunk C
    |
    v
Write output C to sink
    |
    v
Sink confirms durable commit
    |
    +--- CRASH before checkpoint ---
    |
    v
Save checkpoint marking C complete

Restart after crash -> C is read/written again.
Sink must recognize same C or same event to prevent a second effect.
```

This ordering protects against **lost outputs from premature checkpoints**. However, when the sink committed while the checkpoint was not saved, restarting rereads C and resends output. If the sink runs `balance += amount` or an unkeyed `INSERT`, totals double. Thus the design must explicitly establish **at-least-once processing** and what guarantees make replays result in **one business effect**.

### State Model of a Chunk

```text
NEW -> READING -> TRANSFORMED -> OUTPUT_COMMITTING
                                    |
                             commit succeeded
                                    v
                             OUTPUT_CONFIRMED
                                    |
                             durable checkpoint
                                    v
                             PROGRESS_CONFIRMED

Error at any point -> retry/reconcile under stable key.
```

`OUTPUT_CONFIRMED` and `PROGRESS_CONFIRMED` are **two separate milestones**; never assume one occurred just because the other is named "done" in code.

## 3. Defining Chunk and Checkpoint Boundaries

### 3.1. A Checkpoint Must Bind to a Source Version

Suppose a CSV file is read by line number. Today line 201 is transaction P201; tomorrow the source inserts 10 lines at the top. Saving just `offset=200` and running on the modified file means 200 no longer marks the same boundary. A meaningful checkpoint must bind to an **immutable snapshot** or a cursor guaranteed stable by the source.

| Batch Source | Typical Cursor | Must Also Pin |
|---|---|---|
| Immutable file | Path/version ID + byte offset or line index | Hash/ETag, encoding, record boundaries, manifest |
| File list | Manifest version + file index + in-file offset | File order, fixed file list, checksums |
| DB snapshot | Snapshot/transaction token + pagination key | Query ordering, primary key, snapshot policy |
| CDC/change log | Partition + log position/offset | Partition scope, retention, commit transactions |
| Object storage | Version ID/ETag + position or frozen object set | Never rely on mutating listings without a manifest |
| `updated_at` set | `(timestamp, stableId)` pair + cutoff/overlap handling | Tie timestamps, backdated edits, DELETEs, consistency |

In this lesson's Java example, the source is a **frozen** `List`, and the cursor is the **first unresolved index**. With real sources, changing files/snapshots must create a **new run or reconciliation pass**; never blindly resume from an old mark.

### 3.2. Use Half-Open Intervals to Avoid Off-by-One Errors

Declare chunks as `[fromInclusive, toExclusive)`:

```text
Chunk A: [0, 100)    -> 0..99
Chunk B: [100, 200)  -> 100..199
Chunk C: [200, 250)  -> 200..249
```

Adjacent chunks must have **no overlaps and no gaps**. With a fixed source and sequential processing, checkpoint `next=100` means chunk A is resolved; chunk B starts at 100, not 101. If the same input is read with a different chunk size after restart, idempotency keys based on `(from,to)` change; keep the **chunking policy fixed within a run** or use stable per-event/sink IDs.

### 3.3. Minimum Checkpoint Metadata

Example checkpoint document:

```json
{
  "runId": "orders-snapshot-2026-11-29-v1",
  "sourceSnapshotId": "orders-file-sha256-...",
  "pipelineVersion": "canonical-orders-v3",
  "chunkSize": 100,
  "nextOffset": 200,
  "lastConfirmedChunk": "[100,200)",
  "outputCommitRef": "sink-commit-84",
  "checkpointVersion": 7
}
```

`outputCommitRef` must reference a **real verifiable confirmation**, not a string generated before writing. Metadata can also hold checksums, valid/rejected counts, and schema version to validate replays. Across multiple partitions, the cursor is a **vector** per partition or corresponding boundary, never an arbitrarily picked global scalar.

## 4. What Counts as "Confirmed Results" per Sink Type?

Returning from a `send()` call does not always provide the same guarantee. The contract must specify **durability**, **atomicity scope**, and **verifiability**.

| Sink Type | What Should Count as Confirmed | What Not to Confuse It With |
|---|---|---|
| Transactional database | Transaction **committed** under configured durability guarantees | Calling `executeBatch` before transaction commit |
| Object storage | Upload finalized; target version object/manifest committed per API | Writing individual parts or buffered upload |
| Filesystem file | Complete file written/published via atomic protocol and needed durability | Writing into `BufferedWriter` buffer or just `flush` |
| Message broker | Broker acks matching required durability/acks/transaction settings | Producer only enqueuing into internal buffer |
| HTTP API | Success response matching the **API's idempotency and durability contract** | Assuming every HTTP 200 means durable storage |
| Distributed store/warehouse | Load job/transaction committed with verified ID and scope | Job submitted or running |

**"Durable" varies in strength by platform.** DB responses can depend on WAL/commit-log and replica settings; broker acks depend on replica settings; an API might return success before asynchronous processing. Never label something durable unless sink documentation/protocol guarantees it.

For files published via temp path + rename, atomic rename applies only where the filesystem supports it and usually within the same filesystem; it **does not guarantee power-loss durability** without syncing data and directory metadata per environment. On object storage, using a **manifest/commit marker** where readers only read published versions is usually clearer than relying on the presence of part files.

### Confirming Both Main Output and Rejected Branch

A chunk may have 100 inputs: 90 valid and 10 invalid schema. If the requirement is "never lose track of bad data," the chunk is safe to checkpoint only when:

- 90 valid outputs are committed per contract.
- 10 rejected/quarantined records are durably saved or handled under a published policy.
- Counts for input, accepted, and rejected reconcile; no record remains unclassified.

If the rejected sink fails while main output succeeds, **do not** mark the chunk complete if the contract requires storing both. Coordinating two sinks requires shared transactions, an outbox, a completion manifest, or **idempotent** retry capability on both branches.

## 5. Failure Analysis at Every Boundary

Assume an unchanging source snapshot, a chunk C, and an idempotent sink:

| Stop / Failure Point | Is Sink C Durable? | Has Checkpoint Passed C? | Correct Recovery Action |
|---|---|---|---|
| Before read or mid-decode | No | No | Reread C |
| After in-RAM transform | No | No | Recompute C with same version |
| Mid-write, outcome unknown | **Uncertain** | No | Query commit status or retry via idempotency key |
| Sink fails before atomic commit | No | No | Retry/backoff or fail; do not advance checkpoint |
| Sink committed, crash before checkpoint | Yes | No | Replay C; sink recognizes prior commit and skips second effect |
| Checkpoint mid-write, outcome unknown | Yes | **Uncertain** | Read durable checkpoint; if not past C, idempotent replay |
| Checkpoint committed | Yes | Yes | Start at next chunk |
| Only part of C's output written | **Partial** | No | Complete/roll back/reconcile partial writes; never checkpoint early |

"Uncertain" is a crucial state in networks and distributed systems. A timeout or connection reset **does not prove** the server failed to commit. Resending a non-idempotent operation after a timeout can write duplicates. Thus sinks need **stable request keys**, commit-check queries, or transactional mechanisms for safe retries without double effects.

### What Do At-Least-Once and Exactly-Once Mean Here?

- **At-least-once processing:** after a crash, a chunk or event may rerun; if the source is retained and checkpoints never precede outputs, no data is dropped due to checkpointing.
- **Idempotent effect:** repeating the same operation with the same key leaves sink state unchanged the second time.
- **Exactly-once effect within a published scope:** each valid business event produces one final effect, usually achieved via transactions/conditional writes/idempotency + replay, not from a standalone `checkpoint.save` call.
- **End-to-end exactly-once:** requires examining the **entire chain** of source, stages, state, sink, and transaction boundaries. Never deduce it just because each step processed once in RAM.

If input contains **two distinct events with identical payloads**, they may still require two effects. Idempotency keys must derive from **event identity or stable output chunk identity**, never blindly hashing `amount` or payload fields as a business ID.

## 6. Java 17: Sequential Pipeline Advancing Checkpoint Only After Sink Commit

This example uses an **immutable input snapshot**, slices into contiguous chunks, normalizes with the Stream API, and requires a sink supporting **atomic, chunk-keyed idempotent commits**. The checkpoint API must durably store the cursor and check `expectedNextOffset` to prevent concurrent workers from overwriting progress.

**Important:** interfaces in this example describe the **contract for production adapters**. Naming an interface `DurableSink` or returning a receipt in Java **does not automatically make an implementation durable**. The in-memory classes in the next section test only retry logic and do not survive process termination.

### 6.1. Modeling Source, Chunk, Output, and Confirmation

```java
import java.util.List;

record RunId(
    String sourceSnapshotId,
    String pipelineVersion,
    int chunkSize
) {}

record RawOrder(String eventId, String customerId, long amountCents) {}
record CanonicalOrder(String eventId, String customerId, long amountCents) {}

record ChunkKey(RunId run, int fromInclusive, int toExclusive) {}
record CommitReceipt(ChunkKey chunk, long committedRows) {}

interface DurableChunkSink {
    // Returns only once the entire chunk's result is durably committed
    // or this chunk previously committed with the exact same content.
    // Must reject the same ChunkKey with different content.
    CommitReceipt commitOnce(ChunkKey key, List<CanonicalOrder> rows);
}

interface DurableProgressStore {
    // Returns the first index not yet safely confirmed.
    int loadNextOffset(RunId run);

    // Durable write, compare-and-set against expectedOffset.
    // Must only be called with a verified receipt from the matching sink.
    void advance(
        RunId run,
        int expectedOffset,
        int newOffset,
        CommitReceipt receipt
    );
}
```

`RunId` binds the cursor to snapshot, transform version, and chunk size. If source, mapping rules, or chunking change, do not reuse the checkpoint as if it were the same run. In multi-tenant environments sharing a sink, include namespace/tenant or a globally unique run ID in the key.

### 6.2. Coordinator: Commit and Checkpoint Ordering

```java
import java.util.List;
import java.util.Objects;

final class SequentialBatch {
    private SequentialBatch() {}

    static CanonicalOrder transform(RawOrder input) {
        Objects.requireNonNull(input, "input");
        if (input.eventId() == null || input.eventId().isBlank()
                || input.customerId() == null
                || input.customerId().isBlank()
                || input.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid source order");
        }
        return new CanonicalOrder(
            input.eventId().strip(),
            input.customerId().strip(),
            input.amountCents()
        );
    }

    static void process(
        RunId run,
        List<RawOrder> fixedSnapshot,
        DurableChunkSink sink,
        DurableProgressStore progress
    ) {
        Objects.requireNonNull(run, "run");
        Objects.requireNonNull(fixedSnapshot, "fixedSnapshot");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(progress, "progress");
        if (run.chunkSize() <= 0
                || run.sourceSnapshotId() == null
                || run.sourceSnapshotId().isBlank()
                || run.pipelineVersion() == null
                || run.pipelineVersion().isBlank()) {
            throw new IllegalArgumentException("Invalid run identity");
        }

        int from = progress.loadNextOffset(run);
        if (from < 0 || from > fixedSnapshot.size()) {
            throw new IllegalStateException("Checkpoint outside snapshot");
        }

        while (from < fixedSnapshot.size()) {
            // Avoid int overflow; from + min(remaining, chunkSize).
            int to = from + Math.min(
                run.chunkSize(), fixedSnapshot.size() - from
            );
            ChunkKey key = new ChunkKey(run, from, to);

            // Transform one chunk in input order.
            List<CanonicalOrder> mapped = fixedSnapshot
                .subList(from, to)
                .stream()
                .map(SequentialBatch::transform)
                .toList();

            // STEP 1: commit output, await durable confirmation.
            CommitReceipt receipt = sink.commitOnce(key, mapped);
            if (receipt == null
                    || !key.equals(receipt.chunk())
                    || receipt.committedRows() != mapped.size()) {
                throw new IllegalStateException("Invalid sink receipt");
            }

            // STEP 2: advance progress ONLY after STEP 1 succeeds.
            progress.advance(run, from, to, receipt);
            from = to;
        }
    }
}
```

Checking `receipt.committedRows() == mapped.size()` is only a **count** check; it **does not fully verify payload correctness**. The sink adapter must commit the exact `ChunkKey`, block different payloads under the same key, and ideally return a checksum/commit version or queryable marker for reconciliation. An untrustworthy receipt without real durability cannot protect checkpoints even though Java verified the row count.

The program intentionally **does not catch and swallow exceptions** when `transform`, `commitOnce`, or `advance` fails. If a chunk fails to finish, the loop halts for inspection, retry, or error routing per contract; it never increments `from` and falsely reports full completion.

### Why Do Chunks Need Idempotency Keys?

When output commits successfully yet checkpointing fails, `process` can rerun the **same `ChunkKey`**. If the sink implements `commitOnce` properly, the second call returns the prior commit receipt without writing a duplicate total. However, a **per-chunk** key does not prevent duplicates across **different runs** or when the same event appears in **two different chunks**. For exact once-per-event effects across runs/backfills, the sink needs stable **event/operation** keys and business-scoped update/replace rules.

## 7. Illustrating Retries with In-Memory Adapters

To expose the failure window between output and checkpoint, we can implement an **in-RAM simulation**. It is not a durable sink: when the process exits, both the output map and checkpoint vanish. The goal is purely testing call order and idempotent retries when saving progress fails.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

final class MemorySink implements DurableChunkSink {
    private final Map<ChunkKey, List<CanonicalOrder>> committed =
        new HashMap<>();

    @Override
    public CommitReceipt commitOnce(
            ChunkKey key, List<CanonicalOrder> rows) {
        List<CanonicalOrder> immutable = List.copyOf(rows);
        List<CanonicalOrder> previous = committed.putIfAbsent(
            key, immutable
        );
        if (previous != null && !previous.equals(immutable)) {
            throw new IllegalStateException(
                "Same chunk key with different output"
            );
        }
        return new CommitReceipt(key, immutable.size());
    }

    int committedChunks() {
        return committed.size();
    }
}

final class MemoryProgress implements DurableProgressStore {
    private final Map<RunId, Integer> next = new HashMap<>();
    private boolean failFirstAdvance;

    MemoryProgress(boolean failFirstAdvance) {
        this.failFirstAdvance = failFirstAdvance;
    }

    @Override
    public int loadNextOffset(RunId run) {
        return next.getOrDefault(run, 0);
    }

    @Override
    public void advance(
            RunId run, int expected, int to, CommitReceipt receipt) {
        if (failFirstAdvance) {
            failFirstAdvance = false;
            throw new IllegalStateException(
                "SIMULATED_FAILURE_AFTER_OUTPUT_COMMIT"
            );
        }
        if (loadNextOffset(run) != expected
                || receipt == null
                || !run.equals(receipt.chunk().run())
                || receipt.chunk().fromInclusive() != expected
                || receipt.chunk().toExclusive() != to) {
            throw new IllegalStateException("Checkpoint CAS mismatch");
        }
        next.put(run, to);
    }
}
```

Running the demo with two chunks of two orders each:

```java
import java.util.List;

RunId run = new RunId("snapshot-orders-v1", "transform-v1", 2);
List<RawOrder> source = List.of(
    new RawOrder("e01", "KH01", 1000),
    new RawOrder("e02", "KH02", 2000),
    new RawOrder("e03", "KH01", 3000),
    new RawOrder("e04", "KH03", 4000)
);

MemorySink sink = new MemorySink();
MemoryProgress progress = new MemoryProgress(true);

try {
    SequentialBatch.process(run, source, sink, progress);
} catch (IllegalStateException simulated) {
    // Chunk [0,2) committed into MemorySink.
    // Checkpoint remains 0 because first save failed as simulated.
}

if (sink.committedChunks() != 1
        || progress.loadNextOffset(run) != 0) {
    throw new AssertionError("Failure window was not reproduced");
}

SequentialBatch.process(run, source, sink, progress);
// Chunk [0,2) is retried without adding a second time.
// Chunk [2,4) proceeds next.

if (sink.committedChunks() != 2
        || progress.loadNextOffset(run) != 4) {
    throw new AssertionError("Retry/checkpoint handling is wrong");
}
```

The `Durable...` interface names express production requirements, whereas `MemorySink`/`MemoryProgress` **do not satisfy durability**; never cite them as proof of real crash recovery. To test restarts, swap in persistent backends, kill/restart mid-step, and reconcile actual sink and checkpoint state.

## 8. Chunk Writes Must Be Atomic or Recover Partial Writes

If a chunk has 100 outputs and the sink writes only 73 before timing out, you cannot advance `nextOffset=end`. Several strategies exist:

| Write Method | Protection Mechanism | What to Verify |
|---|---|---|
| Whole-chunk transaction on same DB | Write 100 outputs in one transaction; commit or roll back whole chunk | Transaction actually covers data; receipt only post-commit |
| Per-event `UPSERT` by unique key | Retrying individual events adds no extra effect | Missing rows get filled; handle same-ID conflicts |
| Temp files + manifest commit | Readers see chunk only after full manifest publishes | Verify checksums, versions, clean partial files |
| Transactional message broker | Commit whole batch per broker transaction if supported | Transaction scope, acks, consumer isolation |
| DB Outbox | Write data + outbox event in same DB transaction | Outbox publisher retries idempotently; consumers tolerate replay |

Without a shared transaction, **separate "partially written" from "chunk complete."** For example, key each output by `(runId,eventId)` with idempotent sink writes, writing a chunk commit marker only once every event confirms. If the marker exists, restarts verify counts/checksums and proceed. An absent marker **does not prove** zero rows were written; retries must still be safe.

### Rules Allowing Reprocessing

For retries to yield identical results, freeze:

- **Source snapshot and record ordering**.
- **Normalization/transform versions**, timezone, locale, units, and reference tables.
- **Event and chunk keys** (never generate fresh UUIDs per retry).
- **Rounding and aggregation rules**, especially for money.
- **Target location and run namespace**: an old run must never accidentally append into a newer published report.

A `map` relying on `Instant.now()`, unseeded randomness, or live exchange rates produces different output on replay; sinks must signal conflict on mismatched payloads under the same chunk key rather than arbitrarily taking the latest.

## 9. Same Database: Combining Output and Checkpoint in One Transaction

When both results and progress live in **one transactional database**, a stronger design **updates both inside one transaction**:

```text
BEGIN TRANSACTION
  verify current version/checkpoint
  write/upsert output of chunk C
  write completion marker for C (if needed)
  advance nextOffset from from to to conditionally
COMMIT

COMMIT succeeded -> both output and checkpoint are durable together
ROLLBACK/FAILED  -> checkpoint never advances ahead of output
```

This is the **special case** where output and progress are confirmed **simultaneously at commit**, rather than via two separate commits. By invariant, checkpoints still become durable only when matching outputs do. This eliminates the failure window between two systems **within the DB transaction's scope**, though it does not cover external HTTP APIs or brokers outside that transaction.

Example SQL schema for a run:

```sql
CREATE TABLE batch_progress (
    run_id        VARCHAR(160) PRIMARY KEY,
    next_offset   BIGINT NOT NULL,
    version_no    BIGINT NOT NULL
);

CREATE TABLE canonical_orders (
    run_id        VARCHAR(160) NOT NULL,
    event_id      VARCHAR(160) NOT NULL,
    customer_id   VARCHAR(160) NOT NULL,
    amount_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);
```

Inside the transaction, apply optimistic concurrency:

```sql
UPDATE batch_progress
SET next_offset = :to_offset,
    version_no = version_no + 1
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND version_no = :expected_version;
```

Verify **updated row count equals 1**, otherwise roll back/reconcile. The SQL above shows only the progress portion: writes to `canonical_orders` must sit in the **same transaction**, with uniqueness checks and concrete UPSERT/conflict policies. If one `eventId` can legitimately appear in multiple records, adjust the grain/primary key accordingly; never collapse distinct business events under an overly narrow ID.

When initializing progress, initial inserts must also prevent races between two workers. If a database lacks suitable transactions/conditional updates, or the sink is a different DB, use a different protocol instead of calling two separate writes atomic.

## 10. Output and Checkpoint in Two Systems: Outbox, Idempotency, and Reconciliation

When output goes to a warehouse/object store while checkpoints reside in another database, **no shared atomic commit exists**. Choose one of these patterns:

1. **Idempotent output + checkpoint after ack:** on restart, replay uncheckpointed work; sink avoids duplicate writes on the same key. Achieves single-effect semantics within the published key and version scope.
2. **Transactional outbox:** persist business state/emit intent and outbox row in one DB transaction; a worker delivers downstream with an idempotency key and marks sent upon proper ack.
3. **Staging + manifest publish:** write parts with fixed identities, verify counts/checksums, publish manifest atomically per platform capability; advance progress only after publication succeeds.
4. **Rerunnable reconciliation:** store metadata sufficient to compare input snapshot, output commit markers, and checkpoints, rewriting gaps without doubling existing entries.

An ACK from a target confirms only **what that API promises**. If an API returns "accepted for processing" asynchronously, checkpoints may need to await job completion status (or hand responsibility off to a durable queue with clear guarantees) instead of treating `202 Accepted` as final.

### Conditions for Truly Idempotent Upserts

Suppose final output keyed by `(sourceId,eventId)` is a normalized canonical row. An `UPSERT` of identical content onto the same key can be idempotent. However:

- `UPDATE total = total + amount` is **not** idempotent on retry.
- `INSERT` generating a fresh surrogate key per retry is **not** idempotent.
- Writing the same key with **differing content** must be caught via version guards or conflict errors, not silently overwritten with last-write-wins.
- An event processed by two different runs may need to **replace** the old run's output rather than adding both results.
- Deduplicating by payload hash can wrongly drop two legitimate events that happen to share the same amount/fields.

**Idempotency is a property of an operation and its business key**, not merely calling a Java method twice.

## 11. Parallel Execution: Advance Checkpoints Only to the Contiguous Confirmed Frontier

In multi-worker batches, chunks can finish **out of order**:

```text
Chunk A [0,100)     -> confirmed
Chunk B [100,200)   -> retrying
Chunk C [200,300)   -> confirmed

Must NOT save nextOffset=300:
  because [100,200) has no confirmed output yet.

Current safe contiguous frontier: nextOffset=100.
```

This is the **contiguous confirmed frontier**: the furthest point where **every preceding chunk is safe**. If the checkpoint stores only one scalar `nextOffset`, it cannot jump over uncommitted "gaps" even if later chunks finish. Committed chunk C will replay after restart if the frontier hasn't passed B; hence C still needs idempotency or a durable chunk-completion marker table to skip safely.

### Minimal Frontier Tracker

The in-memory example below receives notifications **after durable sink acks**; it is not a durable checkpoint store:

```java
import java.util.HashMap;
import java.util.Map;

final class ContiguousFrontier {
    private final Map<Integer, Integer> confirmedByStart = new HashMap<>();
    private int next;

    ContiguousFrontier(int initialNext) {
        if (initialNext < 0) {
            throw new IllegalArgumentException("Negative frontier");
        }
        next = initialNext;
    }

    void markConfirmed(int from, int to) {
        if (from < 0 || to <= from) {
            throw new IllegalArgumentException("Invalid chunk range");
        }
        if (to <= next) {
            return; // Already behind the safe frontier.
        }
        if (from < next) {
            throw new IllegalStateException("Overlapping frontier");
        }
        Integer old = confirmedByStart.putIfAbsent(from, to);
        if (old != null && old != to) {
            throw new IllegalStateException("Conflicting chunk range");
        }
        while (confirmedByStart.containsKey(next)) {
            next = confirmedByStart.remove(next);
        }
    }

    int nextOffset() {
        return next;
    }
}
```

Usage:

```java
ContiguousFrontier frontier = new ContiguousFrontier(0);
frontier.markConfirmed(0, 100);
frontier.markConfirmed(200, 300);
// frontier.nextOffset() == 100, because [100,200) is still missing.

frontier.markConfirmed(100, 200);
// frontier.nextOffset() == 300.
```

**Do not write `frontier.nextOffset()` to the checkpoint without verifying every chunk's receipt.** Across multiple workers, coordinate via version/CAS/fencing tokens on durable progress updates; two competing coordinators must never regress a newer offset or jump over a gap. When a run splits across multiple files/partitions, maintain a frontier vector per source and per-chunk metadata rather than forcing everything into one number.

### Barriers and Distributed Checkpoints

A distributed engine may use **barriers** to align data, state, and offsets across operators. Yet a runtime-level "completed" checkpoint does not automatically prove all **external side effects** committed durably unless the sink participates in the checkpoint/transaction protocol. Verify sink checkpoint integration or ensure idempotent retries.

## 12. Snapshots and Change Histories: Avoiding Unstable Cursors

For paginated DB scans:

```sql
SELECT *
FROM orders
WHERE (updated_at, id) > (:last_updated_at, :last_id)
ORDER BY updated_at, id
LIMIT :page_size;
```

The `(updated_at,id)` tuple breaks timestamp ties, **yet does not by itself solve** concurrent mutations during scanning. If a transaction is backdated with a non-increasing timestamp, or a row is deleted before being read, the cursor can skip data. For fixed snapshot reads, enforce transaction/cutoff constraints or source mechanisms; for incremental changes, use CDC/logs, watermarks/overlap windows, and reconciliation per contract.

A common issue is listing files in object storage as new files continually land. Checkpointing by "10th file in current listing" breaks when new files alter list order, dropping or duplicating files. **Pinning a versioned, ordered, hash/ETag-verified input manifest** gives cursors stable meaning across restarts.

### Snapshots and Code Changes

Never resume an old checkpoint with a pipeline running incompatible transform rules without compatibility handling. For example, yesterday's code parsed money in cents while today's parses in VND into the same sink: replaying uncheckpointed chunks mixes units inside one run. Run/checkpoint keys should embed or reference **transform version** and reference snapshots; on breaking changes, start a new run or perform verified migration/recomputation.

## 13. Fault Recovery, Retries, and Backpressure

A reliable coordinator classifies errors by retryability:

| Error | Example | Response |
|---|---|---|
| **Invalid input** | Missing ID, bad amount, unparseable timestamp | Reject/quarantine and reconcile; do not retry same payload forever |
| **Transient sink failure** | Network timeout, rate limit, sink overloaded | Bounded retry with backoff; use idempotency keys |
| **Unknown commit outcome** | Connection dropped right after server processed | Query commit marker or retry idempotently; do not guess failure |
| **Permanent output conflict** | Same `ChunkKey` with differing payload | Halt and investigate snapshot/version; never overwrite silently |
| **Checkpoint CAS conflict** | Another worker advanced offset | Reload state, verify ownership and results; do not force arbitrary marks |
| **Checkpoint unavailable** | Progress DB down | Keep committed output, retry save; do not advance to next chunk as safe if sequential workflow requires it |
| **Partial write** | Only 73/100 outputs written | Roll back, idempotently complete, or reconcile; do not advance progress |
| **Resource exhaustion** | Queue full, large buffers, too many groups | Backpressure/spill/fail safely; never drop inputs and checkpoint |

When the sink is slow, `producer → transformer → sink` needs bounded buffers and backpressure. Reading millions of chunks ahead of one slow sink drives *in-flight* memory past RAM budgets. Cap concurrent chunks, bytes/chunk, retries, and task age; manage acks/ownership to avoid data loss.

### Queued for Retry Does Not Mean Progressed

A retrying chunk remains **behind the safe checkpoint** until its output confirms. If the program uses a durable retry queue, responsibility may transfer to that queue under an explicit protocol; merely "enqueuing in RAM" never justifies dropping it from the source. If retries exceed SLA, fail or route to a **durably persisted** error branch per policy before deciding checkpoint state.

## 14. Input–Output Reconciliation When Output Is Not 1:1

In pipelines with filtering, normalization, joins, and grouping, output row count **need not** equal input row count:

- `filter` drops records **per contract**.
- `map` typically preserves valid counts for 1:1 transforms.
- `flatMap` or 1:N joins intentionally **multiply rows**.
- `groupingBy`/aggregation collapses thousands of rows into group rows.
- Rejected/quarantine outputs create a **second sink** needing durable persistence.

Hence "confirming corresponding results" does not always mean `outputRows == inputRows`. It means **every input record in the chunk was classified and its corresponding effects were recorded per contract**.

### Example Chunk Contract

Suppose 100 inputs comprise 92 valid records and 8 invalid records. Among the 92 valid ones, 2 are redeliveries of existing events dropped by ID:

```text
input_count = 100
invalid_count = 8
valid_delivery_count = 92
redelivery_count = 2
unique_valid_events = 90

100 = 8 + 2 + 90    // disjoint branches per received occurrence
```

If output is **one row per unique valid event**, there can be 90 output rows; if output is **per-customer totals**, there may be only 12 rows. Verify sum invariants—e.g., sum across the 90 unique events equals sum across the 12 customer groups (same unit, no overflow, no join fan-out). Advance the checkpoint only once corresponding outputs and error branches commit properly.

### Reconciliation Metadata Worth Persisting

| Metadata | Role |
|---|---|
| `runId` / `snapshotId` | Identifies exact input dataset |
| `chunkKey` / `from,to` | Traces confirmed boundaries |
| `inputCount` / `acceptedCount` / `rejectedCount` | Verifies resolved data volume |
| `outputCount` / `groupCount` | Interprets counts at output grain |
| `amountSumCents` / checksum | Content reconciliation where appropriate |
| `transformVersion` / `referenceSnapshot` | Guarantees semantically identical replays |
| `sinkCommitRef` / `commitTime` | Proof that output committed |
| `checkpointVersion` / `nextOffset` | Investigates progress and retries |

Avoid dumping full payloads or unnecessary PII into logs/metrics. Metrics tagged by `runId`/source group/version aid investigation, whereas high-cardinality per-record IDs do not belong in metric labels.

## 15. Batch, Streaming, and Distributed Processing: Similarities and Differences

| Aspect | Finite Batch | Continuous Streaming | Distributed Batch/Stream |
|---|---|---|---|
| Boundary | Chunk/file/manifest with known cutoff | Offset/partition/window and event-time | Multiple chunks/partitions, may finish out of order |
| Source | Pin immutable snapshot | Replayable log/queue with retention | Per-source-partition boundaries |
| Progress | Resolved chunk/file positions | Offsets/state checkpoints + timers/watermarks | Contiguous frontier or per-partition vector |
| Computation | Can accumulate/stage then publish | Results may update/retract | Shuffles, checkpoint barriers, rescaling |
| Sink | Transactions, manifests, upserts | Idempotent/transactional outputs, changelogs | Consistent commit protocol across workers |
| Failure | Retry committed or uncommitted chunks | Replay records and restore state | Worker crashes, duplicate tasks, speculative execution |

In streaming, saving source offsets before checkpointing required outputs and state carries the same data-loss risk as in batch. A streaming runtime's checkpoint may coordinate **state, timers, and source positions** under one barrier; exact ordering depends on framework and sink integration. Never assume Java's `stream().map(...).toList()` carries those guarantees.

In distributed batches, a chunk can be reassigned after a worker timeout even while the old worker is still running (*duplicate execution*). **Fencing tokens**, checkpoint version/CAS, sink idempotency, and per-task-attempt commit markers prevent two workers from publishing conflicting results. Output keys using only "worker ID" change on retry and fail to guard against duplicate business writes.

### Publishing Whole-Job Results

Sometimes individual chunks commit to staging, yet the report is **complete** only when **every chunk** confirms and reconciliation passes. Then:

```text
Chunk A confirmed +
Chunk B confirmed +
Chunk C confirmed
      |
      v
Final validation (counts/checksums/reference versions)
      |
      v
Publish manifest / switch active version
      |
      v
Report run=COMPLETED
```

Per-chunk checkpoints and **whole-job publication** are distinct states. Never show "finished" merely because initial chunks checkpointed; never let consumers read unpublished staging files if the contract requires atomic whole output.

## 16. Common Mistakes

| Mistake | Consequence | Alternative Principle |
|---|---|---|
| Saving `lastReadOffset` right on read | Crash after checkpoint loses unwritten outputs | Advance only past confirmed outputs |
| Treating `send()` return as sink commit | Buffers/network unpersisted while checkpoint advances | Rely on sink's durable ack contract |
| Catching exceptions yet advancing cursor | Errored records never durably rejected get dropped | Halt, retry, quarantine, and reconcile |
| Append-only sink without idempotency keys | Crash after sink before checkpoint duplicates totals | Unique keys/conditional upserts/transactions |
| Generating new UUID per chunk retry | Sink cannot recognize rerun of same chunk | Deterministic keys from snapshot/run/range |
| Expecting `output == input` in every pipeline | Joins/groups/filters misclassified or bad rows slip through | Check counts per grain and contract |
| Storing one scalar offset across workers | Jumps over unconfirmed chunks | Contiguous frontier / vector checkpoints |
| Resuming on a mutated file/table | Offset points to different records | Immutable snapshots/manifests/versions |
| Treating timeout as definite write failure | Retrying a committed write duplicates effects | Query markers or idempotent retries |
| Saving checkpoints in non-durable RAM/cache | Restart reverts unexpectedly | Durable progress store + idempotent outputs |
| Changing chunk size while reusing old chunk IDs | Retry keys mismatch, hard to reconcile | Freeze chunking policy within run |
| Silently overwriting differing content on same key | Hides non-deterministic source/transform | Detect conflicts or versioned replacements |
| Finalizing job before all chunks/rejected branches finish | Incomplete report | Publish manifest after full reconciliation |

## 17. Recovery and Commit-Order Test Matrix

One happy-path pass on clean data never proves safe restart handling. Inject faults **at every boundary** and compare outputs against a clean recomputation from the frozen snapshot.

| Test Case | Fault / Condition Injected | Expected Outcome |
|---|---|---|
| Normal path | 250 inputs, chunk 100 | Progress 0→100→200→250; exact output, no extras |
| Decode error | Mid-chunk invalid schema row | Never checkpoint past error if rejected branch isn't durable |
| Crash before output | Stop after transform | Replay chunk, no lost results |
| Sink timeout commit unknown | Drop connection after send | Query/retry by chunk key, single effect |
| Sink commit then checkpoint fail | Crash right between the two steps | Safe replay, prior receipt, no duplicate write |
| Partial sink write | Only 73/100 outputs written | Never checkpoint to end; complete/reconcile |
| Checkpoint mid-commit | Save returns timeout | Read durable progress then idempotently replay if needed |
| Checkpoint CAS conflict | Two competing workers | Neither overwrites progress nor skips chunk |
| Partial final chunk | 250 inputs, size 100 | Last is `[200,250)`, never reads past source |
| Snapshot mutated | Rows inserted/deleted in file | Block resume or switch to new snapshot/version |
| Transform changed | Same chunk key, different payload | Signal conflict, never silently overwrite |
| Chunk size changed | Rerun with different size | Reject or follow migration contract |
| Cross-chunk duplicate event | Same `eventId` appears twice | Explicit event dedup policy beyond per-chunk dedup |
| Multiple output sinks | Main commits, rejected sink fails | Never checkpoint until both branches resolve |
| Out-of-order completion | A, C confirmed; B pending | Frontier advances past A only, not past C |
| Retry after checkpoint | Old chunk redelivered by duplicate task | Sink/marker creates no duplicate effect |
| Unstable source state | Tied `updated_at` timestamps / CDC deletes | No gaps with contracted cursor |
| Aggregate output | Grouping/join alters row counts | Verify sums/counts by grain, don't force equality with input rows |
| Multi-worker restore | Rescale/chunk reassignment | Ownership/CAS/fencing keeps progress consistent |

### Quick Ordering Check with Java 17

Using the classes from Sections 6–7:

```java
MemorySink sink = new MemorySink();
MemoryProgress progress = new MemoryProgress(true);
RunId run = new RunId("snapshot-v1", "transform-v1", 2);
List<RawOrder> input = List.of(
    new RawOrder("e1", "KH1", 1000),
    new RawOrder("e2", "KH2", 2000),
    new RawOrder("e3", "KH3", 3000)
);

boolean failedAfterOutput = false;
try {
    SequentialBatch.process(run, input, sink, progress);
} catch (IllegalStateException expected) {
    failedAfterOutput = true;
}
if (!failedAfterOutput || sink.committedChunks() != 1
        || progress.loadNextOffset(run) != 0) {
    throw new AssertionError("Wrong failure boundary");
}

SequentialBatch.process(run, input, sink, progress);
if (sink.committedChunks() != 2
        || progress.loadNextOffset(run) != 3) {
    throw new AssertionError("Retry did not finish consistently");
}
```

This test exercises **in-RAM simulated logic**. Production validation requires killing real processes, using real backends, cutting connections right inside commit windows, reconciling checksums/IDs, and verifying acknowledged data survives restarts and power loss per claimed durability guarantees.

## 18. Pre-Release Checklist for Resumable Batches

1. **Does the source have a stable snapshot or cursor?** Are `runId`, manifest/snapshot version, and data-mutation policies defined?
2. **What does the checkpoint mean?** Does `nextOffset` strictly denote "first input not yet safely handled"?
3. **Do chunk bounds** use `[from,to)` with no gaps/overlaps and fixed chunking within a run?
4. **Which output branches must confirm?** Main output, rejected records, metrics/manifests, or required side outputs?
5. **Does sink ack** truly signify durable commit of the whole chunk per contract, not merely enqueue/submit?
6. **On ambiguous timeouts**, are commit markers, idempotency keys, or reconciliation available?
7. **Are checkpoints saved after output ack**, or committed atomically with output in one DB—never ahead?
8. **If a crash hits after output and before checkpoint**, do replays double effects? Are event/chunk keys stable?
9. **For partial writes**, do rollbacks, commit markers, or safe per-row retries exist?
10. **Does the checkpoint store enforce durable CAS/version/fencing** to stop stale workers from regressing marks or jumping gaps?
11. **In parallel runs**, is the contiguous confirmed frontier tracked rather than using the highest completed offset?
12. **Across normalization, grouping, and joins**, are counts reconciled at the proper grain instead of assuming output equals input?
13. **When schema/transform/snapshot changes**, are new runs, migrations, or backfills clearly governed?
14. **Under faults and high load**, are bounded retries, backpressure/spilling, alerts, and data ownership enforced?
15. **Does whole-job publish** wait for all chunks, error branches, and final checks?
16. **Were faults injected at every boundary** and post-restart results compared against clean recomputation on the same snapshot?

**Conclusion:** a batch checkpoint is a **commitment about data completeness**, not just a bookmark of where reading reached. For each chunk, pin the source and idempotency key, process all inputs per contract, await durable confirmation of the corresponding outputs, and only then persist progress—or better, commit output and checkpoint inside a single transaction when possible. Because crashes can strike between output commit and checkpoint save, make replays safe via stable keys, idempotent sinks, and reconciliation. Placing these boundaries right lets a DATA_PROCESSING pipeline resume from incidents without silently skipping data or doubling results.
