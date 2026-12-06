# Determining Progress Markers by Version, Position, or Time

## 1. Incremental Processing Needs a Meaningful Marker

In the **DATA_PROCESSING** module, a pipeline reads and normalizes data, filters, transforms, joins, groups, and aggregates using Java Collections, the Stream API, or batch, streaming, and distributed platforms. When data is continuously appended and updated, re-reading the entire source is not always practical. **Incremental processing** finds changes since the last confirmed run, applies them to prior state/results, and saves a new progress marker.

For example, an order system has 2 million records. After last night's report run, today sees 500 new orders, 30 amount edits, and 5 cancellations. The pipeline needs to process these **535 changes** without necessarily re-reading 2 million rows. However, to ensure correct results, you must answer:

1. Which changes have been **safely published** to the output?
2. Which changes appeared **after the saved marker** and need to be read next?
3. Is the marker a **version**, **position**, or **time**; who assigns it and guarantees its order?
4. If a job fails, the source keeps changing, or events arrive late, could the marker skip or double-process records?
5. If an order is updated or cancelled, does the pipeline **adjust old results** or merely append another row?

A **progress marker** is not just a number to log. It is part of the **processing contract** among source, processor, intermediate state, sink, and recovery mechanisms.

This lesson analyzes three common marker types — **version, position, and time** — and how to decide which is reliable enough for each problem.

## 2. Distinguishing Read Position, Processed Position, and Committed Progress

An event may be pulled from the source by a reader while still in a queue; a worker may finish transforming it before writing to the sink; the sink may succeed while the checkpoint still sits at the old marker.

| Concept | Meaning | Safe to skip data immediately after restart? |
| --- | --- | --- |
| **Read position** | Most recent position read or buffered by the reader | **No**; data may not be processed/written yet |
| **Processed position** | Portion that has passed validation/transformation logic | **Insufficient** if output/state is not durable |
| **Committed progress** | Source marker confirmed per contract along with corresponding results/state | **Conditionally**: must restore consistently |
| **Batch upper bound / high-water mark** | Upper limit of the change set considered in one run | **Not synonymous** with finished processing marker |
| **Checkpoint** | Durable record containing source marker and state/metadata needed for recovery | Reliable only when properly linked to source and sink versions |

A simple convention for a source with monotonically increasing integer sequences:

> `lastCommittedSequence = 103` means **all changes with sequence ≤ 103 within the source scope have been resolved and committed**; the next run considers only sequences **> 103**.

Another API might use `nextOffset = 104`, meaning record 104 is the **next uncommitted record**. Both conventions work, but never mix **last processed** with **next to read**. Document the field name, open/closed bounds, partition scope, and marker origin explicitly.

~~~mermaid
flowchart LR
    A["Committed checkpoint L"] --> B["Pin read bound H"]
    B --> C["Read changes (L, H]"]
    C --> D["Validate / normalize / dedup"]
    D --> E["Apply changes and write sink"]
    E --> F["Commit checkpoint up to completed marker"]
    F --> G["Read next batch"]
    D --> X["Failure before commit"]
    E --> X
    X --> A
~~~

When a batch fails before commit, it may need to be re-read. To avoid duplicate outputs or state regression, you must have **idempotent outputs**, **conditional versioned application**, or a **transaction** between output and checkpoint within the scope the system actually supports.

## 3. Choosing Version-Based Markers

A **version marker** is usually a modification sequence number or version issued by the source. You must distinguish at least three types:

| Version type | Example | Usable scope |
| --- | --- | --- |
| **Single-entity** version | `orderId=DH01, revision=7` | Select the latest state for **DH01 itself**; does not necessarily measure global source progress |
| **Change stream / transaction** version | `commitSequence=10583` or LSN | Usable as a source progress marker if ordering, retention, and consistent semantics hold |
| **Schema/rule/snapshot** version | `schema=v3`, `snapshot=2026-W47` | Identifies data interpretation or slice; **does not replace** per-change read markers |

### 3.1. Per-Entity Versions Are Not a Global Progress Marker

Suppose a source contains these changes:

| Appearance position | Entity | Revision |
| ---: | --- | ---: |
| 101 | DH01 | 10 |
| 102 | DH02 | 1 |
| 103 | DH01 | 11 |

If you store `lastRevision = 10` for the **whole system** and next time query `revision > 10`, the update `DH02 revision 1` would be skipped even though it is newer in source position. Revisions of different entities generally **do not compare as a global clock**.

The right approach is:

- Store `maxRevision` **per orderId** to resolve newer vs. older events when updating state; and
- Store **a separate source cursor** (e.g., commit sequence, log offset) to track how far you have read.

