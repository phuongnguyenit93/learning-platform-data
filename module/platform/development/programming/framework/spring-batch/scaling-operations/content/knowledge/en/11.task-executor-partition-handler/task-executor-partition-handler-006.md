# Local Partition Handler with TaskExecutorPartitionHandler

In Spring Batch, **`TaskExecutorPartitionHandler`** lets a manager step split data into partitions and run worker steps **in parallel within the same JVM** through a `TaskExecutor`. This is a practical scaling pattern when a single machine still has sufficient CPU, RAM, and source/target access capacity, yet a sequential worker step can no longer meet the batch window.

This topic belongs to the **TaskExecutorPartitionHandler** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The lesson dives into how the *local partition handler* works, practical Spring Batch 5.x configuration, state and transaction models, thread safety, bottleneck measurement, retry/restart behavior, and criteria for moving to distributed processing. The goal is to choose an architecture based on measured resources as workloads grow, rather than blindly adding threads.

## 1. What Does "Running Locally" Mean?

A conventional job may use a single thread to read, process, and write data. With **local partitioning**, the manager creates multiple `StepExecution` instances from one logical work step; a `TaskExecutorPartitionHandler` dispatches each execution to threads in **the same application process**.

| Attribute | Local Partitioning |
| --- | --- |
| Where manager and workers run | Same JVM as the Spring Batch application. |
| Coordination mechanism | `TaskExecutor` (e.g., `ThreadPoolTaskExecutor`). |
| Broker request transport | Not required. |
| Metadata | `JobRepository` manages `JobExecution` and `StepExecution` for partitions. |
| Per-partition data | Dedicated `ExecutionContext`, e.g., `minId` and `maxId`. |
| Resource scaling | Primarily bounded by CPU, heap, threads, connection pools, and I/O of a single JVM/host. |
| Failure recovery | Based on step statuses, checkpoints, and Spring Batch restart mechanics. |

The word **local** describes *where the workers execute*; it does not require the source/target database to reside on the same host. The application can run on one server, read from PostgreSQL, and call a remote API; the partitions are still **local partitioning** because the worker steps execute inside that JVM.

### Distinguishing Three Commonly Confused Mechanisms

- **Multi-threaded step:** A single `StepExecution` uses multiple threads to process chunks of that same step. Reader/writer thread safety and read-ordering semantics must be examined very carefully.
- **Local partitioning:** There are **multiple `StepExecution` instances**, each holding its own `ExecutionContext` and data slice, executed via a task executor within one JVM.
- **Remote partitioning:** The manager sends `StepExecutionRequest` messages to workers in other JVMs/machines (typically over messaging middleware); replies or repository polling support result aggregation. This requires different infrastructure from `TaskExecutorPartitionHandler`.

An application can combine partitioning with other concurrency models, but overall parallelism and resource consumption become much harder to reason about. Only combine them after measuring and verifying component safety.

## 2. Components Collaborating with TaskExecutorPartitionHandler

| Component | Role in a Local Partitioned Step |
| --- | --- |
| `PartitionStep` / manager step | Triggers the splitter, invokes the handler, receives aggregated results. |
| `Partitioner` | Generates a map of partition name → `ExecutionContext` based on keys/ranges/files/tenants. |
| `StepExecutionSplitter` | Creates or looks up `StepExecution` instances per partition, handling framework restart rules. |
| `TaskExecutorPartitionHandler` | Submits worker step execution tasks to the task executor and collects results. |
| `TaskExecutor` | Decides whether tasks run immediately, wait in a queue, or get rejected under overload. |
| Worker `Step` | Runs the tasklet or chunk-oriented reader–processor–writer for each partition. |
| `StepExecutionAggregator` | Aggregates partition statuses and counters into the manager's result. |
| `JobRepository` | Persists `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and checkpoints. |

In local partitioning, the manager typically reuses **the same worker `Step` definition** across many partitions, while each execution pairs with **a distinct `StepExecution`**. If a reader or writer holds state, that state must be scoped per partition rather than shared as a mutable singleton.

### Execution Sequence

```mermaid
sequenceDiagram
    autonumber
    participant J as Job / Manager Step
    participant S as Partitioner + Splitter
    participant R as JobRepository
    participant H as TaskExecutorPartitionHandler
    participant E as TaskExecutor
    participant W as Worker Step (local threads)
    J->>S: Request data split (gridSize)
    S->>R: Create/fetch StepExecution for partitions
    S-->>J: Set of StepExecutions to process
    J->>H: Hand off partitions
    H->>E: Submit execution task per partition
    loop Each task picked up by a worker thread
        E->>W: Run worker Step with dedicated StepExecution
        W->>R: Commit/checkpoint, update metadata
        W-->>H: StepExecution result
    end
    H-->>J: Collection of partition results
    J->>R: Persist aggregated manager/job status
