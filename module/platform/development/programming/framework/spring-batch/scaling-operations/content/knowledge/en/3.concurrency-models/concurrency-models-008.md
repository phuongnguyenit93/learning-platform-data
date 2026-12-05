# Single-process multi-threaded characteristics when scaling Spring Batch

## Learning objectives

After this lesson, you will be able to:

- Explain the **single-process, multi-threaded** model: one JVM running multiple threads that share a heap and resources while each thread keeps its own execution context.
- Distinguish multi-threaded steps, parallel steps, and local partitioning inside **one process** from remote partitioning/chunking across multiple processes.
- Detect race conditions, memory visibility issues, non-thread-safe readers, thread-bound transactions, and checkpoint bugs.
- Configure a bounded `TaskExecutor`, scope state by `StepExecution`, and measure contention on JDBC connection pools, CPU, memory, and I/O.
- Design retries/restarts and idempotent writers so a JVM crash does not corrupt already-committed chunks.
- Recognize when local multi-threading remains effective and when to change algorithms or scale out.

## 1. What is single-process multi-threading?

**Single-process** in a Java/Spring Batch context means one OS process running **one JVM**. Within that JVM, multiple Java threads can process units of work concurrently; they achieve true parallel execution when enough CPU cores are available and the OS scheduler grants CPU time.

Threads in one process **share the heap**, which holds Spring singleton beans, caches, `DataSource`, connection pools, and application objects. Each thread has its **own execution stack** for method calls, local variables, and control flow; `ThreadLocal` values are bound per thread. In imperative Spring transactions, the transaction/JDBC connection context is typically bound to the **thread executing the transaction**.

~~~mermaid
flowchart TD
    J["One process: Spring Batch JVM"] --> H["Shared heap: singleton beans, caches, metrics"]
    J --> E["TaskExecutor: queue + worker pool"]
    E --> T1["Thread A: separate stack & transaction context"]
    E --> T2["Thread B: separate stack & transaction context"]
    E --> T3["Thread C: separate stack & transaction context"]
    T1 --> P1["StepExecution / task A"]
    T2 --> P2["StepExecution / task B"]
    T3 --> P3["StepExecution / task C"]
    T1 --> D["JDBC pool / Business DB"]
    T2 --> D
    T3 --> D
    H -.-> T1
    H -.-> T2
    H -.-> T3
~~~

Two seemingly opposite truths must always be kept in mind:

1. **Separate threads do not mean separate data.** If threads reference the same singleton reader with a mutable cursor, reads will race even though each thread has its own stack.
2. **Same process does not mean shared transaction.** A transaction opened on thread A does not automatically propagate to thread B just because B was spawned by an executor in the same JVM.

### Scopes of different kinds of state

| Component | Typical scope | Implication |
| --- | --- | --- |
| Heap, `static` fields, singleton beans | Entire JVM | Shared mutable state must have a thread-safety strategy |
| `TaskExecutor`/queue | Tasks sharing the pool | One pool can become a bottleneck or cause starvation |
| `DataSource` and pool | Shared bean/pool | Threads contend for connections; the DB also has a server-wide quota |
| CPU quota, RAM, GC | Entire process/container | Adding threads does not add CPU cores or RAM |
| Thread stack, local variables | Per thread or invocation | Safe as long as mutable references are not leaked into shared state |
| `ThreadLocal`/Spring transaction context | Per thread | Does not propagate automatically across `CompletableFuture`/`@Async` |
| `StepExecution` | Per step execution | A local partition can own its own step execution |
| `StepExecutionContext` | Per `StepExecution` | Holds worker boundaries/checkpoints when properly managed |
| `JobExecutionContext` | Per job execution | Do not treat as an unconditionally concurrently writable map |
| DB rows/locks, API quotas | Shared across multiple processes | Thread safety inside the JVM is insufficient for business correctness |

Running in a single process lowers operational overhead, yet creates a **single failure domain**: if the JVM terminates abnormally, every worker thread inside it stops simultaneously.

## 2. Advantages and limits compared to multi-process models

Local multi-threading usually fits when a single JVM still has spare CPU/memory, work can be divided, and sources/targets tolerate concurrency. No broker is needed to dispatch work between threads in the same process, and full payloads do not need to be serialized just to pass between local workers.

