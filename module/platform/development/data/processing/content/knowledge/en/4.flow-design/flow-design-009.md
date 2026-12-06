# Designing Checkpoints and Result Publication Boundaries

A **DATA_PROCESSING** pipeline can normalize, filter, transform, join, group, and aggregate data completely accurately in memory and still produce wrong results if the process stops mid-flight. If input read progress is saved before writing results, a restart can **drop** records. If results are written before saving progress, a restart can **reprocess duplicates**. If a batch publishes part of its data before the entire batch finishes, readers can observe an inconsistent report.

Therefore, in the **Flow Design** chapter, you must design two boundaries simultaneously:

1. **Checkpoint:** state consistent and durable enough for the pipeline to recover or replay data after a failure.
2. **Publication / commit boundary:** the point at which results are verified valid and become official data that other systems are permitted to read.

These two boundaries are closely connected, yet they are not the same action. This lesson focuses on defining, implementing, and verifying them across **batch, streaming, and distributed processing**, combining Java Collections, the Stream API, and principles of load throttling, state management, time windows, and failure recovery.

## 1. How Checkpointing Differs from Publishing Results

| Aspect | Checkpoint | Publishing Results |
|---|---|---|
| Purpose | Allow resuming or replaying from a safe position/state | Allow consumers to use a consistent result |
| Question answered | "If the process dies right now, where do we restart?" | "From what point may others treat results as complete?" |
| Typical data | Source offsets, snapshot ID, operator state, window state, watermark, version metadata | Output version, manifest, transaction commit, completion marker, current-result pointer |
| Audience | Orchestration engine, recovery workers, replay jobs | APIs, dashboards, reports, downstream consumers |
| Validity condition | State and source position must belong to the same consistent cut | Output has passed verification and is published under clear semantics |
| Risk if misplaced | Lost or doubly processed data | Exposing partial data, duplicate results, or half-old/half-new state |

**A successful checkpoint does not automatically mean outputs are published.** A checkpoint may record intermediate state not yet emitted; conversely, an output already written to a sink may not yet be safe for consumers to read.

A general flow:

```mermaid
flowchart LR
    A[Data source] --> B[Normalize / filter / transform]
    B --> C[Join / group / aggregate]
    C --> D[State + source position]
    D --> E[Durable checkpoint]
    C --> F[Write output to staging area]
    F --> G[Reconcile / quality checks]
    G --> H[Commit or switch published version]
    H --> I[Consumers read committed version]
```

The diagram describes **responsibilities**, not a rule that checkpointing must always precede staging or that every engine uses a single fixed order. In streaming, the system may need to coordinate a consistent checkpoint with sink transactions; in batch, intermediate chunk checkpoints and whole-batch publication can occur far apart.

### Four States to Distinguish

- **RECEIVED:** input has been received by the system and can be processed; no result is guaranteed yet.
- **PROCESSED:** computation finished, potentially residing only in RAM or staging.
- **CHECKPOINTED:** recovery state is durably stored and verifiable.
- **PUBLISHED:** valid results have crossed the publication boundary; consumers may access them per contract.

A record can be computed and captured in a checkpoint without yet appearing in a report; conversely, written output may still require reconciliation and commit before becoming readable. Never infer a downstream state solely from an earlier state.

## 2. Defining "Complete" from the Consumer's Perspective

Before placing checkpoints, lock down the **unit of publication**. It could be:

| Unit | Example | What Consumers Expect |
|---|---|---|
| One record | Normalized result of an event with a known ID | One event is neither dropped nor doubly written on retry |
| One micro-batch | 10,000 records in a processing batch | Read the entire batch or none of it, if the contract requires atomic batches |
| One window | Total revenue per event-time minute | Results carry preliminary/final status with clear late-update rules |
| One day / partition | Revenue report for Nov 29 | Read one consistent version, never mixing old and new data |
| A multi-table snapshot | Joined orders and payments plus summary | Tables/stages align on version and data scope |

For example, "batch completed" should mean: run inputs are pinned, valid records were processed per rules, figures reconciled, outputs committed, and the active version pointer points to that result. "Finished calling `collect()`" or "wrote CSV file to disk" is not enough.

