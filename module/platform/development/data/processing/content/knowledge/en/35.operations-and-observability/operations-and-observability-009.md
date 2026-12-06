# Scaling Without Losing Progress or Duplicating Results

## 1. When Scaling, What Must Remain Invariant?

In the **Operations and Observability** chapter of the **DATA_PROCESSING** module, a pipeline can read data, normalize, filter, transform, group, join, and aggregate using Java Collections and the Stream API. To handle rising volume, the system often scales worker counts up/down, adjusts concurrency, moves partitions, or redistributes state across machines.

The goal is not merely higher throughput. After a **scale-out** (adding resources) or **scale-in** (removing resources), operators must be able to prove:

1. Every accepted input unit has an explicit fate: completed, quarantined/discarded per policy, or still present in a recoverable state.
2. No progress gaps are masked by offsets/checkpoints advancing too early.
3. A redelivered event does not produce **duplicate business results or side effects** beyond contract.
4. Old workers cannot overwrite new workers' state once partition ownership has transferred.
5. Aggregated state, time windows, group keys, and reference data restore consistently.
6. The system has metrics, logs/audits, and verification procedures distinguishing temporary backlog from real data loss.

Thus, **"without losing progress"** means knowing exactly where to resume and which work finished; **"without duplicating results"** means the same business unit is not published/computed twice due to retries, rebalances, or worker handoffs. These two requirements are related yet distinct.

Even a single-JVM pipeline can hit these bugs when resizing thread pools or offloading work to `CompletableFuture`; in distributed processing, risks rise due to multiple workers, separate memories, and network failures.

## 2. Distinguishing Inputs, Attempts, Results, and Progress

Before designing scaling, define **counting units**:

| Concept | Example | Why it matters |
| --- | --- | --- |
| Logical input unit | `source=orders, partition=2, offset=104` | Stable key for detecting replays and reconciling |
| Execution attempt | Worker W1 tries attempt 1, W2 tries attempt 2 | One input may have multiple attempts |
| Business side effect | Create invoice, write aggregate row, emit event | Requires an idempotency key or proper transaction |
| Published output | Output acknowledged by sink | Not synonymous with merely calling send |
| Durable progress | Last committed offset/checkpoint ID | Defines safe recovery point after restart |
| Pending state | Running batch, waiting retry, open window | Cannot be deemed complete merely because it was fetched |

**Data receipts do not equal unique outputs.** Under *at-least-once* delivery, the same `eventId` can be read multiple times. If every read executes `sum += amount` against a global total, results can double. If offsets advance before sink confirmation, a crash can skip records altogether.

Separate these milestones:

```text
FETCHED / RECEIVED  ->  PROCESSED  ->  OUTPUT COMMITTED  ->  PROGRESS COMMITTED
                          |               |
                          |               +-- sink write proof
                          +-- may exist only in RAM
```

In systems capable of committing **outputs and progress in one transaction**, the last two steps commit atomically. When a single transaction cannot span both, handle crash ambiguity explicitly via idempotent sinks, transactional outboxes, durable state logs, and reconciliation.

## 3. Two Symmetric Failures: Lost Data and Duplicate Processing

```mermaid
flowchart TD
    A["Read event E"] --> B["Transform / join / aggregate"]
    B --> C["Write result to sink"]
    C --> D{"Sink acknowledged?"}
    D -->|"Yes"| E["Commit recoverable progress"]
    D -->|"No / unknown"| F["Keep E incomplete; investigate or safely retry"]
    E --> G["Read next event"]
    F --> C
```

### 3.1. Committing Progress Too Early

Suppose a consumer receives offset 101 and writes `checkpoint=101` **before** sending output. The process crashes right after writing the checkpoint. On restart, it resumes at offset 102 and **loses the effect of processing offset 101**. This is *unintentional at-most-once*.

### 3.2. Write Succeeded Yet ACK Lost

A consumer processes offset 101 and the sink writes the result, yet the network drops before the consumer receives the ACK. Unable to commit progress, the consumer re-reads offset 101. If the sink only supports "add 100" without an idempotency key, **100 gets added twice**.

