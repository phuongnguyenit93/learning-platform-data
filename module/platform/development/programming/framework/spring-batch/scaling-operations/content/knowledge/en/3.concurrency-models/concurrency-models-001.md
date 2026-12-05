# TaskExecutor in Spring Batch

## 1. Why understand TaskExecutor when scaling Spring Batch?

A typical Spring Batch job processes its steps (`Step`) sequentially; with a **chunk-oriented step**, a single thread reads a group of records, processes them, writes the results, and commits. This model is easy to reason about, but it may underutilize CPU or spend a lot of time waiting on I/O (databases, files, HTTP).

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data workloads using multiple threads, parallel steps, partitioning, or distributed processing, while measuring bottlenecks and preserving correctness across retries and restarts. **`TaskExecutor` is a foundational mechanism for distributing concurrent work within *a single JVM*.** It is useful, but simply adding an executor does not guarantee that a job will run faster or more safely.

For example, a step loading 2 million transactions has to call a data normalization service. If most of each transaction's time is spent waiting on I/O, running several chunks concurrently can increase throughput. Conversely, if all chunks are waiting on the same locked table or on an exhausted connection pool, increasing the thread count can slow down the entire job.

After this lesson, you should be able to:

- Distinguish **TaskExecutor**, **thread pool**, **multi-threaded step**, **parallel steps**, and **partitioning**.
- Configure a resource-bounded executor and know exactly where it is attached.
- Identify risks involving `ItemReader`, `ItemProcessor`, `ItemWriter`, `ItemStream`, and restart state.
- Evaluate throughput, contention, connection pools, memory, and correctness before increasing concurrency.
- Choose a processing approach suited to the workload and operational requirements.

## 2. What is TaskExecutor?

`org.springframework.core.task.TaskExecutor` is Spring's abstraction for executing a `Runnable`. Code that submits work to an executor does not necessarily decide whether it runs on the current thread or another thread. **How the executor is configured** determines that behavior.

```java
public interface TaskExecutor extends Executor {
    void execute(Runnable task);
}
```

Some common options:

| Implementation | Characteristics | When to consider |
| --- | --- | --- |
| `SyncTaskExecutor` | Runs tasks immediately on the calling thread; creates no real parallelism. | Baseline comparison for debugging or verifying sequential behavior. |
| `SimpleAsyncTaskExecutor` | Creates a thread per task execution, not a traditional reusable thread pool. | Small experiments; must configure a concurrency limit if used in practice. |
| `ThreadPoolTaskExecutor` | Manages a pool with core size, max size, and a queue. | Common choice when you want to bound parallelism within a single JVM. |
| `VirtualThreadTaskExecutor` | Uses virtual threads on supported Java/Spring versions. | I/O-bound tasks; still must bound external resources such as DB, HTTP, and memory. |

`TaskExecutor` is **not** a message queue system, distributed scheduler, or data partitioning mechanism. It only provides a way to run tasks. *Spring Batch* is the component that decides which chunk, flow, job launch, or partition that task belongs to.

### Distinguishing the four attachment points

| Attachment point | Unit of concurrency | State scope | Key considerations |
| --- | --- | --- | --- |
| `StepBuilder.taskExecutor(...)` | Multiple chunks of **the same step** | One `StepExecution`; step components are typically shared | Thread safety of reader/writer and checkpoints. |
| `FlowBuilder`/job `.split(taskExecutor)` | Multiple **independent flows/steps** | Separate `StepExecution` per step | Data dependencies, ordering, and resource contention between steps. |
| `TaskExecutorPartitionHandler` | Multiple **worker step partitions** within one JVM | Each partition has its own `StepExecution` and `ExecutionContext` | Non-overlapping data splitting and per-partition retry/restart management. |
| `TaskExecutorJobLauncher` | Launching jobs asynchronously | Each job still uses its own step configuration | Returns control early to the caller; **does not make chunks parallel by itself**. |

A job can combine these mechanisms, but each new layer of concurrency increases resource consumption and the number of failure scenarios that must be controlled.

## 3. Multi-threaded step: how does TaskExecutor process chunks?

