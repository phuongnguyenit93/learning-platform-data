# Grid Size vs. Pool Size in TaskExecutorPartitionHandler

In Spring Batch, increasing `gridSize` from 4 to 32 **does not mean** the job gets 32 parallel threads. `gridSize` specifies how many partitions the manager requests to split the work into, whereas the `TaskExecutor` **pool size** bounds how much work can execute concurrently. The two settings are related, yet serve different purposes: dividing the workload versus provisioning execution capacity.

This lesson belongs to the **TaskExecutorPartitionHandler** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is to understand both parameters properly in order to scale Spring Batch for large datasets, identify CPU/DB/I/O bottlenecks, design thread-safe steps, budget resources, operate retry/restart flows, and choose concurrency levels based on real measurements.

## 1. The Big Picture: Who Splits the Work, Who Runs It?

With **local partitioning**, a manager step divides the workload into multiple slices. Each slice has its own `StepExecution` and typically its own `ExecutionContext`, containing for example `minId`/`maxId`. `TaskExecutorPartitionHandler` sends the partitions to a `TaskExecutor` to run the worker step **within the same JVM**.

| Component | Responsible For | What to Remember |
| --- | --- | --- |
| `Partitioner` | Creating partitions along with their `ExecutionContext` | Receives `gridSize` as a hint; the actual partition count depends on the partitioner code. |
| `StepExecutionSplitter` | Turning partitions into `StepExecution` instances and participating in state/restart handling | Each partition is tracked independently in metadata. |
| `TaskExecutorPartitionHandler` | Coordinating partition execution via `TaskExecutor` and waiting for results | Uses the manager application's threads/process; does not spawn remote workers. |
| `gridSize` | The requested granularity of work splitting | Not a thread limit. |
| `ThreadPoolTaskExecutor` | Managing worker threads and the task queue | Actual concurrency depends on `corePoolSize`, `maxPoolSize`, `queueCapacity`, and overall load. |
| `JobRepository` | Persisting job/partition metadata | More partitions create more metadata and update transactions. |
| Database, API, disk, and broker (if any) | Providing read/write capacity | Often becomes the bottleneck before CPU/threads hit their limits. |

Component relationships:

```mermaid
flowchart TD
    M["Manager / PartitionStep"] --> S["Partitioner + StepExecutionSplitter"]
    S --> P["P partition StepExecutions"]
    P --> H["TaskExecutorPartitionHandler"]
    H --> Q["ThreadPoolTaskExecutor"]
    Q --> W1["Worker thread 1"]
    Q --> W2["Worker thread 2"]
    Q --> W3["Worker thread ..."]
    Q --> WAIT["Queue of pending partitions"]
    W1 --> D["Target Database / API / file"]
    W2 --> D
    W3 --> D
    W1 --> R["JobRepository"]
    W2 --> R
    W3 --> R
```

**Key phrase:** `gridSize` controls **how finely data is split**; pool size controls **concurrent worker capacity**. Each partition is typically handled as a single executor task; once a worker finishes, its thread can pick up the next partition.

## 2. Exact Meaning of gridSize

In partitioning, the manager passes `gridSize` to the splitting logic. Typically, `Partitioner.partition(int gridSize)` creates roughly `gridSize` partitions. However, this parameter **does not force** the partitioner to return that exact count.

For example:

- `gridSize = 8` and the partitioner splits IDs into eight ranges: there are eight partition `StepExecution` instances.
- `gridSize = 8` but the input only has five files: the partitioner may create five partitions, one per file.
- `gridSize = 8` but the partitioner always creates one partition per tenant, and there are currently 20 tenants: the actual partition count may be 20.
- `gridSize = 8` and a fixed partitioner returns a single-entry map: only one partition executes.

Therefore:

\[
P_{\text{actual}}=\left|\text{partitioner.partition(gridSize)}\right|
\]