Safe design accepts that retries and replays will happen, and ensures replay side effects **do not alter confirmed logical results**.

### 3.3. Old Worker and New Worker Process Concurrently

During a rebalance, W1 handles partition P yet stalls or loses connectivity. The coordinator reassigns P to W2. W2 restores the checkpoint and begins processing. If W1 unexpectedly resumes and writes output or checkpoints, results can be overwritten, reordered, or progress regressed.

Merely sending a cancel command to W1 is insufficient: the cancel request may arrive late or never arrive. You need **fencing at the commit target**, so writes carrying a stale ownership generation are rejected.

## 4. Five Invariants for Safe Scaling

| Invariant | Verifiable statement | Violation symptom |
| --- | --- | --- |
| **I1 — Input conservation** | Every logical record is accounted for as completed, pending, or terminated per logged policy | Missing offsets, lost inputs after rebalance |
| **I2 — Checkpoints never lead results** | Durable progress never advances past records lacking durable terminal status | Checkpoint advances yet sink lacks output |
| **I3 — Idempotency** | Replaying the same business key produces no second effective side effect | Counts/sums grow when resending events |
| **I4 — Single valid owner** | At commit time, only the owner holding the latest epoch/fencing token may write | Worker W1 writes after P belongs to W2 |
| **I5 — Consistent recovery** | State, windows, offsets, and rule/reference versions align at the same recovery boundary | Post-restart totals differ from pre-restart totals |

In pipelines with `groupingBy`, one-to-many joins, or windowed aggregations, **output** record counts do not equal **input** counts. When verifying I1/I2, use uniform units or lineage connecting inputs to their derived outputs/aggregates.

I3 cannot be guaranteed solely by an in-RAM `Set` of IDs if durability across crashes is required. Tracked processed IDs need proper lifecycle, scope, retention, and persistence; if dedup state is lost or expires while events can still replay, duplicates can occur.

## 5. Checkpoints: Recording Meaningful Recovery Points

A checkpoint should identify the **unit of progress and its matching state**:

- `sourceId`, `partitionId`, or logical shard;
- offset/cursor **durably completed**, not merely read;
- schema version, ruleset version, and reference data needed to reproduce outputs;
- snapshot of group, window, dedup, timer, and watermark state when stateful;
- `checkpointId` or transaction ID, completion timestamp, and run identifier.

Example:

```json
{
  "runId": "run-2026-11-29",
  "checkpointId": "ckpt-0042",
  "source": "sales-events",
  "partition": 2,
  "lastCommittedOffset": 104,
  "rulesetVersion": "sales-v7",
  "referenceSnapshot": "customers-s42",
  "stateSnapshotRef": "state/ckpt-0042/partition-2",
  "ownerEpoch": 18
}
```

This is an **illustrative schema**, not an automatic contract of Kafka or any specific engine.

**Watch offset representation:** this article uses `lastCommittedOffset` as the last **successfully processed** offset, so recovery tries the next offset. In the Kafka consumer API, committed offsets typically mean the **next offset to consume**, i.e., `lastProcessedOffset + 1`. Mixing the two conventions causes off-by-one bugs.

### 5.1. Tracking Contiguous Progress Under Out-of-Order Completion

Suppose tasks for offsets 11, 12, and 13 run concurrently. Task 13 may finish before task 12. Do not commit milestone **13** while offset 12 lacks a terminal status, unless the system explicitly models and recovers out-of-order gaps.

A safe approach advances only the **contiguous completed prefix**. For example, if 11 and 13 finished while 12 is still running, the safe milestone stays 11. Once 12 finishes durably, the milestone advances to 13.

Concurrent offset processing within a partition thus requires an ordered completion tracker, or design preserving per-key/partition order. Adding concurrency never removes this obligation.

### 5.2. State and Checkpoints Must Share the Same Generation

