# When to Use Local Chunking in Spring Batch?

> **Chapter:** Scaling Decision Matrix  
> **Scope:** `SPRING_BATCH_SCALING_OPERATIONS` — choosing how to scale Spring Batch for high-volume workloads; evaluating multi-threaded steps, parallel steps, partitioning, distributed processing, thread safety, retry/restart, and operational feasibility under real resource budgets.
>
> **Version covered:** Local chunking is a dedicated feature introduced in **Spring Batch 6.0**. The `ChunkTaskExecutorItemWriter` examples here follow Spring Batch 6.x; verify your target version's API before applying.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what local chunking is and distinguish it from a sequential chunk-oriented step and a `multi-threaded step`.
2. Use the decision matrix to identify workloads that benefit from local chunking and when to prefer local partitioning, parallel steps, or remote chunking.
3. Understand the exact responsibilities of `ChunkTaskExecutorItemWriter`, `ChunkProcessor`, `TaskExecutor`, and `TransactionTemplate`.
4. Estimate rate limits, thread pools, queues, heap usage, and database connections from measured metrics.
5. Define acceptance criteria for correctness across retries, restarts, worker failures, crashes, and multi-chunk coordination.

## 1. Terminology: Local Chunking Is Not Merely Chunk Processing on One Machine

In Spring Batch, basic **chunk-oriented processing** reads items one by one, optionally transforms them with an `ItemProcessor`, groups them into a chunk, and writes them with an `ItemWriter` at a commit interval. By default, a chunk-oriented step runs sequentially on a single thread. Specifying `chunk(200)` only sets the processing/commit size; **it does not create parallelism**.

Starting in **Spring Batch 6.0**, **local chunking** (local chunking of a step) has a narrower, specific meaning: chunks are handed off to multiple **worker threads inside the same JVM** via `ChunkTaskExecutorItemWriter` and a `TaskExecutor`. Each worker uses a `ChunkProcessor` to process its received chunk; the driving step coordinates dispatch and aggregates results. No message broker or separate worker process on another host is required.

```mermaid
flowchart LR
    subgraph JVM["Single JVM running Spring Batch"]
        R["Step / ItemReader<br/>reads and forms chunks"] --> D["ChunkTaskExecutorItemWriter<br/>dispatches chunks to TaskExecutor"]
        D --> Q["Executor + queue"]
        Q --> W1["Worker 1<br/>ChunkProcessor + transaction"]
        Q --> W2["Worker 2<br/>ChunkProcessor + transaction"]
        Q --> W3["Worker 3<br/>ChunkProcessor + transaction"]
        W1 --> O[("Data target")]
        W2 --> O
        W3 --> O
        W1 --> A["Aggregate results in step"]
        W2 --> A
        W3 --> A
    end
```

**Three easily confused concepts:**

| Concept | What happens? | Parallel? |
|---|---|---|
| Sequential chunk step | `ItemReader` → `ItemProcessor` → `ItemWriter`, processing and committing each chunk sequentially. | No, unless configured with another mechanism. |
| Multi-threaded step in Spring Batch 6.x docs | Uses `TaskExecutor` on the step to run `ItemProcessor` concurrently; reading and writing items remain coordinated sequentially on the main thread. | Yes, primarily at item processing. |
| **Local chunking in Spring Batch 6.x** | `ChunkTaskExecutorItemWriter` dispatches the **entire chunk** to a `ChunkProcessor` running on a worker thread; the delegate can manage its own transaction. | Yes, at the chunk level. |

This is why local chunking makes sense when processing and writing **each chunk** is expensive and independent of other chunks, yet you still want to keep a single deployment process.

## 2. When to Choose Local Chunking?

Local chunking is the best fit when all **five conditions** below hold.

