# Persisting State Snapshots for Recovery

A data processing pipeline cannot always restart from scratch after a crash. Imagine a consumer that has already read millions of sales events, normalized category codes, filtered malformed records, deduplicated redeliveries, and summed revenue per customer. If the process terminates, in-memory aggregates vanish. Restarting **without persisted state** loses results; re-reading inputs **without an aligned progress boundary** risks double-counting revenue.

A **state snapshot** is a representation of processing state at a defined logical point in time, used to resume work rather than recomputing everything from zero. To be useful, a snapshot must be **consistent**, **durably stored**, **readable**, and tied to **source progress** as well as any side effects already emitted downstream.

This lesson belongs to the **Processing State** chapter of **DATA_PROCESSING**. Its principles apply to normalization, filtering, transformation, grouping, joining, and aggregation pipelines using Java Collections and the Stream API, while connecting to batch, streaming, distributed execution, time windows, backpressure, failures, and verification. The focus is not merely writing a snapshot file, but designing **business-correct recovery boundaries**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **live working state**, **snapshots**, **checkpoints**, **savepoints**, **changelogs**, and **backups**.
2. Identify exactly what must be persisted: accumulators, deduplication keys, join/window state, timers, watermarks, and per-source progress.
3. Explain why **state and offsets/positions** must be captured on the exact same consistent boundary.
4. Save and load snapshots in Java using a versioned format, checksums, and atomic file publication where supported.
5. Design recovery, replay, sink reconciliation, and schema migration steps when software versions change.
6. Compare full snapshots, incremental snapshots, changelogs, synchronous checkpoints, and asynchronous checkpoints.
7. Build tests for crash/restart, corrupt snapshots, oversized state, late events, and worker scaling.

## 2. Which State Needs Protection?

In a DATA_PROCESSING job, **state** is data retained to influence processing of future records. Not every local variable belongs in a snapshot.

| Stage | Potential State | Consequence if Lost on Recovery |
|---|---|---|
| Pure normalization/transform | Usually no cross-record state | Recomputable if inputs and rule versions remain available |
| Deduplication | Seen `eventId` set per key/window/TTL | Redeliveries may be treated as brand-new events |
| Aggregation | `count`, `sum`, `min`, `max`, intermediate state | Lost subtotals; miscounting on replay |
| Two-stream join | Records awaiting the opposite side, key indexes | Lost valid matches or duplicated match emissions |
| Time windows | Per-window accumulators, timers, emitted-result flags | Dropped late events or erroneous re-emissions |
| Versioned reference lookup | Snapshot/version mapping or version trail | Reprocessing old data with newer mappings |
| Source reader | Offsets/sequences/cursors/checkpoint positions per partition | Re-reading too little or too much |
| Output sink | Transaction IDs, commit status, idempotency keys if needed | Duplicate writes or dropped outputs |

In Java, `HashMap` and `HashSet` hold running state in memory, yet by themselves **are not durable checkpoints**. Serialization, durable storage, and consistent versioning rules are needed to make them recoverable.

### Business-Grounded Example

A job sums revenue by category code:

```text
Read offset 0: PHONE +1,200
Read offset 1: PHONE +  800
Read offset 2: LAPTOP +2,500

In-RAM state:
  totals = {PHONE=2,000, LAPTOP=2,500}
  nextOffset = 3
```

A valid snapshot at this boundary captures **both** `totals` and `nextOffset = 3`. Upon restart, the source resumes at offset 3 rather than re-reading offset 0 and adding onto restored totals.

Saving only `totals` without the offset breaks the link between data and progress. Conversely, saving `nextOffset = 3` while state only included through offset 1 drops offset 2's revenue.

## 3. Snapshots, Checkpoints, and Related Concepts

| Concept | Role | Key Consideration |
|---|---|---|
| **State** | Data held to continue processing | May reside in RAM, local disk, or a state backend |
| **Snapshot** | Copy of state at a logical point in time | Does not by itself guarantee linkage to sources/sinks |
| **Checkpoint** | Consistent job recovery point, usually combining state and source positions | Often coordinated across operators/workers by a framework |
| **Savepoint** | Operator-triggered/managed snapshot, typically for upgrades or job migration depending on framework | Compatibility rules and lifecycle differ from automatic checkpoints |
| **Changelog / WAL** | Log of state mutations replayable from a known base | Requires ordering, replayability, and log retention policies |
| **Backup** | Data copy for long-term/disaster recovery | Not automatically a consistent processing checkpoint |

