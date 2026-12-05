# How Commit Interval Affects Spring Batch Performance

## Lesson Objectives

In a Spring Batch workload processing millions of records, **commit interval** is a critical parameter because it determines how much work is grouped into each chunk before completing a transaction. An interval that is too small typically increases commit frequency and overhead; an interval that is too large can increase memory pressure, resource hold duration, and the amount of work that must be reprocessed on failure.

This lesson belongs to the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, aligned with scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed models. The commit interval value must be chosen based on bottleneck measurements, thread safety, retry/restart behavior, and the CPU, database, memory, and network limits of the real environment.

After this lesson, you will be able to:

- Explain commit interval in a chunk-oriented step and the transaction/checkpoint boundary.
- Analyze why increasing chunk size initially improves throughput but can later plateau or decline.
- Distinguish between chunk size, JDBC fetch size, page size, JDBC batch size, and worker count.
- Identify impacts on heap, GC, database locks, transaction duration, retry, and restart.
- Design benchmarks and select an interval based on both throughput **and** data correctness.
- Combine interval tuning with multi-threaded steps or partitioning in a controlled manner.

## 1. What Is a Commit Interval?

In **chunk-oriented** processing, a step typically repeats the following cycle:

1. The reader reads an input item.
2. The processor transforms, validates, or filters the item (if configured).
3. The framework collects items into a chunk.
4. The writer receives an output chunk to write.
5. The transaction is committed if all involved operations succeed; the framework persists state/checkpoints according to the step's mechanism.
6. The step moves to the next chunk until the input is exhausted.

**Commit interval** (usually configured via chunk size) is the target number of input items per chunk cycle. In the Spring Batch Java DSL, for example, **chunk(250, transactionManager)** sets the interval to **250**.

~~~mermaid
flowchart LR
    R[ItemReader] --> P[ItemProcessor]
    P --> C["Collect chunk<br/>up to ~k input items"]
    C --> W[ItemWriter]
    W --> T[Commit transaction]
    T -. "Next chunk" .-> R
~~~

Remember that **250 input items does not mean exactly 250 items are written**. The processor may return null to filter items, a fault-tolerant step may skip failing records, and the final chunk is often shorter. When retries or rollbacks occur, actual read/process/write counts may also differ from the number of unique items.

In the simple case with no filtering, skipping, or retrying where every item succeeds, the approximate number of chunks is:

\[
\operatorname{chunkCount} \approx \left\lceil \frac{N}{k} \right\rceil
\]

where \(N\) is the number of input items and \(k\) is the commit interval. This is an **estimate of chunk count**, not an exact counter of all DB transactions. Spring Batch also performs metadata operations and special execution paths depending on configuration.

### Example with One Million Items

| Commit interval | Approximate chunk count | Initial observation |
| ---: | ---: | --- |
| 1 | 1,000,000 | Huge number of transaction cycles |
| 10 | 100,000 | Lower overhead compared to 1 |
| 100 | 10,000 | Common manageable baseline for testing |
| 500 | 2,000 | Fewer commits, longer chunks |
| 1,000 | 1,000 | More data per transaction |
| 10,000 | 100 | Fewer chunks, but may create resource pressure |

This table shows the difference in cycle counts; it does **not** conclude that an interval of 10,000 is the fastest.

## 2. Why Does a Small Commit Interval Create Overhead?

Each chunk carries a relatively fixed overhead in addition to the work of reading and processing individual items:

- Committing the transaction, syncing transaction logs, and updating transaction state in the DB.
- Sending commands and receiving responses over the network between the application and DB.
- Invoking the writer, callbacks, and framework transaction/chunk machinery.
- Saving checkpoints and step metadata at the appropriate boundaries.
- For batch-capable writers, preparing and sending many small batches instead of fewer larger ones.

With a commit interval of 1, the job performs nearly one chunk cycle per item. At high volume, that fixed overhead is repeated massively.

### Throughput Estimation Model

A simple model for one chunk is:

\[
T(k) \approx k \cdot t_{\mathrm{item}} + t_{\mathrm{fixed}}
\]

Where:

- \(k\) is the number of items/chunk.
- \(t_{\mathrm{item}}\) is the average time required for work that scales per item.
- \(t_{\mathrm{fixed}}\) is the relatively fixed overhead per chunk, including transaction and write coordination costs.
- \(T(k)\) is the modeled completion time of the chunk.

With a single thread and no errors:

\[
\operatorname{throughput}(k)
\approx \frac{k}{T(k)}
= \frac{1}{t_{\mathrm{item}} + t_{\mathrm{fixed}}/k}
\]

As \(k\) increases, per-item overhead shrinks. Beyond a certain point, however, \(t_{\mathrm{item}}\) dominates the speed limit, and raising chunk size further yields very little benefit.

### Illustrative Calculation

Suppose per-item processing/writing takes **0.8 ms** and each chunk has **8 ms** of fixed overhead. The following numbers are **hypothetical to illustrate the formula, not real benchmarks**:

| Interval | Estimated time/chunk | Estimated throughput |
| ---: | ---: | ---: |
| 1 | 8.8 ms | ~114 items/s |
| 10 | 16 ms | 625 items/s |
| 100 | 88 ms | ~1,136 items/s |
| 500 | 408 ms | ~1,225 items/s |
| 2,000 | 1,608 ms | ~1,244 items/s |

In this model, the theoretical ceiling is around **1,250 items/s**. Jumping from 1 → 100 is dramatic, whereas 500 → 2,000 gives a tiny gain. On real systems, costs depend on batch size, contention, network, DB, and GC, so the throughput curve can even **drop**.

## 3. Why Can an Overly Large Commit Interval Backfire?

### 3.1. Long Transactions and Database Contention

Increasing the interval can keep a transaction open longer. Depending on the database, isolation level, reader, and writer, this may cause:

- Connections being held longer per chunk.
- Write locks being held longer, increasing lock waits or deadlocks when multiple workers write to related data.
- Greater pressure on transaction logs, undo/MVCC, and maintenance tasks.
- Exceeding transaction timeouts or system limits on heavy chunks.
- High latency for online business transactions sharing the database.

Do not assume every read operation holds locks until commit; exact behavior depends on the DB and query. What you must measure is **transaction duration, lock wait, and overall DB load**, rather than looking solely at reduced commit counts.

### 3.2. Memory and Garbage Collection

In many designs, the framework or writer must retain chunk data in memory until processing and writing complete. Readers and ORMs may also hold cursors, caches, entities, or buffers.

A rough estimate:

\[
M_{\mathrm{chunk}} \approx k \times m_{\mathrm{item}} \times c
\]

where \(m_{\mathrm{item}}\) is the average memory per input/output item and \(c\) is the number of concurrently active chunks.

For example, **8 chunks × 2,000 items × 2 KiB/item = 31.25 MiB** of raw payload, before counting object overhead, coexisting source and output objects, collection buffers, or persistence contexts. Actual heap usage can be substantially higher.

With JPA/Hibernate, pay close attention to entity accumulation in the persistence context, flush/clear behavior, and JDBC batching configuration. Increasing chunk size does not automatically turn persist calls into optimal SQL batches.

### 3.3. Rework Volume on Rollback

If a chunk fails before commit, operations inside the chunk transaction typically roll back according to the rules of the enlisted resources. On retry or restart, part of the data may be reprocessed.

At interval 200, a failing chunk generally involves less work than at interval 10,000. In a fault-tolerant step, the framework may retry, split/scan the chunk, or skip according to policy; therefore, there is no simple rule that "every error always reruns exactly k items".

The key point: **error-free throughput is only half the story**. In production, rollbacks, retries, reconciliation checks, and restarts also consume time.

### 3.4. Distance Between Checkpoints

A large commit interval spaces checkpoints further apart, increasing the amount of unpersisted work if the job crashes unexpectedly. A long chunk can also make job stop requests respond more slowly while the application waits on I/O or heavy processing.