Some sources emit a monotonic **global commit sequence**; when contractually guaranteed, it can act as a global marker. Verify that the number truly reflects **transaction publication order**, not merely a number allocated before commit that could appear late.

### 3.2. Handling Higher, Equal, and Lower Versions

Given current state `version = 7` for DH01:

- Receive `version = 8`: apply the new record (including edits or tombstones if present).
- Receive `version = 7` with identical payload: likely a **redelivery**; keep existing state.
- Receive `version = 7` with a different payload: **same-version conflict**; alert/quarantine per contract.
- Receive `version = 6`: stale event arriving late; do not overwrite version 7.

This prevents **state regression** when events arrive out of order, though it does not mean the reader has traversed all changes at the source. To resume after a crash, you still need an appropriate source commit marker.

**Tombstone/delete:** the highest version may represent deleting an entity. Filtering out tombstones before version selection causes old state to "resurrect." For current-state reports, select the authoritative version first, then decide whether the entity should be displayed/summed.

## 4. Choosing Position-Based Markers

A **position marker** represents where processing stands in an ordered source. It fits best when the source has a **durable change log**.

| Source | Position form | Conditions to verify |
| --- | --- | --- |
| Immutable files | `fileVersion + byteOffset` or record index | File is never overwritten; offset aligns with record boundaries/encoding |
| Files in a manifest | `manifestVersion, fileId, offset` | File list and ordering are stable; older files remain accessible |
| Kafka/partitioned log | `topic, partition, nextOffset` | Each partition has its own cursor; offset has not expired retention |
| Database CDC | `LSN / binlog position / resume token` | Source preserves change history and transaction semantics |
| Cursor-based API | `nextPageToken` or continuation token | Token still valid; same filters, permissions, and data slice version |
| Append-only change table | Increasing `commitSequence` | No backdated records generated behind the pinned marker |

**Position does not mean business time.** A correction made at 09:00 might be written to the log at 09:30, placing it after an event that occurred at 09:20. If the goal is receiving **every change** since the last run, the log's commit position is usually more reliable than event time — provided retention and change emission mechanisms are sound.

### 4.1. No Single Offset Covers Multiple Partitions

Kafka maintains offsets **per partition**. Example committed marker:

~~~yaml
source: orders-events
topic_version: "orders-v2"
next_offsets:
  partition_0: 120
  partition_1: 87
  partition_2: 206
~~~

This means partition 0 will resume from offset 120, partition 1 from 87, and partition 2 from 206 per Kafka semantics. Do not use `max(120,87,206)` as the offset for all partitions. Rebalancing, worker scaling, or changing partition counts requires managing ownership and migrating checkpoints appropriately; never apply one partition's cursor to another.

### 4.2. Failures That Invalidate a Position

- **Expired offset retention:** the log deleted unread segments; never jump blindly to the latest offset and claim complete processing.
- **Truncated or overwritten file:** same path, different content; old offsets point into different data.
- **Rebuilt source:** sequences may restart at 1; you need a `sourceGeneration`/snapshot identifier so 1 is not treated as older than 500 from the previous generation.
- **Expired API token:** you must have a plan to re-snapshot or re-sync; never guess a new token.
- **Asynchronous batch reading:** if position 105 is unfinished while 106 finishes, do not commit a marker covering 105 unless the checkpoint holds enough state to resolve the missing item per contract.

Position enables **resuming reads**, while **business completeness** depends on source quality, change application logic, and checkpoint consistency.

## 5. Choosing Time-Based Markers

Time is a familiar progress marker when no reliable change log or API cursor exists, such as querying a database by `updated_at`. However, a timestamp can carry many different meanings.

| Time field | What does it represent? | Suitable as a sync cursor? |
| --- | --- | --- |
| `event_time` | When the business event occurred | **Not sufficient alone**: events can arrive late |
| `created_at` | When the entity was created | Only finds newly created rows; usually misses updates/deletes |
| `updated_at` | When the source recorded an update | Conditional: requires clock, commit, precision, and update policies |
| `ingested_at` | When an ingestion system received the data | Suitable within the ingestion scope if assigned consistently and in order |
| `processed_at` | When the job processed it | Does not identify which records **changed at the source** |
| **Event-time watermark** | Estimated progress in event time in streaming | Used for windows/late events, **does not replace** source checkpoints |

### 5.1. Saving Only a Timestamp Drops Tie-Timestamp Records

Suppose three records share `updated_at = 2026-11-29T09:00:00Z`:

| updated_at (UTC) | orderId | amount |
| --- | --- | ---: |
| 09:00:00 | DH01 | 100 |
| 09:00:00 | DH02 | 200 |
| 09:00:00 | DH03 | 300 |

