# Transactions in Spring Batch Worker Threads

## Learning Objectives

After completing this lesson, you will be able to:

- Identify **which thread** starts, commits, and rolls back a transaction in a parallel Spring Batch job.
- Distinguish between a **chunk** transaction, a **worker step** transaction, and a `@Transactional` method transaction invoked from another thread.
- Understand the difference in processing location between **Spring Batch 5.2** and **Spring Batch 6.1**, especially for multi-threaded steps.
- Configure local partitioning with independent transactions per worker; avoid expecting transactions to propagate automatically across `TaskExecutor` or `@Async`.
- Design retry/restart, idempotency, connection pools, and measurements to scale batch jobs while preserving accurate data boundaries.

## 1. Principle: Transactions Are Bound to the Executing Thread

With Spring Framework imperative transactions, `PlatformTransactionManager` manages the transaction context and associated resources (such as a JDBC connection) within the **current thread**, typically via `TransactionSynchronizationManager`. When thread A opens a transaction and dispatches work to thread B using `TaskExecutor`, `CompletableFuture`, or `@Async`, thread A's transaction **does not automatically become thread B's transaction**.

```text
Thread A (coordinator)              Thread B (worker)
--------------------                ---------------------
start transaction TX-A              [does not receive TX-A]
  submit(work) ------------------->  execute work
  ...                                 if needed: open TX-B
commit / rollback TX-A                commit / rollback TX-B
```

TX-A and TX-B have separate lifecycles. `@Transactional(propagation = REQUIRED)` invoked **via a Spring proxy** inside a worker will join an active transaction **on that same worker thread** or open a new transaction on that thread. It cannot “look up” an active transaction on the coordinator thread. With `MANDATORY`, the call will fail if the worker does not yet have an active transaction.

This concept must be placed within the exact Spring Batch architecture: the framework may open a transaction **on the worker** if the worker executes the entire chunk/step; conversely, if the framework only offloads part of the work to a worker, that work is not necessarily wrapped in the chunk transaction. Therefore, merely seeing `.taskExecutor(...)` is not enough to conclude which transaction `ItemProcessor` or `ItemWriter` runs in.

### What Does a Chunk Transaction Cover?

A chunk-oriented step processes up to `chunkSize` items and then commits. In a standard synchronous chunk flow, read/process/write operations can execute within the same chunk transaction managed by the step's `PlatformTransactionManager` (depending on whether the reader, writer, and data source actually participate in the transaction).

```mermaid
flowchart TD
    A[Worker executes a chunk] --> B[Begin TX-chunk]
    B --> C[read / process / write within TX scope]
    C --> D{Succeeded?}
    D -->|Yes| E[Commit TX-chunk]
    D -->|No| F[Rollback TX-chunk]
    E --> G[Next chunk]
    F --> H[Retry / skip / fail per policy]
```

A DB transaction **cannot roll back** an HTTP request that already succeeded, a message sent to a broker outside the transaction, or changes in a system that did not participate in the transaction. Such side effects require separate idempotency/outbox strategies or consistency coordination.

## 2. Version Note: A “Worker Thread” Does Not Always Do the Same Work

This distinction is especially critical when learning to scale Spring Batch or upgrading versions:

| Architecture | Where work runs | Transaction boundary to understand |
| --- | --- | --- |
| **Spring Batch 5.2 – multi-threaded step** with `.taskExecutor(...)` | Chunks execute across multiple worker threads: read, process, and write the chunk | The framework opens a transaction **for each chunk on the worker executing that chunk**. Readers/writers shared across concurrent chunks must be verified for thread safety. |
| **Spring Batch 6.1 – multi-threaded step** with `.taskExecutor(...)` | `ItemReader`/`ItemWriter` run sequentially on the step-driving thread; `ItemProcessor` runs concurrently on worker threads | The worker processor **does not automatically participate in the chunk transaction** on the driving thread. If the processor needs a DB transaction, it must open one itself on the worker. |
| **Local partitioning** | Each partition has its own `StepExecution`/worker step; workers can run on different threads | Each worker step manages transactions for **its own** chunks/tasklet; there is no single transaction spanning all partitions. |
| **Parallel steps** | Steps/flows run concurrently | Each step has transactions according to its step configuration; no single transaction automatically spans across flows. |
| **Remote partitioning / remote chunking** | Work is sent to another process/JVM | JDBC transactions cannot be passed over messaging. Workers must manage commit/rollback themselves and handle message redelivery. |

