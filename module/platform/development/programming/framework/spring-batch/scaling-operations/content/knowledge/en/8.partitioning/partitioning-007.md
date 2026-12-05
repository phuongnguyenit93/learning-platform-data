# gridSize and Partition Count in Spring Batch

> **Chapter:** Partitioning
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and suitable distributed processing models. This lesson clarifies the relationship among `gridSize`, actual partition count, concurrent worker count, and processing resources, helping you choose safe load-splitting strategies, measure bottlenecks, and ensure retry/restart.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `gridSize` is a **work-splitting hint**, not a guarantee that Spring Batch will create that exact number of partitions or threads.
2. Distinguish **logical partition count**, **actual concurrency**, **worker JVM count**, **chunk size**, and **per-partition data size**.
3. Implement a `Partitioner` that respects `gridSize`, splits non-overlapping ID ranges, and handles cases where the hint exceeds the number of data units.
4. Configure `gridSize` and `TaskExecutor` for local partitioning, and understand the corresponding constraints in remote partitioning.
5. Choose splitting granularity based on benchmarks, data distribution, database capacity, and restart requirements, avoiding arbitrary plan changes across runs.

## 1. What Does gridSize Actually Mean?

In Spring Batch, partitioning splits a **manager step** into multiple independent **worker StepExecution**s. Each worker reads, processes, and writes one slice of data according to its own `ExecutionContext`.

`gridSize` is an integer that the partitioning infrastructure passes to `StepExecutionSplitter` and `Partitioner` to **suggest how many work units to create**. The core contract of a partitioner is:

~~~java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
~~~

Because the result is a `Map`, **the number of logical partitions created equals the actual number of entries in the map**, not the `gridSize` value. A partitioner is free to return more or fewer entries than suggested; for example, splitting a fixed list of 12 files can still return 12 partitions even when `gridSize = 4`.

In a common local configuration:

~~~java
new StepBuilder("ordersManagerStep", jobRepository)
    .partitioner("ordersWorkerStep", ordersPartitioner)
    .step(ordersWorkerStep)
    .gridSize(8)
    .taskExecutor(partitionExecutor)
    .build();
~~~

Here, `gridSize(8)` sets the guidance value inside the builder-configured partitioning mechanism. It does **not** spawn eight threads on its own and does **not** force `ordersPartitioner` to return exactly eight entries. Actual concurrency also depends on `partitionExecutor` and the worker step.

### Four Easily Confused Numbers

| Quantity | Example | Who Decides? | Meaning |
| --- | ---: | --- | --- |
| `gridSize` | 8 | Manager/handler config | Splitting hint passed when asking splitter/partitioner to create work units |
| Actual partition count | 12 | `Partitioner` returning a 12-entry `Map` | Total logical work units identified by partition key |
| Concurrent workers | 4 | Executor or remote worker capacity | Number of work units that can run simultaneously at any moment |
| `chunkSize` | 500 | Worker chunk step config | Number of items normally grouped into one processing/transaction chunk cycle |

If there are **12 partitions** and the executor runs at most **4 workers** concurrently, the system processes work across multiple waves. You can picture 3 waves × 4 workers *if* partitions have similar durations; in reality, workers finish at different times and dispatch happens as slots open up.

~~~mermaid
flowchart TB
    M["Manager step<br/>gridSize = 8"]
    M --> P["Partitioner<br/>returns 12 partitions"]
    P --> S["StepExecutionSplitter<br/>creates/selects worker StepExecutions"]
    S --> H["PartitionHandler"]
    H --> E["TaskExecutor<br/>4 concurrent slots"]
    E --> W1["Worker slot 1"]
    E --> W2["Worker slot 2"]
    E --> W3["Worker slot 3"]
    E --> W4["Worker slot 4"]
    P -. "12 work slices queued by capacity" .-> E
~~~

The diagram conveys the coordination idea. The number of partitions **selected to run** by the splitter on a restart can be smaller than the total partition count due to the history of already-completed partitions.