This is a conceptual model for a fresh split; during a **restart**, the framework also applies metadata and partition-naming rules, so you should not recompute slices while ignoring state stored in `JobRepository`.

For problems that create one partition per data range, `gridSize` mainly governs the **average size of each partition**, not which thread executes which partition.

If `N` items are divided evenly into `P` parts:

\[
N_{\text{items/partition}}\approx \frac{N}{P}
\]

For instance, 1,600,000 items split into 16 parts average 100,000 items/partition. Even item counts, however, do not guarantee even processing times if some items are CPU-heavy, require many lookups, or fall into sparse regions.

## 3. What Is Pool Size and How Is Concurrency Determined?

Pool size is a general term for how many threads an executor can mobilize. For Spring's `ThreadPoolTaskExecutor`, examine **three** settings:

| Property | Role |
| --- | --- |
| `corePoolSize` | Number of core workers the executor maintains on demand; when new tasks arrive, it normally spawns workers up to core first. |
| `maxPoolSize` | Maximum thread limit when the executor needs to expand after the queue reaches capacity. |
| `queueCapacity` | Number of tasks that can wait in the queue; directly affects whether threads expand beyond core. |

Following the standard behavior of `ThreadPoolExecutor` wrapped by `ThreadPoolTaskExecutor`:

1. When active workers are fewer than `corePoolSize`, the executor creates a worker to run the incoming task.
2. Once core capacity is reached, subsequent tasks normally **enter the queue**.
3. When the queue is full and worker count is still below `maxPoolSize`, the executor can spawn additional workers.
4. When both the pool and queue cannot accept more tasks, the executor applies its **rejection** policy.

Consequently, configuring `corePoolSize=4`, `maxPoolSize=16`, `queueCapacity=100` with 16 partitions **typically runs only around four partitions concurrently**: 4 run, 12 wait in the queue; there is no trigger to scale up to 16 workers. Setting `maxPoolSize=16` does not guarantee 16 threads will be used.

**Distinction:**

- `gridSize = 16`: the manager **suggests** splitting into 16 work units.
- `corePoolSize = 4, maxPoolSize = 4`: at most 4 tasks from this executor run concurrently, assuming no external limits.
- `queueCapacity = 32`: remaining tasks can wait in the queue.
- **Observed concurrency**: may be lower than 4 due to sparse data, I/O waits, workers occupied by other jobs, or target-system bottlenecks.

If `SyncTaskExecutor` is used, partitions run sequentially regardless of how large `gridSize` is. If an unbounded-thread executor is used, creating many partitions can trigger excessive threads and connections. Therefore, when using local partitioning to boost throughput, configure an executor with **explicit bounds** and verify via measurements.

## 4. Four Typical Configurations and Actual Outcomes

Suppose the partitioner actually creates 16 partitions and every task has similar duration:

| Grid Size | Executor | Actual Partitions | Expected Concurrency | What Happens |
| ---: | --- | ---: | ---: | --- |
| 16 | core=max=4, sufficient queue | 16 | Up to 4 | Four partitions run; the rest wait and claim threads as slots open. |
| 16 | core=max=8, sufficient queue | 16 | Up to 8 | Can finish in two waves of eight partitions each. |
| 4 | core=max=16, sufficient queue | 4 | Up to 4 | 12 thread slots go unused by this job. |
| 16 | core=4, max=16, queueCapacity=100 | 16 | Typically 4 | Queue has room, so the executor never scales past core. |
| 16 | synchronous executor | 16 | 1 | All partitions run serially. |

These outcomes represent an **idealized model**. If the executor is shared with other jobs, tasks are rejected, the partitioner returns a different count, or the database is throttled, observed behavior will differ.

### Execution "Wave" Example

Given 12 partitions, each taking about 30 seconds when run independently:

\[
T_{\text{ideal}}\approx
\left\lceil\frac{P}{C}\right\rceil\times t
\]