| Advantage | Trade-off |
| --- | --- |
| Fewer deployment moving parts than distributed workers | All workers die together if the JVM crashes |
| Uses multi-core CPUs for independent processors | Single-node CPU quota remains a hard ceiling |
| Overlaps I/O wait times across threads | DB/API may saturate before the application does |
| Shares configuration, `JobRepository`, and Spring dependencies | Mutable singleton bugs can affect every worker |
| Easier diagnosis via JVM metrics and thread dumps | GC pauses/OOM hit multiple workers simultaneously |
| Stepwise concurrency tests (1, 2, 4, 8) | Excessive threads/queues waste RAM and increase lock waits |

**More workers do not mean linear speedup.** If one worker generates 200 requests/s against an API capped at 500 requests/s, four workers create 800 requests/s of demand while the API still only handles 500 requests/s or less under real load.

## 3. Three Spring Batch models that typically run inside one JVM

Single-process multi-threading is a property of the **execution environment**, whereas Spring Batch provides multiple concurrency models.

| Model | Unit of parallel work | Key considerations |
| --- | --- | --- |
| **Multi-threaded step** | One step running work/chunks/processors concurrently depending on version | Reader/writer/state may be accessed concurrently; transaction semantics vary by version |
| **Parallel steps** | Independent `Flow`s, each with its own steps | `split` waits for flows to finish before post-join transitions; data dependencies must be clear |
| **Local partitioning** | Manager step dispatches partitions to a worker step on local threads | Each partition has its own `StepExecution` and `ExecutionContext`; requires accurate input splitting |
| **Custom `@Async`/`CompletableFuture` tasks** | Runnables/futures submitted by application code | Spring Batch will not automatically wait or manage errors/checkpoints if the step returns early |
| **Multiple `JobExecution`s in one process** | Multiple logical job runs | No default cross-job barrier; competes for all JVM/DB resources |

### How does a multi-threaded step differ from partitioning?

With a **multi-threaded step**, configuration uses one step to organize parallel tasks; multiple threads can interact with the same `StepExecution` and the same reader/writer beans. You must verify precisely who accesses the reader, which transactions open, and how checkpoints update.

With **local partitioning**, the manager splits data domains—for instance `[1, 250001)`, `[250001, 500001)`—and each domain runs as a **separate worker `StepExecution`**. A `@StepScope` reader in each worker receives its dedicated range from `stepExecutionContext`, avoiding shared cursors.

Do not confuse a partition with a thread: `gridSize=8` describes the intended partition count, whereas a 4-thread executor queues partitions rather than running eight threads simultaneously.

### Note on Spring Batch versions

Multi-threaded step mechanics differ across releases. **Spring Batch 5.2** lets chunks run on worker threads in a multi-threaded step; in **Spring Batch 6.1**, the model describes processors executing concurrently on workers while the step-driving thread handles reads and writes. Therefore, never assert "processors always run inside the chunk transaction" or "readers always run on workers" across all versions. Check the exact documentation and API of the deployed release.

Unchanged principles: imperative transactions **bind to the thread that opens them**, `@StepScope` **binds to `StepExecution`**, and nothing magically makes mutable objects thread-safe.

## 4. Race conditions and Java Memory Model visibility

### Races on shared variables

~~~java
class UnsafeProgress {
    private long finished;

    void markDone() {
        finished++; // Non-atomic: read + increment + write.
    }

    long current() {
        return finished;
    }
}
~~~

Two threads can both read 100, compute 101, and write 101; one increment is lost. Switching to `volatile long` makes individual reads/writes visible across threads, yet **does not make `finished++` atomic**.

For in-process statistical counters only, `LongAdder` is a useful option:

~~~java
import java.util.concurrent.atomic.LongAdder;

final class ConcurrentProgress {
    private final LongAdder finished = new LongAdder();

    void markDone() {
        finished.increment();
    }

    long approximateSnapshot() {
        return finished.sum();
    }
}
~~~

Never use an in-JVM counter as a **business checkpoint**: a process crash wipes state, and processing counts can diverge from committed business records due to retries and upserts.

### Visibility and happens-before

One thread mutating a flag read by another thread may fail to work properly without synchronization. `volatile`, locks, concurrent collections, and Java happens-before guarantees ensure updates become visible according to rules.

~~~java
final class StopFlag {
    private volatile boolean requested;

    void requestStop() {
        requested = true;
    }

    boolean isRequested() {
        return requested;
    }
}
~~~

