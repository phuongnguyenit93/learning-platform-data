# When to Use Local Partitioning in Spring Batch?

> **Chapter:** Scaling Decision Matrix  
> **Module:** `SPRING_BATCH_SCALING_OPERATIONS` — scaling Spring Batch for high-volume workloads using multi-threaded steps, parallel steps, partitioning, and distributed models; emphasizing bottleneck measurement, thread safety, retry/restart, and resource-driven operations.

## Learning Objectives

After this lesson, you will be able to:

1. Define **local partitioning** accurately and explain how it differs from multi-threaded steps, parallel steps, remote partitioning, and remote chunking.
2. Decide **when to use it** based on data splittability, single-JVM resources, processing duration, recovery requirements, and operational cost.
3. Design non-overlapping partitions with boundaries that remain stable across retries/restarts and handle data skew.
4. Distinguish `gridSize`, actual partition count, `TaskExecutor` concurrency, `chunkSize`, and connection pool sizing.
5. Apply `StepScope`, `ExecutionContext`, `JobRepository`, idempotent writers, and reconciliation checks to guarantee correctness.
6. Establish baselines, step-up load tests, and go/no-go criteria before promoting local partitioning to production.

## 1. Quick Answer: When to Choose Local Partitioning?

**Local partitioning** is Spring Batch's mechanism for splitting a **worker step** into multiple logical partitions. Each partition gets its own `StepExecution` and `ExecutionContext`; the worker steps run **concurrently inside the same JVM process** via a `TaskExecutor`, typically coordinated by `TaskExecutorPartitionHandler`.

Prioritize evaluating **local partitioning** when all of these conditions hold:

1. **Data can be split into independent sets:** by key range, shard, file, tenant, or fixed manifest; every record belongs to its intended slice.
2. **One machine/JVM still has real spare capacity:** CPU, heap, I/O, connection pools, and downstream services can handle higher concurrency.
3. **You want per-partition checkpoints and status:** making it straightforward to observe completed/failed slices and restart eligible partitions.
4. **Multi-node distribution is not yet needed:** you want to avoid operating a message broker, remote worker lifecycles, network hops, and correlation protocols.

Do not use local partitioning merely because a job processes many rows. If the database is already saturated, the reader cannot partition the data, the task requires strict global ordering, or a single JVM lacks CPU/RAM, increasing partition counts can **slow the job down or increase data risk**.

> **Decision rule:** local partitioning fits when **work can be split cleanly**, **local resources exist for concurrent execution**, and **you want to track each slice via Spring Batch metadata**.

### Concrete Illustration

A job reads 8 million finalized records from `invoice_snapshot` and computes each invoice total independently. The server has 8 CPUs, and the database still has bandwidth and connection pool headroom. Those 8 million records can be divided into 16 stable ID ranges; start by running up to 4 slices concurrently in one JVM and benchmark up to 8. This is a strong candidate for local partitioning.

Conversely, if all transactions must be posted to a single ledger in **strict chronological order** where each record depends on the running balance from the previous one, partitioning does not resolve that dependency by itself. You must either redesign invariants per account or keep the order-dependent portion sequential.

## 2. How It Works

A **manager step** invokes a `Partitioner` to produce a map of partition name → `ExecutionContext`. Spring Batch creates and coordinates the corresponding `StepExecution`s, delegates execution of the worker step to a `PartitionHandler`, and aggregates their statuses. In local partitioning, those worker steps run on threads inside **the same JVM**.

~~~mermaid
flowchart TB
    J[Job] --> M[Manager / PartitionStep]
    M --> P[Partitioner builds partition manifest]
    P --> EC1["partition-000: ExecutionContext A"]
    P --> EC2["partition-001: ExecutionContext B"]
    P --> ECN["partition-N: ExecutionContext N"]
    EC1 --> W1[Worker StepExecution A]
    EC2 --> W2[Worker StepExecution B]
    ECN --> WN[Worker StepExecution N]
    W1 --> T[TaskExecutor: bounds concurrent threads]
    W2 --> T
    WN --> T
    T --> S[Reader / Processor / Writer per partition]
    S --> DB[(Business data)]
    W1 -. status, checkpoint .-> JR[(JobRepository)]
    W2 -. status, checkpoint .-> JR
    WN -. status, checkpoint .-> JR
    JR -. status aggregation .-> M
~~~

**Common misconceptions to avoid:**

- `gridSize=16` is a hint for partitioning; it does not create 16 JVMs or guarantee 16 concurrent threads. The `Partitioner` determines how many partitions are returned in the map.
- `TaskExecutor` controls **how many worker steps can run concurrently within the JVM**, bounded by pool/queue configuration and other limits.
- `chunkSize` controls the transaction/chunk size **inside each worker step**. Having 16 partitions with `chunkSize=500` does not mean 8,000 records commit as one transaction.
- Each partition gets its own `StepExecution`, which **does not mean** each partition has isolated hardware resources: all partitions still share CPU, heap, network, disk, DB, and application singletons.
- Local partitioning normally shares a single `JobRepository`; if the JVM crashes, every active worker thread inside that process is affected.

