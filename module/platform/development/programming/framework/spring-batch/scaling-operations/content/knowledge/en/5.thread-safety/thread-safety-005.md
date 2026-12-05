# Thread-Bound Transactions in Spring Batch Workers

> **Chapter:** Thread Safety  
> **Scope:** Understand transactions bound to the executing thread, distinguish chunk transactions from self-spawned async tasks, and design safe workers when Spring Batch runs multi-threaded steps, parallel steps, partitioning, or distributed models. Examples use Spring Framework's imperative transaction model and Spring Batch **5.2.x** APIs.

## 1. Problem Statement: With Multiple Workers, Who Owns the Transaction?

Suppose an order import job has four worker threads processing chunks concurrently. Each chunk reads orders, transforms them, and writes to the database. During execution, three events occur:

1. Worker A finishes writing a chunk of 100 orders and commits.
2. Worker B encounters a write error and rolls back the chunk it is processing.
3. Worker C triggers an additional asynchronous task via `TaskExecutor` to update a statistics table.

Two core questions are: **Does B's rollback undo what A committed?** And **does the async task created by C participate in the transaction currently open on C?**

The typical answer is **no** to both. Spring manages transactions along execution boundaries, with JDBC/JPA resources typically **bound to the current thread**. A worker processing a chunk owns its own transaction. When C hands work off to another thread, C's transaction does not automatically follow.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, this determines correctness when increasing concurrency: higher throughput only matters when each unit of work has clear transaction and state ownership, and retries/restarts neither drop nor duplicate data.

## 2. What Is a Thread-Bound Transaction?

With Spring Framework's **imperative transaction model**, `PlatformTransactionManager` manages the transaction lifecycle. Common implementations:

- `DataSourceTransactionManager`: manages a JDBC `Connection` from a `DataSource` within a transaction.
- `JpaTransactionManager`: manages JPA transactions and `EntityManager` per configuration, and can participate in JDBC when appropriately integrated.
- `JtaTransactionManager`: integrates with a transaction coordinator environment as supported by the infrastructure.

`TransactionSynchronizationManager` provides thread-bound state and resources so Spring's data access layer retrieves the exact resource belonging to the active transaction. In other words, `@Transactional` does not attach a "permanent transaction" to a `StepExecution` object or an `ItemWriter` bean.

```mermaid
flowchart TD
    subgraph T1["worker-1"]
        C1["Chunk A"] --> TX1["Transaction A<br/>thread-bound resources"]
        TX1 --> DB1["JDBC Connection A"]
        DB1 --> COMMIT1["COMMIT A"]
    end
    subgraph T2["worker-2"]
        C2["Chunk B"] --> TX2["Transaction B<br/>thread-bound resources"]
        TX2 --> DB2["JDBC Connection B"]
        DB2 --> ROLLBACK2["ROLLBACK B"]
    end
    DB1 --> DB[("Same database")]
    DB2 --> DB
```

| Concept | Scope | What not to infer |
| --- | --- | --- |
| Worker thread | Thread executing a unit of work in an executor | One thread does not mean one `JobExecution` or one lifetime-long transaction for that thread |
| Transaction | Commit/rollback boundary managed by the transaction manager | Multiple threads do not automatically share one transaction |
| `StepExecution` | Metadata of a single step run | Same `StepExecution` does not mean same transaction |
| Chunk | Group of items processed and written under step transaction rules | Previously committed chunks are not rolled back by the current chunk |
| `ExecutionContext` | State persisted for job/step restartability | Not a mechanism to propagate transactions or lock against races |
| Custom MDC/`ThreadLocal` | Logging context or application data bound to a thread | Cannot replace Spring's transaction mechanism |

**Scope limit of this concept:** This lesson covers the imperative (JDBC/JPA) model common in Spring Batch. Reactive transactions use a different context, and imperative `ThreadLocal` assumptions should not be applied to Reactor.

## 3. How Does Spring Bind and Unbind a Transaction on a Thread?

In a typical JDBC transaction:

1. `PlatformTransactionManager` starts or joins a transaction at the required execution boundary.
2. Spring acquires a `Connection` from `DataSource`, enlists it in the transaction, and binds the resource to the **current thread**.
3. The JDBC layer uses `JdbcTemplate`/`DataSourceUtils` to obtain the connection associated with the transaction on that thread.
4. On success, Spring commits; on an error requiring rollback, Spring rolls back according to transaction rules.
5. Upon completion, Spring clears transaction synchronizations and unbinds thread-bound resources. The connection is returned to the pool when appropriate.

```mermaid
sequenceDiagram
    participant E as TaskExecutor
    participant W as Worker thread
    participant TM as TransactionManager
    participant DB as Database
    E->>W: Run chunk A
    W->>TM: Start transaction
    TM->>W: Bind connection to thread
    W->>DB: read/process/write, SQL
    alt Success
        W->>TM: Commit
        TM->>DB: COMMIT
    else Rollback error
        W->>TM: Rollback
        TM->>DB: ROLLBACK
    end
    TM->>W: Unbind + cleanup
    W-->>E: Worker can accept another chunk
```

In practice, binding/unbinding is handled by the transaction manager and Spring infrastructure. **Do not manually call** `TransactionSynchronizationManager.bindResource(...)` or `unbindResource(...)` to "copy" a connection to another worker; doing so breaks resource ownership boundaries, rollback behavior, and thread safety.

**How to inspect context yourself:** `TransactionSynchronizationManager.isActualTransactionActive()` indicates whether an actual transaction is marked active on the current thread. This is **diagnostic information**, not a guarantee that every external operation participates in the transaction.

```java
import org.springframework.transaction.support.TransactionSynchronizationManager;

boolean active =
        TransactionSynchronizationManager.isActualTransactionActive();
String txName =
        TransactionSynchronizationManager.getCurrentTransactionName();

log.debug("thread={} txActive={} txName={}",
        Thread.currentThread().getName(), active, txName);
```

This illustrative snippet can be placed in a reader, processor, writer, or tasklet during investigation. It assumes `log` is an SLF4J logger; `txName` may be `null`. Avoid per-item logging in very large data jobs.

## 4. Which Worker Runs a Chunk's Transaction?

In a sequential **chunk-oriented step**, Spring Batch typically opens the transaction for a chunk cycle on the thread executing the step. In a **multi-threaded step** with a `TaskExecutor`, chunk executions are dispatched to workers and the corresponding transaction is opened on **the thread executing that work**.

```text
JobExecution 410
  StepExecution 917: importOrdersStep
    worker-1: chunk A → TX-A → COMMIT
    worker-2: chunk B → TX-B → ROLLBACK / retry
    worker-3: chunk C → TX-C → COMMIT
    worker-1: chunk D → TX-D → COMMIT
```

In the example above, **all four chunks belong to the same `StepExecution 917`**, yet each execution has its own transaction boundary. `worker-1` picks up chunk D after finishing chunk A; it does not carry transaction A over.

Details to keep in mind:

- One `StepExecution` spans many chunk transactions. `StepExecution` metadata locking and transaction locking are two distinct concepts.
- Commit order is not guaranteed to match read order. A fast chunk can commit before an earlier-started chunk.
- If chunk B fails, already-committed chunks are not automatically undone. Side effects and restarts must account for this.
- `ItemStream.open`/`close`, step listeners, and other callbacks **do not always run inside each chunk's transaction**. Do not use a transaction check in `beforeStep` to assert the state inside a worker's writer.
- Depending on the reader type and dispatch mechanism, `read()` calls can contend on resources with other workers. Having per-worker transactions **does not prove the reader is thread-safe**.

### Parallel Steps and Partitioning

With `FlowBuilder.split(...)`, each flow executes steps along its own path. Each step owns the transactions of the chunks/tasklets it runs; the split executor **does not create a single shared transaction spanning all flows**.

With **local partitioning**, worker partitions have separate `StepExecution`s and `ExecutionContext`s. Chunk transactions are still managed on the executing thread. With **remote partitioning** or **remote chunking**, workers run in separate processes, so they cannot share a thread-bound JDBC transaction from the manager JVM.

## 5. Spring Batch 5.2 Example: Inspecting the Transaction in the Writer

The example below shows a chunk-oriented step wired with a `ThreadPoolTaskExecutor`. Business reader and writer are injected from elsewhere; they must meet concurrency safety requirements. The processor keeps state local to each invocation.

