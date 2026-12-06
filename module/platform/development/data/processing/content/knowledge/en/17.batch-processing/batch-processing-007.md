# Restarting from Completed Work

A *batch processing* job can run for hours: reading hundreds of files, normalizing category codes, filtering bad records, deduplicating, joining reference tables, and aggregating revenue. If the server stops at 80% completion, restarting from scratch wastes resources. Yet merely recording "80% done" is also insufficient: some results may sit only in temporary files, uncommitted at the target store, or out of sync with source positions.

**Restarting/resuming from completed work** is the ability to identify the exact portion of work **already completed and committed**, skip it safely, and resume the incomplete or failed portions. Doing so requires synchronizing **data boundaries, processing state, output results, and completion evidence**.

This lesson belongs to the **Batch Processing** chapter of the **DATA_PROCESSING** module. We will design work units, checkpoints/manifests, idempotent write strategies, and Java 17 recovery using Collections/Stream API; then examine impacts on normalization, filtering, transforms, grouping, joins, aggregation, distributed execution, streaming, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **restarting from scratch**, **retrying a task**, **resuming from checkpoint**, and **backfilling historical data**.
2. Divide a batch into work units with stable identifiers and input boundaries.
3. Define verifiable **COMPLETED/COMMITTED** criteria instead of relying on progress bars or temp files.
4. Design manifests, source fingerprints, logic versions, state checkpoints, and output confirmation points.
5. Implement a Java 17 example writing per-unit outputs via temp files and atomic publication on supporting filesystems.
6. Explain crash scenarios across reading, computing, writing results, and updating progress, along with safe retry strategies.
7. Handle parallel runs, upstream stage dependencies, cross-unit dedup/joins, and resource limits.
8. Verify post-resume results match a single crash-free run over the same data and processing version.

## 2. Why Can't We Simply Save "Percentage Processed"?

Suppose a batch has four data units:

| Unit | Scope | Observed Progress | Actual Status |
|---|---|---|---|
| U-01 | Nov 27, shard A | Worker reported 100% | Output committed and verified |
| U-02 | Nov 27, shard B | Worker reported 100% | Temp file written, not committed |
| U-03 | Nov 28, shard A | Worker reported 60% | Running, state in RAM |
| U-04 | Nov 28, shard B | Not started | No output yet |

When the job dies, **only U-01 may be skipped** if its output remains valid. U-02 must recover or rerun per the write protocol; U-03 must rerun from the nearest safe boundary or restore checkpointed state; U-04 runs for the first time.

```text
U-01  [COMMITTED]  --> SKIP after verification
U-02  [TEMP ONLY]  --> RETRY / RECOVER
U-03  [RUNNING]    --> RETRY / RESUME from valid checkpoint
U-04  [PENDING]    --> PROCESS
```

**"Worker finished" does not mean "result committed."** If a worker writes to a database and dies before writing the completion flag, a retry can double-write. Conversely, writing the completion flag before results are durable causes restarts to skip data that was never successfully emitted.

### Three Progress Models

| Model | Milestone Marker | Best For | Risks |
|---|---|---|---|
| **Sequential cursor** | `nextOffset` or `nextRow` | Single stable source, ordered processing | State and cursor must share exact boundary |
| **Set of committed units** | `unitId -> COMMITTED` | Multiple files, partitions, or parallel tasks | Must commit per unit and prevent double writes |
| **Full state checkpoint** | Accumulator + source positions + metadata | Dedup, joins, windows, stateful operations | Requires compatible serializer/version and consistent restore |

In parallel execution, units can finish **out of order**. Never set `lastCompleted = max(unitId)` and skip all smaller unit IDs.

For example:

```text
U-01 COMMITTED
U-02 FAILED
U-03 COMMITTED

max completed = U-03
Yet U-02 still must rerun.
```

Use a "completed up to here" cursor only when it marks the **contiguous committed prefix**, never the highest completed sequence number.

## 3. Defining "Work Units" and Immutable Inputs

A *work unit* is a data scope that the system can process, verify, and commit under a clear protocol.

Examples:

- A file with a reliable `path + objectVersion/ETag`.
- A byte/record range inside a **fixed file version**.
- One business day and one hash shard in a data snapshot.
- One source partition and non-overlapping offset/sequence range.
- One report partition to recompute under a frozen rule version.

A unit can be identified by:

```text
unitId = (sourceSnapshotId, day, shardId, logicVersion)
```

Depending on architecture, `logicVersion` may live inside `unitId` or in the manifest; either way, when logic changes you must **never reuse results built by old logic**.

