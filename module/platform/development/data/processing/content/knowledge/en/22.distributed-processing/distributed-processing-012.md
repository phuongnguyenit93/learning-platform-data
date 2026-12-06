# State Sizing and Recovery Cost When Scaling

## 1. The Problem: Adding Workers Does Not Automatically Shrink State or Speed Up Recovery

In **DATA_PROCESSING**, pipelines read, normalize, filter, transform, join, group, and aggregate using Java Collections/Stream API while addressing batch, streaming, distributed execution, time windows, backpressure, and correctness under failure.

In a bounded batch job, a `HashMap<GroupKey, Totals>` usually frees up once the run completes. In **stateful streaming**, a system can retain millions of keys over days or months: current order snapshots, dedup IDs, group totals, open windows, timers, join buffers awaiting partner events, and source positions needed for replay.

Suppose a pipeline holds **640 MiB of live state** across two workers. When scaling out to three workers, operators expect lower CPU and latency. Yet you must answer:

- Which **shards / key-groups** must change owners and how many bytes must move?
- Does state live in Java heap, native memory, RocksDB, SSD, or a remote checkpoint store?
- How does **live state** differ from **checkpoint size**, **transient migration state**, and **RAM needed for restore**?
- When a worker crashes suddenly, how long does **failure detection → state fetch → replay → steady operation** take?
- If backlog grows during recovery, is throughput high enough to **catch up to the source**?
- Do retries, repartitioning, or parallelism changes cause **double-counting** or **version regressions**?
- On **scale-in**, does total state genuinely fit on fewer workers including headroom and hot keys?

This lesson goes beyond "divide total bytes by worker count." You need a measurable, testable model of **state sizing, shard assignment, migration cost, recoverability, and data invariants**.

**Guiding conclusion:** changing worker count lowers average per-worker load, yet **never shrinks total logical state**, never splits hot keys by itself, and can cause downtime/lag when moving large data. Scale only once **placement, resource budgets, restores, and commit protocols** are verified.

## 2. "State" Has Multiple Layers, Not Just One HashMap

To size properly, know **what each state holds** and which source can reconstruct it.

| State Type | Example Key | Example Value | Why It Exists |
|---|---|---|---|
| **Entity / current state** | `(tenantId,orderId)` | Revision, region, amount, deleted | Pick active image; know prior contribution for retraction |
| **Aggregate state** | `(tenantId,region)` | `(sumCents,count)` | Incremental group aggregation |
| **Window state** | `(groupKey,windowStart)` | Accumulator, in-progress data | Event-time / processing-time window totals |
| **Dedup state** | `(sourceId,eventId)` | Fingerprint or processed marker | Avoid recounting redeliveries within retention |
| **Join state** | `(joinKey,side)` | Waiting events, version, timeout | Join two asynchronous streams |
| **Timer metadata** | `(key,timestamp,timerType)` | Callback / expiry | Trigger window closures, timeouts, or TTLs |
| **Source progress** | `(source,partition)` | Next offset / commit position | Restore read cursors aligned with state |
| **Output / commit metadata** | `(run,partition,resultVersion)` | Commit ID, fencing token | Prevent duplicate side effects |
| **Buffers and in-flight** | Stage/queue/worker | Uncommitted events, pending RPCs | Load throttling; usually non-durable |

**Not all state sits in one backend.** Source offsets may live on a coordinator, timers in operator runtimes, dedup in an embedded store, and sink metadata in a database. Still, **everything affecting correctness** must recover across one consistent boundary.

### 2.1. Example of Keyed Current State

Order revisions:

~~~text
E01: (tenant=A, order=DH01), revision=1, region=HCM, amount=10000
E02: (tenant=A, order=DH01), revision=2, region=HN,  amount=13000
E03: (tenant=A, order=DH01), revision=3, deleted=true
~~~

To publish revenue for **active, non-deleted orders**, state must remember at least the authoritative version of DH01. When E02 arrives, the pipeline **retracts** old HCM contribution and **adds** new HN contribution; E03 retracts HN. Checkpointing only `sum/count` without entity revisions/tombstones lets a late replay of E01 **resurrect the order**.

State protects **business semantics**, not just performance. Never trim state to save RAM while assuming dedup/retractions stay accurate.

### 2.2. Live State, Stored State, and Checkpoints Differ

- **Live logical state:** currently active contract data, e.g., N current orders and open windows.
- **In-memory footprint:** heap/native allocations, caches, hash buckets, object headers, serializer buffers, direct buffers; can **exceed logical payload size**.
- **Local persisted state:** SST files, WAL, embedded DBs, or local snapshots; may carry stale versions / compaction debt.
- **Remote checkpoint:** durable backup for recovery; size depends on full/incremental snapshots, compression, and metadata.
- **Transferred bytes:** bytes actually moved over the network during rescale/restore; can be less than, equal to, or larger than live state.
- **Temporary peak state:** overlap while two owners hold copies, or snapshot + delta + restore coexist.

**Never equate `state_size_bytes` with `heap_used_bytes`.** RocksDB stores most state on SSD yet still uses RAM for block caches, memtables, indexes, and network buffers. Conversely, a Java `HashMap` adds far more RAM overhead than serialized key/value bytes.

## 3. What Measurements Are Needed for Sizing?

Sizing requires at least five measurement groups.

### 3.1. Scale by Keys

| Metric | Meaning |
|---|---|
| `active_entity_keys` | Entities needing current-image tracking |
| `aggregate_group_keys` | Live aggregate groups |
| `open_window_keys` | Unexpired keyed windows |
| `dedup_entries` | Event IDs within the dedup horizon |
| `pending_join_keys` | Keys awaiting partner-stream matches |
| `timers_scheduled` | Active runtime timers |
| `keys_added_per_second` / `keys_expired_per_second` | Is state growing long-term or steady? |
| `hot_key_fraction` | Share of traffic concentrated on top keys |

A map with **100 million tiny keys** can weigh more than 1 million keys with large values; update traffic can also hammer 1% of keys even when bytes look balanced. **Balanced bytes do not guarantee balanced CPU.**

### 3.2. Storage Footprint

Measure via engine-authoritative sources:

- Heap/live bytes and GC overhead per worker.
- Native/off-heap memory, state-store caches, memtables, indexes.
- Local disk usage, WAL/SSTs, compaction backlog.
- Full checkpoint bytes; incremental delta bytes **per cycle**, not just cumulative totals.
- Network bytes read/written during checkpoints, restores, and rescales.
- Temporary/staging space and headroom during snapshots or repartitioning.

For Java `HashMap`s, inspect sampling/heap dumps **on representative data** to measure overhead; never use serialized JSON size as proof of heap footprint.

### 3.3. Throughput and Latency