```

Partitions may finish **out of submission order**. One worker reporting `COMPLETED` does not mean the manager is finished: the manager must still wait for all remaining partition results and apply status aggregation rules. When one partition fails, aggregation normally marks the manager step failed unless the application configures custom status handling.

## 3. What Problems Does Local Partitioning Solve Well?

The model shines when data divides into **independent** regions:

| Data Shape | Common Split Strategy | What Must Be Verified |
| --- | --- | --- |
| Large orders table | Non-overlapping ID ranges | Appropriate indexes exist; check whether rows per range are skewed. |
| Daily transactions | By date or time window | Use `[from, to)` bounds and consistent timezones. |
| Files in a directory | One file or file group per partition | File sizes, partially written files, retry behavior. |
| Multi-tenant data | Per tenant or tenant group | Large tenants can become the slowest straggler partition. |
| Object storage | Object list or key prefix ranges | Snapshot the list and prevent duplicates if objects mutate. |

If data requires global ordering or multiple partitions update the same row, splitting can introduce race conditions, lock contention, or wrong business results. No concurrency gain compensates for corrupted data.

Example: processing 4 million transactions overnight. If every record has an independent ID and updates stay within its slice, local partitioning fits well. If every write must update one shared balance under a single lock, adding partitions will likely increase lock wait time instead of speeding up the job.

## 4. Grid Size, Actual Partitions, and Worker Threads

Three numbers are frequently confused:

- `gridSize` (G): parameter passed by the manager as a **hint** to the partitioner.
- `P`: the **actual** number of partitions created. `Partitioner.partition(gridSize)` is not forced to return exactly `G` partitions.
- `T`: the number of tasks the executor can run concurrently at that moment, bounded by thread pool, queue, shared load, and resource capacity.

If the partitioner creates `P` slices and the executor has `T` fixed worker threads:

\[
C_{\mathrm{running}}\leq\min(P,T)
\]

This is an upper bound on **running partition tasks** in the executor. With `gridSize=16` and a fixed 4-thread pool, at most 4 partitions run concurrently while the remaining slices wait if queue space permits.

| Grid Size | Actual Partitions Created | Worker Threads | Max Concurrent Execution for Job |
| ---: | ---: | ---: | ---: |
| 4 | 4 | 8 | 4 |
| 16 | 16 | 4 | 4 |
| 16 | 10 | 6 | 6 |
| 32 | 24 | 8 | 8 |

These figures assume the executor is dedicated to the job, all partitions are ready, and no secondary bottleneck intervenes. A pool shared across multiple jobs may grant fewer workers to any single job.

**Important:** Never default `gridSize` to CPU core count. Split work based on data volume and skew, and size concurrency based on measured CPU, heap, DB, API, transaction, and network capacity.

## 5. Sample Local Partitioning Configuration in Spring Batch 5.x

This example models a PostgreSQL order-processing job that splits IDs `1..1_000_000` into eight partitions. Each partition marks `NEW` rows as `PROCESSED` within its own range.

To keep focus on the local handler, each worker runs **a single SQL UPDATE in one transaction per partition**. This is easy to follow and idempotent for transitioning `NEW → PROCESSED`, but unsuitable for huge partitions needing granular chunking/checkpoints. In production, replace it with a chunk-oriented step using `@StepScope` reader/writer beans when commit size and resource bounds matter.

### 5.1. Range-Based ID Partitioner

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class OrderIdPartitioner implements Partitioner {

    private final long firstId;
    private final long lastId;

    public OrderIdPartitioner(long firstId, long lastId) {
        if (firstId < 1 || lastId < firstId) {
            throw new IllegalArgumentException("ID range is invalid");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = lastId - firstId + 1;
        long width = (total + gridSize - 1L) / gridSize;
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (int i = 0; i < gridSize; i++) {
            long minId = firstId + i * width;
            if (minId > lastId) {
                break;
            }
            long maxId = Math.min(lastId, minId + width - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", minId);
            context.putLong("maxId", maxId);
            partitions.put("partition" + i, context);
        }
        return partitions;
    }
}
```

