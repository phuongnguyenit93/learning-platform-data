# Grid Size Larger Than Thread Count in TaskExecutorPartitionHandler

In Spring Batch, configuring **`gridSize = 24`** with an executor of **6 worker threads** is a completely valid setup: the manager can create 24 partitions, while at most around 6 partitions execute concurrently within this executor. The remaining work waits in the queue and is picked up as threads become free. This mechanism is useful when you want to split data finely for load balancing while capping how many tasks hit the database or an API at once.

This lesson belongs to the **TaskExecutorPartitionHandler** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on a practical question: **when the partition count exceeds the thread count, how does Spring Batch execute them, when does it help, and when does that setup slow down or fail the job?** Examples align with scaling large-data workloads using partitioning, thread safety, retry/restart, and resource bottleneck observation.

## 1. Why Split Into More Partitions Than Threads?

Suppose a daily job must process **1,200,000 records**. The application can allocate only **4 threads** to the step because the target database is near its concurrent transaction limit.

There are at least two ways to split:

| Option | Partitions Created | Concurrent Threads | Average Data per Partition |
| --- | ---: | ---: | ---: |
| A | 4 | 4 | 300,000 records |
| B | 12 | 4 | 100,000 records |

In Option B, 12 threads do not run simultaneously. The manager feeds 12 partitions into execution; four partitions start first, and the rest wait for a slot. When one partition completes, its thread picks up the next slice.

Option B helps when data ranges are uneven: partitions that finish early free threads to process remaining work, reducing wait time for an oversized partition. Conversely, if every item costs roughly the same, finer splitting may only increase reader initialization, metadata writes, and coordination overhead.

**Takeaway from the example:** partition count reflects **workload granularity**, whereas concurrent thread count reflects **execution capacity at a point in time**. These are two independently tunable axes.

## 2. Component Roles in Local Partitioning

When using local partitioning with Spring Batch:

| Component | Responsibility |
| --- | --- |
| `PartitionStep` (manager) | Coordinates work splitting and aggregates partition outcomes. |
| `Partitioner` | Produces a map of partition name → `ExecutionContext`, optionally consulting `gridSize`. |
| `StepExecutionSplitter` | Prepares/retrieves `StepExecution` instances per partition, applying restart semantics. |
| `TaskExecutorPartitionHandler` | Submits each partition to `TaskExecutor` and collects completed results. |
| `ThreadPoolTaskExecutor` | Manages threads, the queue, and task dispatch/execution. |
| Worker `Step` | Runs reader–processor–writer (or tasklet) logic for the partition's slice. |
| `JobRepository` | Stores per-partition metadata for monitoring and restart. |

`TaskExecutorPartitionHandler` executes partitions **within the same JVM**. To distribute work across separate processes or machines, you need a **remote partitioning** architecture with request/reply transport and a shared repository; merely raising `gridSize` does not turn a local executor into a distributed system.

### Grid Size Does Not Have to Equal Actual Partition Count

The `Partitioner.partition(int gridSize)` contract allows treating `gridSize` as a **hint** for granularity. A partitioner may return fewer or more partitions depending on the data and algorithm.

For instance, if `gridSize = 12` but the source only has 7 files to process, a file-based partitioner may create just 7 partitions. Therefore, in the formulas below, let:

- `G`: the configured `gridSize` value.
- `P`: the **actual** number of partitions created, which may differ from `G`.
- `C`: the number of partitions **executed concurrently by the executor** under current conditions.
- `Q`: the number of partition tasks waiting in the executor queue.

We always have:

\[
C \le P
\]

If the executor uses a fixed pool of `T` workers, for normal partition tasks:

\[
C \le \min(P,T)
\]

This is a **ceiling on active tasks**, not a throughput guarantee. Database locks, network latency, connection exhaustion, or other tasks sharing the executor can keep effective concurrency lower.

## 3. Execution Flow When G Is Greater Than T

Suppose the partitioner creates 10 partitions: `p0` through `p9`. The executor allows 3 concurrent workers and the queue has ample capacity.

```mermaid
flowchart TD
    A["Manager creates 10 partitions"] --> B["TaskExecutorPartitionHandler submits 10 tasks"]
    B --> C["ThreadPoolTaskExecutor"]
    C --> D["3 tasks run on workers"]
    C --> E["7 tasks sit in queue waiting for slots"]
    D --> F{"Did a worker finish?"}
    F -->|"Yes"| G["Dequeue a waiting task"]
    G --> D
    D --> H["StepExecution updates status"]
    H --> I{"Have all partitions finished?"}
    I -->|"No"| F
    I -->|"Yes"| J["Manager aggregates results"]
```

