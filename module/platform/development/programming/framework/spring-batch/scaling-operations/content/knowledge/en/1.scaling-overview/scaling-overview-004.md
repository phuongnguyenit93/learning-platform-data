# Single-Threaded vs. Multi-Threaded

## 1. Context: Why Does Spring Batch Need Multiple Threads?

In Spring Batch, a **single-threaded step** is the default execution mode: a single thread sequentially reads data, processes it, and writes the output. This approach is easy to understand, straightforward to trace in order, and usually the right starting point for a new job. When data volume scales to millions of records, execution time can exceed the allowed processing window. A **multi-threaded step** allows multiple threads to process **chunks** of the same step concurrently, at the cost of requiring careful evaluation of thread safety, transactions, retry/restart behavior, and resource limits.

These are two ways to **execute a single step**; they do not by themselves dictate the entire distributed architecture of an application. For instance, a step running multiple threads inside one JVM still differs from partitioning—which splits data into multiple `StepExecution`s—or remote partitioning—which runs workers on separate machines.

**Lesson objectives:** understand data flow in both models; know how to add a `TaskExecutor` to a step; identify risky shared components; measure throughput and bottlenecks; and choose thread counts, chunk sizes, and retry/restart strategies suited to real resources.

## 2. How Does a Single-Threaded Step Work?

With chunk-oriented processing, each loop iteration of a step typically performs:

1. `ItemReader.read()` reads items sequentially until reaching `chunkSize` or exhausting input.
2. `ItemProcessor.process()` transforms each item if a processor is configured.
3. `ItemWriter.write(Chunk)` writes a group of items.
4. The chunk's transaction commits; then the step moves on to the next chunk.

Example with `chunkSize = 3` and input `[A, B, C, D, E, F, G]`:

```text
Single thread (T1)         Time →

T1:  [read/process/write A,B,C] -> COMMIT #1
     [read/process/write D,E,F] -> COMMIT #2
     [read/process/write G]     -> COMMIT #3

JobRepository: one StepExecution with readCount/writeCount/commitCount
```

Chunks are processed serially; at any moment only **one** chunk of the step is executing. `StepExecution` records read/write counts, status, errors, and metadata for Spring Batch to manage the step lifecycle.

**Strengths:** low resource contention, straightforward reader state management, easy-to-follow logs, and predictable chunk execution order. **Limitations:** when the thread waits on a database or HTTP call, remaining chunks must wait too; when per-item CPU processing is heavy, the step uses only a single thread for business logic.

## 3. How Does a Multi-Threaded Step Work?

For a chunk-oriented step configured with a `TaskExecutor`, Spring Batch can schedule **multiple chunks of the same step** across different threads. Each chunk still requires its own transaction boundary, yet chunks may start, finish, and commit **out of input read order**.

```text
                                  Time →

T1: [chunk #1: read/process/write] ------- COMMIT
T2:    [chunk #2: read/process/write] -- COMMIT
T3:       [chunk #3: read/process/write] --------- COMMIT
T4:           [chunk #4: read/process/write] - COMMIT

             SAME StepExecution; reader/processor/writer may be shared
```

```mermaid
flowchart LR
    A[Job] --> B[StepExecution of importOrders]
    B --> C[TaskExecutor]
    C --> T1[Thread 1: chunk A]
    C --> T2[Thread 2: chunk B]
    C --> T3[Thread 3: chunk C]
    C --> T4[Thread 4: chunk D]
    T1 --> R[(Data source)]
    T2 --> R
    T3 --> R
    T4 --> R
    T1 --> W[(Write destination)]
    T2 --> W
    T3 --> W
    T4 --> W
```

**Core distinction:** multiple threads participate in **the same `StepExecution`**—Spring Batch does not automatically spawn four independent steps. `ItemReader`, `ItemProcessor`, and `ItemWriter` are typically configured once for the step, so concurrent calls across threads must be evaluated. `@StepScope` scopes a bean to a `StepExecution`; it does **not** automatically create a separate bean instance per thread.