Measure `input_events/s`, `processed_events/s`, `source_lag`, `checkpoint_duration`, `restore_throughput`, `state_read/write_latency`, `GC_pause`, `network_utilization`, `disk_IOPS`, and `p95/p99 end-to-end latency`. For restores, the key rate is **sustainable throughput when multiple workers restore simultaneously**, not peak single-file download speed.

### 3.4. Reproducibility

Know which exact metadata each snapshot/checkpoint belongs to:

- `jobId`, `ruleVersion`, `schemaVersion`, code/operator version;
- source generation, topic/partition, and per-partition offset position;
- watermark/timer state and window policy where applicable;
- partitioner/key serializer/hash versions, key-group assignments;
- sink transaction/commit IDs and fencing/owner epochs;
- reference/dimension versions for joins;
- committed status of input slices.

If data or code meanings drift, **reading old bytes cleanly** still fails to guarantee identical results.

## 4. Estimating Memory: Never Simply Divide Total State by Worker Count

A practical model for worker `w`:

\[
M_{\mathrm{required},w}\approx
\alpha_w S_{\mathrm{owned},w}
+M_{\mathrm{runtime},w}
+M_{\mathrm{buffers},w}
+M_{\mathrm{migration},w}
+M_{\mathrm{reserve},w}.
\]

Where:

- `S_owned,w` is **logical/serialized** state bytes owned by the worker;
- `α_w` is the multiplier from state bytes to real footprint per **measured backend and data**, not a universal industry constant;
- `M_runtime` covers JVM, libraries, thread stacks, metadata;
- `M_buffers` covers queues, join/window buffers, network, in-flight ops;
- `M_migration` is transient overhead sending/receiving shards, snapshots, compaction;
- `M_reserve` keeps margin for bursts, GC, and checkpoints.

An **effective state budget** derived from memory caps is:

\[
S_{\mathrm{budget},w}
\le
\frac{M_{\mathrm{limit},w}
-M_{\mathrm{runtime}}
-M_{\mathrm{buffers}}
-M_{\mathrm{migration}}
-M_{\mathrm{reserve}}}{\alpha_w}
\]

provided empirical samples support a roughly linear model without double-counting terms.

### 4.1. Budget Calculation Example

Suppose each worker has a **768 MiB** RAM limit, reserving **128 MiB** for runtime/buffers/headroom in a **steady non-migrating** state with footprint factor **α = 1.5**:

\[
S_{\mathrm{budget}}\approx
\frac{768-128}{1.5}
\approx426.7\ \mathrm{MiB}.
\]

Set a design threshold of **420 MiB serialized-state equivalent** per worker, slightly below the computed bound. These numbers are **illustrative only**, not production RAM sizing advice.

**Important:** 420 MiB is an assumed **steady-state budget**. During rescaling, extra memory may hold **old and incoming state simultaneously**; plan migration headroom explicitly instead of treating 420 MiB as a peak-memory guarantee during shard copies.

### 4.2. One Key Can Exceed a Shard

Engines split state into key-groups/shards and reassign those units. Yet if **a single key** holds massive data (e.g., a session/join key accumulating millions of events), adding workers **cannot** split that key when per-key atomic updates/ordering are required.

Distinguish:

- **Physical source partitions.**
- **Schedulable key-groups/shards.**
- **Workers/tasks** owning key-groups.
- **Size and update rate per key or shard.**

With 8 shards, scaling from 8 to 32 workers cannot give all 32 workers useful state: excess workers remain shardless unless partitioning changes legitimately.

## 5. Sharding, Placement, and Key-Groups as State-Migration Boundaries

Treat each shard as a **unit of migration and recovery**, grouping keys that share ownership under the partitioner:

~~~text
Source partitions -> keyBy(OrderKey) -> state shards/key-groups
                                     -> Worker 0: S0,S3,S5
                                     -> Worker 1: S1,S2,S4
~~~

A scale-out layout onto three workers:

~~~text
Worker 0: S0
Worker 1: S1,S4
Worker 2: S2,S3,S5
~~~

Shards changing owners must be **copied/restored**, potentially migrating timers/dedup state and reattaching inputs/outputs. Moving keys to a new owner by **transferring only aggregate sums** breaks revision selection, retractions, and dedup.

### 5.1. Why Stable Shards Matter

A naive `hash(key) % workerCount` moves huge numbers of keys whenever `workerCount` shifts. Decoupling **stable logical shards / key-groups** and mapping shards to workers keeps migrations scoped to explicit units.

Engines differ in shard formulas; max key-group parallelism, serializers, hashes, and rescale support can be locked by config/version. **Never swap key serializers or partitioners arbitrarily** during recovery unless state migrates under a compatible process.

### 5.2. Placement Cost Goes Beyond Memory

Sound shard assignment weighs together:

- `stateBytes` retained and moved.
- `eventsPerSecond`, CPU/time per event, hot keys.
- Source locality / network differences.
- SSD IOPS, compaction, checkpoint read/write bandwidth.
- Tenant isolation and access boundaries.
- Migration bytes relative to the prior placement.
- Recovery concurrency and temporary headroom.
- Rollback, fencing, and SLA impact.

Balancing **bytes** while ignoring `eventsPerSecond` can pack all hot shards onto one worker, causing lag even with modest state sizes.

## 6. How Scale-Out, Scale-In, and Rebalance Differ

| Action | What Changes | Primary Risks |
|---|---|---|
| **Scale-out** | Adds workers/slots, moves subset of shards | Network restore, checkpoints, owner handoff, temporary duplicate copies |
| **Scale-in** | Removes workers, packs shards onto fewer nodes | Insufficient RAM/disk/CPU, backlog, draining duration |
| **Rebalance** | Shifts owners/layout at same worker count | Unnecessary migration, jitter, new hotspots |
| **Restart same layout** | Lost worker replaced | Checkpoint restore and replay |
| **Code/schema upgrade** | Worker count may stay fixed while state format shifts | Serializer compatibility, data migration, rollback |
| **Change key partitioner** | Alters key→shard mapping | May require full state repartitioning at steep cost |

### 6.1. Scale-Out Does Not Shrink Total State

With 640 MiB of logical state, scaling from 2 to 3 workers **does not turn 640 into 430**. The realistic expectation is **spreading** ~640 MiB to ease individual workers, provided shards are small enough and resources exist.

Watch for **state growth**: post-scale-out, adding keys or longer dedup horizons continues growing total state. Model growth rates rather than snapshotting one point in time.

### 6.2. Scale-In Must Verify Feasibility

If total live state is 640 MiB and one worker holds only a **420 MiB effective state budget**, **one worker** cannot hold everything under these assumptions:

\[
640 > 420.
\]

