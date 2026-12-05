# Local Chunking vs. Multi-Threaded Step in Spring Batch

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and distributed models. Performance only matters if we preserve **thread safety, transactions, retry/restart reliability, operability, and business correctness**.

This lesson in the **Local Chunking** chapter compares two ways of executing **the same chunk-oriented processing step**:

1. **Sequential local chunking:** a chunk-oriented `Step` running on a single execution thread at a time within one JVM.
2. **Multi-threaded step:** adding a `TaskExecutor` to a chunk-oriented `Step` so chunks execute concurrently inside **the same JVM and the same `StepExecution`**.

After this lesson, you will be able to:

- Define the exact differences between chunk size, concurrency, `TaskExecutor`, `StepExecution`, and `PartitionStep`.
- Explain why a multi-threaded step is not simply "local chunking, just faster."
- Point out risks around reader/writer state, chunk ordering, transactions, checkpoints, retries, and restarts.
- Configure both a sequential baseline and a `TaskExecutor`-backed step using Spring Batch 5.2.x Java DSL.
- Measure CPU/DB/I/O bottlenecks to decide between a multi-threaded step, sequential execution, or partitioning.
- Establish verification and rollback criteria before increasing concurrency in production.

> **Terminology:** "Local chunking" in this lesson is a **descriptive term** for chunk-oriented processing running locally within one JVM, **not a distinct Spring Batch Step/SPI class name**. A chunk-oriented step can also run multi-threaded. Do not confuse "local chunking" with **remote chunking** (sending chunks over middleware to separate worker processes) or **local partitioning** (creating multiple child `StepExecution`s with `TaskExecutorPartitionHandler`).

> **Version:** Examples target Spring Batch **5.2.x**. The 5.2 docs note that `throttleLimit` has been deprecated since 5.0; the configurations below avoid relying on that API. For Spring Batch 6.x or other versions, check your deployed version's docs/Javadoc.

## 1. Starting from a Sequential Chunk-Oriented Step

A chunk-oriented `Step` typically performs these actions:

1. Open the reader and initialize `StepExecution`/`ExecutionContext`.
2. Read items via `ItemReader.read()` until reaching the commit interval or EOF.
3. Transform each item via `ItemProcessor.process()` if configured; the processor can return `null` to filter.
4. Pass the output items to `ItemWriter.write(Chunk<? extends T>)`.
5. Commit the transaction and update metadata and checkpoints via Spring Batch machinery.
6. Continue to the next chunk; when data ends, complete the step.

```mermaid
flowchart LR
    R["Reader"] --> C1["Chunk 1: read/process/write"]
    C1 --> T1["Commit 1"]
    T1 --> C2["Chunk 2: read/process/write"]
    C2 --> T2["Commit 2"]
    T2 --> C3["Chunk 3: read/process/write"]
    C3 --> T3["Commit 3"]
```

In a **standard sequential configuration**, only one chunk moves through the step pipeline at a time. Stateful readers (cursors, offsets, pages), writers, and processors are never invoked concurrently by this step itself.

### Spring Batch 5.2.x Baseline Example

```java
@Bean("sequentialPaymentStep")
Step sequentialPaymentStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentReader") ItemReader<Payment> reader,
        ItemProcessor<Payment, PreparedPayment> processor,
        ItemWriter<PreparedPayment> writer) {

    return new StepBuilder("sequentialPaymentStep", jobRepository)
            .<Payment, PreparedPayment>chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`chunk(500, transactionManager)` sets the **commit interval**, not the thread count or partition count. If the step reads 100,000 items with negligible filtering/skipping, roughly **200 chunks** run sequentially (subject to termination/transaction behavior and fault-tolerance policies).

**Pros:** Easy-to-follow flow; easy debugging; minimal state and resource contention; typically straightforward sequential checkpointing. **Limitations:** When processing each item is CPU- or I/O-heavy, only one chunk runs at a time, leaving spare resources underutilized.

## 2. What Does a Multi-Threaded Step Change?

In Spring Batch 5.2.x, one of the simplest ways to introduce concurrency is configuring a `TaskExecutor` on a chunk-oriented step:

```java
new StepBuilder("multiThreadedPaymentStep", jobRepository)
        .<Payment, PreparedPayment>chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(taskExecutor)
        .build();