For per-customer/window totals, storing only the offset is not enough. If `checkpoint=100` is saved while the aggregate map snapshot only contains data up to offset 97, events 98–100 will never replay after restart: totals are missing data. Conversely, if the snapshot already includes 100 while the checkpoint stays at 97, replay can **re-add** 98–100.

Solutions depend on architecture: checkpoint-consistent state snapshots, transactional state stores, safely replayable changelogs, or explicit dedup/retraction logic. Snapshots need IDs, checksums, and completion markers; never mark a checkpoint successful while part of its matching state remains unsaved.

## 6. Transferring Ownership with Leases, Epochs, and Fencing

A partition can be owned by one worker within a **generation/epoch**:

```text
P2: (owner=W1, epoch=17)
         |
         | rebalance or scale-out
         v
P2: (owner=W2, epoch=18)
```

Writes to checkpoints or sinks must carry the matching fencing token. If W1 sends a commit with epoch 17 after W2 receives epoch 18, the storage layer rejects it because the epoch is stale.

Distinguish:

- **Lease/heartbeat:** helps the coordinator detect workers that may have died or lost ownership.
- **Epoch/fencing token:** enables **the storage/write target** to reject late commands from an old owner, even if that worker never truly died.
- **Graceful drain:** tries to finish or stop receiving tasks before handoff; reduces replays yet cannot replace fencing during network faults.

Incrementing an in-app epoch variable **does not protect external sinks automatically**. Target transactions or APIs must enforce token/epoch checks, or route writes through a fencing-aware writer/proxy. Systems spanning multiple target resources need per-resource fencing scopes and reconciliation.

## 7. Idempotency: Duplicate Attempts Do Not Mean Duplicate Results

An operation `f` is idempotent when reapplying it leaves the contractual final state unchanged: `f(f(x)) = f(x)`. Apply this principle to **side effects**.

| Operation | Replay risk | Common design |
| --- | --- | --- |
| `INSERT` output with stable business key | Creates two rows | `UNIQUE` constraint + versioned upsert by key |
| Add to balance/revenue total | Double counting | Ledger of applied events or updates with transaction/idempotency key |
| Emit event to broker | Producer retry creates two observable messages | Stable event key, transactional/idempotent producer within scope; consumer dedup |
| Write batch file | Produces multiple output files for one run | Temp files + versioned manifest publish / atomic rename where supported |
| Call external HTTP service | Invoked twice | API accepting `Idempotency-Key` with retention/result lookup contract |
| Write windowed aggregates | Double-adds same contribution | Contribution ID, window version/revision, or deterministic total upsert |

**Idempotency keys must be defined per side effect**, not solely per run. If the same `eventId` validly produces two distinct outputs in two report types, the key can be `(eventId, outputType, ruleVersion)`. When `tenantId` scopes uniqueness, include it from an authenticated source. Never use `attemptId`, a fresh retry UUID, or current timestamp as the unique key for **the same** side effect being deduplicated.

When data changes and is intentionally reprocessed, avoid idempotency keys that silently ignore the new result. Use output versions, revisions, `supersedes` links, or explicit adjustment operations.

### 7.1. At-Least-Once and Exactly-Once

For many data sources, the real delivery guarantee is **at-least-once**: when completion is uncertain, the source redelivers. Idempotent sinks achieve effectively-once business semantics within their designed scope.

Never claim "exactly-once across the whole system" merely because you use Kafka transactions, Java `CompletableFuture`, or a streaming engine's checkpoints. End-to-end semantics depend on **transaction boundaries**: whether sources, state stores, sinks, and external side effects participate in the same mechanism. Emails, HTTP APIs, or external DBs outside the transaction boundary can still suffer duplicate side effects on replay.

An understandable pattern when using one transactional database:

```text
BEGIN TRANSACTION
  IF event_id not yet in processed_events:
      INSERT output with deterministic key
      INSERT processed_events(event_id)
  UPDATE partition checkpoint (advancing only contiguous prefix)
COMMIT
```

This is pseudocode, not runnable SQL across every DBMS. Combine it with owner/epoch checks, unique constraints, transaction conflict handling, and proper commit ordering. When source checkpoints live in a separate system, do not assume cross-system atomicity; use idempotent replays plus reconciliation or appropriate distributed transaction protocols.

