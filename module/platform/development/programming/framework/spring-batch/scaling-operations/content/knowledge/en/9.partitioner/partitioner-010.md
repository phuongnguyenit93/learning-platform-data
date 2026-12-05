# Avoiding Overly Small Partitions in Spring Batch

When trying to speed up a Spring Batch job, a common reflex is to crank up the partition count: "We have 8 workers, so let's split into 8,000 partitions for better load balancing." Yet each partition carries more than business work. The framework must also create a `StepExecution`, persist metadata, prepare an `ExecutionContext`, instantiate readers and transactions, schedule workers, write checkpoints, and aggregate results. If each partition processes only a few hundred records, orchestration overhead can consume most of the runtime, making **more partitions actually slow the job down**.

The lesson **"Avoiding Overly Small Partitions"** belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed models guided by bottleneck measurements, thread safety, retries/restarts, real resources, and SLAs. The focus here is **choosing an appropriate partition granularity**, rather than hunting for one magic number for every workload.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **partition count**, **worker concurrency**, **chunk size**, and **physical data units**.
2. Enumerate the fixed per-partition setup/teardown overhead in local and remote partitioning.
3. Use measurements to spot when partitions are too small relative to overhead.
4. Estimate a target partition count from total workload volume, SLA, concurrency, and load skew.
5. Coalesce small shards into **logical partitions** while preserving full coverage and zero overlap.
6. Handle abnormally large partitions, record boundaries, hot keys, and mutating data sources.
7. Design a `Partitioner` backed by an **immutable manifest** and stable restarts.
8. Benchmark and observe the right metrics to balance throughput, skew, latency, and metadata cost.
9. Choose when to move from local to remote partitioning without abusing partition counts.

## 2. Are More Partitions Always Faster?

No. Partitioning allows **multiple worker `StepExecution`s** to run across independent data slices. When all workers stay fed and infrastructure has headroom, raising concurrency can reduce total runtime. Beyond the sweet spot, however, excessive splitting introduces **per-partition overhead**.

A typical `Partitioner` returns:

~~~java
Map<String, ExecutionContext> partition(int gridSize);
~~~

Each map entry has a partition name and its own context. The splitter creates or restores a worker `StepExecution` by name, and `PartitionHandler` executes those `StepExecution`s in one JVM or distributes them across JVMs.

~~~mermaid
flowchart TB
    P["Partitioner creates N logical partitions"] --> S["StepExecutionSplitter"]
    S --> JR[("JobRepository<br/>StepExecution + ExecutionContext")]
    S --> H["PartitionHandler"]
    H --> Q["Executor / Broker / Worker queue"]
    Q --> W1["Worker A: open → chunks → close"]
    Q --> W2["Worker B: open → chunks → close"]
    Q --> W3["Worker C: open → chunks → close"]
    W1 --> JR
    W2 --> JR
    W3 --> JR
~~~

**One logical partition does not mean one thread or one transaction.** In an example where a worker step uses `chunk(500)`, a 100,000-record partition executes hundreds of sequential chunk transactions inside that single worker.

### 2.1. Three Easily Confused Variables

| Variable | Meaning | Example |
| --- | --- | --- |
| `P` — logical partition count | Number of named slices with distinct contexts | `P = 80` |
| `C` — worker concurrency | Number of worker `StepExecution`s able to run simultaneously | `C = 8` |
| `K` — chunk size | Number of input items per typical chunk inside a worker step | `K = 500` |

With `P = 80`, `C = 8`, and `K = 500`, roughly up to 8 **worker `StepExecution`s** run concurrently in the illustrative local partitioning setup. Each worker processes chunks of 500 items; there are **not** 80 threads or `80 × 500` items committed in a single transaction.

Setting `gridSize(80)` on the manager step is only a **hint** for the partitioner/splitter; the partitioner does not have to return 80 entries. `TaskExecutor`, consumer concurrency, and downstream limits determine active worker count. In remote partitioning, pod count is another independent limit.

## 3. Where Does Fixed Per-Partition Overhead Come From?

A partition typically incurs two categories of cost:

- **Useful work:** reading, transforming, and writing the items business logic requires.
- **Orchestration/setup overhead:** everything required to create, schedule, launch, track, and close a partition.

| Layer | Examples of Overhead | As Partition Count Grows |
| --- | --- | --- |
| Manager / partitioner | Generate keys, build contexts, validate manifest | Usually scales with partition count and plan complexity |
| `JobRepository` | Persist `StepExecution`, `ExecutionContext`, statuses/counters | More records, metadata writes, and queries |
| Scheduler / executor | Task submission, queuing, context switches, tracking | Deeper queues and higher scheduling cost |
| Worker step lifecycle | `beforeStep`, scoped bean instantiation, `ItemStream.open/close` | Repeated for every `StepExecution` |
| Reader | Open file/cursor, prepare query, initialize fetch state | More file opens, queries, and connection setups |
| Writer / transaction | Prepare statements, commit chunks, flush/log | Overhead spikes especially for tiny-item partitions |
| Remote middleware | Serialize request/context, broker publish/consume/ACK/reply | More messages, network RTTs, and potential failures |
| Monitoring | Per-partition logs/metrics, tracing, aggregation | Higher cardinality and log volume |
| Failure / restart | Tracking many `StepExecution`s, handling many tiny results | Finer-grained restart, yet bloated metadata |

There is no universal "fixed 100 ms overhead" across all systems. A fast JDBC worker might start in a few milliseconds, whereas opening a file from object storage or fetching an auth token over HTTP can take hundreds of milliseconds.