No matter how clever the placement algorithm, that is a **hard capacity constraint**. Before shrinking from two workers to one, raise capacity, shrink state via a **valid data policy**, or move to a verified different storage architecture.

Never plan scale-in solely from low observed CPU; state, retention, peak memory, network, and replay time dictate safety.

## 7. Modeling State-Migration Cost

Let `owner_old(s)` and `owner_new(s)` be shard `s`'s owners before and after rebalancing. Logical state moved is:

\[
B_{\mathrm{moved}}=
\sum_{s:\ owner_{old}(s)\ne owner_{new}(s)}
stateBytes(s).
\]

Actual **bytes crossing the network** may differ:

- Incremental checkpoints reuse existing files or pull deltas only.
- Compression shrinks transfer bytes.
- Extra metadata, indexes, WALs, or catch-up deltas must travel during handoff.
- Shards may replicate to multiple replicas.
- Failed/retried rebalances can transfer state multiple times.

### 7.1. Estimating Migration Duration

A lower bound from effective network/shared-storage bandwidth:

\[
T_{\mathrm{transfer,ideal}}\gtrsim
\frac{B_{\mathrm{moved}}}
{BW_{\mathrm{effective}}}.
\]

Moving **230 MiB** at **100 MiB/s** sustained gives an ideal transfer floor of **2.3 seconds**. Real systems add detection/assignment, snapshotting, checksums, index restoration, timers, replay, GC, checkpoints, and publication.

If three workers read checkpoints simultaneously from a store with **100 MiB/s total bandwidth**, never assume each gets 100 MiB/s independently. Size around **shared bottlenecks**. For small shards, per-file/per-task fixed overhead can outweigh byte transfers.

### 7.2. Balancing State vs. Minimizing Bytes Moved

Rebalancing from scratch may move far more shards than necessary when old placements are mostly fine. On rescale, use **migration-aware placement**:

1. Keep every worker within budget.
2. Reduce **byte, CPU, and update-rate** skew toward targets.
3. Prefer keeping existing owners when constraints still hold.
4. Cap total moved bytes per wave.
5. Migrate in waves within bandwidth and headroom quotas.
6. Proceed with further scaling only when metrics/quality gates pass.

**Placement optimization is multi-objective.** Section 12's Java greedy heuristic balances bytes to illustrate concepts; it **does not** minimize moved bytes globally, balance CPU, or orchestrate real transfers.

## 8. Measure Both Recoverability and Backlog Catch-Up

Recovery after worker failure is more than downloading state.

Typical recovery path:

~~~mermaid
flowchart TD
    A["Worker disconnects / times out"] --> B["Detect failure, assign new owner"]
    B --> C["Read authoritative checkpoint"]
    C --> D["Restore keyed state, timers, windows, dedup"]
    D --> E["Restore aligned source positions"]
    E --> F["Replay uncommitted log tail"]
    F --> G["Catch up lag and process live events"]
    G --> H["Sink commit/publish toward steady state"]
    B --> I["Fence old owner, block late commits"]
    I --> H
~~~

Approximate total recovery time:

\[
T_{\mathrm{recover}}\approx
T_{\mathrm{detect}}+
T_{\mathrm{assign}}+
T_{\mathrm{download}}+
T_{\mathrm{rehydrate}}+
T_{\mathrm{replay}}+
T_{\mathrm{warmup}}+
T_{\mathrm{commit}}.
\]

Phases can overlap, so never treat this as a universal SLA formula. Plan conservatively around critical paths and real bandwidth, verified via fault injection.

### 8.1. Restore and Replay Example

A shard has:

- **200 MiB** to restore from checkpoint.
- **50 MiB/s** effective restore speed on that node.
- **120,000 events** to replay post-checkpoint.
- **20,000 events/s** sustainable replay rate.
- Assumed **2 seconds** detection/assignment/startup overhead.

Sequential estimate:

\[
T_{\mathrm{download}}\approx200/50=4\,s
\]

\[
T_{\mathrm{replay}}\approx120000/20000=6\,s
\]

\[
T_{\mathrm{total,illustrative}}\approx2+4+6=12\,s
\]

**12 seconds is an illustrative estimate.** Restoring timers/indexes, verifying checksums, handling sink errors, or replaying external joins adds more time. Some engines pipeline stages, yet end-to-end recovery still requires measurement.

### 8.2. The Catch-Up Problem

Suppose post-restore, the source keeps producing `λ = 12,000 events/s` for the shard while the worker sustains `μ = 20,000 events/s`. With `L = 120,000` backlog events, the ideal **backlog drain rate** is:

\[
\mu-\lambda=8,000\ \text{events/s}.
\]

Time to catch up if both rates hold steady:

\[
T_{\mathrm{catchup}}\approx
\frac{L}{\mu-\lambda}
=\frac{120000}{8000}=15\ s.
\]

If `μ ≤ λ`, backlog **never shrinks** under steady rates; the system restores state yet **never returns to SLA**. Scale-out must raise real processing capacity on **hot shards/keys** or throttle sources per contract—not just add state RAM.

### 8.3. Never Use Peak Single-Node Throughput to Size RTO

Restoring 1 GiB in 10 seconds in an isolated test **does not** prove **10 simultaneously restarting workers** finish in 10 seconds. Shared checkpoint stores, object request caps, network links, decompression CPU, disk IOPS, and auth can all bottleneck. Test recovery under **one dead worker**, **multiple dead workers**, and **scaling at peak load**.

## 9. Full vs. Incremental Checkpoints

### 9.1. Full Checkpoints

A full checkpoint snapshots all state at a consistent cut. Pros: simpler restore reasoning. Cons: with huge state, **read/write I/O and storage duration** per checkpoint grow large.

### 9.2. Incremental Checkpoints

Incremental checkpoints persist **changes** or new files referencing prior checkpoint files. This shrinks bytes written per cycle, yet:

- Restores may pull **multiple files/deltas/metadata** or a compacted bundle.
- **Dependencies/retention** across referenced checkpoints must be managed.
- Small per-cycle checkpoints **do not** guarantee small or fast restores.
- Heavy key updates touching many files still produce large deltas.
- Compaction, uploads, metadata, network, and checksums all add cost.

**Never conclude "10 MiB incremental checkpoint ⇒ 10 MiB restore."** Restoring may still load 200 MiB of base state plus deltas.

### 9.3. Checkpoint Duration and Frequency

Picking checkpoint intervals is a trade-off:

- **Too infrequent:** long crash replays, worse RTO, risk of outrunning log retention.
- **Too frequent:** checkpoint I/O competes with normal traffic, raising overhead/sink transaction cost.
- **Stalled checkpoints:** state keeps growing, inflating subsequent checkpoints and backlogs.
- **Inconsistent checkpoints:** state and source offsets fall out of alignment, losing or duplicating data on replay.

