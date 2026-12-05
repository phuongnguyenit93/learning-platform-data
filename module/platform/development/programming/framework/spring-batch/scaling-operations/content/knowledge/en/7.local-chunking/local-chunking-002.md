# ChunkTaskExecutorItemWriter in Spring Batch: Executing Chunks Concurrently in One JVM

## 1. Problem to Solve

Suppose a Spring Batch job reads 3 million order records to update a reporting table. The reader fetches data quickly, whereas processing and writing each batch consumes substantial CPU and I/O time. A sequential step processes only one chunk at a time, so additional CPU cores or write capacity may remain idle.

If the application runs on a multi-core JVM, **local chunking** lets you dispatch multiple chunks to worker threads and process them concurrently **within the same process**. Spring Batch introduced this mechanism in version **6.0** via the `ChunkTaskExecutorItemWriter<T>` class.

This lesson focuses on that class: how it hands chunks off to other threads, records results, connects to `ChunkProcessor`, configures inside a `Step`, and the critical responsibilities the framework **does not handle automatically** for your application.

After completing this lesson, you will be able to:

- Describe the flow reader → `ChunkTaskExecutorItemWriter` → worker `ChunkProcessor` → `afterStep`.
- Distinguish local chunking from multi-threaded steps, parallel steps, local partitioning, and remote chunking.
- Write Java configuration for Spring Batch 6.1 and recognize package changes relative to 6.0.
- Manage per-chunk transactions, error handling, and `StepContribution` updates.
- Identify requirements for thread safety, memory, connection pools, restarts, and idempotency.
- Measure whether local chunking actually improves throughput given real resource constraints.

## 2. How Does Local Chunking Differ from a Multi-Threaded Step?

In a Spring Batch 6 **multi-threaded step** using `step.taskExecutor(...)`, `ItemProcessor` can run across worker threads, while reading and writing items remain sequential on the step's main thread. Therefore, if the **writer** is the bottleneck, adding processor threads will not fully solve the problem.

With **local chunking**, the coordinating thread reads and builds chunks, then hands each chunk to `ChunkTaskExecutorItemWriter`. This specialized writer does not write items directly to the target. Instead, it **submits a task to process the entire chunk** to a `TaskExecutor`, where a `ChunkProcessor` processes and writes the data.

```mermaid
flowchart TB
    subgraph JVM["One Spring Batch application / one JVM"]
        M["Step / coordinating thread"] --> R["ItemReader"]
        R --> B["Assemble chunk (e.g., 100 items)"]
        B --> W["ChunkTaskExecutorItemWriter"]
        W --> Q["TaskExecutor and bounded queue"]
        Q --> T1["Worker 1: ChunkProcessor"]
        Q --> T2["Worker 2: ChunkProcessor"]
        Q --> T3["Worker 3: ChunkProcessor"]
        T1 --> DB[("Business DB / Output")]
        T2 --> DB
        T3 --> DB
        T1 -. "StepContribution" .-> A["afterStep: wait and aggregate results"]
        T2 -. "StepContribution" .-> A
        T3 -. "StepContribution" .-> A
        A --> S["StepExecution and JobRepository"]
    end
```

The diagram illustrates the logical concept; it does not depict exact transaction sequencing or every listener/metadata callback. Chunks may **complete out of the order in which they were read**.

A mental comparison:

| Execution type | Concurrent unit | Reader | Processor/writer | Scope |
|---|---|---|---|---|
| Sequential step | One chunk at a time | Sequential | Sequential | One JVM |
| Multi-threaded step (6.x) | Item processing calls | Coordinating thread | Multi-threaded processor, sequential writer | One JVM |
| **Local chunking** | **Multiple independent chunks** | Coordinating thread reads/assembles | `ChunkProcessor` on worker threads | **One JVM** |
| Parallel steps | Independent steps/flows | Per step | Per step | One JVM |
| Local partitioning | Multiple `StepExecution`s/partitions | Dedicated reader per partition | Per partition | One JVM |
| Remote chunking | Chunks sent over middleware | Manager | Workers in separate processes | Multiple JVMs |