## 4. Distinguishing Chunk Size, Fetch Size, Page Size, and Batch Size

These parameters operate at different layers and should not be used interchangeably.

| Parameter | Function | Sets Commit Boundary? |
| --- | --- | --- |
| **Commit interval / chunk size** | Target number of items in a read/process/write cycle | **Yes**, in a chunk-oriented step |
| **JDBC fetch size** | Hint for how the driver fetches rows from a result set | Not directly |
| **JDBC paging page size** | Number of rows the reader fetches per page query | Not directly |
| **JDBC batch size** | Number of SQL statements grouped when driver/writer supports batching | Not directly |
| **Hibernate batch size** | DML batch size grouped by ORM configuration | Not directly |
| **Thread pool size** | Number of threads that can run concurrently | No |
| **Partition count / grid size** | How work is divided across workers | No |

A step might use:

- chunk size = 500;
- paging reader page size = 200;
- JDBC fetch size = 100;
- four concurrent workers.

The reader may need to read across multiple pages/fetches to fill one 500-item chunk; finishing a page does **not** trigger a commit. Each worker has its own chunk cycle and transaction.

**Setting page size = chunk size** is sometimes convenient for testing, but it is not a mandatory rule. Measure query plans, round trips, row counts, and driver settings. Similarly, **JdbcBatchItemWriter** can send SQL statements in batches, but real-world effectiveness depends on statement type, driver, DB, indexes, and batch sizes.

## 5. Configuring Commit Interval in Java DSL

The following example illustrates the Spring Batch 5.x API, assuming reader, processor, and writer are already available in the application:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ImportOrdersConfig {

    public record InputOrder(long id, long amountCents) {}
    public record OrderSummary(long orderId, long totalCents) {}

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InputOrder> reader,
            ItemProcessor<InputOrder, OrderSummary> processor,
            ItemWriter<OrderSummary> writer) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<InputOrder, OrderSummary>chunk(
                        500, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .build();
    }
}
~~~

**chunk(500, transactionManager)** is where the commit interval is set. This example assumes the reader/processor/writer beans are configured separately, have compatible types, and the reader supports checkpoint/restart. **500** is merely an illustrative value; test multiple intervals before deciding for production.

A practical approach is to externalize the interval in application configuration so it can be varied across benchmark runs and recorded per run. Configuring the interval does **not** automatically spawn threads, alter partitioning, or enable JDBC batch writing.

### Chunk Size Does Not Change External API Semantics

If the writer calls an HTTP API **once per item**, raising the interval from 50 to 500 does not automatically turn 500 requests into one batch request. Speed still depends on call count, latency, and rate limits. Only when both the writer and API support batching should you evaluate batch requests along with payload limits and idempotency.

If the processor is CPU-bound, larger chunks often shave off only minor overhead without resolving the bottleneck.

## 6. Transaction and Checkpoint Boundaries in a Chunk

Typical flow:

~~~mermaid
sequenceDiagram
    participant S as Spring Batch Step
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant D as Database

    S->>S: Begin chunk transaction
    loop Until chunk is full or source exhausted
        S->>R: read()
        R-->>S: input item
        S->>P: process(input)
        P-->>S: output or null
    end
    S->>W: write(output chunk)
    W->>D: Execute SQL / JDBC batch
    S->>S: Periodically update state and metadata
    S->>D: Commit transaction
~~~

This diagram is simplified to explain chunk scope. Exact timing of `ExecutionContext` writes, callback ordering, and metadata transactions depend on the Spring Batch version/configuration and `JobRepository`. Do not treat this diagram as an exact SQL sequence.

If the writer fails before commit:

- DB changes properly enlisted in the transaction typically roll back.
- The framework may retry, skip, or fail the step based on its error policy.
- Reader/processor/writer may be invoked again during recovery.
- Checkpoint state should reflect completed progress via `StepExecution` and `ItemStream` mechanisms.