Because chunks run concurrently, **never assume write order matches read order**. For example, record ID 104 may commit before ID 101. If business logic mandates strict ordering (account balances, dependent events, sequential numbering), a multi-threaded step is usually unsuitable without a dedicated ordering or data-isolation mechanism.

## 4. Comparison by Technical Criteria

| Criterion | Single-Threaded Step | Multi-Threaded Step |
| --- | --- | --- |
| Business processing threads | Typically one | Multiple threads via `TaskExecutor` |
| Chunks | Executed sequentially | Chunks can execute concurrently |
| `StepExecution` | One | **Still one** for that step |
| Processing/commit order | Predictable along read stream | No ordering guarantee across chunks |
| Reader/processor/writer | Minimal concurrency issues | Must verify thread safety and shared state |
| DB contention risk | Generally lower | Can increase locks, concurrent transactions, and pool pressure |
| Restart after failure | Simpler when reader tracks state properly | Needs thorough testing due to read-ahead, out-of-order commits, and shared state |
| Error observability | Easy to trace on one thread | Should log thread, chunk, and item/correlation IDs |
| Scalability | Speeds up via I/O, chunk, and algorithm tuning | Raises throughput until hitting CPU, I/O, or sequential limits |
| Best fit | Moderate data, order matters, stateful reader | Independent items, time-consuming processing, thread-safe components |

Common confusion: **`parallel steps` differ from `multi-threaded step`**. Parallel steps use flows/splits to run distinct steps simultaneously (each step has its own `StepExecution`). Partitioning splits a dataset into parts with separate `StepExecution`s. A multi-threaded step adds concurrency *inside a single step* while keeping one shared `StepExecution`.

## 5. Java Configuration Example: From Single-Threaded to Multi-Threaded

Suppose we need to import invoices using `ItemReader<InvoiceRow>`, `ItemProcessor<InvoiceRow, InvoiceRecord>`, and `ItemWriter<InvoiceRecord>`. Below is the familiar **Spring Batch 5.x** Java DSL style. For other versions, verify builder signatures in the corresponding API; the key concepts are where `taskExecutor(...)` is configured and the thread safety of the supplied components.

### 5.1. Sequential Version

```java
@Bean
Step importInvoicesSingle(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InvoiceRow> invoiceReader,
        ItemProcessor<InvoiceRow, InvoiceRecord> invoiceProcessor,
        ItemWriter<InvoiceRecord> invoiceWriter) {

    return new StepBuilder("importInvoicesSingle", jobRepository)
            .<InvoiceRow, InvoiceRecord>chunk(100, transactionManager)
            .reader(invoiceReader)
            .processor(invoiceProcessor)
            .writer(invoiceWriter)
            .build();
}
```

With this configuration, the step commits a chunk of up to 100 items before moving on to the next chunk. If the processor takes 10 ms/item, 100 processor invocations alone take roughly 1 second/chunk before counting reads, writes, and commits. This is the reference measurement to record before adding threads.

### 5.2. Multi-Threaded Version

```java
@Bean
ThreadPoolTaskExecutor invoiceTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("invoice-batch-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy());
    executor.initialize();
    return executor;
}

@Bean
Step importInvoicesMulti(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InvoiceRow> invoiceReader,
        ItemProcessor<InvoiceRow, InvoiceRecord> invoiceProcessor,
        ItemWriter<InvoiceRecord> invoiceWriter,
        @Qualifier("invoiceTaskExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("importInvoicesMulti", jobRepository)
            .<InvoiceRow, InvoiceRecord>chunk(100, transactionManager)
            .reader(invoiceReader)
            .processor(invoiceProcessor)
            .writer(invoiceWriter)
            .taskExecutor(taskExecutor) // Allows multiple chunks to process concurrently
            .build();
}
```

These definitions illustrate **two configurations to compare**, not two steps to run concurrently over the same reader. When benchmarking, provide freshly initialized readers and equivalent input states for each run; sharing a stateful reader bean across both runs easily skews comparisons.