`volatile` suits a single-variable flag; it does not turn a read–modify–write sequence into a transaction. `Thread.interrupt()` also requires cooperation from workers and I/O libraries; it does not guarantee aborting every in-flight SQL or HTTP call immediately.

### Shared state design rules

- Prefer **stateless** `ItemProcessor`s; pass immutable input objects or ensure mutable objects are never shared across workers.
- Avoid singletons with mutable `currentOrder`, `currentIndex`, or `pendingRows` fields modified by all workers.
- Use concurrent collections or atomics when in-process shared state is truly needed; verify whether compound "check-then-write" sequences remain atomic.
- Never pass a single JDBC `Connection`, JPA `EntityManager`, or Hibernate `Session` instance to multiple workers to use concurrently.
- Do not slap `synchronized` onto `process()` and expect 8-thread speedup: coarse locks can serialize the entire pipeline.
- Protect business data at durable storage via transactions, unique keys, and versioning—not solely with `AtomicLong` or JVM locks.

## 5. `@StepScope` isolates by step, not by thread by default

A `@StepScope` bean is instantiated per **`StepExecution`**, supporting late binding of `JobParameters` and `stepExecutionContext`. In local partitioning, because each partition gets its own step execution, a cursor-based reader receives a separate instance per partition.

Conversely, when multiple threads operate inside **the same step execution**, they can access **the same step-scoped bean**. Hence `@StepScope` is not `@ThreadScope` and does not automatically fix non-thread-safe readers.

| State type | Where to place it | What to avoid |
| --- | --- | --- |
| Partition `startId/endExclusive` | `StepExecutionContext` | Recomputing different boundaries on restart |
| `snapshotId/businessDate` | Identifying `JobParameters`, fixed snapshot/manifest | Calling `now()` afresh in each worker |
| Cursors and checkpoints | Per-`StepExecution` `ItemStream` reader | Singleton cursor shared across threads |
| Partial outputs | Tables keyed by partition/business window | Multiple workers writing a shared mutable accumulator |
| Post-worker aggregation | A reduce step after manager/split join | Reading uncommitted intermediate results |
| Transient metrics | Thread-safe counters, instrumentation | Treating metrics as proof of data correctness |

Furthermore, `@StepScope` neither opens transactions nor propagates `ThreadLocal` values to application-created threads. Calling a step-scoped bean from a `CompletableFuture` outside framework-managed Batch step context can fail to resolve the scope properly.

## 6. `TaskExecutor` must be resource-bounded

`ThreadPoolTaskExecutor` lets you cap thread counts, bound queues, and monitor executor state. Example for **local partitioning**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class LocalExecutorConfiguration {
    @Bean("localPartitionExecutor")
    ThreadPoolTaskExecutor localPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-partition-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.initialize();
        return executor;
    }
}
~~~

Four workers is an **illustrative** value, not a universal standard; weigh CPU cores, JDBC connections, brokers/APIs, data skew, and concurrently running jobs. A bounded queue exposes overload instead of buffering tasks and payloads unboundedly.

Common pitfalls:

1. Large `gridSize` with a 4-thread executor: many partitions sit queued; not inherently wrong, though total duration depends on capacity.
2. High `maxPoolSize` with an ample queue: the thread pool may never grow to max as expected because of `ThreadPoolExecutor` queueing rules.
3. Parent tasks occupy all pool threads and synchronously wait on child tasks submitted to the same pool: risk of **thread starvation/deadlock**.
4. Firing `executor.execute(() -> work())` and immediately returning `RepeatStatus.FINISHED`: Spring Batch marks the step done before the work finishes.
5. Workers waiting too long on DB connections: adding threads stalls more workers; measure pool pending counts and DB locks.
6. Normal executor shutdown does not guarantee cancelling and rolling back HTTP or JDBC side effects outside transactions.

Queue bounds, timeouts, backpressure, and graceful shutdown must be designed alongside the step/job lifecycle.

## 7. Complete example: local partitioning in one JVM, four workers

Suppose an order snapshot uses the schema:

~~~sql
CREATE TABLE batch_order_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);

CREATE TABLE batch_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);
~~~

A job processes a closed snapshot with IDs in `[1, 1_000_001)`. Four contiguous partitions each run **a chunk-oriented worker step** on an in-JVM executor. The writer uses `UPSERT` keyed by `(snapshot_id, id)` so chunk replays do not create duplicates.