If the job processes only DH01 and saves timestamp `09:00:00`, the next query `updated_at > '09:00:00'` will **miss DH02 and DH03**. Switching to `>=` re-reads records, which causes duplicate results without deduplication/idempotency; moreover, it still fails to paginate cleanly when many rows share the same timestamp.

When the source supports it, an **ordered composite cursor** can be used:

\[
K=(updatedAt,\ id)\quad\text{sorted ascending by both components}
\]

After finishing `(09:00:00, DH01)`, the next batch reads keys **greater** than it lexicographically. With the same timestamp, DH02 and DH03 are still picked up.

~~~sql
SELECT order_id, updated_at, amount_dong
FROM orders
WHERE (updated_at > :last_updated_at)
   OR (updated_at = :last_updated_at
       AND order_id > :last_order_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT 100;
~~~

**Critical limitation:** this works only if changes that must be detected **cannot be published late with a sort key less than or equal to the checkpoint**. For instance, a transaction creates DH00 with `updated_at = 09:00:00` but commits **after** the job saved `(09:00:00,DH01)`; the next query `K > checkpoint` will miss DH00. A composite key resolves **timestamp ties within an observed order**; it does not establish global commit order if the source lacks that guarantee.

Furthermore, `(updated_at, order_id)` on a **current-state** table usually does not store every edit. If an order updates twice between runs, the job may see only the final version. That can suffice for **syncing latest-state snapshots**, but not for **counting state transitions** or reconstructing full event history.

### 5.2. Workarounds When Timestamps Are Insufficiently Reliable

- **Prefer CDC/change logs** when you need every change, deletes, and authoritative commit order.
- **Use consistent snapshots** and a pinned upper bound if the source can provide an immutable slice during reads.
- **Use an overlap/lookback window**, e.g., re-reading the last 10 minutes combined with upsert/dedup; this **mitigates risk** when lag is bounded, not an absolute guarantee if data arrives later than the lookback.
- **Detect gaps and reconcile periodically** against full snapshots to uncover missed or drifted data.
- **Do not use worker machine clocks** as a marker of "received all changes up to here," unless the source guarantees synchronized clocks and corresponding commit times.

### 5.3. Event-Time Watermarks Are Not Checkpoints

In streaming, a watermark `W = 09:00` can judge that data before 09:00 has mostly arrived, serving **window closure** or late-event policies. Watermarks are usually an **estimate of event-time progress**, dependent on the engine and out-of-order policy, and do not guarantee every event before 09:00 has been durably processed and written to the sink.

A system may simultaneously have:

~~~text
Kafka committed next offset: 1230
Event-time watermark: 2026-11-29T09:00:00Z
Processing time:       2026-11-29T09:07:15Z
~~~

These three values answer **three different questions**: where to resume reading, which time windows are considered advancing, and what wall-clock time the machine is running at. Never use watermarks instead of offsets after restart.

## 6. Pinning an Upper Bound (High-Water Mark) for an Incremental Batch

With an **append-only source having increasing, published commit sequences**, a batch run can process changes satisfying:

\[
L < sequence \le H
\]

Where:

- **L** is the last durably committed marker at the start of the run.
- **H** is the **pinned upper bound** taken at a consistent source cut.
- The checkpoint advances **gradually per completed batch**, rather than jumping straight to H merely because H was chosen.

For example, `L=100`, `H=108`, and the job processes in three batches:

| Batch | Changes processed | Checkpoint before | Checkpoint after commit |
| --- | --- | ---: | ---: |
| 1 | 101, 102, 103 | 100 | 103 |
| 2 | 104, 105, 106 | 103 | 106 |
| 3 | 107, 108 | 106 | 108 |

If the job crashes after batch 1, restarting from `sequence > 103` (or after the appropriate checkpoint) ensures changes 104–108 are **not skipped**. If batch 2 wrote to the sink without saving the checkpoint, changes 104–106 may be redelivered; an idempotent sink or transaction is required.

### 6.1. Why Pin H?

If a job continuously queries the "latest" edge of a mutating source, the batch may never terminate, making scope reconciliation difficult and preventing snapshot-consistent reports. Pinning H defines **which change set this run owns**; changes arriving after H belong to the next run.

One key requirement: H must come from a **source with appropriate consistency**. Reading `MAX(sequence)` at one moment and then querying a table that permits updates/deletes or out-of-order transaction commits does not automatically guarantee all changes in the range are visible. CDC commit positions or snapshot transactions with proper isolation levels are usually more dependable.

### 6.2. When Can the Checkpoint Advance?

Advance the marker only after:

1. Every event in the range is **parsed/validated**, processed, or routed to quarantine with an auditable trail.
2. Transformations, joins, state updates, or aggregate contributions have completed per contract.
3. Corresponding outputs have been written **safely**, or the engine's transaction/checkpoint mechanism guarantees consistent recovery.
4. The new marker and state/sink info are committed as designed.

**Do not** advance the marker merely because the reader finished fetching or a queue accepted the batch. If a record is invalid, the system must either halt there or durably record it to a DLQ/quarantine before proceeding; never silently drop it and mark it processed.

## 7. Java 17 Example: Progress by Commit Sequence and Entity Version

This example illustrates an **immutable change log** where each row has a unique `sourceSequence` increasing in commit order. Each order also has a `revision` increasing **per order**. Thus:

- `sourceSequence` is the **incremental read marker**, used to fetch the next changes.
- `revision` is the **entity state selection marker**, preventing stale updates from overwriting newer state.
- `Checkpoint.lastSequence` is the **last committed position**; the next run reads records with higher sequences.
- `Store.commitBatch` must bind order state updates and the checkpoint in **one transaction** per contract. The in-memory implementation below only **simulates** atomic operations inside one JVM and is not crash-durable.

Sample data:

| sourceSequence | orderId | revision | amountCents | deleted | Description |
| ---: | --- | ---: | ---: | --- | --- |
| 101 | DH01 | 1 | 10000 | false | Create order |
| 102 | DH02 | 1 | 20000 | false | Create another order |
| 103 | DH01 | 3 | 13000 | false | Newer update |
| 104 | DH01 | 2 | 12000 | false | Older update arriving late |
| 105 | DH02 | 2 | 20000 | true | Delete DH02 |
| 106 | DH03 | 1 | 7000 | false | Create DH03 |

The final target state after applying all changes is **DH01 revision 3 = 13000**, **DH02 deleted**, **DH03 revision 1 = 7000**. The sum over active orders is **20000 cents**, not the sum of all six changelog lines.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class IncrementalProgressExample {
    private IncrementalProgressExample() {}

    public record Change(
            long sourceSequence,
            String orderId,
            long revision,
            long amountCents,
            boolean deleted) {}

    public record Current(
            long revision,
            long amountCents,
            boolean deleted) {}

    // Convention: lastSequence is the last processed and committed sequence.
    public record Checkpoint(String sourceId, long lastSequence) {}

    public interface Store {
        Checkpoint load();

        // In a real system: a single transaction checks expected, applies
        // the batch to the state table, and writes next checkpoint together.
        void commitBatch(
                Checkpoint expected,
                Checkpoint next,
                List<Change> changes);

        Map<String, Current> snapshot();
    }

    public static final class MemoryStore implements Store {
        private Checkpoint checkpoint;
        private Map<String, Current> state = Map.of();

        public MemoryStore(String sourceId, long initialSequence) {
            this.checkpoint = new Checkpoint(
                    Objects.requireNonNull(sourceId), initialSequence);
        }

        @Override
        public synchronized Checkpoint load() {
            return checkpoint;
        }

        @Override
        public synchronized void commitBatch(
                Checkpoint expected,
                Checkpoint next,
                List<Change> batch) {

            if (!checkpoint.equals(expected)
                    || !next.sourceId().equals(expected.sourceId())
                    || next.lastSequence() < expected.lastSequence()) {
                throw new IllegalStateException(
                        "Stale or invalid checkpoint");
            }

            Map<String, Current> staged = new HashMap<>(state);
            long prevSequence = expected.lastSequence();

            for (Change change : batch) {
                if (change.sourceSequence() <= prevSequence
                        || change.sourceSequence() > next.lastSequence()) {
                    throw new IllegalArgumentException(
                            "Unexpected source sequence");
                }
                prevSequence = change.sourceSequence();

                Current incoming = new Current(
                        change.revision(),
                        change.amountCents(),
                        change.deleted());
                staged.compute(change.orderId(), (key, old) -> {
                    if (old == null
                            || incoming.revision() > old.revision()) {
                        return incoming;
                    }
                    if (incoming.revision() == old.revision()
                            && !incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision: " + key);
                    }
                    return old; // Stale or same-version retry.
                });
            }

            if (batch.isEmpty()
                    || prevSequence != next.lastSequence()) {
                throw new IllegalArgumentException(
                        "Checkpoint does not cover batch end");
            }

            // Snapshot and checkpoint swap together under one JVM lock;
            // still NOT a durable transaction across power loss.
            state = Map.copyOf(staged);
            checkpoint = next;
        }

        @Override
        public synchronized Map<String, Current> snapshot() {
            return state;
        }
    }

    private static void validateSource(List<Change> source) {
        long previous = 0L;
        for (Change c : source) {
            Objects.requireNonNull(c, "change");
            if (c.sourceSequence() <= previous
                    || c.revision() <= 0
                    || c.orderId() == null
                    || c.orderId().isBlank()
                    || c.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid or unordered source: " + c);
            }
            previous = c.sourceSequence();
        }
    }

    public static void applyIncrementally(
            String sourceId,
            List<Change> immutableSource,
            int batchSize,
            Store store) {

        Objects.requireNonNull(sourceId);
        Objects.requireNonNull(immutableSource);
        Objects.requireNonNull(store);
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }
        validateSource(immutableSource);

        Checkpoint current = store.load();
        if (!sourceId.equals(current.sourceId())) {
            throw new IllegalStateException("Source generation changed");
        }

        // Upper bound H of the immutable slice, pinned once for this run.
        long highWater = immutableSource.isEmpty()
                ? current.lastSequence()
                : immutableSource.get(immutableSource.size() - 1)
                        .sourceSequence();

        while (true) {
            long lower = current.lastSequence();
            List<Change> batch = immutableSource.stream()
                    .filter(c -> c.sourceSequence() > lower
                            && c.sourceSequence() <= highWater)
                    .limit(batchSize)
                    .collect(Collectors.toList());

            if (batch.isEmpty()) return;

            long lastInBatch =
                    batch.get(batch.size() - 1).sourceSequence();
            Checkpoint next = new Checkpoint(sourceId, lastInBatch);

            store.commitBatch(current, next, batch);
            current = next;
        }
    }

    public static void main(String[] args) {
        List<Change> log = List.of(
                new Change(101, "DH01", 1, 10000, false),
                new Change(102, "DH02", 1, 20000, false),
                new Change(103, "DH01", 3, 13000, false),
                new Change(104, "DH01", 2, 12000, false),
                new Change(105, "DH02", 2, 20000, true),
                new Change(106, "DH03", 1, 7000, false));

        Store store = new MemoryStore("orders-log-generation-1", 100L);
        applyIncrementally(
                "orders-log-generation-1", log, 2, store);

        // Rerun same snapshot: no new changes to apply.
        applyIncrementally(
                "orders-log-generation-1", log, 2, store);

        Map<String, Current> result = store.snapshot();
        System.out.println(store.load()); // lastSequence=106
        System.out.println(result.get("DH01")); // revision=3
        System.out.println(result.get("DH02").deleted()); // true

        long activeTotal = result.values().stream()
                .filter(value -> !value.deleted())
                .mapToLong(Current::amountCents)
                .reduce(0L, Math::addExact);
        System.out.println(activeTotal); // 20000
    }
}
~~~

