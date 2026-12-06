# Marking Read Position and Ensuring Resumability

## 1. The Problem: Reading Data Does Not Mean Processing Is Finished

In the **DATA_PROCESSING** module, once data is read it goes through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections, the Stream API, or batch, streaming, and distributed engines. When an application fails mid-run, what matters is not only **where to resume reading**, but also **which data has already been safely processed and published**.

For example, a job reads 10,000 orders to aggregate regional revenue. It has read up to line 6,000 when the process stops. At least three situations are possible:

- The job **read** 6,000 lines but processed only 5,500 lines.
- The job processed 6,000 lines but **successfully wrote** results only up to line 5,800.
- The job wrote all results up to line 6,000 but crashed before **persisting its read marker**.

If you only save "read up to line 6,000," restarting can skip unwritten data. If you simply re-read from the beginning while outputs use additive updates or unchecked appends, numbers can be double-counted. Therefore, a **safe resume point** must tie into processing state and output commitments, not merely an in-memory read pointer.

In the **Data Reading** chapter, this lesson addresses three questions: how to represent a read position; when a new position may be acknowledged; and how to resume after failure without corrupting business results.

## 2. Distinguishing Read, Processed, and Committed Positions

| Concept | Meaning | Sufficient for safe resume? |
| --- | --- | --- |
| **Read position** | Position up to which the reader fetched data from the source | No: data may still sit in buffers |
| **Processed position** | Position up to which normalization, filtering, transformation, and computation completed | No: output may not yet be durably written |
| **Committed / acknowledged position** | Position recorded by source or checkpoint store as completed per contract | Conditionally: must align with safe output writes |
| **Checkpoint** | Durable snapshot combining confirmed read position and necessary processing state | Used for recovery when consistent with source and sink |
| **Watermark** | Progress estimate in **event time** during stream processing | Does not replace offsets or checkpoints |

Suppose the source is an immutable 0-indexed list. Storing `nextIndex = 100` means **elements with index < 100 are committed**, and the next read starts at index 100. The job reads batch `[100, 103)` covering lines 100, 101, 102, processes and writes output successfully, and only then advances `nextIndex` to **103**.

Specify up front in the contract whether a marker denotes **the last completed record** or **the next record to read**. This lesson adopts the **next-position** convention, which avoids many off-by-one bugs when handling offsets.

~~~mermaid
flowchart LR
    A["Source: start from committed position"] --> B["Read batch / events"]
    B --> C["Normalize, filter, join, aggregate"]
    C --> D["Write output safely"]
    D --> E["Commit next position + state"]
    E --> F["Read next batch"]
    B --> G["Failure before commit"]
    C --> G
    D --> G
    G --> A
~~~

The diagram illustrates the recovery loop: when a failure occurs **before commit**, re-reading may happen. For safety, either output writes must be *idempotent* or a single transaction must commit both data and checkpoint consistently.

## 3. Read Positions Take Different Shapes per Source

No single integer fits every source. A cursor must carry enough information to identify the **exact source, source version, and progress position**.

| Source type | Typical position marker | Preconditions to resume |
| --- | --- | --- |
| **Immutable file** | File/version ID and **byte offset** or line number | File content unchanged; preserve record boundaries and encoding |
| **Multi-file via manifest** | Manifest/version, current file, and per-file offset | Stable file list and ordering; files do not mutate mid-run |
| **Keyed database query** | Ascending key tuple such as `(created_at, id)` | Deterministic ordering, proper snapshot, no missed modified rows |
| **Paginated API** | Page token/cursor or continuation key | Token still valid; identical filters, permissions, and server snapshot/state |
| **Kafka or partitioned log** | Topic, partition, offset **of the next record** | Offset still retained; each partition tracks progress independently |
| **CDC** (change data capture) | Log sequence/LSN, transaction position, or resume token | Log order preserved; schemas and transactions consistently recovered |

### 3.1. Files and byte offsets

When storing byte offsets in UTF-8 files, the marker must point to a **record boundary**, never slicing inside a multi-byte character or a CSV record containing newlines inside quoted fields. `lineNumber` is easy to understand, but resuming at line one million may force scanning from the start; it also breaks if lines are replaced, deleted, or inserted.