Never call an arbitrary file dumped from a `HashMap` an "exactly-once guarantee." End-to-end correctness depends on **state, sources, sinks, transactions, and progress acknowledgment**, not snapshots alone.

### What Is a Consistent Boundary?

If a job processes one partition sequentially, state after record `n` corresponds to "having consumed all records prior to `nextOffset = n + 1`." A consistent snapshot must represent **that exact same input prefix**:

```text
Input:    e0 ---> e1 ---> e2 ---> e3 ---> e4
                          |
                     SNAPSHOT C1

Snapshot C1:
  state includes e0, e1, e2
  nextOffset = 3
```

When workers use multiple threads or sources, you cannot snapshot the map and read the offset at two arbitrary instants. For instance, thread A updates totals while thread B reads the offset and writes a file: the snapshot could hold e3's sum alongside offset 3. After recovery, e3 re-executes and gets counted twice.

## 4. Data Required in a Recoverable Snapshot

A useful snapshot schema should describe:

| Field or Group | Example | Purpose |
|---|---|---|
| `formatVersion` | 1 | Controls decoding and format upgrades |
| `jobId` / `operatorId` | `sales-aggregate / category-sum` | Prevents restoring another job's state by mistake |
| `checkpointId` / `epoch` | 42 | Distinguishes snapshot generations |
| `sourcePositions` | `{partition-0: 1001, partition-1: 882}` | Where to resume reading per source/partition |
| `state` | Category totals, dedup IDs, pending joins | Restores accumulated computation |
| `eventTimeProgress` | Required watermarks/timers | Restores window and late-event handling cleanly |
| `schemaVersion` / `ruleVersion` | `aggregate-v2 / mapping-v5` | Enables reproducibility and migrations |
| `integrity` | Checksum/hash; payload length | Detects common corruption or truncated writes |
| `createdAt` | System write timestamp | Observability; **never** substitute for logical offsets |

Not every system stores all fields in **one single file**. Streaming frameworks often partition state by operator and partition while saving a checkpoint manifest centrally. What matters is that every piece belongs to **the same logically meaningful recovery point**.

### Window State and Deduplication

A window may need to persist:

```text
(windowStart, categoryCode) -> {sumCents, count}
(windowStart, sourceSystem, eventId) -> alreadySeen
window timers / expiration schedule
watermark or time progress required by the framework
```

Saving `sumCents` while omitting seen dedup keys allows replays to double-count events. Saving window state while dropping timers prevents windows from finalizing or cleaning up on schedule. When cleaning expired state, ensure expiration recomputes consistently from event time, watermarks, and lateness rules.

## 5. Guarantees Desired Before Writing a Snapshot

Snapshots can be designed with layered guarantees:

1. **Logical consistency:** state and source progress align at the same processing boundary; no record is half-applied.
2. **Durability:** snapshot bytes leave RAM buffers, honoring storage policies and write confirmations.
3. **Atomic publication:** restorers observe either the complete prior snapshot or the complete new snapshot—never a half-written file.
4. **Error detection:** reject unsupported versions, truncated data, invalid state values, or mismatched checksums.
5. **Rollback safety:** preserve the prior valid checkpoint if the new snapshot fails, provided sources and sinks can still recover from it.
6. **Reopen compatibility:** verify schema/serializer, rule version, and state partitioning can actually restore.

Calling `Files.move(..., ATOMIC_MOVE)` on the same filesystem is a **file publication primitive**, not a solution for wrong offsets, multi-worker coordination, or sink transactions. Moreover, surviving power loss may require `fsync`ing both the file **and its parent directory metadata** depending on OS/filesystem semantics.

## 6. State Snapshot Workflow