`ThreadPoolTaskExecutor` uses a bounded pool; `CallerRunsPolicy` applies backpressure when the queue fills, preventing immediate task rejection under saturation while potentially making the submitting thread execute work itself. Thus, a pool size of 4 does not always mean strictly four threads perform business work. Observe runtime behavior and tune pool/queue settings for your Spring Batch version and actual load.

> **Never enable multi-threading simply by adding `.taskExecutor(...)` and shipping straight to production.** Reader, processor, writer, transaction handling, and downstream dependencies must all be audited. If components do not support concurrency, code may appear fast in small tests yet lose data or write duplicates under real load.

### 5.3. Intent of `chunk(100, ...)`

`chunkSize` is the **maximum number of items per transaction/chunk**, not the thread count and not a global cap on in-flight items. With 4 concurrent chunks and `chunkSize = 100`, threads can hold multiple batches of items in memory simultaneously. If each item is large, heap usage and GC activity can grow noticeably.

Do not assume larger `chunkSize` always means faster execution: tiny chunks cause frequent commits; oversized chunks hold locks longer, increase rollback cost when an item fails, and consume memory. Benchmark several sizes and measure read/write times, commits, GC, and DB locks.

## 6. Thread Safety: The Biggest Risk When Enabling Multiple Threads

### 6.1. `ItemReader`: Could Data Be Read Twice or Skipped?

Many Spring Batch readers maintain **mutable** cursors, current page indices, counters, or internal buffers. For example, cursor-based readers typically manage position in a `ResultSet`; do not assume they are safe for concurrent access without explicit verification. Two threads mutating cursor state simultaneously can read duplicate items or skip records.

Options when a reader is not thread-safe:

- **Run sequentially:** if reading remains the bottleneck and ordering is critical.
- **Synchronize `read()` access:** use an appropriate wrapper such as `SynchronizedItemStreamReader` in supported versions, or controlled synchronization. This only protects the read step; if most time is spent inside `read()`, throughput remains bounded. Also test rollbacks and restarts: synchronizing reads **does not automatically make a reader restart-safe**.
- **Separate data slices:** when volume is large and readers require dedicated state, consider partitioning with distinct ID ranges or filter predicates per partition; that is a different model from multiple threads sharing one reader.

An illustrative reader might issue sequential IDs using `AtomicLong`:

```java
final class DemoIdReader implements ItemReader<Long> {
    private final AtomicLong next = new AtomicLong(1);
    private final long lastId;

    DemoIdReader(long lastId) {
        this.lastId = lastId;
    }

    @Override
    public Long read() {
        long id = next.getAndIncrement();
        return id <= lastId ? id : null;
    }
}
```

`AtomicLong` prevents duplicate ID issuance from race conditions within the same JVM, **but this is only an atomicity example**: the reader does not persist progress in `ExecutionContext`, so a restart could reread already-processed IDs. Do not use this verbatim for production imports requiring exact reprocessing semantics; instead design proper partitioning, progress tracking, and idempotent destination writes.

### 6.2. `ItemProcessor`: Stateless Is Usually Easier to Keep Safe

A processor that reads input fields and returns a new result object without mutating shared fields is far easier to use across multiple threads. Conversely, an `ArrayList` or `HashMap` held as a processor field and mutated across `process()` calls can cause race conditions. Use concurrent structures only if genuinely needed, and prefer independent per-item processing.

```java
// Easier to control: uses only local variables, no shared mutable fields.
public InvoiceRecord process(InvoiceRow row) {
    BigDecimal net = row.amount().subtract(row.discount());
    return new InvoiceRecord(row.id(), net);
}
```

### 6.3. `ItemWriter`, `ExecutionContext`, and Underlying Resources

Even when the reader is sound, a writer can still be unsafe if multiple threads mutate a shared file, `StringBuilder`, collection, or connection. Writer thread safety must be verified for the **specific implementation and configuration**. When writing to a database, inspect unique keys, locks, deadlocks, isolation levels, batch writes, and connection pools; writing an item twice can still happen on retry if the sink is not idempotent.