Identifying a file by **path** alone is unsafe if another process can overwrite the same path. Use version/ETag, checksums, or immutable object IDs to detect source mutations. A reader must refuse to resume when a checkpoint belongs to an older file version whose current content differs.

### 3.2. Database pagination and keysets

`OFFSET 50000 LIMIT 100` expresses position by result row offset and shifts whenever rows are inserted or deleted. For large datasets, prefer deterministic continuation keys:

~~~sql
SELECT id, created_at, amount_cents
FROM orders
WHERE (created_at, id) > (:last_created_at, :last_id)
ORDER BY created_at, id
LIMIT 100;
~~~

This assumes the database supports tuple comparisons and the key order is sufficiently stable. If `created_at` can be updated, or rows are backdated with keys smaller than the saved cursor, keyset pagination **can still miss rows**. Add a consistent snapshot, an upper cutoff bound, or CDC depending on requirements. For API pagination, never assume every next-page token lives forever or remains valid after changing filters.

### 3.3. Multi-partition logs

A Kafka consumer has no single "global offset" for a topic; it tracks progress **per partition**. For example:

~~~yaml
source: orders-events
partitions:
  "0": { next_offset: 105 }
  "1": { next_offset: 88 }
  "2": { next_offset: 210 }
~~~

This illustrates next positions, not a mandatory config format. During consumer group rebalances, partitions can move to other workers: the new worker must read the **committed position** for that partition and restore associated state. Never apply partition 0's offset to partition 1 or store only the maximum offset across partitions.

## 4. When May a New Marker Be Saved?

A safe batch processing workflow follows:

1. **Restore** the committed checkpoint, including snapshot identifier and `nextIndex`.
2. **Read** from that position, bounded to one contract-sized batch.
3. **Process** using locked rules: normalize, filter, transform, join, aggregate; isolate invalid records per policy.
4. **Write output** using a safely retryable operation, or within the same transaction as the checkpoint.
5. **Only once the write meets success criteria**, commit the next position.
6. On restart, read from the **committed position**, never from an in-memory-only pointer.

### Order of operations produces three failure modes

| Ordering | Where does failure occur? | Consequence |
| --- | --- | --- |
| **Save cursor before writing output** | Job dies after saving cursor but before finishing output writes | Risk of **data loss** when resuming from the new cursor |
| **Write output first, save cursor separately** | Job dies after writing output but before saving cursor | May **reprocess** some rows; requires idempotent output |
| **Write output and cursor in one transaction** | Job dies before transaction commits | Either both succeed or neither does; cleanest recovery when one store supports both |

When source and sink reside in separate systems, a single atomic transaction spanning both cannot be assumed. Use an idempotent sink keyed stably, engine-supported transactions, appropriate distributed transaction protocols, or the outbox pattern depending on scope.

Related terms are **at-most-once** (possible data loss when acknowledging early) and **at-least-once** (possible redelivery/reprocessing, requiring dedup or idempotence). **Exactly-once** is meaningful only when specifying the exact source, state, and sink boundaries covered. Writing "once per record" at one stage does not automatically mean external emails, APIs, or all business effects occur only once.

### Difference between checkpointing and committing output

Checkpoints can store **internal aggregation state**, such as running revenue totals, dedup key sets, or open-window records, alongside source positions. Output commits make results visible to downstream consumers. Both mechanisms must stay **mutually consistent**: never restore state that already includes newer events while replaying from an older offset and adding them a second time.

## 5. Step-by-Step Walkthrough

Suppose the source is an immutable snapshot `orders-2026-W47-v1` with 0-based row indices and a validated schema. Initial checkpoint is `nextIndex = 100`.

| Phase | Input under processing | Durable checkpoint | What happens on restart |
| --- | --- | --- | --- |
| Before batch | — | 100 | Read starting at index 100 |
| Batch read | 100, 101, 102 | 100 | Re-read 100–102 |
| Transformed, unwritten | 100, 101, 102 | 100 | Re-read 100–102 |
| Output written, cursor uncommitted | 100, 101, 102 | 100 | Re-read; sink must handle replay safely |
| Output and cursor committed | 100, 101, 102 | 103 | Resume from 103 |