**Do not confuse local chunking with local partitioning:** local chunking dispatches chunks produced by the coordinating step's reader; partitioning creates multiple `StepExecution`s, each with its own data slice and context.

## 3. Role of `ChunkTaskExecutorItemWriter<T>`

It is **an `ItemWriter<T>` that is also a `StepExecutionListener`**. Its constructor takes two parameters:

```java
new ChunkTaskExecutorItemWriter<T>(
        ChunkProcessor<T> chunkRequestProcessor,
        TaskExecutor taskExecutor
);
```

Each component has a clear responsibility:

| Component | Responsibility |
|---|---|
| `ItemReader<T>` | Reads source data on the coordinating step's execution path. |
| `ChunkTaskExecutorItemWriter<T>` | Receives chunks and submits processing tasks to the `TaskExecutor`. |
| `TaskExecutor` | Provides worker threads, schedules execution, and bounds concurrency depending on implementation. |
| `ChunkProcessor<T>` | Processes the **entire chunk**: may transform, filter, and write; manages its own transactions, errors, and retry/skip. |
| `StepContribution` | Records worker contributions such as write/skip counts and `ExitStatus`. |
| `beforeStep` / `afterStep` | Initializes state and waits for/aggregates contributions to update `StepExecution`. |
| `JobRepository` | Persists execution status, context, and step/job metadata per repository configuration. |

According to the Javadoc, `afterStep` **waits for worker responses**, then aggregates write/skip counts and increments commit/rollback counters based on whether each contribution succeeded or failed. When any worker reports an error, the step is marked failed and records the exception. You should never treat `write()` returning on the coordinating thread as proof that business data has been committed by the worker.

Key limitation to keep in mind:

> `ChunkTaskExecutorItemWriter` **does not manage chunk transactions or fault tolerance**. Features such as retry, skip, chunk scanning, and rollback decisions must be implemented in the delegated `ChunkProcessor`. **The `TaskExecutor` lifecycle is likewise not managed by this writer.**

This is a major difference from attaching `.faultTolerant()` to a sequential step and assuming that logic automatically protects all asynchronous work.

## 4. Key Differences Between Spring Batch 6.0 and 6.1

`ChunkTaskExecutorItemWriter` was introduced in **Spring Batch 6.0**, originally in the integration module. **Spring Batch 6.1** moved this class into `spring-batch-core` because it only requires `TaskExecutor` and has no dependency on Spring Integration. The previous API remains as a deprecated subclass for compatibility, though you should migrate to the new package when upgrading.

```java
// Spring Batch 6.0.x
import org.springframework.batch.integration.chunk.ChunkTaskExecutorItemWriter;

// Spring Batch 6.1+
import org.springframework.batch.core.step.item.ChunkTaskExecutorItemWriter;
```

| Version | Primary package | Dependency to watch |
|---|---|---|
| Spring Batch 6.0.x | `org.springframework.batch.integration.chunk` | `spring-batch-integration` |
| Spring Batch 6.1+ | `org.springframework.batch.core.step.item` | `spring-batch-core` |

Similarly, 6.1 introduces `DefaultChunkProcessor<I,O>` to replace the deprecated `SimpleChunkProcessor`. `DefaultChunkProcessor` can invoke an `ItemProcessor` followed by an `ItemWriter` and update filter/write counts, but **it does not automatically provide transactions, listeners, metrics, or retry/skip**. Your chosen version must stay consistent across dependencies, imports, and code examples.

The code below targets **Spring Batch 6.1**. For 6.0.x, change the `ChunkTaskExecutorItemWriter` import as shown above and keep the manually written `ChunkProcessor` configuration; the APIs confirmed in 6.0 operate on the same principles.

## 5. Processing Flow of a Chunk

Suppose a step uses `chunk(100)` and a pool of 4 workers:

```mermaid
sequenceDiagram
    participant S as Step (main thread)
    participant R as ItemReader
    participant W as ChunkTaskExecutorItemWriter
    participant E as TaskExecutor
    participant P as ChunkProcessor (worker)
    participant D as Business DB
    participant J as StepExecution / JobRepository

    loop Multiple chunks
        S->>R: Read up to 100 items or EOF
        R-->>S: Chunk<T>
        S->>W: write(chunk)
        W->>E: submit task
        E-->>S: Task accepted
        E->>P: process(chunk, contribution)
        P->>D: Start dedicated transaction
        P->>D: Process / batch write
        D-->>P: Commit or rollback
        P-->>E: Contribution or error
    end
    S->>W: Step finishes coordinating phase
    W->>E: afterStep waits for remaining tasks
    E-->>W: Per-chunk results
    W->>J: Aggregate counts/status
```

**Timing detail:** `write(chunk)` on `ChunkTaskExecutorItemWriter` submits the task and processes asynchronously; executing the business transaction on the worker can finish after the coordinating thread's transaction. Thus the two transaction boundaries are **distinct**. The designer must control the window during which the reader has advanced while the chunk has not yet been committed by the worker.

`chunk(100)` is the target number of items per chunk, **not 100 worker threads**. Processing 10,000 items ideally yields around 100 chunks, while the number of chunks in flight concurrently depends on the pool and queue.

## 6. Java Configuration Example for Spring Batch 6.1

The example below assumes a step reading `InvoiceRow` objects and writing to a projection table. To keep transaction control clear, the example **only writes data on the worker**, while data transformations can be added inside the `ChunkProcessor`.

```java
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.item.ChunkProcessor;
import org.springframework.batch.core.step.item.ChunkTaskExecutorItemWriter;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Configuration
public class InvoiceLocalChunkingConfiguration {

    // Spring manages initialize() and shutdown() of the executor bean.
    @Bean
    public ThreadPoolTaskExecutor localChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("local-chunk-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(120);
        return executor;
    }

    // This is where each chunk's transaction is executed.
    @Bean
    public ChunkProcessor<InvoiceRow> invoiceChunkProcessor(
            @Qualifier("invoiceBusinessWriter")
            ItemWriter<InvoiceRow> businessWriter,
            @Qualifier("businessTransactionManager")
            PlatformTransactionManager businessTransactionManager) {

        TransactionTemplate transactionTemplate =
                new TransactionTemplate(businessTransactionManager);

        return (chunk, contribution) -> {
            try {
                transactionTemplate.executeWithoutResult(status -> {
                    try {
                        businessWriter.write(chunk);
                    }
                    catch (Exception ex) {
                        // TransactionTemplate's Consumer does not declare
                        // checked exceptions: wrap the error to roll back the transaction.
                        throw new IllegalStateException("Chunk write failed", ex);
                    }
                });

                // Update counts after the transaction returns successfully.
                contribution.incrementWriteCount(chunk.size());
                contribution.setExitStatus(ExitStatus.COMPLETED);
            }
            catch (RuntimeException ex) {
                contribution.setExitStatus(
                        ExitStatus.FAILED.addExitDescription(ex));
                throw ex;
            }
        };
    }

    @Bean
    public ChunkTaskExecutorItemWriter<InvoiceRow> localChunkItemWriter(
            ChunkProcessor<InvoiceRow> invoiceChunkProcessor,
            @Qualifier("localChunkExecutor") TaskExecutor executor) {

        return new ChunkTaskExecutorItemWriter<>(
                invoiceChunkProcessor, executor);
    }

    @Bean
    public Step invoiceLocalChunkStep(
            JobRepository jobRepository,
            @Qualifier("managerTransactionManager")
            PlatformTransactionManager managerTransactionManager,
            @Qualifier("invoiceReader")
            ItemReader<InvoiceRow> reader,
            ChunkTaskExecutorItemWriter<InvoiceRow> localChunkItemWriter) {

        return new StepBuilder("invoiceLocalChunkStep", jobRepository)
                .<InvoiceRow, InvoiceRow>chunk(100)
                .transactionManager(managerTransactionManager)
                .reader(reader)
                .writer(localChunkItemWriter)
                .build();
    }
}
```

**What this example demonstrates:**