**A DB rollback does not undo external side effects.** Sent emails, published notifications, or successful HTTP requests are generally not rolled back by the DB `transactionManager`. Those operations require idempotency keys, the outbox pattern, or dedicated coordination mechanisms.

### Example of Safe Repeatable Writes

Suppose each transaction has a single summary record; the writer can use an upsert in PostgreSQL:

~~~sql
INSERT INTO payment_summary (transaction_id, total_cents)
VALUES (:transactionId, :totalCents)
ON CONFLICT (transaction_id)
DO UPDATE SET total_cents = EXCLUDED.total_cents;
~~~

This example requires a **UNIQUE/PRIMARY KEY** on `transaction_id` and business semantics that allow updating the total for that key. Accumulating balances, sending emails, or invoking external payment APIs requires separate deduplication strategies.

## 7. Commit Interval with Retry, Skip, and Restart

### 7.1. Retry and Rollback

Increasing chunk size can raise the cost of each failure because more operations performed before the error must be redone or verified. When using a fault-tolerant step:

- Only retry exceptions that are genuinely recoverable, such as transient connection errors under an appropriate policy.
- Enforce retry limits and backoff if needed; avoid tight error loops that overload the DB.
- Handle schema/constraint violations with clear error classification instead of endless retries.
- Monitor `rollbackCount` and per-chunk latency in fault-injection tests.

In write-failure scenarios, the framework may execute additional passes to identify skippable items. Do not use input item count multiplied by retry count as an exact formula across all configurations.

### 7.2. Skip and Filter

Suppose a chunk has 100 input items:

- The processor filters 10 items.
- 2 failing items are validly skipped.
- The writer writes the remaining 88 items.

Input chunk size is still governed by the interval, while **writeCount, filterCount, and skipCount** reflect different dimensions. Thus, dividing **writeCount / interval** does not give the exact commit count.

### 7.3. Restart from Saved State

With a reader supporting `ItemStream` and a stably ordered data source, Spring Batch can use `ExecutionContext` to resume from the appropriate checkpoint after a job failure. However, this requires:

- A reader designed to be restartable and saving state accurately.
- A writer that is idempotent by business key.
- Input queries/snapshots that do not silently shift in ways that drop or duplicate items.
- For partitioning, data ranges and partition identifiers that remain stable across restarts of the same `JobInstance`.

Larger chunks can leave more data read but uncommitted, increasing catch-up time after a restart. If a reader consumes a cursor that mutates between runs, neither increasing nor decreasing the interval will fix source consistency.

## 8. When Scaling Multiple Threads or Workers

**Concurrency** and **commit interval** are two distinct variables. A step can keep chunk size 500 and scale from one to four threads; or keep four threads and test chunks of 100, 250, and 500.

### 8.1. Multi-Threaded Step

A multi-threaded step distributes chunks across threads within the same JVM. Concurrency is managed by **TaskExecutor**, while the interval sets the target chunk size for transactions.