**Scope of the configuration examples below:** The `StepBuilder(..., jobRepository)` and `chunk(size, transactionManager)` APIs are shown for Spring Batch **5.2.x**. In Spring Batch **6.1**, the API and multi-threaded step mechanics changed; read the documentation for your exact version before applying multi-threaded step examples. The principle that transactions are bound to threads remains unchanged.

### Illustration: Multi-threaded Step in Spring Batch 5.2

Below is the core configuration, assuming `reader`, `processor`, and `writer` are declared as appropriate beans and verified safe for concurrent access:

```java
@Bean
Step concurrentStep(JobRepository repository,
                    PlatformTransactionManager transactionManager,
                    ItemReader<OrderRow> reader,
                    ItemProcessor<OrderRow, OrderRow> processor,
                    ItemWriter<OrderRow> writer,
                    @Qualifier("chunkExecutor") TaskExecutor executor) {
    return new StepBuilder("concurrentStep", repository)
            .<OrderRow, OrderRow>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
```

In Spring Batch 5.2, when the first chunk runs on `chunk-worker-1` and the second chunk runs on `chunk-worker-2`, each chunk has its own transaction on its respective thread. Do not infer that two chunks share the same transaction simply because they belong to one `StepExecution`. Readers shared across threads require special evaluation: many readers maintain mutable cursors/offsets and are not safe for multi-threaded steps.

In Spring Batch 6.1, **do not use the description above to infer transaction placement**: the framework dispatches the processor to workers while read/write stay on the step-executing thread. If the processor is invoked with `@Transactional(REQUIRED)` via a Spring proxy, that method may open its own transaction on the worker; its commit is not automatically undone when the driving thread's chunk transaction rolls back. When you need entire chunks processed in parallel, consider the **local chunking** mechanism in 6.x or partitioning, and explicitly define transactions on the delegate worker.

## 3. Clear Transaction Boundary Example: Local Partitioning

We have `source_order(id, payload)` and `target_order(id, payload)` tables on PostgreSQL. Source data has IDs from `1` to `1_000_000`. Four workers receive four **non-overlapping** ranges `[fromId, toId)`. Each worker runs a tasklet and an independent transaction; the manager only splits the work and aggregates results.

The example uses a tasklet to make transactions easy to observe: **each partition is processed in a single transaction**. For very large partitions, switch to a **chunk-oriented** worker step to shorten transaction/lock duration and obtain chunk-level checkpoints.

```sql
CREATE TABLE source_order (
    id BIGINT PRIMARY KEY,
    payload TEXT NOT NULL
);

CREATE TABLE target_order (
    id BIGINT PRIMARY KEY,
    payload TEXT NOT NULL
);

CREATE TABLE order_range_audit (
    partition_name VARCHAR(100) PRIMARY KEY,
    source_rows BIGINT NOT NULL
);
```

### Manager and Worker Configuration

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Configuration
class OrderPartitionTransactionConfig {

    @Bean
    Job ordersJob(JobRepository repository,
                  @Qualifier("ordersManagerStep") Step manager) {
        return new JobBuilder("ordersJob", repository)
                .start(manager)
                .build();
    }