Typical execution flow:

1. `Partitioner` creates `ExecutionContext` entries such as ID ranges or file paths.
2. Manager creates/prepares a `StepExecution` for each partition in `JobRepository`.
3. Handler submits partition execution tasks to `TaskExecutor`.
4. Executor assigns workers to a subset of tasks; remaining tasks wait without a thread.
5. Workers run the step and update partition metadata, including statuses and read/write counts.
6. As workers become free, the executor pulls waiting tasks; the manager waits to collect all results according to handler semantics.
7. A failed partition is still recorded by the manager and factored into the final aggregated result; receiving all results does not mean all succeeded.

**Do not assume** partitions complete in `p0 → p1 → ...` order. Submission, dequeuing, and completion order depend on queue type, OS thread scheduling, processing durations, and other jobs sharing the executor. Business logic must rely on partition identifiers/boundaries, never completion order.

## 4. Visualizing Progress as Execution "Waves"

With 12 partitions, each taking exactly 30 seconds in isolation on a fixed 3-thread executor, an ideal schedule looks like:

```text
Time            Thread 1           Thread 2           Thread 3
00–30 sec       p0                 p1                 p2
30–60 sec       p3                 p4                 p5
60–90 sec       p6                 p7                 p8
90–120 sec      p9                 p10                p11
```

Ideal processing time:

\[
T_{\text{ideal}} =
\left\lceil \frac{P}{C}\right\rceil \times t
\]

With `P=12`, `C=3`, `t=30` seconds:

\[
T_{\text{ideal}} =
\left\lceil \frac{12}{3}\right\rceil\times30
=120\text{ seconds}
\]

This formula holds only for **uniform partitions**, independent execution, and negligible initialization/aggregation cost. In reality, executors operate by **freeing slots**; as soon as one partition finishes early, its slot can immediately pick up a new task without waiting for the entire previous "wave" to finish.

When partition durations vary, two useful lower bounds in a zero-overhead model with fixed concurrency `C` are:

\[
T_{\text{finish}}\ge
\max\left(
\frac{\sum_{i=1}^{P} t_i}{C},
\max_i t_i
\right)
\]

Total work divided by thread count is the throughput bound. The slowest partition is the **tail latency** bound. Reasonable splitting can shrink the largest partition, but cannot break system-wide CPU/DB/network limits.

## 5. When More Partitions Than Threads Helps Finish Sooner

### 5.1. Mitigating Data Skew

Suppose data is split into four large regions taking 2, 2, 2, and 12 minutes across four threads. The manager step takes at least **12 minutes** because it must wait for the last region.

If that 12-minute region can be split into six independent parts of roughly 2 minutes each while keeping four threads, the 9 parts total ~18 worker-minutes; ideal elapsed time drops to roughly **6 minutes** (about three parallel rounds, depending on ordering and actual slices). Smaller partitions prevent one single task from monopolizing a worker for 12 minutes.

However, splitting only helps if that 12-minute slice **can truly be divided**. If it is serialized by an exclusive query or an API allowing one request at a time, splitting into six tasks will not necessarily cut duration.

### 5.2. Capping Load on Source and Target

With `G=32` and a fixed pool `T=8`, the application can divide data into small slices for easy monitoring while ensuring only a bounded number of workers hit the target DB/API at any moment.

The benefit is **decoupling work splitting from resource allocation**. Increasing partitions to distribute workload does not force increasing simultaneous connections. Conversely, raising worker count must be backed by the capacity of CPU, DB, JDBC pool, disk, and downstream services.

### 5.3. Granular Observability and Recovery

Each partition has its own `StepExecution`, revealing which slice is slow, retrying heavily, rolling back, or failing. On failure, metadata can support restarting just the incomplete parts **according to Spring Batch semantics and partitioner design**.

This is an **operability** advantage, not proof that more partitions always run faster. Too many work units also increase metadata records, reader initializations, and checkpointing overhead.

## 6. When G Exceeds T Yet Job Duration Does Not Improve

Consider 1,200,000 items, each worker processing **500 items/sec**, at most four productive workers, and uniformly distributed data.