## 8. Safe Scale-Out / Scale-In Procedures

### 8.1. Adding Workers (Scale-Out)

1. **Measure the bottleneck:** throughput, backlog, consumer lag, CPU, connections, and sink limits. Adding workers does not solve every bottleneck.
2. **Identify assignment units:** partitions, shards, key ranges, or stateful tasks. Partition count bounds useful partition-level parallelism in many systems.
3. **Prepare new workers:** verify schema, ruleset, config, permissions, and state/snapshot readability.
4. **Coordinate handoff:** old workers stop taking new work for transferred slices, drain or cancel cleanly, and persist safe progress.
5. **Advance epoch / revoke old authority:** coordinator assigns new owner; sinks/checkpoints block commits from stale epochs.
6. **Restore:** new worker loads matching state/checkpoints and resumes from the safe offset; accept valid replays.
7. **Verify:** offsets never regress wrongly, zero lost/duplicated outputs; consumer lag drains steadily and errors/retries stay within bounds.

Never let a new worker process a stateful partition with empty state merely because the worker booted cleanly. Until its state snapshot finishes restoring, that partition is not ready.

### 8.2. Removing Workers (Scale-In)

1. Mark departing workers **draining**; stop assigning new work.
2. Finish/persist running work within shutdown deadlines; for tasks unable to finish on time, ensure they remain replayable or durably tracked.
3. Save snapshots/checkpoints cleanly and commit progress per protocol.
4. Revoke authority via epoch/fencing, hand off partitions and recovery offsets, and only then release resources.
5. Monitor remaining workers: concurrency, queues, p95/p99, memory, lag, and load tolerance after scaling down.

With `ExecutorService`, `shutdown()` stops accepting new tasks without waiting for completion; `awaitTermination()` waits up to a timeout. `shutdownNow()` only **attempts** to interrupt tasks. If a task is in uninterruptible blocking I/O or already emitted external side effects, you cannot infer data rolled back. Graceful shutdown must pair with source/sink protocols and idempotency.

## 9. Java 17 Example: Worker Handoff, Replay, and Fencing

The example below models a source with **two partitions**, sequential offsets starting at 0. Valid records normalize `category` and publish as `Output`. The program sequentially:

1. Gives W1 ownership of both partitions, committing offset 0 of each.
2. Scales out: transfers partition 0 to W2 and partition 1 to W3 by advancing `epoch`.
3. Intentionally has W1 submit a late commit; the store rejects the stale owner.
4. Has W2 write a record successfully yet simulates a **lost ACK**, retrying that same record.
5. Runs both workers concurrently; finally verifies offsets, unique output counts, and category totals.