**Policy for invalid records:** if line 101 violates the schema, the pipeline must pre-decide whether to halt at 101 or route it to **quarantine/DLQ** and record the failure traceably. Never silently advance the cursor past line 101 as if it were valid. With quarantine enabled, writing the quarantined record and committing the cursor must also align per contract so audit evidence is never lost.

Assume each input has a unique `event_id` and output is a transaction table **upserted by `(source_version, event_id)`**. Re-reading rows 100–102 and upserting creates zero duplicate rows. Conversely, running raw `INSERT` into an unindexed table or executing `total += amount` on every redelivery risks doubling revenue.

## 6. Illustration with Java Collections and Stream API

This Java 17 snippet models an **immutable snapshot already loaded into a `List`**, focusing on cursor logic. It illustrates positioning and commit boundaries; a real system would read database pages, file blocks, or log partitions instead of a `List`.

Chosen contract:

- `Cursor.nextIndex` is the **index of the next uncommitted record**.
- `sourceVersion` identifies the input dataset version; running against a different snapshot must be handled as a separate work item.
- `process` is a deterministic transformation without external side effects.
- `commitBatch` guarantees outputs and cursor **are durably saved together**, verifying the stored checkpoint equals `expected` to stop two workers from committing stale regressions.
- The sink keys outputs uniquely by `(sourceVersion, eventId)` so retries never duplicate results.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class ResumeReadingExample {
    public record Row(String eventId, String region, long amountCents) {}
    public record Output(
            String sourceVersion, String eventId,
            String region, long amountCents) {}
    public record Cursor(String sourceVersion, int nextIndex) {}

    public interface CommitStore {
        // For a new job, return Cursor(sourceVersion, 0).
        Cursor load(String jobId);

        // Single transaction: verify current == expected,
        // upsert outputs keyed by (sourceVersion, eventId),
        // then replace cursor with next before committing.
        void commitBatch(
                String jobId,
                Cursor expected,
                Cursor next,
                List<Output> outputs);
    }

    public static void run(
            String jobId,
            String sourceVersion,
            List<Row> immutableSnapshot,
            int batchSize,
            CommitStore store) {

        Objects.requireNonNull(jobId);
        Objects.requireNonNull(sourceVersion);
        Objects.requireNonNull(immutableSnapshot);
        Objects.requireNonNull(store);
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }

        Cursor checkpoint = Objects.requireNonNull(store.load(jobId));
        if (!checkpoint.sourceVersion().equals(sourceVersion)) {
            throw new IllegalStateException("Snapshot version changed");
        }
        if (checkpoint.nextIndex() < 0
                || checkpoint.nextIndex() > immutableSnapshot.size()) {
            throw new IllegalStateException("Invalid checkpoint position");
        }

        for (int from = checkpoint.nextIndex();
                from < immutableSnapshot.size();) {
            int to = from + Math.min(batchSize,
                    immutableSnapshot.size() - from);
            List<Output> output = immutableSnapshot
                    .subList(from, to)
                    .stream()
                    .map(row -> new Output(
                            sourceVersion,
                            row.eventId(),
                            row.region(),
                            row.amountCents()))
                    .collect(Collectors.toList());

            Cursor next = new Cursor(sourceVersion, to);
            // Advance only on success; exceptions leave the durable
            // checkpoint unchanged in the store.
            store.commitBatch(jobId, checkpoint, next, output);
            checkpoint = next;
            from = to;
        }
    }
}
~~~

In the example, `Stream.map` converts each record into an output tagged with the source identifier; `subList(from, to)` slices the exact half-open interval `[from, to)`. Only when `commitBatch` succeeds does `nextIndex` advance. If it throws, the program halts and the next run restarts from the stored position.

**Important limitation:** `CommitStore` only specifies the **storage layer contract**, not a concrete transactional implementation. Backing it with an in-memory `HashMap` or writing cursor and output to separate files will not provide power-loss recovery as described. The snapshot must remain immutable throughout the run; for very large datasets, replace in-memory `subList` loading with a paginated reader and matching cursor.

### Example commit boundary in a database