A publication contract must specify **who** may view outputs, **when** they may view them, **which unit** must remain atomic, how **versions** are identified, how **errors** are reported, and **policies for updating/retracting** published results.

## 3. What Must a Checkpoint Contain?

A checkpoint may be a set of files, state snapshots, or metadata transactions. Regardless of implementation, information must restore consistently.

| Information Group | Examples | Why Needed |
|---|---|---|
| **Job identity** | `pipelineId`, `jobRunId`, logic version | Avoid restoring a checkpoint from the wrong job or logic version |
| **Source position** | Kafka partition + next offset, cursor, file + byte offset, snapshot ID | Know which portion of inputs is already reflected in state |
| **Operator state** | Per-key sums, hash join state, counters, dedup keys | Avoid recomputing from zero when valid state was persisted |
| **Window state** | Window start/end, watermark, accumulators, timers | Restore event-time logic and decide when to close windows |
| **Sink coordination** | Transaction ID, epoch, output version, staging manifest | Detect which outputs were prepared/committed after a crash |
| **Integrity** | Schema version, checksum, size, checkpoint ID | Detect incomplete/corrupted or incompatible checkpoints |
| **Recovery info** | Retry generation, source snapshot fingerprint, config hash | Prevent re-reading under changed rules without a migration plan |

Exact required fields depend on engine specifics: pure batch may need only a snapshot ID and completed chunk set; stateful streaming needs **per-partition** offsets and matching state; distributed processing requires state across multiple workers/partitions captured at a consistent cut.

**Crucially:** Never save "read up to offset 1,000" while aggregate state reflects only offset 900 and treat the checkpoint as valid. After recovering from offset 1,001, records 901–1,000 will be lost from results.

### Example Checkpoint Metadata

```yaml
checkpointId: cp-0042
pipelineId: order-aggregation
jobRunId: orders-2026-11-29
logicVersion: v3
inputSnapshotId: orders-snapshot-6f3d
sourcePositions:
  - partition: 0
    nextOffset: 12001
  - partition: 1
    nextOffset: 18550
operatorState:
  version: 2
  location: durable-store://checkpoints/cp-0042/state
  checksum: sha256:<computed-checksum>
windowState:
  watermark: "2026-11-29T03:05:00Z"
sink:
  outputVersion: orders-summary-2026-11-29-v4
  publicationState: STAGED
status: COMPLETED
```

This is an **illustrative structure**, not a default schema of Java or a specific streaming engine. State paths, checksums, offsets, watermarks, and sink transactions must be managed by a mechanism guaranteeing consistency. Notice that `status: COMPLETED` describes only the **checkpoint**, while `publicationState: STAGED` indicates outputs are still unpublished.

The durable portion of a checkpoint must live outside a worker's ephemeral resources; saving a snapshot in the worker's own RAM and calling it a recovery checkpoint does nothing if the worker dies. When writing to object storage or distributed storage, verify the specific backend's guarantees for atomicity, ordering, durability, and read-after-write consistency.

## 4. Consistent Cuts and Action Ordering

A safe checkpoint must simultaneously reflect **consumed input data** and **the state produced from that data**.

```text
Input log:    ... E97 E98 E99 E100 E101 E102 ...
                         |      |
                         |      +-- checkpoint position = nextOffset(E101)
                         +--------- state aggregated up through E100

State:        aggregate(E1 ... E100)
Checkpoint:   { state(E1 ... E100), nextOffset(E101) }
Recovery:     restore state + re-read starting from E101
```

If state only reaches E99, the resume position must include E100. If a checkpoint is untrustworthy, it is safer to recover an **older** checkpoint and re-read with deduplication than to resume past what state reflects.

In multi-operator pipelines, records can be **in flight** between stages when a checkpoint triggers. Some engines use checkpoint barriers to align and may capture in-flight records; others stop/synchronize batch phases. You cannot arbitrarily pair "latest source offset" with "latest state" from independent workers and assume they form a consistent snapshot.

**Principle:** a checkpoint ID must represent a shared logical cut with explicit recovery rules. With multiple sinks, record which sinks prepared and which committed so recovery never publishes half a table.