The example uses standard **Spring Batch 5.x** APIs, Java 17, and PostgreSQL. It assumes Spring Boot configures `JobRepository`, `DataSource`, and `PlatformTransactionManager`, with `snapshotId` as an identifying job parameter. Hardcoded ranges are strictly illustrative; in production, derive them from a snapshot/manifest and keep them stable per `JobInstance`.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

record OrderRow(String snapshotId, long id, String payload) {}

@Configuration
class OrderLocalPartitionConfiguration {

    @Bean
    Partitioner orderRangePartitioner() {
        return gridSize -> {
            long first = 1L;
            long endExclusive = 1_000_001L;
            int count = Math.max(1, gridSize);
            long total = endExclusive - first;
            long base = total / count;
            long remainder = total % count;
            long start = first;

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            for (int i = 0; i < count; i++) {
                long size = base + (i < remainder ? 1 : 0);
                if (size == 0) break;

                ExecutionContext context = new ExecutionContext();
                context.putLong("startId", start);
                context.putLong("endExclusive", start + size);
                partitions.put("partition" + i, context);
                start += size;
            }
            return partitions;
        };
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> orderReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {
        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("orderReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, payload
                    FROM batch_order_snapshot
                    WHERE snapshot_id = ?
                      AND id >= ? AND id < ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startId);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, n) -> new OrderRow(
                        snapshotId, rs.getLong("id"),
                        rs.getString("payload")))
                .saveState(true)
                .build();
    }

    @Bean
    ItemWriter<OrderRow> orderWriter(JdbcTemplate jdbc) {
        // Stateless: no shared mutable cursor or counter.
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update("""
                    INSERT INTO batch_order_result(snapshot_id, id, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT (snapshot_id, id) DO UPDATE
                    SET payload = EXCLUDED.payload
                    """, row.snapshotId(), row.id(), row.payload());
            }
        };
    }

    @Bean
    Step orderWorker(JobRepository repository,
                     PlatformTransactionManager transactionManager,
                     JdbcCursorItemReader<OrderRow> orderReader,
                     ItemWriter<OrderRow> orderWriter) {
        return new StepBuilder("orderWorker", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(orderReader)
                .writer(orderWriter)
                .build();
    }

    @Bean
    Step orderManager(JobRepository repository,
                      @Qualifier("orderWorker") Step worker,
                      Partitioner orderRangePartitioner,
                      @Qualifier("localPartitionExecutor") TaskExecutor executor) {
        return new StepBuilder("orderManager", repository)
                .partitioner("orderWorker", orderRangePartitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Job orderImportJob(JobRepository repository,
                       @Qualifier("orderManager") Step manager) {
        return new JobBuilder("orderImportJob", repository)
                .start(manager)
                .build();
    }
}
~~~

The `localPartitionExecutor` bean was configured in section 6 and must exist in the application. To complete the example, launch the job with an identifying `JobParameter` named `snapshotId` pointing to an existing immutable snapshot. All steps/beans share `DataSource` with an aligned transaction manager; if the writer uses a DB/connection outside that transaction, chunk rollbacks will not cover the writer as expected.

### Execution flow inside one JVM

~~~text
orderImportJob
  └── orderManager (manager thread)
      ├── orderWorker:partition0 → thread 1 → chunk TX...
      ├── orderWorker:partition1 → thread 2 → chunk TX...
      ├── orderWorker:partition2 → thread 3 → chunk TX...
      └── orderWorker:partition3 → thread 4 → chunk TX...
      
Snapshot ID is shared; StepExecution / reader / checkpoint are separate per partition.
~~~

Boundaries follow the **inclusive start, exclusive end** convention: `id >= startId AND id < endExclusive`. On a fixed snapshot, the four ranges cover the dataset without overlap. If the source mutates while workers run or partitions are recomputed differently across restarts, checkpoints lose validity.

The `UPSERT` writer converges to **the same state** when replaying identical snapshot records, yet does not automatically make triggers, audit trails, or API side effects idempotent. When production needs high write speed, test `JdbcBatchItemWriter` or batch updates and measure commit cost; the loop above prioritizes readability.

### Why does local partitioning isolate state?

The manager builds distinct `ExecutionContext`s per partition, and the framework creates corresponding worker `StepExecution`s. Each `@StepScope` reader gets its exact bounds and owns its cursor; workers run in parallel without racing to advance a shared read cursor.

Even so, the DB pool, JVM heap, and writer dependencies remain shared. If four workers hold JDBC connections simultaneously on a cramped DB pool, throughput may stay flat. Worker chunks commit independently: already-committed work in partition 0 does not automatically roll back when partition 2 fails.

## 8. Transactions: different threads do not mean a shared transaction

In the Spring Framework, imperative transactions bind to the thread opening the transaction. When thread A invokes a `TaskExecutor` to run work on thread B, A's transaction **does not propagate** to B.

~~~java
@Transactional
public void saveAndDispatch(OrderRow row) {
    repository.save(row);
    executor.execute(() -> auditService.writeAudit(row));
    // Audit runs on another thread and does not automatically join this transaction.
}
~~~

If `auditService` has `@Transactional` invoked **through a proxy**, it opens a separate transaction on B. If B commits while A rolls back, the audit row remains. If A commits while B fails, A does not automatically roll back because of B.

In local partitioning, Spring Batch manages worker steps and chunk transactions on each worker thread rather than application code spawning ad-hoc threads inside a writer. That is why local partitioning is usually easier to reason about than `CompletableFuture.runAsync` fired inside a step without a join/retry contract.

In addition:

- Writes via `JdbcTemplate` roll back with the chunk only when using the matching `DataSource` and transaction manager.
- An HTTP request or message broker publish outside the JDBC transaction is not rolled back automatically.
- `REQUIRES_NEW` commits an independent physical transaction, affecting replay semantics.
- Self-invocation `this.methodAnnotatedTransactional()` can bypass the Spring transaction proxy.
- Never "copy" `TransactionSynchronizationManager` or a JDBC connection across threads to fake a shared transaction.

## 9. Retry, restart, and fault-isolation limits of one JVM

Suppose four partitions are running:

| Partition | State before incident | Consequence |
| --- | --- | --- |
| P0 | `COMPLETED` | Committed chunks remain intact |
| P1 | `COMPLETED` | Does not roll back with another partition |
| P2 | 30 chunks committed, chunk 31 fails | Chunk 31 rolls back per its transaction; may be re-read |
| P3 | 18 chunks committed, chunk 19 in progress | If the JVM dies, uncommitted chunks must recover |

When restarting the **same `JobInstance`** with unchanged identifying `JobParameters`, the framework uses `StepExecution`/`ExecutionContext` state to skip completed steps and resume remaining work per restart policy. Do not assume every partition restarts from scratch, nor that a global transaction rolls back committed chunks.

After an abrupt process death, the repository may still show a `JobExecution` in `STARTED`. Before intervening or restarting, confirm no old worker is still writing, and follow version-appropriate operational procedures. **Never delete `BATCH_*` metadata tables** to "unlock" a job.

### What is needed for accurate checkpoints?

1. **Immutable snapshot/manifest:** records belonging to a logical run never change across restarts.
2. **Stable partition mapping:** partition names, ID ranges, `ExecutionContext` keys, and slice counts follow a clear contract.
3. **Deterministic read order:** `ORDER BY` on a unique key, with the reader participating in the `ItemStream` lifecycle.
4. **Idempotent writer:** replaying the same business key produces no bad side effects.
5. **External-system protection:** outbox, idempotency keys, or reconciliation for HTTP, messaging, and files.
6. **Bounded retries:** separate transient errors from permanent ones; prevent concurrent threads from creating a retry storm.

Never use `static AtomicLong`, in-memory caches, or `ThreadLocal` as durable checkpoints. They vanish when the JVM dies and do not guarantee consistency across commits and rollbacks.

## 10. Performance ceilings of a single JVM

Overall job speed is capped by its slowest stage and coordination overhead:

~~~text
R_effective ≤ min(
    R_reader,
    R_processor_cpu,
    R_writer_db,
    R_connection_lock,
    R_api_network,
    R_executor
)
~~~

Normalize all metrics to **the same unit** (such as valid orders per second)—do not compare raw SQL statements/s directly against items/s if each item executes multiple statements.

### Illustrative worker scaling curve

| Concurrent workers | Hypothetical throughput | Interpretation |
| ---: | ---: | --- |
| 1 | 450 orders/s | Baseline |
| 2 | 840 orders/s | Near-linear gain |
| 4 | 1,420 orders/s | Overhead and contention rise |
| 8 | 1,530 orders/s | Approaching DB writer ceiling |
| 16 | 1,400 orders/s | Drops due to connection waits/locks/retries |

These are **hypothetical figures**, not an official Spring Batch benchmark. When scaling from 8 to 16 workers reduces throughput, analyze the bottleneck instead of pushing concurrency higher.

### CPU

If the processor needs an average of `4 ms CPU/item`, reaching `2,000 items/s` requires roughly:

~~~text
CPU busy demand = 2,000 × 0.004 = 8 CPU-cores
~~~

If the JVM is capped at 4 CPU cores, spawning 32 CPU-bound threads adds zero CPU capacity. For I/O-bound work you can run more threads than cores, provided API/DB rates and in-flight counts stay controlled.

### Heap and GC

Four workers, each holding one 200-item chunk averaging 64 KiB/item:

~~~text
4 × 200 × 64 KiB = 50 MiB
~~~

That covers estimated chunk payload alone; heap also holds queues, buffers, caches, JDBC objects, and JVM overhead. If p99 items are many times larger than average, measure peak heap/RSS, GC pauses, and OOM risk before adding workers.

### Connection pool

If one process has 12 DB connections available, 3 are reserved for manager/metadata/background tasks, a worker may hold 2 concurrent connections, and 1 spare connection is kept:

~~~text
Available worker connections = 12 - 3 - 1 = 8
workers_by_connections = floor(8 / 2) = 4
~~~

The **2 connections/worker** figure is an assumption that must be verified with real metrics; reader cursors and writers may consume different connection counts depending on configuration. With two replicas sharing the DB, **two pools of max 12** can open up to 24 connections against the DB—not 12 cluster-wide.

## 11. Monitoring single-process multi-threading

| Layer | Useful measurements | Purpose |
| --- | --- | --- |
| JVM/container | CPU quota/throttling, heap, GC pauses, thread count, RSS | Detect CPU/memory saturation |
| `TaskExecutor` | Active threads, queue depth, rejected tasks, task wait | Spot starvation or overload |
| JDBC pool | Active/idle/pending, acquisition wait, timeouts | Detect connection starvation |
| Database | Query latency, lock waits, deadlocks, IOPS, WAL/commit latency | Pinpoint shared bottlenecks outside the JVM |
| Job/Step | `JobExecutionId`, `StepExecutionId`, read/write/commit/rollback, status | Identify failing workers/partitions |
| Business | Unique business keys/s, missing/duplicate keys, SLA | Prove **useful** throughput |

A diagnostic log can print the thread name and Spring transaction status:

~~~java
import org.springframework.transaction.support.TransactionSynchronizationManager;

static void trace(String stage, Long stepExecutionId) {
    System.out.printf(
        "stage=%s step=%d thread=%s txActive=%s%n",
        stage, stepExecutionId, Thread.currentThread().getName(),
        TransactionSynchronizationManager.isActualTransactionActive());
}
~~~

`txActive` only reflects a Spring transaction on the current thread; it **does not prove** that HTTP side effects or another DB share the transaction. To verify atomicity, intentionally throw an exception between JDBC statements and inspect the DB after rollback.

`ThreadLocal`-based MDC/tracing does not propagate across all executors automatically; configure proper context propagation and clear context when pool threads are reused so logs never mix across jobs.

## 12. Test scenarios before increasing concurrency

1. Run **one worker** against a fixed snapshot; record end-to-end baseline, row count, and checksum.
2. Scale to **2, 4, 8 workers** on the same snapshot; verify every input falls in exactly one partition with zero gaps or duplicates.
3. Test **boundary IDs**, empty partitions, sparse IDs, oversized payloads, and time-skewed partitions.
4. Reproduce a **singleton race** in staging to see its impact, then switch to per-step beans or properly synchronized state/algorithms.
5. Throw an exception inside a chunk after several JDBC writes; verify statements in the same transaction roll back cleanly.
6. Leave one partition `COMPLETED` and another `FAILED`, then restart with identical identifying parameters; verify checkpoints and idempotent results.
7. Kill the JVM mid-chunk in staging; verify metadata status and safe recovery procedures without deleting repository tables.
8. Shrink the connection pool to force timeouts; verify errors are handled and no task is silently dropped.
9. Test combining `split` and partitioning; measure total active workers and avoid deadlocks on a small shared executor.
10. Benchmark alongside other applications' DB/API load—never treat an empty-system run as production capacity.
11. Verify stop/shutdown: active workers finish or roll back in-flight transactions per contract and stop writing once a new owner starts.
12. Stop adding workers once throughput plateaus or p95 latency, retries, lock waits, and GC climb.

Final verification must rely on **reconciled business data**, not merely `readCount` totals or `"processed N items"` logs. Retries and upserts can make technical counters differ from valid completed business keys.

## 13. When to move to multiple processes?

| Situation | Single-process multi-threaded | Alternative direction |
| --- | --- | --- |
| Single node still has CPU/RAM; DB/API has headroom | Keep local, fewer moving parts | No broker needed yet |
| Input splits cleanly by ID/file/tenant | Local partitioning | Remote partitioning if host capacity is exceeded |
| Two independent flows with a join point | Parallel steps inside the JVM | Separate schedulers/jobs if lifecycles differ |
| Host CPU exhausted while DB has headroom | Adding threads cannot bypass CPU quota | Add remote worker nodes |
| Writer DB hits lock/I/O ceiling | Adding threads usually backfires | Optimize DB, writer, and transactions |
| Single-JVM crash kills all workers at once; tight RTO | Requires strong checkpoints and recovery | Multiple JVMs shrink blast radius at protocol cost |
| Manager reader is already the bottleneck | Optimize reader, indexes, snapshots | Remote partitioning if source is splittable |
| Heavy processor/writer; manager reader has spare headroom | Local concurrency can help | Remote chunking if broker/backpressure fit |

Remote partitioning ships **data domains/StepExecutions** to other worker processes; remote chunking keeps the reader on the manager and ships **chunks** over middleware. Distributed models require handling networking, ACKs, redelivery, correlation, and idempotency—not merely swapping executors.

**If the DB is the bottleneck**, moving from 8 threads in one JVM to 8 workers across multiple JVMs still will not increase throughput, because the DB does not magically gain capacity.

## 14. Case study exercise

A job imports 6 million transactions on a JVM allocated 8 vCPUs. Transactions for the same account must be processed in exact order. Three proposals exist:

- **A:** Use a multi-threaded step with one singleton `JdbcCursorItemReader` shared across eight threads.
- **B:** Use local partitioning split by `account_id`, each worker having its own `StepExecution`/`@StepScope` reader reading in `(event_time, transaction_id)` order.
- **C:** A tasklet spawns eight `CompletableFuture`s and immediately returns `RepeatStatus.FINISHED`.

The DB pool has 12 connections, 3 are reserved for other operations, and each worker can hold 2 concurrent connections. The writer updates per-account balances.

**Questions:**

1. Which option best protects ordering, checkpoints, and restarts, and why?
2. What are the thread-safety issue in A and lifecycle bug in C?
3. By the simple formula, what is the maximum concurrent worker count the pool supports before headroom?
4. If a single account owns 60% of the data, will adding workers resolve the critical path?
5. When the JVM dies after several chunks commit, which data remains and which must be reprocessed?

**Hints:** B has the cleanest structure when accounts are assigned deterministically, readers are per-step, and writers are safe. A risks racing on a shared mutable cursor; C lets the framework mark the step finished while futures are still running. `floor((12−3)/2)=4` workers before headroom. A dominant account remains the critical path if per-account ordering is strict; you need a provably correct algorithm or must accept the limit. Committed chunks do not roll back across other workers; restart relies on metadata/checkpoints and idempotent writers.

## References

- [Spring Batch – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, local/remote partitioning.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): executor configuration and multi-threaded models in the 5.x line.
- [Spring Batch – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): readers/writers, `ItemStream`, and state.
- [Spring Batch – JobRepository and Metadata](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `JobExecution`, `StepExecution`, `ExecutionContext`.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor` and thread pools.
- [Spring Framework – Declarative Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html): thread-bound imperative transactions.
- [Java Language Specification – Threads and Locks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html): Java Memory Model and happens-before.

## Key takeaways

**Single-process multi-threading scales up with multiple threads inside one JVM: easy to deploy without an internal broker, yet threads share heap, pools, CPU/RAM, and a single process failure domain.** Each thread gets its own stack and transaction context; mutable singletons can race, and `@StepScope` isolates by `StepExecution` rather than automatically by thread. Choose the right unit of parallelism, bound executors and resources, pair checkpointed readers/writers with idempotency and reconciliation, and measure both throughput and restartability before raising worker counts.