The program is **standalone Java 17+**, using `synchronized` to simulate atomic commits **within one JVM**. It is **not durable across crashes**: all maps live in RAM. In production, replace `Store` with a durable transactional state store/sink verifying fencing tokens on write and restoring checkpoints on worker death.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class SafeRescaleDemo {
    record Event(
        String eventId, int partition, long offset,
        String category, long amountCents
    ) {}

    record Output(String eventId, String category, long amountCents) {}
    record Lease(int partition, String owner, long epoch) {}

    enum CommitResult { COMMITTED, ALREADY_COMMITTED }

    static final class StaleOwnerException extends RuntimeException {
        StaleOwnerException(String message) {
            super(message);
        }
    }

    static final class Store {
        private final Map<Integer, Lease> owners = new HashMap<>();
        private final Map<Integer, Long> lastCommitted = new HashMap<>();
        private final Map<String, Output> outputs = new HashMap<>();

        synchronized Lease assign(int partition, String worker) {
            Lease previous = owners.get(partition);
            long epoch = previous == null ? 1 : previous.epoch() + 1;
            Lease lease = new Lease(partition, worker, epoch);
            owners.put(partition, lease);
            return lease;
        }

        synchronized CommitResult commit(Event event, Lease lease) {
            if (event.partition() != lease.partition()) {
                throw new IllegalArgumentException("Wrong partition");
            }

            // Fencing must happen BEFORE replay checks.
            if (!Objects.equals(owners.get(event.partition()), lease)) {
                throw new StaleOwnerException(
                    "Old epoch cannot commit: " + lease);
            }

            long last = lastCommitted.getOrDefault(
                event.partition(), -1L);

            if (event.offset() <= last) {
                return CommitResult.ALREADY_COMMITTED;
            }
            if (event.offset() != last + 1L) {
                throw new IllegalStateException(
                    "Offset gap: last=" + last
                    + ", incoming=" + event.offset());
            }
            if (event.amountCents() <= 0) {
                throw new IllegalArgumentException(
                    "Fixture requires positive amounts");
            }

            String normalized =
                event.category().strip().toUpperCase(Locale.ROOT);
            Output candidate = new Output(
                event.eventId(), normalized, event.amountCents());

            // Stable event key: retries create no second output.
            Output existing = outputs.get(event.eventId());
            if (existing != null && !existing.equals(candidate)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId());
            }

            // In this example, output and offset share one lock.
            // Production requires an appropriate DURABLE transaction.
            outputs.putIfAbsent(event.eventId(), candidate);
            lastCommitted.put(event.partition(), event.offset());
            return CommitResult.COMMITTED;
        }

        synchronized Map<Integer, Long> checkpoints() {
            return Map.copyOf(lastCommitted);
        }

        synchronized List<Output> outputSnapshot() {
            return List.copyOf(outputs.values());
        }
    }

    public static void main(String[] args) throws Exception {
        List<Event> p0 = List.of(
            new Event("p0-0", 0, 0, " food ", 10),
            new Event("p0-1", 0, 1, "BOOKS", 30),
            new Event("p0-2", 0, 2, "Food", 50)
        );
        List<Event> p1 = List.of(
            new Event("p1-0", 1, 0, "food", 20),
            new Event("p1-1", 1, 1, "books", 40)
        );

        Store store = new Store();

        // Before scale-out: W1 owns both partitions.
        Lease w1p0 = store.assign(0, "W1");
        Lease w1p1 = store.assign(1, "W1");
        store.commit(p0.get(0), w1p0);
        store.commit(p1.get(0), w1p1);

        // Handoff: new owners receive higher epochs.
        Lease w2p0 = store.assign(0, "W2");
        Lease w3p1 = store.assign(1, "W3");

        try {
            store.commit(p0.get(1), w1p0);
            throw new AssertionError("Stale worker was not fenced");
        } catch (StaleOwnerException expected) {
            System.out.println("stale owner rejected");
        }

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> worker2 = pool.submit(() -> {
                Event e = p0.get(1);
                store.commit(e, w2p0); // Write succeeded.

                // Simulate lost ACK: caller replays E.
                CommitResult replay = store.commit(e, w2p0);
                if (replay != CommitResult.ALREADY_COMMITTED) {
                    throw new AssertionError("Replay duplicated output");
                }
                System.out.println("replayed=" + replay);
                store.commit(p0.get(2), w2p0);
            });

            Future<?> worker3 = pool.submit(
                () -> store.commit(p1.get(1), w3p1));

            worker2.get();
            worker3.get();
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        Map<String, Long> totals = store.outputSnapshot().stream()
            .collect(Collectors.groupingBy(
                Output::category,
                Collectors.summingLong(Output::amountCents)
            ));

        if (!totals.equals(Map.of("FOOD", 80L, "BOOKS", 70L))) {
            throw new AssertionError("Wrong totals: " + totals);
        }
        if (store.outputSnapshot().size() != 5
                || !store.checkpoints().equals(Map.of(0, 2L, 1, 1L))) {
            throw new AssertionError("Lost progress / duplicate output");
        }

        System.out.println(
            "checkpoints=" + new TreeMap<>(store.checkpoints()));
        System.out.println("totals=" + new TreeMap<>(totals));
        System.out.println("outputs=" + store.outputSnapshot().size());
        System.out.println("PASS: rescale, replay and dedup");
    }
}
```

Expected output (workers may interleave, though status lines still appear before the summary totals):

```text
stale owner rejected
replayed=ALREADY_COMMITTED
checkpoints={0=2, 1=1}
totals={BOOKS=70, FOOD=80}
outputs=5
PASS: rescale, replay and dedup
```

### 9.1. Why Does This Model Preserve Results?

- **Fencing:** `assign` increments `epoch`; W1's `commit` is rejected after handoff. The check happens even before the "already committed" branch so old owners have zero effect.
- **Contiguous progress:** each partition accepts only `lastCommitted + 1`; gaps are caught instead of skipped.
- **Deduplication:** `eventId` is a stable output key. Once `p0-1` commits, replaying offset 1 is detected as already committed and emits no duplicate output.
- **Result conservation:** each unique output is normalized, then aggregated via Java Stream API `groupingBy`/`summingLong` to yield `FOOD=80`, `BOOKS=70`, verified against a precomputed oracle.
- **Concurrency:** two partitions run on a two-thread `ExecutorService`. `Store` synchronizes commits without exposing shared maps for unsynchronized mutation.

**Explicit limitations:** `synchronized` prevents concurrent interference only **within the same JVM**, does not survive power loss, and is not cross-process/cross-host fencing. `Map.copyOf` and `List.copyOf` create in-memory immutable snapshots; they are not durable checkpoints. The example also assumes contiguous offsets, unique event IDs, and at most one output per event. When records are rejected/quarantined, record their terminal disposition alongside progress. Pipelines with joins and windows must synchronize both state and lineage.

### 9.2. Upgrading This Example to a Real Service

A database-backed version can maintain logical tables:

```text
partition_ownership(
    partition_id, owner_id, epoch
)