| Partitions | Items/Partition | Active Threads | Ideal Processing Time |
| ---: | ---: | ---: | ---: |
| 4 | 300,000 | 4 | 600 sec |
| 8 | 150,000 | 4 | 600 sec |
| 12 | 100,000 | 4 | 600 sec |
| 24 | 50,000 | 4 | 600 sec |

With perfectly uniform data and zero overhead, total time stays unchanged because the executor always keeps all four threads busy. Once step startup, reader preparation, metadata updates, and result aggregation are included, splitting into 24 partitions can actually be slower.

**Do not treat** this table as real benchmark data. It is a mathematical illustration showing that finer slicing **does not add threads**, and therefore does not increase raw processing capacity on its own.

Adding partitions rarely helps when:

- Workers already saturate CPU cores or memory.
- Source queries fail to use indexes or partition pruning, causing every partition to scan large amounts of data.
- The target database is constrained by transaction throughput, locks, or IOPS.
- A downstream API enforces a shared global rate limit across all workers.
- Partition initialization overhead is large relative to the partition's processing time.
- Slices within the dataset have strict ordering or synchronization dependencies and cannot run independently.

## 7. ThreadPoolTaskExecutor: Core, Max, and Queue Govern Behavior

For Spring Framework's `ThreadPoolTaskExecutor`, the critical properties are:

| Property | Meaning |
| --- | --- |
| `corePoolSize` | Core worker baseline the executor normally allocates before queueing tasks. |
| `maxPoolSize` | Maximum threads if the queue fills and the executor must spawn more workers. |
| `queueCapacity` | Capacity of the queue holding tasks awaiting a free worker. |
| Rejection policy | How submissions are handled when both pool and queue are full. |
| Co-scheduled jobs sharing the executor | May occupy threads/queue slots beyond the job currently being measured. |

An easily misunderstood configuration:

```java
executor.setCorePoolSize(4);
executor.setMaxPoolSize(16);
executor.setQueueCapacity(100);
```

When 24 partitions are submitted to an idle pool, the executor typically runs **about four partitions concurrently** and queues the rest. Because the queue never fills, `maxPoolSize=16` is never reached. Raising `maxPoolSize` from 16 to 32 in this case will scarcely change execution time.

For fixed, predictable concurrency, set `corePoolSize = maxPoolSize = 6` with enough queue capacity for expected pending tasks. If you want dynamic scaling between core and max, understand queue behavior thoroughly, monitor active task counts, and measure load response.

**Useful bound:**

\[
C_{\text{observed}}\le
\min\big(P,\ C_{\text{executor available}}\big)
\]

Actual limits are further shaped by source/target capacity. `C_executor available` is the number of workers **available** at that moment, not necessarily `maxPoolSize` or a constant throughout the job.

## 8. When the Queue Is Too Small: Failures Happen Before Workers Finish

A critical point when `G>T`: the handler can submit many partitions to the executor in one burst. The executor **does not automatically guarantee** that excess tasks wait safely outside the queue without failing.

Suppose the partitioner creates 20 partitions, and the executor is configured as:

```java
executor.setCorePoolSize(4);
executor.setMaxPoolSize(4);
executor.setQueueCapacity(8);
```

If 20 tasks arrive faster than they complete:

- The first 4 tasks start on worker threads.
- The next 8 tasks enter the queue.
- Subsequent tasks **risk rejection** because both pool and queue are full.

Under default policies, submission can throw `TaskRejectedException` or a related exception, failing the manager step. The `gridSize > thread count` pattern is only dispatch-safe if the executor can actually **accept the tasks** or a proper submission throttling mechanism is in place.

A rough sizing formula—**valid only when** the executor is dedicated to the job, the pool is fixed at `T`, and `P` tasks are submitted nearly instantaneously before any completes—is:

\[
Q_{\text{required}}\gtrsim \max(0,P-T)
\]

For example, with `P=20` and `T=4`, the queue needs room for about **16 tasks** to avoid capacity rejections during that initial burst. This is not a universal rule: shared pools, task completion rates, queue implementations, rejection policies, and concurrent jobs all alter real capacity.

### What Happens If queueCapacity = 0?

With `ThreadPoolTaskExecutor`, a zero queue typically uses direct handoff. The executor scales threads up toward `maxPoolSize` as tasks arrive, but once all workers are busy and cannot expand further, new tasks are immediately rejected. Setting queue capacity to 0 solely to "force max pool usage" does not solve submitting more partitions than available capacity.