1. **Chunks are business-independent.** One chunk can be processed, written, and retried without waiting sequentially for the previous chunk's outcome. For example, normalizing orders by ID and upserting each record; completion order does not matter.
2. **Enough work sits on the worker side.** Processing and writing each chunk takes significantly longer than dispatching the chunk, collecting results, and managing threads. Work can be CPU-bound (complex computation, mapping) or I/O-bound with independent operations.
3. **Reading data is not an insurmountable bottleneck.** Local chunking still relies on a single source supplying chunks; if the reader already consumes almost all wall time, adding workers rarely helps.
4. **One JVM has sufficient resources and a single deployment domain suffices.** You have spare CPU cores, RAM, DB connections, or API quota; scaling across nodes is not strictly required.
5. **Transactions and retries can be controlled at the worker-chunk level.** `ChunkProcessor` is designed with its own transaction boundaries and idempotency; operations can test mid-run worker failures.

### Signals to Consider It

- Measurements show the reader produces chunks faster than the writer consumes them; a work queue can exploit parallelism.
- Chunks write to independent keys/records without contending on a global lock or a single serialized resource.
- The problem calls for avoiding messaging middleware and multi-process operations, yet a single sequential step misses its SLA window.
- Logic requires a transaction around write/transform operations *on the worker thread*; local chunking lets the delegate explicitly manage that transaction.
- Increasing chunk size no longer yields meaningful gains while profiling shows idle CPU cores.

### Signals Against Choosing It

- **Spring Batch prior to 6.0:** There is no official `ChunkTaskExecutorItemWriter` for this local chunking mechanism. Evaluate sequential chunk steps, multi-threaded steps, or local partitioning per your version's API, or plan an upgrade.
- **Strict ordering required:** For example, ledger posting requiring every update in timestamp order where balances depend on prior items; out-of-order chunk completion breaks invariants.
- **Reader or single source is saturated:** DB scans or network links are already maxed out; adding concurrent writers may degrade overall throughput.
- **Single write target is lock-serialized:** Even with 8 workers, all of them still queue behind the same table lock, single file, or low-quota API.
- **Must scale across multiple hosts:** Local chunking does not offload work to other hosts; remote chunking or remote partitioning is better suited for multi-node capacity.
- **Independent checkpoints/restarts needed per data slice:** Local partitioning creates a separate `StepExecution` per partition and is usually cleaner when inputs split naturally by ID ranges, files, or tenants.
- **At-least-once side effects are unhandled:** If a crash occurs after a worker commits but before metadata checkpoints, rerunning may duplicate writes. Proper idempotency/deduplication must come first.

## 3. Decision Matrix Across Models

| Criterion | Sequential chunk | Multi-threaded step (6.x) | **Local chunking (6.x)** | Local partitioning | Remote chunking |
|---|---|---|---|---|---|
| Work organization | One step processing chunks sequentially | `ItemProcessor` runs concurrently; read/write still coordinated on main thread | **Workers execute `ChunkProcessor` for each chunk** | Splits input into partitions and runs separate steps | Manager reads and sends chunks over middleware to remote processes |
| Distributed across JVMs | No | No | **No** | Can be local or remote depending on `PartitionHandler` | Yes |
| Implementation effort | Low | Low–medium | **Medium: must manage delegate, worker transactions, and executor** | Medium–high: partitioner, scopes, data splitting | High: messaging, workers, monitoring |
| Data reader | Single reader | Single main-thread reader in the 6.x model | **Single chunk source coordinated inside the step** | Separate reader per partition when appropriately designed | Manager reads and distributes items |
| Unit of distribution | Item/chunk one by one | Item processing | **Chunk** | Step execution per partition | Chunk on remote processes |
| Transaction / fault tolerance | Framework manages chunks when properly configured | Must mind processor transactions on workers | **Delegate `ChunkProcessor` must manage its own transaction/retry/skip** | Each worker step configures its own transaction/retry | Requires coordinating error handling and message delivery |
| Key strength | Simple, easy to debug/restart | Leverages CPU in item processing | **Concurrent chunk processing/writing without a broker** | Parallel reading, per-partition checkpoints | Horizontal scale, isolates manager and worker resources |
| When preferred | Already meets SLA or needs ordering | Time spent in processor, fast writer | **Time spent in chunk work, reader has headroom** | Clearly partitionable input, want parallel reads | Need multiple JVMs, expensive workers, messaging overhead acceptable |