## 2. Why Does gridSize Not Equal Thread Count?

A worker partition normally represents a **worker `StepExecution`**, not a dedicated thread pinned for the job's lifetime. `PartitionHandler` orchestrates worker execution:

- With **local partitioning**, `TaskExecutorPartitionHandler` uses a `TaskExecutor`. If the pool has four worker threads, only around four workers run simultaneously, even if the partitioner created 20 work slices.
- With **remote partitioning**, the manager sends requests to external workers. Concurrent execution depends on process/container counts, consumer/worker slots, broker limits, and worker-side resources.
- With **parallel steps**, independent steps can also run concurrently, but that is a different orchestration mechanism. Partitioning's `gridSize` is not the count of parallel steps.
- If a worker itself uses a **multi-threaded chunk step**, the item-processing threads form a separate concurrency tier; thread safety and total connections must be controlled.

### Example of Two Concurrency Tiers

Suppose there are 8 partitions, at most 4 concurrent workers, and each worker is configured as a multi-threaded step with up to 3 threads. Then the number of concurrently executing chunks **can approach 12** instead of 4, depending on configuration and runtime state.

This can exceed database pool capacity or cause a stateful reader to be shared across threads inside **the same worker StepExecution**. `@StepScope` creates a bean per **step execution**, not a fresh reader per chunk thread. For most workloads, start with a single partitioning tier with clean data boundaries, and only consider intra-worker concurrency if measurements prove it is needed.

## 3. How Many Partitions Can a Partitioner Produce?

`gridSize` is an input; computing the partition count is the implementation's decision.

| Partitioner Strategy | `gridSize = 4` | Actual Partitions | Why |
| --- | ---: | ---: | --- |
| Split ID set into at most `gridSize` ranges | 4 | 4 if range is wide enough | Respects the hint |
| Split a list of 12 files, one file per partition | 4 | 12 | Natural unit is the file |
| Split across three independent tenants | 4 | 3 | Only three valid work units exist |
| Split across 100 preconfigured shards | 4 | 100 | `gridSize` is ignored by this splitting strategy |
| Split 2 IDs into up to four non-empty ranges | 4 | 2 | Avoids empty partitions |

No single strategy fits every data source. When input is a large file split by byte range with variable line lengths, byte-range partitioning must also handle record boundaries accurately. When input is a database, ID ranges are simple yet **do not guarantee balanced row counts per partition**, especially with sparse IDs or skewed distributions.

**Rule:** The plan must ensure (1) unique partition names, (2) non-overlapping input sets, (3) full coverage of target data, and (4) stability on restart of the same `JobInstance`. Returning exactly `gridSize` entries is not enough to satisfy these four criteria.

## 4. Computing Ranges from gridSize: A Complete Example

Suppose the `orders` table has valid ID keys in the half-open interval `[1, 101)`, i.e., at most 100 IDs. We want to split it into nearly equal ranges guided by `gridSize`. Half-open interval conventions prevent duplicate reads at boundaries:

~~~sql
SELECT id, order_code
FROM orders
WHERE id >= :minIdInclusive
  AND id < :maxIdExclusive
ORDER BY id;
~~~

With `gridSize = 3`:

| Partition key | min inclusive | max exclusive | ID Set |
| --- | ---: | ---: | --- |
| `range-0000` | 1 | 35 | 1–34 |
| `range-0001` | 35 | 69 | 35–68 |
| `range-0002` | 69 | 101 | 69–100 |

The three ranges have sizes 34, 34, and 32 respectively; they are disjoint and cover the full key space. Still, if the table actually holds only 60 rows because some IDs were deleted, **you cannot deduce equal per-worker workload solely from range widths**.

### 4.1. Implementing the Partitioner