`ExecutionContext` stores restart state—**it is not an arbitrary counter for multiple threads to update concurrently**. Patterns like `executionContext.putInt("index", index + 1)` easily lose updates and persist invalid state. If you need counters for observability, use separate thread-safe metrics; if you need accurate data checkpoints, redesign the reader/partitioning rather than wrapping the map in a lock.

### 6.4. Thread-Safety Checklist

| Component | Mandatory Question | Risk If Ignored |
| --- | --- | --- |
| Reader | Does it hold a cursor, page index, file offset, or internal buffer? | Duplicate reads, missing items |
| Processor | Does it hold shared mutable fields, caches, or counters? | Wrong calculations, overwritten state |
| Writer | Does it hold state or share resources? Is the sink idempotent? | Out-of-order writes, duplicate data |
| `ExecutionContext` | Who updates it and when is it persisted? | Restarting from an invalid checkpoint |
| DB/HTTP client | Does it support concurrent access and connection/rate limits? | Pool exhaustion, 429s, deadlocks |
| Transaction | Each chunk has an independent transaction; what is the rollback scope? | Unsafe retries, lingering side effects |

## 7. Throughput: Are More Threads Really Faster?

Throughput is commonly measured as:

\[
\text{Throughput} = \frac{\text{Successfully processed items}}{\text{Actual elapsed time (seconds)}}
\]

**Speedup** when moving to multiple threads equals single-threaded elapsed time divided by multi-threaded elapsed time. Relative **efficiency** equals speedup divided by thread count (an approximation to spot coordination overhead and saturation; with caller-runs, account for actual active threads).

Hypothetical example importing the same 120,000 items on identical infrastructure and equivalent datasets:

| Threads in Pool | Duration | Throughput (items/s) | Speedup vs. 1 Thread |
| ---: | ---: | ---: | ---: |
| 1 | 240 seconds | 500 | 1.00x |
| 2 | 136 seconds | 882 | 1.76x |
| 4 | 82 seconds | 1,463 | 2.93x |
| 8 | 79 seconds | 1,519 | 3.04x |

These numbers are **illustrative data only**, not a Spring Batch benchmark. When moving from 4 to 8 threads saves only 3 seconds, the DB, connection pool, disk write speed, sequential reads, or CPU may already be near saturation. Adding threads can increase contention without meaningfully improving throughput; hence 4 threads may be more resource-efficient in this example.

### 7.1. Where the Bottleneck Lies Determines Optimization Direction

| Observed Measurement | Possible Cause | Action Before Adding Threads |
| --- | --- | --- |
| One CPU core near 100%, other cores idle | CPU-bound Processor | Try increasing threads until CPU/GC saturates; trim redundant logic |
| Threads often waiting on DB, low CPU | I/O-bound, slow queries, small pool | Optimize SQL/indexes and batch writes; match pool size to concurrency |
| Adding threads does not speed up data reading | Synchronized reader or single sequential cursor | Optimize reader, consider key-range partitioning |
| DB lock waits/deadlocks rise with threads | Chunks contend on the same rows/indexes | Split keys/partitions by domain to reduce write conflicts |
| Heap/GC spikes sharply | Large chunk size, deep queues, long-lived objects | Reduce batch size/queue depth, avoid large retained objects |
| Downstream API returns HTTP 429 | Exceeding rate limit | Cap concurrency, apply backoff and controlled retries |

Actual throughput is bounded by **the parallelizable share of work**. For example, if 60% of runtime is spent inside a globally synchronized reader, four threads cannot achieve an ideal 4x speedup even if the processor and writer are completely thread-safe.

### 7.2. Designing Meaningful Benchmarks