```java
package com.example.batch;

import java.util.Locale;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Configuration(proxyBeanMethods = false)
public class WorkerTransactionConfig {
    private static final Logger log =
            LoggerFactory.getLogger(WorkerTransactionConfig.class);

    public record OrderInput(long id, String email) {}
    public record OrderOutput(long id, String normalizedEmail) {}

    @Bean
    public ThreadPoolTaskExecutor chunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("order-chunk-");
        return executor;
    }

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("orderReader") ItemReader<OrderInput> reader,
            @Qualifier("orderWriter") ItemWriter<OrderOutput> businessWriter,
            @Qualifier("chunkExecutor") ThreadPoolTaskExecutor executor) {

        ItemProcessor<OrderInput, OrderOutput> processor = item ->
                new OrderOutput(item.id(),
                        item.email().trim().toLowerCase(Locale.ROOT));

        ItemWriter<OrderOutput> diagnosticWriter = items -> {
            boolean active =
                    TransactionSynchronizationManager
                            .isActualTransactionActive();
            log.debug("writer thread={} txActive={} chunkSize={}",
                    Thread.currentThread().getName(),
                    active, items.size());

            // Delegation runs on the same worker thread and inside
            // the chunk transaction, if the writer uses the same TX infrastructure.
            businessWriter.write(items);
        };

        return new StepBuilder("importOrdersStep", jobRepository)
                .<OrderInput, OrderOutput>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(diagnosticWriter)
                .taskExecutor(executor)
                .build();
    }
}
```

**Key points when implementing:**

1. `chunk(100, transactionManager)` binds the transaction manager to chunk processing; `.taskExecutor(executor)` allows chunk cycles to run concurrently within the step.
2. `diagnosticWriter` logs only the transaction state of **the worker currently invoking the writer**, not the thread-local of the job-launching thread.
3. If `businessWriter` uses `JdbcTemplate` on the `DataSource` managed by the transaction manager, it joins the active connection/transaction via Spring's mechanism. If the writer uses a **different** data source or transaction manager, it is not automatically protected by a single atomic transaction.
4. `OrderInput`/`OrderOutput` are immutable records and the processor is stateless. The real reader and writer still require thread-safety verification before enabling concurrency.
5. In Spring Batch 5.x, the step's default throttling behavior may limit effective concurrency (often to 4); merely increasing executor size does not guarantee higher parallelism. `throttleLimit` was deprecated in Spring Batch 5.0; when custom limits are needed, check `RepeatOperations` and `stepOperations` for your exact version.

This is a **configuration sample illustrating transactions**, not a complete application: you still need `orderReader`, `orderWriter`, `JobRepository`, `PlatformTransactionManager`, a data source, and a job launcher. The example does not guarantee safe checkpoint/restart for a stateful reader shared across threads; verify or choose partitioning.

Enabling diagnostic logging in a chunk writer might produce:

```text
DEBUG [order-chunk-1] writer thread=order-chunk-1 txActive=true chunkSize=100
DEBUG [order-chunk-2] writer thread=order-chunk-2 txActive=true chunkSize=100
DEBUG [order-chunk-3] writer thread=order-chunk-3 txActive=true chunkSize=100
```

Do not infer from `txActive=true` log lines that the transaction has **committed successfully**; commit occurs after writing completes and all transaction callbacks finish.

## 6. Spawning Async Tasks from a Chunk: Transactions Do Not Cross to New Threads

A common trap is calling `TaskExecutor.execute(...)`, `CompletableFuture.runAsync(...)`, or `@Async` **inside** a transactional processor/writer and assuming the spawned task belongs to the same transaction.

```mermaid
sequenceDiagram
    participant C as Chunk thread
    participant T as TransactionManager
    participant E as Async executor
    participant W as Another worker
    C->>T: Start TX-chunk
    C->>E: submit task
    E->>W: Run callback
    Note over W: Does not automatically inherit TX-chunk
    W->>W: Open own TX-worker if needed
    C->>T: COMMIT / ROLLBACK TX-chunk
    W->>W: Independent TX-worker
```

An example that **does not guarantee atomicity**:

```java
// Running inside an ItemWriter of a chunk with an active TX:
executor.execute(() -> statisticsRepository.incrementCounter(orderId));
// Chunk may commit or roll back without waiting for the other worker.
```