```

Chunks can now execute on different threads. **There is no ordering guarantee** across items or chunks during processing or commit; a chunk may even contain non-contiguous items relative to a single-threaded run depending on how the reader and executor interact.

```mermaid
flowchart TD
    S["One StepExecution: multiThreadedPaymentStep"] --> E["TaskExecutor"]
    E --> T1["Thread A: Chunk A"]
    E --> T2["Thread B: Chunk B"]
    E --> T3["Thread C: Chunk C"]
    E --> T4["Thread D: Chunk D"]
    T1 --> D[("DB / output")]
    T2 --> D
    T3 --> D
    T4 --> D
```

**Key point:** All four chunks still belong to **the same `StepExecution`**, not four partitions. There is no `StepExecutionSplitter`, `Partitioner`, or `PartitionHandler` here. One concurrently executed step differs from a manager spawning multiple independent worker steps.

### Foundational Comparison Table

| Dimension | Sequential local chunking | Multi-threaded step |
| --- | --- | --- |
| Execution scope | One JVM, one active chunk at a time | One JVM, multiple chunks active concurrently |
| `StepExecution` | One | **Still one** |
| `TaskExecutor` | No async executor needed | Requires a properly sized `TaskExecutor` |
| Reader and writer | Sequential invocation order | May be invoked by multiple threads; must audit thread safety |
| Read/process/commit order | Predictable, depending on reader/writer | **No global ordering guarantee** |
| Context/checkpoint | Sequential state is easier to reason about | Single `ExecutionContext` for one `StepExecution`; recovering from out-of-order chunk completions can be complex |
| Transactions | One chunk transaction at a time | Multiple concurrent chunk transactions |
| Throughput | Bounded by one execution thread | Can scale if resources have headroom and components are safe |
| Primary risks | Single-thread bottleneck, long runtime | Races, duplicates/skips, lock contention, restart gaps, lost ordering |
| Starting point | **Default baseline to measure first** | Only after proving correctness and a parallelizable bottleneck |

## 3. How Does `chunkSize` Differ from `threadCount`?

Three frequently confused settings:

| Setting | Function | Example |
| --- | --- | --- |
| `chunkSize` | Maximum items processed in a normal chunk transaction | `chunk(500, transactionManager)` |
| `taskExecutor` | How chunk executions are scheduled and worker capacity granted | `ThreadPoolTaskExecutor` with 4 threads |
| Step scheduling/throttling limit | How many chunks the step machinery allows concurrently | Depends on version and `RepeatOperations` configuration |

For example, a step reading 100,000 items with `chunkSize=500` yields ~200 chunks. If the executor allows up to four workers while step-side scheduling imposes a lower cap, **do not assume four chunks always run concurrently**. Conversely, enlarging the pool to 16 threads will not boost throughput if the DB pool or API only supports four concurrent requests.

### Important Note on `throttleLimit`

Spring Batch 5.2 documentation notes that the legacy `throttleLimit` setting has been **deprecated since 5.0 with no direct replacement API**. If you need to override the default throttling of `TaskExecutorRepeatTemplate`, the docs recommend supplying a custom `RepeatOperations` backed by a bounded-queue executor via `StepBuilder.stepOperations(...)`.

Do not drop `.throttleLimit(20)` in as a long-term production fix just because it appears in legacy snippets. Likewise, do not bump `maxPoolSize` assuming the step is permitted to spawn enough tasks to saturate the pool. Measure active chunks, inspect your version's implementation, and design explicit load limits.

## 4. Practical Example: Normalizing Payment Transactions

Suppose a job ingests 100,000 payments to normalize amount/currency and write to `prepared_payment` keyed uniquely by `(run_key, payment_id)`. We use **identical business logic** across both modes to compare; the critical part is selecting a reader and writer whose contracts match the concurrency model.

### 4.1. Immutable Inputs and Outputs

```java
public record Payment(
        long id,
        String currency,
        BigDecimal amount) {}

public record PreparedPayment(
        String runKey,
        long paymentId,
        String currency,
        BigDecimal amount) {}