### 3.1. Local and Remote Partitioning Have Different Overheads

**Local partitioning:** multiple worker `StepExecution`s run inside the same JVM, usually via `TaskExecutorPartitionHandler`. No broker is required, yet scheduling, threads/`@StepScope`, reader open/close, metadata, and transactions still incur cost.

**Remote partitioning:** the manager dispatches `StepExecutionRequest`s to worker JVMs; workers read/process/write shards themselves. On top of the costs above, you pay for middleware, network, serialization, request intake, remote metadata updates, and possibly replies or manager polling.

Thus, a partition with 100 ms of useful work might be tolerable in some local setups yet terrible in a remote setup costing 150–300 ms of setup/transport every time. Always **measure on the real system** instead of guessing from architecture labels.

## 4. A Simple Granularity Model

Let:

- `w`: useful runtime of one partition if executed alone.
- `h`: average fixed per-partition overhead, which may not parallelize fully.
- `C`: number of workers actually running concurrently.
- `P`: total number of partitions.

Ideal useful-time ratio of a partition:

\[
\eta_{\mathrm{useful}} = \frac{w}{w+h}.
\]

Hypothetical example with `h = 150\,\text{ms}`:

| Useful Work / Partition | Overhead | Useful Ratio | Assessment |
| ---: | ---: | ---: | --- |
| 50 ms | 150 ms | 25% | Overhead dominates |
| 150 ms | 150 ms | 50% | Every unit of work pays equal overhead |
| 1,350 ms | 150 ms | 90% | Reasonably healthy if skew is low |
| 5,000 ms | 150 ms | 97.1% | Low overhead, though check tail/skew |

**This is an illustrative calculation**, not a Spring Batch threshold. Using a 90–95% useful-work target as an experimental hypothesis can be sensible, though you should not force overly huge partitions if one slow shard drags out the job or when fine-grained restarts matter.

### 4.1. Rough Approximation of Total Runtime

If total **sequential useful work** is `W`, data is split fairly evenly, overhead `h` is paid per partition, and `C` workers run, an idealized lower bound is:

\[
T_{\mathrm{parallel}}
\gtrsim
\frac{W+P h}{C}.
\]

This simple formula assumes both work and overhead distribute roughly evenly across C workers. In reality, there are also **sequential manager costs**, scheduling delays, critical-path stragglers, skew, DB/API caps, and publish steps. Treat it as a **rough lower-bound intuition**, not a production forecasting formula.

A more memorable mental model:

\[
T_{\mathrm{job}}
\approx
T_{\mathrm{plan}}
+T_{\mathrm{dispatch}}
+T_{\mathrm{worker\ critical\ path}}
+T_{\mathrm{aggregate}}
+T_{\mathrm{validate/publish}}.
\]

As `P` rises, `Tplan`, `Tdispatch`, and overhead on the critical path can grow while imbalance shrinks. The goal is finding the **balance point** between those two opposing forces.

### 4.2. 12-Million-Record Example

Assumptions:

- `N = 12,000,000` items.
- One worker sustains `R = 5,000` items/s independently without downstream bottlenecks.
- `C = 8` workers.
- Per-partition overhead `h = 0.2` seconds.
- Balanced partitions, zero contention or retries.

Sequential useful time:

\[
W = \frac{12,000,000}{5,000}=2,400\text{ seconds}.
\]

Ideal eight-worker floor:

\[
W/C = 300\text{ seconds}.
\]

| Partition Count `P` | Avg Items / Partition | Work / Partition | Total Overhead `P h` | Rough Estimate `(W+Ph)/C` |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 1,500,000 | 300 s | 1.6 s | 300.2 s |
| 80 | 150,000 | 30 s | 16 s | 302 s |
| 800 | 15,000 | 3 s | 160 s | 320 s |
| 8,000 | 1,500 | 0.3 s | 1,600 s | 500 s |

All numbers are **idealized hypotheticals**, not real benchmarks. Here `P=8` and `P=80` look nearly identical under perfect balance. Yet if a few shards are abnormally heavy, `P=80` can outperform `P=8` in practice by reducing tail/skew. Meanwhile `P=8,000` lets overhead explode, all else equal.

The right question is not "what is the maximum number of partitions?", but **"how many independent work units keep C workers busy without paying excessive overhead?"**

## 5. Relationship Between Partition Count and Load Skew

If you create strictly `P=C` partitions and one partition takes 30 minutes while the other seven take 2 minutes, those seven workers sit idle for a long time. The job cannot finish before its slowest partition.

~~~mermaid
gantt
    title Illustrative example: 4 workers with partition skew
    dateFormat  X
    axisFormat %s
    section Worker A
    partition A (heavy) : 0, 30
    section Worker B
    partition B       : 0, 4
    section Worker C
    partition C       : 0, 4
    section Worker D
    partition D       : 0, 4
~~~

The chart uses **illustrative time units**, not real calendar dates. With `P=C`, the scheduler cannot move half of A's workload onto B if partition A is a single sequential `StepExecution`.

Creating **moderately more partitions than C** lets idle workers pick up the next slice, improving load balance. Trying `P/C` ratios of 2, 4, or 8 when work is skewed is a reasonable **starting experiment**, not a Spring Batch rule.

### 5.1. Partition Units Should Reflect Cost, Not Just Record Count

100,000 short order lines can run faster than 10,000 lines carrying huge JSON blobs or slow API calls. Splitting equally by record count when item difficulty differs still produces skewed partitions.

Signals for estimating weights:

- Expected item count.
- Total bytes to read/write.
- Processor complexity (record type, joins, external API calls).
- Mean / `p95` duration on sample data.
- Volume and type of retry-prone records or hot write locks.
- Data locality, shard/tenant affinity, and per-key ordering constraints.

You can define **estimated work units**:

\[
\widehat{W_i}
= a\cdot\text{items}_i
+b\cdot\text{bytes}_i
+c\cdot\text{expectedExternalCalls}_i.
\]

Coefficients `a, b, c` must be **calibrated with benchmarks**. Never assume byte size always scales linearly with CPU time.

### 5.2. One Huge File Cannot Split Itself by Renaming

If inputs consist of one 50 GB file and hundreds of tiny KB files, coalescing the tiny files fixes the small-file overhead yet **cannot split the giant file**. Splitting a giant file requires a reader that splits cleanly at record boundaries, handles encoding/newlines, checkpoints accurately, and uses an immutable snapshot. For CSVs with quoted newlines or non-seekable compressed formats, arbitrary byte-range cuts corrupt data.

For DB tables, half-open ID ranges `[minInclusive, maxExclusive)` work well when indexes and snapshots fit. Avoid cutting by shifting offsets when the source has concurrent inserts/deletes.

## 6. Process for Choosing Partition Count

Follow a practical sequence:

1. **Pin the SLA:** how many minutes of processing budget remain for N items/bytes after subtracting setup, validation, publishing, and recovery buffer?
2. **Measure baseline:** how many items/s can a single worker read–process–write, plus `p95` chunk duration, `StepExecution` startup cost, and metadata overhead?
3. **Determine concurrency ceiling `C`:** CPU cores, I/O, Hikari connections, API quotas, broker limits, and database locks.
4. **Measure work skew:** build histograms by file/range/tenant and estimate per-shard cost.
5. **Pick initial `P`:** large enough to keep a work queue ahead of `C` workers, while giving each partition substantial work relative to `h`.
6. **Assess restarts:** huge shards mean longer recovery on failure; tiny shards bloat metadata and dispatch.
7. **Benchmark multiple `P` values:** hold `C` and chunk size fixed while sweeping `P`, then tune `C` from measured data.
8. **Verify outputs:** committed throughput and reconciliation must be accurate, not merely `COMPLETED` status.

### 6.1. Estimating Target Work per Partition from Overhead

If you want overhead to stay below a target fraction `\alpha` of normal partition runtime:

\[
\frac{h}{w+h}\le\alpha
\quad\Rightarrow\quad
w\ge h\left(\frac{1}{\alpha}-1\right).
\]

For example, `h=200` ms and a 5% overhead cap:

\[
w\ge0.2\times(20-1)=3.8\text{ seconds}.
\]

This is a **simple-model lower bound**. It does not guarantee `w = 3.8` seconds is optimal: `p99` setup spikes, skew, DB contention, and restart headroom may require adjusting higher or lower.

### 6.2. Estimating a Feasible Partition Count

Suppose total sequential processing time is `W=2,400` seconds, and each partition targets at least 3.8 seconds of work:

\[
P\lesssim \frac{2,400}{3.8}\approx631.
\]

With 8 workers, starting tests at `P=32` or `P=64` may make far more sense than `P=600` because it still supplies ample slices for scheduling while avoiding unnecessary overhead. This is only a **measurement starting point**; if a few hot ranges dominate, address skew rather than blindly trusting the formula's `P`.

### 6.3. Why "Partition Size" Should Not Be Equated with "Chunk Size"

With chunk size 500:

- A 50-item partition runs **one small chunk**, yet still pays to create a `StepExecution`, open the reader, and commit metadata.
- A 500-item partition runs roughly one chunk of data.
- A 50,000-item partition runs roughly 100 chunks within the same worker step.

A pragmatic guideline is to avoid spawning thousands of partitions that each process only a few dozen items when start/stop cost is high. Still, **there is no Spring Batch rule requiring a partition to contain at least X chunks**. Measure using actual runtime, bytes, and work units.

## 7. Coalescing Small Physical Shards into Logical Partitions

One way to cut overhead is separating:

- **Physical shard:** a small file, DB partition, object-storage object, or tiny ID interval produced by the source.
- **Logical partition:** a Spring Batch work unit receiving its own `StepExecution`; it can contain **multiple physical shards**.

Example with 10,000 tiny CSV files:

~~~text
Without coalescing:
  10,000 files -> 10,000 StepExecutions
  each step opens 1 file, runs 1 chunk, closes

With coalescing:
  10,000 files -> 100 logical partitions
  each step processes a list of ~100 files
  reader advances across files inside one StepExecution
~~~

A logical partition's worker must support sequentially reading multiple files—for example `MultiResourceItemReader` or a custom reader over a manifest group—while checkpointing both **file position and record position** accurately. Never stuff a single random URI string into context and ignore the rest.

### 7.1. Never Merge Disjoint Ranges into One Big Min/Max Range

Suppose a group contains `[1,1000]` and `[5000,6000]`, while IDs `[1001,4999]` belong to another group. If the first group's worker runs:

~~~sql
-- WRONG if the group was only assigned two disjoint ranges:
SELECT * FROM orders
WHERE order_id BETWEEN 1 AND 6000;
~~~

This query pulls in the middle span and duplicates data owned by the other group. The worker must retain the list of disjoint segments in its **group manifest** and query segment by segment, or build groups that preserve contiguous ranges.

Valid query matching the group's two ranges:

~~~sql
SELECT order_id, amount
FROM orders
WHERE (order_id BETWEEN 1 AND 1000)
   OR (order_id BETWEEN 5000 AND 6000)
ORDER BY order_id;
~~~

With thousands of segments, you do not have to glue thousands of `OR` clauses into one query. Use a staging table mapping `groupId → range` or have the reader iterate segment by segment; inspect execution plans, indexes, and transactions on your real database.

### 7.2. Preserving Per-Business-Key Ordering

If records for the same account must be processed in order, never group or split in a way that lets two workers update the same account concurrently without versioning rules. Group by `customerId`/stable hash bucket and use version-checked writers, optimistic locking, or per-key serialization.

Coalescing shards solves **orchestration overhead**; it does not automatically solve commit ordering or idempotency.

## 8. Designing an Immutable Partition Plan Before Execution

To coalesce shards while keeping restarts safe, the easiest approach to verify is creating an **immutable work-group manifest** before the manager splits the job.

Example plan table:

| `snapshot_id` | `group_key` | `group_manifest_uri` | `estimated_items` | `estimated_work_ms` |
| --- | --- | --- | ---: | ---: |
| `daily-2026-11-25-v1` | `group-000` | `store://snapshot/v1/groups/000.json` | 125,000 | 30,000 |
| `daily-2026-11-25-v1` | `group-001` | `store://snapshot/v1/groups/001.json` | 118,000 | 28,000 |
| `daily-2026-11-25-v1` | `group-002` | `store://snapshot/v1/groups/002.json` | 130,000 | 32,000 |

Each `group_manifest_uri` describes a non-overlapping list of small shards. A worker `StepExecution` only needs `snapshotId`, `groupKey`, and URI/version to read its exact group. Never stuff lists of tens of thousands of filenames into `ExecutionContext` because contexts are serialized/persisted in `JobRepository`, have size limits, and inflate metadata cost.

### 8.1. When Should the Manifest Be Created?

- Lock in the input cutoff/snapshot.
- Collect size/estimated-work statistics per physical shard.
- Group shards into work groups using a deterministic, versioned rule.
- Validate coverage/disjointness and freeze the immutable manifest.
- **Then** launch the `JobInstance` with identifying `snapshotId`.

Never regenerate a different plan each time `partition(gridSize)` is called on restart. If the manifest must change because workload grew, apply it to a **new `JobInstance`** or run an explicitly reconciled migration/reprocessing workflow.

### 8.2. Group Names Must Be Stable

Use traceable names like `group-000`, `group-001`, ... tied to a fixed manifest version. Never use `UUID.randomUUID()` or nondeterministic `File.listFiles()` order on restart. `PartitionNameProvider` can speed up retrieving the name list on restart without recomputing the grouping plan, though it does not replace `Partitioner` on the first run.

**Important:** worker/pod counts can change on restart; that **never justifies** changing partition keys or redistributing shards from the old plan. `JobRepository` ties checkpoints to each partition's `StepExecution` identity.

## 9. Algorithm for Coalescing Small Shards by Estimated Work

A simple solution is **grouping consecutive shards in a deterministically sorted list** until reaching the target work units. This algorithm prioritizes determinism and verifiability rather than claiming optimal bin packing.

Suppose the input is:

~~~text
shard-A:  80 work units
shard-B: 120
shard-C:  20
shard-D: 200
shard-E:  40
shard-F: 140
target per group: ~200 units
~~~

A sensible plan:

~~~text
group-000 -> [A, B]      = 200
group-001 -> [C, D]      = 220
group-002 -> [E, F]      = 180
~~~

When a single physical shard is much larger than the target, coalescing alone cannot split it: handle it separately if you need to reduce skew.

### 9.1. Java Example for Group Planning

The code below has no dependency on Spring Batch APIs and uses Java 17+:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class WorkGroupPlanner {

    public record SourceShard(String id, long estimatedUnits) {}

    public record PlannedGroup(String key,
                               List<SourceShard> shards,
                               long estimatedUnits) {}

    public static List<PlannedGroup> coalesce(
            List<SourceShard> input, long targetUnits) {

        if (targetUnits <= 0) {
            throw new IllegalArgumentException("targetUnits must be > 0");
        }

        List<SourceShard> ordered = input.stream()
                .sorted(Comparator.comparing(SourceShard::id))
                .toList();

        List<PlannedGroup> groups = new ArrayList<>();
        List<SourceShard> pending = new ArrayList<>();
        long weight = 0;

        for (SourceShard shard : ordered) {
            if (shard.id() == null || shard.id().isBlank()
                    || shard.estimatedUnits() < 0) {
                throw new IllegalArgumentException("Invalid shard");
            }

            // Already have work and adding this shard would exceed target:
            // start a new group. This is a heuristic, not a global optimum.
            if (!pending.isEmpty() && weight > 0
                    && shard.estimatedUnits() > targetUnits - weight) {
                groups.add(makeGroup(groups.size(), pending, weight));
                pending = new ArrayList<>();
                weight = 0;
            }

            pending.add(shard);
            weight = Math.addExact(weight, shard.estimatedUnits());
        }

        if (!pending.isEmpty()) {
            groups.add(makeGroup(groups.size(), pending, weight));
        }
        return List.copyOf(groups);
    }

    private static PlannedGroup makeGroup(
            int index, List<SourceShard> shards, long weight) {
        return new PlannedGroup(
                "group-%05d".formatted(index),
                List.copyOf(shards), weight);
    }
}
~~~

**Contract of the example:**