| `P` partitions | `C` concurrent threads | Ideal Duration |
| ---: | ---: | ---: |
| 12 | 3 | 120 seconds |
| 12 | 6 | 60 seconds |
| 12 | 12 | 30 seconds |
| 12 | 24 | 30 seconds |

This formula only holds when partitions are **uniform**, tasks run independently without contention, and split/aggregation overhead is negligible. In practice, increasing `C` can make each partition **slower** as they contend over the same DB, disk, and connection pool.

A useful lower bound on total processing time, when per-partition durations are known and invariant with concurrency:

\[
T_{\text{work}}\geq
\max\left(\frac{\sum_{i=1}^{P}t_i}{C},\;\max_i t_i\right)
\]

If one partition takes 12 minutes, the entire step cannot finish in under 12 minutes no matter how many threads exist. This is why measuring **data skew** is just as important as choosing the partition count.

## 5. Illustrative Spring Batch 5.x Configuration

You can use `PartitionStepBuilder` (via `StepBuilder.partitioner(...)`) to configure local partitioning; under the hood, the framework uses `TaskExecutorPartitionHandler`. The following example sets **gridSize = 16** and a fixed executor of **4 worker threads**.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class LocalPartitioningConfiguration {

    @Bean
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("order-partition-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        return executor; // Spring manages initialize/shutdown for the bean.
    }

    @Bean
    public Step orderManagerStep(
            JobRepository jobRepository,
            @Qualifier("orderWorkerStep") Step workerStep,
            Partitioner orderPartitioner,
            @Qualifier("partitionExecutor") TaskExecutor executor) {

        return new StepBuilder("orderManagerStep", jobRepository)
            .partitioner("orderWorkerStep", orderPartitioner)
            .step(workerStep)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
    }
}
```

This assumes the application already provides `orderWorkerStep`, `orderPartitioner`, `JobRepository`, and a transaction manager. This is only the **manager and executor configuration**, without reader/processor/writer or source/target connections. The focus here is partitioning and thread management.

Here:

- `.gridSize(16)` sets the **suggested partition count** for the partitioner.
- `.taskExecutor(executor)` enables running partitions through a dedicated pool.
- `corePoolSize=maxPoolSize=4` makes the pool's concurrency ceiling predictable.
- `queueCapacity=32` easily accommodates the 12 waiting partitions from this job in a 16-part run, though shared usage across multiple jobs must be factored in.
- Because `TaskExecutorPartitionHandler` runs partitions **locally**, all four workers share the application's CPU, heap, database pool, and JVM limits.

If configuring the handler directly, the equivalent setup calls `setStep(workerStep)`, `setTaskExecutor(executor)`, and `setGridSize(16)` on `TaskExecutorPartitionHandler`, then attaches the handler to the partition step. Avoid setting grid size in multiple places expecting the framework to pick the "maximum"; verify the configuration path that actually instantiates the handler.

## 6. Actual Partitions Depend on Partitioner, Not Only gridSize

An ID-range partitioner can use `gridSize` to calculate the number of ranges. The following Java example uses pre-supplied start/end ID bounds:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public IdRangePartitioner(long firstId, long lastId) {
        if (lastId < firstId) {
            throw new IllegalArgumentException("Invalid ID range");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long totalIds = lastId - firstId + 1;
        long idsPerPartition = (totalIds + gridSize - 1) / gridSize;
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        int index = 0;
        for (long offset = 0; offset < totalIds; offset += idsPerPartition) {
            long minId = firstId + offset;
            long maxId = Math.min(lastId, minId + idsPerPartition - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", minId);
            context.putLong("maxId", maxId);
            partitions.put("partition" + index++, context);
        }
        return partitions;
    }
}
```

In this example:

- When the ID range spans 1,000,000 values and `gridSize=10`, the map typically has 10 partitions of roughly 100,000 values each.
- If there are only 6 ID values and `gridSize=10`, the method produces **6 partitions**, not 10.
- The intervals `[minId, maxId]` do not intersect; worker readers must honor these exact bounds to avoid duplicate counting or writes.