A policy like `CallerRunsPolicy` introduces backpressure by running rejected tasks on the submitting thread, though it can cause the manager itself to execute a partition and change expected latency and thread behavior. Only use it after verifying lifecycle, transaction, and observability safety. Never tweak rejection policies just to mask overload.

## 9. Spring Batch 5.x Java Configuration: 18 Partitions, 6 Worker Threads

The following example shows **local partitioning**. `gridSize=18` hints the slice count to `Partitioner`; `ThreadPoolTaskExecutor` maintains a fixed pool of six threads and a queue holding the rest of a submission burst.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class OrderPartitionConfig {

    @Bean
    public ThreadPoolTaskExecutor orderPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("order-partition-");
        executor.setCorePoolSize(6);
        executor.setMaxPoolSize(6);
        executor.setQueueCapacity(24);
        return executor;
    }

    @Bean
    public Step orderManagerStep(
            JobRepository jobRepository,
            @Qualifier("orderWorkerStep") Step workerStep,
            @Qualifier("orderPartitioner") Partitioner partitioner,
            @Qualifier("orderPartitionExecutor") TaskExecutor executor) {

        return new StepBuilder("orderManagerStep", jobRepository)
            .partitioner("orderWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(18)
            .taskExecutor(executor)
            .build();
    }
}
```

This is only the **manager configuration**, not a standalone runnable project. A real application must also define `orderWorkerStep`, `orderPartitioner`, `JobRepository`, `PlatformTransactionManager`, reader/processor/writer, and source/target connections.

If the partitioner returns 18 partitions, the executor is dedicated to this job, and dispatch succeeds, six workers execute tasks while the remaining ones wait and run as threads free up. A queue of 24 leaves margin above the 12 initially queued tasks; in multi-job applications, evaluate total concurrent submissions across all jobs rather than one job alone.

This configuration **does not allocate 18 threads**, nor does it guarantee completion in exactly three "waves": partitions have varying durations and slots are reused as each task finishes.

### If You Prefer Using TaskExecutorPartitionHandler Directly

You can configure `TaskExecutorPartitionHandler` with the worker step, `TaskExecutor`, and `gridSize`, then attach the handler to the partition step via your Spring Batch version's API. Whether using the builder or wiring the handler directly, always distinguish actual partition count produced by the partitioner from concurrency supplied by the executor. Avoid configuring both paths redundantly without knowing which value takes effect.

## 10. Partition Data Must Be Independent with Clear Boundaries

While partitions wait in the queue, the manager has already computed their data ranges upfront. Each worker must process only the slice bound to its `ExecutionContext`.

Example for range partitioning:

| Partition | minId | maxId | Observable Status |
| --- | ---: | ---: | --- |
| `p0` | 1 | 100,000 | `COMPLETED` |
| `p1` | 100,001 | 200,000 | `STARTED` |
| `p2` | 200,001 | 300,000 | `STARTING` or not yet picked up by a worker |
| `p3` | 300,001 | 400,000 | Waiting for a slot |
| ... | ... | ... | ... |

This table illustrates state and queueing concepts; there is **no guarantee** that an unstarted partition necessarily shows `BatchStatus=STARTING`. Exact statuses depend on when `StepExecution` rows are created, metadata updates, and handler/worker step execution. Do not infer queue depth solely by counting `StepExecution` rows not yet in `STARTED`.

Workers can use a step-scoped reader:

```java
@Bean
@StepScope
public ItemReader<Order> orderReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    // Hypothetical factory implemented by the application.
    // Reader must strictly read IDs within [minId, maxId].
    return buildOrderReaderForRange(minId, maxId);
}
```

Using this snippet requires importing `@Bean`, `@StepScope`, `@Value`, `ItemReader`, and defining `Order` plus `buildOrderReaderForRange` in the application. The code merely illustrates isolating data scope.

**Items to check:**

- Do ranges overlap? Can IDs be missed or can new records appear mid-run?
- Do readers, writers, or processors share mutable state across partitions?
- Does `ExecutionContext` metadata store sufficient checkpoints for safe restarts?
- Do partitions write to the same key/entity, causing lock contention or overwrites?
- Does changing partition count across restarts shift data boundaries?

`@StepScope` instantiates beans per `StepExecution`, but does not automatically make SQL statements or external APIs idempotent. Retrying after partial commits still requires proper target constraints.

## 11. How Grid Larger Than Thread Count Affects Thread Safety

Local partitioning runs multiple partitions inside one JVM, making it easy to accidentally share stateful singleton beans.

| Component | Concurrency Issue | Risk Mitigation |
| --- | --- | --- |
| Stateful `ItemReader` | One shared read cursor mutated by two partitions. | Create reader via `@StepScope` and pass bounds from `ExecutionContext`. |
| Stateful `ItemProcessor` | Mutable caches and thread-unsafe counters. | Design statelessly or isolate state per partition. |
| Stateful `ItemWriter` | Shared buffers mix data and commits. | Isolate instances or synchronize properly around transaction boundaries. |
| Connections/transactions | Connections held too long; multiple steps waiting on the pool. | Scope transaction boundaries per step and align with actual pool capacity. |
| Global progress tracking variables | One worker overwrites another worker's checkpoint. | Store checkpoints in each partition's `StepExecution`/`ExecutionContext`. |

Even with `G=100` and `T=4`, **four concurrent threads** are plenty to expose race conditions on a shared stateful bean. Reducing threads from 8 to 4 may lower failure probability without making the code thread-safe.

If each partition also runs a multi-threaded step internally, total concurrency can exceed the partition handler's thread count. Account for nested threads, connection counts, load, and reader/writer impact at every layer.

## 12. JobRepository, Transactions, and Small-Partition Overhead

Each `StepExecution` carries its own status, counters, and context. As `G` rises, metadata rows and update batches can scale with the actual partition count.

Types of overhead:

1. Creating and persisting `StepExecution` and `ExecutionContext` rows for many partitions.
2. Initializing readers/writers and resources per partition.
3. Commits/rollbacks, counter increments, and chunk metadata updates.
4. Aggregating partition statuses/exit statuses at the manager.
5. Extra metadata connections and queries competing with business tables if sharing infrastructure.

For instance, 1,000,000 items split into 20 partitions of 50,000 items each usually makes sense if each slice runs for several minutes. Splitting the same data into **20,000 partitions**, averaging 50 items/partition, will likely let step startup and metadata overhead dominate processing time, even with a 6-worker pool.

**Optimize** for end-to-end runtime and real resource usage, not raw processor throughput alone. Prefer partitions large enough to amortize transaction/batching costs while small enough to avoid long tail stragglers. No single threshold applies to every workload.

## 13. Retry/Restart While Partitions Remain in the Queue

During a run, some partitions may complete, some may be running, and others may not yet have a thread. The manager step relies on collected results and metadata to conclude accurately.

When failures occur:

- A running partition may have committed several chunks before failing.
- A partition that never started has written no business data yet.
- A completed partition has `COMPLETED` metadata; if connectivity drops or the JVM crashes right at that boundary, reconcile target data against the repository.
- Some tasks may still be running while the manager processes an error condition. Never trigger a duplicate job before confirming prior workers stopped safely.

To restart the same `JobInstance` properly, Spring Batch uses `JobRepository` and `ExecutionContext` per restart lifecycle rules alongside the version's `StepExecutionSplitter`/partitioner logic. **Do not inspect queued partitions manually and resubmit the whole dataset**: waiting, completed, retried, or partially committed slices rarely align with naive assumptions.

### Why You Shouldn't Arbitrarily Change gridSize Across Restarts

Suppose the initial run creates `partition0` through `partition11` with checkpointed ID ranges. On restart, raising `gridSize` from 12 to 24 can cause the partitioner to emit a different set of names and ranges. If partitioning logic and names are unstable, reconciling old state becomes unpredictable, risking duplicate processing or skipped records.

**Rule:** keep partition naming, boundaries, identifying `JobParameters`, and checkpoints consistent across restarts. If you must change partitioning architecture or strategy, design an explicit migration/backfill process and verify idempotency and business outcomes.

In-chunk retries for transient failures (e.g., recoverable connection timeouts) must have limits and backoff. Scaling up workers or grid size while a downstream target is already overloaded can cause many partitions to retry simultaneously, cascading the outage.

## 14. Observing Three Layers Together: Partition, Executor, and Target System

To confirm "`gridSize > threads` behaves as expected," monitor three layers:

| Layer | Metrics to Measure | Question Answered |
| --- | --- | --- |
| Partition/Batch | Created partition count, statuses, duration, `readCount`, `writeCount`, skips, rollbacks, commits | Is any partition unusually slow or failing? |
| Executor | `poolSize`, `activeCount`, `queueSize`, completed tasks, rejections | Are tasks waiting? How many workers are truly active? |
| Source/Target | DB CPU/I/O, pending connections, locks, API latency/rate limits, network | Is an external resource throttling speed while workers sit busy? |

With `ThreadPoolTaskExecutor`, inspection methods like `getActiveCount()`, `getPoolSize()`, and `getQueueSize()` are useful starting points (depending on Spring Framework version). When exporting to Micrometer, avoid creating a new time series per `stepExecutionId` due to high cardinality. Use step/job names as aggregate tags and structured logs for granular IDs.

### Example Partition Metadata Query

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

Partition names typically follow `workerStep:partitionN`, depending on actual naming. This query inspects persisted metadata and **does not reveal exactly which tasks currently sit in the executor queue**. Monitor the queue directly at the executor while correlating worker progress against DB capacity.

When `LAST_UPDATED` looks stale, do not assume the worker died. A long chunk or tasklet with infrequent metadata updates may still be running normally. Cross-check thread dumps, CPU/I/O metrics, transaction durations, and logs.

## 15. Capacity Calculation: Add Threads or Just Increase Grid?

Suppose 2,400,000 items must complete within 20 minutes. A single worker achieves 500 items/sec in an isolated benchmark. The target system sustains a maximum of about 2,100 items/sec under concurrent load.

Minimum required throughput:

\[
R_{\text{required}}=\frac{2,400,000}{20\times60}
=2,000\text{ items/sec}
\]

Four ideal workers achieve:

\[
R_{\text{ideal}}=4\times500
=2,000\text{ items/sec}
\]

This barely touches the minimum requirement, with **zero headroom** and before startup, split/aggregation, and retry overhead. If contention drops each worker to 450 items/sec, total speed is only ~1,800 items/sec; raising `gridSize` from 4 to 20 **will not fix** that throughput shortfall while still limited to four workers.

Raising the pool to five workers gives an ideal target of 2,500 items/sec, yet the target system's 2,100 items/sec cap prevents linear scaling. Verify whether 2,100 items/sec holds steady for 20 minutes with sufficient headroom, and consider reducing workload via incremental loads or partition pruning.

### Experiment Matrix

| Trial | `gridSize` | Fixed Pool | What to Verify |
| --- | ---: | ---: | --- |
| A | 4 | 4 | Baseline: one partition per thread, measure skew and overhead. |
| B | 12 | 4 | Does finer splitting shorten the slowest partition? |
| C | 24 | 4 | Does raising grid further help, or do metadata/queue costs outweigh gains? |
| D | 12 | 6 | Does higher concurrency cut duration while keeping the DB healthy? |
| E | 24 | 6 | Evaluate the combined effect once a baseline exists. |

Run on representative data and load under consistent conditions; measure `job duration`, P95/max partition duration, end-to-end throughput, active/queued executor tasks, DB/API latency, GC, errors, and retry/restart behavior. Never extrapolate table outcomes without benchmarking.

**When to stop raising pool size**: when duration stops dropping noticeably while DB locks, pool wait, CPU, GC, or rollbacks climb. **When to stop raising grid size**: when finer splits no longer reduce skew and partition/queue overhead begins dominating.

## 16. Failure Modes and How to Investigate

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| `gridSize=24` yet only 6 partitions run at once | Fixed 6-thread pool — working as designed. | Check `getActiveCount()` and queue; not a bug. |
| `gridSize=24` yet only 4 partitions exist | Partitioner returned 4 slices, or restart reused prior split logic. | Inspect actual partition map, `StepExecution` rows, and naming. |
| `maxPoolSize=16` yet only 4 active | `corePoolSize=4`, queue not full, or insufficient tasks. | Inspect core/max/queue settings and active count. |
| Job fails immediately after submitting partitions | Pool/queue full and tasks rejected; or missing startup resources. | Check exceptions, rejections, queue depth, and load from other jobs. |
| Raising grid does not cut duration | Concurrency stayed flat; DB/API saturated; overhead grew. | Compare duration, throughput, DB waits, and CPU. |
| One partition stays `STARTED` after others finish | Data skew, deadlock, connection wait, or crashed worker. | Inspect counter deltas, thread dumps, DB locks, and logs. |
| Frequent rollbacks/timeouts when raising pool | Too many concurrent connections/transactions or API limits. | Reduce concurrency, tune queries/chunks, bound retries. |
| Restart produces duplicate records | Unstable checkpoints/ranges or non-idempotent writer. | Reconcile `JobInstance`, partition names, metadata, and target data. |
| Queue stays full while pool is below `maxPoolSize` | Small core, large queue, or queue-first enqueueing behavior. | Measure runtime, understand executor semantics, tune from benchmarks. |

When multiple jobs share an executor, the queue holds tasks across different jobs. A job with `gridSize=24` and pool size 6 is not guaranteed exclusive ownership of all six threads; effective concurrency fluctuates with scheduling and contention. If isolation or independent SLAs are required, consider dedicated bounded pools or non-overlapping schedules.

## 17. Practice Exercise: Optimizing a Batch Across Three Configs

A job has **960,000 items**. The partitioner produces exact partitions matching `gridSize` with even ranges. One worker sustains **400 items/sec**, the pool has no tasks from other jobs, and there is zero contention. Assume zero overhead and each partition runs to completion on one worker.

| Config | `gridSize` | `core=max pool` | `queueCapacity` |
| --- | ---: | ---: | ---: |
| A | 6 | 3 | 16 |
| B | 12 | 3 | 16 |
| C | 12 | 6 | 16 |

Questions:

1. How many partition tasks can run concurrently in each config?
2. What is the duration of a single partition under the given assumptions?
3. What is the ideal total time to finish all partitions in each config?
4. If `queueCapacity` in B drops to 4, what risk arises when the manager rapidly submits all 12 tasks?
5. If one partition in A holds four times as much data as the others, will increasing `gridSize` definitely solve it?

**Solution hints:**

- A: 6 parts, 160,000 items/part → **400 seconds** each; 3 workers → **800 seconds** (13 min 20 sec).
- B: 12 parts, 80,000 items/part → **200 seconds** each; 3 workers → **800 seconds**. Grid rose, yet total capacity remained unchanged.
- C: 12 parts, 80,000 items/part → **200 seconds** each; 6 workers → **400 seconds** (6 min 40 sec).
- B with pool 3 and queue 4 accepts only about **7 tasks simultaneously** before any finishes; remaining tasks risk rejection.
- Under heavy data skew, re-slicing based on **actual record count, bytes, or processing cost** can eliminate stragglers. Simply increasing grid size with an algorithm that still produces unbalanced slices may not help.

These figures are ideal estimates. In practice, benchmark partition startup cost, transactions, metadata, DB contention, and retries.

## 18. Checklist Before Choosing gridSize Larger Than Thread Count

- [ ] Understand `gridSize` is a **hint to the Partitioner**; verify actual partition count in metadata/logs.
- [ ] Know which executor the handler uses, whether the pool is fixed or elastic, and whether jobs share it.
- [ ] Queue size covers expected submission bursts or verified backpressure exists; rejections have been tested.
- [ ] Concurrent thread count fits within CPU, heap, JDBC pool, DB, API, and I/O limits.
- [ ] Readers, processors, and writers are safe when multiple `StepExecution` instances run concurrently in the same JVM.
- [ ] Partitions have non-overlapping boundaries and stable names for restartability.
- [ ] Measured duration, throughput, data skew, queue depth, active threads, commits/rollbacks, and errors.
- [ ] Retry/stop/restart policies prevent duplicate writes after partial worker commits.
- [ ] Tested multiple grid/pool combinations against representative workloads and identified downstream saturation points.
- [ ] Runbooks exist for executor task rejections, hung workers, or incomplete manager steps.

## 19. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local partitioning, manager/worker, TaskExecutor, and scalability.
- [TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): partitioning coordination via `TaskExecutor`.
- [Partitioner API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract.
- [ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max pool, queue, active threads, and task acceptance mechanics.
- [Spring Framework Reference — Task Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executor types and thread pool characteristics.
- [Spring Batch Reference — Late Binding and Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): receiving `ExecutionContext` and isolating beans per `StepExecution`.

> **Key takeaway:** **`gridSize > thread count` is a common and often very effective configuration**: partitions are granular enough to balance and monitor work while the executor keeps concurrency within system capacity. Raising partition count alone does not add threads or throughput. Always validate the partitioner, queue/rejections, source/target capacity, thread safety, and restartability so the job runs both fast **and** correctly.