```

Java records keep field references fixed. Here `long`, `String`, and `BigDecimal` are genuinely immutable components. If a record holds mutable lists or entities, the record is only shallowly immutable; snapshot or deep-copy when handing off across threads.

### 4.2. Stateless Processor

```java
@Bean("paymentProcessor")
@StepScope
ItemProcessor<Payment, PreparedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return payment -> {
        BigDecimal normalized = payment.amount()
                .setScale(2, RoundingMode.HALF_EVEN);
        String currency = payment.currency()
                .trim()
                .toUpperCase(Locale.ROOT);

        return new PreparedPayment(
                runKey, payment.id(), currency, normalized);
    };
}
```

Each `process(payment)` call uses only local variables to compute one item's result. The processor holds no mutable `lastAmount` field, shared counter, or per-job mutable cache, making its logic safe if multiple threads invoke the same target instance.

`@StepScope` here binds `runKey` from `JobParameters`—it does **not** create one processor instance per thread. A multi-threaded step still shares **one `StepExecution`**.

### 4.3. Reader for the Sequential Baseline

```java
@Bean("paymentReader")
@StepScope
JdbcPagingItemReader<Payment> paymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotMaxId']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<Payment>()
            .name("paymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, currency, amount")
            .fromClause("FROM payment")
            .whereClause("WHERE id <= :maxId")
            .parameterValues(Map.of("maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> new Payment(
                    rs.getLong("id"),
                    rs.getString("currency"),
                    rs.getBigDecimal("amount")))
            .build();
}
```

This reader suits a baseline example: source data must be properly frozen by `snapshotMaxId` or a real snapshot mechanism. **`id <= maxId` only blocks inserts with higher IDs; it does not block UPDATEs/DELETEs of older rows, inserts with lower IDs, or late-arriving data.** If the workload requires a strictly fixed input set, use a snapshot table, versioning, temporal query, or equivalent DB mechanism.

`JdbcPagingItemReader` maintains paging state. Never pass this bean straight into a multi-threaded step assuming it is thread-safe. In addition, sort keys must uniquely identify rows (e.g., primary key `id`), be indexed, and match paging semantics.

### 4.4. Writer with Idempotency Key

```java
@Bean("preparedPaymentWriter")
JdbcBatchItemWriter<PreparedPayment> preparedPaymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<PreparedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO prepared_payment
                    (run_key, payment_id, currency, amount)
                VALUES (:runKey, :paymentId, :currency, :amount)
                ON CONFLICT (run_key, payment_id)
                DO UPDATE SET
                    currency = EXCLUDED.currency,
                    amount = EXCLUDED.amount
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId())
                            .addValue("currency", item.currency())
                            .addValue("amount", item.amount()))
            .build();
}
```

With PostgreSQL, the target table requires the corresponding unique key. If an item is re-read after a rollback or restart, UPSERT prevents the same payment ID from creating two rows. This **does not replace** fixed snapshots, version update rules, or exactly-once guarantees for external side effects.

In a multi-threaded environment, audit the writer against its specific Javadoc and transaction setup. A configured `JdbcBatchItemWriter` typically carries far less shared mutable processing state than a custom writer using shared `ArrayList`/`StringBuilder` buffers; still verify with integration tests using the real transaction manager and connection pool.

### 4.5. Run the Baseline First

Wire `paymentReader`, `paymentProcessor`, and `preparedPaymentWriter` into `sequentialPaymentStep` from Section 1. Measure runtime, source/target row counts, transactions/commits, and CPU/DB utilization.

Only after the baseline passes correctness checks should you test multi-threaded mode.

## 5. Moving Chunks Across Threads Under Control

### 5.1. Bounded Executor

```java
@Bean("chunkExecutor")
TaskExecutor chunkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("payments-chunk-");
    executor.initialize();
    return executor;
}
```

The executor caps threads and queued tasks as configured. With `ThreadPoolTaskExecutor`, actual active tasks also depend on step submission behavior and throttling limits, not just these three pool settings. Run real load and inspect `activeCount`/queue depth to verify.

### 5.2. Spring Batch 5.2 Has `SynchronizedItemStreamReader`, With Clear Limits

When a stateful reader is not thread-safe, Spring Batch provides the `SynchronizedItemStreamReader` wrapper to serialize delegate `read()` calls. Illustrative example:

```java
@Bean("synchronizedPaymentReader")
@StepScope
SynchronizedItemStreamReader<Payment> synchronizedPaymentReader(
        @Qualifier("paymentReader") ItemStreamReader<Payment> delegate) {

    SynchronizedItemStreamReader<Payment> reader =
            new SynchronizedItemStreamReader<>();
    reader.setDelegate(delegate);
    return reader;
}
```

**Critical warning:** Wrapping `read()` with a lock only protects concurrent reads on part of the reader; **it does not guarantee safe reader checkpoints or restarts** when chunks process and commit out of order. `SynchronizedItemStreamReader` documentation explicitly warns that it can render a job non-restartable if item reprocessing is problematic. Consult the exact Javadoc and test failure/restart behavior.

Thus, the snippet above illustrates only one race-reduction technique; do not treat it as a safe default for financial jobs or workloads with strict correctness SLAs. For those jobs, **local partitioning** with per-`StepExecution` readers or a durable process-indicator pattern is usually easier to prove.

### 5.3. Multi-Threaded Step — Only When Reader/Writer Fit

```java
@Bean("multiThreadedPaymentStep")
Step multiThreadedPaymentStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("synchronizedPaymentReader")
        ItemStreamReader<Payment> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<Payment, PreparedPayment> processor,
        @Qualifier("preparedPaymentWriter")
        ItemWriter<PreparedPayment> writer,
        @Qualifier("chunkExecutor") TaskExecutor executor) {

    return new StepBuilder("multiThreadedPaymentStep", jobRepository)
            .<Payment, PreparedPayment>chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
```

This is a **configuration illustration**, not a production-ready stamp. Section 5.2 warns about restarts; Sections 6–9 explain how to validate correctness before adopting it. Never register both `sequentialPaymentStep` and `multiThreadedPaymentStep` in the same job just to A/B test alternatives; define two distinct Jobs or profiles and compare across separate run keys/snapshots.

### A Common Point of Confusion

**If `@StepScope` creates a reader bean, why is synchronization still needed?** Because `@StepScope` binds to **`StepExecution`**, and chunks in a multi-threaded step can share **the same `StepExecution`**. In local partitioning, each partition owns its own `StepExecution`, so a step-scoped reader isolates instances per partition—that is a different architecture.

## 6. Chunk Transactions Under Concurrent Execution

In sequential local chunking, chunks commit in order; if chunk 3 fails, it is easy to reason about reader position and the last committed chunk.

In a multi-threaded step:

- Chunks A and B can run on different threads, each in its own transaction.
- Chunk B may commit before chunk A even if scheduled later.
- If chunk A rolls back and retries while B has committed, output state may not form a contiguous prefix of read data.
- `StepExecution` and `ExecutionContext` remain metadata for **the same step**, not independent checkpoints per thread.
- No global transaction spans the entire step to roll back already-committed chunks when another chunk fails.

```mermaid
sequenceDiagram
    participant E as TaskExecutor
    participant A as Thread A / Chunk A
    participant B as Thread B / Chunk B
    participant D as Database
    E->>A: Dispatch chunk A
    E->>B: Dispatch chunk B
    A->>D: Begin transaction A
    B->>D: Begin transaction B
    B->>D: Write & COMMIT B
    A->>D: Write -> error, ROLLBACK A
    A->>D: Retry if policy permits
    Note over A,B: Commit order is not guaranteed to match read order
```

The issue is not merely **Java object thread safety**—it is **identifying which items have committed**. A sequential reader storing only a "last offset" cannot always represent a non-contiguous set of committed chunks.

### Side Effects and Idempotency

If the processor calls an external API and the DB chunk subsequently rolls back, the external API call has already happened while `StepExecution` has not recorded the chunk as successful. A retry will invoke the API again. Keeping the processor stateless and delegating side effects through a writer using an outbox/transaction or target idempotency keys is far safer.

PostgreSQL example:

```sql
CREATE TABLE prepared_payment (
    run_key     varchar(100) NOT NULL,
    payment_id  bigint       NOT NULL,
    currency    varchar(3)   NOT NULL,
    amount      numeric(20,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

The `(run_key, payment_id)` key guards against duplicate rows, yet **does not guarantee zero missed payments**. Reconcile ID coverage against the snapshot, especially after failures or restarts.

## 7. Reader, Processor, Writer: Where Are the Usual Bottlenecks?

| Component | Sequential baseline | New issues when multi-threaded | Mitigation |
| --- | --- | --- | --- |
| `ItemReader` | Typically single caller, easy-to-track cursor | Multiple threads read shared state; paging/offset/races | Thread-safe reader, partitioning, or process indicator; test restarts |
| `ItemProcessor` | Typically runs on one thread | Shared mutable fields/caches, API quotas | Stateless, immutable items, CPU profiling, rate limits |
| `ItemWriter` | Called one chunk at a time | Concurrent writes, duplicates, row locks, file appends | Thread-safe writer, transactions/idempotency, staging, isolated files |
| `StepExecutionContext` | Easy-to-follow checkpoint sequence | Single context shared by out-of-order chunks | Never use as shared mutable counter; design item-key restarts |
| `JobRepository` | Sequential metadata writes | High commit/retry rates, DB contention | Monitor query latency, pool size, metadata overhead |
| DataSource/API pool | Predictable steady usage | Concurrent connection/request spikes | Cap concurrency to real resource limits |

### Thread-Safe Does Not Mean Restart-Safe

An `ItemReader` may be free of race conditions on concurrent `read()` calls and still fail to track exactly which chunks committed after a crash. Conversely, a reader with rock-solid sequential checkpointing may not support concurrent `read()` calls at all.

Before adopting a multi-threaded step, **prove both properties** rather than merely wrapping `read()` in a lock.

### Even a Stateless Processor Is Not Always Enough

```java
class UnsafeProcessor
        implements ItemProcessor<Payment, PreparedPayment> {

    private BigDecimal lastAmount; // Shared mutable field.

    public PreparedPayment process(Payment item) {
        lastAmount = item.amount();
        return new PreparedPayment(
                "run", item.id(), item.currency(), lastAmount);
    }
}
```

Making `lastAmount` a local variable fixes that simple race. However, if the processor still calls a shared mutable cache, job-scoped stateful bean, or external API, you must still verify thread safety and idempotency.

## 8. Ordering: When Is a Multi-Threaded Step Unsuitable?

If you need **file output sorted by ascending ID**, multiple concurrent chunks writing to the same stream can interleave or scramble records. Even sequentially, ordering requires explicit reader `ORDER BY` and writer rules; a multi-threaded step abandons sequential chunk commits entirely.

If **events for the same account must be applied in sequence**, two chunks can carry events for the same account and commit out of order. Sorting the input alone does not preserve business invariants.

Options:

1. **Run sequentially** if global dependencies prevent parallelization.
2. **Partition by business key** and process sequentially within each partition when ordering is needed only per account or tenant.
3. **Write separate staging outputs, then merge/sort** after all partitions/steps succeed when ordering is required only in the final output.
4. **Separate parallel computation from ordered commit/publish** when computation parallelizes cleanly while side effects must apply in sequence.

Never add a `TaskExecutor` just to shave runtime on a job whose required output ordering is unprotected.

## 9. Retry, Skip, and Restart: Checking Concrete Scenarios

Suppose payments have IDs 1..2,000 and chunk size is 500. Under multi-threading, consider a hypothetical run:

| Logical chunk | Status | Consequence |
| --- | --- | --- |
| A | Committed successfully | One item set is durable |
| B | Committed successfully | Another item set is durable |
| C | Rolled back then retried | Items may be processed an extra time |
| D | Committed before C | Output is not necessarily ordered by ID |
| Job fails later | Some chunks committed | Restart must neither duplicate nor drop items |

Because an `ItemProcessor` can re-run after rollbacks, **never add monetary amounts into a singleton accumulator inside `process(item)`**. Compute accounting totals from committed tables keyed by `runKey`, never from in-RAM counters.

### Minimum Conditions for Restarts

- Input must be stably defined via `businessDate`, `snapshotId`, watermarks, and update/delete handling rules.
- Workers need a durable way to identify processed items when offset checkpoints cannot represent concurrent execution states.
- Writers need idempotency keys or unique constraints; distinguish valid duplicates from mismatched versions.
- `JobInstance` must keep identical **identifying `JobParameters`** on restart; generating a new run key creates a new `JobInstance` instead of resuming the failed one.
- Test crashes after DB commit but before full metadata observation, alongside retry/skip and worker timeout scenarios.
- Never rely on `readCount`/`writeCount` alone to claim target rows are complete.

### Process Indicator as an Alternative

Instead of only remembering "read up to ID X," the source table can carry `PENDING/CLAIMED/DONE` states (or use a dedicated tracking table). Workers claim items transactionally, write idempotent outputs, and mark DONE with lease-expiration recovery logic.

```sql
-- Example illustrating structure only, NOT a complete claim algorithm.
CREATE TABLE payment_processing_status (
    run_key      varchar(100) NOT NULL,
    payment_id   bigint       NOT NULL,
    status       varchar(20)  NOT NULL,
    attempt      integer      NOT NULL DEFAULT 0,
    PRIMARY KEY (run_key, payment_id)
);
```

A production claim system must handle row locks, lease timeouts, crashes between claim and commit, recovery, idempotency, and preventing two workers from claiming the same item. Do not treat a bare status table as an automatic exactly-once fix.

**Alternative:** If data splits cleanly into stable ranges, **local partitioning** with a dedicated `@StepScope` reader per `StepExecution` is usually much easier to verify for restarts than a multi-threaded step sharing one cursor.

## 10. Performance Measurement: Is the Added Complexity Worth It?

Assume 1 million items take 50 minutes sequentially. Profiling shows:

- Input reading: 5 minutes.
- Processor CPU: 35 minutes.
- Output writing and commit: 10 minutes.

When processor CPU dominates and idle cores exist, concurrency can deliver substantial gains. Conversely, if the processor mostly calls a low-quota API or runtime goes to DB lock waits, adding threads can make the job slower.

### Illustrative Benchmark

| Mode | Hypothetical runtime | Speedup vs. baseline | Notes |
| --- | ---: | ---: | --- |
| 1 thread, chunk 500 | 50 min | 1.00× | Correctness baseline |
| 2 threads | 31 min | 1.61× | Spare CPU available |
| 4 threads | 21 min | 2.38× | DB latency begins rising |
| 8 threads | 22 min | 2.27× | DB pool waits and GC increase |
| Local partitioning, 4 workers | 20 min | 2.50× | Assumes per-partition readers |

Figures illustrate decision-making only and are **not a standard benchmark**. Speed also depends on item size, chunk size, indexes, transactions, CPU, network, GC, caches, and data skew.

### Simple Model

```text
T_seq ~= T_read + T_process + T_write + T_commit

T_parallel >= T_serial_fraction
             + T_parallelizable_fraction / effective_workers
             + T_contention_and_overhead
```

Linear speedup is never guaranteed. If a synchronized reader serializes reads, reading remains sequential; if the DB connection pool saturates, adding workers only adds wait time.

### Metrics to Monitor

- Total job duration, items/second throughput, and p95/p99 chunk duration.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`.
- Executor active threads, queue depth, task rejections, CPU, heap allocation, GC pauses.
- DB pool active/pending counts, lock waits, deadlocks, query latency, transaction duration.
- Source vs. target ID sets, duplicate key errors, completeness after restarts.
- Concurrent jobs sharing the same pools and DB.

Without proven output correctness under a multi-threaded step, a faster benchmark is not production-ready.

## 11. Comparison with Local Partitioning and Parallel Steps

"Multi-threaded step" is often mentioned alongside "local partitioning," yet their topologies differ:

```mermaid
flowchart TD
    subgraph MT["Multi-threaded step"]
        MS["One StepExecution"] --> T1["Chunk thread A"]
        MS --> T2["Chunk thread B"]
    end
    subgraph LP["Local partitioning"]
        PM["Manager PartitionStep"] --> E1["Worker StepExecution partition-0"]
        PM --> E2["Worker StepExecution partition-1"]
        E1 --> R1["Dedicated reader/context"]
        E2 --> R2["Dedicated reader/context"]
    end
```

| Model | Unit of parallelism | Metadata/checkpoint | When to consider |
| --- | --- | --- | --- |
| Sequential local chunking | One active chunk at a time | One `StepExecution`, sequential progress | Baseline, stateful reader, strict ordering, or moderate load |
| **Multi-threaded step** | Multiple chunks in one `StepExecution` | One `StepExecution`, shared state must be controlled | Independent item processing, thread-safe components, spare CPU/I/O |
| **Local partitioning** | Multiple worker `StepExecution`s in one JVM | Separate `StepExecution`/`ExecutionContext` per partition | Input splits into independent ranges; stateful readers need isolation |
| **Parallel steps** | Independent business flows/steps | Separate `StepExecution` per step | Independent ETL stages within one job |
| **Remote chunking** | Chunks sent over messaging to remote worker processes | Request/reply coordination and broker infra | Distribute chunk processing when manager reading isn't the bottleneck |
| **Remote partitioning** | Multiple worker `StepExecution`s across JVMs/hosts | Partition metadata in shared `JobRepository` | Partitionable dataset needing horizontal scaling across hosts |

### Why Can Partitioning Be Better for Stateful Readers?

In local partitioning, each partition runs the same worker logic while receiving its own `ExecutionContext`, such as `fromId/toId`. Each `StepExecution` gets an isolated `@StepScope` reader and independent checkpoint. The problem shifts from "synchronizing one shared cursor" to "designing non-overlapping data slices." In exchange, you must manage the partitioner, data skew, grid size, stable partition names, and result aggregation.

Do not claim partitioning is always faster; each model carries distinct overhead and resource bottlenecks.

## 12. Migration Playbook: From Sequential Chunking to Multi-Threaded Step

### Step 1 — Lock In a Correctness Baseline

Run on a stable snapshot and record output business keys, group checksums/totals, row counts, failure/retry logs, and total duration. Keep the sequential config ready for fast rollback.

### Step 2 — Profile Bottlenecks

Measure time breakdown across read, process, write, and commit, plus CPU, DB connection pool, and API quotas. If the DB is already the bottleneck, tune SQL, indexes, batch sizes, and connections before raising concurrency.

### Step 3 — Audit Thread Safety of Every Component

Inspect instance/static mutable fields, reader cursors, caches, writer buffers, formatters, listeners, `ExecutionContext`, external clients, and transaction boundaries. Check concrete Javadocs; when uncertain, assume non-thread-safe.

### Step 4 — Decide the Restart Model

If reader state depends on a single offset, verify recovery when chunks commit out of order. If zero-loss/zero-duplicate guarantees cannot be proven, adopt a transactional/leased process indicator or switch to local partitioning.

### Step 5 — Add Bounded Concurrency

Start with two threads and step up gradually while observing actual concurrency. Never use deprecated `throttleLimit` as a long-term fix; if custom scheduling is needed, use `RepeatOperations`/`stepOperations` matching your version.

### Step 6 — Run Fault-Injection Tests

Deliberately make chunk A roll back while chunk B commits first; inject errors in reader, processor, and writer; kill the process mid-commit; restart with the same identifying `JobParameters`; verify final ID sets and side effects.

### Step 7 — Re-Measure Whole Job and Define Rollback Thresholds

Adopt the config only when throughput improves sustainably under load without increasing errors, duplicates, or DB contention. Roll back to sequential mode if DB pool pending counts, rollbacks, or quality SLAs breach thresholds.

## 13. Pipeline-Ready Verification Tests

### Correctness Invariants

- **Completeness:** Every valid input in the snapshot is processed with none dropped.
- **Uniqueness:** Each business key within a run key yields a single logical output.
- **Content parity:** Per-item output is independent of chunk ordering and matches the sequential baseline under business comparison.
- **Rollback safety:** Items processed in a rolled-back chunk leave no uncompensated side effects.
- **Restart equivalence:** After crashes/retries, final outputs match an uninterrupted run over identical inputs.
- **Ordering:** If contracts require order, enforce it explicitly—never rely on thread timing.

### Test Cases to Run

1. Run sequential and multi-threaded modes on the same snapshot with distinct run keys; compare checksums, counts, and ID sets.
2. Sweep 2/4/8 threads; check for races in reader/writer/processor/listeners.
3. Force threads handling higher IDs to finish before lower IDs; confirm results do not depend on ordering.
4. Throw an exception partway through chunk A while chunk B commits; restart and compare final output.
5. Run two concurrent `JobExecution`s with different run keys; verify zero state bleed across runs.
6. Test filter/skip/retry and UPSERT writer with duplicate inputs; distinguish metadata counts from row inserts.
7. Test with skewed data, high-latency items, small DB pools, and tight API rate limits.
8. If using a synchronized reader wrapper, kill the JVM across non-contiguous completed chunks; accept only if restarts prove safe.

### Metadata Inspection Query

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

A standard multi-threaded step produces **one `StepExecution`** for that step in the `JobExecution`, not one metadata row per chunk thread. In local partitioning, you see the manager plus worker `StepExecution`s named like `paymentWorker:partition-0`. Across restarts, query `JobInstance` history across multiple `JobExecution`s rather than a single run.

## 14. Final Decision Matrix

| Situation | Preferred option | Rationale |
| --- | --- | --- |
| Job meets SLA, stateful reader, simple restart needed | **Keep sequential local chunking** | Lowest complexity, avoids unnecessary races |
| CPU-heavy processor, independent items, concurrency-safe reader/writer | **Try multi-threaded step** | Leverages multiple cores in one JVM |
| Stateful reader, data splits cleanly into stable ranges | **Local partitioning** | Dedicated `StepExecution`/reader/context per partition |
| Multiple independent ETL workflows | **Parallel steps** | Concurrent flows without sharing one `StepExecution` |
| Need multi-host workers and manager reads fast enough | **Remote chunking** | Distributes chunk processing over messaging |
| Huge dataset needs multi-host workers with clear partition keys | **Remote partitioning** | Horizontal scaling with independent worker `StepExecution`s |
| DB already saturated or tight API quota | **Optimize bottleneck first** | Higher concurrency can worsen latency and errors |
| Global commit ordering is strictly required | **Sequential or ordered-commit architecture** | Multi-threaded chunks do not preserve ordering |
| Exactly-once external side effects required | **Idempotency/outbox/transaction design first** | No chunking model solves distributed exactly-once on its own |

### Pre-Production Checklist

- [ ] Confirmed whether "local chunking" in your system means a sequential chunk-oriented step or one with `TaskExecutor` enabled; never equate it with partitioning.
- [ ] Captured baseline timings, memory, CPU, DB metrics, and correctness before tuning concurrency.
- [ ] Audited reader/writer/processor/listener thread safety against actual implementations.
- [ ] Never assumed `@StepScope` yields one instance per thread in a multi-threaded step.
- [ ] Snapshots, identifying `JobParameters`, and idempotency keys stay stable across restarts.
- [ ] Reader checkpoints are safe under non-contiguous chunk completions, or switched to partitioning/process indicators.
- [ ] Tested chunk rollbacks concurrent with other chunk commits and crashes between transactions and metadata.
- [ ] Avoided deprecated `throttleLimit` and accounted for your version's executor/scheduling caps.
- [ ] Budgeted CPU, DB connections, API quotas, queue depth, and concurrent jobs.
- [ ] Output verified complete and unique by business key, not merely job status `COMPLETED`.
- [ ] Dashboards, alerts, and quick rollback to sequential config are ready if concurrency causes errors or contention.

## References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): chunk-based reading, processing, writing, and commits.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, executors, ordering, thread safety, `throttleLimit` deprecation, partitioning, and remote chunking.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): configuring chunk-oriented steps, transactions, and listeners.
- [Spring Batch 5.2 API — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/support/SynchronizedItemStreamReader.html): synchronizing `read()` and restart caveats.
- [Spring Batch 5.2 API — TaskletStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/TaskletStepBuilder.html): configuring task executors and step operations.
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html): StepScope and JobParameters.

**Takeaway:** **A multi-threaded step is still local chunk-oriented processing**, except it lets multiple chunks inside **one `StepExecution`** run concurrently. It can improve throughput when work is independent and spare resources exist, but it introduces races, non-deterministic commit order, and trickier restarts. Start with **sequential chunking as your baseline**, raise concurrency only after proving reader/writer thread safety and retry/restart correctness, and consider **local partitioning** with dedicated per-partition readers if shared reader state becomes a barrier.