Each entry corresponds to a partition with a stable name and non-overlapping ID bounds. The code assumes the ID range is small enough to avoid `long` arithmetic overflow. Equal ID ranges do not guarantee equal row counts when IDs have gaps or skewed distributions.

### 5.2. Configuring Executor, Worker Step, Manager Step, and Job

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class LocalOrderBatchConfiguration {

    @Bean
    public Partitioner orderPartitioner() {
        return new OrderIdPartitioner(1L, 1_000_000L);
    }

    @Bean
    public ThreadPoolTaskExecutor localPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("order-part-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        return executor;
    }

    @Bean
    @StepScope
    public Tasklet orderPartitionTasklet(
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId,
            JdbcTemplate jdbcTemplate) {

        return (contribution, chunkContext) -> {
            int updated = jdbcTemplate.update(
                "UPDATE orders SET status = 'PROCESSED' "
                    + "WHERE id BETWEEN ? AND ? AND status = 'NEW'",
                minId,
                maxId);
            contribution.incrementWriteCount(updated);
            return RepeatStatus.FINISHED;
        };
    }

    @Bean
    public Step orderWorkerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("orderPartitionTasklet") Tasklet tasklet) {

        return new StepBuilder("orderWorkerStep", repository)
            .tasklet(tasklet, transactionManager)
            .build();
    }

    @Bean
    public Step orderManagerStep(
            JobRepository repository,
            @Qualifier("orderPartitioner") Partitioner partitioner,
            @Qualifier("orderWorkerStep") Step workerStep,
            @Qualifier("localPartitionExecutor") TaskExecutor executor) {

        return new StepBuilder("orderManagerStep", repository)
            .partitioner("orderWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
    }

    @Bean
    public Job orderProcessingJob(
            JobRepository repository,
            @Qualifier("orderManagerStep") Step managerStep) {

        return new JobBuilder("orderProcessingJob", repository)
            .start(managerStep)
            .build();
    }
}
```

This is a builder-style Spring Batch 5.x application example. Running it requires `spring-batch-core`, Spring JDBC, a configured `JobRepository`, `DataSource`, `JdbcTemplate`, a transaction manager matching that data source, and an actual `orders` table. With Spring Boot, auto-configuration depends on the Boot version and how batch infrastructure is set up.

**Points directly related to the local handler:**

1. `.partitioner("orderWorkerStep", partitioner)` defines the worker step logic and data splitting.
2. `.step(workerStep)` supplies the step executed for each partition.
3. `.gridSize(8)` asks the partitioner to split work around eight slices.
4. `.taskExecutor(executor)` configures parallel local execution via the executor; the builder uses `TaskExecutorPartitionHandler` under the hood.
5. The executor has **four max threads**, so eight partitions run in waves rather than eight workers running simultaneously.
6. `@StepScope` creates a proxy and tasklet bean per `StepExecution`, binding each partition's `minId`/`maxId`.

**Intentional limitation of the example:** A single large SQL UPDATE forms a relatively long transaction that can cause row locks and heavy WAL writes; business data updates and `JobRepository` metadata updates do not necessarily share a single physical transaction if using separate `DataSource`s. For real workloads, design chunks, checkpoints, retries, and idempotency per business requirements, then measure timings and locks before scaling concurrency.

## 6. What Are Threads Doing at Runtime?

Assume eight partitions `partition0` through `partition7` and a four-thread executor:

```text
Spring Batch Application JVM
┌───────────────────────────────────────────────────────┐
│ Manager: orderManagerStep                             │
│  └─ TaskExecutorPartitionHandler                      │
│      ├─ order-part-1: partition0  [running]           │
│      ├─ order-part-2: partition1  [running]           │
│      ├─ order-part-3: partition2  [running]           │
│      ├─ order-part-4: partition3  [running]           │
│      └─ queue: partition4..partition7 [waiting]       │
│                                                       │
│ Each partition has its own StepExecution/Context;     │
│ all workers share CPU, heap, and DB/API resources.    │
└───────────────────────────────────────────────────────┘
```

When `partition2` completes first, its freed worker thread immediately picks up `partition4` without waiting for partitions 0, 1, and 3 to finish. Consequently, smaller partitions often balance load better when data is uneven.

**Do not confuse** `ThreadPoolTaskExecutor`'s queue with a message broker. This queue lives in Java heap memory and does not provide independent durable delivery. If the JVM crashes, queued tasks in memory vanish; recovery must rely on `JobRepository` and restart semantics rather than recovering the old queue.

## 7. Transaction Boundaries and JobRepository in Local Partitioning

A local partitioned step is not one giant transaction spanning the manager and all workers. Each worker step executes under its own transaction policy.

For a **chunk-oriented step**, the typical flow is:

```text
Partition A: read items -> process -> write chunk -> commit -> checkpoint
Partition B: read items -> process -> write chunk -> commit -> checkpoint
Partition C: read items -> process -> write chunk -> rollback/retry -> commit
Manager:     waits for partition results and aggregates status
```

Partitions commit independently. If partition C fails after A and B have already written data successfully, the framework does not automatically roll back what A and B committed. A restart must identify finished vs. unfinished slices via `JobRepository` while ensuring writes are idempotent.

For the SQL tasklet example, a partition's UPDATE uses the worker step's transaction manager. If source/target span multiple data sources or HTTP side effects exist, never assume the whole operation is atomic merely because the tasklet completes without throwing.

| Data Level | Stored Where | Purpose |
| --- | --- | --- |
| `JobExecution` | JobRepository | Lifecycle of one job run. |
| Manager `StepExecution` | JobRepository | Outcome of the coordinating and aggregating step. |
| Partition `StepExecution` | JobRepository | Status, counters, and timestamps of each partition. |
| Partition `ExecutionContext` | JobRepository | Data range, checkpoints, and restart state. |
| Business data | Target DB/file/API | Actual output of processing. |

Safe operations require reconciling **metadata and business data**, especially after incidents or retries.

## 8. Thread Safety: Same JVM Means Potentially Shared Singleton Beans

Partitions have separate `StepExecution` instances, which does not mean every bean in the Spring container is instantiated per partition. If a reader holds a mutable read cursor as a singleton, two workers can mutate shared state concurrently and read duplicate or missing rows.

| Component | Risk in Local Partitioning | Mitigation |
| --- | --- | --- |
| Stateful `ItemReader` | Offset/cursor/page index overwritten across partitions. | Create per-partition readers with `@StepScope`; bind ranges from context. |
| Buffered `ItemWriter` | Two partitions append into a shared mutable buffer. | Scope to step or design thread-safely; enforce target constraints. |
| `ItemProcessor` with mutable cache | Cross-worker data mixing or cache race conditions. | Prefer statelessness; if stateful, isolate or synchronize explicitly. |
| `ExecutionContext` | Checkpointing into the wrong partition. | Each worker updates only its own `StepExecution` context. |
| JDBC connections/sessions | Unsafe connection or session sharing. | Let Spring manage transactions; never share mutable connections. |
| File output | Multiple workers writing the same file, scrambling or losing data. | Write separate per-partition files and merge cleanly, or use a synchronized writer. |

Pattern for a partition-scoped chunk-oriented reader:

```java
@Bean
@StepScope
public ItemReader<Order> orderReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    // Factory implemented by the application.
    // Reader queries strictly within [minId, maxId] and keeps isolated state.
    return buildOrderReader(minId, maxId);
}
```

This illustrates late-binding the range, **not a complete reader implementation**. A real reader needs paging/cursor setup, a deterministic sort key, checkpoints, and handling for data changing mid-job. `@StepScope` isolates instances per partition, but does not make non-transactional I/O safe on retry.

If a worker step also runs multi-threaded inside a partition, each partition introduces nested concurrency. StepExecution scope alone no longer proves a reader is safe when **multiple threads share one StepExecution**; thread safety must be verified at that inner layer too.

## 9. Choosing a Partitioner and Avoiding Duplicate or Missing Records

A solid partitioner satisfies these requirements:

1. **Exact boundaries:** Data ranges must not overlap when every record should be processed once. Example: IDs `[1, 100,000]` and `[100,001, 200,000]`.
2. **Efficient reads:** SQL must leverage index/range scans or partition pruning; avoid having every worker full-scan the same table.
3. **Reasonably balanced load:** Measure actual row counts, byte sizes, or processing cost—not just ID span width.
4. **Stable naming:** Partition names remain consistent and meaningful across restarts.
5. **Appropriate snapshot:** If source data mutates during execution, apply a watermark, snapshot, or explicit late-arrival handling so records are not missed.
6. **Compact checkpoints:** `ExecutionContext` holds bounds and cursors, never lists of millions of records.

Common anti-pattern: splitting 10 million IDs into ten equal intervals when 90% of rows sit in the last interval. Once nine workers finish, one worker grinds alone for ages; adding threads will not help because only one partition remains. Improve the split based on actual distribution.

For mutable sources, if the partitioner queries `MAX(id)` once at job start, that serves as a **high-water mark** for the run; rows arriving afterward are processed in the next run or under an explicit late-arrival policy. Never dynamically "expand" a running worker's range without idempotency controls.

## 10. Pool, Queue, and Limits of a Local Handler

For `ThreadPoolTaskExecutor`, the three core settings are:

- `corePoolSize`: core thread count the executor tries to allocate before queueing.
- `maxPoolSize`: thread expansion ceiling once the queue is full.
- `queueCapacity`: capacity for tasks waiting for a thread.

**Easily misunderstood case:** `corePoolSize=4`, `maxPoolSize=16`, `queueCapacity=100`, and `gridSize=16`. Submitted to an idle pool, typically only **4 workers run**, while 12 tasks sit in the queue; the executor has no trigger to grow to 16 threads. `maxPoolSize` is not the default runtime concurrency.

With a fixed 4-thread pool, queue capacity 4, and 20 partitions, a rapid burst accepts four running tasks + four queued tasks, then **rejects subsequent tasks**. The handler may receive `TaskRejectedException`, failing the manager step. Therefore, size both **pool and queue** together, or establish deliberate backpressure/rejection policies.

For a fixed pool of `T` threads where `P` partitions are submitted almost instantaneously to an unshared executor before any completes, rough required queue capacity is:

\[
Q_{\mathrm{needed}}\gtrsim\max(0,P-T)
\]

This is a conditional estimate, **not** a universal rule for every `TaskExecutor`. Choices like `queueCapacity=0` or `CallerRunsPolicy` change dispatch mechanics and can make the manager thread execute a partition itself. Load-test to observe actual behavior.

A frequent source of production overload is **multiple jobs sharing one pool**. Two jobs with 12 partitions each running concurrently do not each get 8 threads in a pool with `maxPoolSize=8`; they share execution slots and queue capacity.

## 11. Capacity Math and Choosing the Right Concurrency

Suppose a system processes 2.4 million items daily within a **20-minute** batch window. Minimum required throughput is:

\[
R_{\min}=\frac{2,400,000}{20\times60}
=2,000\ \text{items/sec}
\]

One worker sustains 600 items/sec alone. With four workers, if resource contention reduces efficiency to 80%, expected aggregate throughput is:

\[
R_{\mathrm{total}}\approx4\times600\times0.8
=1,920\ \text{items/sec}
\]

Thus four workers fall short of 2,000 items/sec even before split/aggregation, startup, retry, and tail latency. Raising `gridSize` from 4 to 16 while keeping four threads **cannot fix** this throughput gap. Adding workers also only works if CPU, DB, network, source, and target still have headroom.

If the target caps out at 2,100 items/sec steadily, even jumping to eight workers will not leave healthy margin. Optimize business logic/SQL, shrink input volume, or widen the batch window.

### Ideal Time Model for Equal-Length Partitions

With `P` partitions, `T` threads, and each partition taking `t` seconds independently:

\[
D_{\mathrm{ideal}}\approx
\left\lceil\frac{P}{T}\right\rceil t
\]

For instance, 8 partitions taking 5 minutes each on a 4-thread executor ≈ 10 minutes, **provided** they truly run in parallel without contention. This ignores startup, scheduling, commits, GC, query locks, row skew, and status aggregation time.

For unequal durations, the lower bound is:

\[
D\geq
\max\left(\frac{\sum_{i=1}^{P}t_i}{T},\ \max_i t_i\right)
\]

The `\max_i t_i` term shows why a single "long-tail" partition can dictate total job duration.

## 12. How to Monitor Local Partitioning

A local partitioning job needs visibility across manager, partitions, and executor:

| Layer | Key Metrics | Explanation |
| --- | --- | --- |
| Manager `JobExecution`/`StepExecution` | `BatchStatus`, start/end times, duration | Is the job still running, completed, or failed? |
| Worker `StepExecution` | `readCount`, `writeCount`, `commitCount`, skips, rollbacks | Which partition is slow or failing? |
| `ThreadPoolTaskExecutor` | Active thread count, pool size, queue size, rejections | Are enough workers picking up partitions? |
| JVM | CPU, heap, GC, thread dumps | Are workers CPU-bound, GC-bound, or lock-waiting? |
| Source/Target DB | CPU, IOPS, query P95, pool pending, locks | Did higher concurrency saturate the DB? |
| Business data | Total completed records, duplicates, watermark timestamp | Is the output accurate and complete? |

Example SQL to inspect Spring Batch metadata (adjust schema/table prefix per application):

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Partitions typically carry step names suffixed with the partition name, depending on framework configuration. Examining counters/durations per `StepExecution` exposes skewed partitions. This SQL **cannot** directly measure queue depth; observe `TaskExecutor` at runtime.

Per-worker logging can include `jobExecutionId`, `stepExecutionId`, partition name, ID range, and duration. When logs from multiple threads interleave, these IDs correlate events cleanly by partition. Avoid logging the entire `ExecutionContext` if it holds sensitive fields.

## 13. Failure Analysis: If One Partition Fails, What Happens to the Others?

Each partition has its own lifecycle. If one partition fails, others may currently be `STARTED`, already `COMPLETED`, or not yet assigned a thread. Never assume all partitions automatically roll back just because one failed.

Common scenarios:

| Scenario | Observable Behavior | How to Handle |
| --- | --- | --- |
| Worker throws an exception | Partition `StepExecution` becomes `FAILED`; manager aggregates failure. | Check root exception, committed chunks, and restart conditions. |
| Worker waits on DB lock | Metadata stays `STARTED` with stagnant counters. | Inspect thread dumps, DB locks, and transaction durations. |
| Executor rejects tasks | Some partitions never start; manager fails on dispatch. | Check queue/pool limits, concurrent jobs, and exceptions. |
| JVM dies | In-memory queued/in-flight tasks vanish; metadata may remain `STARTED`. | Confirm old workers stopped, inspect DB, and run safe recovery. |
| Writer finishes but metadata fails to commit | Target data changed while repository reports incomplete. | Requires idempotency, reconciliation, and reliable checkpoints. |
| One partition runs very slowly | Other partitions finish while manager keeps waiting. | Measure data skew, query plans, and resource contention. |

### Retry and Restart Do Not Automatically Mean "Re-Run Everything"

If a partition fails after committing several chunks, a valid restart of the same `JobInstance` normally relies on `JobRepository` and `StepExecution` statuses to determine what must re-run. Exact behavior depends on step configuration, the partitioner, `ExecutionContext`, and reader/writer restart support.

**Never arbitrarily change partition names or data boundaries on restart.** If partition 3 handled IDs 300,001–400,000 on run one, but changing `gridSize` makes the same partition name map to different IDs, old checkpoints and status no longer match the new data.

Consider idempotency carefully: the SQL example above uses `WHERE status='NEW'` so reruns skip already-`PROCESSED` orders; for operations like adding balances, sending emails, or charging payments, you need business keys, unique constraints, or explicit compensation logic.

### Do Not Edit Metadata Directly to "Unblock" a Job

After a crash, an execution may remain `STARTED` in `JobRepository`. Never manually update metadata tables to `FAILED` via SQL just to force a rerun. First verify the old process truly stopped, inspect target data, and follow the recovery procedure for your Spring Batch version. Otherwise, a new execution may overlap with an active lingering worker.

## 14. When Is a Local Handler Better Than Remote Partitioning?

| Criterion | Local `TaskExecutorPartitionHandler` | Remote Partitioning |
| --- | --- | --- |
| Worker location | Same JVM as manager. | Multiple JVMs/hosts, potentially across many instances. |
| Dispatch mechanism | In-process executor and queue. | Broker/messaging adapter or distributed orchestration model. |
| Initial infrastructure | Simpler; no broker required for partitioning. | Requires request/reply transport or repository polling and worker deployments. |
| Scaling ceiling | CPU, memory, and resources of a single host/JVM. | Can add worker instances; still bounded by shared DB/target. |
| Error tracing | Thread dumps, logs, and metrics centralized in one JVM. | Requires cross-process correlation plus broker/worker monitoring. |
| Manager host fault tolerance | Workers are affected too since they share the JVM. | Workers may continue running if manager fails; recovery requires careful coordination. |
| Concurrency control | `TaskExecutor` pool/queue. | Worker instance/consumer counts and per-worker concurrency limits. |

**Choose local when** a single machine has sufficient capacity, partitions are independent, you want simpler configuration, and distributed orchestration complexity is unwarranted. Choose remote when a single JVM genuinely hits resource limits and the workload can span multiple hosts **while** source and target systems sustain higher concurrency.

There is no fixed record-count threshold like "over 10 million requires remote." If the bottleneck is a single shared source database, moving workers from local to remote will not boost throughput and only adds messaging overhead.

## 15. Tuning Workflow for Stable Local Partitioning

Experiments must keep the dataset and load conditions comparable while varying one parameter at a time. Example matrix:

| Run | gridSize | Executor Fixed Threads | Question |
| --- | ---: | ---: | --- |
| A | 1 | 1 | Single-worker baseline: throughput, CPU, DB, GC. |
| B | 4 | 4 | How much do four partitions cut duration and raise throughput? |
| C | 8 | 4 | Does finer splitting shrink stragglers? What is the metadata cost? |
| D | 8 | 8 | Do more threads help, or do DB/API saturate? |
| E | 16 | 8 | Does higher granularity trim tail latency or mostly add overhead? |

Measure at minimum:

- **End-to-end job duration**, not just reader speed.
- **Effective throughput:** items/s, bytes/s, commits/s, and target output verification.
- **Distribution:** P50/P95/max partition durations, row/byte skew.
- **JVM/executor:** active threads, queue depth, CPU, heap/GC, context switching.
- **Source/target:** query latency, connection wait, DB locks, I/O, API rate limits.
- **Correctness:** skips, rollbacks, retries, post-restart accuracy, and duplicates.

A clear sign you have hit a limit is adding threads while duration barely moves and DB locks, connection waits, or GC spike. At that point, optimize SQL, partition keys, chunk size, connection lifecycles, or reduce input volume instead of adding more threads.

## 16. Practice Scenario: Slow Local Partitioning

A job has **960,000 items**. The partitioner creates 12 equal partitions; the executor has a fixed 4-thread pool and queue capacity 16. Each worker sustains 400 items/sec without contention; initialization and aggregation overhead is 2 minutes.

**Question 1:** How many items are in each partition?

\[
N_{\mathrm{partition}}=\frac{960,000}{12}=80,000\ \text{items}
\]

**Question 2:** What is the ideal duration per partition and for the entire job?

\[
t_{\mathrm{partition}}=\frac{80,000}{400}
=200\ \text{seconds}
\]

Four threads run three assumed "waves":

\[
D_{\mathrm{work}}=3\times200=600\ \text{seconds}=10\ \text{minutes}
\]

Adding 2 minutes of overhead gives roughly **12 minutes** total.

**Question 3:** If `gridSize` increases to 24 while keeping four threads and each worker still hits 400 items/sec, does the ideal time change?

Each partition shrinks to 40,000 items (100 seconds), requiring six waves on four workers: still roughly **600 seconds of work**. Actual total depends on overhead, skew, and DB contention.

**Question 4:** If the pool increases to eight threads but the database only sustains 2,000 items/sec total, can you achieve the ideal 3,200 items/sec?

No. Processing takes at least:

\[
D_{\mathrm{DB}}\ge \frac{960,000}{2,000}
=480\ \text{seconds}
\]

End-to-end time must still add initialization, aggregation, and other bottlenecks. Actual duration may be even slower due to DB transactions and locks.

**Question 5:** If one partition repeatedly rolls back, should you add threads or investigate the cause?

Inspect the exception, locks, connection limits, specific input rows, and whether writes are idempotent. Adding threads under existing contention usually worsens retries and wait times.

## 17. Checklist Before Deploying Local TaskExecutorPartitionHandler to Production

- [ ] Workload splits into independent partitions with clear data boundaries.
- [ ] Partitioner deliberately honors `gridSize`; partition names and ranges stay stable on restart.
- [ ] Worker step configures reader/processor/writer or tasklet scoped properly to `ExecutionContext`.
- [ ] Stateful beans are isolated via `@StepScope` or carry explicit thread-safety guarantees.
- [ ] `TaskExecutor` has core/max bounds, queue capacity, and rejection policies sized for submitted tasks.
- [ ] JDBC pool, DB/API, and CPU/heap retain headroom when partitions run concurrently.
- [ ] Transactions, chunks/checkpoints, and writer idempotency are verified across retries and restarts.
- [ ] `JobRepository` is stably configured with sufficient capacity for multi-partition metadata.
- [ ] Metrics cover manager, partitions, executor, and target systems; load-tested on representative data.
- [ ] Practiced partition failure, JVM crash, timeout, and restart scenarios to verify zero duplicates or omissions.
- [ ] Know when local hits its limit and requires evaluating remote partitioning instead of endlessly adding threads.

## 18. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local/remote partitioning, manager–worker, builder examples.
- [TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): handler executing partitions via `TaskExecutor`.
- [Partitioner API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract.
- [Spring Batch — Late Binding and Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): binding parameters by `StepExecution` and `ExecutionContext`.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executor types and thread pool configuration.
- [ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max, queue, active threads, and monitoring.

> **Key takeaway:** `TaskExecutorPartitionHandler` executes partitions **within the same JVM**; each partition has its own `StepExecution` and `ExecutionContext`, while threads, heap, and connection pools are shared resources. Scalability depends on how data is partitioned, pool/queue sizing, thread safety, transactions/restarts, and measured source–target throughput. Start locally when a single host has sufficient resources, and move to remote only once you identify a concrete resource ceiling to overcome.