1. **Capture a baseline:** run single-threaded on representative data, recording total duration, `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, items/second, CPU, heap/GC, DB queries, and connection usage.
2. **Change one variable per round:** test 2, 4, 8 threads while holding input, chunk size, logic, and infrastructure limits constant. Test chunk size variations in a separate round.
3. **Track correctness:** compare input/output IDs, unique record counts, business totals, and skips/errors. High throughput with missing data does not count as an improvement.
4. **Test failure scenarios:** kill a worker thread/process mid-chunk, test retries, restarts, DB disconnects, and duplicate messages/APIs if applicable.
5. **Choose a practical operating point:** pick the configuration that meets the processing window with resource headroom, not necessarily the thread count that produced the single fastest run.

## 8. Correctness During Retries, Rollbacks, and Restarts

### 8.1. One Failing Chunk Does Not Stop Other Chunks Immediately

In a multi-threaded step, multiple chunks can be in flight simultaneously. When chunk A rolls back or throws an exception, chunk B may have already committed earlier. After the step fails and the job restarts, already-committed items must be recognized accurately to avoid erroneous reprocessing or omissions.

**Do not rely on commit order as a sequential checkpoint.** For example, a chunk holding IDs 201–300 may commit before a chunk holding IDs 101–200; persisting a single `lastProcessedId = 300` and skipping all IDs below 300 on restart would lose the uncommitted items from the earlier chunk.

### 8.2. Retries and Skips Need Bounds

Fault-tolerance policies such as retry/skip still apply to chunk processing, but higher concurrency means more concurrent retry requests or transactions can occur at once. For constrained DBs or APIs, configure retries with reasonable `backoff`, separating retryable errors from non-retryable data errors. Measure both retry counts and their impact on target systems.

**Example:** an `ItemWriter` calling a payment API cannot blindly retry after a timeout. The API may have already processed the request while the response was lost. Pass a transaction idempotency key, check order status before retrying, and mark completion only once the outcome is deterministic.

### 8.3. Restarts Must Be Tested on Real Data

Never assume `@StepScope`, `SynchronizedItemStreamReader`, or `saveState(false)` solves restarts automatically. With a stateful reader and multiple threads, clean restarts require reliably re-fetching incomplete items. Common approaches include:

- Splitting sources by ID ranges or checkable business states; use partitioning if each stream needs its own checkpoint.
- Designing idempotent destination writes: unique keys, upserts, processing-status checks, or proper transactions.
- Running restart tests after some chunks commit and others roll back; verify **unique** item counts and output accuracy post-restart.

If a progress-tracking mechanism cannot accurately represent out-of-order commits, change the checkpointing strategy rather than merely writing `ExecutionContext` more often.

## 9. Choosing a Scaling Architecture for Real Requirements

```mermaid
flowchart TD
    A[Batch currently runs slowly] --> B{Bottleneck measured?}
    B -->|No| M[Measure CPU, I/O, DB, throughput, and correctness]
    M --> B
    B -->|Yes| C{Items independent and order optional?}
    C -->|No| S[Keep single-threaded or redesign business logic]
    C -->|Yes| D{Reader/writer thread-safe and restart-correct?}
    D -->|Yes| E[Try multi-threaded step with bounded pool]
    D -->|No| F[Try partitioning with isolated source and checkpoint]
    E --> G{Throughput sufficient and resources stable?}
    G -->|Yes| H[Operate, monitor, run failure tests]
    G -->|No| I[Analyze new bottleneck and consider parallel/remote partitioning]
    F --> H