### 7.1. Key Points to Read Carefully in the Example

**First**, `sourceSequence` and `revision` **solve two distinct problems**. The change with `sequence = 104` arrives after `sequence = 103`, yet because its `revision = 2` is lower than the stored revision 3, it cannot overwrite DH01.

**Second**, `batchSize = 2` splits the source into three commits: sequences 101–102, 103–104, and 105–106. The marker advances only after each successful `commitBatch`. If a batch fails before commit, the checkpoint remains at the prior batch.

**Third**, `MemoryStore` uses a `synchronized` lock to stage and swap the map/checkpoint simultaneously within **a single process's memory**. This illustrates logical atomicity, **not** durability across power loss or multiple processes sharing storage. Production requires real transactions on durable storage, or idempotent sinks + supported engine checkpoint/state.

**Fourth**, the example method finds batches by scanning the entire `List` each iteration. That choice keeps the demo code short and clear, **not** an optimal access pattern for large sources. Against real change logs or databases, query via index/cursor and read only the next page.

**Fifth**, the sample data has no multi-tenancy. If `orderId` is unique only per tenant, the state key must become `(tenantId, orderId)`; never merge every tenant's DH01 into a single record.

**Sixth**, the code assumes `sourceSequence` represents changes **published in authoritative order**. If sequences are allocated before commit such that an older transaction can appear late after the checkpoint has passed it, the source fails that assumption; use a CDC commit position or an appropriate snapshot instead.