```mermaid
flowchart TD
    A[Consuming events] --> B[Select checkpoint boundary C]
    B --> C[Stabilize state view and source positions]
    C --> D[Serialize + version + integrity]
    D --> E[Write data to staging / backend]
    E --> F[Flush + confirm durable write]
    F --> G[Verify and publish checkpoint C]
    G --> H[Mark C as valid recovery point]
    H --> I[Continue / prune old snapshots per retention]
    E -->|Write error| J[Discard incomplete checkpoint]
    F -->|Ack error| J
    G -->|Publish error| J
    J --> K[Retain previous valid checkpoint]
```

This sequence is conceptual. In real systems, operators may keep processing **while** an asynchronous snapshot writes an immutable view. In that case, the framework must ensure post-C updates never mutate data being serialized.

### Synchronous vs. Asynchronous Snapshotting

**Synchronous snapshotting:** pause updates while copying state; boundaries are straightforward, though tail latency increases.

**Asynchronous snapshotting:** capture a consistent view via copy-on-write, MVCC, or a capable state backend, then serialize and write to storage in the background within the process/framework. Bound RAM, concurrent in-flight checkpoints, and I/O load; never take a reference to a mutable `HashMap` and assume it stays frozen during background writes.

**Incremental checkpoints:** write only state changed since a base checkpoint, saving I/O when churn is low, yet recovery may need the base snapshot plus a chain of deltas. Manage dependencies and retention carefully: deleting a base still referenced by deltas renders checkpoints unusable.

## 7. Java 17: Consistent State and Offset Snapshot in One Process

This example demonstrates a **sequential** worker reading events with contiguous increasing offsets, summing amounts by category, and saving **together** the aggregated map and `nextOffset`. On restart, the worker loads the snapshot and continues from that offset.

To focus on recovery mechanics, it writes a compact binary file capped at 8 MiB payload, tagged with a format version and CRC32 check for accidental corruption. A temporary file is written completely first, then **atomically moved** onto the official checkpoint path. If the filesystem lacks atomic replacement, the program **fails explicitly** instead of falling back silently to a non-atomic copy/replace.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.CRC32;

public class StateSnapshotDemo {
    private static final int MAGIC = 0x44505331; // "DPS1"
    private static final int VERSION = 1;
    private static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    private static final int MAX_KEYS = 100_000;

    record Event(long offset, String category, long amountCents) {}

    record Snapshot(long nextOffset, Map<String, Long> totalsCents) {
        Snapshot {
            if (nextOffset < 0) {
                throw new IllegalArgumentException("Negative offset");
            }
            totalsCents = Map.copyOf(totalsCents);
        }
    }

    static Snapshot applyBatch(Snapshot old, List<Event> events) {
        Map<String, Long> totals = new HashMap<>(old.totalsCents());
        long next = old.nextOffset();

        for (Event event : events) {
            // Example accepts single partition with contiguous offsets.
            if (event.offset() != next) {
                throw new IllegalArgumentException(
                        "Non-contiguous offset; expected=" + next);
            }
            if (event.category() == null || event.category().isBlank()) {
                throw new IllegalArgumentException("Missing category");
            }

            totals.merge(event.category(), event.amountCents(),
                    Math::addExact);
            next = Math.addExact(next, 1L);
        }
        return new Snapshot(next, totals);
    }

    static byte[] encode(Snapshot snapshot) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(MAGIC);
            out.writeInt(VERSION);
            out.writeLong(snapshot.nextOffset());
            out.writeInt(snapshot.totalsCents().size());