### Key Components to Know

| Component | Purpose | What to watch out for |
|---|---|---|
| `PartitionStep` / manager step | Manages partitions and status | Monitor both manager and worker executions |
| `Partitioner` | Produces partition names and `ExecutionContext`s | Boundaries must be stable, accurate, and non-overlapping |
| `TaskExecutorPartitionHandler` | Executes worker steps locally via `TaskExecutor` | Does not spawn workers on other machines |
| `StepExecution` | Status and counters for a single partition | Restartable depending on step/job policy |
| `ExecutionContext` | Stores partition parameters and checkpoints | Key contract and serialization must remain compatible across restarts |
| `@StepScope` | Instantiates beans per step execution | Prevents sharing non-thread-safe reader/writer state |
| `JobRepository` | Persists execution metadata | More partitions/chunks can increase metadata DB load |

## 3. Scaling Options Comparison Matrix

| Approach | Parallel unit | Where it runs | Best suited when | Primary cost / risk |
|---|---|---|---|---|
| **Single-thread step** | One thread/chunk sequentially | One JVM | Small volume, sequential logic, baseline | Limited throughput |
| **Multi-threaded step** | Concurrent chunks of the **same step execution** | One JVM | Want chunk concurrency and components are concurrency-safe | Reader/writer thread safety, read ordering, complex restarts |
| **Local partitioning** | **Multiple StepExecutions** by data slice | One JVM, multiple threads | Dataset splits independently; need per-partition state/checkpoints | Single-node limit; manifest management and resource contention |
| **Parallel steps** | Distinct steps running concurrently | One JVM or matching deployment model | Multiple independent branches in a flow | Step dependencies, result aggregation |
| **Remote partitioning** | Partitions dispatched to worker processes | Multiple JVMs/nodes | One node lacks resources or horizontal scale is needed | Messaging, ownership, network, version/contracts, distributed observability |
| **Remote chunking** | Manager reads and sends chunks to workers | Multiple JVMs/nodes | Centralized reader; processor/writer need distribution | Request/reply, redelivery, idempotency, manager bottleneck |

**Key distinguishing question:** if the problem involves multiple **business flow branches**, think *parallel steps*. If it is **one step type applied across multiple independent data subsets**, think *partitioning*. If work must span multiple machines, evaluate *remote partitioning*; local partitioning cannot exceed one JVM's resource limits.

### 3.1. Local Partitioning vs. Multi-Threaded Step

Both can use a `TaskExecutor`, but their execution state differs:

- **Multi-threaded step:** chunks belong to a single logical step and may share the reader/processor/writer depending on configuration. You must verify thread safety of every component and checkpoint semantics under concurrency.
- **Local partitioning:** each partition has its own `StepExecution` and context; with properly `@StepScope`d beans, each worker step gets isolated reader/writer state. This is a major advantage for cursor/paging readers scoped to a data range.

Local partitioning still requires auditing **shared singletons**, static caches, DB connection pools, transaction isolation, and shared target tables. Partitions do not create separate JVMs to shield against race conditions.

### 3.2. Local Partitioning vs. Remote Partitioning

Both models share the `Partitioner`, `StepExecution`, and data-boundary concepts. Core differences:

| Criterion | Local | Remote |
|---|---|---|
| Worker location | Threads in the same JVM | Separate processes or hosts |
| Work dispatch | In-process coordination | Requires configured messaging/transport infrastructure |
| Network between manager/worker | No broker needed for internal dispatch | Typically requires messaging/broker or corresponding transport |
| Scaling ceiling | Node CPU, RAM, I/O | Worker cluster and downstream resources |
| On JVM crash | All in-flight partitions are impacted | Other workers may keep running depending on design |
| Operational complexity | Lower | Higher: routing, retries, DLQs, version contracts, scaling |

Do not treat remote partitioning as a mandatory upgrade just because data reaches millions of rows. If the DB is the bottleneck, adding JVMs only intensifies connection and lock contention.

## 4. Decision Tree for Choosing Local Partitioning

~~~mermaid
flowchart TD
    A[Current job misses SLA] --> B{Bottleneck measured?}
    B -->|No| BASE[Measure baseline CPU, I/O, DB, waits, throughput]
    BASE --> B
    B -->|Yes| C{Input splittable independently?}
    C -->|No| ALT[Keep sequential or redesign data dependency]
    C -->|Yes| D{Single JVM has spare resources?}
    D -->|No| E{Downstream still scalable?}
    E -->|No| TUNE[Optimize SQL, pools, I/O, queries, downstream]
    E -->|Yes| REM[Evaluate remote partitioning / multi-node]
    D -->|Yes| F{Need per-slice state/checkpoint?}
    F -->|Yes| LOC[Try local partitioning]
    F -->|No| MT[Compare multi-threaded step and local partitioning]
    LOC --> BENCH[Benchmark 1, 2, 4, 8 workers and reconcile]
    MT --> BENCH
    BENCH --> G{Throughput up and data correct?}
    G -->|Yes| GO[Controlled concurrency rollout]
    G -->|No| REVISIT[Review slicing, skew, and resources]