When configuring `checkpoint_interval`, monitor **checkpoint completion time, failure count, last-checkpoint age, bytes, and restore duration**—not just the configured seconds.

## 10. State, Source Offsets, and Sink Commits Must Move Together

A logical checkpoint might capture:

~~~yaml
checkpoint:
  checkpoint_id: cp-2026-11-29-00042
  rule_version: order-summary-v3
  state_schema_version: entity-v2
  key_serializer_version: key-v1
  shard_mapping_version: assignment-17
  source:
    orders_partition_0_next_offset: 1200
    orders_partition_1_next_offset: 900
  keyed_state:
    entity_revision: included
    regional_sum_count: included
    dedup_horizon: included
    open_windows_and_timers: included
  sink:
    committed_result_version: 42
~~~

Field names here are **illustrative metadata**, not a universal format. If the checkpoint says "next offset 1200," state must reflect **all authoritative records before 1200 processed accordingly**, per source and engine semantics.

### 10.1. Data Loss When Checkpoint Outruns State

~~~text
Offset 1199 read, enqueued in RAM
Source commits nextOffset = 1200
Worker dies before applying state/sink for 1199
Restore resumes reading at 1200
-> 1199 is never processed: LOST CONTRIBUTION
~~~

An in-RAM queue is not a commit. Separate read, enqueue, process, and commit.

### 10.2. Double-Counting When State Outruns Checkpoint

~~~text
Event 1199 added to aggregate and sink
Source checkpoint remains at 1199
Worker dies
Replays event 1199
-> Without transactions/dedup/idempotent sink: DOUBLE-COUNTED
~~~

Clean Java addition alone cannot prevent this. Engine/store needs compatible checkpoint-and-sink protocols or **idempotent outputs** by key and version.

### 10.3. Changing Owners Requires Fencing

Worker A owns shard S3 at epoch 41 and hits a long pause. Scheduler assigns the shard to Worker B at epoch 42; B restores and commits a new version. A wakes up and tries writing from epoch 41.

Enforce **fencing tokens / lease epochs / conditional commits** wherever side effects occur. Checking "Is A still running?" in the scheduler alone fails; once leases expire, A can still send in-flight RPCs unless blocked at the sink/state store.

Good designs do not dictate one exact token format, yet **must block late writes from revoked owners**.

## 11. Backpressure During Rescaling or Recovery

Scaling often dips throughput temporarily:

- Workers exporting/importing state burn CPU, disk, and network.
- Some shards pause ingestion or buffer at brokers/queues.
- Reducers or sinks wait on consistent state.
- Rebalancing routes hot keys to cold workers with uncached state.

In streaming, slow downstreams propagate **backpressure** to readers. Yet **broker retention** stays finite while publishers keep appending new events.

### 11.1. Hold Backlogs Somewhere Safe

Prefer durable/retained buffers or connector-supported source pausing. Never grow unbounded `ArrayDeque`/`LinkedBlockingQueue` structures in RAM to ride out restores.

Pausing a partition for 20 minutes at 5,000 events/s accumulates ~**6 million events** to catch up, before bursts and retries. Verify:

- Does log retention outlast worker catch-up?
- Does backlog exceed catch-up capacity?
- Will state TTL/watermarks prematurely drop events arriving after resume?
- Do extra retries overload the sink during recovery?

### 11.2. Watermarks Differ From Checkpoints

**Watermarks** track event-time progress per policy; **source offsets** track log positions; **checkpoints** persist aligned state and processed positions. When scaling, never jump watermarks to current processing time to "catch up," since older event-time records still sit unread in the broker.

If watermarks jump ahead, window state evicts before reading the backlog. Confirm idle-partition policies, allowed lateness, and late corrections on the target engine.

## 12. Java 17: Simulating Placement and State Moved When Scaling

Below is a **standalone Java 17 program** modeling 6 unevenly sized shards assigned across 2 workers and re-planned across 3 workers.

Learning goals:

1. Verify **total state stays constant** when worker count changes.
2. Enforce **effective state budget** per worker.
3. Estimate **moved bytes** when owners change.
4. Detect infeasible scale-in via total budget bounds.
5. Never confuse byte-capacity balancing with hot-key/CPU balancing or production migration.

### 12.1. Illustrative Dataset

| Shard | Live State | Key Count | Update Rate (events/s) |
| --- | ---: | ---: | ---: |
| S0 | 200 MiB | 50,000 | 10,000 |
| S1 | 150 MiB | 40,000 | 8,000 |
| S2 | 100 MiB | 30,000 | 5,000 |
| S3 | 80 MiB | 25,000 | 4,000 |
| S4 | 60 MiB | 18,000 | 3,000 |
| S5 | 50 MiB | 15,000 | 2,000 |
| **Total** | **640 MiB** | **178,000** | **32,000** |

Every worker has an **effective budget of 420 MiB** after steady-state overhead as in Section 4. A **largest-first greedy heuristic placing onto the least-loaded worker with space** illustrates placement. It is a **heuristic** that can fail even when exact solutions exist and does not minimize moved bytes.

### 12.2. Standalone Code

~~~java
import java.util.*;

public final class StateRescalingPlanner {
    private StateRescalingPlanner() {}

    private static final long MiB = 1024L * 1024L;

    public record Shard(
            String id,
            long stateBytes,
            long keyCount,
            long eventsPerSecond) {
        public Shard {
            if (id == null || id.isBlank()
                    || stateBytes < 0 || keyCount < 0
                    || eventsPerSecond < 0) {
                throw new IllegalArgumentException("Invalid shard");
            }
        }
    }

    public record Worker(
            String id,
            long effectiveStateBudgetBytes) {
        public Worker {
            if (id == null || id.isBlank()
                    || effectiveStateBudgetBytes <= 0) {
                throw new IllegalArgumentException("Invalid worker");
            }
        }
    }

    public record Placement(
            Map<String, String> ownerByShard,
            Map<String, Long> bytesByWorker) {
        public Placement {
            ownerByShard = Map.copyOf(ownerByShard);
            bytesByWorker = Map.copyOf(bytesByWorker);
        }
    }

    public record Migration(
            String shardId,
            String oldOwner,
            String newOwner,
            long bytesToMove) {}