1. `ChunkTaskExecutorItemWriter` is passed **directly** into `.writer(...)` so its `beforeStep`/`afterStep` listener callbacks are registered via Spring Batch's listener mechanism. If the writer is wrapped by an adapter or composite, verify listener registration and declare the listener explicitly if needed.
2. The worker pool has `core=max=4` and a queue of up to 16 pending tasks. These are **illustrative values** and must be tuned to your DB pool, memory, and CPU.
3. `TransactionTemplate` is constructed from the **business database's** transaction manager and executes **directly on the worker thread**.
4. Once the worker transaction finishes, the processor updates `StepContribution` (`writeCount` and `ExitStatus`). On error, it marks failure and rethrows the exception so the writer can aggregate it.
5. `managerTransactionManager` belongs to the coordinating thread's transaction/reader; it **does not replace** the worker transaction.

**Components left undefined in the example** include the `InvoiceRow` record/class, the `invoiceReader` bean, the `invoiceBusinessWriter` bean, both transaction managers, and the database/`JobRepository` configuration. Wire these components according to your real application; this example focuses on the **API and structure of local chunking**, not a standalone runnable project.

`InvoiceRow` should carry a stable business key, such as `invoiceId`. The business writer must satisfy idempotency when a chunk is re-executed: for example, via a unique constraint or a conditional `UPSERT` operation.

### Should Manager and Worker Share One Transaction Manager?

In simple environments, both transaction manager beans can reference the same `DataSource`, yet **transactions remain bound to individual threads** and do not merge into a single atomic transaction. In applications with separate metadata and business databases, explicitly specify the transaction manager for each resource and design consistency between them.

### How Do You Insert a Transform Step in the Worker?

The simple example above only calls `businessWriter.write(chunk)`. If you need transform/filter logic, place the processing logic inside the worker `ChunkProcessor`, invoke `ItemProcessor` on each input, write valid outputs, and accurately update `filterCount`/`writeCount`. In Spring Batch **6.1**, you can use:

```java
ChunkProcessor<InvoiceRow> delegate =
        new DefaultChunkProcessor<>(invoiceProcessor, invoiceBusinessWriter);
```

`DefaultChunkProcessor` lives in `org.springframework.batch.core.step.item`. To use it in local chunking, you must still **wrap `delegate.process(chunk, contribution)` inside the worker transaction** and design appropriate error/retry handling. Do not confuse `DefaultChunkProcessor` updating counts with it committing automatically.

If the business logic is complex, build an explicit `ChunkProcessor` with tested transaction and idempotency behavior; do not blindly move legacy processing code onto another thread while overlooking thread-bound dependencies.

## 7. `StepContribution` and Status Aggregation

In local chunking, multiple workers can finish out of submission order. Each worker contributes status information to the aggregated result:

| Signal | Meaning |
|---|---|
| `writeCount` | Number of items successfully written by the writer per application convention. |
| `writeSkipCount` | Number of items intentionally skipped under the skip policy. |
| `ExitStatus` | Success or failure according to the chunk delegate's processing. |
| Errors/exceptions | Used to signal a failed chunk and aid diagnostics. |
| Commit/rollback contribution | The Javadoc describes `afterStep` incrementing commit count for successful contributions and rollback count for failures. |

**Point of caution:** step metrics do not fully reflect worker progress while tasks are still queued or being aggregated. Only evaluate final results after `afterStep` completes and target data has been reconciled.

Do not call `incrementWriteCount(chunk.size())` when merely enqueuing a task. Update it only after the business chunk succeeds within its corresponding transaction. If filtering or skipping occurs, **do not add the input item count** instead of the actual number of outputs written.

A common mistake is catching an exception, logging it, and still returning `ExitStatus.COMPLETED`; throughput measurements and job status then mislead operators. Failure scenarios must surface as an explicit failure or a controlled skip with skipped records logged.

## 8. Transactions: Two Unaligned Boundaries

This is the most critical risk with this class.

```mermaid
sequenceDiagram
    participant M as Coordinating thread
    participant W as Worker thread
    participant DB as Business DB
    participant J as JobRepository

    M->>M: Read chunk A
    M->>W: Submit chunk A
    M->>J: Persist checkpoint / commit manager portion
    Note over M,W: No single transaction spans both threads
    W->>DB: Start worker transaction
    W->>DB: Write chunk A items
    alt Commit succeeds
        DB-->>W: COMMIT
        W-->>M: Success contribution
    else Transaction fails
        DB-->>W: ROLLBACK
        W-->>M: Error / failed chunk
    end
```