In chunk-oriented processing, the data flow typically passes through three roles:

1. `ItemReader<T>` retrieves an input item.
2. `ItemProcessor<T, R>` transforms or filters an item (`null` can indicate a filtered item).
3. `ItemWriter<R>` writes the group of results within the chunk's transaction boundary.

When a `TaskExecutor` is configured for a step, Spring Batch can execute chunk processing work on different threads. **Chunks may complete and commit out of the expected read order**. This is a more important semantic change than merely increasing speed.

```text
                       Step: importTransactions
                                  |
                       TaskExecutor (pool = 4)
                                  |
                  +---------------+---------------+
                  |               |               |
             worker-1        worker-2         worker-3 ...
                  |               |               |
              chunk A         chunk B          chunk C
                  |               |               |
             read/process     read/process      read/process
               /write           /write            /write
                  |               |               |
                Tx A            Tx B             Tx C

       ItemReader / ItemProcessor / ItemWriter may be shared objects.
       Commits A, B, C do not necessarily occur in alphabetical order.
```

Here, each chunk typically has its own transaction. When chunk B fails, the results of chunk A that have already committed are not automatically rolled back. Therefore, parallel processing does not create a single large transaction spanning the entire step.

### Java configuration example

The following example illustrates the **Spring Batch 5.x** API style using Java config. `InputRow`, `OutputRow`, and the three reader/processor/writer components are application-provided types and beans; using an executor **assumes upfront** that these components are safe in a multi-threaded environment.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BatchConcurrencyConfig {

    @Bean
    public ThreadPoolTaskExecutor batchChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(12);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step importTransactionsStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InputRow> reader,
            ItemProcessor<InputRow, OutputRow> processor,
            ItemWriter<OutputRow> writer,
            @Qualifier("batchChunkExecutor") TaskExecutor executor) {

        return new StepBuilder("importTransactionsStep", jobRepository)
                .<InputRow, OutputRow>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(executor)
                .build();
    }
}
```

In this example:

- `chunk(100, transactionManager)` sets a target of processing 100 items per commit (under normal conditions, without special filtering/skipping).
- `corePoolSize = maxPoolSize = 4` limits the thread pool to four concurrent workers; a queue capacity of 12 tasks **does not equate to 12 additional threads**.
- `threadNamePrefix` helps correlate logs, traces, and thread dumps with batch work.
- `.taskExecutor(executor)` is the line that enables multi-threaded processing on this step. Merely declaring a `ThreadPoolTaskExecutor` bean does not make any step run in parallel.

**Do not copy this configuration into production without verifying the thread safety of your reader/writer.** In particular, a `FlatFileItemReader` or cursor reader with a mutable read position over time generally must not be accessed concurrently by multiple threads unconditionally.

### Why do queue, pool size, and backpressure need to be sized together?

With `ThreadPoolTaskExecutor`, new threads are typically created up to `corePoolSize`; after that, tasks are placed into the queue; only when the queue is full does the pool have the opportunity to scale up toward `maxPoolSize`. Therefore, a configuration like `core=4`, `max=16`, `queue=10_000` can keep most tasks waiting in the queue and rarely reach 16 workers for a short job.

A bounded queue helps prevent unbounded work accumulation, but when both the pool and the queue are full, the executor may **reject** tasks. The rejection policy is an operational decision: fail fast to surface overload, or use an appropriate mechanism to throttle the caller. You should not configure a huge queue merely to hide that downstream is already overloaded.

In modern Spring Batch versions, you should not rely on the legacy `throttleLimit` setting as a long-term concurrency-limiting mechanism; this property was deprecated in Spring Batch 5.0. Manage resources through an appropriate executor and check the actual API of the version in use.

## 4. Thread safety: the hardest part is not the executor

When multiple chunks run concurrently, Spring Batch does not automatically make every `ItemReader`, `ItemProcessor`, `ItemWriter`, or their collaborators thread-safe. Even if a bean is declared `@StepScope`, it is bound to the **StepExecution**, and does not by default create a separate instance for **each thread** in a multi-threaded step.

| Component | Typical risk | Mitigation |
| --- | --- | --- |
| Cursor-based or file-based reader | Multiple threads mutate the same read position; items may be skipped or read twice. | Consider a synchronized reader wrapper, or better yet split the input into independent partitions. |
| Reader with `ExecutionContext` and `ItemStream` | Saved checkpoint state may not reflect chunk completion order. | Review the restart contract; test mid-run failures, and prefer partitioning when exact restart is required. |
| Processor with counters, caches, or mutable fields | Data races; results depend on execution order and timing. | Write stateless processors; keep variables local or use thread-safe concurrent structures when truly needed. |
| Writer buffering or batching with internal state | Lost updates, records mixed across chunks. | Use a stateless writer or proper synchronization; isolate state per partition/transaction. |
| Supporting services, HTTP clients, sessions | Non-thread-safe clients or low connection limits. | Check library contracts; bound concurrency and timeouts. |
| Database | Lock contention, deadlocks, long-running transactions, connection exhaustion. | Reduce lock footprint, add proper indexes, enforce consistent update ordering, and measure pool and lock wait times. |

### Does synchronizing the reader solve everything?

Spring Batch provides wrappers such as `SynchronizedItemStreamReader` to synchronize `read()` calls around a delegate reader. This wrapper can reduce races on the read operation, but it **does not guarantee that the entire pipeline and checkpoint can restart accurately**. It also serializes reading: if the reader is the main bottleneck, adding more workers may not increase throughput.

If a file must be read in strict order, every record must be written exactly once, and the job needs to restart from any position, consider **partitioning the file/range into independent regions**, or keeping reads sequential and moving parallelizable work to a suitable architecture. Do not attach `.taskExecutor(...)` before identifying data invariants.

A pure processor (pure function) is usually easy to parallelize:

```java
// Does not hold mutable fields shared across invocations.
public OutputRow process(InputRow row) {
    return new OutputRow(row.id(), normalize(row.value()));
}
```

Conversely, operations like `currentId++` on a shared field or accumulating into an unsynchronized `ArrayList` can lead to lost updates and nondeterministic results.

## 5. Transactions, retry, skip, and restart in concurrent processing

### Transactions and completion order

Each chunk worker can commit or roll back independently. Suppose chunks A, B, and C run at the same time:

```text
Time 1: A starts, B starts, C starts
Time 2: C commits
Time 3: A commits
Time 4: B rolls back due to timeout
Time 5: B is retried according to the step policy
```

Consequence: if the writer needs to update a sequential balance or depends on the result of the previous chunk, that processing logic is **not independent enough** to run multi-threaded in this way. You must redesign the algorithm, apply appropriate locking, or partition the workload so chunks do not contend on the same keys.

### Retry/skip does not mean exactly-once processing

`retry` allows re-attempting transient failures; `skip` allows bypassing items according to a declared policy. However, when a worker has already sent an HTTP request or published a message and then rolls back the database transaction, the external side effect **may have already occurred**. A retry risks sending it again.

To design safely:

1. Identify the **idempotency unit** (for example `transactionId` + data version) and enforce a unique constraint or deduplication mechanism at the destination.
2. Place transaction boundaries appropriately, avoiding mixing non-rollbackable side effects into database ACID assumptions.
3. When events must be sent after commit, consider a transactional outbox or a publishing workflow capable of safe retries.
4. Measure retry counts, skips, deadlocks, and timeouts; bound retries to prevent a failing service from causing uncontrolled load amplification.

### Restart and state persistence

Spring Batch manages metadata via `JobRepository`, including `JobExecution`, `StepExecution`, and `ExecutionContext`. When restarting an eligible job instance, the framework relies on saved state to determine remaining work. However, **metadata cannot fix a non-thread-safe reader, an inconsistent checkpoint, or a non-idempotent writer**.

Before accepting concurrent execution, test at least three scenarios empirically: stopping mid-run after some chunks have committed; triggering retryable errors while other chunks are still running; and restarting the same job instance after failure. Verify using **actual business key sets**, not just `COMPLETED` status.

Setting `saveState(false)` on a reader can be appropriate when you *intentionally accept not recovering from the reader's checkpoint*, but that **does not make the entire step restart-safe**. If accurate per-range recovery is required, partitioning with per-partition state generally provides an easier-to-verify model.

## 6. When to use TaskExecutor for parallel steps?

If a job has two independent steps, such as `loadCustomers` and `loadProducts`, they can run concurrently in **two flows** using `split`. This is a different level of parallelism from running multiple chunks of a single step.

```text
                            Job
                             |
                        split(executor)
                          /       \
                Flow customers   Flow products
                      |               |
                Step load       Step load
                customers       products
                          \       /
                       join / end