            // Deterministic key order simplifies verification.
            for (var entry :
                    new TreeMap<>(snapshot.totalsCents()).entrySet()) {
                out.writeUTF(entry.getKey());
                out.writeLong(entry.getValue());
            }
        }
        return buffer.toByteArray();
    }

    static void save(Path target, Snapshot snapshot) throws IOException {
        Path absolute = target.toAbsolutePath();
        Path directory = absolute.getParent();
        byte[] payload = encode(snapshot);
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("State exceeds demo limit");
        }

        CRC32 crc = new CRC32();
        crc.update(payload);
        Path temp = Files.createTempFile(
                directory, "checkpoint-", ".tmp");
        try {
            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(Files.newOutputStream(temp)))) {
                out.writeInt(payload.length);
                out.write(payload);
                out.writeLong(crc.getValue());
            }

            // Attempt to flush file data and metadata to storage.
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            // Require true atomic replacement; on unsupported filesystems,
            // fail and keep the previously published checkpoint intact.
            Files.move(temp, absolute,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    static Snapshot load(Path file) throws IOException {
        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(Files.newInputStream(file)))) {
            int length = in.readInt();
            if (length <= 0 || length > MAX_PAYLOAD_BYTES) {
                throw new IOException("Invalid snapshot length");
            }

            byte[] payload = in.readNBytes(length);
            if (payload.length != length) {
                throw new EOFException("Truncated snapshot");
            }
            long expectedCrc = in.readLong();
            if (in.read() != -1) {
                throw new IOException("Trailing bytes after snapshot");
            }

            CRC32 crc = new CRC32();
            crc.update(payload);
            if (crc.getValue() != expectedCrc) {
                throw new IOException("Snapshot checksum mismatch");
            }

            try (DataInputStream data = new DataInputStream(
                    new ByteArrayInputStream(payload))) {
                if (data.readInt() != MAGIC || data.readInt() != VERSION) {
                    throw new IOException("Unsupported format/version");
                }
                long nextOffset = data.readLong();
                int count = data.readInt();
                if (count < 0 || count > MAX_KEYS) {
                    throw new IOException("Invalid key count");
                }

                Map<String, Long> totals = new HashMap<>();
                for (int i = 0; i < count; i++) {
                    String key = data.readUTF();
                    long value = data.readLong();
                    if (totals.putIfAbsent(key, value) != null) {
                        throw new IOException("Duplicate key in snapshot");
                    }
                }
                if (data.read() != -1) {
                    throw new IOException("Trailing bytes in payload");
                }
                return new Snapshot(nextOffset, totals);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path checkpoint = Path.of("sales-checkpoint.bin");
        Snapshot initial = Files.exists(checkpoint)
                ? load(checkpoint)
                : new Snapshot(0L, Map.of());

        // Example source replayable from saved offset.
        List<Event> source = List.of(
                new Event(0L, "PHONE", 1200L),
                new Event(1L, "PHONE", 800L),
                new Event(2L, "LAPTOP", 2500L)
        );

        List<Event> pending = source.stream()
                .filter(e -> e.offset() >= initial.nextOffset())
                .toList();
        Snapshot updated = applyBatch(initial, pending);
        save(checkpoint, updated);

        Snapshot restored = load(checkpoint);
        System.out.println(restored.nextOffset()); // 3
        System.out.println(new TreeMap<>(restored.totalsCents()));
        // {LAPTOP=2500, PHONE=2000}
    }
}
```

On the first run, the snapshot stores `nextOffset = 3`, `PHONE = 2000`, and `LAPTOP = 2500`. If run again against the same three source records, no new offsets remain to read; totals remain unchanged. If the snapshot file is truncated or fails its checksum, `load()` fails explicitly rather than silently defaulting to empty state.

### Technical Limitations of the Example

This example **is not a full production checkpointing system**:

- Only **one partition** with sequential offsets 0, 1, 2...; real sources may have non-contiguous offsets, multiple partitions, and varied position models. Follow your source's semantics.
- Only **one process updates state** sequentially with no concurrent threads modifying the map during snapshotting. With multiple threads, pin state and offsets at one consistent boundary.
- Each encode builds an in-RAM `byte[]`; the 8 MiB limit is illustrative only. Large state needs streaming serialization, a snapshot-capable backend, or incremental checkpoints.
- `DataOutputStream.writeUTF()` uses **modified UTF-8**, capped at 65,535 encoded bytes per string. Unsuitable for very long keys; production requires explicit formats and length bounds.
- CRC32 catches **accidental** corruption, not intentional tampering. Sensitive data needs access control, encryption, and proper authentication.
- `FileChannel.force(true)` and `ATOMIC_MOVE` behave differently across filesystems. Directory durability, atomic replacement, and power-loss behavior must be tested on target environments.
- The demo **writes to no external sink**. Consistent snapshots and offsets protect internal state only. Writing to databases or message sinks requires coordinated transactions or idempotency for end-to-end guarantees.
- Only **one checkpoint file** is kept for illustration. Production should keep multiple generations, manifests, and safe retention so a bad new file leaves a valid fallback.

If the program stops during `applyBatch()` before saving the snapshot, in-RAM updates vanish. Upon restart, the prior snapshot points to the old offset and those records must still be readable. That matches **internal state** recovery; external outputs still require dedicated design.

## 8. Restoring from Snapshots: Order Matters More Than Speed

A typical recovery sequence:

1. Locate the **latest complete checkpoint** compatible with the job and operators; never pick a temp file or in-progress checkpoint.
2. Read the manifest/version; validate lengths, checksums, schemas, and source positions.
3. Initialize state/backends and reload maps, keyed state, timers, watermarks, or metadata.
4. Confirm reference data and transformation rule versions so replay preserves meaning.
5. Reset **every source** to its checkpointed position per the source's offset/sequence semantics.
6. Recover and reconcile with sinks: identify committed transactions, pending retries, or deduplication state.
7. Resume consumption while monitoring lag, replay volume, state size, and reconciliation checks.

```mermaid
flowchart TD
    A[Job restarts] --> B[Find latest complete checkpoint]
    B --> C{Version + checksum + manifest valid?}
    C -->|No| D[Try prior valid checkpoint or fail loudly]
    C -->|Yes| E[Restore state, timers, metadata]
    E --> F[Seek sources to checkpointed positions]
    F --> G[Recover/reconcile sink state]
    G --> H[Resume consumption and processing]
    H --> I[Metrics, invariants, and reconciliation]