~~~java
@Bean
public Step parallelImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OrderSummary> processor,
        ItemWriter<OrderSummary> writer,
        TaskExecutor taskExecutor) {

    return new StepBuilder("parallelImportStep", jobRepository)
            .<InputOrder, OrderSummary>chunk(250, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
~~~

This snippet assumes **InputOrder**, **OrderSummary**, beans, and imports are defined in the application. Concurrently used components must be evaluated for **thread safety**; many `ItemReader` implementations hold mutable cursors/state and are not thread-safe by default when shared across threads. Do not increase concurrency before reviewing reader/processor/writer thread safety and checkpointing.

With eight chunks active simultaneously and an interval of 1,000, the volume of data awaiting processing can be significantly larger than a single chunk, and the DB may have to serve multiple concurrent transactions.

### 8.2. Local and Remote Partitioning

In **local partitioning**, the manager splits the data and assigns partition `StepExecution`s to worker threads in the same JVM. In **remote partitioning**, workers can run in separate JVMs. Both still use chunks/transactions in the worker step:

- Each worker has its own input/`ExecutionContext`, requiring non-overlapping data ranges.
- The commit interval applies inside the worker step.
- Concurrent transaction count depends on overall concurrency, not just the interval.
- Workers still contend for shared CPU, database, I/O, and connection pools.
- Retry/restart and idempotency must be verified per worker `StepExecution`.

In **remote chunking**, the manager reads and builds chunks to send to workers. The interval also affects payload size, message exchange frequency, and ack/retry behavior in the messaging protocol. Do not assume a single DB transaction spans across JVMs and brokers.

### 8.3. Watch Total Connections and Memory

Suppose four worker JVMs each have up to two chunks active concurrently. If each item awaiting write averages 2 KiB of raw data and the interval is 1,000:

\[
M \approx 4 \times 2 \times 1,000 \times 2\ \mathrm{KiB}
= 15.625\ \mathrm{MiB}
\]

This is only approximate raw payload size, excluding object overhead and other buffers. In practice, you must also calculate the **total connection pool** across the manager and all workers, not just a single instance's pool configuration.

When benchmarking, change **one variable at a time**. For example, fix worker count and test intervals; then keep the interval in a good range and vary worker count. Changing both simultaneously makes it hard to isolate what drove throughput changes.

## 9. Which Metrics Should You Measure to Optimize?

Throughput must be clearly defined. For jobs with filtering or skipping, read throughput and write throughput are not the same.

\[
\mathrm{WriteThroughput}
= \frac{\mathrm{writeCount}}
{\mathrm{elapsedSeconds}}
\]

You can also use `readCount` to measure input scan speed. Do not compare two runs with different datasets or filter/skip rates without explaining the difference.

**StepExecution** stores several useful statistics:

| Metric | Meaning for Tuning |
| --- | --- |
| **readCount** | Recorded number of items read |
| **writeCount** | Recorded number of items written |
| **commitCount** | Number of commits at the step statistics level |
| **rollbackCount** | Signal of rollbacks during execution |
| **filterCount** | Items filtered out of output by the processor |
| **readSkipCount** | Items that failed during read and were skipped |
| **processSkipCount** | Items that failed during processing and were skipped |
| **writeSkipCount** | Items that failed during write and were skipped |
| **startTime/endTime** | Step execution timestamps if available |

**commitCount is not the total number of database transactions.** It is a step-level statistic and may differ from metadata transactions, other application transactions, and rollback/retry cases.

Supplement `StepExecution` with external measurements:

- p50/p95/p99 **chunk duration** and transaction duration.
- CPU utilization, heap, allocation rate, GC pauses.
- DB active connections, lock waits, deadlocks, query duration, write latency, and transaction log I/O.
- Thread pool active/queued tasks; worker idle time; broker lag if distributed.
- Retry counts, exceptions by type, and recovery time after failure.
- Unique business keys at the destination and missing/duplicate counts after restart.

### Example of Summarizing Step Metrics

~~~java
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public class StepRateListener implements StepExecutionListener {

    private long startedAtNanos;

    @Override
    public void beforeStep(StepExecution stepExecution) {
        startedAtNanos = System.nanoTime();
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        double seconds =
                (System.nanoTime() - startedAtNanos) / 1_000_000_000.0;

        double writeRate = seconds > 0
                ? stepExecution.getWriteCount() / seconds
                : 0.0;

        System.out.printf(
                "step=%s read=%d write=%d commit=%d rollback=%d "
                + "seconds=%.2f writePerSecond=%.1f%n",
                stepExecution.getStepName(),
                stepExecution.getReadCount(),
                stepExecution.getWriteCount(),
                stepExecution.getCommitCount(),
                stepExecution.getRollbackCount(),
                seconds,
                writeRate);

        return stepExecution.getExitStatus();
    }
}
~~~

The listener must be registered with the step to be invoked. This example is only safe when the listener instance is not shared across concurrent `StepExecution`s, because **startedAtNanos** is a mutable field. For partitioning or concurrent execution, use a dedicated listener/measurement object per step, or concurrency-safe metrics tagged with the `StepExecution` ID. In production, use structured logging/metrics rather than `System.out`.

## 10. A Repeatable Benchmark Process

### Step 1: Establish a Baseline

Run the job on representative data and record total items, error rate, throughput, step duration, p95 chunk duration, heap usage, and DB connections. Measure read/process/write separately to locate the true bottleneck. If an external API is rate-limited, simply increasing the interval will rarely help.

### Step 2: Hold Other Variables Constant

Keep code, data, worker count, pool size, database/indexes, JVM, retry policy, and environment unchanged. Isolate benchmark data from production business workflows; if the writer has side effects, establish a way to reset state between runs.

### Step 3: Sweep Interval Values

For example, test **50 → 100 → 250 → 500 → 1,000 → 2,000** and repeat enough times to detect variance from caches, JIT, or DB load. This is only a **reference sweep**, not a recommended setting for every application.

### Step 4: Compare Both Throughput and Risk

The table below is purely **hypothetical**, meant for practicing how to interpret benchmark results:

| Interval | Write throughput | p95 chunk duration | Rollbacks / 100,000 items | Peak heap |
| ---: | ---: | ---: | ---: | ---: |
| 50 | 4,900 items/s | 85 ms | 1 | 1.0 GiB |
| 100 | 7,400 items/s | 140 ms | 1 | 1.1 GiB |
| 250 | 9,200 items/s | 350 ms | 2 | 1.3 GiB |
| 500 | 9,600 items/s | 850 ms | 5 | 1.7 GiB |
| 1,000 | 9,550 items/s | 2,100 ms | 11 | 2.5 GiB |
| 2,000 | 8,400 items/s | 5,200 ms | 23 | 3.8 GiB |

In this table, interval 500 improves throughput by only about 4.3% over 250 while increasing p95 chunk duration noticeably. Interval 1,000 adds virtually no speed while increasing heap and rollbacks. **250 and 500** are the two candidates for further SLA and failure testing; you cannot declare a winner from this table alone.

### Step 5: Test Failures and Restarts

Deliberately stop a worker mid-chunk, inject transient DB errors, inject malformed records to test skip/fail, and then restart. Reconcile **business keys**—not just total row counts—to catch cases with simultaneous duplicates and missing records.

Completion time **after an incident** is an essential metric alongside error-free completion time.

### Step 6: Choose Near the Saturation Knee

Pick an interval that achieves sufficient throughput while preserving headroom for heap, transaction duration, DB connections, and rollbacks. Record the parameters, dataset, results, code version, environment, and benchmark conditions so operators can re-verify later.

## 11. Real-World Case: Processing Six Million End-of-Day Transactions

A company must aggregate **6,000,000 transactions** within a **10-minute** window after daily data cutoff. The minimum write throughput from an ideal division is:

\[
\frac{6,000,000}{10 \times 60}
= 10,000\ \text{items/s}
\]

This figure excludes startup, verification, and retry headroom, so actual required throughput is higher than the bare minimum.

**Phase A — Measure initial state.** One JVM, one step, interval 50 yields 4,000 items/s. CPU is only 30%, but the DB executes many tiny transactions. Raising interval to 250 reaches 7,000 items/s; interval 1,000 hits 7,300 items/s, but transaction duration increases noticeably.

**Phase B — Optimize the writer.** Replace row-by-row writes with a JDBC batch writer and optimize indexes. At interval 250, throughput reaches 8,000 items/s, with both CPU and DB still having spare capacity.

**Phase C — Controlled scaling.** Apply local partitioning over non-overlapping ID ranges with two workers and interval 250. Throughput reaches 11,200 items/s. Scaling to four workers increases lock waits, dropping throughput to 10,500 items/s.

**Phase D — Verify correctness.** Stop one worker mid-chunk, restart, and reconcile transaction keys at the destination. The writer uses unique business keys / idempotency, preventing duplicate records after retry.

All measurements in this scenario are **hypothetical to illustrate decision-making**, not Spring Batch benchmarks. Based on these hypothetical numbers, two workers at interval 250 meets the SLA, whereas adding more workers or increasing the interval does not provide proportional gains.

## 12. Common Misconceptions

| Claim | What to Understand |
| --- | --- |
| "Larger intervals always make jobs faster." | Overhead drops up to a point, after which resources, locks, GC, and rollbacks can slow things down. |
| "`chunk(500)` always writes exactly 500 items." | Processors can filter, skips can occur, and the last chunk can be shorter. |
| "Page size 100 means committing every 100 items." | Page size belongs to the reader and does not directly set the transaction boundary. |
| "Increasing the interval automatically increases thread count." | `TaskExecutor` and partition topology control concurrency. |
| "`CommitCount` is the total number of commits in the DB." | It is a `StepExecution` statistic, not every transaction across the database. |
| "DB rollback undoes sent emails or HTTP requests." | Side effects outside the transaction require separate idempotency/coordination mechanisms. |
| "Increase chunk size to fix rate-limited external APIs." | You must address API limits and call patterns, not just chunk size. |
| "Looking only at write throughput is enough." | You must also examine retries, restarts, correctness, heap, locks, transaction duration, and SLA. |
| "Two workers with chunk 500 each form one 1,000-item transaction." | Each worker has its own transaction; they do not merge into a single transaction. |

## 13. Commit Interval Selection Checklist

- [ ] Have a baseline on representative workload and data.
- [ ] Know whether the main bottleneck is read, process, write, commit, CPU, or external services.
- [ ] Distinguish commit interval from fetch/page/batch size and concurrency.
- [ ] Tested multiple intervals under consistent comparison conditions.
- [ ] Measured throughput, p95 chunk duration, heap/GC, DB locks, and connections.
- [ ] Examined `rollbackCount`, retries, and skips—not just `commitCount`.
- [ ] Evaluated thread safety if combined with a multi-threaded step.
- [ ] Controlled total load across partitions/workers, including across separate JVMs.
- [ ] Tested mid-chunk failures, restarts, and business key reconciliation.
- [ ] Documented benchmark results and rationale for long-term operations.

## 14. Self-Check Questions

**1. Why is an interval of 1 usually slow when processing one million items?**

Because transaction, callback, and checkpoint overhead repeats for almost every item. Increasing the interval reduces fixed per-item overhead until another bottleneck dominates.

**2. A reader uses page size 200 and the step has interval 500. Has a commit occurred after fetching 200 rows?**

Not necessarily. The reader page size determines how much data one query retrieves, whereas the interval defines the step's chunk/commit boundary.

**3. With interval 100 and a processor filtering 30% of items, does the writer always receive 100 items?**

No. A chunk may take roughly 100 input items but only produce about 70 output items at a 30% filter rate, not counting skips or the final chunk.

**4. Why does raising interval from 250 to 1,000 sometimes fail to improve throughput while increasing rollbacks?**

Because commit overhead is already small relative to per-item cost, while larger chunks increase transaction duration, contention, memory pressure, and the scope of work affected by errors.

**5. A job runs eight partitions, each with interval 500. Do they all share one 4,000-item transaction?**

No. Worker `StepExecution`s have independent chunks and transactions. They may run concurrently, but they do not combine into a shared transaction.

**6. Why are post-restart measurements important?**

A large interval can leave more uncommitted work to reprocess, and side effects outside the DB may have already occurred. Optimization is only acceptable if results remain correct after retry/restart and recovery time is within limits.

---

**Takeaway:** Commit interval is the target work size per chunk in Spring Batch. **Too small** causes excessive commit overhead; **too large** creates transaction, heap, and rollback pressure. Choose the interval through empirical measurement while controlling concurrency, thread safety, writer correctness, and restartability when scaling large-data workloads.