```

An illustrative configuration (Spring Batch 5.x):

```java
@Bean
public Job parallelLoadJob(
        JobRepository jobRepository,
        Flow customersFlow,
        Flow productsFlow,
        @Qualifier("batchChunkExecutor") TaskExecutor executor) {

    return new JobBuilder("parallelLoadJob", jobRepository)
            .start(customersFlow)
            .split(executor)
            .add(productsFlow)
            .end()
            .build();
}
```

In this snippet, two flows are defined independently and the executor provides threads to run them. The prerequisite is that neither flow requires unfinished results from the other. If both flows modify the same key set or share the same connection limits, contention must still be evaluated even when each step's code is thread-safe in isolation.

**Do not use `split` to parallelize two steps with a data dependency**, such as `importOrders` needing to finish before `calculateOrderTotals`. They must have an explicit ordering or synchronization point.

## 7. TaskExecutor in local partitioning

Partitioning allows splitting input into disjoint parts, for example by ID range, transaction date, or shard. A `Partitioner` produces multiple `ExecutionContext` instances; each worker step uses its partition's metadata to read only the data slice it owns. When running workers within **the same JVM**, you can use `TaskExecutorPartitionHandler`.

```text
                   Manager step
                        |
                Partitioner splits ranges
                        |
             TaskExecutorPartitionHandler
                  /      |      \
              P0        P1       P2 ...
           ID 1..999 1000..1999 2000..2999
              |         |        |
         workerStep workerStep workerStep
         (context0) (context1) (context2)