## 5. Publication Boundaries in Batch: Staging Then Switching Versions

Suppose a daily batch runs: read order snapshot → normalize → filter invalid orders → join catalog → aggregate by group → emit revenue report.

A viable workflow:

1. **Freeze input scope:** identify snapshot ID or list of file versions. Never read a changing directory without recording the exact scope.
2. **Compute in an unpublished area:** write outputs to a staging directory/table keyed by `jobRunId`, without overwriting live results yet.
3. **Checkpoint recoverable chunks:** after each chunk succeeds, write a marker holding source version, chunk ID, and corresponding state/output; recover only chunks with durable, verified data.
4. **Quality checks:** input vs. filtered/rejected counts, unmatched join keys, pre/post-transform totals, checksums/schemas, value bounds, duplicates.
5. **Finalize the new version:** close all files/transactions and write a manifest listing outputs, version, and checksums.
6. **Publish:** execute an atomic commit or switch the `CURRENT` pointer / partition version **using guarantees supported by the backend**.
7. **Expose to consumers:** consumers always resolve the published version and read consistently throughout a query.
8. **Clean up per policy:** remove abandoned staging files after checking checkpoints and safe retention windows.

Example versioned layout:

```text
reports/
├── versions/
│   ├── run-20261128/
│   │   ├── part-000.csv
│   │   ├── part-001.csv
│   │   └── manifest.json
│   └── run-20261129/
│       ├── part-000.csv
│       ├── part-001.csv
│       └── manifest.json
├── CURRENT                # contains the published version ID
└── staging/
    └── run-20261130/      # hidden from readers
```

When publishing via a pointer, readers must **read `CURRENT` once** per query and use that exact version throughout; never re-read `CURRENT` between files, or a reader can mix two versions. Updating the pointer must be atomic to readers and run only after every file of the new version is durable and accessible.

Not all filesystems, object stores, or catalogs support atomic renames or compare-and-swap identically. On object stores, you often need a **manifest, transaction log, or catalog** with verified publication semantics rather than treating multi-file renames as a transaction.

### Do Not Let Chunk Checkpoints Automatically Publish the Whole Report

A checkpointed chunk indicates the pipeline may skip reprocessing that chunk. It does not certify the whole report is ready. If a batch has 10 chunks and fails after 9, reruns can leverage the 9 chunk checkpoints while consumers continue seeing the previous report version until chunk 10 completes and the new version commits.

If business allows incremental publishing, choose a **smaller unit of publication**, such as per-partition/day or micro-batch, paired with completeness flags and matching consistency requirements. Never silently weaken a contract from "all-or-nothing batch" to "partially visible".

## 6. Java Example: Computing with the Stream API and Publishing a Versioned File

The Java 17 snippet below illustrates two independent parts: grouping and summing with Collections/Stream API, then writing a versioned file and **updating the `CURRENT` pointer via atomic move**. The example assumes a single writer, a local filesystem supporting `ATOMIC_MOVE` on the same volume, validated group keys, and an immutable input snapshot.