    @Bean
    Step ordersManagerStep(JobRepository repository,
                           @Qualifier("ordersWorkerStep") Step worker,
                           @Qualifier("ordersPartitioner") Partitioner partitioner,
                           @Qualifier("partitionExecutor") TaskExecutor executor) {
        return new StepBuilder("ordersManager", repository)
                .partitioner("ordersWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Step ordersWorkerStep(JobRepository repository,
                          PlatformTransactionManager transactionManager,
                          JdbcTemplate jdbc) {
        Tasklet tasklet = (contribution, chunkContext) -> {
            var stepExecution = contribution.getStepExecution();
            ExecutionContext context = stepExecution.getExecutionContext();
            long fromId = context.getLong("fromId");
            long toId = context.getLong("toId");

            boolean active =
                    TransactionSynchronizationManager.isActualTransactionActive();
            System.out.printf("step=%s thread=%s txActive=%s range=[%d,%d)%n",
                    stepExecution.getStepName(),
                    Thread.currentThread().getName(), active, fromId, toId);

            if (!active) {
                throw new IllegalStateException("Expected worker transaction");
            }

            // Both JDBC statements use the same DataSource/transaction manager.
            // A failure in the second statement rolls back the target_order write as well.
            jdbc.update("""
                    INSERT INTO target_order(id, payload)
                    SELECT id, payload FROM source_order
                    WHERE id >= ? AND id < ?
                    ON CONFLICT (id) DO UPDATE
                    SET payload = EXCLUDED.payload
                    """, fromId, toId);

            Long sourceRows = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM source_order WHERE id >= ? AND id < ?",
                    Long.class, fromId, toId);

            jdbc.update("""
                    INSERT INTO order_range_audit(partition_name, source_rows)
                    VALUES (?, ?)
                    ON CONFLICT (partition_name) DO UPDATE
                    SET source_rows = EXCLUDED.source_rows
                    """, stepExecution.getStepName(), sourceRows);

            return RepeatStatus.FINISHED;
        };

        return new StepBuilder("ordersWorker", repository)
                .tasklet(tasklet, transactionManager)
                .build();
    }

    @Bean
    Partitioner ordersPartitioner() {
        return gridSize -> {
            // Fixed data range for the example; keep stable across restarts.
            long firstId = 1L;
            long endExclusive = 1_000_001L;
            int count = Math.max(1, gridSize);
            long total = endExclusive - firstId;
            long base = total / count;
            long remainder = total % count;
            long start = firstId;

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            for (int i = 0; i < count; i++) {
                long size = base + (i < remainder ? 1 : 0);
                if (size == 0) break;

                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", start);
                context.putLong("toId", start + size);
                partitions.put("partition" + i, context);
                start += size;
            }
            return partitions;
        };
    }

    @Bean
    TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("partition-worker-");
        executor.initialize();
        return executor;
    }
}
```

**Prerequisite for the example to be meaningful:** `JdbcTemplate` uses the `DataSource` managed by the `PlatformTransactionManager` passed to the worker step. If a writer operates on a different DB/connection not enlisted in the transaction, the worker's rollback cannot guarantee undoing those operations. The `ON CONFLICT` SQL is PostgreSQL syntax; adjust it for your actual database.

### Transaction Progression

```mermaid
sequenceDiagram
    participant M as Manager thread
    participant R as JobRepository
    participant W1 as Worker thread 1
    participant W2 as Worker thread 2
    participant DB as Business DB
    M->>R: Create StepExecution for partitions
    par Partition 0
        M->>W1: Run ordersWorker:partition0
        W1->>DB: BEGIN TX-0
        W1->>DB: Upsert range [1,250001)
        W1->>DB: Update audit
        W1->>DB: COMMIT TX-0
    and Partition 1
        M->>W2: Run ordersWorker:partition1
        W2->>DB: BEGIN TX-1
        W2->>DB: Upsert range [250001,500001)
        W2->>DB: Update audit
        W2->>DB: COMMIT / ROLLBACK TX-1
    end
    W1-->>M: Result of partition 0
    W2-->>M: Result of partition 1
    M->>R: Aggregate manager status