```

**Never fall back automatically to empty state** when a snapshot fails while continuing from newer offsets. That wipes out all historical aggregates. If restarting from scratch is necessary, confirm source history is still intact and define how previously written outputs are handled.

### When the Source No Longer Holds Old Data

Suppose a message broker expired offsets prior to the replay boundary because retention lapsed. The snapshot may be readable yet **insufficient to complete recovery** if state missed recent updates and raw inputs are gone. Align source retention, checkpoint intervals, and target recovery windows. Never promise unlimited replay over a source with bounded retention.

## 9. Updating State, Committing Offsets, and Writing Sinks

Consider summing revenue and writing to a database:

```text
1. Read event E-100.
2. Update sum in RAM.
3. Write new sum to database.
4. Save state + offset checkpoint.
5. Acknowledge/commit source progress.
```

If the process dies between steps 3 and 4, the database already reflects the revenue while the snapshot lacks E-100. On recovery, E-100 re-reads and risks being written/added a second time. Reordering steps to commit the offset before persisting durable state risks **losing E-100's contribution** on a crash.

Therefore, designs must specify clearly:

| Approach | Mechanism | Achievable Guarantee |
|---|---|---|
| **At-least-once + idempotent sink** | Replays allowed; sink uses event keys/versions to prevent duplicate writes | Prevents duplicate side effects if idempotency is sound |
| **Coordinated source/state/sink txn** | Transactions or protocols spanning supported components | Can reach end-to-end exactly-once within system bounds |
| **Checkpoint + transactional sink** | Framework ties checkpoints to sink commits | Depends on framework and sink capabilities |
| **State snapshot only** | Recovers internal operator calculations | **Insufficient** to claim exactly-once outputs |

Not every output supports transactions or idempotent upserts. For sinks like email or non-idempotent HTTP APIs, design outboxes or business-level duplicate guards. Pure functions are safe to re-evaluate for **values**, yet external side effects can still fire multiple times.

### "Checkpoint Succeeded" Must Have a Clear Scope

One worker finishing its own file does not mean the whole job checkpointed successfully. Across multiple operators/workers, a coordinator typically declares a checkpoint complete only after all required parts persist consistently. Records from one source might sit in another operator's queue or network buffer; handle *in-flight* records or checkpoint barriers properly per framework to avoid boundary data loss.

## 10. Snapshots in Batch, Streaming, and Distributed Processing

### 10.1. Bounded Batch

Batch jobs may checkpoint after each partition or fixed record count:

```text
Read 100,000 records -> aggregate -> checkpoint C1
Read 100,000 records -> aggregate -> checkpoint C2
...
End of batch -> verify results and clean up state
```

When processing multiple files, never save a single global "offset" when each file has its own position. You may need file/partition lists, input checksums or versions, processed record counts, and completed boundaries. If source files mutate between runs, identical line counts do not prove identical data; verify input identity/version.

Snapshots help batch jobs with huge aggregate state or multi-hour runtimes. However, for short jobs where recomputing is cheap, checkpoint overhead may outweigh benefits; weigh actual costs.

### 10.2. Continuous Streaming

In streaming, checkpoints typically persist **keyed state**, **operator state**, window state, timers, and source positions. Checkpointing too often burns CPU, I/O, network, and triggers backpressure; checkpointing too rarely forces long post-failure replays and slow recoveries.

Watermarks and allowed lateness affect state retention:

- Window `[10:00, 10:05)` may still be open for late arrivals; snapshots must retain its state.
- Once a window is evicted per policy, new snapshots need not retain expired state, yet must persist enough progress that replays do not recreate it uncontrollably.
- Timers and TTL policies must restore consistently: never let wall-clock shifts prematurely evict state under event-time contracts.
- If reference mappings or rule versions change mid-run, checkpoints must record applied versions inside state or metadata.

Some frameworks offer *unaligned checkpoints* or capture buffered in-flight records alongside state to avoid stalling behind barriers under backpressure. Exact behavior and guarantees depend on the framework; never assume one mechanism is universally faster or suitable for every source.

### 10.3. Distributed Processing and Multiple Partitions

Suppose two workers share one job:

```text
Worker A: partition 0, nextOffset 105, state for key hash range A
Worker B: partition 1, nextOffset  83, state for key hash range B
Checkpoint C8: {A-state, B-state, sourcePositions, metadata}
```

A consistent checkpoint must never pair worker A's newer state with worker B's older offset in a way that drops or duplicates inter-worker records. Coordinators, barriers, and state backends must align on a shared boundary.

When scaling from 2 to 4 workers, state may require **repartitioning by key**. Snapshots tied directly to old worker IDs cannot be reused cleanly without key-group metadata, partition ranges, or framework rescaling support.

**Never** blindly copy both worker A's and worker B's full `HashMap` into every new worker: identical keys would be processed in multiple places. Map each key to its exact owner per partitioning contracts while preserving its state.

## 11. Choosing Checkpoint Frequency and Storage Strategy

No single checkpoint interval is optimal for every job. Base the choice on:

- **Capture cost:** state volume, bytes written, lock/copy duration, churn rate.
- **Ingestion rate:** higher events/second mean costlier post-crash replays.
- **Recovery objectives:** RPO (how much progress may need replay or face risk) and RTO (target recovery time).
- **Storage capacity:** latency, bandwidth, durability, quotas, retained checkpoint footprint.
- **Source replayability:** how far back messages/files remain readable and whether sources provide stable offsets.
- **Side effects:** whether sinks support idempotent retries or need commit coordination.

| Strategy | Benefit | Trade-off |
|---|---|---|
| Periodic full snapshots | Relatively simple single-image recovery | Heavy write volume for large state |
| Incremental snapshots | Writes only deltas; saves I/O on low churn | Requires dependency tracking and compaction |
| Changelog + base snapshot | Recovers closer to failure by replaying deltas | Slow recovery if delta chains grow long or logs expire |
| Asynchronous snapshots | Reduces processing pauses | RAM/copy-on-write pressure and background I/O |
| Local machine snapshots | Usually fast | Node loss can destroy recovery data |
| Shared durable storage snapshots | Survives worker/node failures | Network cost, latency, storage cost, and security |

### Retaining Prior Checkpoints Safely

A production layout often keeps **multiple generations** and manifests:

```text
checkpoints/
  C41/part-A, part-B, manifest
  C42/part-A, part-B, manifest
  LATEST -> C42  (updated only after C42 is complete)