Once the manager's transaction commits reader progress while chunk A is still sitting in the executor queue or running, **an abrupt process crash** can leave a gap between the checkpoint and what was actually written. There is no durable message broker guaranteeing replay of tasks held in RAM.

Therefore, for workloads requiring strong restart guarantees, test at least these scenarios:

- The JVM terminates right **after submitting a chunk** but before the worker executes it.
- The worker writes part of a chunk and then the transaction rolls back.
- The worker commits successfully, but the application crashes before aggregating the final result.
- Multiple workers are running; one fails while others still complete.
- The manager receives a stop request while tasks remain in the queue.
- Restarting the job when source data order has changed or records were updated.

**Do not assume local chunking provides exactly-once business delivery by default.** For reliable recovery, design a business status table keyed by business key, staging/outbox tables, unique constraints, idempotent upserts, or process indicators. Test crashes and restarts at real transaction boundaries, not just happy-path job completions.

Likewise, side effects such as sending emails, making HTTP calls, or writing to object storage can fall outside the DB transaction. If executed on a worker, require idempotency keys, delivery state tracking, and compensation or reconciliation mechanisms where needed.

## 9. Put Retry and Skip in the Right Place

Suppose a batch insert hits a deadlock while the 37th item in the chunk contains invalid data that cannot be written. The two error types need different handling:

- **Transient errors:** deadlocks, temporary network timeouts. These can be retried with a capped attempt count and backoff.
- **Data errors:** missing business keys, business rule violations. These should fail or skip per policy and log the offending record; infinite retries do not help.

`ChunkTaskExecutorItemWriter` does not implement retry, skip, or chunk scanning logic itself. A worker `ChunkProcessor` can apply this workflow:

```text
receive chunk
  -> validate data / business keys
  -> run worker transaction
      -> process/transform each item (if applicable)
      -> write/batch write
  -> on success: commit and update contribution
  -> on transient error: rollback, retry with limit/backoff
  -> on unrecoverable error:
       if policy permits: skip + record accurately
       otherwise: mark FAILED + propagate error
```

**Do not assume `.faultTolerant().retry(...).skip(...)` on the manager step automatically handles exceptions thrown asynchronously after a chunk has been dispatched.** With local chunking, implement and verify fault tolerance in the `ChunkProcessor` delegate, while controlling side effects that have already been committed.

When retrying, cap total duration, attempt counts, and how many chunks retry concurrently. If the database is already overloaded, having 16 workers retry immediately without backoff can turn a minor deadlock into a retry storm.

## 10. Thread Safety: What Is Shared?

Because multiple `ChunkProcessor` executions run on threads within the **same JVM**, the bean injected into every worker is typically a single shared instance. Being a Spring-managed `@Bean` does not make it thread-safe.

| Component | How to evaluate thread safety |
|---|---|
| `ItemReader` on coordinating thread | In the illustrated model, workers do not call the reader directly, so you do not need to share the reader across threads. |
| `ChunkProcessor` | Must handle concurrent calls safely when sharing one instance. Prefer stateless logic and immutable inputs. |
| Business `ItemWriter` | May be invoked concurrently by multiple workers; inspect the implementation and any shared resources. |
| `TransactionTemplate` | Safe to share when configuration is fixed; actual transactions remain bound per worker thread. |
| `EntityManager` / session | Do not share non-thread-safe persistence context objects across worker threads; obtain them properly per transaction/thread. |
| Mutable counter/map/cache | Prone to lost updates; use appropriate concurrent data structures or store state in the database/metrics. |
| Single-target file writer | Can suffer contention or garbled write ordering; requires proper partitioning or business-appropriate synchronization. |

Anti-pattern example:

```java
class UnsafeInvoiceProcessor {
    private long processed = 0;

    public void process(InvoiceRow item) {
        processed++; // Lost update when multiple workers share the same instance.
        // ...
    }
}
```