```java
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

public class VersionedReport {
    record Order(String group, BigDecimal amount, boolean valid) {}

    static Map<String, BigDecimal> summarize(List<Order> snapshot) {
        return snapshot.stream()
                .filter(Order::valid)
                .collect(Collectors.groupingBy(
                        Order::group,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Order::amount,
                                BigDecimal::add)));
    }

    static void publish(Path root, String version, String serializedReport)
            throws IOException {

        // Version comes from jobRunId/snapshot and is validated before use as a filename.
        if (!version.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IllegalArgumentException("Invalid version");
        }
        Path versionsDir = root.resolve("versions");
        Files.createDirectories(versionsDir);

        // Write to a temp file on the same filesystem; never expose partial writes.
        Path tmpData = versionsDir.resolve(version + "." + UUID.randomUUID() + ".tmp");
        Path finalData = versionsDir.resolve(version + ".txt");
        Files.writeString(tmpData, serializedReport, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

        // A version is immutable: do not overwrite an already existing version.
        if (Files.exists(finalData)) {
            Files.deleteIfExists(tmpData);
            throw new IllegalStateException("Version already exists: " + version);
        }

        try {
            Files.move(tmpData, finalData, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            Files.deleteIfExists(tmpData);
            throw new IOException("Atomic publish not supported by filesystem", e);
        }

        // Update the publication pointer only after the version file is completely written.
        Path tmpPointer = root.resolve("CURRENT." + UUID.randomUUID() + ".tmp");
        Files.writeString(tmpPointer, version + "\n", StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
        try {
            Files.move(tmpPointer, root.resolve("CURRENT"),
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException e) {
            Files.deleteIfExists(tmpPointer);
            throw new IOException("Atomic pointer update not supported", e);
        }
    }

    public static void main(String[] args) throws IOException {
        List<Order> snapshot = List.of(
                new Order("books", new BigDecimal("100.00"), true),
                new Order("books", new BigDecimal("50.00"), true),
                new Order("games", new BigDecimal("200.00"), true),
                new Order("games", new BigDecimal("999.00"), false));

        Map<String, BigDecimal> totals = summarize(snapshot);
        String report = totals.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(e -> e.getKey() + "\t" + e.getValue())
                .collect(Collectors.joining("\n", "", "\n"));

        publish(Path.of("reports"), "run-20261129", report);
    }
}
```

When successful, the report contains only `books=150.00` and `games=200.00`; `games=999.00` is filtered out due to `valid=false`. Readers read the version named in `CURRENT` and then open `versions/<version>.txt`.

**Limitations to understand before production:**

- This illustrates **versioned publishing on a local filesystem**, not a distributed transaction. `Files.move(..., ATOMIC_MOVE)` requires a backend supporting atomic renames; it does not automatically apply to object stores, cross-volume moves, or virtual filesystems.
- The code assumes **a single writer** and a fresh version name; checking `Files.exists` cannot replace distributed locks or compare-and-swap under competing writers. When restarting with the same version, reconcile contents/checksums and recover idempotently rather than blindly overwriting.
- To guarantee **durability after power loss**, flush data and directory metadata per filesystem capabilities (e.g., `FileChannel.force` and parent-directory sync where supported by the OS), alongside real crash testing. Atomic rename and durability are distinct properties.
- Tab-concatenated formatting works only if keys contain no delimiter characters; production systems should use proper CSV escaping/serializers or schema-backed formats with checksums and manifests.
- The code does not store checkpoints, track source/offsets, retry, or garbage-collect. Its goal is separating **computation** from **publication** and preventing readers from seeing half-written files.

When outputs live in a relational database, replace file pointers with a transaction: write/upsert into a versioned table, reconcile, then atomically update an "active version" pointer row and commit. When committing across multiple independent tables/systems, use a cross-sink coordination mechanism instead of assuming separate operations yield global atomicity.

## 7. Streaming: Read Position, State, and Outputs Must Coordinate

A streaming consumer may read an immutable log, update aggregate state per key/window, and write to a sink. After any failure, the engine must recover so outputs are neither lost nor duplicated beyond the contract.

Consider an event `E100`:

```text
A. Receive E100
B. Update revenue sum in state
C. Write/commit result to sink
D. Save checkpoint or commit offset
```

Typical failure points:

| Where Failure Occurs | What Remains | Risk on Restart |
|---|---|---|
| Before B | E100 not yet reflected in state | Must re-read E100 |
| After B, before checkpoint | New state exists only in RAM | Restores older snapshot and re-reads |
| After C, before D | Sink may already reflect E100; offset is old | Re-reading E100 can write **duplicates** |
| After D without durable C | Offset advanced while output is missing | E100 can be **lost** from sink |
| Mid-checkpoint write | Partial snapshot | Must discard incomplete checkpoint and restore prior valid one |

Thus, "periodically committing offsets" alone does not guarantee exact processing. In stateful streaming, checkpoints must bind **source position with state**, while coordinating sink commits or requiring idempotent sink writes.

### Three Common Delivery Guarantees

- **At-most-once:** data may be lost on failure without active replay; fits non-critical telemetry, unsuitable for financial reconciliation.
- **At-least-once:** accepted records are reprocessed if needed, potentially producing duplicate sink effects. Requires **idempotency/dedup** for accurate business results.
- **Exactly-once effect:** a valid event produces exactly one observable output effect within declared boundaries. Requires consistent checkpoint/state **and** transactions/idempotency across all involved sinks; an engine's "exactly once" flag does not automatically cover external APIs, emails, databases, or files.