```

This layout is illustrative. If the newest checkpoint is corrupt or a newly deployed serializer is incompatible, you can fall back to C41 provided inputs remain replayable and sinks haven't crossed an irreversible boundary. Never delete `C41` before `C42` is **verified complete and published**.

## 12. Schema Evolution, Logic Versioning, and Security

Snapshots often outlive a single code release. For instance, old state was:

```text
Map<String, Long> amountCentsByCategory
```

After business changes, new state becomes:

```text
Map<CategoryKey, Summary(count, amountCents, currency)>
```

Legacy binary payloads cannot always be cast into new types. Pick one strategy:

1. Maintain **backward-compatible serializers** with version tags and valid defaults.
2. Write a **migration** converting old state to the new schema, verifying counts and sums.
3. Use framework savepoint/upgrade workflows.
4. When resetting and backfilling, verify sufficient source history remains and sinks handle reprocessing cleanly.

Snapshots may contain customer keys, identifiers, or sensitive records. Enforce least-privilege access, encryption at rest and in transit per policy, key management, minimal payload logging, and proper retention/deletion policies. Checksums like CRC32 **do not** replace authentication or encryption.

## 13. Verifying Snapshots and Recovery

### 13.1. Invariants for the Revenue Example

```text
After processing offsets 0, 1, 2:
  nextOffset = 3
  PHONE = 2,000
  LAPTOP = 2,500
  totalAmount = 4,500