~~~

The decision tree does not replace benchmarking. It simply narrows the candidate approaches and forces the team to articulate **why** concurrency is being added.

## 5. Prerequisite: Independent and Complete Partitions

Safe partitioning depends more on how you split the data than on thread count. Every business item must be processed **within its exact intended range**, recoverably, and with a clear identifying key.

### 5.1. Correctness Check for a Partition Set

Let `I` be the set of business keys in a fixed logical snapshot and `P_i` be the key set of partition `i`. For one-to-one processing, an ideal partitioning satisfies:

~~~text
Union(P_i) = I                         # No missing data
Intersection(P_i, P_j) = empty (i != j) # No overlapping data
Each partition keeps a stable name and range across restarts
~~~

If a record is intentionally replicated across multiple partitions for computation, you need a different **result-merging rule**; do not blindly apply the "each key appears once" invariant.

### 5.2. Input Splitting Strategies

| Strategy | When suitable | What to verify |
|---|---|---|
| **Range by ID or timestamp** | Orderable keys with fast range scans | Sparse/dense ranges cause skew; cutoffs and inclusive/exclusive bounds |
| **Hash/modulo on business key** | Uniform key distribution, order not needed | Index/SQL support, modulo stability across restarts |
| **List of files/object shards** | Input consists of independent files | Immutable files, version/ETag checks, never read a file twice |
| **Tenant/merchant/region** | Clear business boundaries | Huge tenants create overloaded partitions; access isolation |
| **Estimated-volume manifest** | Heavily skewed data needing balanced partitions | Requires durable, reproducible snapshot/manifest |

A SQL query using half-open intervals on a frozen input:

~~~sql
SELECT id, amount, merchant_id
FROM invoice_snapshot
WHERE batch_id = :batch_id
  AND id >= :from_inclusive
  AND id < :to_exclusive
ORDER BY id;
~~~

Example ranges:

~~~text
partition-000: [0,       1_000_000)
partition-001: [1_000_000, 2_000_000)
partition-002: [2_000_000, 3_000_000)
...
~~~

The `[a,b)` notation means `a` is included and `b` is excluded. Using half-open ranges prevents adjacent partitions from both reading a boundary ID. These ranges are illustrative; production must compute from actual keys and guarantee no records fall outside all ranges.

**Snapshot stability is required:** if the source table is still receiving inserts, updates, or deletes while workers run, two workers can see inconsistent state. A fixed `batch_id`, snapshot table, or high-water mark prevents missing or duplicated reads on restart. For paging readers, the sort key must be **unique and stable**.

### 5.3. Data Skew Breaks Equal-Range Assumptions

Splitting into 16 equal-length ID ranges does not mean the 16 ranges carry equal processing work. For example, if one range holds 70% of records while others are nearly empty, overall job runtime is dictated by the **slowest partition**.

Mitigations:

1. Profile record density and per-range processing cost before splitting.
2. Create **more logical partitions than concurrent workers**, e.g. 32–64 partitions for 4–8 threads, so the work queue can balance load dynamically.
3. Build manifests sized by **record count or estimated work cost**, rather than uniform ID-space width.
4. For oversized tenants, allow sub-partitioning a tenant by a secondary key if business semantics permit.
5. Track `p50/p95/max partition duration` and per-partition throughput, not just completed partition count.

Too many partitions carry overhead too: more `StepExecution` rows, metadata/transaction writes, and context initialization time.

## 6. Spring Batch Configuration: Local Partitioning Example

The example below illustrates **modern builder-style Spring Batch** with JDBC and a `TaskExecutor`. Domain classes, the manifest store, and writers are **application-supplied components**; property names, exception types, and bean wiring may vary with your Spring Batch version.

### 6.1. Creating a Fixed Partition Manifest

A manifest persisted by `batchId` holds fixed partition names and key ranges:

~~~text
batchId=invoice-2026-11-26
partition-000: fromInclusive=0,       toExclusive=250000
partition-001: fromInclusive=250000,  toExclusive=500000
partition-002: fromInclusive=500000,  toExclusive=750000
partition-003: fromInclusive=750000,  toExclusive=1000000
~~~

The `Partitioner` reads the manifest and builds `ExecutionContext` entries:

~~~java
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

import java.util.LinkedHashMap;
import java.util.Map;

// PartitionRange and PartitionManifestStore are application abstractions.
public final class ManifestPartitioner implements Partitioner {
    private final PartitionManifestStore manifestStore;
    private final String batchId;

    public ManifestPartitioner(
            PartitionManifestStore manifestStore, String batchId) {
        this.manifestStore = manifestStore;
        this.batchId = batchId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        // Immutable manifest finalized before starting the JobInstance.
        for (PartitionRange r : manifestStore.loadRanges(batchId)) {
            ExecutionContext context = new ExecutionContext();
            context.putString("batchId", batchId);
            context.putLong("fromInclusive", r.fromInclusive());
            context.putLong("toExclusive", r.toExclusive());

            if (partitions.putIfAbsent(r.name(), context) != null) {
                throw new IllegalStateException("Duplicate partition name");
            }
        }
        return partitions;
    }
}
~~~