The sample below is written in Spring Batch 5.x style. `gridSize` can vary from 1 upward; partition count is capped so empty ranges are not created when there are fewer IDs than the hint.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {

    private final long minInclusive;
    private final long maxExclusive;

    public IdRangePartitioner(long minInclusive, long maxExclusive) {
        if (minInclusive >= maxExclusive) {
            throw new IllegalArgumentException("ID range must not be empty");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }

        // Example intended only for long ranges small enough for safe subtraction/addition.
        long total = maxExclusive - minInclusive;
        int count = (int) Math.min((long) gridSize, total);
        long width = total / count + (total % count == 0 ? 0 : 1);

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (int i = 0; i < count; i++) {
            long from = minInclusive + i * width;
            if (from >= maxExclusive) {
                break;
            }
            long to = Math.min(maxExclusive, from + width);

            String key = String.format(Locale.ROOT, "range-%04d", i);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", from);
            context.putLong("maxIdExclusive", to);

            if (partitions.putIfAbsent(key, context) != null) {
                throw new IllegalStateException("Duplicate partition key: " + key);
            }
        }
        return partitions;
    }
}
~~~

For example, `new IdRangePartitioner(1L, 101L).partition(3)` generates the exact three entries in the table. `partition(200)` generates at most 100 partitions, each covering one ID in the key space; creating 100 workers for such a small workload can **cost more in overhead than it saves in speed**.

**Limits of the example:** The formula assumes the `long` span is small enough that `max - min` and `min + i * width` do not overflow. For very large IDs or larger datasets, use overflow-safe arithmetic and derive bounds from a stable source plan. In particular, `maxExclusive` is not automatically `MAX(id) + 1` if `MAX(id)` sits near the numeric type's upper bound.

### 4.2. Wiring to the Manager Step and Capping Concurrency

~~~java
@Bean
Partitioner ordersPartitioner() {
    // In real systems, lock these bounds to the JobInstance snapshot.
    return new IdRangePartitioner(1L, 100_001L);
}

@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-part-");
    executor.initialize();
    return executor;
}