### Boundary Requirements

1. **No lost data:** every record in batch scope is assigned to at least one unit or handled via defined overlap rules.
2. **No unintended multiplication:** each record contributes only as many times as business rules permit; if boundaries overlap, deduplicate contributions on merge.
3. **Stable across retries:** the same `unitId` always maps to the same input snapshot, mapping/reference version, and logic.
4. **Verifiable output:** each unit has its own output/checksum/row count and commit proof.
5. **Rerunnable:** if a worker fails partway, the job can overwrite/recover idempotently or discard uncommitted work.

Example splitting time with **half-open** intervals:

```text
U-27: [2026-11-27T00:00Z, 2026-11-28T00:00Z)
U-28: [2026-11-28T00:00Z, 2026-11-29T00:00Z)
```

If business days follow `Asia/Ho_Chi_Minh`, compute day boundaries in the business timezone before converting to `Instant`. In zones with daylight saving time, a local calendar day is not always 24 hours long.

**Important:** snapshots must be sufficiently immutable. If a source file is rewritten under the same name with different bytes, "file A processed" is no longer valid proof. Use version/ETag, snapshot ID, or a fingerprint identifying **which bytes** and **which rules** were processed.

## 4. Manifest: Verifiable Proof of Completion

A manifest is a table/file/metadata record tracking confirmed units under a job version.

| Field | Example | Meaning |
|---|---|---|
| `jobId` / `runId` | `sales-202611` / `attempt-04` | Distinguishes logical job from run |
| `unitId` | `2026-11-27-shard-A` | Stable unit identity |
| `sourceSnapshotId` | `snapshot-451` | Confirms immutable source |
| `inputFingerprint` | SHA-256 of bytes/canonical input | Detects mutated input |
| `logicVersion` | `aggregate-v3` | Blocks reusing results from other logic |
| `referenceVersion` | `product-map-v7` | Reproducible joins/normalization |
| `status` | `PENDING/RUNNING/COMMITTED/FAILED` | Orchestration status |
| `outputLocation` | File path / partition table | Where to verify results |
| `outputChecksum` | Output digest/ETag | Detects truncated or altered output |
| `rowsRead` / `rowsWritten` | `10,000 / 224` | Quality reconciliation |
| `attempt` / `committedAt` | `3` / timestamp | Tracks retries and operations |

`COMMITTED` has meaning only when the marker is published tightly bound to the real output. Some systems use a **self-describing immutable output file** as the commit unit without a separate marker file. With databases, write output and commit marker **inside the same transaction** where supported.

### Unit State Machine

```mermaid
flowchart TD
    A[PENDING] --> B[RUNNING]
    B --> C{Output written & verified?}
    C -->|No| D[FAILED or INTERRUPTED]
    D --> B
    C -->|Yes| E[COMMIT output and metadata]
    E --> F[COMMITTED]
    F --> G[SKIP on restart after verification]
    B -->|Crash| D
```

`RUNNING` or `FAILED` is **not** a reason to skip. Nor does an existing temp file prove completion. Production systems may add states like `LEASED`, `VALIDATING`, `PUBLISHING`, or `QUARANTINED`; the essence remains accepting only **complete commits**.

## 5. Commit Boundaries and Idempotency

**Idempotent** means repeating the same valid operation leaves the same final effect as executing it once under a defined key and contract.

Suppose the target stores revenue totals per `(jobVersion, unitId, category)`:

- **Unsafe:** retry runs `UPDATE report SET amount = amount + 1000` again.
- **Potentially idempotent:** write `amount = 1000` for the same result key computed from a fixed snapshot, via conditional replace/upsert.
- **Safer for multi-row outputs:** build a staging table/partition for the unit, verify it, then publish atomically as the target version.

However, **upsert alone does not guarantee end-to-end exactly-once**. Examine interactions with manifests, join/aggregate outputs, schema versions, and downstream consumers.

### One Unit, One Committed Artifact

The simplest model emits one **immutable** result file per unit and promotes the finished file via atomic rename/move if supported by the filesystem. The final file embeds unit ID, input fingerprint, logic version, row count, and content checksum.

If a crash hits **before rename**, the temp file is ignored and the unit reruns. If a crash hits **after rename before the worker logs "success,"** the final file already exists, and restart verifies and skips it. Here the final file serves as **both output and commit proof**.

