# Transaction Propagation on Worker Threads in Spring Batch

When scaling Spring Batch using multi-threaded steps, parallel steps, partitioning, or distributed workers, the critical question is: **which thread is running the transaction, who creates that transaction, and which operations actually belong to its commit/rollback boundary?**

A data-loss-prone misconception is assuming that the task-submitting thread's transaction automatically travels along with the task to a `TaskExecutor`, `@Async`, or `CompletableFuture` thread. With Spring's standard imperative transaction mechanism (built on `PlatformTransactionManager` and `ThreadLocal`), this **does not happen automatically**. Each worker needs a transaction established properly on **the thread executing the work**. Values like `Propagation.REQUIRED`, `REQUIRES_NEW`, `MANDATORY`, etc., are evaluated **against the transaction active on the thread calling the method**, not a transaction existing on some other thread.

This lesson belongs to the **Thread Safety** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, serving the goal of scaling large data workloads while maintaining thread safety, retry/restart reliability, business correctness, and operability. After this lesson, you should be able to distinguish transaction boundaries across threads, configure workers appropriately, detect operations excluded from a commit, and verify behavior with realistic failure tests.

## 1. How Is Transaction Context Bound to a Thread?

In Spring's imperative transaction model, `TransactionSynchronizationManager` uses thread-bound state to track bound resources, synchronizations, and transaction attributes. When a call passes through Spring's transaction interceptor:

1. The interceptor selects the transaction manager and reads `@Transactional`/`TransactionAttribute` settings.
2. Spring checks whether **the current thread** already has an eligible transaction.
3. If needed, the transaction manager opens a transaction and binds resources to that thread's context.
4. Business code executes on that thread, and compatible operations participate in the transaction.
5. When the call finishes, the interceptor/transaction manager commits or rolls back according to outcome and rules, then clears the bound context.

This applies to standard imperative transactions. **Reactive transactions** use `ReactiveTransactionManager` and reactive context (Reactor Context) under a different mechanism; imperative `ThreadLocal` assumptions must not be projected onto Reactor streams.

### Diagram: Caller Transaction Does Not Automatically Propagate to Worker

```mermaid
sequenceDiagram
    participant C as Caller thread
    participant TX as Transaction manager
    participant E as TaskExecutor
    participant W as Worker thread
    participant DB as Database
    C->>TX: Begin transaction A
    C->>DB: Write data inside A
    C->>E: submit(task)
    E-->>C: Task accepted
    E->>W: Run task on another thread
    Note over W: Does not inherit transaction A
    W->>TX: Call @Transactional(REQUIRED) service
    TX-->>W: Begin transaction B
    W->>DB: Write data inside B
    W->>TX: Commit or roll back B
    C->>TX: Commit or roll back A
    Note over C,DB: A and B have independent lifecycles
```

Transactions **A** and **B** in the example do not form a single atomic transaction. Transaction A can roll back while B already committed, or B can roll back while A commits. Overlapping timestamps, method names, trace IDs, or `JobExecutionId` do not alter this rule.

**Distinguish these two statements:**

- "A worker does not inherit the caller's transaction" is true for standard Spring imperative transactions.
- "A worker always runs without a transaction" is **false**: Spring Batch can start a chunk transaction directly on the worker thread, or a service called through Spring AOP can open a separate transaction on the worker.

## 2. What Actually Crosses a `TaskExecutor`?

`TaskExecutor`, `ExecutorService`, `CompletableFuture.runAsync(...)`, and `@Async` primarily decide **where and when a task runs**. By default, they do not transfer all thread-bound state from the caller thread to the worker.