*Version note:* The table describes multi-threaded step behavior per the Spring Batch **6.x** documentation. Do not assume these threading details match all 4.x/5.x versions.

### Decision Tree

```mermaid
flowchart TD
    A["Measured sequential baseline?"] -->|No| B["Measure read/process/write, DB, heap, SLA"]
    B --> A
    A -->|Yes| C{"Baseline meets SLA?"}
    C -->|Yes| D["Keep sequential chunk step"]
    C -->|No| E{"Using Spring Batch >= 6.0?"}
    E -->|No| F["Consider multi-threaded step / partitioning<br/>or controlled version upgrade"]
    E -->|Yes| G{"Need to run across multiple JVMs?"}
    G -->|Yes| H["Evaluate remote chunking / remote partitioning"]
    G -->|No| I{"Input splittable into independent slices and<br/>need parallel reads / partition checkpoints?"}
    I -->|Yes| J["Prefer testing local partitioning"]
    I -->|No| K{"Independent chunks, worker-bound,<br/>transactions + idempotency designed?"}
    K -->|Yes| L["Test local chunking in staging"]
    K -->|No| M["Optimize reader, I/O, logic, and correctness"]
```

This tree is an initial filter, not a substitute for benchmarks. A system can satisfy multiple branches; only acceptance testing with real data determines the final configuration.

## 4. Local Chunking Configuration Example in Spring Batch 6.x

Example: read unaggregated orders in chunks of roughly 200 orders; workers write independent orders to the database. `ItemStreamReader<Order>`, `JdbcBatchItemWriter<Order>`, `JobRepository`, and transaction manager beans are assumed to be configured separately. `Order` is an illustrative domain type.

### 4.1. Bounded Worker Pool

```java
@Configuration
class LocalChunkingConfig {

    @Bean("localChunkExecutor")
    ThreadPoolTaskExecutor localChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("local-chunk-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(120);
        // Spring manages initialize/shutdown for the bean.
        return executor;
    }

    @Bean("localChunkWriter")
    ChunkTaskExecutorItemWriter<Order> localChunkWriter(
            @Qualifier("localChunkExecutor") ThreadPoolTaskExecutor executor,
            ChunkProcessor<Order> workerChunkProcessor) {
        return new ChunkTaskExecutorItemWriter<>(workerChunkProcessor, executor);
    }

    @Bean
    Step localChunkStep(
            JobRepository jobRepository,
            @Qualifier("batchTransactionManager")
                PlatformTransactionManager batchTransactionManager,
            ItemStreamReader<Order> orderReader,
            @Qualifier("localChunkWriter")
                ChunkTaskExecutorItemWriter<Order> localChunkWriter) {

        return new StepBuilder("localChunkStep", jobRepository)
                .<Order, Order>chunk(200)
                .transactionManager(batchTransactionManager)
                .reader(orderReader)
                .writer(localChunkWriter)
                .build();
    }
}
```

Key difference from a multi-threaded step: do not call `.taskExecutor(executor)` on `StepBuilder` expecting local chunking; the `TaskExecutor` is passed to **`ChunkTaskExecutorItemWriter`** to execute `ChunkProcessor`s.

A pool of four workers and a queue of eight tasks are experimental starting values, **not** universal defaults. If multiple jobs run concurrently, effective concurrency is the sum across all active pools; account for shared heap, DB pool, and service quotas.

### 4.2. Delegate Managing Transactions and Errors in Workers