A sink upserting by a stable key (`eventId`, `windowKey+version`, or business result key) can make reprocessing the same event safe. However, **upserting a computed total** differs from **adding to a running total**: re-executing `total = total + amount` can still double-count without idempotency keys or transactions. Choose semantics based on output shape.

### Coordinating Checkpoints and Sink Transactions

An engine may follow a conceptual protocol:

```text
[Consume inputs & update state]
             |
             v
[Prepare snapshot and sink transaction for checkpoint k]
             |
             v
[Checkpoint k completes durably across entire pipeline]
             |
             v
[Commit output transaction/version associated with k]
             |
             v
[Readers see committed output; source progress safely recorded]
```

Exact timing of sink commits, source acknowledgements, and transaction recovery depends on the engine and connector. In two-phase commit, if a checkpoint completes yet the sink transaction has not committed before a crash, recovery needs metadata to **properly finish or abort the transaction**; otherwise outputs can disappear or duplicate.

Never mark a checkpoint complete merely because individual workers wrote local files. Ensure all operators and source positions belong to **the same checkpoint ID**, with deterministic recovery paths for mid-step crashes.

## 8. Time Windows and Provisional vs. Final Results

In event-time streaming, per-minute totals may have to wait for the watermark to pass window end. You can emit **provisional** results early, followed by **revised** outputs when late events arrive.

Example revenue window `[10:00,10:01)`:

| Observation Time | Events Received | Result | Status |
|---|---|---:|---|
| 10:01:02 | E1 = 100 | 100 | Provisional |
| 10:01:15 | E2 = 200 (event time 10:00:58) | 300 | Updated |
| After watermark + lateness policy allow closing | No further late events accepted under contract | 300 | Final per policy |

This does not imply the system guarantees every event in the universe has arrived; **FINAL** simply means data closed under **published progress and lateness policies**. Historical corrections beyond allowed lateness require dedicated correction versions or reconciliation flows.

A useful output key is `(metric, windowStart, windowEnd, dimensionKey)` with an increasing `version`. Readers can apply:

- **Last-write-wins by strictly ordered version**, only when version comparison and concurrency controls are guaranteed.
- **Upsert of the new total value**, preventing repeated additions upon window re-emissions.
- **Changelog / retraction**, when downstream supports retracting prior values before applying new ones.
- **Versioned snapshots**, when consumers need finalized reports without seeing partial updates.

Checkpoints must retain state and timers for active windows; never purge state before late-data policies and output versioning complete. Retaining too long inflates key/window counts, bloating checkpoint RAM/disk. **Watermark, state TTL, allowed lateness, and backpressure** designs must align with the unit of publication.

## 9. Joins and Aggregates: Where Consistency Breaks Most Easily

### Stateful Joins

Suppose two streams `orders` and `payments` arrive out of order. The pipeline joins on `orderId` to compute paid revenue. If checkpoints save only `orders` without saving pending `payments`, a restart loses matches.

A valid checkpoint must preserve state on both sides (or support replaying both sources), bounded wait times for pending records, late-join rules, deduplication state, and corresponding watermarks/offsets.

### Incremental Aggregates

If state currently holds `sum=100` after E1, and E2 has `amount=200`:

- After processing E2, state = 300.
- If the sink already added 200 before the checkpoint advanced, E2 gets replayed.
- If code executes `sum += 200` on restored state holding 300, or the sink adds 200 again, the result becomes 500.

Solutions depend on where state and sinks live: restore state and offsets consistently, deduplicate by event ID, or write **versioned absolute values** of the windowed aggregate instead of issuing non-idempotent increment commands. Checkpointing after `collect` but before output completion does not solve this by itself.

### Java Collections / Stream API Compute Values, Not Commit Boundaries

`stream().filter(...).map(...).collect(...)` provides neither transactions, distributed checkpoints, nor exactly-once delivery. For small batches, you can compute aggregates in RAM and publish the whole version. For large datasets or continuous streaming, manage snapshots/chunks, durable state, sinks, and sources independently of the Java Stream API.