| Component/context | Automatically propagates imperative transaction? | Notes |
| --- | --- | --- |
| `TaskExecutor.execute(runnable)` | **No** | Runnable executes on a thread chosen by the executor; caller's transaction does not transfer |
| `ExecutorService.submit(callable)` | **No** | `Future` delivers return values/errors, does not carry a JDBC transaction |
| `CompletableFuture.supplyAsync(...)` | **No** | May use the common pool or a specified executor; thread-boundary propagation is the same |
| `@Async` | **No** | Method runs on an executor; proper `@Transactional` can start a transaction on that thread |
| `@StepScope` | **Not a transaction propagation mechanism** | Scoped to `StepExecution`, does not provide a shared transaction across threads |
| `TaskDecorator` copying MDC/tracing context | **No** | Observability context can propagate, yet transactions/resources do not join automatically |
| Worker Step in partitioning | Has its own transaction when chunk Step is properly configured | Spring Batch sets up the transaction where the worker executes chunks |
| Remote worker in another JVM | **No** | Cannot ship a local JDBC transaction directly across a message broker like a Java variable |

Even if a library uses `InheritableThreadLocal` for auxiliary metadata, that does not make a JDBC connection or Spring transaction an object whose ownership can simply move to a thread pool. **Never manually copy** `TransactionSynchronizationManager`, `ConnectionHolder`, or `EntityManager` via `TaskDecorator` or internal reflection to "preserve a transaction." These resources carry thread, lifecycle, and consistency constraints that context copying does not solve.

When correlation IDs, tenant IDs, or trace IDs must be carried across, pass them as immutable data or use library-supported context propagation. Remember that **correlation context and transaction context are two distinct concepts**.

## 3. Meaning of Transaction Propagation on a Worker Thread

`Propagation` answers "which transaction will this method call use?" **at the moment the interceptor runs on the current thread**. If the caller has a transaction but the worker does not, the caller's transaction is **not** considered an "existing transaction" on the worker.

### 3.1. When the Worker Starts Without a Transaction

| Propagation | Behavior on worker | Things to note |
| --- | --- | --- |
| `REQUIRED` | Creates a new transaction | Most common case when worker method is invoked through a Spring proxy |
| `REQUIRES_NEW` | Creates a new transaction | No existing transaction to suspend; initial behavior resembles `REQUIRED` |
| `SUPPORTS` | Runs without an actual transaction | Synchronizations may still exist depending on manager config; do not treat as DB commit/rollback protection |
| `MANDATORY` | Throws an exception because no transaction exists | Useful for catching workers invoked outside expected boundaries |
| `NOT_SUPPORTED` | Runs without an actual transaction | No existing transaction to suspend |
| `NEVER` | Runs without an actual transaction | Succeeds when truly outside a transaction |
| `NESTED` | May start a new transaction when none exists | Support depends on transaction manager/resource; does not imply nested savepoints by default |

### 3.2. When the Worker Already Has a Transaction (e.g., Chunk Transaction)

| Propagation | Behavior relative to existing transaction on **worker** | Notes |
| --- | --- | --- |
| `REQUIRED` | Joins existing transaction | Exceptions or rollback-only can force the chunk transaction to roll back |
| `REQUIRES_NEW` | Suspends existing transaction and opens an independent one | Inner transaction can commit even if outer chunk rolls back; may require an extra connection |
| `SUPPORTS` | Joins existing transaction | Does not open an independent transaction |
| `MANDATORY` | Joins existing transaction | Fails fast if no transaction exists |
| `NOT_SUPPORTED` | Suspends existing transaction and runs non-transactionally | Side effects here do not roll back with the chunk |
| `NEVER` | Throws an exception because a transaction exists | Intentionally forbids running code inside a transaction |
| `NESTED` | Uses nested scope/savepoint if supported by transaction manager | Not a separate transaction on another resource; support depends on configuration |

**Do not equate `REQUIRES_NEW` with "propagating a transaction to another thread."** `REQUIRES_NEW` always starts a **new transaction wherever the method is called**. If the worker already has a chunk transaction, it starts a new transaction on that worker while suspending the chunk transaction per manager rules. If the worker has no transaction yet, it still creates a transaction on the worker, unaware of any caller transaction.

With `DataSourceTransactionManager` and JDBC, `NESTED` typically relies on savepoints when an existing transaction is active and the driver supports them. With JPA and other transaction managers, support contracts differ. Verify the actual manager in use instead of assuming all propagation modes behave identically.

### 3.3. Conditions Required for the Annotation to Work

`@Transactional` is typically applied through a **Spring AOP proxy**. Common pitfalls:

- Calling a method directly on a manually constructed `new` instance outside the Spring container.
- Self-invocation (`this.doWork()`), where interception through the proxy is bypassed in standard proxy mode.
- Annotating a method that is invoked via a call path unsupported by the proxy.
- Using a transaction manager that does not manage the target data source/resource.
- Using `@Async` without enabling async support or without going through the actual async proxy.

Therefore, merely seeing the annotation in source code **is not proof** that a transaction is active.

## 4. Java Example: New Transaction Inside a Worker

Spring Framework / Spring Batch 5+ example using the imperative model. One Spring bean service handles database work, while the dispatcher submits tasks via an executor. Notice that submitting does not carry the caller's transaction.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class OrderWorkerService {
    private final OrderRepository repository;

    public OrderWorkerService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRED)
    public void processOne(long orderId) {
        // Method invoked via Spring proxy on worker thread.
        if (!TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException("Missing worker transaction");
        }
        repository.markProcessed(orderId);
    }
}

@Service
public class OrderDispatcher {
    private final OrderWorkerService workerService;
    private final Executor batchWorkerExecutor;

    public OrderDispatcher(
            OrderWorkerService workerService, Executor batchWorkerExecutor) {
        this.workerService = workerService;
        this.batchWorkerExecutor = batchWorkerExecutor;
    }

    public CompletableFuture<Void> dispatch(long orderId) {
        return CompletableFuture.runAsync(
                () -> workerService.processOne(orderId),
                batchWorkerExecutor
        );
    }
}
```

`OrderRepository` and the `batchWorkerExecutor` bean are dependencies configured by the application. `processOne` is invoked **through a Spring bean** on the worker, giving the transaction interceptor an opportunity to open a new transaction there. `CompletableFuture` only tracks completion/failure; it does not transfer the `dispatch` caller thread's transaction to the worker.

**Important caveat:** Do not call `dispatch` from inside a transaction that has just inserted data the worker must immediately read. The worker may run **before the caller transaction commits** and fail to see the new rows, or observe unexpected state depending on isolation levels. If work must start after commit, use a post-commit coordination flow or a durable outbox/task table depending on required reliability.

You should also avoid blocking the caller thread with `join()` while holding connections or locks that the worker needs, as doing so can deadlock the application or connection pool. Completion tracking, timeouts, and error handling must be designed intentionally.

## 5. Contrast Example: `@Async` Does Not Keep the Caller Transaction

`@Async` can run methods on a Spring-managed executor. The clearest design separates **async orchestration** and **transactional service** into two beans:

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderGateway {
    private final OrderWorkerService workerService;

    public AsyncOrderGateway(OrderWorkerService workerService) {
        this.workerService = workerService;
    }

    @Async("batchWorkerExecutor")
    public CompletableFuture<Void> processAsync(long orderId) {
        workerService.processOne(orderId);
        return CompletableFuture.completedFuture(null);
    }
}
```

The application must enable async support (`@EnableAsync` or equivalent) and define an executor named `batchWorkerExecutor`. Calls to `AsyncOrderGateway.processAsync(...)` must go through the Spring proxy.

Execution sequence:

1. Caller invokes the `processAsync` proxy and receives a `CompletableFuture`.
2. `processAsync` runs on a worker thread.
3. The worker calls the `OrderWorkerService.processOne` proxy.
4. `@Transactional(REQUIRED)` opens a new transaction on the worker if none is active there.
5. The worker transaction commits or rolls back independently, and the future completes with success or failure.

Placing `@Async` and `@Transactional` on the same method can be valid under certain setups, yet splitting into two beans makes boundaries clearer and avoids relying on interceptor ordering assumptions. If the caller ignores the `CompletableFuture` or fails to observe errors, the orchestrating step may report success even though the async task failed. **Submitted does not mean processed.**

### Risky Example Involving Caller Transactions

```java
@Transactional
public CompletableFuture<Void> createThenDispatch(Order order) {
    repository.save(order);           // Not guaranteed to be committed yet.
    return asyncGateway.processAsync(order.getId());
}
```