Conceptually, each commit maps to:

~~~text
BEGIN TRANSACTION
  1. Verify current checkpoint == expected
  2. UPSERT each output keyed by (source_version, event_id)
  3. UPDATE checkpoint = new nextIndex for job_id, source_version
COMMIT TRANSACTION
~~~

If a checkpoint conflict occurs because two workers run the same job, the transaction must reject it or require the worker to reload state and resume from the current position. Upserts and checkpoint updates belong in **the same transactional store** to achieve the illustrated atomicity. When outputs reside elsewhere, design explicit guarantees—typically idempotent outputs paired with post-write progress confirmation.

## 7. Streaming: Offsets, Time Windows, and State

In streaming, data arrives continuously; there is rarely a "finished reading everything" milestone. Consumers must track per-partition progress and **checkpoint active state**:

1. Read events with key and offset.
2. Update state such as latest orders, dedup key sets, window counts, or pending join sides.
3. On checkpoint completion, record the offsets included in that state.
4. On restart, restore **the exact matching checkpoint** of both state and source position, then resume reading.

For instance, an **event-time** delivery window may hold an order awaiting its delivery event. Saving only the source offset without state loses pending orders after restart. Saving only state while reverting to a much older offset can double-count an order.

**Watermarks** track progress in event time and drive late-event handling. A watermark is **not** a Kafka offset; the two serve distinct purposes. When late events are accepted, the pipeline may have to emit updates to previously published results according to versioning and correction rules.

### Consumer position differs from committed marker

A consumer might `poll` up to offset 110 in RAM while its committed offset stands at 104. If the process crashes, it restarts at the committed offset and may **re-read** events 104–109. In Kafka, the committed offset typically denotes the **offset of the next record** to process, not simply the latest offset returned by `poll`.

Within a batch, asynchronously processed events may finish out of order. If offset 101 is still running while 102 finishes, do not commit `nextOffset=103` as if 101 were also complete. Safe progress must reflect a **contiguous prefix of successfully processed and written offsets**, or explicitly persist enough state to replay incomplete gaps.

## 8. Distributed Processing and Concurrency Control

With multiple workers, each worker owns a slice of the source. The contract must define:

- **Read ownership:** which partitions or key ranges belong to which worker, under which epoch/generation; during rebalances, prevent two workers from concurrently committing over stale checkpoints.
- **Per-partition checkpoints:** each partition tracks its own position. For aggregations requiring global state, checkpoints must capture a **consistent snapshot** of sources and state across tasks, typically via engine checkpoint barriers.
- **Concurrent contention:** perform conditional checkpoint updates via versions or fencing tokens so an old worker cannot overwrite progress after losing partition ownership.
- **Side effects:** commit outputs via keys, transactions, or idempotency. Retries and rebalances must never double business effects.
- **Join completeness:** if a job joins two sources, recover progress and state for both compatibly. Restoring source A's cursor alongside incompatible source B state can skew results.

Changing partition counts, arrival order, or parallelism can alter execution order while preserving business results **if** filtering, joining, and aggregation rules are well-defined. With floating-point numbers, parallel addition order can introduce minor rounding variance; with integer counts, require exact equality. Read positions enable recovery, while **output equivalence** must be defined by the output contract.

## 9. Error Handling, Load Control, and Checkpoint Durability

Common scenarios:

| Situation | Appropriate action |
| --- | --- |
| Transient network read error | Retry with backoff; leave committed checkpoint unchanged |
| Processing error before write | Halt batch or route record to error branch; do not commit position until policy completes |
| Permanent bad record (*poison pill*) | Bounded retry, quarantine/DLQ with ID, reason, position, and trace; skip only if contract permits |
| Output written, cursor save failed | Re-read batch on restart; rely on idempotent sink or transactions |
| Current cursor no longer valid | Detect expired version/offset/token; never jump to an arbitrary position |
| File modified/truncated/rotated | Verify file ID and version; transition cleanly or initiate new source version |
| Consumer lag rising due to slow sink | Throttle reads, bound in-flight batches, apply backpressure |
| Corrupted or failed checkpoint | Do not guess new position; recover backup checkpoint or replay from retained source history |