This sample is intentionally simplified: it assumes positive IDs, a bounded range that does not overflow `long`, and range-splittable data. With sparse IDs or heavily skewed datasets, **equal ID ranges do not imply equal record counts**. In production, measure the actual distribution and consider partitioning by histogram, file, tenant, or an appropriate key.

Crucially, stable partition names and consistent `ExecutionContext` values underpin retry/restart. Do not change the partitioning formula mid-flight on an incomplete run and expect legacy metadata to align with new bounds.

## 7. Grid Size Larger Than Pool Size: When Does It Make Sense?

Setting `gridSize=24` with a pool size of 6 can be a good choice. The manager creates 24 work units, and the executor processes roughly six at a time. As each partition finishes, the freed thread picks up the next slice.

Benefits of having **more partitions than workers**:

1. **More flexible load balancing:** Short partitions finish early and yield slots to remaining ones.
2. **Reduced impact of data skew:** More smaller slices generally lower the risk of one oversized region, given a suitable split strategy.
3. **Granular tracking and recovery:** Each partition has its own status and metadata, aiding targeted re-execution under restart semantics.
4. **Bounded concurrency:** Even with many partitions, the pool caps simultaneous execution from growing unboundedly.

Trade-offs:

- More `StepExecution` and `ExecutionContext` rows, increasing metadata repository load.
- More reader open/close cycles, transactions, queries, and step initializations.
- Overly tiny slices can make startup/coordination overhead exceed actual processing time.
- Many queued partitions can add memory pressure or trigger rejections if the queue is too small.
- When multiple jobs share a pool, one job generating too many partitions can monopolize the queue and delay other jobs.

**Rule of thumb for starting experiments:** try roughly 2–4x as many partitions as expected concurrency **if** splitting overhead is low and the workload has skew; this is an experimental heuristic, not a Spring Batch rule. For very heavy per-partition processing or an already-loaded `JobRepository`, matching partition count to worker count (or slightly above) may be better.

## 8. Grid Size Smaller Than Pool Size: What Gets Limited?

If `gridSize=4` and the pool allows up to 16 threads, yet the partitioner returns four slices, the manager only creates four tasks. **At most four partitions** can run concurrently for this step.

The remaining threads are only useful if:

- The executor is shared with other tasks needing simultaneous execution.
- Partitions themselves use another internal concurrency model; in that case, thread safety and connection budgets must be evaluated separately.
- Another job is dispatching partitions to the same executor.

Seeing CPU at 25% alone does not prove `gridSize` needs raising: the CPU may be idle because the step is network- or DB-bound. However, if CPU and DB both have headroom and each partition is CPU-bound, increasing partitions **enough to keep the pool fed** can improve throughput.

## 9. Queue and Rejection: An Easily Missed Sizing Error

Consider a pool configured as:

```java
executor.setCorePoolSize(4);
executor.setMaxPoolSize(4);
executor.setQueueCapacity(8);
```

If 20 partitions are submitted nearly simultaneously to an otherwise idle executor:

- Roughly **4** tasks run on worker threads.
- At most **8** tasks wait in the queue.
- The remaining tasks risk **being rejected** once both pool and queue are full, depending on the rejection policy.

The consequence is not merely slower execution: partition submission can raise `TaskRejectedException` or a related error, failing the manager step. Test rejection settings under peak load and overlapping batch schedules.

With `ThreadPoolTaskExecutor`, `queueCapacity=0` typically uses a direct handoff queue; this encourages scaling threads rapidly up to `maxPoolSize`, but easily causes rejections if more partitions arrive concurrently than workers can accept. Do not set queue capacity to 0 solely to "force max pool usage" without designing admission limits.