The worker can read data before the caller commits. If the caller rolls back after the worker has written to the DB or called an API, inconsistent side effects remain. This is an **example to avoid** when worker logic depends on the caller's transactional outcome.

For tasks that must execute reliably once in business terms, a standard pattern is writing `order` and an **outbox/task** record in the same DB transaction. A background dispatcher polls committed records, runs them through workers, updates status, and allows retries using an idempotency key.

## 6. Chunk Transactions Are Created on the Step-Executing Thread

In a Spring Batch chunk-oriented Step, the framework uses the Step's configured `PlatformTransactionManager` to drive **per-chunk** transactions. When a chunk runs on a worker thread, the chunk transaction is opened and closed **on that thread**. Reader/processor/writer callbacks in the normal chunk cycle run within that chunk's transaction context.

```mermaid
flowchart TB
    S["Multi-threaded Step\nsingle StepExecution"] --> A["Thread A: chunk 1\nTransaction TA"]
    S --> B["Thread B: chunk 2\nTransaction TB"]
    S --> C["Thread C: chunk 3\nTransaction TC"]
    A --> DB["Database"]
    B --> DB
    C --> DB
    DB --> R["Per-chunk commit / rollback"]
```

Transactions `TA`, `TB`, and `TC` are **not one shared transaction spanning three threads**. Each chunk can commit or roll back at a different time. One failed chunk does not automatically roll back other chunks that already committed.

When a processor calls a service annotated `@Transactional(REQUIRED)`, the method normally joins **the active chunk transaction on that worker thread**, provided the call goes through a proxy and uses the matching manager/resource. If the method uses `REQUIRES_NEW`, it opens an independent transaction that can commit before the outer chunk commits. Therefore, overusing `REQUIRES_NEW` per item both increases overhead and can violate whole-chunk rollback semantics.