The task in `executor` may run later, fail after the chunk already committed, or succeed even though the main chunk rolled back. If `statisticsRepository` uses Spring Data, the repository method can open its own transaction per its configuration; that is **not TX-chunk**. If the callback uses raw JDBC bypassing the transaction manager, commit behavior depends on the API and connection settings.

**Never "fix" this by copying `TransactionSynchronizationManager` state or passing a JDBC `Connection`/`EntityManager` directly to another thread.** Doing so can cause unsafe shared connection usage, mixed transactions, and resource leaks.

### When a Worker Truly Needs Its Own Transaction

If an independent async task is an intentional requirement, open a transaction **inside the worker itself** and manage outcomes explicitly. An explicit approach is `TransactionTemplate`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class IndependentWriteService {

    private final TransactionTemplate txTemplate;
    private final TaskExecutor workerExecutor;
    private final RecordStore store;

    public IndependentWriteService(
            PlatformTransactionManager txManager,
            TaskExecutor workerExecutor,
            RecordStore store) {
        this.txTemplate = new TransactionTemplate(txManager);
        this.workerExecutor = workerExecutor;
        this.store = store;
    }

    // Called from a boundary that accepts separate worker transactions.
    public void writeAndWait(long recordId) {
        CompletableFuture<Void> future = CompletableFuture.runAsync(
                () -> txTemplate.executeWithoutResult(status ->
                        store.saveIdempotently(recordId)),
                workerExecutor);

        // Exceptions are propagated back to the caller thread; fail/retry decisions
        // must live at the workflow management boundary.
        try {
            future.join();
        } catch (CompletionException failure) {
            throw new IllegalStateException(
                    "Independent worker transaction failed", failure);
        }
    }

    public interface RecordStore {
        void saveIdempotently(long recordId);
    }
}
```

This example demonstrates **an independent transaction on a worker thread**. `RecordStore` and `TaskExecutor` are dependencies that must be supplied. Calling `join()` observes failures and waits for completion, but **does not merge two transactions into a single atomic transaction**. If one transaction commits and the other rolls back, the program must have a compensation or reprocessing strategy.

Another approach is calling a **public `@Transactional` method on another Spring bean** from the worker. The invocation must pass through the Spring proxy and a properly configured transaction manager; calling `this.someTransactionalMethod()` on the same object usually bypasses the proxy. Whether using annotations or `TransactionTemplate`, the transaction still starts on the thread executing the method.

**For chunk-oriented steps:** Do not use a fire-and-forget pattern inside a writer to bypass Spring Batch's retry/commit mechanism. If results must stay consistent with the chunk, perform writes inside the current chunk transaction whenever possible. If work must be handed off to another system, evaluate the transactional outbox pattern and independent idempotent consumers.

## 7. Propagation: `REQUIRED`, `REQUIRES_NEW`, and `NESTED` with Workers

The `propagation` attribute of `@Transactional` applies strictly to **the transaction visible when the method is called on that thread**.

| Propagation | Same thread, transaction active | Different async thread, no active transaction |
| --- | --- | --- |
| `REQUIRED` | Joins existing transaction if compatible | Starts a new transaction |
| `REQUIRES_NEW` | Suspends existing transaction and starts a new one | Starts a new transaction |
| `SUPPORTS` | Joins if one exists | Does not open a transaction |
| `MANDATORY` | Requires an existing transaction; throws otherwise | Typically fails because no transaction is active |
| `NOT_SUPPORTED` | Runs non-transactionally, suspending existing transaction | Runs non-transactionally |
| `NESTED` | May create a savepoint inside existing transaction if supported | Usually behaves like starting a new transaction when none exists |

`REQUIRES_NEW` **does not mean** "open a transaction on another thread"; it still runs on the calling thread, using an independent transaction. When invoked inside a chunk, the inner transaction can commit even if the outer chunk rolls back, causing data inconsistency if the business domain treats both as one unit.

Do not assume `NESTED` works on every transaction manager: it depends on savepoint support and JDBC/JPA infrastructure. For large data jobs, nested transactions do not replace partitioning or idempotency.

## 8. Thread Safety of Resources, Readers, Processors, and Writers

**Transaction-bound does not mean thread-safe.** Having separate transactions per chunk can still cause race conditions if application components share mutable state.

| Component | Multi-threaded hazard | Management approach |
| --- | --- | --- |
| JDBC connection | Connections are not designed for arbitrary concurrent use by multiple threads | Let Spring manage connections per transaction/thread; use `JdbcTemplate` and pools |
| `EntityManager` | Persistence contexts are generally not thread-safe | Do not store `EntityManager` or managed entities for sharing across workers |
| `FlatFileItemReader` or cursor reader | Read cursor mutated concurrently | Use concurrency-safe readers or serialize `read()`; consider partitioning |
| Processor with mutable `ArrayList`/`HashMap` fields | Records from different chunks mix state | Keep processor stateless; local vars/immutable outputs; synchronized structures only if truly required |
| Writer with singleton buffer | Chunks overwrite each other's buffers | Pick a writer supporting multi-threaded access, allocate buffers per invocation |
| Shared step `ExecutionContext` | Checkpoints/counters updated inconsistently | Avoid mutating shared state outside contracts; define restart policy |
| Connection pool and DB row locks | Pool exhaustion, deadlocks, lock waits | Cap executor concurrency, keep transactions short, partition by data key |
| Custom `ThreadLocal` | Forgetting cleanup leaks state when pool reuses threads | `try/finally` and `remove()` for application state |

**`@StepScope` does not create a bean copy per thread.** In a multi-threaded step, workers belong to the same `StepExecution` and therefore can access the same step-scoped component. Similarly, `StepSynchronizationManager` manages step context and is **not** `TransactionSynchronizationManager`; having a step context does not mean an active transaction exists.

`@JobScope` in multi-threaded or partitioned execution warrants care: some worker models run outside the thread where the job scope was initialized, and Spring Batch advises caution with job-scoped beans inside multi-threaded/partitioned steps. When late binding is needed, align scope explicitly to the step/partition and verify the API for your version.

### When a Synchronized Reader Is Still Insufficient for Restarts

`SynchronizedItemStreamReader` serializes `read()` calls on its delegate, yet does not lock **the entire chunk transaction**. For instance, chunk A reads first and runs slowly, while chunk B reads later and commits early; the read position and committed positions can diverge if the job crashes. Synchronizing `read()` does not prove accurate checkpointing in a multi-threaded step.

If exact resume after failure is mandatory, test kill/restart on realistic data. For splittable sources, **partitioning by fixed ranges or keys** with a dedicated reader per partition makes checkpointing much easier to reason about; you still need an idempotent writer and empirical verification.

## 9. Rollback, Retry, Skip, Restart, and Side Effects

When a chunk fails, distinguish four layers of handling:

1. **Rollback:** Discards uncommitted transactional updates belonging to the failed chunk.
2. **Retry:** Re-attempts eligible failures (such as transient deadlocks or timeouts) per policy/limits; can re-invoke processor/writer.
3. **Skip:** Skips items matching configured exception types within quota and continues. `skipLimit` does not extend a transaction across chunks.
4. **Restart:** Re-runs a failed `JobInstance` from persisted metadata/checkpoints. Already-committed chunks are not automatically undone.

For example, worker A succeeds in calling an external API and then the writer throws an error causing the chunk to roll back. On retry, the API may be called **a second time**, even though the database rolled back cleanly. To remain safe, use an `idempotencyKey` or a transactional outbox.

| Event | Inside chunk's DB transaction | Outside DB transaction |
| --- | --- | --- |
| SQL under the same transaction manager | Commits/rolls back with chunk | Not applicable |
| HTTP request sent to another service | Not rolled back by JDBC | May have created permanent side effects |
| Writing files or non-transactional messages | May emit records before chunk commits | Requires deduplication/compensation |
| `REQUIRES_NEW` writing audit inside chunk | Independent transaction, may commit even if chunk rolls back | Must accept losing atomicity with main chunk |
| Async task with `TransactionTemplate` | Worker's own transaction | Commits/rolls back independently of parent chunk |

Because chunks in the same step can commit out of order, restarting a multi-threaded step carries distinct risks. Designing idempotent writes, unique constraints, and source/target reconciliation is essential; **never infer exactly-once** merely from enabling `@Transactional`.

## 10. Resources: Thread Pool Must Not Exceed System Capacity

Each worker holding a database transaction may occupy a connection for the duration of that transaction. Increasing thread counts therefore raises:

- Connection pool and memory demand.
- Database lock contention, deadlocks, and lock wait times.
- Lock hold times during rollback if transactions are too large or slow work runs inside them.
- `JobRepository` also needs DB resources to store state; other services may share the pool.
- Concurrent jobs accumulate transaction demand, even when each job alone appears within limits.

For example, configuring **4 workers** with only **3 connections** shared across business data and metadata can stall chunks waiting for connections and trigger timeouts. Conversely, throwing 32 workers at an already saturated database can slow the job down due to contention.

There is no universal formula like "DB pool = workers + 1" fitting every architecture: connections may be consumed by other services, `JobRepository` may use a separate data source, and operations may open secondary transactions. Measure **active, idle, pending connections, acquisition time, lock wait, and timeouts** under realistic load.

```text
Throughput = successfully written items / actual runtime