## 8. SQL: Reading Incrementally from a Change Log or Current Table?

### 8.1. An Append-Only Change Log Is More Reliable When History Matters

Suppose table `order_changes` holds all committed changes with `commit_seq` increasing in publication order:

~~~sql
SELECT commit_seq, order_id, revision, amount_cents, deleted
FROM order_changes
WHERE commit_seq > :last_committed_seq
  AND commit_seq <= :high_water_seq
ORDER BY commit_seq ASC
LIMIT :batch_size;
~~~

After processing the rows in the batch, you can store `last_committed_seq` as the `commit_seq` of the **last completed row**. When a batch filters out a record due to business rules, that row must still be marked **resolved** before the marker passes it; an unhandled failed record must never be hidden behind an advanced marker.

Conceptually, if output/state and checkpoint live in the same transactional database:

~~~text
BEGIN TRANSACTION
  Verify current checkpoint == expected
  Apply INSERT/UPDATE/DELETE by authoritative key and revision
  Write marker last_committed_seq = last_sequence_in_batch
COMMIT TRANSACTION
~~~

When source and sink reside in separate systems, no shared transaction exists by default. You need idempotent outputs, engine-supported transactions, outbox patterns, or an appropriate custom commit protocol.

### 8.2. Current-State Table via `updated_at`