```java
@Bean
ChunkProcessor<Order> workerChunkProcessor(
        JdbcBatchItemWriter<Order> jdbcWriter,
        @Qualifier("businessTransactionManager")
        PlatformTransactionManager businessTransactionManager) {

    TransactionTemplate workerTransaction =
            new TransactionTemplate(businessTransactionManager);

    return (chunk, contribution) -> {
        try {
            workerTransaction.executeWithoutResult(status -> {
                try {
                    // Executes inside a transaction bound to the worker thread.
                    jdbcWriter.write(chunk);
                } catch (Exception ex) {
                    throw new IllegalStateException(
                            "Unable to write order chunk", ex);
                }
            });

            // Record success only after the transaction callback completes.
            contribution.incrementWriteCount(chunk.size());
            contribution.setExitStatus(ExitStatus.COMPLETED);
        } catch (RuntimeException ex) {
            contribution.setExitStatus(
                    ExitStatus.FAILED.addExitDescription(ex));
            throw ex; // Do not swallow errors so the step cannot report false success.
        }
    };
}
```

**Example limitations:** This is a minimal configuration: the delegate simply writes the chunk and **fails the entire chunk** on error. If you need retry, backoff, skip, or chunk scanning, you must design and test them **inside the `ChunkProcessor` delegate**. The Spring Batch 6.x documentation explicitly notes that `ChunkTaskExecutorItemWriter` and the driving step **do not** automatically apply those fault-tolerance policies on behalf of the delegate. The worker executor also has its own lifecycle managed by the application.

`TransactionTemplate` starts a transaction on the thread executing the callback. You cannot assume the driving step's transaction automatically propagates to worker threads: Spring transaction contexts are thread-bound. If the writer calls an external non-DB API, a JDBC transaction cannot automatically roll back that external API side effect.

Use the transaction manager matching the `DataSource` used by `JdbcBatchItemWriter`. If the job repository and business database participate in separate transactions, metadata updates and business writes are **not atomic by default**. Prepare idempotency or configure distributed transactions when the business strictly requires it.

### 4.3. Idempotent Output Design

For a projection table keyed by business identifier `order_id`, a PostgreSQL pattern looks like:

```sql
-- Example business DDL; not Spring Batch metadata schema.
CREATE TABLE order_projection (
    order_id BIGINT PRIMARY KEY,
    calculated_amount NUMERIC(18, 2) NOT NULL,
    business_date DATE NOT NULL
);

-- Re-running the same order_id updates to the same result.
INSERT INTO order_projection(order_id, calculated_amount, business_date)
VALUES (:orderId, :calculatedAmount, :businessDate)
ON CONFLICT (order_id)
DO UPDATE SET
    calculated_amount = EXCLUDED.calculated_amount,
    business_date = EXCLUDED.business_date;
```

`ON CONFLICT` is PostgreSQL-specific syntax; design the key and equivalent statement for your DBMS. An upsert is only safe when the computation is deterministic for a fixed input version. For balance increments, payment creation, or event emission, upserting by ID alone may be insufficient: you need a deduplication/event ID key, an outbox, or a ledger capable of detecting replays.

## 5. Performance: When Does Parallelism Truly Pay Off?

### 5.1. Measure the Bottleneck First

Break execution time into:

- `T_read`: time to read and prepare a chunk, including queries, deserialization, and coordination overhead.
- `T_work`: time to process/write one chunk on a worker, including I/O, transactions, and retries.
- `T_commit/metadata`: writing checkpoints and updating `StepExecution` and `ExecutionContext`.
- `T_queue`: waiting on the executor due to busy workers, task rejections, or thread starvation.

Measure **job-wide throughput** (items/s, wall time) alongside p50/p95/p99 chunk latency; CPU utilization alone is not enough. Also monitor SQL pool active/idle/wait counts, DB lock time, GC pauses, heap usage, thread states, and optimistic-locking/retry errors.

From ideal capacity, if the reader supplies at most `R` items/s, each worker processes `W` items/s, and there are `P` workers, maximum throughput is bounded by:

```text
actual_throughput <= min(R, P × W, DB/API_capacity)
```