Avoid collectors with external side effects inside `map`/`peek`, such as sending DB write requests mid-computation: if the pipeline fails halfway, tracking which outputs were written for replay becomes hard. Separate **pure transformations** from **staged/committed side effects** with identifiers and retry policies.

## 10. Checkpoints in Distributed Processing

When a pipeline spans multiple workers, workers may process different partitions at different speeds. Checkpoints must handle concurrently:

- **Partition ownership:** which worker owns each partition at checkpoint time; is partition rebalancing allowed on recovery?
- **Keyed state:** which state lived on old workers and how it transfers to new workers; are state schema/serializer versions compatible?
- **In-flight records:** are records mid-transit between two operators at checkpoint time replayed or snapshotted?
- **Shuffle and skew:** hot-key partitions delay checkpoint barriers; how are checkpoint timeouts handled?
- **Multi-sink writes:** when publishing simultaneously to a database and object storage, what commit order prevents consumers from seeing half-old/half-new versions?
- **Commit authority:** use epochs, fencing tokens, or coordinators to stop stale (zombie) workers from committing outputs after a new worker takes over.

Adding workers can raise throughput while also increasing state checkpoint size, network traffic, coordinator load, and in-flight data. If one slow worker stalls barrier alignment, backlogs and window delays grow. Therefore, tests must cover **worker loss, rebalances, failed checkpoints, and slow sinks**, not just steady-state throughput.

For multiple sinks lacking a shared transaction, use a **logical publish manifest** switching to PUBLISHED only once all sinks are prepared, and require consumers to read strictly via the manifest/version. If consumers query individual sinks directly without checking versions, the manifest cannot guarantee global consistency.

## 11. Failure Modes and Safe Recovery

| Failure Scenario | Safe Recovery | What to Verify |
|---|---|---|
| Worker dies before writing checkpoint | Restore previous completed checkpoint and replay input | No records omitted that state did not reflect |
| Partial checkpoint write | Discard incomplete checkpoint, use prior valid snapshot | Clear metadata/checksums and completion flags |
| Output written to staging, not committed | Resume/verify staging version or purge per retention | Consumers never see partial outputs |
| Output committed, source offset not updated | Replay safely using idempotent sink or transaction recovery | Zero duplicate business effects |
| Source offset advanced, output not durable | Redesign ordering/coordination; recover from proper checkpoint | No data lost past acknowledged position |
| Sink commit succeeded yet client timed out | Query commit status by transaction/version ID before retrying | Retries do not create duplicate entries |
| Continuous retries on broken dependency | Bounded backoff, circuit breaker/backpressure, dead-letter per contract | Queues stay bounded; errors stay visible |
| State schema changed between deploys | Deterministic migration or compatible checkpoint with rollback plan | Never decode old state under wrong format |
| Old worker revives after failover | Fencing/epoch and new commit authority | Zombie worker cannot publish stale outputs |
| Checkpoint store unreachable | Halt acks/commits when no safe mechanism exists | Never continue blindly with ungrounded state |

**Replayability is a prerequisite for many recovery plans.** If a source is an unbuffered socket with no history, checkpointing offsets cannot re-read vanished records. Evaluate durable logs, raw event archival, or explicit at-most-once data-loss acceptance. Moreover, source retention must exceed maximum downtime plus required replay lookback under the contract.

## 12. Choosing Checkpoint Frequency and Resource Bounds

Checkpointing every event spikes I/O and overhead; checkpointing too infrequently forces large replays after failures, lengthening recovery time.

Hypothetical example at a steady **2,000 events/sec**:

| Checkpoint Interval | Events Potentially Requiring Replay on Failure Right Before Next Checkpoint (Time Factor Only) |
|---|---:|
| 5 seconds | ~10,000 |
| 30 seconds | ~60,000 |
| 2 minutes | ~240,000 |

This is purely a **rough upper bound based on input rate and interval** in a simplified model, excluding in-flight data, aborted checkpoints, and restart latency. Real replay cost depends on snapshot write location, catch-up throughput, join state, sinks, and input reread speed.