- Sorting by shard ID keeps output independent of random listing order.
- `Math.addExact` catches overflow when summing estimated units.
- For a shard exceeding the target, it creates an oversized group: treat that as a signal to consider splitting the physical shard, never silently dropping data.
- The final group can be tiny. Production planners may merge a tiny trailing group into the previous group if it stays within max size/memory and business constraints.
- This algorithm **does not check for duplicate shard IDs** in the input; manifest validation must enforce unique IDs and non-overlapping physical shards.
- Zero estimated work units does not mean dropping the shard: 0-item files may still need recording or filtering under explicit data policy before planning.
- The name `group-00000` is stable **only as long as the input list, `estimatedUnits`, `targetUnits`, and grouping algorithm stay unchanged**. Persist the **planned output** and reuse the frozen plan on restart; never re-run the heuristic on live data expecting names/mappings to stay safe.

### 9.2. Testing Coverage and Determinism of the Planner

For valid inputs, verify:

~~~text
set(shard IDs across all groups)
    == set(shard IDs in the snapshot)

Each shard ID appears in exactly one group.

Same immutable input + target + planner version
    -> same keys and same member list per group.
~~~

If two entries share the same shard ID in a manifest, a `Set` can mask duplicates; check **occurrence frequency** and unique constraints, not just set equality.

## 10. Spring Batch Partitioner Using a Work-Group Manifest

After persisting the output of `WorkGroupPlanner` as an **immutable manifest**, `Partitioner` simply reads the finalized groups. Example record representing a group:

~~~java
public record WorkGroup(
        String key,
        String manifestUri,
        long estimatedUnits) {}

public interface WorkGroupStore {
    // Must access the immutable plan tied to snapshotId.
    List<WorkGroup> groupsFor(String snapshotId);
    List<String> groupKeysFor(String snapshotId);
}
~~~

Implementing `Partitioner` together with `PartitionNameProvider` for restart optimization:

~~~java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.PartitionNameProvider;
import org.springframework.batch.item.ExecutionContext;

public final class CoalescedPartitioner
        implements Partitioner, PartitionNameProvider {

    private final WorkGroupStore store;
    private final String snapshotId;

    public CoalescedPartitioner(
            WorkGroupStore store, String snapshotId) {
        this.store = store;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<WorkGroup> groups = store.groupsFor(snapshotId);
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (WorkGroup group : groups) {
            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("snapshotId", snapshotId);
            ctx.putString("groupKey", group.key());
            ctx.putString("manifestUri", group.manifestUri());
            ctx.putLong("estimatedUnits", group.estimatedUnits());

            if (result.putIfAbsent(group.key(), ctx) != null) {
                throw new IllegalStateException(
                        "Duplicate group key: " + group.key());
            }
        }

        if (result.isEmpty()) {
            throw new IllegalStateException(
                    "No partitions for snapshot " + snapshotId);
        }
        return result;
    }

    @Override
    public Collection<String> getPartitionNames(int gridSize) {
        List<String> keys = store.groupKeysFor(snapshotId);
        if (keys.isEmpty()
                || new LinkedHashSet<>(keys).size() != keys.size()) {
            throw new IllegalStateException(
                    "Invalid partition keys: " + snapshotId);
        }
        return List.copyOf(keys);
    }
}
~~~

### 10.1. Production Hardening Requirements

- `WorkGroupStore` must use an **immutable snapshot/plan**, returning valid keys and preserving finalized order/identity across restarts.
- Validate non-blank `group.key()`/`manifestUri()`, valid `estimatedUnits`, and ensure group manifests neither omit nor overlap shards.
- Version the planner and checksum manifests to detect drift instead of recomputing a plan from new data.
- Scope the partitioner with `@StepScope` if it binds `snapshotId` via `jobParameters`, avoiding mutable singletons shared across jobs.
- `groupKeysFor` must return **all keys of the original plan**, not just failed groups; the splitter reconciles statuses against `JobRepository`.
- Keep contexts compact with references and small metadata instead of embedding thousands of URIs.
- If inputs are genuinely empty, handle an explicit "skip job/step with empty output" policy rather than treating a missing manifest as success.
- `gridSize` may be unused in this example because the manifest already fixed `P`. That is fine with clear intent and stable group names.
- In remote partitioning, workers must be able to read the group manifest from shared/object storage and access the data—not just see paths valid on the manager.

### 10.2. Manager and Worker Configuration

A local partitioning manager step using the partitioner:

~~~java
@Bean
public Step orderManagerStep(
        JobRepository repository,
        @Qualifier("coalescedPartitioner") Partitioner partitioner,
        @Qualifier("orderWorkerStep") Step worker,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("orderManagerStep", repository)
            .partitioner("orderWorkerStep", partitioner)
            .step(worker)
            .gridSize(32) // hint; the finalized plan may have a different group count
            .taskExecutor(executor)
            .build();
}
~~~

This snippet targets **Spring Batch 5.2.x**, omitting executor, worker reader/writer, and bean wiring to stay focused on `Partitioner`. The worker step uses `@StepScope` to bind `manifestUri`, sequentially processes each physical shard in the group, and checkpoints both **shard index + record index**.

In remote partitioning, `PartitionHandler` replaces local dispatch with middleware/worker JVMs, without changing the logical partition contract or checkpoint/idempotency requirements.

## 11. Restart: Coalescing Small Shards Without Breaking Metadata

Each partition has its own `StepExecution` and `ExecutionContext`. When a `JobInstance` fails, the framework consults `JobRepository` history to pick incomplete partitions for restart.

Example with 32 logical partitions:

~~~text
group-00000 ... group-00029 : COMPLETED
group-00030                   : FAILED
group-00031                   : COMPLETED

Restart same JobInstance:
  group-00000..00029 and 00031 -> skipped by default
  group-00030                 -> worker resumes from checkpoint
~~~

**Never use a restart as an excuse to switch from 32 groups to 128 groups**, because `StepExecution` names and group-key-to-shard mappings will shift. Changing worker thread/pod counts does not require changing the plan; keep group keys stable and tune concurrency in the handler/executor.

### 11.1. Overly Large Coalesced Partitions Also Have Recovery Costs

Large partitions cut overhead, yet when a worker fails:

- Many remaining items may still need processing in that partition.
- The worker holds a reader or cursor open longer, raising resource-timeout risk.
- One heavy shard can cause tail latency.
- Losing `ExecutionContext` or having unstable inputs can force redoing most of the partition.

Still, **a large partition does not necessarily re-run from scratch** if a chunk-oriented worker persists valid checkpoints. Distinguish the **restart unit (`StepExecution` partition)** from the **resume point (checkpoint of committed chunks inside that partition)**. Choose granularity from **measured recovery time**, not an assumption that "every large partition restarts from zero".

### 11.2. Name and Plan Stability

When an application implements `PartitionNameProvider`, `getPartitionNames(gridSize)` on restart returns only the finalized group names, and Spring Batch loads old contexts. This interface avoids re-running expensive coalescing logic, yet cannot rebuild metadata if `JobRepository` is lost.

If a plan is modified between two `JobExecution`s of the same `JobInstance`, even if names stay the same, group-to-shard mappings can corrupt. Make the **immutable manifest the source of truth** and disallow silent edits.

## 12. When a Group Holds Multiple Physical Shards, How Does the Reader Checkpoint?

A logical partition might contain 100 small files. The worker must remember **which file index** and **which item index within that file** it is reading. Conceptual context example:

~~~text
groupKey         = group-00012
manifestUri      = store://snap/v42/groups/00012.json
currentShardIndex = 37
currentItemIndex  = 920
~~~

Keys `currentShardIndex` and `currentItemIndex` are illustrative only; actual key names depend on the reader implementation. Do not manually write these keys into context on every `read()` and assume checkpointing is done. `ItemStream.update(...)` must coordinate with Spring Batch's commit lifecycle so positions persist **atomically with written data**.

Consider `MultiResourceItemReader` backed by `FlatFileItemReader` when reading multiple files; verify sort order, resource versions, reader name, and `saveState` against your exact Spring Batch version. If inputs live in object storage, prevent the file list from mutating after the job starts.

### 12.1. Idempotency When Coalescing Files

Grouping multiple files into one partition does **not** eliminate the chance of chunks re-running after a rollback or crash. Writers need unique business keys or idempotency keys whenever business effects can replay.

PostgreSQL example:

~~~sql
INSERT INTO normalized_order(order_id, source_version, amount)
VALUES (:orderId, :sourceVersion, :amount)
ON CONFLICT (order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE normalized_order.source_version < EXCLUDED.source_version;
~~~

This writer illustrates preventing an older source version from overwriting a newer version and avoiding duplicate rows. Add handling for **identical version with differing payloads** and other business rules; never assume an upsert handles side effects like emails or fund transfers.

## 13. Benchmarking to Pick Partition Granularity

To determine a sound `P`, sweep **P** while holding **C**, chunk size, and input snapshot fixed. Hypothetical example with eight workers and identical data/DB:

| Partition Count `P` | `P/C` | Avg Items / Partition | *Hypothetical* Total Job Time | `p95` Partition Setup | Observation |
| ---: | ---: | ---: | ---: | ---: | --- |
| 8 | 1 | 1,500,000 | 9.5 min | 200 ms | Skew leaves workers idle |
| 32 | 4 | 375,000 | 6.3 min | 210 ms | Well balanced |
| 64 | 8 | 187,500 | 6.1 min | 210 ms | Likely sweet spot |
| 256 | 32 | 46,875 | 6.7 min | 230 ms | Metadata cost creeping up |
| 2,048 | 256 | ~5,859 | 10.8 min | 280 ms | Excessive dispatch/setup |
| 8,192 | 1,024 | ~1,465 | 21.4 min | 390 ms | Overhead dominates |

**These figures are completely hypothetical**, illustrating the U-shaped curve: initially more splitting reduces skew, and past a threshold adding partitions slows the job. Real benchmarks may show a different curve, especially if DB writes saturate or per-partition fixed cost is high.

### 13.1. What Components Should Be Measured?

| Group | Metrics to Record | Interpretation |
| --- | --- | --- |
| Partition plan | `partition()` duration, group count, manifest read time | Is planning eating into the SLA? |
| `JobRepository` | `StepExecution` create/update latency, metadata rows, DB connections | Does high `P` overload the metadata DB? |
| Worker startup | Dispatch to first committed chunk, reader open time | How big is per-partition overhead? |
| Useful work | Committed items/s, bytes/s, CPU time, and DB write TPS | Is business throughput actually rising? |
| Tail / skew | `p50`/`p95`/`p99`/max partition duration, longest partition | Does higher `P` shrink stragglers? |
| Scheduler / transport | Executor queue, broker oldest request age, reply/poll lag | Are tasks piling up or messages lagging? |
| Resource saturation | CPU, heap, GC, Hikari pending, DB locks, IOPS, API 429s | Where is the bottleneck? |
| Correctness | Unique IDs, expected totals, checksums, and restart result | Were items lost/duplicated after coalescing? |
| SLA | End-to-end completion, validation/publish, and recovery margin | Does the design meet real deadlines? |

When measuring overhead, distinguish **queue wait** from **worker setup**; if a `StepExecution` sat in queue for 5 minutes waiting for a busy thread pool, do not blame `reader.open()` for taking 5 minutes.

### 13.2. Which Levels Should A/B Benchmarks Test?

For example, with `C=8`, test `P=8, 16, 32, 64, 128` first; only test thousands of partitions if results and workload justify it. Once a healthy range for `P` is found, tune `C` within CPU/DB/API budgets and chunk size against commit overhead.

Test **typical day, peak day, skewed day, backfill**, and failure restarts. A setting that meets SLAs on an average day yet misses month-end peak is insufficient.

## 14. Database Pool and Orchestration Limits

Raising `P` does not directly raise concurrency when `C` is capped. Still, overly high `P` loads metadata and triggers frequent reader open/close cycles; raising `C` simultaneously adds pressure to the connection pool.

Suppose 8 concurrent workers each hold one JDBC cursor connection and need another connection to commit chunks, while Hikari `maximumPoolSize` is 12. Multiple workers can stall waiting for connections even at low CPU. Measure **connection hold time**, Hikari active/pending counts, and DB wait events; never assume "8 workers always need only 8 connections".

In remote partitioning, total connection ceilings across worker pods add up. For instance, 10 pods with max pool 12 each plus one manager pool of max 8 gives a configured ceiling of:

\[
C_{\mathrm{configured}}=10\times12+8=128
\]

before counting any other applications. Never design 10,000 partitions simply because your broker can queue 10,000 messages; the database may not sustain the write concurrency.

### 14.1. Choosing Between Fewer Partitions and Lower Concurrency

- **`P` too high, `C` appropriate:** metadata/lifecycle overhead climbs; consider **coalescing shards** and lowering `P`.
- **`P` appropriate, `C` too high:** connection/lock contention climbs; lower worker concurrency or tune the DB.
- **`P` too low, `C` high:** some workers sit idle; raise `P` or split hot shards.
- **`P` high, `C` low, yet many stragglers:** evaluate load skew and batching before rushing to raise `C`.
- **DB writer already saturated:** raising either `P` or `C` will not reliably boost throughput; optimize transactions, write patterns, or downstream capacity.

## 15. Risks of Misguided Optimization

| Mistake | Consequence |
| --- | --- |
| "More partitions always utilize more CPU." | Beyond the useful threshold, overhead/scheduling climbs while `C` stays fixed. |
| "`gridSize` equals thread count." | `gridSize` is only a hint to the partitioner; handler/executor controls concurrency. |
| "Every file must be its own partition." | Thousands of tiny files spawn excessive `StepExecution`s; coalesce them instead. |
| "Large chunk sizes fix tiny partitions." | Big chunks do not eliminate `StepExecution`/open/close overhead and raise memory/lock footprint. |
| "Coalesce multiple ranges via min/max." | Across disjoint ranges, queries read records belonging to other groups. |
| "Equal item counts per group are enough." | CPU/I/O/API cost rarely scales uniformly with item count. |
| "The larger the group, the better." | Tail/skew and recovery time grow; readers hold resources longer. |
| "Changing group keys on restart rebalances load." | Corrupts metadata and checkpoints of the existing `JobInstance`. |
| "Store the whole file list in `ExecutionContext`." | Bloats metadata payloads, serialization/DB pressure, and slows restarts. |
| "A `COMPLETED` partition guarantees valid output." | You must still reconcile coverage, checksums, and business accuracy. |
| "When DB bottlenecks, add more workers." | Increases lock contention, timeouts, and retry storms. |
| "One benchmark on uniform data is enough." | Peak/skew/retry/remote latency shift the optimal point. |

## 16. Correctness and Performance Test Scenarios

Suppose a snapshot has **5,000 files** and 10 million items. The planner coalesces them into 80 work groups; the manager runs eight workers.

| Scenario | Action | What to Verify |
| --- | --- | --- |
| Coverage | Check mapping of every file to groups | Zero missing files; no file appears in two groups |
| Deterministic plan | Shuffle input listing order and plan again | Given immutable manifest/costs, group plan stays identical |
| Duplicate shard ID | Inject two manifest entries with same ID | Planner/validation detects and fails |
| Oversized shard | One file exceeds target work | Data is never dropped; heavy group flagged for special handling |
| Tiny trailing group | Last group has only a few items | Clear merge policy or justified acceptance |
| Multi-file reader | Kill worker mid-way through the 37th file | Restart restores exact file + item checkpoint |
| Multi-range DB | Group holds two disjoint ranges | Worker does not scan the entire min–max gap |
| Failure restart | 79 groups `COMPLETED`, 1 `FAILED` | Only failed work runs; plan/names unchanged |
| Worker crash post-commit | Kill process and restart | Writer is idempotent; no duplicate business effects |
| Resource limits | Shrink DB pool, raise `C` | Detects saturation; confirms raising `P` does not help |
| Performance | Sweep `P=8/32/80/320/2,000` at `C=8` | Plot throughput, setup overhead, metadata, and tail latency |
| SLA | Increase peak volume/skew and add recovery tests | End-to-end meets deadline with agreed headroom |

### 16.1. Acceptance Invariants

~~~text
1. Every approved physical shard belongs to exactly one logical group.
2. Every approved business item is read/committed as expected.
3. No item outside the approved snapshot/manifest is processed.
4. Restart uses the original group keys and saved ExecutionContext.
5. Final output after crash/restart equals a clean-run reference.
6. The chosen P improves end-to-end throughput without violating DB/API budgets.
7. Peak/skew scenarios still meet the agreed SLA and recovery policy.
~~~

Never assert `readCount == writeCount` alone: filtered items legitimately make the two differ, while duplicates and omissions can cancel out in raw counts. Verify unique business keys, checksums/monetary totals, and approved error-handling rules.

## 17. Implementation Checklist

- [ ] Measured baseline: useful worker duration, setup/dispatch overhead, and metadata cost.
- [ ] Defined `P`, `C`, and `K` separately and correctly applied `gridSize`.
- [ ] Profiled typical, peak, file/ID distribution, and processor complexity.
- [ ] Chose target work units from real cost rather than raw record counts alone.
- [ ] Coalesced tiny shards when overhead was high, and planned splits for giant shards when needed.
- [ ] Every physical shard maps to exactly one logical group with zero gaps or overlaps.
- [ ] Persisted an **immutable work-group manifest** tied to snapshot/`JobInstance`.
- [ ] Kept `ExecutionContext` limited to small references/metadata rather than large data lists.
- [ ] Kept group keys and mappings stable across restarts; added `PartitionNameProvider` where warranted.
- [ ] Multi-file/multi-range readers checkpoint atomically with transactions.
- [ ] Writers use transactions/idempotency and reconcile business outputs.
- [ ] Measured saturation across `JobRepository`, DB/API, and broker/worker pools.
- [ ] Benchmarked multiple `P` levels holding `C`, chunk size, and input constant.
- [ ] Tested crash/restart, skew, overflow, duplicate shards, and manifest drift.
- [ ] SLA includes setup, processing, validation, publishing, and recovery buffer.

## 18. Self-Check Questions

1. Why can 1,000 partitions on eight workers run slower than 80 partitions on the same eight workers?
2. How do `P`, `C`, `K`, and `gridSize` differ?
3. With overhead `h=200` ms/partition and work `w=50` ms/partition, what is the useful-work ratio?
4. To keep overhead at most 5% when `h=200` ms, what minimum seconds of work per partition does the simple model suggest?
5. Why can creating strictly eight partitions for eight workers leave seven workers idle behind one slow hot partition?
6. To process 10,000 tiny files, why should you coalesce multiple files into a single logical partition?
7. Why can't disjoint ID ranges be merged simply using `BETWEEN minId AND maxId`?
8. A partition holds 100 files and the worker crashes at file 37. What info must be checkpointed to resume?
9. Why does scaling worker pods from 8 to 16 on restart not permit arbitrarily changing group keys?
10. How should a shard much larger than target work be handled when the heuristic only coalesces small shards?
11. DB pool pending count rises while throughput stalls as concurrency increases; what should you measure before adding partitions?
12. Which test proves the planner neither drops nor duplicates data when object-storage listing order changes?
13. Why does rising `readCount` not guarantee higher business throughput?
14. If `P=32`, `C=8`, and each worker step uses `chunk(500)`, how many `StepExecution`s run concurrently at most in a local setup? Does chunk size mean 500 threads?
15. Which metrics locate the sweet spot between too few and too many partitions?

**Answer hints:** (1) Every partition pays setup/metadata/dispatch overhead; too many tiny slices inflate overhead. (2) `P` is logical slice count, `C` is concurrent workers, `K` is items/chunk, `gridSize` is a hint. (3) `50/(50+200)=20%`. (4) `0.2×(1/0.05−1)=3.8` seconds. (5) The hot partition's sequential work cannot be reassigned mid-run. (6) Cuts `StepExecution`/open/close overhead. (7) The query would pull in records belonging to other groups. (8) Snapshot/manifest version, file index, and committed item/cursor position. (9) Metadata/checkpoints are keyed to old names and mappings. (10) Split the shard if format/reader allow, or accept the hot shard and design around it. (11) Hikari active/pending, DB locks, transaction duration, API quotas, CPU/IOPS. (12) Compare group membership and per-shard frequency after deterministic sorting. (13) Reads may occur ahead of failures, retries, rollbacks, or uncommitted work. (14) Roughly eight concurrent `StepExecution`s; chunk size is not thread count. (15) End-to-end duration, committed throughput, per-partition setup overhead, `p95`/`p99`/max skew, metadata pressure, and restart SLA.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `gridSize`, manager/worker, `Partitioner`, and scaling models.
- [Spring Batch 5.2 Reference — Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): how `PartitionHandler` dispatches worker `StepExecution`s and restart conditions.
- [Spring Batch API 5.2 — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` returning `Map<String, ExecutionContext>`.
- [Spring Batch API 5.2 — PartitionNameProvider](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/PartitionNameProvider.html): contract for returning partition names on restart.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): managing `ItemStream`, `ExecutionContext`, and checkpoints.
- [Spring Batch Reference — Multi-file Input](https://docs.spring.io/spring-batch/reference/readers-and-writers/multi-file-input.html): reader options when a logical partition processes multiple files.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): JDBC connection pool bounds and DB capacity under concurrency.

> **Core takeaway:** Overly small partitions do not just multiply tasks—they multiply metadata, dispatch, reader lifecycle, and transaction overhead. **Never equate `gridSize` with worker count or chunk size.** Measure fixed per-partition cost, analyze skew, coalesce small physical shards into logical partitions backed by an immutable manifest, and rely on checkpoints and idempotency for restarts. The right partition count keeps workers busy and hits SLAs **without spending most of the runtime orchestrating the partitions themselves**.