    public static Placement planGreedy(
            List<Shard> shards,
            List<Worker> workers) {

        Objects.requireNonNull(shards, "shards");
        Objects.requireNonNull(workers, "workers");
        if (workers.isEmpty()) {
            throw new IllegalArgumentException("No worker");
        }

        List<Shard> orderedShards = new ArrayList<>(shards);
        orderedShards.sort(
                Comparator.comparingLong(Shard::stateBytes)
                          .reversed()
                          .thenComparing(Shard::id));

        List<Worker> orderedWorkers = new ArrayList<>(workers);
        orderedWorkers.sort(Comparator.comparing(Worker::id));

        Map<String, Long> usage = new TreeMap<>();
        Map<String, Long> budget = new HashMap<>();
        Set<String> workerIds = new HashSet<>();
        for (Worker worker : orderedWorkers) {
            if (!workerIds.add(worker.id())) {
                throw new IllegalArgumentException(
                        "Duplicate worker ID");
            }
            usage.put(worker.id(), 0L);
            budget.put(
                    worker.id(),
                    worker.effectiveStateBudgetBytes());
        }

        Map<String, String> owners = new HashMap<>();
        Set<String> shardIds = new HashSet<>();

        for (Shard shard : orderedShards) {
            if (!shardIds.add(shard.id())) {
                throw new IllegalArgumentException(
                        "Duplicate shard ID");
            }

            // Pick least-loaded worker with enough capacity.
            // Tie-break by worker ID so result is deterministic.
            Worker choice = null;
            for (Worker worker : orderedWorkers) {
                long used = usage.get(worker.id());
                long capacity = budget.get(worker.id());
                if (shard.stateBytes() > capacity - used) {
                    continue;
                }
                if (choice == null
                        || used < usage.get(choice.id())
                        || (used == usage.get(choice.id())
                                && worker.id().compareTo(
                                        choice.id()) < 0)) {
                    choice = worker;
                }
            }

            if (choice == null) {
                throw new IllegalStateException(
                        "Greedy cannot place shard " + shard.id()
                        + " within budgets; inspect feasibility");
            }

            long newUsage = Math.addExact(
                    usage.get(choice.id()), shard.stateBytes());
            usage.put(choice.id(), newUsage);
            owners.put(shard.id(), choice.id());
        }

        return new Placement(owners, usage);
    }

    public static List<Migration> migrations(
            List<Shard> shards,
            Placement before,
            Placement after) {

        Objects.requireNonNull(shards, "shards");
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(after, "after");

        List<Migration> changes = new ArrayList<>();
        for (Shard shard : shards) {
            String oldOwner =
                    before.ownerByShard().get(shard.id());
            String newOwner =
                    after.ownerByShard().get(shard.id());

            if (oldOwner == null || newOwner == null) {
                throw new IllegalArgumentException(
                        "Missing owner for " + shard.id());
            }
            if (!oldOwner.equals(newOwner)) {
                changes.add(new Migration(
                        shard.id(), oldOwner, newOwner,
                        shard.stateBytes()));
            }
        }

        changes.sort(Comparator.comparing(Migration::shardId));
        return List.copyOf(changes);
    }

    private static long totalState(List<Shard> shards) {
        long sum = 0L;
        for (Shard shard : shards) {
            sum = Math.addExact(sum, shard.stateBytes());
        }
        return sum;
    }

    private static long totalPlaced(Placement plan) {
        long sum = 0L;
        for (long used : plan.bytesByWorker().values()) {
            sum = Math.addExact(sum, used);
        }
        return sum;
    }

    private static void printPlacement(
            String name, Placement plan) {
        System.out.println(name);
        new TreeMap<>(plan.bytesByWorker())
                .forEach((worker, bytes) ->
                        System.out.println(
                                "  " + worker + " = "
                                        + bytes / MiB + " MiB"));
    }

    public static void main(String[] args) {
        List<Shard> shards = List.of(
                new Shard("S0", 200 * MiB, 50000, 10000),
                new Shard("S1", 150 * MiB, 40000, 8000),
                new Shard("S2", 100 * MiB, 30000, 5000),
                new Shard("S3", 80 * MiB, 25000, 4000),
                new Shard("S4", 60 * MiB, 18000, 3000),
                new Shard("S5", 50 * MiB, 15000, 2000));

        long stateBudget = 420 * MiB;

        List<Worker> beforeWorkers = List.of(
                new Worker("W0", stateBudget),
                new Worker("W1", stateBudget));
        List<Worker> afterWorkers = List.of(
                new Worker("W0", stateBudget),
                new Worker("W1", stateBudget),
                new Worker("W2", stateBudget));

        Placement before =
                planGreedy(shards, beforeWorkers);
        Placement after =
                planGreedy(shards, afterWorkers);

        printPlacement("BEFORE", before);
        printPlacement("AFTER", after);

        List<Migration> changes =
                migrations(shards, before, after);
        long moved = 0L;
        for (Migration migration : changes) {
            moved = Math.addExact(
                    moved, migration.bytesToMove());
            System.out.printf(
                    "%s: %s -> %s, %d MiB%n",
                    migration.shardId(),
                    migration.oldOwner(),
                    migration.newOwner(),
                    migration.bytesToMove() / MiB);
        }

        long originalTotal = totalState(shards);
        if (originalTotal != 640 * MiB
                || totalPlaced(before) != originalTotal
                || totalPlaced(after) != originalTotal
                || moved != 230 * MiB) {
            throw new AssertionError(
                    "State coverage or migration mismatch");
        }

        for (long used : after.bytesByWorker().values()) {
            if (used > stateBudget) {
                throw new AssertionError("Worker over budget");
            }
        }

        double idealTransferSeconds =
                moved / (100.0 * MiB);

        System.out.println("TOTAL = "
                + originalTotal / MiB + " MiB");
        System.out.println("MOVED = "
                + moved / MiB + " MiB");
        System.out.printf(
                java.util.Locale.ROOT,
                "IDEAL_TRANSFER = %.2f s%n",
                idealTransferSeconds);

        // Scaling in to 1 worker cannot hold 640 MiB
        // within a 420 MiB state budget regardless of placement.
        if (originalTotal <= stateBudget) {
            throw new AssertionError(
                    "Expected capacity infeasibility");
        }
    }
}
~~~

### 12.3. Expected Output

~~~text
BEFORE
  W0 = 330 MiB
  W1 = 310 MiB
AFTER
  W0 = 200 MiB
  W1 = 210 MiB
  W2 = 230 MiB
S2: W1 -> W2, 100 MiB
S3: W0 -> W2, 80 MiB
S5: W0 -> W2, 50 MiB
TOTAL = 640 MiB
MOVED = 230 MiB
IDEAL_TRANSFER = 2.30 s
~~~

After scale-out, total state stays **640 MiB**. Byte load balances better while **230 MiB** of state changed owners.

### 12.4. Why This Is Not a Production Placement Solver

**Byte-only greedy:** the code ignores `keyCount` and `eventsPerSecond` in placement decisions, even though those fields highlight **CPU/throughput skew**. Nor does it minimize moved bytes relative to the prior placement.