Speedup = sequential step time / multi-threaded step time

Actual time = useful work + DB/I/O wait + contention + rollback/retry
```

Adding workers helps only when enough parallelizable work exists and downstream resources have headroom.

## 11. Observing Transactions on Worker Threads

To trace execution boundaries, emit structured logs on **the worker actually performing writes**:

- Spring Batch's `jobExecutionId`, `stepExecutionId`, `stepName`.
- Thread/worker name and partition identifier if present.
- `txActive` (when diagnosing), error type, retry/rollback counts, chunk duration.
- Aggregate `readCount`, `writeCount`, `skipCount`, `commitCount`, `rollbackCount` after the step.
- Active workers, queue depth, DB pool pending count, lock waits, and SQL duration.

```text
INFO  [order-chunk-1] stepExecutionId=917 chunk=27 txActive=true  - write_start
INFO  [order-chunk-2] stepExecutionId=917 chunk=28 txActive=true  - write_start
WARN  [order-chunk-2] stepExecutionId=917 chunk=28 error=Deadlock - rollback
INFO  [order-chunk-1] stepExecutionId=917 chunk=27                  - committed
```

These IDs/chunk numbers illustrate the desired log shape; **Spring Batch does not automatically assign global chunk sequence numbers** in this structure. If a `chunk` correlation ID is needed, the application must construct it and never use it to infer commit order.

MDC (`Mapped Diagnostic Context`) is also thread-bound data. When logging from workers, attach MDC at worker or chunk boundaries and clear it in `finally`. Propagating MDC via `TaskDecorator` aids **log correlation** only; it does not copy transactions or persistence contexts.

With Prometheus/Micrometer metrics, never put `stepExecutionId` or `jobExecutionId` into dynamic tags on every time series because it causes **high cardinality**. Keep those IDs in logs/traces, and use stable metric tags like job name, step name, and status.

## 12. Scaling Out to Distributed Workers

When moving from a single JVM to remote partitioning or remote chunking, transactions gain **process/machine** boundaries:

```mermaid
flowchart LR
    M["Manager JVM<br/>JobRepository"] --> MQ["Message broker"]
    MQ --> W1["Worker JVM 1<br/>TX-1 & DB Connection 1"]
    MQ --> W2["Worker JVM 2<br/>TX-2 & DB Connection 2"]
    W1 --> OUT["Target data"]
    W2 --> OUT