```

The key difference: each partition has its own `StepExecution` and `ExecutionContext`, allowing the reader to receive a fixed range; with properly designed `@StepScope` beans, per-partition state is also easier to isolate. Still, incorrect range splitting can cause duplicate or missing records even when the executor works properly.

Handler configuration example:

```java
@Bean
public TaskExecutorPartitionHandler localPartitionHandler(
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("batchChunkExecutor") TaskExecutor executor) {

    TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(8);
    return handler;
}
```

`gridSize(8)` is a hint for how many partitions/tasks to organize; **it does not guarantee eight workers running simultaneously**: the executor, database, and host capacity still limit actual execution. The manager step also needs a `Partitioner` that generates partition keys and non-overlapping `ExecutionContext` entries, along with the corresponding step builder configuration.

If workers need to run across multiple machines, a local `TaskExecutor` does not send tasks over the network on its own. In that case, you must consider **remote partitioning** or **remote chunking** with messaging, worker deployment mechanisms, monitoring, and failed-message handling. That is an architectural choice, not just changing `poolSize`.

## 8. Choosing a concurrency model for real-world workloads

| Situation | Reasonable starting point | Reason |
| --- | --- | --- |
| Independent chunks, thread-safe components, slow I/O processing | Multi-threaded step with a bounded pool | Minimal architectural change; increases thread utilization within a step. |
| Two or more mutually independent steps | Parallel steps/flows with `split` | Avoids forcing independent steps to share a single reader. |
| Data splittable by ID/date/shard with clear restart needs | Local partitioning | Read ranges and per-partition state are much clearer. |
| Workload exceeds one JVM's resources, requiring independent workers | Remote partitioning/chunking | Scales across multiple processes/hosts, trading off coordination and operational overhead. |
| Tasks requiring global ordering or sharing a mutable cursor | Stay sequential or redesign data splitting | Multi-threading can break correctness. |
| Bottleneck is DB locks, connection pool, or downstream rate limits | Optimize the bottleneck first | Adding threads only increases contention and pressure on the target service. |

A system can combine *parallel steps* for independent sources while each step uses *partitioning*. However, total potential concurrency multiplies across layers. For example, three flows each running four partitions can generate pressure from around 12 concurrent workers before even accounting for retries and other jobs. You need an **overall resource budget**, avoiding per-step tuning without looking at the whole system.

## 9. Measuring bottlenecks and tuning the thread pool

### Metrics to watch

| Measurement group | Example metrics | Question to answer |
| --- | --- | --- |
| Batch progress | Items/sec, chunks/min, total step/job duration | Does speed actually increase when adding workers? |
| Latency | P50/P95/P99 of read, process, write, commit | Which phase starts slowing down under load? |
| Executor | Active threads, pool size, queue depth, rejected tasks | Is the pool busy or just queuing? |
| JVM | CPU, heap, GC pauses, thread count | Are we spending excessive CPU/memory on concurrency? |
| Database | Connection checkout wait, active connections, lock wait, deadlocks | Has a DB resource become the new bottleneck? |
| External services | HTTP latency, timeouts, 429/503, retry rate | Is downstream rate-limiting requests or getting overloaded? |
| Correctness and stability | Duplicate/missing business keys, skip/retry counts, restart outcome | Does the speedup preserve business results? |

Establish a baseline with a sequential configuration while keeping data and infrastructure constant. Then increase concurrency gradually (such as 1 → 2 → 4 → 8) and measure the same metric set. Change only one main variable at a time, such as worker count or chunk size, to make causality clear.

Theoretically, speedup and worker efficiency can be written as:

\[
S(N) = \frac{T(1)}{T(N)}, \qquad E(N) = \frac{S(N)}{N}
\]

Here `T(1)` is the runtime with one worker and `T(N)` is the runtime with `N` workers. As a *hypothetical* example, if a step takes 40 minutes with one worker and 14 minutes with four workers, the speedup is approximately `2.86×` and efficiency is around `71%`—not `4×` because sequential overhead and contention remain.

Amdahl's law reminds us that the non-parallelizable portion caps maximum speedup:

\[
S(N) \leq \frac{1}{(1-p) + \frac{p}{N}}
\]

Where `p` is the fraction of time that can be parallelized. This is a thinking tool, **not a substitute for benchmarking**, because real systems also experience contention, queueing, caching effects, GC, and I/O limits.

### How to choose an initial configuration

Suppose a step processes data from PostgreSQL and calls an API:

1. **Check the bottleneck first:** if CPU is only 20% while HTTP latency is high, concurrency may help; if database connection checkout waits are long, adding more workers usually does not help.
2. **Start with a small pool:** for instance 2–4 workers per instance, then measure. Do not treat CPU core count as the sole answer for I/O-bound workloads.
3. **Budget connections:** the DB pool must accommodate concurrent transactions alongside other application threads; do not allocate the entire database `maximumPoolSize` to a single batch job.
4. **Bound queued tasks:** queue size and overload handling must be chosen deliberately. Test failure modes when downstream is slow or the executor saturates.
5. **Review chunk size:** large chunks increase items held in memory and transaction hold time; overly small chunks increase commit frequency and overhead. Choose based on measurements.
6. **Maintain a shared budget:** sum load across parallel steps, partitions, other job instances, and application requests.

A useful rough estimate for transient item memory alone is:

```text
memory for in-flight items ≈ active chunks
                           × items/chunk
                           × average size/item