**Limitation:** the single-file model works only when each unit yields **one artifact** and has **one owning writer**. For multi-file outputs or multi-worker commits, use an **atomically published shared manifest** (e.g., storage commit protocol) or matching transactions. Any external side effects in databases, APIs, or brokers outside this file require separate idempotency/transaction mechanisms.

## 6. Java 17 Example: Writing Per-Unit Result Files for Resumption

This Java example models a **single-JVM sequential batch**. Each `WorkUnit` holds events with normalized `eventId` and `category`. Each unit computes only **record count** and **total cents** to keep the focus on resumption.

Illustrative contract:

1. Input is an immutable snapshot; each unit ID uses alphanumeric/hyphen/underscore characters.
2. Record order within a unit and input contents do not change on retry.
3. Within a unit, `eventId` is unique. Cross-unit records must be partitioned/deduped per contract at another layer.
4. Each unit writes **one** `<unitId>.committed` file; no multiple concurrent writers own the same unit.
5. Output files record `FORMAT_VERSION`, `LOGIC_VERSION`, unit ID, input fingerprint, count, total, and SHA-256 of the payload.
6. Only a final file published via `ATOMIC_MOVE` counts as committed. Temp files are ignored during recovery.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;

public class ResumableBatchDemo {
    private static final String FORMAT_VERSION = "UNIT_V1";
    private static final String LOGIC_VERSION = "sum-cents-v1";

    record Event(String eventId, String category, long amountCents) {}

    record WorkUnit(String unitId, List<Event> events) {
        WorkUnit {
            events = List.copyOf(events);
        }
    }

    record Result(
            String unitId,
            String inputFingerprint,
            int count,
            long totalCents
    ) {}