**Frequent checkpoints** shrink the replay window, yet checkpointing every single event can cripple throughput; infrequent checkpoints inflate replay work. Tune frequency based on acceptable latency, state write cost, data volume, and replay feasibility. When buffering, never equate "placed in buffer" with "successfully processed."

In aggregating pipelines, state and cursors must obey the same durability rules. Never advance a cursor simply because `groupBy` returned an in-memory map. For quarantined records, also verify that DLQ writes completed durably with enough context for later reprocessing.

## 10. Observing and Verifying Resumability

Every run needs metadata explaining how far reading and commitments progressed:

| Field/metric | Meaning |
| --- | --- |
| `source_id`, `source_version` | Immutable identifier of the source or source cut |
| `partition_id` | Corresponding partition, if applicable |
| `read_position` | Position currently read or buffered by the reader |
| `committed_next_position` | Next position durably recorded as safe |
| `checkpoint_id`, `state_version` | Links source position with processing state |
| `run_id`, `attempt_id` | Distinguishes logical runs from retry attempts |
| `input_count`, `success_count`, `quarantine_count` | Reconciles input record counts and dispositions |
| `output_commit_id` | Proves which output version was published |
| `lag`, `retry_count`, `checkpoint_duration` | Tracks pressure and recovery overhead |

Never confuse `read_position` with `committed_next_position` on dashboards. If the reader is at position 2,000 while checkpointing sits at 1,850, items from 1,850 onward may need replay after a restart.

Measurable test criteria:

1. **Crash before output:** kill mid-processing; restart from old marker; zero lost records.
2. **Crash after output, before checkpoint:** re-read batch; final output contains no duplicate rows or doubled sums.
3. **Crash mid-transaction:** after restart, only complete committed state is visible.
4. **Source mutation:** same path with different checksum/version; program refuses stale cursor.
5. **Multi-partition:** restart or rebalance preserves each partition's cursor with no gaps or cross-partition mix-ups.
6. **Bad record:** never "skip over" an unhandled record against contract; DLQ reconciled.
7. **Streaming windows:** checkpoint restores accurate state, watermark, and source position; results match within permitted corrections.
8. **Backpressure:** when downstream slows, reader throttles fetching; committed checkpoints stay valid.
9. **Two workers racing on checkpoint:** version/fencing checks block stale worker from overwriting newer progress.
10. **Full snapshot rerun:** results match a single clean run under business keys and rounding rules.

A vital invariant: **a committed checkpoint never advances ahead of data that the system can prove was either successfully written or handled per error policy**. Furthermore, within each partition, checkpoints must never regress due to a fenced worker.

## 11. Practice Exercise: Choosing the Right Recovery Point

A job processes 3 events at indices **20, 21, 22**, starting from checkpoint `nextIndex = 20`. It computes all three events, and the sink successfully upserts all three outputs by `event_id`, yet the application crashes **before** persisting checkpoint `nextIndex = 23`.

**Question 1:** Which index does it restart from? — **20**, because that is the last durable checkpoint; never assume 23 merely because memory finished processing.

**Question 2:** How many extra output rows appear on rerun? — **0 duplicate rows**, provided upserts use a stable key and processing is deterministic. Unconditional appends risk adding 3 extra rows and violating the contract.

**Question 3:** If the job persisted checkpoint 23 **before** writing output and then crashed, what could be lost? — All three results (20–22) might remain unwritten yet be skipped on restart; this is data loss.

**Question 4:** If this were Kafka with two partitions where partition 0 committed next offset 23 and partition 1 committed 11, should 23 be used for both? — **No**. Each partition owns its own offset and must recover from its respective position.

**Question 5:** If one event in the batch is invalid, may the checkpoint advance to 23? — Only if policy allows completed error handling, e.g., durably writing the bad record to quarantine and accounting for it in reconciliation counts. If the error remains unhandled, progress covering that record must not be committed.

Before implementing a reader, the team should align on **what the position marker represents, which source version it binds to, when it commits, what state must be checkpointed with it, and how outputs tolerate retries**. Once those rules are explicit, pipelines can recover across failures in batch, streaming, or distributed execution while keeping business results accurate.