```

| Need | Suitable Initial Approach |
| --- | --- |
| Small batch, order-dependent, simple restart | Single-threaded step |
| Millions of independent items; CPU-heavy processor; thread-safe components | Multi-threaded step in one JVM |
| Stateful reader hard to share, yet data splits cleanly by ID/date/tenant | Local partitioning, each partition with its own `StepExecution` and input |
| Independent business steps able to run concurrently | Parallel steps via flow/split |
| Very large data, needing multiple machines/workers | Remote partitioning or remote chunking per appropriate semantics |

A multi-threaded step does not automatically distribute load across machines or convert input into independently checkpointed partitions. It stays close to a single-threaded configuration, yet delivers gains only when correctness and parallelizable work are established.

## 10. Real-World Scenario: Importing 5 Million Invoices

Suppose an overnight job reads 5 million invoices, validates tax IDs through an internal service, and writes results to PostgreSQL. Sequential throughput is 250 items/second, meaning 5 million items take roughly **20,000 seconds (~5 hours 33 minutes)**. The allowed operational window is only 2 hours.

**Analysis approach:**

1. Measure per-stage cost: reader (DB query), processor (HTTP), writer (batch insert). If 80% of time is spent waiting on HTTP and items are independent, increasing concurrency can help.
2. Check whether the tax ID service enforces a request/second cap; e.g., if it allows only 600 req/s, a 700 item/s target cannot be achieved simply by adding threads.
3. Check whether `ItemReader` holds a mutable cursor. If so, consider switching reader strategies or partitioning rather than sharing a cursor across threads.
4. Enforce a unique key on `invoiceId` in the target table and use upserts so retries do not insert duplicates; if calling a side-effecting service, pass an idempotency key.
5. Benchmark concurrency levels, reconcile unique invoices written, and test mid-run restarts; pick the configuration that meets the 2-hour window with resource headroom.

If work depends strictly on transaction order per account, another approach is splitting by **account** (processing each account sequentially while running different accounts in parallel), instead of letting threads pull random items from a shared cursor.

## 11. Misconceptions to Avoid

| Claim | Accurate Assessment |
| --- | --- |
| “Adding 8 threads makes the job 8x faster.” | False. Speed is bounded by sequential work, CPU, DB, network, locks, queues, and coordination cost. |
| “`@StepScope` creates one reader per thread.” | False. Scope binds to the step execution, not individual threads. |
| “`chunk(100)` means 100 threads.” | False. It specifies the maximum items per chunk/transaction. |
| “Multiple threads mean multiple `StepExecution`s.” | False for a multi-threaded step. Partitioning creates per-partition step executions. |
| “A synchronized reader guarantees safe restarts.” | False. Synchronizing reads does not fully address checkpointing under out-of-order commits. |
| “Checking `readCount` alone confirms data accuracy.” | False. You must verify unique output records, business errors, filters/skips/retries, and idempotency. |

## 12. Knowledge Self-Check

**Question 1.** A step uses `chunk(50, ...)` and a 4-thread pool. How many `StepExecution`s are created purely from this configuration?

*Answer hint:* Still one `StepExecution` for that step; threads can process multiple chunks concurrently. `50` is the chunk size, not the thread count.

**Question 2.** A step is slow calling an API and reading from a `JdbcCursorItemReader`. Should you immediately add `.taskExecutor(...)`?

*Answer hint:* Not yet. Check whether the reader supports concurrent reads, whether items are independent, what the API rate limits are, and what the restart/idempotency strategy is. A shared cursor reader can introduce race conditions.

**Question 3.** Increasing the pool from 4 to 8 threads raises throughput from 1,463 to 1,519 items/s while CPU/DB are nearly saturated. What should you do?

*Answer hint:* Inspect the bottleneck and the cost of extra threads; optimize queries, connection pools, locks, or data splitting before adding more concurrency. Choosing 4 threads may provide better resource efficiency.

**Question 4.** Why can storing `lastProcessedId` in a shared `ExecutionContext` cause data loss on restart?

*Answer hint:* Chunks commit out of order; a higher ID may have committed while a lower ID has not yet committed. Using the highest ID as a skip watermark prevents uncommitted lower-ID groups from being reread.

## 13. Further Reading

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): introduces multi-threaded steps, parallel steps, partitioning, and design constraints.
- [Spring Batch Reference — ItemReader and ItemWriter Implementations](https://docs.spring.io/spring-batch/reference/readers-and-writers/): reader/writer characteristics, statefulness, and concurrency notes.
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring.html): chunk size, transactions, and step configuration.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, thread pools, and resource limits.

**Operational takeaway:** start single-threaded to establish accurate measurements and a clean baseline; test multi-threading when items can be processed independently, components support concurrency, and restarts have been verified. Scaling success is measured by **meeting required throughput alongside data correctness**, not merely by the number of running threads.