Resource trade-offs to balance:

| Parameter | Lower Value | Higher Value |
|---|---|---|
| Checkpoint interval | Less replay, higher I/O, CPU, and write amplification | Less I/O, longer recovery, backlog lag risk |
| State retention/TTL | Saves RAM/disk, may miss late events | Better late-data corrections, larger state footprint |
| Retained snapshot count | Lower storage cost, fewer fallback points | More recovery points, higher storage cost |
| Concurrency | Less contention, potentially lower throughput | Potentially higher throughput, more contention and checkpoint overhead |
| Queue/buffer limits | Engages backpressure sooner | Absorbs bursts better, raises RAM and wait latency |

Pick checkpoint frequency according to **recovery point objective (RPO)** and **recovery time objective (RTO)** targets, measuring processing latency under both normal and burst loads. With replayable sources and idempotent sinks, RPO can target zero loss of acknowledged data while RTO still grows with large replays.

When checkpoints cannot keep pace with state growth, never expand buffers indefinitely. Throttle ingestion, tune batch/checkpoint sizes, use incremental snapshots, shard state by partition, or optimize serializers/storage based on measurements. If checkpoints fail repeatedly, alert and safely pause acks/ingestion.

## 13. Design Contract: Source, State, Checkpoint, and Publication

The example below is a **reference architecture contract**, not directly runnable Java library syntax:

```yaml
pipeline: order-revenue-summary
mode: streaming
processing:
  stages: [normalize, validate, join-category, aggregate-window]
source:
  identity: orders-topic
  position: partition_and_next_offset
  replayable: true
  retention: aligned_with_recovery_objectives
state:
  keyed_by: category_and_event_time_window
  includes: [aggregate, dedup_ids, watermark, timers]
  version: 3
checkpoint:
  interval_seconds: 30
  storage: durable_checkpoint_store
  completion: consistent_source_positions_and_operator_state
  incomplete_snapshot: reject
sink:
  output_key: [category, window_start, window_end]
  write_mode: versioned_upsert
  retries: bounded_and_idempotent
publication:
  reader_visibility: committed_versions_only
  provisional_window_updates: allowed_with_version
  finalization: after_watermark_and_lateness_policy
  checkpoint_sink_coordination: required
failure_policy:
  restart_from: last_complete_compatible_checkpoint
  replay: from_checkpointed_source_positions
  unknown_sink_commit: reconcile_before_retry
observability:
  report: [checkpoint_success, replay_count, publish_lag, late_events]
```

Confirm exact allowed lateness, max records/state size, concrete retention, write permissions, replicas, sink transactions, existing readers, and rollback capability. If the sink lacks versioned upsert or coordinated transactions, revise the publication design and document actual guarantees. Never label a pipeline "exactly once" simply because an engine config keyword uses that phrase.

## 14. Observability, Alerting, and Testing

### Operational Metrics to Track

| Metric | Meaning |
|---|---|
| `checkpoint_duration_seconds` | Time to build and finalize a checkpoint |
| `checkpoint_success_total` / `checkpoint_failure_total` | Checkpoint success and failure rates |
| `last_successful_checkpoint_age_seconds` | Age of the most recent safe recovery point |
| `checkpoint_state_bytes` | State size and growth over time |
| `replayed_records_total` | Volume reprocessed after failures |
| `sink_commit_failures_total` / `unknown_commit_total` | Failed or ambiguous commit outcomes |
| `published_version` / `publication_lag_seconds` | Active version and lag to publish results |
| `unpublished_staging_bytes` | Volume of unfinalized outputs, resource leak risk |
| `source_lag` / `queue_depth` | Backlog, signaling slow downstream or checkpoints |
| `duplicate_input_total` / `deduplicated_total` | Replay rate and deduplication effectiveness |
| `window_revision_total` / `late_event_total` | Re-publication frequency caused by late arrivals |
| `recovery_duration_seconds` | Time from restart until catching up with live progress |

Measure **end-to-end latency until results are published**, not merely operator execution time. If checkpoints succeed regularly yet publication lag steadily climbs, the pipeline may still miss its latency SLA.