In this example, the partition count is **predetermined by the manifest**; `gridSize` is not used to recompute boundaries. That is deliberate so partition names and ranges remain stable on restart. If an application derives partitions dynamically from `gridSize`, it must persist or deterministically recreate the **exact same partition map for the same logical job**.

### 6.2. Configuring the Manager and Worker Steps

~~~java
@Bean
public ThreadPoolTaskExecutor localPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("batch-partition-");
    executor.initialize();
    return executor;
}

@Bean
public Step localWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<SourceRow> partitionReader,
        ItemProcessor<SourceRow, OutputRow> processor,
        ItemWriter<OutputRow> writer) {

    return new StepBuilder("localWorkerStep", jobRepository)
            .<SourceRow, OutputRow>chunk(500, transactionManager)
            .reader(partitionReader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean
public Step localPartitionManager(
        JobRepository jobRepository,
        Step localWorkerStep,
        Partitioner manifestPartitioner,
        ThreadPoolTaskExecutor localPartitionExecutor) {

    return new StepBuilder("localPartitionManager", jobRepository)
            .partitioner("localWorkerStep", manifestPartitioner)
            .step(localWorkerStep)
            .gridSize(16)
            .taskExecutor(localPartitionExecutor)
            .build();
}
~~~

Here `gridSize(16)` is a hint; if the actual manifest contains 32 partitions, `ManifestPartitioner`'s map returns 32 entries. The executor allows at most **4 concurrent worker tasks** in this example while the remaining partitions wait in the queue. Do not treat `gridSize` as thread count, and never set `maxPoolSize` equal to the record count.

`ThreadPoolTaskExecutor`, `StepBuilder`, `JobRepository`, `PlatformTransactionManager`, `ItemReader`, `ItemProcessor`, and `ItemWriter` require the corresponding Spring Framework/Spring Batch imports. The snippet focuses on manager/worker wiring; building `ManifestPartitioner` from `JobParameters`, domain classes, writers, and transaction setup must be completed in the application.

### 6.3. Reader Must Bind to Its Partition Context

Inside the worker step, the reader can use late binding:

~~~java
@Bean
@StepScope
public JdbcPagingItemReader<SourceRow> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromInclusive']}") Long fromInclusive,
        @Value("#{stepExecutionContext['toExclusive']}") Long toExclusive,
        @Value("#{stepExecutionContext['batchId']}") String batchId) {

    PostgresPagingQueryProvider query = new PostgresPagingQueryProvider();
    query.setSelectClause("SELECT id, amount");
    query.setFromClause("FROM invoice_snapshot");
    query.setWhereClause(
            "WHERE batch_id = :batchId " +
            "AND id >= :fromInclusive AND id < :toExclusive");
    query.setSortKeys(Map.of("id", Order.ASCENDING));

    return new JdbcPagingItemReaderBuilder<SourceRow>()
            .name("invoicePartitionReader")
            .dataSource(dataSource)
            .queryProvider(query)
            .parameterValues(Map.of(
                    "batchId", batchId,
                    "fromInclusive", fromInclusive,
                    "toExclusive", toExclusive))
            .rowMapper((rs, index) -> new SourceRow(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

This is a **JDBC/PostgreSQL configuration pattern**; import the query provider, `Order`, and builder classes matching your version. `@StepScope` ensures the bean receives the partition's `stepExecutionContext` when the worker step runs, creating isolated reader state per partition instead of reusing one cursor across threads. `SourceRow` is an application domain type. Ensure `id` is a unique sort key, ranges do not overlap, and snapshot data remains immutable across the job and any restarts.

A stateful checkpointing reader needs a stable name (here `invoicePartitionReader`) and must be tested across restarts. Changing the bean/reader name or `ExecutionContext` structure across releases can break compatibility with existing checkpoints.

## 7. `gridSize`, Executor, Chunk Size, and Pool: Four Different Knobs

| Setting | Controls | Common mistake |
|---|---|---|
| `gridSize` / manifest | Logical work slices or hint to `Partitioner` | Thinking it sets thread count or process count |
| `TaskExecutor` core/max/queue | Concurrent worker steps in one JVM | Submitting too many concurrent tasks and overloading CPU/RAM |
| `chunkSize` | Items per chunk transaction | Setting it too large, raising rollback/retry cost and heap usage |
| JDBC/API connection pool | Connections/I/O slots serving workers | Running more threads than DB/downstream capacity |

A rough initial estimation:

~~~text
activePartitions <= availableExecutorThreads
activePartitions <= practicalResourceCapacity

memoryHeadroom >
    activePartitions * (chunkSize * averageItemFootprint
                        + readerBuffers + writerBuffers)
    + JVM/GC/application overhead
~~~

This is a **preliminary operational inequality**, not a limit enforced by Spring Batch. Many writers hold internal buffers, batch statements, or dedicated sessions; a single partition may also acquire multiple connections within a complex transaction. Measuring live heap and connections is the only way to know true bounds.

### Concurrency Sizing Example

Suppose:

- The JVM runs on an **8-vCPU** node.
- The database pool is capped at **24 connections** for this application, of which other components need roughly **8 connections**.
- Each worker partition typically holds **1–2 connections** simultaneously depending on implementation.
- The goal is to process 16–32 logical partitions.

Available DB headroom for workers is `24 - 8 = 16` connections. If a worker can hold 2 connections at once, the preliminary DB ceiling is `16 / 2 = 8` workers. Yet 8 vCPUs does not automatically mean running 8 workers is optimal; start at **4 workers**, benchmark 2 → 4 → 8, and inspect CPU, GC, pool wait, DB locks, throughput, and latency.

Use a **partition count moderately larger than concurrency** when partition durations vary. For instance, 32 partitions with 4 threads let idle workers pick up the next partition instead of stalling behind the longest partition right away.

### 7.1. Choosing Chunk Size

Assuming each partition has its own reader/writer, `chunkSize=500` means a worker processes 500 items per configured chunk transaction. Increasing to 5,000 can reduce commit frequency and raise throughput **if** the writer, broker, or DB handles it well, but it also:

- Consumes more RAM for items and buffers.
- Extends transaction duration and lock contention risk.
- Increases rework cost when a chunk transaction rolls back.
- Lengthens graceful shutdown or checkpoint intervals.

Tune `chunkSize` and worker concurrency along one axis at a time in controlled runs; avoid changing both at once and losing attribution.

## 8. Estimating Gains and Scaling Limits

Local partitioning accelerates only the **parallelizable portion** of the work. Fixed costs—opening connections, generating the manifest, aggregating status, saturated I/O, or sequential steps—remain.

An Amdahl's law estimate:

~~~text
Speedup(N) <= 1 / (s + (1 - s) / N)

s = sequential fraction of time (0 <= s <= 1)
N = number of effectively parallel workers
~~~

If `s=0.15`, the theoretical speedup ceiling with 4 workers is:

~~~text
1 / (0.15 + 0.85 / 4) ≈ 2.76x
~~~

With 8 workers:

~~~text
1 / (0.15 + 0.85 / 8) ≈ 3.90x
~~~

This is an **illustrative bound**, excluding lock contention, network latency, GC, data skew, metadata commits, and external API rate limits. In reality, `speedup(N)` can be much lower or even regress as `N` increases.

### Hypothetical Benchmark Table

| Concurrent workers | Time on same 2M-record snapshot | Average throughput | Observation |
|---:|---:|---:|---|
| 1 | 80 min | ~417 records/s | Baseline |
| 2 | 44 min | ~758 records/s | Strong gain |
| 4 | 27 min | ~1,235 records/s | Beneficial |
| 8 | 25 min | ~1,333 records/s | Diminishing returns |
| 12 | 31 min | ~1,075 records/s | Likely DB/GC contention |

**All numbers above are hypothetical examples**, not a generic Spring Batch benchmark. If a real test curve looks like this, 4 workers may outperform 8–12 workers overall thanks to lower resource draw, steadier latency, and headroom for co-located workloads.

### Overhead Not to Overlook

With 64 partitions on 4 workers, metadata writes and `StepExecution` creations are much higher than with 4 partitions. If partitions are too tiny, setup/dispatch/commit overhead becomes significant. If too huge, one slow partition dictates total job finish time. Pick granularity from measured `partitionDuration` and `partitionSkewRatio`, not a blanket rule like `partitions = CPU × 10`.

## 9. Thread Safety and State Across Concurrent Partitions

**Creating multiple `StepExecution`s does not guarantee every bean is isolated.** A singleton bean holding mutable state can still be accessed concurrently by multiple workers.

| Component type | Risk | Recommendation |
|---|---|---|
| Stateful `ItemReader` | Shared cursor or index accessed concurrently | Partition-scoped `@StepScope` bean with bounds from context |
| Stateful `ItemProcessor` | Shared mutable map, cache, or counter | Pure functions or `@StepScope` state, no mutable globals |
| `ItemWriter` | Unsafe shared buffer, sequence, or connection | Concurrency-safe writer with clear transaction scope |
| `JobScope` bean | State can be shared across worker steps | Use only for configuration or thread-safe state |
| `static` cache/singleton | State leaks across partitions and jobs | Avoid unsynchronized mutable state |
| External API client | Rate limits, connection contention, non-idempotent calls | Shared pool/rate limiter, idempotency keys, bounded retries |
| Aggregation table | Same key updated by multiple partitions | Partition by business key or use proper locking/atomic updates |

### 9.1. Per-Partition Readers Do Not Prevent Every Race

Two partitions with separate readers that process the same customer ID due to an overlapping manifest can still write conflicting updates to the same table. That bug is a **partition boundary** issue, not just thread safety. Enforce unique constraints on business keys, manifest validation, and reconciliation.

If business logic must update a shared aggregate, design around a single owner key or compute partial results first and reduce/aggregate afterward. An in-JVM `ConcurrentHashMap` may reduce races, yet it still cannot guarantee consistency across job restarts or JVM crashes.

## 10. Restart, Retry, and Correctness Preservation

Local partitioning benefits from giving each partition its own `StepExecution` and `ExecutionContext`. When a job fails and restarts with the same `JobInstance`, the framework can inspect stored metadata to determine which partitions already finished and which should resume, **depending on step/restart configuration and actual state**.

Invariants to preserve:

1. **Stable partition names and source slices:** `partition-000` must map to the exact same frozen input set, including across restarts.
2. **Checkpoints aligned with commit boundaries:** reader state, writer transactions, and metadata share clear recovery semantics.
3. **Never allow two instances to process the same partition unintentionally:** an old JVM might still be alive when a new run starts.
4. **Idempotent writer:** if an item is re-read due to a crash or commit/reply mismatch, no duplicate side effects occur.
5. **Independent reconciliation:** verify source and target business key sets and values rather than trusting `BatchStatus.COMPLETED` alone.

### Common Failure Scenario

~~~mermaid
sequenceDiagram
    participant P as Manager / PartitionStep
    participant W as Worker partition-003
    participant D as Business DB
    participant R as JobRepository
    P->>W: Run partition-003
    W->>D: Write 500-item chunk
    D-->>W: Commit
    Note over W,R: JVM fails before corresponding checkpoint
    P->>R: Restart same JobInstance
    R-->>P: Saved checkpoint state
    P->>W: Rerun unconfirmed portion
    W->>D: Rewrite existing business key
    D-->>W: Idempotency/reconciliation blocks duplicates
~~~

If the business DB and `JobRepository` share a single consistent transaction, split-commit risk decreases; if writing to another datastore or calling an external API, transaction boundaries differ. Never claim exactly-once semantics solely from local partitioning.

### 10.1. Idempotent Writes at the Destination

For a unique result per date and invoice:

~~~sql
CREATE TABLE invoice_result (
    business_date DATE NOT NULL,
    invoice_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    calculation_version INT NOT NULL,
    PRIMARY KEY (business_date, invoice_id)
);

INSERT INTO invoice_result (
    business_date, invoice_id, amount, calculation_version
) VALUES (
    :business_date, :invoice_id, :amount, :calculation_version
)
ON CONFLICT (business_date, invoice_id) DO NOTHING;
~~~

The PostgreSQL pattern above prevents duplicate rows, but it is **insufficient** if a rerun for the same invoice ID computes a different `amount` or `calculation_version`. On conflict, the application should verify whether the existing result matches; if not, route it to a discrepancy report instead of silently ignoring it.

### 10.2. Changing Partition Count Across Restarts

A serious mistake is letting `gridSize` recompute data ranges after a job failure: the initial run creates 8 partitions, and the restart configures 16 partitions with **changed names and boundaries**. Existing `StepExecution`s in `JobRepository` may no longer align with the original slices.

The fix is to persist an immutable manifest per logical batch/job, keeping partition names, source snapshot ID, and boundaries fixed. Whenever repartitioning is required, treat it as a **verified data migration/replay procedure**, never an ad-hoc change mid-restart.

### 10.3. Warning Signs to Investigate Before Restarting

- An old worker JVM is still alive or another job/step is actively writing.
- The source snapshot no longer exists or has mutated.
- Stored `ExecutionContext` schema differs from what the new build expects.
- External side effects committed while checkpoints are out of sync.
- The manifest has missing partition names, gaps, overlaps, or altered keyset ordering.
- Destination rows exist whose counts are unconfirmed in `StepExecution`.

When boundaries are uncertain, apply **fencing and reconciliation** before replaying; never generate a fresh `run.id` to blindly rerun the whole batch.

## 11. Operating and Observing Local Partitioning

Metrics should be tagged by **job/step/release** and aggregatable by partition when diagnosing issues. Avoid high-cardinality business keys or IDs in metric labels.

| Metric or check | What it reflects | How to use it |
|---|---|---|
| Partition count by `COMPLETED/FAILED/STARTED` | Execution progress | Spot stuck or failed partitions |
| `readCount`, `writeCount`, `filterCount`, skip/retry | Per-`StepExecution` health | Isolate bad data slices |
| Partition duration / max / p95 | Skew and slowest bottleneck | Tune manifest granularity |
| Active/queued executor tasks | Concurrency and queue backlog | Detect full/overlong pools |
| CPU, heap, GC pauses | JVM limits | Prevent over-parallelization |
| JDBC active, idle, pending, lock waits | DB limits | Tune SQL, pool size, and concurrency |
| Rows/sec and chunk latency | Actual throughput | Compare parallelism levels |
| Duplicate/missing/extra keys | Business data correctness | Go/no-go independent of status |
| `JobRepository` update latency | Metadata overhead | Avoid tiny partitions / excessive commits |

### Useful Operational Alerts

- One partition takes far longer than peer partitions → **skew**.
- Executor active threads stay maxed while CPU is low and JDBC pool pending is high → **I/O or DB contention**.
- CPU near saturation, constant GC, and throughput drops when adding workers → **saturated JVM**.
- One partition fails repeatedly on the same business key → **bad data or bad range**; do not retry infinitely.
- `BatchStatus.COMPLETED` yet output key set disagrees with manifest → **business correctness failure** still needing action.

## 12. Controlled Rollout Runbook

### Step 1 — Measure the Sequential Baseline

On a representative snapshot, record:

1. Total items, filtered/skipped items, output count, and business checksums/control totals.
2. Job duration, per-minute throughput, and reader/processor/writer/chunk latency.
3. CPU, heap, GC, I/O, JDBC active/wait counts, lock contention, and API limits.
4. Behavior when injecting retries and restarts in sequential mode.

If the reader query consumes 80% of runtime due to a full table scan, adding workers will likely make the DB worse. Optimize filters, indexes, partition pruning, and query plans first.

### Step 2 — Lock Down the Partition Manifest

Choose a stable business key, snapshot/cutoff, and slicing strategy. Generate the manifest and validate total record count, zero overlaps/gaps, non-empty slices, and estimated skew. Retain the manifest long enough to support restarts.

### Step 3 — Isolate State and Bound Resources

Configure the worker step with `@StepScope` for stateful readers/writers and audit shared services and transactions. Pick `chunkSize` from the baseline. Configure `ThreadPoolTaskExecutor` with explicit thread/queue bounds and leave headroom for the DB connection pool and downstream systems.

### Step 4 — Step-Up Benchmarks

Run the **same snapshot** and identical business logic across 1 → 2 → 4 → 8 workers (as hardware allows). Do not change chunk size, SQL, and worker count simultaneously. Record speedup, resource usage, partition skew, and data reconciliation after every run.

### Step 5 — Failure and Restart Verification

In a test environment, deliberately:

- Fail one partition with invalid data.
- Kill the JVM while a partition is mid-chunk write.
- Let a writer commit and inject a failure before checkpoint according to your transaction design.
- Restart the same `JobInstance` and confirm `COMPLETED` partitions are not reprocessed outside policy.
- Verify output has zero duplicates and exact record/value totals.
- Create one partition with significantly more records than others to inspect tail latency.

### Step 6 — Roll Out with a Fallback Plan

Roll out incrementally to an independent job group or data slice, tagging release, `batchId`, manifest version, and metrics. Keep a sequential or lower-concurrency configuration ready to shed load if needed; **never lose checkpoints or manifests** during a configuration rollback. Increase concurrency only after passing both correctness and throughput thresholds.

## 13. Practical Scenario: Processing 6 Million Transactions

A settlement batch reads **6 million transactions** from a fixed snapshot table; each transaction independently produces one keyed output record. Processing SLA is **90 minutes**.

**Baseline:** a single worker completes in 150 minutes. JVM CPU hovers around 25% and the DB still has headroom, though a source query lags on certain ID ranges. The team tunes indexes/range queries and then pilots local partitioning.

**Design:** generate 24 manifest partitions of ~250,000 transactions each over the snapshot. Configure an executor with 4 threads, `chunkSize=500`, `@StepScope` reader, and idempotent writer. In tests on real data, ranges vary in cost, so the team tracks per-partition duration.

| Run | Hypothetical duration | Outcome |
|---|---:|---|
| Single-thread baseline | 150 min | Misses SLA |
| Local, 2 workers | 89 min | Barely meets threshold, little headroom |
| Local, 4 workers | 55 min | Meets SLA with headroom |
| Local, 8 workers | 53 min | Minimal extra gain, DB pool wait rises |

All figures are **illustrative scenarios**. Choosing **4 workers** balances speed, safety margin, and database capacity; avoid picking 8 workers just to shave off 2 minutes.

### Handling a Failed Partition

Suppose `partition-017` fails due to a malformed input record. The remaining partitions commit cleanly. After triaging and fixing the source per policy, operations restarts the same logical job; the manifest and partition names remain unchanged. Already-completed partitions do not need reprocessing if the framework and restart configuration confirm their state. Reconcile the source snapshot against the business sink for missing, extra, or mismatched values before publishing results.

### When to Move to Remote?

Six months later, volume grows 5x; the current node approaches CPU/heap exhaustion while the DB and downstream services still have headroom. Benchmarks confirm adding threads inside one JVM yields no further gain. At that point, there is clear justification to evaluate **remote partitioning** across multiple worker JVMs—reusing the existing manifest and idempotency contract while adding distributed transport, ownership, retries, and observability. If downstream is already saturated, going remote will not fix the root bottleneck.

## 14. Alternatives When Local Partitioning Does Not Fit

| Observed signal | Alternative worth trying | Why |
|---|---|---|
| Small job where partition overhead dominates | Sequential step | Minimal management overhead, simple ops |
| Input is hard to partition, yet chunks are safe in parallel | Multi-threaded step | Avoids designing a multi-partition manifest |
| Multiple independent workflow branches | Parallel steps | Parallelism by business flow rather than splitting one step |
| CPU-bound workers exhausting one node's CPU/heap | Remote partitioning | Horizontal scale across multiple JVMs/nodes |
| Centralized reader with heavy remote processing/writing | Remote chunking | Offloads chunk work to remote workers |
| DB I/O, locks, or SQL are the bottleneck | Indexes, query tuning, valid caching, batching | Adding workers can overload the DB |
| Task requires strict global ordering | Sequential or redesign by owner key | Independent partitions cannot preserve total order |
| External API enforces strict QPS caps | Global rate limiter, workload scheduling | More partitions can trigger more 429 errors |
| Hard to guarantee immutable input and exact restarts | Snapshot/manifest first, then scale | Correctness comes before speed |

## 15. Common Anti-Patterns

**1. Assuming `gridSize=100` spawns 100 threads.** Wrong: the partitioner may produce fewer or more partitions than the hint; the executor controls concurrency.

**2. Splitting ranges by min/max without checking record density.** One dense range holding most records forces the entire job to wait for that single slow partition.

**3. Sharing a singleton reader with a mutable cursor across partitions.** Causes race conditions and broken checkpoints; use a step-scoped reader with explicit bounds.

**4. Changing partition names/ranges on restart to "rebalance."** Existing `StepExecution`/`ExecutionContext` records may no longer match the input; any repartitioning requires a verified migration plan.

**5. Adding workers because CPU is low while JDBC pool wait is high.** That usually signals DB contention; adding threads only increases contention.

**6. Making chunk size huge just to cut commits.** Increases heap usage, transaction duration, and rollback rework cost.

**7. Summing manager and worker counters as business record counts.** Metadata can reflect multiple executions and retries; reconcile by business key at the sink.

**8. Assuming one writer per partition guarantees safety.** Overlapping inputs or non-idempotent external side effects can still write the same record twice.

**9. Monitoring only `status = COMPLETED`.** Always verify input/output counts, key sets, and business invariants, especially after restarts.

**10. Opening too many partitions without bounding queues and pools.** Inflates metadata, memory footprint, backpressure issues, and shutdown time.

## 16. Decision Checklist

Before choosing local partitioning:

- [ ] Measured sequential job bottlenecks on a representative snapshot and workload.
- [ ] Business items split cleanly; coverage and no-overlap invariants are defined.
- [ ] Stable business key, snapshot/cutoff, or recoverable manifest is in place.
- [ ] Clear need for per-partition `StepExecution` and checkpoints.
- [ ] Single JVM has adequate CPU/heap/I/O, and DB plus downstream APIs have headroom.
- [ ] Logical partition count is decoupled from concurrent worker limit.
- [ ] Stateful readers/writers are `@StepScope`; remaining singletons are audited for thread safety.
- [ ] Pool sizes, chunk size, executor queue, and external QPS caps are explicitly bounded.
- [ ] Writer is idempotent or backed by equivalent replay/compensation handling.
- [ ] Tested restart on the same `JobInstance`, stable partition names/bounds, and failure recovery.
- [ ] Reconciled source and output by key, count, and value under concurrency.
- [ ] Benchmarks prove higher throughput with resource usage inside safe thresholds.
- [ ] Telemetry separates CPU saturation, DB contention, GC, and partition skew.
- [ ] Rollback plan exists to lower concurrency or switch strategies if one node hits limits.

## 17. Self-Check Questions

**Question 1.** `gridSize=24` and the executor has 4 threads. How many partitions run concurrently?

*Hint:* It depends on the actual partition count and executor cap; if 24 partitions are generated and the pool has 4 worker threads, typically up to 4 partition workers run simultaneously. `gridSize` does not force 24 threads.

**Question 2.** Why is `@StepScope` especially useful for readers in local partitioning?

*Hint:* Each `StepExecution` gets its own context and isolated reader state, avoiding shared cursors, checkpoint corruption, or colliding range parameters.

**Question 3.** Why is splitting an ID range into equal numerical widths often suboptimal?

*Hint:* The ID space may have uneven density, and per-record processing cost can vary. Total runtime depends on the slowest partition.

**Question 4.** Scaling from 4 to 8 workers left throughput flat while JDBC pool pending increased. Should you keep scaling up?

*Hint:* Not without evidence. Inspect the database, SQL/locks, connection pool, and I/O limits; more concurrency can degrade performance further.

**Question 5.** A partition commits 500 invoices, then the JVM crashes before its checkpoint saves. What is required on restart?

*Hint:* A writer idempotent by business key, clear transaction boundaries, and output reconciliation; never assume checkpoints reflect every external side effect.

**Question 6.** When does remote partitioning fit better than local partitioning?

*Hint:* When data already partitions cleanly and a single JVM/node hits real resource limits while downstream still has capacity—and the team accepts the added complexity of distribution, messaging, and operations.

## Conclusion

Local partitioning is a strong choice when **one job type splits into independent data subsets**, **one JVM still has enough resources for concurrent execution**, and the system needs **per-partition state and checkpoints** for retry and restart control. Performance comes from sound partitioning, proper `@StepScope` isolation, bounded concurrency, efficient queries, and safe writers—never from cranking up `gridSize` blindly. Lock down your snapshot and manifest, measure a baseline, benchmark stepped worker counts, and reconcile by business key. If the bottleneck is the database or sequential dependencies, resolve that first; once a single node hits its ceiling while downstream has headroom, you have a clear engineering reason to evaluate remote partitioning.