```

This is only an approximation for chunk data, excluding reader/writer buffers, queues, caches, metadata, processing outputs, and JVM overhead. Increasing concurrency and chunk size at the same time can cause heap usage to grow very quickly.

## 10. Common mistakes when applying TaskExecutor

**Mistake 1 — Declaring an executor without attaching it to a step.** A `ThreadPoolTaskExecutor` bean by itself does not change execution threading. You must specify where it is used: `.taskExecutor(...)`, `.split(...)`, a partition handler, or a job launcher.

**Mistake 2 — Letting multiple threads share a reader with a mutable cursor.** Reads may skip positions, miss records, or corrupt restart state. Read the implementation's thread-safety documentation, benchmark, and test failure/restart; usually you should partition the input.

**Mistake 3 — Assuming `@StepScope` means `@ThreadScope`.** Within the same multi-threaded step, threads can still share beans belonging to a single `StepExecution`. If state isolation is needed, design partitions with separate `StepExecution` instances.

**Mistake 4 — Increasing max pool size while throughput stays flat.** Long queues, DB locks, or HTTP limits may be the cause. Inspect active threads, queue depth, and connection wait time before adding workers.

**Mistake 5 — Assuming item and commit ordering are preserved.** Multiple concurrent chunks do not guarantee ordering. Use business keys, design commutative/independent processing, or move order-sensitive phases to a sequential step.

**Mistake 6 — Job reports completion while data has duplicates or gaps.** Checking `BatchStatus` alone is insufficient. Reconcile counts, uniqueness, totals/hashes, and input/output business keys.

**Mistake 7 — Retries cause duplicate side effects.** HTTP requests, emails, or events may have already been sent before rollback. Use idempotency keys, outbox/dedup mechanisms, and deliberate failure testing.

## 11. Practice scenario: scaling a transaction import step

**Context:** every night the system imports 1.5 million transactions, validates formats, enriches them via an API, and writes them to a DB. The goal is to reduce batch duration while still allowing restarts after failures.

**Experiment design:**

1. Run a sequential baseline, recording read duration, API call duration, DB write duration, commit time, and total unique transaction IDs.
2. Confirm the processor is stateless and the writer is idempotent by transaction ID. Check whether the current reader supports concurrent reads and restart.
3. If the reader is not thread-safe, prefer partitioning by ID range or date group with worker steps that have isolated state, rather than sharing a cursor.
4. Start with four workers and chunk size 100; ensure DB/API have sufficient capacity, and logging shows partition/chunk and thread names.
5. Run the same dataset at concurrency 1, 2, 4, 8; compare elapsed time, connection wait, HTTP 429s, heap usage, retry errors, and unique key count.
6. Inject a failure mid-run after some chunks have committed; restart and reconcile transaction ID counts, monetary totals, and final statuses.
7. Keep the configuration that achieves good throughput with sufficient resource headroom; document conditions for reducing parallelism or pausing the job when downstream is overloaded.

**Acceptance criteria** must include business correctness (no missing/duplicate records outside policy), successful restart, controlled error rates, and measurable runtime improvement. A fast run that fails data reconciliation does not meet requirements.

## 12. Production readiness checklist

- [ ] Clearly identified whether the executor serves chunks, flows, partitions, or the job launcher.
- [ ] Identified which reader, processor, writer, and collaborators are shared across threads; verified thread safety.
- [ ] Not relying on chunk/commit order where the business logic does not guarantee it.
- [ ] Explicit strategy for checkpoints, retries, skips, restarts, and out-of-transaction side effects.
- [ ] Executor bounded on concurrency, queue capacity, and overload handling; monitoring active threads/rejections.
- [ ] Evaluated DB connection pool, locks, downstream rate limits, CPU, heap, and concurrently running jobs.
- [ ] Benchmarked with representative data and reconciled duplicate/missing keys in both normal and restart runs.
- [ ] Logs, metrics, and operational runbooks in place to diagnose slow steps, failures, or executor saturation.

## 13. Key takeaways

`TaskExecutor` is a tool for executing tasks concurrently **inside the Spring process**. In Spring Batch, its value depends on where it is attached: multi-threaded chunk step, parallel flow, local partition handler, or asynchronous job launcher. Choosing the right executor only addresses thread allocation; actual scalability depends on data splitting, thread safety, transactions, checkpoint/restart behavior, and resource limits.

Start by measuring bottlenecks and identifying data invariants, then pick the simplest model that meets both throughput **and** reliability. For large workloads, data independence across slices and failure recoverability usually matter more than maximizing thread count.