@Bean
Step ordersManagerStep(
        JobRepository jobRepository,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitioner") Partitioner partitioner,
        ThreadPoolTaskExecutor partitionExecutor) {

    return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

With this configuration, the partitioner creates **8 logical partitions** (since the range has enough keys), while the executor is capped at **4 concurrent workers**. `ordersWorkerStep` is a separately defined chunk step bean with a transaction manager, `@StepScope` reader, processor, and writer. Corresponding Spring Batch imports include `Step`, `StepBuilder`, `JobRepository`, `Partitioner`, `ThreadPoolTaskExecutor`, and `Qualifier`.

**Important note:** The illustrative partitioner bean uses static bounds; when reading from a mutating database, establish a snapshot/watermark and persist the **splitting plan** for the same `JobInstance`. If after some partitions finish you change `gridSize` from 8 to 16 and still restart the same job, `range-0004` may point to a different range, leading to mismatched checkpoints or skipped data.

### 4.3. Each Partition's Reader Must Read Only Its Assigned Range

Even if the manager creates eight partitions cleanly, if all eight workers' readers run `SELECT * FROM orders`, the system will **read and write duplicates** despite a proper `gridSize`.

Each worker `StepExecution` must pull boundaries from the `ExecutionContext` provided by the partitioner:

~~~java
@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(Map.of("minId", minId, "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"), rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

`OrderRow` is a business record/POJO. The reader/builder/`Order` types come from Spring Batch JDBC; `StepScope`, `Value`, `DataSource`, and `Map` come from Spring Framework/Java respectively. This snippet focuses on source selection for the worker, not a complete job configuration.

In worker partitioning, `@StepScope` instantiates the reader per **worker StepExecution**. Partitions have separate `ExecutionContext`s and checkpoints; this differs from attaching a `TaskExecutor` directly to a single step where multiple threads share one reader. Paging readers also require a unique, deterministic sort key to guarantee correctness during pagination and restarts.

## 5. Does a Larger gridSize Always Run Faster?

No. Increasing partition count can improve load balancing and worker utilization, but also increases planning overhead, `StepExecution` creation, opening readers/transactions, database queries, and monitoring overhead.

A simple estimation model:

~~~text
Total runtime
  ≈ partition preparation overhead
    + processing time of the slowest worker wave
    + commit/retry/coordination overhead

Actual concurrent workers
  ≤ min(executor/worker slots, unfinished partitions, available resources)
~~~

This is a directional model, not an exact predictive formula: real workers can start and finish unevenly, and the database can experience lock waits or I/O saturation.

### Three Common Scenarios

**1. Grid size is too small.** Two partitions on an 8-core machine, when each partition is CPU-heavy and independent, can leave many cores idle. Raising from 2 to 8 partitions with matching concurrency can improve throughput if data is balanced.

**2. Large grid size with a small executor.** Creating 100 partitions for a 4-thread executor still runs only four workers simultaneously. Load balancing may improve (as soon as a partition finishes, the slot picks up the next one), yet metadata, reader-opening, and checkpoint costs increase. It is not automatically faster than four partitions.

**3. Database is already saturated.** Scaling from 8 to 32 partitions and increasing workers creates more concurrent queries contending for connection pools and locks. Throughput may drop while rollbacks or timeouts climb. That signals a need to optimize SQL, indexes, writers, transactions, or cap concurrency before increasing `gridSize`.

| Situation | Measurable Signal | How to Tune |
| --- | --- | --- |
| CPU has headroom, workers are CPU-bound | Throughput scales nearly linearly as initial workers are added | Increase partition count/concurrency carefully |
| One partition lags far behind the rest | Final worker runs very long; skewed data distribution | Split into smaller ranges or partition by row count/better key |
| DB pool near exhaustion | Connection wait and query times climb | Reduce concurrency or tune/size pool within DB capacity |
| Many small transactions | High commit/metadata overhead | Balance partition count and chunk size; measure commit time |
| Each worker triggers a full table scan | Heavy I/O spike, indexes unused | Check range predicates, query plans, and indexes |
| Broker/remote workers have deep queues | Rising message lag, workers falling behind | Tune worker slots and rate limits to capacity |

**Resource note:** With 8 concurrent workers, each worker typically needs connections for reading/writing depending on application configuration; total connection usage can exceed 8 if readers and writers open separate connections. Never copy `gridSize` directly as your database pool size; measure peak connections, concurrent queries, transactions, and timeouts.

## 6. Load Balancing: Many Small Partitions vs. Fewer Large Partitions?

Not every partition takes the same time. For example, two equal-width ID intervals may hold 10,000 rows in one and 2 million rows in the other. If each worker processes only one large interval, one worker becomes a **long tail** that delays job completion.

~~~mermaid
flowchart LR
    A["Split into 4 large ranges"] --> B["One row-heavy range<br/>keeps worker busy long"]
    C["Split into 16 small ranges"] --> D["Worker picks next slice<br/>as soon as a slot frees"]
    D --> E["Load balancing can improve"]
    B --> F["High tail latency"]
~~~

When the source splits into many **independent, non-overlapping** slices, creating **more partitions than worker slots** lets idle slots pick up remaining slices. However, overly tiny partitions inflate overhead and metadata entries; find the sweet spot via benchmarking.

Common splitting strategies:

- **ID range:** Easy to checkpoint and leverage ID indexes, but unbalanced when IDs are sparse or skewed.
- **File/manifest:** One file or file group per partition; use stable manifest keys. Balance giant and tiny files through smart grouping.
- **Tenant/shard:** Natural boundaries, though huge tenants can become hotspots; consider sub-partitioning large tenants.
- **Sampled key list:** Build buckets with roughly equal row counts and persist a fixed plan for the job. Higher prep cost, yet usually more balanced than raw ID ranges.

Do not change the partitioning after part of a job has run just to mitigate a hotspot on **the same restart plan**; doing so can break the partition-name → data-range mapping and checkpoints. To re-split, start a new run plan with explicit duplicate-prevention rules.

## 7. Retry, Restart, and gridSize Stability

The splitter and repository rely on partition names/`StepExecution`s and persisted state to pick which workers run on restart. If the first run assigns:

| Key | When `gridSize=4` |
| --- | --- |
| `range-0000` | `[1, 25001)` |
| `range-0001` | `[25001, 50001)` |
| `range-0002` | `[50001, 75001)` |
| `range-0003` | `[75001, 100001)` |

After `range-0000` and `range-0001` complete, the job fails on `range-0002`. If you restart the same `JobInstance` with `gridSize=2`, names `range-0000`/`range-0001` might get reassigned to `[1, 50001)`/`[50001, 100001)`. History and checkpoints now no longer represent the right work: the system may skip unread records or reprocess already-completed ones.

**How to avoid this:** Lock the partition count and all boundaries per **JobInstance** or a persisted **partition plan ID**; on restart, reuse the exact original plan. You can include a plan identifier in identifying `JobParameters`, or keep a manifest file, watermark, snapshot, or dedicated metadata table to reconstruct exact keys/contexts.

### Distinguishing Three Types of "Reruns"

| Scenario | Can `gridSize` Change Freely? | Approach |
| --- | --- | --- |
| Retrying a chunk inside a worker | Not directly related | Keep partition/context; apply worker retry and rollback rules |
| Restarting the same `JobInstance` after failure | **Do not** alter the existing partition plan | Preserve key→range/file, checkpoints, and read predicates |
| Running a new `JobInstance` with a new plan | May choose a different split level | Ensure input and writer are idempotent if reprocessing old data |

In remote partitioning, the broker may redeliver a request when a worker partially wrote data but its reply was lost. Changing `gridSize` does not fix redeliveries; you need consistent metadata, overlap prevention across workers, and idempotent writers at the target.

## 8. Choosing gridSize from Real Measurements

Measure a **sequential baseline** and comparable split/concurrency levels rather than picking `gridSize` from CPU core counts alone.

### Testing Procedure

1. **Fix the input set:** Use the exact same snapshot or business-key manifest, same row counts, and same filter/skip rules.
2. **Measure sequential run:** Job duration, items/sec, CPU, heap/GC, query and write latency, connection pool usage.
3. **Vary active worker count:** E.g., 1 → 2 → 4 → 8 slots, always within source/target limits.
4. **Test more partitions than workers:** E.g., with 4 slots, compare 4, 8, and 16 partitions. Observe tail latency and metadata/chunk overhead.
5. **Reconcile outputs:** Check unique business IDs, inserted/updated/no-op row counts, skipped records, and checksums/totals where applicable.
6. **Test recovery:** Fail a partition deliberately, restart with the exact same plan, and confirm zero missed records or duplicated side effects.
7. **Lock per-environment config:** Persist the plan per JobInstance, set alert thresholds, and re-measure when data volume or infrastructure changes.

### Example Benchmark Results Table (Illustrative Numbers)

| gridSize | Actual Partitions | Worker Slots | Duration | Throughput | Notes |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 1 | 80 min | 1,000 items/s | Baseline |
| 4 | 4 | 4 | 27 min | 2,963 items/s | More CPU utilization |
| 8 | 8 | 4 | 24 min | 3,333 items/s | Better load balance |
| 32 | 32 | 4 | 25 min | 3,200 items/s | Higher overhead |
| 32 | 32 | 8 | 29 min | 2,759 items/s | DB starts bottlenecking |

These are **hypothetical figures** for ~4.8 million items, not an official Spring Batch benchmark. They illustrate how `gridSize = 8` with 4 workers can outperform 32 in a given system. Real choices must rely on measurements from your own infrastructure and dataset.

### What Metrics Should You Record?

| Layer | Recommended Metrics | Purpose |
| --- | --- | --- |
| Manager | Created/selected partitions, planning duration, overall status | Spot splitting overhead or dispatch failures |
| Worker | Partition key, `StepExecutionId`, duration, `readCount`, `writeCount`, skip/rollback counts | Detect slow, failing, or imbalanced workers |
| Executor | Active threads, queue depth, task latency | Identify local concurrency limits |
| Remote | Worker slots, broker lag/acks, timeouts, retries | Identify transport/delivery bottlenecks |
| Data | Rows inserted/updated/no-op, unique business keys | Verify accurate write effects |
| Infrastructure | CPU, heap, GC, DB pool, lock waits, I/O/network | Right-size scaling to actual resources |

`readCount` and `writeCount` belong to `StepExecution`, not unique target records. Across restarts, one logical partition may span multiple executions; dashboards must distinguish attempted item volume from final business outcomes.

## 9. Common Configuration Misconceptions

**"Setting gridSize(16) means running 16 threads."** False: concurrent workers are bounded by `TaskExecutor`, worker slots, and infrastructure capacity. A partitioner may also return fewer than 16 partitions.

**"With 20 files, setting gridSize(4) automatically groups them into four batches of five."** Not automatically. If the partitioner emits one partition per file, the result is still 20 partitions. To group files, write grouping logic and define stable boundaries/identities.

**"Increasing gridSize always shortens job duration."** False when overhead rises or the database is saturated. Measure per-partition duration skew and real resource consumption.

**"Changing gridSize on restart doesn't affect data."** Dangerous if old keys point to new ranges. Keep the plan tied to the JobInstance or deliberately start a new run.

**"Distinct keys guarantee zero duplicate items."** False: two partitions can have unique keys yet run identical SQL that ignores context filters. Reconcile input sets and enforce writer idempotency.

**"gridSize equals chunk size."** The two belong to different layers: one guides the number of work slices; the other sets the worker's chunk batch size in the read/process/write loop.

## 10. Self-Check Exercises

**Exercise 1.** The manager sets `gridSize=10`. The partitioner reads a 6-file manifest and returns 6 entries; `ThreadPoolTaskExecutor` has 3 threads. How many logical partitions exist, at most how many workers run concurrently, and what does `gridSize=10` mean?

**Exercise 2.** The manager creates 8 partitions, the pool has 4 workers, and chunk size is 200. An operator increases `gridSize` from 8 to 16 while keeping the pool at 4. Give two situations where increasing partitions can help, two where it will not speed things up, and how to verify.

**Exercise 3.** The initial job uses four ranges. Two ranges are `COMPLETED` before the job fails. On restart, you notice an engineer changed `gridSize=2` thinking "fewer workers will reduce DB pressure." How should configuration be changed to lower concurrency **without changing the partition key → range mapping**?

**Answer guidance:**

- Exercise 1: There are **6 logical partitions** and at most roughly **3 concurrent workers** when the executor supplies enough threads; `gridSize=10` is only a hint sent to the splitter/partitioner.
- Exercise 2: More small partitions can improve load balancing and fill idle worker gaps; they will not help if the DB is already bottlenecked or partition open/commit overhead rises. Measure throughput, tail latency, DB waits, and reconcile business keys.
- Exercise 3: Keep the 4-range plan and locked keys for the JobInstance unchanged; adjust **executor/worker-slot concurrency** to match resource capacity, while checking handler, queue, and old worker states before restarting. Never arbitrarily use a new `gridSize` to re-split the same logical work.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `gridSize`, multi-threaded steps, and scaling modes.
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract.
- [Spring Batch API — StepExecutionSplitter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/StepExecutionSplitter.html): worker execution selection step.
- [Spring Batch API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): handler running workers via an executor.
- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): binding `stepExecutionContext` for per-partition readers.

> **Takeaway:** `gridSize` is a **work-splitting hint**; `Partitioner` determines **how many partitions exist**, while `PartitionHandler` plus the executor or remote workers determine **how many slices run concurrently**. Keep partition plans stable across restarts, guarantee non-overlapping data, and choose settings from benchmarks and actual system capacity.