This is an *estimated ceiling* before subtracting dispatch, transaction, contention, GC, and rollback costs. If the reader only produces 1,200 items/s while four workers already provide 2,000 items/s combined capacity, scaling to eight workers still cannot break the 1,200 items/s ceiling.

A second Amdahl example: baseline measurements show 20% of time is sequential and 80% splits evenly across workers. With four workers:

```text
ideal_speedup = 1 / (0.20 + 0.80 / 4) = 2.5x
```

Real-world speedup is usually lower due to DB/lock contention, queuing, object allocation, and transactional overhead.

### 5.2. How Chunk Size and Queue Affect Heap

Let `C` be items per chunk, `P` be worker count, `Q` be queue capacity, and `S` be the in-memory size of one item. A rough first-order approximation for queued and in-flight item data is:

```text
M_queued_and_active ≈ (P + Q) × C × S
```

For example, with `P=4`, `Q=8`, `C=200`, and an average item size of `2 KiB`, raw item payloads reach roughly `4.7 MiB`; object graphs, collections, serializers, reader/writer buffers, and GC make actual heap consumption larger. Measure heap under stress tests rather than treating this formula as a hard cap.

Chunks that are too small generate excessive transactions/dispatches; chunks that are too large delay checkpoints, bloat heap, make full-chunk retries costly, and prolong locks. There is no universal "optimal chunk size." Benchmark a matrix such as `50, 200, 500` across pool sizes `1, 2, 4, 8` while keeping dataset, hardware, and connection pools constant.

### 5.3. Do Not Provision More Workers Than Downstream Dependencies Support

- CPU-bound: start near available cores and monitor container CPU quotas, GC, and context switches.
- I/O-bound: you may test more workers than cores **if** the DB/API is not saturated and backpressure is in place.
- JDBC: if four workers open four concurrent transactions and a coordinator thread also needs a connection, `maxPoolSize=4` can cause waits or deadlocks depending on execution paths. Measure **total** demand and leave headroom for metadata, health checks, and other applications.
- Executor: queues must be bounded; track active threads, queue depth, rejected tasks, wait times, and shutdown drains. Do not assume tasks rejected by an executor are automatically retried safely.
- Write target: if every chunk updates the same aggregate row or hot index, adding workers usually increases lock contention.

## 6. Thread Safety, Ordering, and Transactions

### Sequential Reads Do Not Make Everything Else Safe by Default

Local chunking separates chunk production from worker processing. Objects accessed inside `ChunkProcessor` are typically **shared across threads**, so:

- Avoid singletons holding mutable fields like `currentOrder`, `buffer`, `lastProcessedId`, or an unsynchronized shared `SimpleDateFormat`.
- Keep each chunk and transformed output in local variables; use thread-safe components or create per-worker instances via a factory when needed.
- Do not track progress in static counters instead of Spring Batch metadata.
- Ensure business logic and writers do not depend on **chunk completion order**. Chunk 5 can commit before chunk 4.
- For JDBC writers, verify configuration, transaction managers, parameter binding, and thread safety of any custom delegates—never infer safety from class names alone.

### Transactions and Restarts Demand the Highest Caution

In local chunking, the coordinator thread's transaction **does not automatically cover** work executed on worker threads. The delegate owns commit and rollback boundaries. Consider this scenario:

```mermaid
sequenceDiagram
    participant M as Step/metadata
    participant W as Worker chunk
    participant DB as Business DB
    M->>W: Dispatch chunk C
    W->>DB: Write chunk C results
    DB-->>W: Commit succeeds
    W-->>M: Report outcome
    Note over M: JVM crashes before<br/>metadata checkpoint completes
    M->>W: Restart/replay chunk C
    W->>DB: Rewrite C (must be idempotent)
```

Never claim **exactly-once** semantics merely because transactions or `JobRepository` exist. Explicitly define business keys, replay behavior, writer idempotency, and metadata update ordering. If a crash happens anywhere between a business commit and a metadata checkpoint, the job must have a reliable recovery path.