    // Restrict characters so IDs cannot inject separators,
    // cause path traversal, and keep serialization simple.
    static void checkToken(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid token");
        }
    }

    static String sha256(String content) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(content.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("Missing SHA-256", e);
        }
    }

    // Data is encoded with fixed rules in this demo.
    // Production should use source identity/version and explicit serializer version.
    static String fingerprint(WorkUnit unit) {
        checkToken(unit.unitId());
        StringBuilder text = new StringBuilder(unit.unitId())
                .append('\n');
        for (Event event : unit.events()) {
            checkToken(event.eventId());
            checkToken(event.category());
            text.append(event.eventId()).append('\t')
                    .append(event.category()).append('\t')
                    .append(event.amountCents()).append('\n');
        }
        return sha256(text.toString());
    }

    static Result compute(WorkUnit unit) {
        Set<String> seenIds = new HashSet<>();
        long totalCents = 0L;
        for (Event event : unit.events()) {
            checkToken(event.eventId());
            checkToken(event.category());
            if (!seenIds.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate eventId in unit " + unit.unitId());
            }
            totalCents = Math.addExact(
                    totalCents, event.amountCents());
        }
        return new Result(unit.unitId(), fingerprint(unit),
                unit.events().size(), totalCents);
    }

    static String encode(Result result) {
        String payload = String.join("\n",
                FORMAT_VERSION,
                LOGIC_VERSION,
                result.unitId(),
                result.inputFingerprint(),
                Integer.toString(result.count()),
                Long.toString(result.totalCents())
        ) + "\n";
        return payload + sha256(payload) + "\n";
    }

    // Only allow skipping when version, input, and checksum all match.
    static Result readCommitted(Path finalFile, WorkUnit unit)
            throws IOException {
        String raw = Files.readString(
                finalFile, StandardCharsets.UTF_8);
        String[] lines = raw.split("\n", -1);
        if (lines.length != 8 || !lines[7].isEmpty()
                || !FORMAT_VERSION.equals(lines[0])
                || !LOGIC_VERSION.equals(lines[1])
                || !unit.unitId().equals(lines[2])) {
            throw new IOException("Commit file invalid format/version");
        }

        String payload = String.join("\n",
                lines[0], lines[1], lines[2],
                lines[3], lines[4], lines[5]) + "\n";
        if (!sha256(payload).equals(lines[6])) {
            throw new IOException("Invalid output checksum");
        }
        if (!fingerprint(unit).equals(lines[3])) {
            throw new IOException(
                    "Input changed; new job/version required");
        }

        try {
            int count = Integer.parseInt(lines[4]);
            long total = Long.parseLong(lines[5]);
            if (count < 0 || count != unit.events().size()) {
                throw new IOException("Invalid row count");
            }
            return new Result(unit.unitId(), lines[3], count, total);
        } catch (NumberFormatException e) {
            throw new IOException("Invalid commit numeric values", e);
        }
    }

    static Result runUnit(Path directory, WorkUnit unit)
            throws IOException {
        checkToken(unit.unitId());
        Files.createDirectories(directory);
        Path committed = directory.resolve(
                unit.unitId() + ".committed");

        if (Files.exists(committed)) {
            Result saved = readCommitted(committed, unit);
            System.out.println("SKIP  " + unit.unitId());
            return saved;
        }

        Result calculated = compute(unit);
        Path temp = Files.createTempFile(
                directory, unit.unitId() + "-", ".tmp");
        try {
            Files.writeString(temp, encode(calculated),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING);

            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            // If ATOMIC_MOVE is unsupported, fail explicitly.
            // Demo assumes a single writer per unit.
            Files.move(temp, committed,
                    StandardCopyOption.ATOMIC_MOVE);

            Result saved = readCommitted(committed, unit);
            System.out.println("COMMIT " + unit.unitId());
            return saved;
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    public static void main(String[] args) throws IOException {
        List<WorkUnit> units = List.of(
                new WorkUnit("day27", List.of(
                        new Event("E-01", "PHONE", 1200),
                        new Event("E-02", "LAPTOP", 2500)
                )),
                new WorkUnit("day28", List.of(
                        new Event("E-03", "PHONE", 300),
                        new Event("E-04", "PHONE", -100)
                ))
        );

        Path directory = Path.of("batch-results-v1");
        long totalCents = 0L;
        long totalEvents = 0L;

        for (WorkUnit unit : units) {
            Result result = runUnit(directory, unit);
            totalCents = Math.addExact(
                    totalCents, result.totalCents());
            totalEvents = Math.addExact(
                    totalEvents, result.count());
        }

        System.out.println("events=" + totalEvents);
        System.out.println("totalCents=" + totalCents);
    }
}
```

Output on the first run (if the directory has no existing results):

```text
COMMIT day27
COMMIT day28
events=4
totalCents=3900
```

When rerun with the **same data and same version**, valid `day27.committed` and `day28.committed` files are read back:

```text
SKIP  day27
SKIP  day28
events=4
totalCents=3900
```

If the program crashes right after committing `day27` before finishing `day28`, the next run skips `day27`, processes `day28`, and emits the final total. If `day27.committed` was tampered with or Nov 27 input changed, the code **raises an error rather than silently skipping**.

### Limitations and Applicability Conditions

- This is a **single-process, single-writer-per-unit, single-artifact-per-unit** example. Do not use directly with multiple workers competing for a unit; you need locks/leases and fencing tokens or target commit protocols.
- `ATOMIC_MOVE` depends on filesystem support; test it on the actual target storage. `FileChannel.force(true)` does not automatically guarantee directory metadata fsync, nor create transactions with databases or object storage.
- Temp files may remain after crashes, yet only valid `.committed` files permit skipping. You need cleanup for orphaned temp files without active owning writers.
- The example uses an in-RAM `List` to simplify input; production should stream from an **immutable source snapshot**, with managed source ID/version and serialization format.
- SHA-256 here detects content differences under a trusted hash model; it **does not** prove business correctness. JVM/serializer version shifts or record reordering can change fingerprints; you need an official canonical data contract.
- The example checks duplicate IDs **within each unit**, not across units. If batch-wide dedup is needed, partition by dedup key or maintain shared checkpointed state.
- The example includes a `-100` cent adjustment to illustrate signed addition per business rules; **not** every negative number is valid in sales data.
- Unit files do not coordinate external side effects like SQL inserts, message emissions, or API calls. Therefore the example **does not claim system-wide exactly-once**.

## 7. Crash at Any Point: What Should Recovery Do?

| Failure Point | Remaining State | Safe Action |
|---|---|---|
| Before reading unit | No commit yet | Run unit for first time |
| Mid-transform/filter/join in RAM | Possibly only temp state | Retry from unit boundary or compatible checkpoint |
| After writing part of temp file | Temp may be truncated | Ignore temp; rerun unit |
| After writing full temp, before publish | Complete temp yet uncommitted | Retry or verify per protocol; never treat temp as done |
| After atomic publish of unit file | Final file exists per filesystem guarantees | Verify metadata/checksum then skip |
| Worker reports success, coordinator lacks ack | Depending on system, output may be committed | Read actual commit state; don't trust worker message alone |
| External sink written, marker uncommitted | Sink may already hold side effect | Requires idempotency/transactions/reconciliation before retry |
| Manifest says COMMITTED, output missing/corrupt | Contradictory state | Halt/quarantine or restore prior checkpoint; never blind-skip |

**Fail-safe rule:** when completion cannot be proven, never report COMMITTED; equally, never retry an operation with **non-idempotent** side effects without detecting whether the effect already occurred.

## 8. When Outputs Span Multiple Files or Live in a Database

A unit may emit hundreds of files and summary tables. Committing files one by one lets readers observe partial results.

### 8.1. Staging + Manifest Publication

A suitable design:

```text
staging/job-v3/U-27/part-000...
staging/job-v3/U-27/part-001...
staging/job-v3/U-27/metadata...
            |
            | all written, reconciled, published per commit protocol
            v
manifest job-v3/U-27 -> {paths, hashes, row counts, source version}
```

Downstream treats parts as complete only once the manifest is published **with the consistency supported by storage**. If any part is missing, the manifest is not published. On retry, create a **new attempt ID** in staging to avoid overwriting files another attempt might still touch.

On object storage, never assume "directory" rename is atomic or behaves like a local filesystem. Use distributed storage/table commit mechanisms (manifests, transaction logs, snapshot tables) actually supported by the platform.

### 8.2. Database Transactions

When both output and markers are managed inside the **same transactional database**, execute:

```text
BEGIN TRANSACTION
  acquire exclusive commit right for (jobVersion, unitId)
  verify sourceFingerprint and ruleVersion
  replace/upsert unit's output set under stable keys
  write COMMITTED marker and checksum/counts
COMMIT
```

If the transaction fails, output and marker roll back together. Retries check the committed marker and skip or complete idempotently. Unique constraints and concurrency controls are needed to prevent two workers from committing the same `(jobVersion, unitId)`; choose isolation levels, locks, and fencing per DBMS.

Never issue two separate statements—"write output" then "write COMMITTED status"—without a protocol to recover if a crash strikes between them. Nor does committing inside a database automatically make a transaction atomic with an external message broker or API.

## 9. Checkpointing State Inside a Unit: When Is It Needed?

If each unit has only a few thousand rows, **retrying the whole unit** is simpler than snapshotting mid-way. For units processing billions of rows, rerunning from scratch is costly; internal checkpoints help.

Suppose unit U-27 sequentially reads a stable source:

```text
After records 0..999:
  nextRecord = 1000
  sumCents = 2,500,000
  acceptedIds = { ... }  // if deduplicating
  mappingVersion = v7
```

The checkpoint must align **the exact same boundary** between `nextRecord` and updated state. If the snapshot contains `sumCents` through record 1000 while the cursor still points at 999, replay double-adds. If the cursor jumps to 1001 before state absorbs record 1000, the contribution is lost.

### State Needed by Stage

| Stage | State/Checkpoint Needed for Mid-Unit Resume |
|---|---|
| Pure parse/filter/transform | Source position and rule version may suffice if output isn't committed yet |
| Dedup | Seen ID set and expiration, or equivalent exact storage |
| GroupBy/SUM/COUNT | Per-key accumulators, overflow policy, and contributed groups |
| Two-source join | Cursors **of both** sources, buffered pending records, and state/index |
| Top-k/sort | Heap/run files/merge state and positions of all sources |
| Event-time windowing | Per-window state, watermark/timer/lateness, and source progress |
| Sink write | Transaction/idempotency info or committed output state |

Snapshotting a standalone `HashMap` is insufficient for recovery if outputs or cursors advanced independently. Across multiple partitions, take a **consistent checkpoint across all related components**, not just a global `lastOffset`.

### Choosing Between Checkpoints and Smaller Units

In many batch pipelines, smaller independently committed units are easier to operate than deep per-worker checkpoints. Yet tiny units raise file counts, transactions, and scheduling overhead. Weigh the cost:

```text
Expected retry cost
  ≈ rework volume after failure
     × cost per record
```

Compare against the overhead of building manifests, snapshotting state, syncing state, and verifying each unit. No single unit size fits all workloads.

## 10. Inter-Unit Dependencies and Aggregation Correctness

**Not every operation can be split arbitrarily into independent units.**

### 10.1. Mergeable Aggregations

For `SUM` and `COUNT`, each unit can emit a partial aggregate and merge later:

```text
U-27 -> Summary(count=2, sum=3700)
U-28 -> Summary(count=2, sum= 200)

GRAND -> Summary(count=4, sum=3900)
```

**Merge only committed partials**, each unit once. If a mutable global sum is incremented directly after each worker finishes, a crash before recording the manifest lets retries add it again. Better to build the global report from **immutable committed artifacts**, or use transactions/idempotency enabling partial merges.

### 10.2. Averages, Distincts, Percentiles, and Top-K

- `AVG`: store per-unit `sum` and `count`; **never** take an unweighted mean of unit AVGs.
- `COUNT(DISTINCT customerId)`: summing per-unit distinct counts is **wrong** if a customer spans units; use a batch-wide exact set, key partitioning, or an approved error-bounded distinct structure.
- Top-k: per-unit candidates must merge under the exact comparator; never concatenate lists and take the first k rows by worker completion order.
- Exact percentiles: typically require merging sorted runs or full-data structures; never average per-unit medians.
- Batch-wide dedup: if one `eventId` can appear in two units, local dedup does not guarantee a single contribution across the whole report.

### 10.3. Joins and Data Ordering

One-to-many joins can multiply source rows. If a reference table has unexpected duplicate keys, even committing each unit once still multiplies joined revenue. Verify cardinality, keys, and version of mapping tables.

Algorithms like `groupingBy`, `Stream.sorted()`, or `parallelStream()` do not create a resume protocol. Java Collections/Stream API process data in the JVM; recoverability must be engineered at the job, storage, and coordinator layers.

## 11. Parallel and Distributed Execution

When multiple workers take units concurrently, orchestration must prevent two workers from publishing the same unit:

1. Coordinator grants a **lease** or temporary ownership to one worker/attempt.
2. Worker writes results to its own staging path, e.g., `(unitId, attemptId)`.
3. Once written, worker reconciles count/checksum/fingerprint.
4. Coordinator or storage performs **compare-and-set/transaction/commit protocol** so only one attempt wins.
5. An old worker whose lease expired cannot overwrite newer results; use **fencing tokens** if slow writers may wake up late.

**A lease alone is insufficient** if an old worker keeps writing past expiration. Enforce checks on the sink/commit path that reject expired attempts before corrupting valid results.

### Non-Contiguous Checkpoints

| Unit | Worker | Status |
|---|---|---|
| A | W1 | COMMITTED |
| B | W2 | FAILED |
| C | W3 | COMMITTED |
| D | W4 | RUNNING |

On restart, the system must **skip A and C**, retry B, and check whether D actually committed. A single `lastUnit = C` variable fails to represent this state.

### Resource Risks

- **Hot partition:** a huge unit slows down one worker; shard or split work while keeping dedup/join contracts intact.
- **Output fan-out:** many-to-many joins can inflate outputs multiples larger than inputs.
- **Small files:** too many units increase metadata, open file handles, and scheduling overhead.
- **Contention:** many workers scanning DBs, loading mappings, or hitting sinks simultaneously can degrade throughput.
- **State pressure:** frequent checkpoints of huge `HashMap`s stress RAM, GC, and I/O.
- **Backpressure:** if downstream lags, cap in-flight units, batch sizes, and write concurrency.

Cap workers and prioritize live streams when batches share infrastructure. Safe restart does not mean blindly retrying at maximum rate while storage is down.

## 12. Differences Between Batch Resume, Streaming Checkpoint, and Backfill

| Scenario | Primary Boundary | Notable Mechanism |
|---|---|---|
| Batch from immutable file set | Committed file/unit/partition | Manifest, fingerprint, idempotent output |
| Batch reading one sequential source | Offset/cursor + state | Checkpoint aligned with data prefix |
| Continuous streaming | Source positions + operator state + sink | Framework checkpoints, timers, watermarks, replay |
| Historical backfill while live updates run | Source snapshot + CDC position + logic version | Staging, catch-up, revisions/upserts, controlled publish |

Batches have finite inputs and end, so **final reports usually build only once all required units commit**. Streaming has no natural end; with event-time windows, checkpoints also hold window/timer state and late-event policies.

A business day already published by batch that later receives corrections or late events should not always "resume" the old job. You may need a **new versioned recompute/backfill** for affected partitions, or verified idempotent deltas. Never silently edit a committed artifact without updating versions, fingerprints, and downstream tables.

### When the Same Record Reappears

If an initial batch commits unit A and streaming later redelivers an event belonging to A, you need an **identity and dedup contract** spanning both paths. Having separate checkpoints on each path does not automatically guarantee one event contributes once to combined totals.

## 13. Practical Restart Workflow

```mermaid
flowchart TD
    A[Restart job with jobId and version] --> B[Read manifest and unit todo list]
    B --> C{Unit has valid commit?}
    C -->|Yes| D[Read/verify output; SKIP]
    C -->|No| E[Choose retry or restore checkpoint]
    E --> F[Verify source/version and write rights]
    F --> G[Process into staging/temp output]
    G --> H[Reconcile count/checksum/schema]
    H --> I{Valid?}
    I -->|No| J[FAILED; report error and keep old output]
    I -->|Yes| K[Publish output + marker per commit protocol]
    K --> L[COMMITTED]
    D --> M{All units committed?}
    L --> M
    M -->|No| C
    M -->|Yes| N[Merge from committed artifacts]
    N --> O[Reconcile and publish whole-batch result]
```

The diagram shows logical flow; across thousands of units, selection and execution run via scheduler/worker pools rather than a single-unit loop.

### Why Verify Before Skipping?

A manifest may say COMMITTED while the output file was deleted after a storage fault. A file may exist yet come from `mappingVersion=v2` while the current job requires v3. A unit may share a name while the source was swapped with different bytes. In all such cases, **checking `Files.exists()` alone is insufficient**.

Checks should include source identity, logic/reference versions, schema, checksum or transaction snapshot ID, row counts/summary values, commit status, and part completeness.

## 14. Verifying Results After Resume

### Core Invariant

For a fixed input set and identical processing version:

```text
Result(single run from start)
  = Result(restarted across multiple failures and resumed)
```

Equality must follow the **output contract**. For summary tables, compare every key and value. For ordered outputs, compare order under the defined comparator. For unordered outputs, compare **multisets** of records rather than file order dependent on worker timing.

For independently partitioned `SUM`/`COUNT` operations:

```text
sum(all committed unit totals) = sum(valid input contributions)
count(all committed unit counts) = count(valid input records)
```

Verify the "independently partitioned" premise: no record counted twice across units, none missing, no erroneous join multiplication, and identical filter/dedup rules.

### Fault Test Matrix

| Test | Expected Outcome |
|---|---|
| No initial output | Every unit runs and commits |
| Second run without input change | Every valid unit skipped; equivalent output |
| Crash before creating temp | Unit reruns |
| Crash mid-temp write | Temp never used to skip |
| Crash after temp write, before publish | Retry creates no duplicate valid output |
| Crash right after atomic publish | Resume recognizes unit already committed |
| Committed file truncated/checksum altered | Do not skip; report controlled error |
| Logic version changed | Do not reuse results from old version |
| Source snapshot/fingerprint changed | Do not reuse old results; require new run/version |
| Two workers run same unit | At most one attempt commits |
| A and C done while B fails | Retry B; do not skip B via max progress |
| Batch with empty unit | Validly commits `count=0` and `sum=0` |
| Overflow during sum | Error raised; never publish wrapped numbers |
| Duplicate record across units | Caught by reconciliation or shared dedup |
| Join mapping multiplies rows | Row count/monetary sum must be checked |
| Sink written, commit marker absent | Retry respects idempotency/transactions |
| Restart after source retention expired | Report un-replayable; do not pretend success |

### Source and Logic Quality Checks

Log on each run: `inputFiles`, version/ETag/snapshot ID, `rowsRead`, `rowsRejected`, `rowsAccepted`, unit list, `mappingVersion`, `schemaVersion`, checksums, sums by currency, and dedup counts. These numbers distinguish resume bugs from business logic errors.

If source errors or input mutations occur, **never hack metadata to force a skip**. Regenerate results under the right version from a verifiable source and publish via proper protocol.

## 15. Metrics and Operational Observability

| Metric | Question Answered |
|---|---|
| `units_total` / `units_committed` | How many units remain incomplete? |
| `units_retried` / `attempts_failed` | Are failures concentrated in source, transform, or sink? |
| `committed_output_bytes` | How fast is committed output growing? |
| `last_successful_checkpoint_age` | How long since a valid recovery point? |
| `resume_skipped_units` | How much redundant rework was safely avoided? |
| `resume_replayed_rows` | How much input had to rerun on failure? |
| `input_fingerprint_mismatch` | Did source data mutate relative to manifest? |
| `output_integrity_failures` | Were result files/partitions corrupted or lost? |
| `unit_duration_p95` / `bytes_per_unit` | Are there oversized/hot units? |
| `inflight_units` / `write_queue_depth` | Is the system experiencing backpressure? |
| `final_reconciliation_diff` | Does final total diverge from verification source? |

Alert on repeatedly failing units, stale checkpoints, low storage space, and rising retry counts. Never attach `eventId` or every unique key as metric labels due to extreme cardinality; log/audit specific failures separately per policy.

## 16. Common Mistakes

1. **Using percent progress or max unit ID instead of committed set.** Out-of-order units hide gaps.
2. **Marking COMPLETED before durable output write.** Restarts skip nonexistent data.
3. **Writing output before marker without idempotency.** Crashes between the two cause duplicates on retry.
4. **Treating temp files as valid output.** Files can be truncated or unverified.
5. **Checking only file existence.** Skipping source fingerprint, version, checksum, and part completeness.
6. **Splitting units by file/day while deduping only inside each unit.** Cross-unit duplicates slip into totals.
7. **Adding partial aggregates straight into a global counter on each retry.** One unit contributes twice.
8. **Not tracking schema/mapping/FX versions.** Resuming old results under new rules breaks reproducibility.
9. **Using one scalar cursor for multiple parallel partitions.** Offset doesn't represent the same data prefix.
10. **Assuming local file atomic rename gives DB transaction guarantees.** External side effects still need protection.
11. **Using leases without fencing.** Stale workers commit late after ownership moved.
12. **Scanning mutable sources without freezing snapshots.** Same unit sees different data on reread.
13. **Maximizing worker count while ignoring backpressure.** Overloads sink and source, increasing latency and errors.
14. **Testing only happy paths.** Failing to test crashes before/after every commit step.
15. **Assuming checkpointed state makes business calculations right.** Join fan-out, multi-currency sums, and mapping bugs still need QA/reconciliation.

## 17. Practice Exercises

**Exercise 1 — Progress gaps.** A job has U-01 and U-03 COMMITTED, U-02 FAILED, U-04 PENDING. List units to run after restart and explain why `lastCompleted=U-03` is wrong.

**Exercise 2 — Crash between operations.** A worker wrote DB output yet died before writing the COMMITTED marker. If retry runs `amount = amount + delta`, what happens? Design an idempotent or transactional strategy to prevent the bug.

**Exercise 3 — Fingerprint verification.** A source file keeps the same path while its bytes change since the last run. Explain why a filename-based `unitId` is insufficient; propose binding source version/ETag and logic version.

**Exercise 4 — Java.** Extend `ResumableBatchDemo` so each unit produces `Map<category, sumCents>` instead of a single total; persist results in deterministic key order, add checksums, and verify that group sums equal the unit total.

**Exercise 5 — Mid-unit resume.** One unit processes 10 million records. Propose a `(nextOffset, mapAccumulator, dedupState, ruleVersion)` snapshot, atomic persistence, and conditions preventing double-counting on replay.

**Exercise 6 — Cross-unit dedup.** Units for Nov 27 and Nov 28 share an `eventId` due to source redelivery. State when two records are true duplicates and two partitioning/state approaches that preserve accurate counts alongside per-unit resume.

**Exercise 7 — Multiple workers.** Two workers get assigned unit A because the first worker's lease expired. The first worker was slow and wakes up later. Design lease + fencing or commit CAS so only one result publishes.

**Exercise 8 — Final aggregation.** Each unit outputs `count`, `sum`, and `average`. Why can't you take a simple average of unit averages? Which accumulators must be kept for merging?

**Exercise 9 — Correctness.** A crash-free run over 100 units outputs 1,000 result rows. After killing/restarting at 10 different spots, the job still outputs 1,000 rows. Why isn't row count comparison enough? Explain how to compare contents, keys, occurrences, source versions, and monetary totals.

**Exercise 10 — Operations.** A batch processes 2 TB split into 50,000 units. Balance unit size, worker count, metadata cost, checkpoint frequency, staging capacity, and write rate to minimize retry cost without overloading the system.

### Hint for Exercise 1

Only **U-01 and U-03** are skipped after verifying committed artifacts and metadata. U-02 must retry, and U-04 runs for the first time. "Highest completed ID" ignores missing units in the middle.

## 18. Key Takeaways

**Resuming batches from completed work is a commit and consistency problem**, not just progress tracking. Choose units with stable boundaries, persist source identity/logic version, build outputs in staging, verify, and publish **output together with completion proof** via an appropriate protocol. On restart, skip only units that are committed **and still verifiable**; uncommitted parts must retry/restore safely.

In DATA_PROCESSING, resume mechanisms must preserve keys, dedup records, grouping/join state, time rules, and mapping versions while avoiding double-merging partial aggregates. Sequential batches can use offset + state checkpoints; parallel multi-unit batches should manage per-unit manifests; external sinks require real transactions or idempotency. Mark a job complete only once **all mandatory units commit, totals are built from valid parts, and results reconcile against source data**—even across one or more failures.