```

The diagram shows the **logical** boundaries of business transactions; operations updating `JobRepository` metadata have their own transactions according to the repository/transaction manager configuration. Never assume two data sources or two transaction managers participate in a distributed transaction together.

In this example, if `partition1`'s transaction rolls back, `partition0`'s already-committed transaction **is not rolled back**. The manager may finish as `FAILED` even though some partitions wrote data. On restart, the framework uses partition state and restart configuration to resume; therefore readers/writers must be safe to re-run.

## 4. Chunk Transactions Inside a Partition

For large workloads, workers are typically chunk-oriented steps. Each partition owns a separate `StepExecution`, and each chunk is a commit/rollback unit within that worker. The configuration below **replaces the tasklet worker** in the example with separately defined reader/processor/writer beans:

```java
@Bean
Step chunkWorker(JobRepository repository,
                 PlatformTransactionManager transactionManager,
                 ItemReader<OrderRow> partitionReader,
                 ItemProcessor<OrderRow, OrderRow> processor,
                 ItemWriter<OrderRow> writer) {
    return new StepBuilder("ordersWorker", repository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(partitionReader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`partitionReader` should be a `@StepScope` bean receiving `fromId`/`toId` via `stepExecutionContext`; stateful readers and checkpoints must be managed per `StepExecution`. **Each worker has only one chunk stream at a time** in this configuration; concurrency comes from multiple partitions. Do not add an executor inside the worker step without verifying thread safety of the reader, writer, checkpoint, and transactions.

A partition processing 20,000 records with `chunk(200)` will perform roughly 100 commits instead of a single long transaction. If chunk 38 fails, previously committed chunks are not automatically undone; retry/restart relies on saved chunk state and safe repeatability of writes.

### Why Doesn't `@StepScope` Solve Transactions?

`@StepScope` scopes a bean's lifecycle to a `StepExecution`, for example creating a separate reader per partition. It **does not propagate transactions** from one thread to another. A partition worker can own its own separate reader and still call `CompletableFuture.runAsync(...)` inside the processor: work dispatched to the new thread does not participate in the calling thread's chunk transaction.

## 5. `@Transactional` Inside a Worker: `REQUIRED`, `REQUIRES_NEW`, and `MANDATORY`

| Configuration | When called via proxy on worker thread | Risks to consider |
| --- | --- | --- |
| `REQUIRED` (default) | Joins an active transaction **on the worker itself**, or opens a new one if none exists | In Spring Batch 6.1, a worker processor may open its own transaction outside the chunk TX |
| `MANDATORY` | Works only when the worker already has an active transaction | Useful for catching calls outside a TX; may fail inside a 6.1 worker processor |
| `REQUIRES_NEW` | Suspends the current transaction on the same thread (if any), opens a separate physical transaction | Can commit even if the outer chunk rolls back; increases connection demand, risking pool exhaustion |
| `NESTED` | Uses a savepoint of the current transaction if supported by the transaction manager | Does not create a shared transaction across threads; support depends on JDBC/transaction manager |

A `@Transactional` method is intercepted by the Spring transaction interceptor only when the call passes through an appropriate proxy. Calling `this.save(...)` on an annotated method in the same bean can **bypass the proxy**. Similarly, placing `@Transactional` on a `Runnable` lambda and invoking the lambda directly does not create a transaction. For custom worker flows, using an injected service bean or `TransactionTemplate` is usually clearer.

### Common Mistake: Spawning a Child Thread Inside a Chunk Transaction

```java
@Transactional
public void processOne(OrderRow order) {
    orderRepository.save(order);

    // Writing the audit runs on another thread and does not join this transaction.
    executor.execute(() -> auditRepository.save(new AuditRow(order.id())));
}
```

If `orderRepository.save` rolls back on the calling thread, the audit on the other thread may have already committed independently (depending on how the repository opens transactions). If the audit fails, the async error is also not automatically translated into a rollback of the original transaction. Do not use this pattern when atomicity between saving the order and saving the audit is required.

If both operations must commit/roll back together and use the same database, execute them **synchronously on the same transaction/thread**:

```java
@Transactional
public void processOne(OrderRow order) {
    orderRepository.save(order);
    auditRepository.save(new AuditRow(order.id()));
}
```

If an external system must be called after commit, consider a transactional outbox with a separate publish and deduplication mechanism. Simply using an after-commit callback does not fully solve the case where the process crashes right after DB commit but before sending the message.

### Explicitly Opening a Transaction with `TransactionTemplate`

In an application-managed worker thread with no automatic transaction, you can explicitly use `TransactionTemplate`:

```java
TransactionTemplate txTemplate = new TransactionTemplate(transactionManager);

executor.execute(() -> {
    txTemplate.executeWithoutResult(status -> {
        jdbc.update("UPDATE work_item SET processed = true WHERE id = ?", id);
    });
});
```

`TransactionTemplate` manages the transaction on **the thread executing the callback**. This example cannot replace Spring Batch's chunk transaction and does not automatically update checkpoints/retries; if you dispatch async work yourself, the application must wait for/combine results, handle errors, and control restarts. Do not “copy” `TransactionSynchronizationManager` or a JDBC connection from parent thread to child thread in an attempt to bridge two transactions.

## 6. Retry, Rollback, Restart, and Committed Data

Suppose there are three partitions A, B, C, each running three chunks:

| Stage | Partition A | Partition B | Partition C |
| --- | --- | --- | --- |
| Run 1 | Commits A1, A2, A3 | Commits B1, B2; B3 rolls back | Commits C1, C2, C3 |
| Job ends | Completed | Failed | Completed |
| Restart same JobInstance | Typically skipped if already completed | Resumes/repeats per checkpoint and configuration | Typically skipped if already completed |

No single shared transaction exists that can roll back A and C after B fails. Even within B, B3's rollback only undoes operations **actually inside transaction B3**. Committed HTTP calls, messages, or `REQUIRES_NEW` transactions remain.

To ensure safe restartability:

1. **Stable data boundaries.** Partition names, ID bounds, and SQL predicates must be reproducible on restart. Changing how data is split mid-run can miss or double-write records.
2. **Idempotent writers.** Use unique business keys, `UPSERT`, status markers, or appropriate deduplication so re-running a chunk does not produce wrong outcomes.
3. **Meaningful checkpoints.** Readers supporting `ItemStream` must participate in the `open/update/close` lifecycle and be configured to persist appropriate state. A data source whose ordering changes makes offset-based checkpoints unreliable.
4. **Error classification.** Deadlocks or timeouts can be retried; data errors that must be processed should not be skipped unconditionally. `retry` follows Spring Batch policies and does not guarantee read or write exactly once.
5. **Do not swallow exceptions.** If you catch an error and return `RepeatStatus.FINISHED` or let `write` finish normally, Spring Batch may treat the chunk as successful and commit. Rethrow the error or mark for rollback as intended.

In Spring Batch 6.1 with **local chunking**, the official documentation emphasizes that processing delegated to a worker must manage its own transactions and required fault tolerance mechanisms. Do not assume that offloading a chunk to a `TaskExecutor` automatically creates a transaction for the delegate.

## 7. Isolation and Contention When Multiple Workers Write to the DB

Each worker has its own transaction, so DB concurrency issues still apply:

- **Dirty/Non-repeatable/Phantom reads:** the isolation level and DB engine determine which changes from other transactions a worker can see. `READ COMMITTED` does not create a shared snapshot for the entire job.
- **Lock contention:** multiple workers updating the same key/row/index can wait on locks or deadlock, even if inputs are partitioned differently.
- **Overlapping partition ranges:** two workers reading the same ID can double-write/overwrite; transaction isolation does not fix flawed data partitioning.
- **Changing source data:** partitions running at different times may see different versions of data. If business rules require a fixed input set, use a snapshot/watermark or appropriate isolation.
- **Connection pool:** each chunk/transaction worker can hold a connection; `REQUIRES_NEW` may require an extra connection while the outer connection remains held. Measure actual connection usage for both the business DB and `JobRepository`.

For example, four workers calling a DB with a pool of only two connections will queue or time out. Increasing the pool to four may still be insufficient if a reader cursor holds a separate connection, the writer uses another connection, or `REQUIRES_NEW` transactions exist. Thread pool and connection pool sizing should be verified via load testing rather than setting identical numbers mechanically.

## 8. Checking Which Thread Has an Active Transaction

In synchronous code of a processor/writer or tasklet, you can log:

```java
static void traceTransaction(String stage) {
    System.out.printf("stage=%s thread=%s txActive=%s txName=%s%n",
            stage,
            Thread.currentThread().getName(),
            TransactionSynchronizationManager.isActualTransactionActive(),
            TransactionSynchronizationManager.getCurrentTransactionName());
}
```

`txActive` is a diagnostic signal about a Spring transaction on the current thread; **it does not prove** that an HTTP/Kafka/JDBC operation using a different datasource participated in that transaction. To verify atomicity, inject real failures and inspect data after rollback.

A useful verification workflow:

1. Run a single worker, logging thread name and `txActive` at the points you want to observe; confirm behavior for your Spring Batch version.
2. Run four partitions, recording `StepExecution` name, ID range, commit count, rollback count, connection wait time, and DB locks.
3. Deliberately throw an exception after the first JDBC statement but before the second statement within the **same worker transaction**; verify both changes roll back.
4. Let one partition complete while causing another partition to fail; verify the completed partition's commits remain and restart produces the correct outcome.
5. Call a `@Transactional` service via proxy inside a thread created by `TaskExecutor`; compare with a non-proxied call to catch transaction misunderstandings.
6. Increase thread count in controlled steps and measure throughput, p95 per-chunk latency, connection waits, lock waits, deadlocks, and CPU/I/O. Only increase concurrency if total job duration actually decreases.

### Quick Diagnostic Table

| Symptom | Check first | Action |
| --- | --- | --- |
| `txActive=false` in processor worker | Spring Batch version, where processor runs, whether `@Transactional` service exists | For 6.1, open a separate transaction if processor needs one; or change architecture |
| `@Transactional` present but does not roll back | Proxy call vs self-invocation; swallowed exception; another thread involved | Fix call path, propagate errors, place transaction boundary on the right thread |
| Writer commits despite chunk error | Writer uses resource outside transaction, `REQUIRES_NEW`, or async side effects | Use the same transaction manager if feasible; idempotency/outbox if separate systems |
| Restart writes duplicates | Non-idempotent writer, unstable checkpoint, changing partition boundaries | Pin inputs, use unique keys, test restarts |
| Adding threads slows job down | Connection pool bottleneck, lock contention, DB I/O saturation | Reduce concurrency, balance partitions, batch writes, tune SQL |

## 9. Choosing an Architecture by Transaction Boundary

If business requirements demand read/process/write inside **one chunk transaction**, choose an architecture where the entire group of operations executes and is managed together on a suitable worker: a chunk-oriented worker step under partitioning is usually easier to reason about than arbitrarily scattering DB calls with `@Async`.

If processing is CPU-heavy but requires no DB operations inside the processor, Spring Batch 6.1 can parallelize the processor while keeping transactional reads/writes on the step-driving thread. If the processor needs DB writes atomic with the writer, reconsider that approach; an independent transaction opened from a processor worker cannot roll back together with the writer.

If the workload must span multiple machines, local DB transactions do not cross process boundaries. Design retries, acknowledgements, deduplication, and worker monitoring according to messaging semantics. Never describe remote partitioning or remote chunking as a distributed transaction unless you have explicitly configured a supporting protocol/transaction manager.

## References

- [Spring Batch 5.2 – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded step, chunk-level transactions, and partitioning.
- [Spring Batch 6.1 – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): worker processors in multi-threaded steps and local chunking.
- [Spring Batch – Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.1/transaction-appendix.html): commit, rollback, retry, and non-transactional side-effect patterns.
- [Spring Framework – Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html): imperative transactions are thread-bound and do not automatically propagate to new threads.
- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.

## Key Takeaways

Transactions in Spring Batch must be identified by **executing thread**, **unit of work (chunk/worker step)**, and **Spring Batch version**. `TaskExecutor` creates parallelism rather than propagating transactions to new threads; each partition has independent transactions, while Spring Batch 6.1 does not place worker processors inside the driving thread's chunk transaction. To scale safely, map out commit/rollback boundaries clearly, keep readers/writers and data sources consistent, design idempotent retries/restarts, and measure CPU, DB, connection, and lock limits before increasing worker counts.