**Retry and skip** must also be tailored per failure mode:

| Failure | Recommended handling |
|---|---|
| Transient DB deadlock/timeout | Bounded retry with backoff inside the delegate; verify rollback before retrying. |
| Deterministic item validation error | Audited skip/dead-letter policy rather than silently skipping an entire chunk. |
| Data source failure or corrupted serialization | Fail clearly and capture diagnostic context; do not retry indefinitely. |
| JVM dies between commits | Restart and reconcile written items; idempotency protects against replay. |
| Worker fails yet manager marks `COMPLETED` | Test specifically to catch swallowed exceptions or mis-aggregated `StepContribution`/`ExitStatus`. |

## 7. Pre-Selection Testing Checklist

Run the checks below **in a clone/staging environment with representative data**. Keep a sequential chunk baseline for comparison.

| Test | Setup and expectation |
|---|---|
| Sequential baseline | Record total runtime, items/s, DB CPU/locks, heap, connection count, and errors. |
| Scaling curve | Run 1, 2, 4, 8 workers with fixed chunk size; measure real speedup and spot saturation. |
| Chunk size tuning | Test 50, 200, 500 items/chunk at the best pool size; measure transactions/s, p95, heap, and rollback cost. |
| Queue pressure | Feed input faster than workers drain it; observe queue depth, rejections, memory, and backpressure behavior. |
| Correctness | Compare ID sets, monetary totals, and checksums/counts between baseline and local chunking; zero duplicates or missing records. |
| Ordering | Deliberately delay one chunk behind a later chunk; verify business outputs do not depend on completion order. |
| Transaction rollback | Force a chunk to throw `SQLException` mid-write; verify the worker transaction rolls back cleanly. |
| Crash restart | Kill the JVM after some workers commit, restart the **same JobInstance** per restart policy; reconcile DB output against baseline. |
| Retry/skip | Inject transient failures and unrecoverable bad records; verify attempt counts, backoff, final status, and quarantine records. |
| Shutdown | Perform controlled job stop and worker pool shutdown; verify no dangling threads/connections and in-flight work is recorded accurately. |
| Mixed load | Run alongside other jobs sharing the DB/pool; confirm local chunking does not push other workloads past SLA. |

Define **GO** criteria before benchmarking, for example: at least a 25% wall-time reduction on representative workloads; exact checksum/count match; zero duplicates under fault injection; and p95 chunk latency, DB lock waits, heap, and connections within system thresholds. That 25% figure is an **illustrative engineering threshold**, not a Spring Batch guarantee.

Stop or declare **NO-GO** if performance gains do not justify operational risk, data depends on ordering, safe restartability breaks, or contention spikes. Keeping a sequential chunk step is completely valid whenever it meets the SLA.

## 8. Applied Scenario

**Problem:** Every night, read 2 million orders and compute final pricing. Each order is independent; the PostgreSQL source is indexed by `(business_date, id)`; output is upserted by `order_id`. The system runs on a single 8 vCPU / 16 GiB RAM pod, and the DB allows up to 12 connections for batch workloads.

**Hypothetical baseline:**

- Sequential chunk step processes 400 orders/s; SLA requires completion within 90 minutes (at least ~371 orders/s excluding overhead).
- The reader can supply 2,000 orders/s, while worker transformation/writing accounts for most of the time.
- 6 vCPUs are free from other workloads; multi-pod execution is not required.

**Decision:** Do not adopt local chunking solely because the workload has 2 million orders—the 400 orders/s baseline gives an ideal runtime of `2,000,000 / 400 ≈ 83.3` minutes, which *already meets* the 90-minute SLA if real measurements are stable and account for startup/cleanup time. Keeping the sequential model is the lighter choice.