**Not an optimal bin-packing solver:** if greedy fails to fit a shard, **that does not prove no valid placement exists**. Only the total constraint `640 MiB > one 420 MiB budget` proves scale-in to one worker is infeasible in this model.

**Does not reflect peak memory:** the example checks **before** and **after** placements only. During copies, source and destination may hold the same shard concurrently; measure transient memory, cutover points, and wave ordering.

**Does not execute real migration:** flagging `oldOwner != newOwner` moves zero bytes and skips checksums, checkpoints, source offsets, timers, state stores, and sink commits. Production deployments must rely on engine-supported state restore/rescale mechanisms.

**Do not treat 2.30 seconds as RTO:** it is merely an ideal **state-transfer lower bound** at an assumed 100 MiB/s, excluding detection, scheduling, restore CPU, replay, warmup, and backpressure.

**Does not guarantee key uniqueness:** a shard holds many keys and this sizing planner does not inspect state schemas/partitioners; real systems must verify disjoint key-groups, complete source partitions, and single processing of every event.

## 13. Why Scale-Out Can Fail to Improve Throughput

Example:

~~~text
Shard S0: 200 MiB, 10,000 events/s
Shard S1: 150 MiB,  8,000 events/s
Shard S2: 100 MiB,  5,000 events/s
...
~~~

Suppose post-scale worker W0 holds only S0; if S0 alone consumes 95% of W0's CPU, W0 **stays hot**. Adding W3 without splitting S0 will not relieve S0's owner.

Distinguish:

- **Memory skew:** one worker holds too many state bytes.
- **Compute skew:** one worker handles too many events/s or overly expensive events.
- **Hot key:** one key drives heavy updates and cannot split when ordering matters.
- **Source partition skew:** one log partition carries most traffic.
- **Sink skew:** one output group key hammers one target row/partition.

Mitigations include **local pre-aggregation**, re-sharding via a new partitioner **with safe migration**, splitting entity state from aggregate state into two stages, or altering join grain/strategy where business rules allow.

### 13.1. Never Arbitrarily Salt Entity State Keys

If a pipeline tracks latest revisions of `(tenantId,orderId)`, revisions must meet at one owner or an authoritative ordering mechanism. Randomly salting the same `OrderKey` across two shards to balance CPU lets both keep separate "latest" images and **double-count**.

When `sum/count` aggregates can merge, use **partial pre-aggregation** across workers and merge by `GroupKey`, yet resolve **dedup/revisions/retractions** at the entity tier before emitting deltas.

## 14. When Keeping More Redundant Data Speeds Up Recovery

Optimizing restores does not mean **eliminating every copy**. Architectures often retain:

- Durable checkpoints on remote storage.
- Local caches/state replicas to accelerate failover.
- WALs/changelogs allowing near-current state replay.
- Base snapshots + delta logs.
- Metadata/lineage to rebuild from source.

**Trade-off:** extra storage, network, replication cost, and consistency management. A hot standby cuts RTO yet still needs fencing if the old active worker revives after a timeout.

### 14.1. Local Recovery vs. Remote Restore

| Option | Potential Benefit | Constraint |
|---|---|---|
| Local files survive process restart on same node | Avoids full remote download | Node/disk survived and files stayed consistent |
| Remote checkpoint | Recovers even on total node loss | Network/storage bandwidth, restore time |
| Replica / warm standby | Faster failover | Storage cost, replication lag, fencing |
| Replay from event log | Rebuilds state from scratch or older snapshot | Source retains history; replay CPU and time |
| Incremental restore | Reuses unchanged files | Backend, checksums, reference chains |

You cannot "replay the whole log from scratch" if source retention already purged early segments or events lack sufficient data to reconstruct state. For replay-only recovery, measure **total time to rebuild full state**, not single-event read latency.

## 15. TTL and Compaction Affect Both Sizing and Correctness

### 15.1. TTL Is Not Free

Shortening retention on dedup IDs, window state, or tombstones lowers `stateBytes`, yet alters semantics:

- Dedup ID expires before an old source retry arrives → duplicate counts as new.
- Tombstone evicted before an older revision arrives → deleted entity resurrects.
- Window state purged before late events arrive → missed updates or forced corrections.
- Join state expires too soon → delayed matches become unmatched.

**Shortening retention to save memory modifies the data processing contract**, not just a tuning knob. Evaluate replay horizons, late-data SLAs, sources, and correction policies.

### 15.2. Storage Compaction and Checkpoints

In embedded state stores, logical deletes do not immediately shrink file sizes: compaction/GC runs later. You may observe:

~~~text
Logical live entries drop
Storage bytes stay flat briefly
Compaction CPU/disk spikes temporarily
Checkpoint delta or restore bytes shift with file layout
~~~

Track **live-key count, local storage, compaction backlog, checkpoint bytes, and restore latency**. Never trigger scale-in just because a dashboard's logical state size dipped without checking real physical footprints.

## 16. Cost of Changing Code, Schemas, and Parallelism Configs

Scaling often coincides with code deployments. Engines often require compatible snapshots/savepoints to restore old state into new code.

### 16.1. Serializers and State Schemas

Changing `OrderKey(String tenantId,String orderId)` to `orderId` alone merges tenants; **that is a semantic change**, not a serializer optimization. Changing key encoding also changes hashes/partitioners, stranding old state under unreachable keys.

Requirements:

1. Version state schemas and serializers explicitly.
2. Check which upgrades/migrations the engine supports across versions.
3. Write reconciled **state migrations** when needed.
4. Take an authoritative checkpoint/savepoint.
5. Test restoring old snapshots under new code using representative data.
6. Keep a rollback plan that never regresses sink/result versions.

### 16.2. Configuring Key-Group Counts

Engines may lock maximum key-groups at job creation; raising parallelism **above available split units** yields no benefit and may fail without config updates or state migration.

Thus **new worker count** does not automatically dictate **assignable shards**. Before rescaling, verify how the engine maps keys → key-groups, mapping stability, and concrete max-parallelism bounds.

## 17. An Auditable Scaling Workflow

A practical plan needs **entry gates, cutover points, verification, and rollback paths**.

### 17.1. Before Scaling

1. Record `jobId/ruleVersion/stateSchema`, input source generations, and key partitioners.
2. Capture `stateBytes` per shard/worker, update rates, CPU/heap/GC/SSD.
3. Measure checkpoint size/duration, restore throughput, and source lag.
4. Lock RAM/disk/CPU/network/tenant bounds and migration headroom.
5. Compute target placement, moved bytes, shard skew, and expected catch-up.
6. Verify **snapshots/offsets/watermarks/sink commits** can recover cleanly.
7. Confirm source log retention and snapshot/reference availability.
8. Set observable output quality and rollback thresholds.