When only a current `orders` table exists, polling `updated_at` can sync **final state** under specific constraints:

~~~sql
SELECT order_id, updated_at, amount_cents, status
FROM orders
WHERE updated_at > :last_time
   OR (updated_at = :last_time AND order_id > :last_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT :batch_size;
~~~

Verify that:

- Every update reliably advances `updated_at`, without backdating timestamps while expecting detection.
- There is a snapshot/upper-bound mechanism or publication-order guarantee so no new row appears with a sort key **smaller than the saved checkpoint**.
- **Hard deletes** leave no row to query; you need tombstones, soft deletes, or a change log.
- If the same order changes multiple times between polls, this is **state-image synchronization** and cannot reconstruct all intermediate events.
- The composite key `(updated_at, order_id)` is meaningful only under consistent timezone, precision, and collation.
- If the cursor is lost/invalidated, you must re-snapshot and reconcile rather than arbitrarily picking the current timestamp.

## 9. How Batch, Streaming, and Distributed Systems Use Markers

### 9.1. Scheduled Batch

An hourly job typically has:

1. Previous committed marker `L` and source/snapshot identifier.
2. Newly pinned upper bound `H` from the source.
3. The change set in `(L, H]`.
4. Fact/dimension state and results computed from prior runs.
5. Row count, version count, and error checks for the run.
6. New committed marker after the sink completes.

If the source provides a global change sequence, each run is **self-contained and easy to reconcile**. If querying by time while source clocks drift, a one-hour wall-clock schedule **does not automatically** ensure all updates land in the right batch. You need an authoritative source marker or overlap/backfill mechanisms.

**Avoid conflating schedule run time with progress:** a job running at 10:00 does not imply it processed every change occurring before 10:00, especially when data crosses multiple services with latency.

### 9.2. Streaming and Time Windows

In streaming, offsets/LSNs advance continuously; checkpoints combine source position with:

- `eventId` deduplication state.
- Current revision/state per `orderId`.
- Totals/counts per `(region, window)`.
- Pending join data from two streams awaiting matches.
- Watermarks, schema/rule versions, and emitted results.

An event arriving late in **event time** can still carry a **new source offset**. The pipeline reads it by offset, then uses its timestamp and window policy to update, drop per contract, or emit a correction. Do not use watermarks to "skip old offsets," and do not use offsets to infer that all windows before a timestamp are complete.

When a stream is unbounded, there is no **global lifetime H**; each checkpoint or micro-batch has its own engine-managed source boundary.

### 9.3. Distributed Multi-Partition and Multi-Source

A checkpoint in a distributed system is typically a **position vector**:

\[
P=(p_0,p_1,\dots,p_{n-1})
\]

Each `p_i` tracks progress for partition `i`. You must record the right **generation/epoch** during rebalances so stale workers cannot overwrite newer checkpoints. If stateful joins span two streams, both sources and state must recover at a **consistent cut**; pairing a new source checkpoint with stale state can drop or duplicate contributions.

When some partitions lag in event time, overall event-time progress of an aggregation may depend on the watermarks of all relevant sources/partitions. However, that is an **event-time progress rule**, distinct from source offsets needed for recovery.

### 9.4. Backpressure and Source Retention

If downstream lags behind the source, backlog and source lag grow. Markers must advance only when the corresponding data is processed and committed; **advancing checkpoints to make a lag dashboard look green** causes data loss. Bound buffers/queues, throttle reads, and ensure **source retention is long enough** for expected delays and replays.

If log retention expires before the job catches up, exact recovery from the checkpoint alone is impossible. You need a procedure to reload a fresh snapshot and reconcile against current results or a backup source.

## 10. Progress Markers and Incremental Calculations Are Not the Same

Having the right read marker is not enough to update results properly. Suppose order DH01's amount changes from 10000 to 13000 cents:

- If the report tracks **current-state revenue**, compute `sum = sum - 10000 + 13000`; order count stays unchanged.
- If the report tracks the **sum of immutable transaction events**, add each event once by `eventId`; do not retract automatically.
- If DH01 is deleted/cancelled and leaves the valid set, you must **retract** its old contribution from its group.
- If DH01 changes region from HCM to HN, subtract from HCM and add to HN, preserving the exact grain and group key.
- If an event replays due to a pre-checkpoint failure, avoid adding it to the total a second time.

**The cursor determines what source slice to read**, whereas the **change-application contract determines how business results transform**. Syncing current state, summing event logs, and window aggregation are three distinct problems even when sharing the same source position.

Furthermore, joining a versioned reference table can alter rerun results if dimensions update. Pin reference tables by effective time, source snapshot, or appropriate rule version to guarantee **equivalent results**.

## 11. Observability, Metadata Storage, and Alerting

A useful checkpoint record might contain:

~~~yaml
source:
  id: orders-change-log
  generation: generation-1
  partition: 0
progress:
  marker_kind: committed_sequence
  convention: last_fully_committed
  last_sequence: 106
  batch_high_water: 108
  checkpoint_version: 5
processing:
  state_version: order-current-v2
  rule_version: incremental-orders-v3
  output_commit_id: commit-106
  processed_changes: 6
  quarantined_changes: 0
~~~

This is a **conceptual example**, not a mandatory format for any engine. `last_sequence = 106` means **committed through 106**; `batch_high_water = 108` is merely the planned bound of the active run, not that 107–108 are done.

Metrics and traces to track:

| Metric | Question answered |
| --- | --- |
| `committed_position` per partition | Where is true safe progress? |
| `read_position` | How far has the reader fetched; is there a gap to commit? |
| `source_head_position` / `lag` | How many changes remain unprocessed? |
| `checkpoint_age` / `checkpoint_duration` | When was state last durably saved? |
| `retry_count` / `replayed_count` | How many times has reprocessing occurred? |
| `duplicate_event_count` | How many redeliveries were detected? |
| `stale_version_count` / `version_conflict_count` | Are there stale events or revision conflicts? |
| `quarantine_count` | How many bad records were handled per policy? |
| `source_generation_mismatch` | Does the checkpoint belong to the current source generation? |
| `timestamp_lag` / `late_update_count` | Does late data exceed overlap/retention windows? |
| `active_entity_count` / `aggregate_reconciliation` | Does output state match the source snapshot? |

Distinguish **high lag due to a slow sink** from **logic errors blocking commits**. If the source marker stalls while the reader keeps pulling, inspect failed batches, dead-letter queues, checkpoint transactions, or a stuck partition; never manually bump the checkpoint to make charts look healthy.

## 12. Testing Progress Markers and Safety Conditions

### 12.1. Scenario Matrix

| Scenario | Expected result |
| --- | --- |
| Re-read same source snapshot and checkpoint | No new events; output unchanged |
| Job dies before sink write | Restart after old checkpoint; nothing missed |
| Sink written, checkpoint not saved | Safe replay via upsert/idempotency or transaction |
| Pinned H=108, processed up to 103 | Checkpoint is 103, **not** 108 |
| Multiple events with identical timestamp | Composite cursor breaks ties when source guarantees appropriate order |
| Late transaction with small timestamp | Recognize timestamp cursor limits; use CDC/snapshot/overlap properly |
| Per-order revision | Never use `maxRevision` as a global source checkpoint |
| Lower-revision event arrives later | Does not overwrite higher-revision state |
| Same revision, different payload | Report conflict rather than picking arbitrarily |
| New revision is a tombstone | Delete/hide entity per contract; do not resurrect old version |
| Different offsets per partition | Recover each offset individually, do not collapse to one value |
| Source resets sequence from 1 | Detect generation mismatch; do not apply old checkpoint |
| Offset/token expired retention | Stop and trigger recovery/reconciliation procedure |
| Worker partition count changes | Equivalent output by key and state |
| Invalid record mid-batch | Do not advance past marker until error is handled per contract |
| Same data split into different batch sizes | Equivalent final state and progress |
| Source updates amount/cancels/moves region | Aggregate updates by retracting old contribution + applying new |
| Events share timestamp but differ in ID | Do not drop remainder due to saving timestamp too early |

### 12.2. Invariants to Maintain

1. Committed marker **never exceeds** safely processed and published data; within a single source generation with unique sequences, markers only increase.
2. Every change in the pinned source scope is either **applied** or **resolved via a committed error branch**; never silently dropped.
3. With keyed state, a lower-revision event **never** regresses the current revision.
4. Replaying the same event causes no extra side effects when uniqueness is contracted.
5. Rerunning with the same source cut, rule version, and dimension version yields equivalent business-key results regardless of batch size or worker count.
6. Across multiple partitions, never mix offsets between partitions; restore checkpoints and state from the same cut.
7. When applying edits, post-update group sums/counts equal prior values **minus old contributions plus new contributions**.
8. Time markers are stored with timezone/precision and tie-breakers; window watermarks are never confused with source checkpoints.
9. All progress metrics tag **source ID, generation, rules, and checkpoint version** for auditability.

### 12.3. Java Test for the Example

~~~java
// Place inside a test method, alongside IncrementalProgressExample.
var source = java.util.List.of(
        new IncrementalProgressExample.Change(101, "DH01", 1, 10000, false),
        new IncrementalProgressExample.Change(102, "DH02", 1, 20000, false),
        new IncrementalProgressExample.Change(103, "DH01", 3, 13000, false),
        new IncrementalProgressExample.Change(104, "DH01", 2, 12000, false),
        new IncrementalProgressExample.Change(105, "DH02", 2, 20000, true),
        new IncrementalProgressExample.Change(106, "DH03", 1, 7000, false));

var store = new IncrementalProgressExample.MemoryStore("log-v1", 100);
IncrementalProgressExample.applyIncrementally(
        "log-v1", source, 2, store);

if (store.load().lastSequence() != 106
        || store.snapshot().get("DH01").revision() != 3
        || !store.snapshot().get("DH02").deleted()) {
    throw new AssertionError("Wrong incremental state");
}

var before = store.snapshot();
IncrementalProgressExample.applyIncrementally(
        "log-v1", source, 3, store);
if (!before.equals(store.snapshot())
        || store.load().lastSequence() != 106) {
    throw new AssertionError("Replay changed committed state");
}
~~~

This example test verifies properties only in an **in-memory simulator**. Real projects also need tests for crashes at multiple points, sink timeouts, transaction rollbacks, CDC log reconciliation, source generation changes, and multi-partition recovery on durable state stores. Never treat this unit test as proof of end-to-end distributed exactly-once semantics.

## 13. Practice Exercise: Choosing the Right Marker Type and Commit Point

A service reads an order update log by `sourceSequence`. It has checkpoint `lastCommittedSequence = 200` and pins `highWater = 205`. New data:

| sourceSequence | orderId | revision | amount |
| ---: | --- | ---: | ---: |
| 201 | DH01 | 5 | 150 |
| 202 | DH02 | 1 | 300 |
| 203 | DH01 | 4 | 140 |
| 204 | DH03 | 1 | 80 |
| 205 | DH02 | 2 | 320 |

The first batch contains 201–202. The sink applies it successfully and the checkpoint commits up to **202**. The next batch 203–204 fails before commit.

**Question 1.** From which marker should restart read? — **Sequence > 202**, not > 204 and not > 205. Upper bound 205 only scopes the active run.

**Question 2.** Event 203 has `revision = 4`, lower than DH01's stored revision 5. Should DH01 be overwritten to 140? — **No** if the contract keeps the highest revision; the event is still marked resolved so the checkpoint can advance past it.

**Question 3.** If the sink applied 203–204 but the checkpoint failed to commit, how do we avoid duplicates on replay? — Use keyed/revisioned state, an idempotent sink, or a transaction binding output with checkpoint; never rely on an in-memory "already seen" flag.

**Question 4.** Another table has only an `updated_at` column; multiple records share the same second. Is storing only the timestamp and querying `>` safe for continuing reads? — **Not safe** when multiple records share a marker. A composite cursor with a tie-breaker key resolves ties within a stable snapshot, but you must still ensure no late-committed updates carry keys below the cursor, or use CDC/overlap/reconciliation.

**Question 5.** DH01's version is already 5 while DH02 is only at version 1. Can `lastRevision = 5` serve as a system-wide checkpoint? — **No**. Per-entity revisions do not establish global source progress order.

**Question 6.** In streaming, the watermark reads 09:00 while committed source offsets stand at 2000. Do these two markers contradict each other? — **No**; offsets report committed log progress, while watermarks track event-time progress. Late events can have fresh offsets yet old event times and must be handled per policy.

Before deploying **incremental processing**, pin down **the marker issuer, comparison scope, upper/lower bound rules, stale/delete resolution, checkpoint durability, retention, and recovery plan when markers become invalid**. Markers by version, position, or time are reliable only once these conditions are verified; only then can batch, streaming, and distributed pipelines resume without dropping or duplicating business results.