Replacing `processed++` with `AtomicLong` fixes the counter bug alone, but **does not fix** transaction risks, non-thread-safe writers, or side-effect ordering. For operational metrics, prefer Spring Batch metadata and Micrometer; for business correctness, rely on keys and storage constraints.

If you need per-worker state, do not assume `@StepScope` creates a new bean per thread: its scope is bound to `StepExecution`, whereas multiple chunks can belong to **the same StepExecution**.

## 11. Executor, Backpressure, and Resources

A large pool does not guarantee higher throughput. To size your configuration, estimate:

\[
\text{Approximate items retained in flight}
\approx
(\text{active chunks} + \text{queued chunks})
\times \text{chunk size}
\]

If `chunkSize=500`, the pool has 8 active workers, and the queue holds 32 chunks, the items in those chunks alone can reach roughly **20,000 items**. That excludes reader buffers, transformed objects, transaction contexts, JDBC batch buffers, and Java object overhead.

Check the following:

1. **Pool size:** size based on CPU and available DB connections; test `1, 2, 4, 8` rather than jumping straight to 32.
2. **Queue capacity:** use a bounded queue to control memory; understand the rejection policy when full. Task rejection must fail the job observably rather than silently dropping a chunk.
3. **DB connection pool:** each worker running a DB transaction may hold a connection. The pool must cover all active workers **plus** the reader, repository, and other application work.
4. **JDBC locks:** more concurrent transactions can increase deadlocks or contention on indexes and business keys.
5. **Shutdown:** the writer does not manage the executor's lifecycle. Let Spring manage the executor bean or ensure controlled shutdown with proper task draining.
6. **Memory and GC:** large chunks, long queues, and bloated outputs increase heap and GC pressure. Measure allocations and p95/p99 chunk latency.
7. **Result ordering:** chunk B may finish before A. If business rules require strict write order, choose a different design or enforce ordering at the output.

**Making the queue too long only hides bottlenecks:** the writer keeps enqueuing rapidly while the DB lags, building backlog and prolonging job completion. Real tuning must measure both queue wait time and worker commit duration.

## 12. When Is `ChunkTaskExecutorItemWriter` Appropriate?

Appropriate when:

- The reader supplies chunks fast enough, while per-chunk processing/writing is heavy enough to benefit from parallelization.
- The workload consists of relatively independent chunks and output does not have to preserve read order.
- The writer and processor are thread-safe or safely scoped per worker.
- The business database can handle concurrent transactions without locks becoming the dominant bottleneck.
- The team can manage and verify restart, idempotency, and observability requirements that are more complex than sequential processing.
- You want to scale up within a single JVM before introducing remote middleware or worker clusters.

Not appropriate if:

- The source reader/query is already the hard bottleneck and cannot supply items faster.
- The writer targets a single-threaded resource or requires strict sequential ordering.
- DB connections or locks are already saturated; adding transactions worsens contention.
- You need exact per-shard checkpoint/restart, where key-based partitioning gives cleaner boundaries.
- The workload requires machine isolation, process-level fault isolation, and multi-host worker deployment; consider remote partitioning/chunking instead.

### Comparison by Goal

| Goal | Tool to consider | Reason |
|---|---|---|
| Per-item CPU transformation is the bottleneck | Multi-threaded step | Parallelizes the processor; simpler if the writer keeps up. |
| Chunk writing is heavy while reading is light | **Local chunking** | Workers can process and write chunks concurrently in one JVM. |
| Source data splits by ID range/tenant/file | Local/remote partitioning | Multiple `StepExecution`s with explicit data boundaries. |
| Independent workflow stages | Parallel steps | Expresses independent business branches cleanly. |
| Manager reads, workers in other processes handle chunks | Remote chunking | Distributes over middleware across multiple JVMs. |
| Offload an entire step to a dedicated node | RemoteStep | Relocates step execution without splitting the step itself. |

Base the decision on bottleneck measurements, available resources, and restart guarantees—not on how many workers can be configured.

## 13. Benchmarking Local Chunking Properly

A practical methodology:

1. Run the sequential step on a sufficiently large dataset; measure items read/written per second, total duration, commit/rollback counts, and target data.
2. Keep **the same input**, schema, indexes, JVM, DB pool, chunk size, and writer when switching to local chunking.
3. Test 1, 2, 4, and 8 workers; keep queue capacity bounded and record the exact configuration.
4. Repeat each level multiple times after warm-up; compare medians and variance instead of drawing conclusions from a single run.
5. Monitor CPU, heap/GC, DB active/pending connections, lock waits, p95 chunk duration, retries/rollbacks, and queue wait times.
6. Reconcile output by business key, totals/amounts/checksums; inject faults to verify restarts.
7. Tune chunk size separately once a reasonable concurrency range is found; re-measure both variables together as needed.

### Illustrative Benchmark Table

| Workers | Chunk size | Valid throughput* | Time for 1M items* | DB lock wait* | Peak heap* |
|---:|---:|---:|---:|---|---|
| 1 | 200 | 2,000 items/s | 500 s | Low | 300 MiB |
| 2 | 200 | 3,600 items/s | ~278 s | Low | 380 MiB |
| 4 | 200 | 5,700 items/s | ~175 s | Medium | 550 MiB |
| 8 | 200 | 5,900 items/s | ~169 s | High | 830 MiB |
| 16 | 200 | 4,500 items/s | ~222 s | Very high | 1,200 MiB |

\* **All figures are illustrative**, not an official Spring Batch benchmark.

If 4 workers already approach the sweet spot while DB lock wait spikes at 8 workers, jumping to 16 has no justification. You might pick 4 workers to preserve headroom for other jobs; always repeat benchmarks and fault tests before locking in settings.

Do not confuse the coordinating thread's read rate with the number of items **actually committed** by workers. The reader may finish quickly while many chunks still sit unprocessed in the queue.

### Observation Query After Step Completion

If `JobRepository` uses the default JDBC schema:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Always reconcile target data as well. Metadata records aggregated counts and status after `afterStep`, which alone cannot prove that every out-of-transaction side effect ran exactly once.

Useful time-series charts: active workers, queue depth, worker duration p50/p95, DB pool pending requests, lock waits, step elapsed time, and completed business outputs per second. Include correlation IDs carrying `JobExecutionId`, `StepExecutionId`, and chunk sequence/business key to trace multi-threaded logs.

## 14. Common Issues and Troubleshooting

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| `writeCount` only appears accurately at the end of the step | Worker results are aggregated in `afterStep` | Verify the listener ran and workers actually committed. |
| `ExitStatus=FAILED` but writer logs lack error details | Delegate caught the error without logging enough context | Log the exception, chunk key, and contribution; propagate failure explicitly. |
| Job "COMPLETED" yet DB is missing items after a crash | Manager checkpoint and worker commits are asynchronous | Reconcile, add idempotency/durable staging, and test crash windows. |
| One worker slows down the entire step | Skewed chunk or a stalled transaction | Track per-chunk duration; add timeouts or partition appropriately if needed. |
| DB pool exhausted as threads increase | Each worker/manager needs connections | Lower concurrency, optimize transactions, size pool to actual capacity. |
| `TaskRejectedException` | Executor/queue is full | Measure enqueue vs. processing rate, cap in-flight work, design backpressure. |
| Data written out of order | Chunks completed out of order | Do not rely on order; design sequence numbers or use sequential processing. |
| OOM / high GC | Long queue, large chunks, dense object graphs | Use a bounded queue, shrink chunk size and workers, profile allocations. |
| Restart produces duplicates | Worker committed before metadata updated, or non-transactional side effects | Unique keys, UPSERT, business-key ledger, reconciliation. |
| Shutdown hangs for a long time | Workers still running or hung transactions | Set reasonable timeouts, perform controlled shutdown, log active tasks. |

For worker failures, inspect **both `BatchStatus` and `ExitStatus`**, then verify side effects and database state. Never infer business state from a single field alone; bug fixes across minor versions can also affect how statuses are aggregated.

## 15. Hands-On Exercise: From Sequential Step to Local Chunking

Design a batch job importing **500,000 invoices**:

- The reader fetches `invoiceId`, `customerId`, and `amount` in a deterministic key order.
- The writer writes to `invoice_projection`, with a unique key on `invoiceId` and idempotent operations.
- Run with Spring Batch 6.1, `chunk(100)`, a 4-thread worker pool, and a bounded queue.
- Each chunk is written within its own worker transaction.

Steps:

1. **Baseline:** run sequentially with the same reader and writer; collect duration, throughput, CPU, DB waits, and read/write/commit/rollback counts.
2. **Implement:** swap the writer for `ChunkTaskExecutorItemWriter` and a `ChunkProcessor` using `TransactionTemplate`, then run with 1 worker.
3. **Scale up:** test 2, 4, and 8 workers. Record median throughput, memory, queue depth, and error counts each time.
4. **Verify listener:** confirm `beforeStep` and `afterStep` run, worker counts aggregate properly, and the job only finishes after all workers complete.
5. **Inject rollback failure:** deliberately trigger a DB error in one chunk and verify the transaction rolls back, the step reports failure, and no "phantom success" items exist.
6. **Inject crash failure:** terminate the JVM while tasks are queued and right after a worker commits. Restart using the application's mechanism and compare all business keys to detect missing or duplicate records.
7. **Test shutdown:** stop the application while work remains in the queue; verify logs, timeouts, and recovery behavior are well-defined.
8. **Conclude:** choose pool/chunk settings aligned with SLA, transaction boundaries, and recovery policy rather than benchmark speed alone.

**Completion criteria:** clearly explain both transaction boundaries, know what `afterStep` aggregates, prove data correctness after failures/restarts, and present measurements showing whether local chunking helps.

## 16. Self-Check Questions

1. Does `ChunkTaskExecutorItemWriter` write business data directly to the database, or does it delegate chunks to another component?
2. Why must `ChunkProcessor` manage transactions itself for each chunk?
3. What is the biggest difference between local chunking and a multi-threaded step in Spring Batch 6?
4. What does `afterStep` wait for, and why should `write()` returning not be treated as completed writes?
5. If the manager commits a checkpoint before a worker finishes writing, how can a crash affect restart?
6. How does the `ChunkTaskExecutorItemWriter` import change when upgrading from Spring Batch 6.0.x to 6.1+?
7. Why does `@StepScope` not guarantee a separate `ItemWriter` instance per worker thread?
8. Why can a queue of 100 chunks and a chunk size of 1,000 create heap pressure even when only 4 workers are active?
9. When one chunk has a data error while other chunks succeed, how should you handle `StepContribution`, error logging, and reconciliation?
10. When should you choose local partitioning or remote chunking instead of `ChunkTaskExecutorItemWriter`?

## 17. References

- [Spring Batch 6.0 — Scaling and Parallel Processing, Local Chunking section](https://docs.spring.io/spring-batch/reference/6.0/scalability.html). Explains the model and provides a `ChunkTaskExecutorItemWriter` example.
- [Spring Batch 6.0 API — `ChunkTaskExecutorItemWriter`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/ChunkTaskExecutorItemWriter.html). Constructor, lifecycle, how `afterStep` aggregates counts/status, and delegate responsibilities.
- [Spring Batch 6.1 API — `ChunkTaskExecutorItemWriter`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/item/ChunkTaskExecutorItemWriter.html). New package after moving to `spring-batch-core`.
- [Spring Batch 6.1 — What's new](https://docs.spring.io/spring-batch/reference/whatsnew.html). Details on API migration and `DefaultChunkProcessor`.
- [Spring Batch 6.1 API — `DefaultChunkProcessor`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/item/DefaultChunkProcessor.html). Transform/filter/write capabilities and transaction/fault tolerance limitations.
- [Spring Batch 6.0 — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing/intercepting-execution.html). How step listeners are registered when the writer is injected directly.

> **Takeaway:** `ChunkTaskExecutorItemWriter` **dispatches multiple chunks to threads within the same JVM** and aggregates results at the end of the step. Scaling only pays off when workers operate independently, the database has headroom, transactions are explicit, retries/restarts are safe, and throughput gains are backed by real measurements.