### 17.2. During Scaling

~~~mermaid
flowchart TD
    A["Take valid checkpoint/savepoint"] --> B["Plan new owners"]
    B --> C["Bound migration waves / network"]
    C --> D["Copy / restore state + timers + offsets"]
    D --> E["Fence old owner, activate new owner"]
    E --> F["Replay from pinned position"]
    F --> G["Verify sum/count/lag/checkpoints"]
    G --> H{"PASS?"}
    H -- "Yes" --> I["Open traffic and record new topology"]
    H -- "No" --> J["Halt publish, investigate or controlled rollback"]
~~~

This flowchart shows a **logical sequence**, not a mandate that every engine exposes identical commands. Some platforms rescale via savepoint restarts, others do online handovers, and others use checkpoint barriers. Follow your **actual runtime's supported protocol**.

### 17.3. After Scaling

- Reconcile total active entities and group sum/count against a reference snapshot.
- Confirm `source_lag` drains rather than growing.
- Verify new checkpoints complete and restores on the new topology succeed.
- Confirm zero duplicate partials/result versions or stale-worker overwrites.
- Compare p95/p99 processing latency, CPU, memory, disk I/O, GC, and network.
- Watch hot shards/partitions, retry storms, backlogs, and sink commit latency.
- Record actual moved bytes against estimates and explain any variances.

**Never declare a scale successful** merely because the UI shows the new replica count. Prove the system **stabilized and preserved data accuracy**.

## 18. Minimum Metrics for Sizing and Recovery

| Metric | Operational Question |
|---|---|
| `state_bytes_live_by_shard` | Which shard is heaviest? |
| `state_bytes_physical_by_worker` | What is the backend's real RAM/disk footprint? |
| `state_keys_by_type` | Counts of entity, dedup, aggregate, join, and timer keys? |
| `state_growth_bytes_per_hour` | When will limits be hit at current trends? |
| `update_events_per_shard` | Is a hot shard CPU-bottlenecked? |
| `cpu_utilization`, `gc_pause` | Do workers retain headroom? |
| `heap_used` / `native_used` / `disk_free` | Is there room for peak migration? |
| `checkpoint_size_full/delta` | How big are checkpoints? |
| `checkpoint_duration` / `checkpoint_failures` | Do checkpoints finish under peak load? |
| `last_successful_checkpoint_age` | If we crash now, how far back is replay? |
| `restore_bytes` / `restore_throughput` | How long does durable state download take? |
| `replay_events` / `replay_rate` | Can post-checkpoint backlogs catch up? |
| `source_lag_by_partition` | Is any partition falling behind? |
| `rebalance_moved_bytes` / `migration_duration` | How expensive was scaling? |
| `shard_ownership_epoch` / `fencing_rejects` | Are stale owners blocked from committing? |
| `backpressure_time` / `queue_age` | Is lag backing up into buffers/brokers? |
| `watermark_lag` / `late_event_count` | Did rescaling spike late data? |
| `sink_commit_latency` / `duplicate_rejects` | Are outputs slowing or re-writing? |
| `result_reconciliation_error` | Do sums/counts match the reference snapshot? |
| `recovery_RTO_p95` | What is real worst-case recovery time? |

Track **peaks and per-shard distributions**, not cluster averages alone. A worker with 200 MiB state at 99% CPU can lag worse than one with 400 MiB at 20% CPU; scaling targets depend on the workload.

## 19. Test Matrix Before Trusting a Rescale Plan

| Scenario | PASS Criterion |
|---|---|
| Same shard set, 2→3 workers | Total bytes and shard set unchanged |
| Every worker in steady state | Within effective state budget |
| Empty shard | No divide-by-zero or misaccounting errors |
| Shard larger than any worker's budget | Never forces placement; raises blocker |
| Total bytes exceed total budget | Never reports valid placement |
| Greedy fails while exact solution might exist | Never claims absolute infeasibility |
| Scale-in 2→1 with `640 MiB > 420 MiB` | Rejected by total capacity constraint |
| Worker memory near threshold | Checks peak migration/headroom, not just final placement |
| Many group keys, few events | Measures state bytes; avoids mis-optimizing CPU |
| One hot key takes most events | Adding workers does not split the hot key |
| Large full checkpoint | Measures real restore/replay, not just snapshot bytes |
| Small incremental checkpoint | Never assumes restore equals latest delta alone |
| Source retention shorter than downtime | Flags insufficient data for restore/replay |
| Crash before source offset commit | Replay loses zero events |
| Crash after sink write before checkpoint | Zero duplicate outputs |
| Old owner revives post-lease-expiry | Fencing blocks stale commits |
| Rebalance moves `OrderKey` across workers | Revisions/tombstones/dedup stay accurate |
| Timers / open-window state migrates | No duplicate or dropped window emissions |
| Watermark during pause/replay | Never drops late events against policy |
| Source partitions change | State/cursor mapping stays compatible with full coverage |
| Rule/schema serializer changes | State restores/migrates with version checks |
| Repeated scale up/down cycles | Zero state leaks or multiplied outputs |
| Throttled checkpoint store | RTO measured with multiple workers recovering together |
| Node holding local state dies | Recovers accurately from remote/replica |
| Rescale during source burst | Backpressure and catch-up lose zero data |
| Slow sink or hard quota | Scaling compute never breaches quotas or breaks checkpoints |
| Reconciliation against baseline | Sums/counts and business keys equivalent |

### 19.1. Property-Based Testing

Given disjoint shards and a consistent checkpoint:

1. **State conservation:** total logical live state across shards does not change merely from changing owners; physical/overhead bytes may vary.
2. **Ownership uniqueness:** at commit boundaries, each shard/key-group has **one authoritative owner**; stale owners are fenced if still running.
3. **Coverage:** post-rescale shard set covers the exact same keys as pre-rescale, with no drops or duplicates.
4. **Partition invariance:** on identical input/rules, `GroupKey` outputs do not change when partitions/worker counts shift, for compatible operations.
5. **Replay equivalence:** restoring a checkpoint and replaying valid log tails produces the exact business state of uninterrupted single-pass processing.
6. **Output idempotency:** reprocessing a partition or event never adds extra contributions at the sink.
7. **Window/timer integrity:** zero missed or duplicated window firings from mis-migrated state/timers.
8. **Capacity constraint:** both steady-state and peak migration footprints fit within verified real budgets.

Interpret equality by numeric type: `long` uses `Math.addExact` to catch overflows; `BigDecimal` normalizes scales when checking representations; `double` depends on merge order, requiring tolerances or reproducible numeric algorithms.

### 19.2. Standalone Assertion Example for the Java Planner