```

You cannot "send" a thread-bound JDBC transaction from the manager across a message broker to a remote worker. Each worker needs its own transaction manager/resources and a completion contract. Depending on middleware and configuration, messages can be redelivered if a worker crashes or fails to ack; therefore, deduplication/idempotency and status tracking are practical requirements.

Correlation fields carried by workers should include `jobExecutionId`, `stepExecutionId` or partition key, message ID, and business key. Never treat a correlation ID as proof of a committed transaction. Needing distributed transactions/XA is a complex architectural decision with a dedicated coordinator—it **does not happen automatically** when enabling a `TaskExecutor` or Spring Batch partitioning.

## 13. Common Bugs and How to Fix Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Async worker logs `txActive=false` | Task dispatched to a new thread; parent transaction does not follow | Open a transaction on the worker if business logic needs it; never copy ThreadLocal |
| SQL in writer commits even though parent chunk rolls back | Writer uses a different data source/transaction manager, `REQUIRES_NEW`, or async call | Unify transaction manager and data source; review propagation/async boundary |
| `@Transactional` method does not open a transaction as expected | Self-invocation `this.method()` bypasses proxy, or method is not proxied | Call through a Spring-managed bean/proxy properly or use `TransactionTemplate` |
| Database pool exhausted as concurrency increases | Each worker holds a connection, plus metadata/secondary transactions | Measure pending pool requests, lower concurrency, or size resources appropriately |
| Same step logs appear across multiple threads | Multiple chunks belong to one `StepExecution` | Normal behavior; add thread and chunk correlation for investigation |
| Restart produces duplicate/missing records | Shared reader checkpoint mismatches out-of-order commits | Diff source/target IDs, make writes idempotent, or switch to partitioning |
| HTTP side effects duplicated after retry | HTTP calls sit outside JDBC transactions | Idempotency keys, outbox, deduplication |
| Transaction stays open while worker pool sits idle | Code holds transaction open waiting on async work or slow I/O | Shorten transactions; avoid waiting on external tasks inside transactions |
| Thread pool leaks state from previous request/step | Custom ThreadLocal/MDC set without cleanup | Clean up in `finally`; let Spring manage transaction resources |

## 14. Practice Exercises and Verification Criteria

**Exercise 1 — Chunk transactions.** Create a step with `chunk(50)` and a 4-worker pool; log `Thread.currentThread().getName()` alongside `TransactionSynchronizationManager.isActualTransactionActive()` inside the writer. Confirm multiple workers process chunks with active transactions and multiple chunks share one `StepExecution`.

**Exercise 2 — Proving transactions do not auto-propagate.** Inside a chunk, submit a callback to another executor; log `isActualTransactionActive()` on both threads. Then use `TransactionTemplate` or a proxied `@Transactional` bean on the worker; confirm the worker gets its own transaction. Use `CompletableFuture.join()` to verify errors surface, without treating the two transactions as atomic.

**Exercise 3 — Independent rollback.** Let chunk A write successfully while chunk B intentionally throws `RuntimeException` in the writer. Inspect A's committed data, `rollbackCount` metadata, and step status. Avoid asserting A and B receive fixed item ranges if the reader shares a cursor.

**Exercise 4 — Restart testing.** Induce failure while multiple chunks are in flight; restart the exact same `JobInstance`. Compare the **set of business keys** between input and output: missing items, duplicates, out-of-order commits, and repeated side effects. If safety cannot be guaranteed, try designing fixed-range partitioning.

**Exercise 5 — Resource testing.** Run 1, 2, 4, and 8 workers (subject to effective throttling) on the same dataset; measure throughput, DB connection pool pending waits, lock waits, retries, rollbacks, and total duration. Stop increasing concurrency when metrics show contention outweighs gains.

**Self-check questions:**

- Why can one `StepExecution` have multiple concurrent transactions?
- Does `@Transactional(REQUIRED)` on a newly spawned worker thread join the parent chunk's transaction?
- How does `REQUIRES_NEW` differ from submitting an async task?
- When is `SynchronizedItemStreamReader` insufficient for restart requirements?
- Why do MDC and transactions both rely on thread-bound context yet **cannot substitute for each other**?
- When are partitioning or outbox needed to preserve correctness?

## 15. References

- [Spring Framework — TransactionSynchronizationManager](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronizationManager.html)
- [Spring Framework — Understanding the Spring Framework's Declarative Transaction Implementation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Spring Framework — TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Restarting a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)

> **Version and implementation note:** Examples target Spring Batch **5.2.x** and imperative Spring transactions; packages, concurrency configuration APIs, and observability integrations may vary in Spring Batch 6 or with specific transaction managers. This is educational and architectural material and does not replace testing against your project's readers, writers, and databases.

**Takeaway:** Spring Batch transactions are managed on **the thread executing the work**, along chunk/tasklet boundaries and the configured transaction manager. New worker threads do not automatically inherit the caller's transaction; each chunk commits or rolls back independently. Safe scaling requires controlling resources, propagation, thread safety, idempotency, and restartability verified against real data.