### Step Configuration Example with `TaskExecutor`

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step concurrentOrderStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> orderReader,
        ItemProcessor<InputOrder, OutputOrder> orderProcessor,
        ItemWriter<OutputOrder> orderWriter,
        TaskExecutor batchWorkerExecutor) {

    return new StepBuilder("concurrentOrderStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .taskExecutor(batchWorkerExecutor)
            .build();
}
```

This is an **illustrative Spring Batch 5.x configuration snippet**; `InputOrder`, `OutputOrder`, reader, writer, and executor must be properly defined in your project. Do not enable multi-threading with an `ItemReader` holding a cursor, offset, or mutable state without verifying its thread-safety contract and restartability. `@StepScope` provides one instance per **`StepExecution`**, not per thread; multiple threads in a multi-threaded Step can still share the same reader/processor.

Across Spring Batch versions, Step concurrency/throttling APIs may change. Do not treat `taskExecutor(...)` alone as sufficient backlog control; you must understand effective concurrency, queue capacity, data source pools, and real Step operational limits.

### Does the Processor Callback Automatically Open Its Own Transaction?

**Not by default.** In a standard chunk-oriented Step, the processor runs inside the chunk transaction, and one chunk involves multiple `process(item)` calls. That means `process()` **does not commit separately per item**. Whether an underlying service carries `@Transactional` with special propagation is a separate decision that must be explicitly verified.

A database-managed transaction also **does not** make HTTP calls, file writes, or broker sends inside a processor atomic. When a chunk rolls back, non-DB side effects may already have taken place.

## 7. Prefer Partitioning When Reader State Is Unsafe

A multi-threaded step can make multiple chunks of **the same `StepExecution`** share a reader and checkpoint. If a mutable reader does not support concurrent `read()` calls, you risk duplicate reads, skipped items, or mismatched positions on rollback/restart. Locking `read()` solves only part of the contention; chunk commit order can still diverge from read order.

**Local partitioning** has a different structure:

- The Manager Step creates partitions and a dedicated `ExecutionContext` for each partition.
- Each partition worker gets its **own `StepExecution`** and can receive its own `@StepScope` reader.
- Each worker chunk gets its own transaction on the executing thread.
- Transactions across two partitions are not combined into a single global transaction.

```mermaid
flowchart LR
    M["Manager Step"] --> P["Partitioner"]
    P --> E1["ExecutionContext P1"]
    P --> E2["ExecutionContext P2"]
    P --> E3["ExecutionContext P3"]
    E1 --> W1["Worker StepExecution P1\nchunk transactions"]
    E2 --> W2["Worker StepExecution P2\nchunk transactions"]
    E3 --> W3["Worker StepExecution P3\nchunk transactions"]
```

In an example partitioning data by `bucketId`, each worker can use `@StepScope` to read `stepExecutionContext['bucketId']` and fetch only that bucket's records. **Correctness** still requires non-overlapping partitions, a stable data snapshot, and consistent partition names across restarts.

With **parallel steps**, separate `StepExecution`s also have independent chunk/Step transactions. Those Steps might still share singleton services, DB pools, or target tables: those shared resources must be audited even though each Step has independent transactions.

## 8. Remote Workers: Local Transactions Stop at Process Boundaries

When moving to **remote partitioning** or **remote chunking**, the manager's local transaction does not cross the broker and network to a worker in another JVM. Instead, each worker uses the transaction manager in its own runtime environment.

| Stage | Typical transaction scope | Risk |
| --- | --- | --- |
| Manager creates/persists partition metadata | JobRepository/manager transaction | Persisted metadata does not prove workers processed it |
| Manager sends message | Broker transaction or separate send operation | Message send may succeed while another DB transaction rolls back |
| Worker receives message | Consumer/broker transaction/acknowledgement config | Messages may be redelivered |
| Worker processes chunk and writes DB | Worker's local transaction | Worker commits DB but fails before ack, causing chunk redelivery |
| Manager aggregates status | Transaction updating `JobRepository` | Status reflects worker reports, not an atomic distributed commit |

**At-least-once delivery** is the scenario to plan for across distributed systems: the same message/partition may be reprocessed after timeouts, worker crashes, or lost acks. Never assume exactly-once simply because Spring Batch has a `JobRepository` or methods carry `@Transactional`.

Defensive patterns:

1. Every unit of work has a stable business key or idempotency key.
2. Writers enforce unique constraints, deterministic upserts, or version checks.
3. If events must be emitted, write to an outbox in the same DB transaction as the result.
4. Workers acknowledge messages per protocol only after work is durably stored.
5. Keep status records and reconciliation capabilities when uncertain whether a task committed.

### Example Failure from Divergent Commit Timing

A worker writes an order to the DB and commits transaction `T1`. Before sending the ack back to the broker, the worker loses connectivity. The broker redelivers the message; the worker runs a second time with transaction `T2`. Both `T1` and `T2` can commit in the DB. A worker's local transaction alone cannot prevent duplicate writes here: unique keys/idempotency and safe reprocessing are mandatory.

## 9. Dangerous Anti-Patterns on Worker Threads

### 9.1. Using the Caller's `Connection` or `EntityManager` on a Worker

```java
// Anti-pattern: connection opened/bound on caller and passed to another thread.
Connection connection = dataSource.getConnection();
executor.execute(() -> useConnection(connection));
```

A specific JDBC `Connection`/`ResultSet` or JPA `EntityManager` has its own lifecycle and concurrency limits and must never be passed across threads to "share a transaction." Let each worker obtain connections through the proper data source and transaction manager inside its own transaction. A `DataSource`/connection pool is designed to be shared at the bean level; **an active transactional connection** is not automatically thread-safe to share.

### 9.2. Copying `ThreadLocal` Transaction State via `TaskDecorator`

```java
// Wrong idea: grab caller's transaction resources,
// and manually bind them to the worker via TransactionSynchronizationManager.
// Do not implement this kind of "copy transaction context" pattern.
```

`TaskDecorator` is useful for propagating trace/span/MDC or supported business metadata, not transferring ownership of a JDBC transaction. Copying bound resources easily leads to concurrent connection usage, ambiguous commit/rollback ownership, and context leaks when thread pools reuse threads.

### 9.3. Calling `REQUIRES_NEW` per Item to "Be Safer"

If every `process()` call invokes a `REQUIRES_NEW` service, those transactions commit independently of the chunk transaction. The writer may roll back the entire chunk while side effects from earlier items remain committed. Beyond data inconsistency, this pattern multiplies commits and can demand an extra connection while the outer transaction still holds one.

### 9.4. Using `MANDATORY` Assuming the Caller's Transaction Propagated to the Worker

`@Transactional(propagation = MANDATORY)` is valid only when **the worker thread already has an appropriate transaction**. If the worker runs a plain `Runnable`, the caller's transaction is not inherited, so the method can throw `IllegalTransactionStateException`. That is a design/configuration signal, not a reason to share a raw connection across threads.

### 9.5. Catching or Ignoring Exceptions in a `Future`

```java
CompletableFuture<Void> future = dispatcher.dispatch(orderId);
// Without awaiting/observing completion, worker failures
// may not propagate to the orchestrating step's failure status.
```

A `Future` or `CompletableFuture` lets you observe errors but does not merge an async task into a shared transaction. If the Batch Step finishes before mandatory tasks complete, success reporting can be wrong. Keep work inside Spring Batch-managed Steps/partitions or design explicit completion lifecycles; avoid fire-and-forget business logic inside a processor.

### 9.6. Placing `@Transactional` on Private Methods or Self-Invocations

In typical Spring AOP proxy configurations, `this.transactionalMethod()` and many internal calls bypass the proxy. The code shows the annotation, yet no transaction is applied as expected. Use a separate service bean, call through a proxy-compliant boundary, or use `TransactionTemplate` on the worker when explicit boundary control is desired.

## 10. Using `TransactionTemplate` When an Explicit Boundary Is Needed

If a worker is not orchestrated by a chunk Step but runs as an independent Java task, `TransactionTemplate` makes the transaction opened on the executing thread explicit:

```java
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class WorkerUnitOfWork {
    private final TransactionTemplate transactionTemplate;
    private final OrderRepository repository;

    public WorkerUnitOfWork(
            PlatformTransactionManager transactionManager,
            OrderRepository repository) {
        this.transactionTemplate =
                new TransactionTemplate(transactionManager);
        this.repository = repository;
    }

    public void process(long orderId) {
        transactionTemplate.executeWithoutResult(status -> {
            repository.markProcessed(orderId);
        });
    }
}
```

When `process(...)` executes **on the worker thread**, the `TransactionTemplate` callback joins an existing transaction or opens a new one under the default `REQUIRED` propagation. If executed inside a chunk already backed by the matching transaction manager, it joins the chunk transaction; otherwise, it opens a new transaction on the worker.

**Only use** `TransactionTemplate` when explicit control is needed. In a standard chunk Step, wrapping the whole processor in a template is usually redundant because Spring Batch already owns the transaction boundary. Using a transaction manager tied to the wrong data source can still create a transaction that the writer does not participate in.

## 11. Verifying Which Thread Holds the Transaction

Spring exposes APIs to inspect the current thread's transaction state:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class TransactionProbe {
    private static final Logger log =
            LoggerFactory.getLogger(TransactionProbe.class);

    public static void logHere(String stage) {
        log.info("stage={}, thread={}, txActive={}, txName={}",
                stage,
                Thread.currentThread().getName(),
                TransactionSynchronizationManager
                        .isActualTransactionActive(),
                TransactionSynchronizationManager
                        .getCurrentTransactionName());
    }
}
```

You can call `TransactionProbe.logHere("caller")` before submitting, `logHere("worker-before-service")` at the start of the `Runnable`, and `logHere("worker-in-transaction")` inside the `@Transactional` service.

Expected results in an example with a caller transaction and a plain `Runnable`:

| Observation point | Thread | Imperative transaction |
| --- | --- | --- |
| Inside `@Transactional` caller | Caller | `txActive=true` if proxy/manager opened a transaction |
| `Runnable` just started on worker, no transaction opened yet | Worker | Typically `txActive=false` |
| Inside worker `@Transactional(REQUIRED)` method | Worker | `txActive=true` once transaction is created |
| After worker method returns | Worker | Method transaction ended; typically `txActive=false` if no outer worker transaction |

In a chunk-oriented Step, `logHere` in the processor may show `txActive=true` because the framework opened the chunk transaction **on the worker**. This **does not prove** the caller's transaction propagated across threads.

This probe provides **initial signals**, not proof that all resources share the transaction: if a repository uses another data source, another transaction manager, or performs HTTP calls, `txActive=true` does not protect them. Use integration tests with a real database or production-like environment to verify rollbacks and commits.

### Avoiding High-Cardinality Metric Labels

You can log `threadName`, `stepExecutionId`, `partitionId`, and `jobExecutionId` to trace individual runs. For time-series metrics, prefer stable labels such as `step`, `worker_pool`, and `phase`; never attach per-execution IDs or per-item IDs to timers/counters because time-series cardinality can explode.

## 12. Testing Propagation and Rollback Meaningfully

A test suite must **distinguish transactional outcomes** from merely checking that a callback executed:

| Scenario | Action | What to prove |
| --- | --- | --- |
| Caller has transaction, submits non-`@Transactional` worker | Observe `txActive` on both threads | Worker does not automatically carry caller's transaction |
| Worker calls `REQUIRED` service via proxy | Write DB and finish normally | Worker gets a new transaction when none existed; writes commit |
| Worker `REQUIRED` throws `RuntimeException` | Write DB then throw error | Worker transaction rolls back per rules and real resource |
| Caller rolls back after worker committed | Intentionally throw in caller | Worker's commit does **not** automatically roll back |
| Worker `MANDATORY` without transaction | Invoke service from plain Runnable | Fails by design instead of silently starting a transaction |
| Inside chunk, `REQUIRED` service | Processor calls service during chunk callback | Uses the chunk transaction when manager/resource align |
| Inside chunk, `REQUIRES_NEW` service | Commit inner, then fail outer chunk | Inner data may persist after outer rollback; exposes risk |
| Multi-threaded Step with 4–8 workers | Inject failure into one chunk | Rolling back one chunk does not lose committed data from other chunks |
| Restart across multiple partitions | Controlled worker kill then restart | Zero missing/duplicate output; per-partition checkpoints accurate |
| Remote message redelivered | Send duplicate with same request ID | Idempotent writer, final state stays accurate |

**To catch real consistency bugs**, use a test database and independent verification queries. For instance, in a test with record `order_id=42` where the worker updates successfully and the caller rolls back, query the database to confirm the order reflects the worker's commit while the caller's intended write rolled back. Avoid tests that merely `assertTrue(isActualTransactionActive())` and declare everything working.

When writing concurrency tests, use barriers/latches to coordinate thread start times, without inducing artificial deadlocks by holding a transaction open while waiting on a worker that needs a lock held by that transaction. Repeated stress tests can expose races, while contract/framework behavior checks and code reviews remain indispensable.

### Verifying Business Results After Restart

For an input workload of N unique keys with no filtering/skipping and 1-to-1 output mapping, N output keys are expected. However, **matching counts alone is insufficient**: reconcile missing/extra keys, duplicates, business totals, and per-record field values; an upsert may show zero duplicates while silently overwriting incorrect values.

Also record `commitCount`, `rollbackCount`, `readCount`, `writeCount` per `StepExecution`, retry counts, and DB latency. Step counts do not always equal the true number of callback invocations when rollbacks/retries occur.

## 13. Measuring Transaction Bottlenecks When Adding Workers

Properly isolating transactions per thread typically increases **concurrent transactions**. Yet throughput does not scale indefinitely because DB connection pools, locks, and I/O remain finite.

| Metric | Signal |
| --- | --- |
| Active worker count, queue wait | Ability to create and execute chunks |
| Active/pending DB connections, pool wait time | Whether the pool has enough connections for both workers and `JobRepository` |
| Lock wait, deadlocks, transaction duration | Long transactions or multiple workers contending on the same keys |
| Commit/rollback counts and commit latency | Cost and stability of chunk transactions |
| Processor and writer p95/p99 latency | Whether external services, CPU, or DB are congested |
| Output items/sec throughput and wall-clock time | Overall processing goal |
| Missing/duplicate records, retry/restart counts | Ensuring correctness while tuning concurrency |

For example, suppose 12 workers run chunk transactions while an inner service uses `REQUIRES_NEW` on the same data source. A worker can hold its outer transaction's connection while requesting an additional connection for the inner transaction. If the pool has only 12 connections and every worker waits for an inner connection, there is a risk of **pool exhaustion or resource-wait deadlock**. Spring documentation recommends sizing connection pools with headroom for independent transactions; the safer default inside normal chunks is removing `REQUIRES_NEW` when independent commits are not required.

When benchmarking, vary one variable at a time—worker count, chunk size, pool size, or retry policy—and re-run on equivalent datasets. Never measure throughput by summing callback durations across threads; use job/step wall-clock time and actually completed items.

## 14. Production Checklist: Transactions on Worker Threads

- [ ] Clearly mapped boundaries for threads submitting tasks, running chunks, opening transactions, and committing/rolling back.
- [ ] Verified workers **do not rely** on inheriting the caller's transaction.
- [ ] `@Transactional` is invoked via a Spring proxy, or explicit `TransactionTemplate`/chunk boundaries are used.
- [ ] Identified which transaction manager governs each data source/resource used by workers.
- [ ] Established a propagation policy for services called inside chunks; avoided arbitrary `REQUIRES_NEW`.
- [ ] For `@Async`/`CompletableFuture`, handled completion, exceptions, timeouts, and shutdown.
- [ ] Producers do not dispatch tasks relying on **uncommitted** caller data, or use proper post-commit/outbox protocols.
- [ ] Never copy `TransactionSynchronizationManager`, `Connection`, or `EntityManager` across threads.
- [ ] Audited reader/writer/processor/listeners for thread safety matching the multi-thread/partition model.
- [ ] Understood `@StepScope` as per-`StepExecution`, not per-thread.
- [ ] Each chunk/partition has clear checkpoints and restart rules, never confusing submit with commit.
- [ ] Workers and message handlers enforce idempotency under retries, crashes, or redelivery.
- [ ] Tested caller rollback/worker commit, worker rollback/caller commit, and post-commit-pre-ack crashes.
- [ ] Measured CPU, DB pool, locks, queue waits, throughput, and business accuracy at target concurrency.
- [ ] Maintain a runbook for investigating failed workers, verifying commit state, and recovering safely.

## 15. Questions and Practice Exercises

1. A caller is inside a `@Transactional` method and calls `executor.execute(...)`. Does the worker automatically see the caller's transaction? Why or why not?
2. How do `Propagation.REQUIRED` and `REQUIRES_NEW` differ when the worker has no transaction yet? When the worker already has a chunk transaction?
3. Why can `MANDATORY` inside a worker throw an exception even when the caller is inside a transaction?
4. A multi-threaded Step runs 8 chunks concurrently: is there one shared transaction or 8 separate active transactions? How does rolling back one chunk affect others?
5. Why can `@StepScope` not replace thread-safety checks in a multi-threaded Step?
6. An `@Async` method calls a service writing to the DB while the caller just inserted data without committing yet. Describe the possible race and a safer orchestration pattern.
7. Explain why wrapping the entire processor in `TransactionTemplate` can be redundant when the processor already runs inside a chunk transaction.
8. A worker writes to the DB successfully, but the broker redelivers the message due to a lost ack. Does the local transaction prevent duplicate writes?
9. When using `REQUIRES_NEW` inside the processor across 16 workers, identify the risk with a 16-connection pool and ways to mitigate it.
10. Design a two-thread integration test proving a worker does not inherit the caller's transaction and that commit/rollback outcomes are independent.

**Takeaway:** **Transaction propagation in Spring applies to the transaction present on the executing thread**, not as an automatic transport of the caller's transaction to a worker. Spring Batch opens chunk transactions on the chunk-executing thread, while `@Transactional`/`TransactionTemplate` creates or joins transactions on the worker given proper proxies and managers. When scaling workloads, define commit boundaries per chunk/partition, guard side effects with idempotency, and verify retry/restart behavior against real data.