~~~java
// Place inside a test method using the Section 12 shards.
var two = StateRescalingPlanner.planGreedy(
        shards, java.util.List.of(
                new StateRescalingPlanner.Worker(
                        "W0", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W1", 420L * 1024 * 1024)));

var three = StateRescalingPlanner.planGreedy(
        shards, java.util.List.of(
                new StateRescalingPlanner.Worker(
                        "W0", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W1", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W2", 420L * 1024 * 1024)));

var migration =
        StateRescalingPlanner.migrations(shards, two, three);

long movedBytes = migration.stream()
        .mapToLong(StateRescalingPlanner.Migration::bytesToMove)
        .sum();

if (movedBytes != 230L * 1024 * 1024
        || three.ownerByShard().size() != shards.size()) {
    throw new AssertionError("Unexpected rescale plan");
}
~~~

This checks only **in-RAM heuristic placement**, not restores, checkpoints, or business correctness. End-to-end validation requires simulating worker loss, owner handoffs, replays, sink timeouts, rollbacks, and comparing against a reference computation over a reproducible snapshot.

## 20. Practice Exercises with Answers

A pipeline has **640 MiB logical state** across **6 shards** as in Section 12. Two initial workers each have an effective budget of **420 MiB/worker**. The team plans to scale out, and later scale in during off-peak hours.

**Question 1.** Does scaling from 2 to 3 workers reduce total live state from 640 MiB to 320 MiB?

**Answer:** **No.** Total business state stays 640 MiB unless inputs/TTLs/rules change. Only ownership and bytes transferred change.

**Question 2.** What is the illustrative post-scale placement?

**Answer:** `W0=200 MiB`, `W1=210 MiB`, `W2=230 MiB`. Total equals 640 MiB, with every worker inside its 420 MiB **steady-state** budget.

**Question 3.** How much state changes owners in that plan?

**Answer:** `S2=100 MiB`, `S3=80 MiB`, `S5=50 MiB`, totaling **230 MiB**. Actual transmitted bytes can differ due to compression, checkpoint layout, and retries.

**Question 4.** Does 100 MiB/s guarantee migration completes in 2.3 seconds?

**Answer:** **No.** 2.3 seconds is an ideal floor for moving 230 MiB at that rate. It excludes snapshots, restores, replays, owner fencing, warmup, and checkpoints.

**Question 5.** Can we scale in to a single worker with a 420 MiB budget?

**Answer:** Not under this state model: **640 MiB > 420 MiB**. You must raise budgets/change architecture or trim state under a **valid data policy** first.

**Question 6.** Latest checkpoint is 200 MiB, sustained restore is 50 MiB/s, and 120,000 events remain to replay at 20,000 events/s. Basic sequential estimate?

**Answer:** Roughly **4s restore + 6s replay = 10s**, excluding detection, startup, warmup, and sinks. Adding the illustrative 2s overhead gives ~**12s**. Measure empirically.

**Question 7.** During catch-up, the worker processes 20,000 events/s while the source keeps sending 12,000 events/s, with 120,000 backlog remaining. How long to catch up at steady rates?

**Answer:** Net backlog drain is **8,000 events/s**; roughly **15 seconds**. If the worker only sustained 10,000 events/s, backlog would never clear against a 12,000 events/s source.

**Question 8.** An incremental checkpoint's latest delta is 8 MiB; can we conclude restores download only 8 MiB?

**Answer:** **No.** Restores may pull the base, multiple deltas, SST files, and metadata; measure actual restore bytes and time.

**Question 9.** Shard S0 holds fewer bytes than others yet burns 80% CPU. Will adding RAM and splitting other shards cure S0's lag?

**Answer:** **No.** This is **compute/hot-key skew**. Address placement by update rate, split operators in order-preserving ways, pre-aggregate safely, or adjust architecture.

**Question 10.** Why is fencing needed when Worker A loses its lease and Worker B restores the same shard?

**Answer:** A may wake from a GC pause or network partition and emit stale side effects. Fencing at commits/sinks prevents A from overwriting state published by B.

**Question 11.** Should we cut dedup TTL from seven days to one hour just to shrink state?

**Answer:** Only if the **replay/late-data horizon and business contract** allow it, or another dedup store covers the gap. If sources can replay two-day-old events, cutting TTL risks double-counting.

**Question 12.** If the dashboard says "3 workers RUNNING," how do we verify the scale succeeded?

**Answer:** Verify **shard ownership, fresh checkpoints, source lag draining, working restores, peak memory, sink commits, sum/count reconciliation, and p95/p99 latency**. Worker count alone only reflects topology.

## 21. Deployment and Operations Checklist

Before scaling up or down, confirm:

- **State inventory:** are entity, window, dedup, join, timer, source, and sink states plus retentions explicitly defined?
- **Sizes:** are live/physical/checkpoint bytes measured **per shard and worker**, not only cluster-wide?
- **Budgets:** is headroom reserved for heap/native/disk/network/GC and **peak migration**, not just steady state?
- **Placement:** are shards small enough to balance load? Are partitioners/key serializers/max parallelism compatible?
- **Skew:** are `events/s`, per-key CPU, and hot partitions measured? Are any shards unsplittable?
- **Restore:** are checkpoint loads, state rehydration, WAL/delta dependencies, and replay throughput measured?
- **RTO:** does RTO cover detect/assign/restore/replay/catch-up/sink, tested under multi-worker failure?
- **Retention:** do source logs retain long enough to replay past old checkpoints or outages?
- **Consistency:** do source positions, keyed state, timers/watermarks, and sink commits share aligned boundaries?
- **Ownership:** do leases/epochs/fencing block old owners from writing post-handover?
- **Retries:** are resent partials/events blocked from double-counting via verified idempotent sinks?
- **Scale-in:** do total state and peak usage fit inside remaining workers' budgets?
- **Versioning:** do rules, state schemas, key serializers, and dimensions have migration contracts?
- **Backpressure:** during restores, are broker/queue backlogs durable and safely within retention?
- **Monitoring:** are moved bytes, checkpoint age, source lag, restore RTO, state growth, and reconciliation tracked?
- **Rollback:** are valid snapshots/savepoints and rollback paths available without regressing outputs?
- **Verification:** tested scaling 2→3→2, post-commit crashes, lost owners, updates/tombstones, hot keys, and late events?

**Conclusion:** **State sizing** balances **key counts, state types, backend footprints, memory/disk headroom, and growth rates**, while **recovery cost when scaling** depends on **placement, state bytes moved, checkpoints, source replay, owner handoffs, and backlog catch-up capacity**. In DATA_PROCESSING, worker count is only one parameter: scaling Java Collections/Stream API pipelines safely into streaming/distributed execution requires protecting **state–source–sink consistency, data versions, and ownership**, while measuring RTO, skew, and business results before calling any scale a success.