partition_checkpoint(
    partition_id, last_committed_offset, state_snapshot_id
)

processed_event(
    input_event_id, output_key, disposition, committed_at
)

published_output(
    output_key, payload_ref, revision, commit_id
)
```

Inside one transaction, verify current epoch, offset progression, and unique constraints on `input_event_id`/`output_key`; write output, processing disposition, and checkpoint. Choose appropriate isolation/concurrency controls so two workers' transactions cannot both pass checks and commit invalidly. When publishing to a separate non-transactional sink, use transactional outboxes, consumer deduplication, and publication reconciliation.

## 10. State During Scaling: Grouping, Joins, Windows, and Key Partitioning

In DATA_PROCESSING, scaling moves not just reads—it can also move pipeline **state**.

### 10.1. `groupingBy` and Partitioned Aggregation

If one worker sums per customer, splitting customers across workers requires aggregators with valid merge operations. For `sum` and `count`, local states merge cleanly; for `average`, retain `(sum,count)` and divide later. Distinct counts cannot simply sum local distinct counts when keys can appear across multiple shards.

Rebalances must ensure no two workers both apply and merge the same contribution twice. When totals update from messages with identical IDs after failover, enforce contribution dedup, checkpoints/transactions, or revision-based upserts.

### 10.2. Joins with Reference Data

When repartitioning for joins, both sides must use compatible key strategies or shuffle/broadcast mechanisms. Beyond offsets, explaining outputs also depends on which reference snapshot was read. Across worker handoffs, never mix an early portion read under snapshot C1 with a later portion under snapshot C2 without versioning rules.

A one-to-many join can emit multiple outputs. On replay, idempotency keys must distinguish each valid output row; using only `inputEventId` drops rows, while issuing a new UUID per attempt causes duplicates.

### 10.3. Time-Windowed Streaming

For 5-minute windows, state holds `groupKey`, `windowId`, accumulators, watermarks/timers, and late-event policies. When scaling, snapshots must give new workers enough information to know which windows remain open, which already emitted, and which updates/retractions to send.

Never checkpoint an offset ahead of window state just because a window hasn't closed yet. If failover replays events already added into an open window, re-adding skews totals unless state/dedup restores consistently. Under event time, an event near a window boundary must land in the exact same window after worker changes.

### 10.4. Partition Counts, Hot Keys, and Backpressure

Adding workers beyond independent partition count may not raise throughput. A `hot key` can also overload one partition while others stay idle. Never rehash stateful keys casually without a state migration and ordering plan. Changing partitioning schemes requires migration procedures, mapping versions, and data acceptance checks.

Backpressure and `maxInFlight` bounds avoid stuffing unbounded tasks into queues while new workers warm up or sinks lag. Scaling transitions often dip throughput briefly; rely on bounded buffers, source pause/resume, timeouts, and lossless handoffs.

## 11. Metrics and Operational Signals for Observing Scaling

Do not rely solely on `worker_count` to declare scaling successful. A minimum dashboard should track:

| Metric / event | Unit | Meaning |
| --- | --- | --- |
| `input_received_total` | Receipts | Detects replays; do not substitute for unique record count |
| `input_committed_total` | Logical inputs with durable state | Tracks business progress |
| `output_published_total` | Outputs confirmed by sink | Distinguishes from attempted sends |
| `duplicate_attempt_total` | Attempts detected as duplicates | Rises during rebalance/retry, yet must produce zero second outputs |
| `checkpoint_age_seconds` | Seconds | Stalled checkpoint indicates congestion |
| `consumer_lag` / `backlog` | Messages or bytes | Keeping pace with source rate? |
| `inflight_tasks`, `queue_depth` | Tasks | Throttles load and spots worker shortages |
| `rebalance_duration_seconds` | Seconds | Time spent pausing intake/restoring state |
| `state_restore_duration_seconds` | Seconds | Cost of recovering state before processing resumes |
| `stale_owner_rejected_total` | Rejected commits | Proves fencing works, or warns old workers didn't stop promptly |
| `sink_retry_total`, `sink_error_total` | Attempts / errors | Identifies downstream bottlenecks |
| `p95/p99_end_to_end_latency` | Time per input unit | Impact of pauses, queues, batching, and retries |
| `worker_cpu`, `heap_used`, `connection_pool_wait` | Resources | Distinguishes CPU-bound, GC, and I/O bottlenecks |

Distinguish **counters** (monotonically growing historical events) from **gauges** (current snapshots). A worker dying mid-flight does not decrement cumulative counters; track offset/checkpoint metrics and reconcile against durable data stores. Avoid high-cardinality labels like `eventId` or `requestId`; keep details in access-controlled logs/audits.

To evaluate post-scale results, fix the comparison scope: processed offset ranges, same-generation checkpoints, or closed batch inputs. **Simply comparing two counter snapshots at arbitrary moments** triggers false alarms when live traffic continues flowing.

Set **trend-based** alerts rather than instant thresholds alone:

- Consumer lag rises continuously past expected stabilization windows.
- Checkpoint age climbs while input exists and workers report "healthy."
- Retry/duplicate attempt rates jump sharply after rebalance.
- `stale_owner_rejected_total` keeps climbing long after handoff.
- Succeeded outputs drop while attempts/receipts climb.
- State restore drags out, delaying new workers from starting work on schedule.

## 12. Operational Runbook When Scaling

### Before Scaling

1. Record `runId`, partition sets, checkpoints, and active config/snapshot versions.
2. Verify sink idempotency, durable checkpoints, and version compatibility of new workers.
3. Capture baseline: throughput, lag, p95/p99, queues, retries, CPU, heap, connection status.
4. Define goals and rollback triggers: e.g., backlog fails to shrink, sink errors rise, checkpoints stall, or data invariants break.
5. Roll out changes incrementally—avoid changing concurrency, partitioning, business rules, and schemas simultaneously.

### During Scaling

1. Coordinate per-partition handoff; track `DRAINING -> REVOKED -> RESTORING -> ACTIVE`.
2. Verify fencing tokens and stale-epoch rejections at commit targets.
3. Confirm each partition has at most one active owner per contract.
4. Watch lag, queue depth, state restore, and duplicate attempts.
5. On error, **prioritize durable state integrity** over faking progress to keep dashboards green.

### After Scaling

1. Reconcile source checkpoints, completed input dispositions, and actual sink/quarantine outputs.
2. Replay a fixed input/offset test set in staging and compare logical outputs against pre-scale baselines.
3. Verify zero duplicate outputs and stable idempotency keys.
4. Compare throughput, latency, errors, and resource usage against baseline, allowing enough time for rebalance effects to settle.
5. Document decisions, owner epochs, restore points, anomalies, and remediations.

**Rollback** never means arbitrarily rewinding offsets. If the new version already published valid outputs or altered state, reverting to old code/workers must respect state, schema, and sink compatibility. Use controlled replays, backward migrations, or compensating procedures rather than blindly restarting old binaries on arbitrary checkpoints.

## 13. Fault-Injection Tests Before Trusting Scaling

| Test | Input / scenario | Expected outcome |
| --- | --- | --- |
| Normal handoff | W1 drains, W2 acquires partition | No more commits from W1; W2 resumes cleanly from checkpoint |
| Crash before sink write | Worker dies after reading before writing | Input replays, zero lost output |
| Crash after sink write before ACK | Sink succeeded, client unaware | Replay causes zero duplicate side effects |
| Checkpoint ahead of state | Intentionally skew snapshot and offset | Detected or blocked from confirming |
| Stale worker | W1 sends commit after W2's epoch | Rejected at write boundary |
| Out-of-order completion | Offset 13 finishes before 12 | Checkpoint does not leap past 12 |
| Scale-in with active batches | Drain times out with unfinished batch | Remaining work replays/recovers safely |
| Repartition with hot key | Transfer owner and state of hot key | No lost state, no contract-violating reordering |
| Window close & late events | Rebalance right around watermark | Final/update output keeps proper version, zero double-adding |
| Slow sink or broker | Queues fill and retries climb | Backpressure engages without data loss or unbounded RAM |
| Rapid repeated rebalances | Transfer epoch multiple times | Stale owners fenced, state still recovers |
| Varying worker counts on same input | 1, 2, 4, 8 workers | Identical logical results; attempt counts may differ |

Measure not just `PASS/FAIL`, but **count deltas**, recovery duration, max latency, replay counts, rejected commits, and error sources. For stateful joins/windows, keep input sets, event-time semantics, rule versions, and reference snapshots identical for fair comparison.

Run fault-injection tests against synthetic fixtures and controlled test sinks—never deliberately corrupt live user data. Separate faults injected **after commit** from faults **before commit** to validate both sides of the ACK gap.

## 14. Practice Exercises

**Exercise A — Simulate lost ACK:** in `SafeRescaleDemo`, replay the same `Event` after `Store.commit` returns `COMMITTED`. Explain why outputs do not grow and checkpoints do not advance, yet an attempt metric may still increment.

**Exercise B — Catch checkpoint bugs:** reorder the simulation so `lastCommitted` updates before creating output, then throw an exception in between. Show how restarting can lose input and why transactions or durable state are required.

**Exercise C — Stateful partition handoff:** add `Map<(customerId, windowId), (sum,count)>`. Design versioned snapshots and checkpoints; after rebalance, verify windowed sums remain unchanged under replay.

**Exercise D — Joins and dedup:** one order event can join into three output rows. Design `outputKey=(orderId,lineId,reportVersion)` so all three valid rows publish once under replay.

**Exercise E — Observe scaling:** draft a runbook for scaling workers from 2 to 4. Choose metrics for lag, checkpoint age, rebalance duration, retries, and duplicate outputs; define stop/rollback triggers based on correctness and resources.

**Takeaway:** safe scaling is not merely adding threads. Pipelines must **preserve recoverable progress checkpoints, transfer ownership with fencing, tolerate replays without duplicate side effects, and verify results remain accurate**. Pairing these invariants with backlog, window state, backpressure, error, and latency observability lets DATA_PROCESSING systems scale out or in without trading away data reliability.