A different `RejectedExecutionHandler` (such as running the task on the caller's thread) can be used in validated scenarios. However, it can cause the manager to execute partitions directly and alter observed latency/concurrency; do not treat it as a default fix for insufficient capacity.

## 10. Pool Sizing Must Account for Real Resources, Not Just CPU

For a database-reading/writing step, each partition may require a read connection, a write connection, transactions, and connections used for metadata. Total concurrency may also be constrained by the JDBC pool, API rate limits, DB locks, heap, and network bandwidth.

Conceptual formula:

\[
C_{\text{effective}}\leq
\min(P_{\text{actual}},\ C_{\text{executor}},\ C_{\text{available resources}})
\]

Here, `C_available resources` is the **measured sustainable concurrency** of the source/target, not a value Spring Batch calculates. For instance, with a 12-thread pool when the DB only sustains 5 heavy concurrent queries, raising `gridSize` from 12 to 64 is unlikely to speed up the job.

### 10.1. Connection Pool Is Another Hard Limit

Suppose:

- `gridSize=16`.
- The partition executor allows 8 concurrent partitions.
- The `DataSource` only allows 5 max connections, and is also shared with the manager, `JobRepository`, or other tasks.

Workers may block waiting for connections, raising individual partition duration or causing timeouts. You do not necessarily set `HikariCP.maximumPoolSize = gridSize` or `= pool size`: each partition may use multiple connections, hold them briefly or for long cursor lifetimes, and the repository and other apps add load as well. Measure **active/pending connections, wait times, and utilization over time**.

### 10.2. CPU-Bound, I/O-Bound, and Target Bottlenecks

| Workload Type | Symptoms | What to Try |
| --- | --- | --- |
| CPU-bound | CPU near saturation; DB/I/O have headroom | Scale workers up to match CPU cores; measure GC/heap and throughput gains. |
| I/O-bound | Many threads waiting on network or disk; CPU mostly idle | Tune bounded concurrency; measure latency/bandwidth and queue depths. |
| DB-bound | High DB CPU/I/O/locks; query latency rises with more threads | Optimize queries/indexes, chunk size, transactions, and partition keys before adding workers. |
| API rate-limited | HTTP 429s or timeouts spike as workers increase | Cap requests/sec, apply backoff, bulkheads, and appropriate retries. |
| Metadata-bound | Slow `BATCH_STEP_EXECUTION` updates, repository DB saturated | Reduce overly tiny partitions; inspect JobRepository DB/storage and update overhead. |

**Key takeaway:** `pool size` sets the ceiling on available threads; throughput is the rate of items actually processed safely per second. A large thread count never guarantees higher throughput.

## 11. Ensuring Thread Safety Across Multiple Local Partitions

In local partitioning, `StepExecution` instances have distinct `ExecutionContext` maps but share the same JVM. Multiple workers may share Spring beans if those beans are declared as singletons.

| Component | Risk | Design Approach |
| --- | --- | --- |
| Stateful `ItemReader` | Cursors, file offsets, or page state can be shared across partitions. | Instantiate with `@StepScope` and read bounds from `stepExecutionContext`. |
| Stateful `ItemWriter` | Buffers and commit state can bleed between partitions. | Use step scope or synchronize/design for thread safety; verify idempotency. |
| `ItemProcessor` | Mutable caches, counters, or thread-unsafe formatters. | Prefer stateless design; if stateful, isolate or synchronize deliberately. |
| `ExecutionContext` | Overwriting another partition's checkpoints. | Keep keys and state scoped per partition; avoid oversized contexts. |
| Connections/sessions | Unsafe connection sharing or exhaustion. | Align transaction/resource lifecycles to each step and respect real pool limits. |

Injection pattern for a per-partition reader:

```java
@Bean
@StepScope
public ItemReader<Order> orderReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    // Create a fresh reader for this StepExecution, filtering IDs in [minId, maxId].
    // buildRangeReader is an application-implemented factory method.
    return buildRangeReader(minId, maxId);
}
```

The snippet above is a **bean-scoping illustration**; `buildRangeReader(...)` must be provided by the application to query/read the exact ID range and is not runnable as-is. For `JdbcPagingItemReader` or `JdbcCursorItemReader`, verify restart/checkpoint configuration and instance thread safety. `@StepScope` isolates state per `StepExecution`, but does not automatically make writers safe under retries or external non-transactional updates.

## 12. Retry and Restart: How Partition Count Affects Recovery

When a partition fails, its `StepExecution` metadata saves its status and may save checkpoints for restart. The manager step aggregates partition outcomes to determine the overall result. More partitions generally make each partition's data slice smaller, yet **do not guarantee** every failure can restart safely.

Distinguish three layers:

1. **In-chunk retry:** uses bounded retry/skip policies for transient errors; transaction boundaries determine what gets committed.
2. **Execution/job-level retry:** once an error is diagnosed, Spring Batch can create a new execution for the same `JobInstance` to restart required parts per metadata and restart settings.
3. **Re-running the same data as a new job:** risks duplicate processing if identifying `JobParameters` or partition names/boundaries change.

Risks when changing `gridSize` after a job failure:

- The partitioner may re-slice the dataset with different partition names or `ExecutionContext` values than before.
- New bounds may not align with older checkpoints, causing records to be processed twice or skipped under fragile designs.
- The framework relies on partition identification and restart semantics; the application must keep partition keys/naming and boundary semantics stable, especially in custom partitioners.

Risks when increasing pool size during retries:

- Many concurrent retries can overwhelm an already degraded database or API.
- Non-transactional side effects such as HTTP calls or file writes may have happened before the exception.
- If the writer is not idempotent, re-running after a timeout can cause duplicate writes even though metadata recorded a failure.

A solid restart configuration clearly defines partition scope, checkpoints, transaction policies, idempotency, and concurrency limits during recovery.

## 13. Measuring Metrics to Choose Grid Size and Pool Size

Instead of guessing `gridSize = 2 × CPU`, start with a representative workload and measure each level:

| Metric | Observation Source | What Does It Answer? |
| --- | --- | --- |
| Number of created partitions | `BATCH_STEP_EXECUTION`, splitter logs | Did the partitioner actually honor `gridSize`? |
| Active threads, pool size, queue depth | `ThreadPoolTaskExecutor` metrics | Is the pool busy, waiting, or overloaded? |
| Per-partition duration/throughput | `StepExecution` counters, step logs | Which partition is skewed or blocked? |
| Aggregate reads/writes/sec | Job metrics, target data | Did end-to-end capacity actually improve? |
| DB active/pending connections, query P95 | HikariCP, DB metrics/APM | Did higher concurrency trigger connection waits or lock contention? |
| CPU, GC, memory, I/O, network | JVM/host monitoring | Where did the resource bottleneck shift? |
| Retries, rollbacks, skips, wait time | Batch metadata/logs | Are we trading higher throughput for more errors? |
| Job duration and restart outcomes | `JobRepository` | Does the config meet the SLA and recover reliably? |

Illustrative SQL query for the standard Spring Batch metadata schema:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Partitions usually have step names with a partition suffix. Per-partition counts and timings expose imbalances, though you should verify your application's actual naming convention. This read-only query does not mutate state and can be run periodically at a frequency safe for `JobRepository`.

### 13.1. Sizing Experiment Matrix

Keep the dataset, batch window, JVM/DB, chunk size, indexes, and load conditions constant; test each configuration pair:

| Trial | `gridSize` | `core=max pool` | What to Measure |
| --- | ---: | ---: | --- |
| A | 4 | 4 | Baseline throughput, duration, resources, skew. |
| B | 8 | 4 | Does finer splitting reduce tail latency? |
| C | 16 | 4 | Further gains, or does metadata/queue overhead grow? |
| D | 16 | 8 | Can the DB/API sustain higher concurrency? |
| E | 32 | 8 | Does extra granularity still help or only add coordination cost? |

Do not assume "2x faster" outcomes beforehand. Only raise pool size when headroom exists, and only raise grid size when partitions are imbalanced or finer slicing is needed. Watch for **diminishing returns**: minimal throughput gains or negligible duration drops while DB wait, memory, or rollbacks climb.

Compute **speedup** from timings on the same workload:

\[
S_C=\frac{T_1}{T_C}
\]

If one worker takes 40 minutes and four workers take 14 minutes, `S_4 = 40/14 ≈ 2.86`, not 4. Per-thread-slot efficiency is `E_4 = S_4/4 ≈ 71.4%`. Adding threads should be weighed against cost and source/target limits.

## 14. Capacity Exercise: Sizing Configuration from an SLA

A system has 2,400,000 transactions to process within 20 minutes. Running one partition on one worker averages 550 items/sec; at higher concurrency, each worker is expected to sustain roughly 80% of that rate due to I/O contention.

**Step 1 — Minimum throughput:**

\[
T_{\min}=\frac{2,400,000}{20\times60}
=2,000\text{ items/sec}
\]

To maintain a 20% headroom buffer based on an 80% maximum utilization target, the target throughput is:

\[
T_{\text{target}}=\frac{2,000}{0.8}
=2,500\text{ items/sec}
\]

**Step 2 — Initial worker estimate:**

\[
C_{\text{estimate}}=
\left\lceil\frac{2,500}{550\times0.8}\right\rceil
=\lceil5.68\rceil=6
\]

This is a **benchmarking estimate**, not a guarantee that six workers will hit 2,500 items/s. Measure the real workload with six workers and account for split/aggregation time, transactions, skew, timeouts, and job tail duration.

**Step 3 — Experimental grid size:** Test `gridSize=12` or 18 to provide more partitions than concurrent worker slots, then compare against `gridSize=6` under identical conditions. If data splits evenly, per-partition overhead is high, and skew is low, grid 6 may win. If data is heavily skewed, grid 18 may shorten tail wait time.

**Step 4 — Check capacity outside the JVM:** If the DB only sustains 1,800 items/s, adding threads cannot meet the SLA. Optimize SQL/indexes/I/O, reduce work per item, scale DB capacity, or adjust the batch window before finalizing the architecture.

## 15. Diagnosing Common Symptoms

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `gridSize=32` yet only four partitions run at once | Core pool=4 with available queue space; or synchronous executor. | Check executor type, core/max/queue, active threads, and stack traces. |
| Max pool is eight yet only two are active | Partitioner returned two slices; CPU/I/O waits; other jobs consuming capacity. | Count `StepExecution` rows, queue depth, task states, and runtime. |
| Raising grid from 8 to 64 does not cut duration | Concurrency is still 4; DB-bound; partition overhead grew. | Compare throughput, queue, DB waits, and per-partition durations. |
| Raising pool from 4 to 16 slows the job down | DB contention, CPU throttling, GC, connection exhaustion. | Measure CPU, pool, locks, IOPS, and query latency. |
| One partition runs much longer after others finish | Data skew or an unusually expensive slice. | Compare item counts, bytes, retries, and elapsed time per partition. |
| Job fails immediately on dispatch | Queue/pool full, tasks rejected. | Inspect rejection logs, executor limits, and overlapping job schedules. |
| Duplicate data appears after restart | Partition boundaries/naming changed or non-idempotent writer. | Check `JobInstance`, `ExecutionContext`, checkpoints, and target records. |
| `StepExecution` stays `STARTED` for a long time | Task waiting on DB, deadlock, still running, or sudden JVM crash. | Combine metadata, thread dumps, worker health, DB/locks, and commits. |

**Short operational workflow:** verify actual partition count → observe active threads/queue → check throughput and skew → measure DB/CPU/I/O limits → evaluate errors/retries/restarts → only adjust grid, pool, or chunk size once backed by evidence.

In multi-job environments, account for aggregate resources: four jobs each with an 8-thread pool can create up to 32 workers if using separate executors. When sharing a single `ThreadPoolTaskExecutor`, the pool cap applies to **the combined jobs sharing it**, causing each job's effective concurrency to fluctuate with the schedule.

## 16. Self-Assessment Exercise

Suppose a daily ingestion system has 1,200,000 items. Partitions are split by ID range with equal workloads, and each worker sustains 250 items/sec when running concurrently. The job must finish within 20 minutes; split/finish overhead is 2 minutes.

**Config A:** `gridSize=12`, `core=max=3`, `queueCapacity=12`.

**Config B:** `gridSize=12`, `core=max=6`, `queueCapacity=12`.

**Config C:** `gridSize=6`, `core=max=12`, `queueCapacity=12`.

Questions:

1. How many partitions run concurrently at most under each configuration?
2. Assuming each worker sustains 250 items/s, estimate payload processing time and total time including overhead.
3. Which configurations meet the 20-minute batch window under the ideal model?
4. If the DB tops out at 900 items/s total, how does the conclusion change?
5. If the partitioner returns 15 partitions instead of 12, does the thread count increase?

**Solution hints:**

- A: concurrency 3, max throughput 750 items/s; payload ≈ 1,600 seconds (26 min 40 sec), plus 2 min overhead ≈ 28 min 40 sec.
- B: concurrency 6, max throughput 1,500 items/s; payload ≈ 800 seconds (13 min 20 sec), total ≈ 15 min 20 sec.
- C: only six partitions exist, so max concurrency is 6; ideal throughput and duration match B even though the pool can supply 12 threads.
- If the DB is capped at 900 items/s, minimum payload time ≈ 1,333 seconds (22 min 13 sec), over 24 minutes with overhead; no configuration meets the SLA without fixing that bottleneck.
- With the partitioner returning 15 parts, executors in A/B remain capped at 3/6 workers respectively; more parts only change the number of waves and overhead without increasing pool size.

These numbers assume constant throughput, balanced workloads, and zero retries. In real experiments, factor in partition duration variance, step startup time, DB wait, and a failure/restart scenario.

## 17. Configuration and Operations Checklist

Before deploying local partitioning to production, confirm:

- [ ] You know exactly how many partitions the partitioner creates for the chosen `gridSize`.
- [ ] `TaskExecutor` has explicit `corePoolSize`, `maxPoolSize`, `queueCapacity`, and a rejection policy configured.
- [ ] Concurrent worker count stays within CPU, heap, connection pool, DB/API, and cross-job load limits.
- [ ] Readers, processors, and writers are safe when multiple `StepExecution` instances run in the same JVM; per-partition state is isolated.
- [ ] Data ranges do not unintentionally overlap; checkpoints and partition names stay stable across restarts.
- [ ] Metrics cover active threads, queue depth, partition duration, throughput, rollbacks, and load skew.
- [ ] Multiple grid/pool pairs have been tested on representative workloads, including failures, retries, and backlogs.
- [ ] Multiple parameters are not changed simultaneously without a baseline for comparison.

## 18. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning model, manager/worker, and local partitioning configuration examples.
- [TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): handler executing partitions via a TaskExecutor.
- [Partitioner API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): TaskExecutor and thread pools.
- [ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): `corePoolSize`, `maxPoolSize`, `queueCapacity`, and executor monitoring.
- [Spring Batch — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `StepExecution`-scoped beans and reading parameters from `ExecutionContext`.

> **Key takeaway:** `gridSize` is a **hint for how many slices to split data into**; pool size is the **capacity limit for running those slices concurrently**. To accelerate Spring Batch, verify actual partition counts, active threads, queues, data skew, and source/target capacity. Choose settings based on throughput, SLAs, thread safety, and retry/restart reliability rather than assuming "a bigger grid always runs faster."