If production-like benchmarks show actual runtime hits 110 minutes under peak load, or if the SLA tightens to 45 minutes, local chunking becomes a strong candidate: items are independent, the reader has headroom, and a single JVM has spare resources. Test pools of 2 and 4 workers, chunk size 200, and queue 8; measure DB lock waits, connection pools, and correctness before scaling further. If throughput hits the 2,000 orders/s reader ceiling, adding workers will not help.

**Variant requiring a different choice:** If orders must be read across 16 independent tenants, the reader itself is the bottleneck, and you need to retry individual tenants without re-reading completed ones, **local partitioning** is usually a better fit. If computation requires dozens of nodes because one pod's CPU is insufficient, evaluate **remote chunking** or **remote partitioning** with explicit orchestration and idempotency plans.

## 9. Common Decision Mistakes

- **Confusing `.chunk(500)` with parallelism:** A commit interval of 500 does not create extra workers.
- **Confusing step `.taskExecutor(...)` with local chunking:** In Spring Batch 6.x, the configuration and what runs on worker threads differ; verify the exact execution model.
- **Forgetting version differences:** Pasting `ChunkTaskExecutorItemWriter` configuration into a 5.x project and treating compilation errors as a minor dependency issue.
- **Assuming the driving step handles all fault tolerance:** A local chunking delegate must manage its own transactions, retries, and skips; test real failures rather than trusting a single `COMPLETED` run.
- **Sizing pools and queues unboundedly:** Heap grows, DB pools exhaust, and most time is spent waiting in queues or locks instead of doing work.
- **Using a singleton writer with per-chunk mutable state:** Race conditions appear only under heavy load and are notoriously hard to reproduce.
- **Ignoring retries after commit:** A worker committing before metadata checkpoints can lead to chunk replay.
- **Hiding tail latency behind averages:** p99 latency, connection wait times, and the slowest chunk often determine wall time.
- **Choosing local chunking when the reader is the bottleneck:** Workers sit idle, system complexity rises, and SLA does not improve.

## 10. Self-Check Questions

1. **Can Spring Batch 5.2 use `ChunkTaskExecutorItemWriter` out of the box?** No. Local chunking via this API was introduced in 6.0; verify your version and carefully evaluate an upgrade.
2. **Why does local chunking fit a writer that needs a transaction on the worker thread?** Because `ChunkProcessor` directly owns the transaction inside the worker thread rather than relying on the coordinator thread's transaction.
3. **If the writer takes 90% of runtime but the DB is already saturated, should you scale from 4 to 16 workers?** No. Adding workers can worsen lock and connection waits; measure total capacity and resolve the write-target bottleneck first.
4. **What if two chunks update the same aggregate row in a mandatory order?** Local chunking is unsuitable unless you redesign consistency, group the data, or serialize those updates.
5. **What happens if a worker commits and the JVM crashes before the checkpoint?** The chunk may run again on restart; writes must be protected by idempotency/deduplication and reconciled afterward.
6. **When is local partitioning better?** When inputs can be split by ID range, file, or tenant, requiring parallel readers and independent per-partition checkpoints/restarts.

## References

- [Spring Batch 6.1 — Scaling and Parallel Processing, Local Chunking section](https://docs.spring.io/spring-batch/reference/scalability.html): definition of local chunking, `ChunkTaskExecutorItemWriter`, `ChunkProcessor`, and transaction/fault-tolerance responsibilities.
- [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): introduction of the feature in 6.0; comparison with multi-threaded steps, parallel steps, partitioning, and remote chunking.
- [Spring Batch — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): read/process/write, chunk boundaries, and commit intervals.
- [Spring Batch — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring.html): transaction manager, metadata checkpoints, and risks when repository and business DBs do not share a transaction.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): restart policies and step state management.

> **Selection rule:** Use local chunking only when benchmarks show **chunk processing/writing is the parallelizable bottleneck**, a single JVM has spare resources, chunks execute independently, and the transaction/retry/restart path has been proven via fault injection. If the baseline already meets the SLA or the reader/write target is the true limit, optimize directly at that bottleneck.