load(save(snapshot)) must preserve:
  nextOffset, all keys, and all accumulator values.
```

Restoring C1 and replaying **exactly the offsets beyond C1** must yield a final result equivalent to processing the whole dataset once under the defined order/contract.

With dedup, add the invariant that **each valid key is accepted at most once within the defined horizon**. For joins, check matched pair counts and pending state; for windows, check totals as well as close/re-emit timing.

### 13.2. Test Matrix

| Scenario | Expectation |
|---|---|
| Snapshot with empty state | Reads back version and `nextOffset`; creates no dummy values |
| Snapshot with many keys and valid Unicode | Preserves keys/values per contracted encoding |
| Process dies before writing snapshot | Previous checkpoint remains usable |
| Process dies while writing temp file | Temp file never published; recovery ignores half-written files |
| Process dies after publishing snapshot | Loads latest committed state and progress |
| Truncated file or corrupted bytes | Raises checksum/EOF error; never treats as empty state |
| Unsupported snapshot version | Rejects or triggers controlled migration |
| Snapshot missing partition data | Never marks job-wide checkpoint complete |
| Saved source offset mismatches state | Test catches double-counting or omissions on replay |
| Sink wrote before checkpoint committed | Rerun causes zero duplicate side effects per idempotency contract |
| Open windows with late events | Restores enough state/timers to accept or classify late events |
| Watermark advances and state expires | Does not recreate evicted state in violation of contract |
| Worker/partition count changes | State redistributes and aggregates without drops or duplicates |
| Serializer version upgrade | Restores cleanly or raises clear error/migration |
| State breaches RAM/disk threshold | Triggers backpressure/alerts or fails safely; never writes partial snapshots |

### 13.3. Key Operational Metrics

| Metric | Diagnostic Meaning |
|---|---|
| `checkpoint_duration` / p95, p99 | Cost of capturing/publishing checkpoints |
| `checkpoint_bytes` / `state_bytes` | State growth rate and storage demand |
| `checkpoint_success_count` / `failure_count` | Reliability of the snapshotting mechanism |
| `last_completed_checkpoint_age` | How long since the last valid recovery point |
| `restore_duration` | Time required to load and rebuild state |
| `replayed_records` / `replay_lag` | Cost of reprocessing after failures |
| `source_position_lag` | Distance between source head and latest checkpoint |
| `state_entry_count` / `open_windows` | Which keys/windows drive large state |
| `sink_duplicate_rejections` | Duplicate side effects intercepted during retries/replays |
| `checkpoint_storage_errors` | Disk, network, quota, or permission errors |

If `checkpoint_duration` climbs steeply under steady input rates, investigate un-evicted state, key skew, storage throughput, background snapshot contention, and backpressure. If checkpoints fail continuously, never run indefinitely without alerting/halting policies: valid recovery points grow stale and post-crash replay volume swells.

## 14. Common Mistakes

1. **Saving only the aggregate map without source offsets.** Recovery risks re-counting or dropping records.
2. **Reading the map and offset at two different instants.** The snapshot does not represent a consistent data prefix.
3. **Writing directly over the main checkpoint file during serialization.** A mid-write crash destroys the prior valid checkpoint.
4. **Assuming atomic rename guarantees exactly-once.** It does not coordinate sink state with sources.
5. **Picking the newest checkpoint file by timestamp without checking a complete manifest.** May load an incomplete checkpoint fragment.
6. **Omitting serializer or mapping versions.** Code changes render old state unreadable or misinterpreted.
7. **Using worker-local snapshots as the sole recovery copy.** Losing a node destroys recovery data.
8. **Cleaning window state or dedup IDs without restoring matching timers/watermarks.** Breaks late-event and TTL handling.
9. **Retaining base snapshots and deltas without a coordinated retention plan.** Deleting a needed base breaks incremental recovery.
10. **Forgetting multiple partitions and in-flight data.** Individual worker state alone cannot form a job-wide checkpoint.
11. **Falling back to empty state on checksum errors.** Resuming from newer offsets erases historical totals.
12. **Never testing real crashes between state writes, snapshots, sinks, and commits.** Passing on clean sample runs proves nothing about crash recovery.

## 15. Practice Exercises

**Exercise 1 — State and offset.** After processing offsets 0 through 99, state `sum = 12,000`. A snapshot records `nextOffset = 100` alongside `sum = 11,800` because the last update missed the copy. Explain why this snapshot is inconsistent and what bug appears upon replay.

**Exercise 2 — Choosing snapshot fields.** A pipeline deduplicates by `(source, eventId)`, joins orders with payments inside a 30-minute window, and aggregates revenue in 5-minute categories. List the state and progress needed for accurate recovery, and describe the role of watermarks and timers.

**Exercise 3 — Atomic publication.** Why write to a temporary file, verify completeness, and only then move to the final name? If the filesystem does not support atomic moves, how should the program react instead of reporting false success?

**Exercise 4 — Sinks and exactly-once.** A job writes E-101's result to a database and crashes before snapshotting/committing the offset. Upon restart, E-101 re-reads. Give two ways to prevent recording revenue twice and the limits of each.

**Exercise 5 — Schema migration.** State version 1 stored only `sumCents`; version 2 needs both `sumCents` and `eventCount`. When can `eventCount` be defaulted, and when must you replay/backfill or migrate from sources? Why can't you blindly set it to 0 and claim historical counts are accurate?

**Exercise 6 — Distributed.** A job has 3 source partitions and 4 workers, scaling up to 8 workers. Describe the metadata and keyed state that must be preserved so aggregate groups are neither lost nor duplicated.

**Exercise 7 — Verification.** Write a test suite exercising `save/load` from the example: empty state, multiple keys, truncated file, bad checksum, unsupported version, and post-checkpoint replay. What do these tests prove, and why are sink integration tests still required?

**Exercise 8 — Sizing and operations.** State grows from 1 GiB to 30 GiB, and full checkpoints stretch from 10 seconds to several minutes. Propose how to diagnose the cause and evaluate incremental snapshots, state TTL, quotas, backpressure, and retention without breaking deduplication semantics.

## 16. Key Takeaways

**Persisting a snapshot for recovery is more than writing a Java object to disk.** It must hold sufficient state, reflect **the exact same logical boundary as source progress**, include explicit formatting/versioning and durable storage, and pass verification upon restore. Even a complete operator snapshot does not guarantee end-to-end results when pipelines also write to databases or emit external notifications.

In DATA_PROCESSING, treat snapshots and checkpoints as part of the **data processing contract**: normalization and transforms need matching versions, dedup and joins need unexpired state, windows need aligned timers and watermarks, aggregates need exact accumulators, and sinks need idempotency or transactions across retries. Pick intervals, full/incremental strategies, and retention around replay horizons and resource limits—then prove recovery with **crash → restore → replay → reconcile** tests so pipelines recover without losing or double-counting data.