### Acceptance Scenarios to Exercise

1. **Happy path:** feed known sample data, compute totals via reference algorithm, verify outputs and manifest/version.
2. **Crash before checkpoint:** halt after updating RAM state, recover, ensure zero lost records.
3. **Crash mid-checkpoint:** interrupt snapshot writing intentionally; engine discards partial checkpoint and restores prior valid one.
4. **Crash after sink commit, before offset ack:** replay and confirm no double-counting; reconcile input/output counts.
5. **Crash after staging, before publication:** readers see only previous version; staging remains hidden.
6. **Crash right during version switch:** readers see a single consistent version; recovery accurately queries commit state.
7. **Sink returns timeout after actually committing:** query transaction/version ID before retrying.
8. **Competing writers:** fencing or compare-and-swap blocks stale writers from overwriting newer results.
9. **Late events and window replays:** provisional/revised/final outputs carry versions without double-adding.
10. **Large state, skewed partitions, and backpressure:** measure checkpoint duration, RAM, disk, I/O, queue lag, and recovery under rising load.
11. **Schema / state serializer change:** test restoring an old checkpoint under a new version with deterministic migration.
12. **Full cluster recovery:** kill multiple workers simultaneously to verify checkpoint consistency and durable outputs.

**Key reconciliation check:** for every snapshot/chunk/window, classify inputs into accepted, filtered, quarantined, duplicate, and processed; reconcile against output keys, checksums, known totals/counts, and published versions. Counting only "successful sink write requests" will not catch an output written twice for the same business transaction.

## 15. Common Design Mistakes

1. **Updating offsets before ensuring state/output is recoverable.** Crashes can permanently lose acknowledged records.
2. **Letting consumers read files still being written.** Consumers can see half batches, partial files, or unvalidated data.
3. **Treating checkpoints as publication.** Checkpoints only guarantee recoverable state; output visibility needs its own contract.
4. **Writing multiple files and assuming the set is atomic.** You need manifests, transactions, or version pointers with explicit semantics.
5. **Replaying via non-idempotent additions.** Retries double figures; use dedup, transactions, or versioned value upserts.
6. **Snapshotting worker state without aligning source positions.** Checkpoints can mix state from inconsistent logical points.
7. **Failing to distinguish provisional from final.** Late records alter published totals while consumers do not know numbers are still changing.
8. **Retaining state/checkpoints/staging indefinitely.** Memory and disk grow unchecked; enforce retention aligned with replay windows and business rules.
9. **Ignoring ambiguous commit outcomes.** A timeout after issuing commit does not tell whether it failed or succeeded; reconcile before retrying.
10. **Believing the Java Stream API automatically provides exactly-once.** The Stream API offers computational operators; snapshotting, transactions, and publication belong to the pipeline architecture.

## 16. Pre-Production Checklist

- [ ] Defined the **unit of publication** (record, chunk, window, partition, or full report) so consumers see only contract-complete data.
- [ ] Each checkpoint binds source snapshot/offsets, operator state, window/dedup state, logic version, and appropriate checksums.
- [ ] Checkpoints are marked complete only when durably and consistently persisted; partial snapshots are rejected.
- [ ] Separate staging, quality checks, and atomic publication using mechanisms genuinely supported by the backend.
- [ ] Deduplication, transactions, or fencing handle replays, retries, rebalances, and ambiguous sink commits.
- [ ] Late-event handling, watermarks, window updates, provisional/final semantics, and output versioning are specified.
- [ ] Bounded retries, backpressure, and retention keep checkpoints and state from exhausting RAM/CPU/disk.
- [ ] Metrics track checkpoint age, duration, failures, replays, publication lag, duplicates, and unpublished staging volume.
- [ ] Tested crashes at critical boundaries, multi-worker recovery, schema rollbacks, and storage failures.
- [ ] Operators and consumers can verify which version is `PUBLISHED`, which is `STAGED`, and how to reconcile after failures.

**Takeaway:** **A checkpoint is where a pipeline can recover consistently; a publication boundary is where consumers may trust and use results.** A sound design links both boundaries to input positions, processing state, and sink effects—producing accurate results after crashes or replays within committed latency and resource bounds.
