# Chunk Size and Throughput in Spring Batch

## 1. Why Optimize Chunk Size?

When processing millions of records, a job can spend significant time starting and committing transactions, writing metadata, making JDBC calls, or waiting on I/O. **Chunk size** is a simple parameter that directly affects commit count, write batch size, resource hold duration, and the scope of rework on failure.

In scaling Spring Batch for large data volumes, optimizing chunk size is usually the **step you should measure before increasing thread counts, adding partitions, or offloading work to remote workers**. Scaling concurrency while each chunk uses the database inefficiently may simply shift the bottleneck from a single connection to the entire connection pool.

Objectives of this lesson:

- Accurately understand chunk size / commit interval in a chunk-oriented `Step`.
- Distinguish between **throughput**, latency, commit count, and read/write performance.
- Estimate the benefits and costs of small and large chunks using a simple model.
- Configure chunk size in **Spring Batch 6** and measure reproducible results.
- Identify impacts on memory, transactions, locks, skip/retry/restart, and thread safety.
- Choose a configuration based on workload, system resources, and acceptable risk level.

## 2. What Does Chunk Size Actually Control?

In a chunk-oriented step, Spring Batch reads items one by one, optionally processes each item via `ItemProcessor`, aggregates the data, and then invokes `ItemWriter` within a transaction. **Chunk size** is the target number of input items read per chunk, and under standard configuration it is also the **commit interval**.

For example, `chunk(100)`:

```mermaid
flowchart TD
    A["Begin transaction"] --> B["Read item"]
    B --> C["Process item if processor exists"]
    C --> D{"100 input items read\nor end of data?"}
    D -- No --> B
    D -- Yes --> E["Call ItemWriter with remaining\nitems after filtering"]
    E --> F["Update state/checkpoint"]
    F --> G["Commit transaction"]
    G --> H{"More data?"}
    H -- Yes --> A
    H -- No --> I["End step"]
```

This diagram illustrates the ideal flow of a normal step. When skip, retry, rollback, or fault-tolerance mechanisms are active, the framework may re-read, retry, or split work to isolate failing items; you cannot assume every chunk always writes exactly 100 records.

**Three points to distinguish:**

1. `chunk(100)` **does not mean 100 items run concurrently**. In a sequential step, processing remains sequential; only the commit boundary and write batch change.
2. If `ItemProcessor` returns `null`, the item is **filtered** and not passed to the writer; a chunk that reads 100 items might only write 92 items.
3. The final chunk can be smaller than configured; for example, 250 items with `chunk(100)` produces batches of 100, 100, and 50 when there are no errors or special handling.

### Related but Distinct Parameters

| Concept | What It Controls | Must It Equal Chunk Size? |
|---|---|---|
| **Chunk size / commit interval** | Target number of input items in one step transaction | This is the parameter being optimized. |
| **JDBC fetch size** | Hint for the number of rows the driver fetches from the database per round trip | No; depends on driver, cursor, and DB. |
| **Paging page size** | Number of rows per page query in a paging reader | No; may equal or differ from chunk size. |
| **JDBC batch size** | Number of statements/parameter sets included in an actual JDBC batch | No; depends on how the writer performs batching. |
| **Partition size / grid size** | Data range per partition and number of managed partitions | No; each partition can contain many chunks. |
| **Worker/thread count** | Execution concurrency level | No; chunk size does not create threads on its own. |

Changing to `chunk(500)` does not automatically turn every `ItemWriter` into a JDBC batch writer. If the writer calls a remote API **500 times sequentially**, throughput may still be bound by 500 network round trips. You need to inspect how the reader/writer actually works and where time is truly spent.

## 3. How Does Chunk Size Affect Throughput?

**Throughput** is typically measured as the number of **successful** records per second or per minute:

\[
\text{Throughput} = \frac{\text{Successfully processed items}}{\text{Elapsed time}}
\]

In a step that only transforms or filters, specify the unit clearly: `read items/s`, `written items/s`, `file rows/s`, `orders/s`, or **confirmed business outcomes/s**. If 30% of items are filtered out, taking `readCount / duration` and calling it "write throughput" is misleading.

**Latency** is the time an item or a chunk waits to be processed and committed. Larger chunks can raise total items/s while making the first item wait longer before commit. These two metrics serve different goals: overnight imports prioritize throughput, whereas data synchronization with tight SLAs often cares about latency as well.

With \(N\) items and chunk size \(C\), assuming no skips or retries:

\[
\text{Approximate chunk count} = \left\lceil\frac{N}{C}\right\rceil
\]

A rough model for a sequential step:

\[
T(N,C) \approx N(t_{\text{read}} + t_{\text{process}})
+\left\lceil\frac{N}{C}\right\rceil(t_{\text{begin}} + t_{\text{commit}} + t_{\text{meta}})
+\sum_{\text{chunk}} t_{\text{write}}(C)
\]

Where:

- \(t_{\text{read}}, t_{\text{process}}\): average read/process time per item.
- \(t_{\text{begin}}, t_{\text{commit}}\): transaction overhead.
- \(t_{\text{meta}}\): metadata/checkpoint update cost, simplified in this model.
- \(t_{\text{write}}(C)\): time to write the entire batch, **not necessarily linear with \(C\)**.

This model is useful for forming hypotheses, not for exact prediction, because it omits queues, locks, caches, batch flushes, GC pauses, retries, and resource contention across jobs.

### Commit Overhead Example

Suppose we process exactly 1,000,000 items and the **assumed** fixed cost per begin/commit plus metadata update is 8 ms. Looking only at this fixed cost component:

| Chunk size | Approximate chunk count | Assumed cost (8 ms/chunk) |
|---:|---:|---:|
| 1 | 1,000,000 | 8,000 s |
| 10 | 100,000 | 800 s |
| 100 | 10,000 | 80 s |
| 500 | 2,000 | 16 s |
| 1,000 | 1,000 | 8 s |
| 5,000 | 200 | 1.6 s |

Increasing chunk size from 1 to 100 eliminates a huge number of commits. Going from 1,000 to 5,000 saves only about 6.4 seconds **in this specific cost component**. In practice, larger chunks can also make memory, locks, and retries more expensive, so you cannot conclude that 5,000 is always optimal.

## 4. Why Are Very Small Chunks Usually Slow?

With `chunk(1)`, every single item opens and commits a transaction. For 1 million items, the application may perform nearly 1 million commits along with metadata updates and storage interactions. Fixed overhead can dominate business logic when each item only performs a few computations.

Small chunks also limit the effectiveness of `JdbcBatchItemWriter`, prepared statement batching, and I/O optimization. The impact can manifest as:

- High commit counts and frequent transaction log flushes.
- More database/network round trips for the same data volume.
- More frequent `ExecutionContext` and step metadata updates.
- More total time spent waiting on transactions than actually processing data.

However, small chunks are beneficial when items are heavy or highly uneven, memory is constrained, rollbacks are very expensive, the database suffers from lock contention, or business requirements demand frequent checkpoints. The goal is to reduce **total** cost, not to minimize commits at all costs.

## 5. Why Can Very Large Chunks Also Be Slow or Risky?

A chunk can hold thousands of objects, transformed payloads, write buffers, or entities tracked by a persistence context. Even when the reader streams data, items **waiting for the writer** still consume memory, and reader/writer implementations may maintain their own buffers.

| Impact | As Chunk Size Increases | Signals to Monitor |
|---|---|---|
| Transaction | Longer transactions, more uncommitted changes | Transaction duration, DB lock wait, deadlocks |
| Memory/GC | More live objects, larger buffers | Heap usage, allocation rate, GC pauses, OOM |
| Database log | Transactions generate more change records | WAL/redo log, checkpoints, replication lag |
| Writer | Larger write batches may improve efficiency until hitting driver/DB limits | Batch latency, network RTT, prepared statement errors |
| Retry | Failures mid- or post-chunk can force retrying more work | Retry count, rollback count, reprocessed work volume |
| Restart | Fewer commit checkpoints; uncommitted work may need reprocessing | Recovery time, input/output discrepancies |
| Latency | The first item waits longer before its commit completes | p95/p99 chunk duration, end-to-end item latency |

With JPA in particular, the persistence context may retain entities and state needed for dirty checking until flush/clear. `JpaItemWriter` and how `EntityManager` is used significantly affect memory and SQL counts; you cannot assume every writer type shares the same optimal threshold.

**There is no "bigger is always better" rule.** The performance curve typically shows a rapid gain region, a diminishing returns plateau, and sometimes a decline once the system saturates.

## 6. Configuring Chunk Size in Spring Batch 6

Example of a step reading orders from a reader, transforming them into processing results, and writing them with a declared writer:

```java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemProcessor;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrderImportStepConfiguration {

    @Bean
    public Step orderImportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<OrderRow> orderReader,
            ItemProcessor<OrderRow, OrderUpdate> orderProcessor,
            ItemWriter<OrderUpdate> orderWriter,
            @Value("${batch.order-import.chunk-size:200}") int chunkSize) {

        if (chunkSize < 1) {
            throw new IllegalArgumentException("chunk-size must be >= 1");
        }

        return new StepBuilder("orderImportStep", jobRepository)
                .<OrderRow, OrderUpdate>chunk(chunkSize)
                .transactionManager(transactionManager)
                .reader(orderReader)
                .processor(orderProcessor)
                .writer(orderWriter)
                .build();
    }
}
```

```yaml
# application.yml
batch:
  order-import:
    chunk-size: 200
```

`OrderRow` and `OrderUpdate` are application types not defined in this snippet. The `orderReader`, `orderProcessor`, `orderWriter`, `JobRepository`, and transaction manager beans must also be configured. This snippet illustrates the **chunk size configuration API**, not a standalone buildable project.

In Spring Batch 6, the configuration style used in the official documentation is:

```java
new StepBuilder("stepName", jobRepository)
    .<Input, Output>chunk(200)
    .transactionManager(transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .build();
```

Adjust the property between **test runs**. Changing the configuration and restarting an incomplete `JobExecution` requires careful evaluation: the reader, writer, and checkpoint must resume reading data consistently; do not assume changing chunk size mid-run is always safe in every application.

### Do `pageSize` or `fetchSize` Need to Match Chunk Size?

Not necessarily. For instance, `JdbcPagingItemReader` fetching 1,000 rows per page while the step commits every 200 items can still make sense. Tune each based on query plans, fetch cost, driver behavior, and reader/writer memory rather than blindly setting all three to the same number.

For bulk writers, verify that the writer actually uses batching. `JdbcBatchItemWriter` supports JDBC batching, whereas a custom writer doing `for (item) jdbcTemplate.update(...)` may issue separate operations, causing chunk size changes to yield little network improvement.

## 7. Practical Example: Importing 2 Million Orders

Suppose a nightly batch reads 2,000,000 records from a source database, normalizes SKU codes, calculates prices, and writes to a target table. The system has a connection-limited database and a moderately CPU-intensive transformation step.

Benchmarking with the same input, same query, same worker count, and similar load conditions:

| Chunk size | Measured throughput* | Estimated time for 2M items* | Peak heap* | Notes |
|---:|---:|---:|---:|---|
| 10 | 2,800 items/s | ~714 s | 230 MiB | Significant commit overhead |
| 50 | 7,500 items/s | ~267 s | 250 MiB | Clear improvement |
| 200 | 10,500 items/s | ~190 s | 310 MiB | Sweet spot |
| 500 | 11,000 items/s | ~182 s | 440 MiB | Small marginal gain |
| 2,000 | 9,300 items/s | ~215 s | 780 MiB | Higher GC/transaction cost |

\* **All numbers in this table are hypothetical for practicing analysis**; they are not an official Spring Batch benchmark or a universal recommendation.

In this scenario, choosing `chunkSize=200` balances throughput, memory usage, and rework on failure. If operational policy prioritizes minimum completion time and resources have plenty of headroom, `500` is also worth considering. A decision is only valid after reconciling record counts, verifying skip/retry behavior, checking p95 chunk duration, and confirming fault-tolerance settings.

A valid conclusion must answer: did the improvement come from **fewer commits**, **more efficient batch inserts**, **warmed caches**, or simply lower database load during that test run?

## 8. Measuring Throughput Properly

### 8.1. Standardize Data and Conditions

Before comparing two chunk sizes, keep the following consistent:

1. **Same representative dataset:** volume, record size, malformed/duplicate record ratio, key distribution, and unusually large payloads.
2. **Same worker/CPU/RAM/DB:** connection pool, indexes, isolation level, batch writer, driver, network, and retry configuration.
3. **Same concurrency:** do not change chunk size at the same time as increasing `TaskExecutor`, grid size, or worker container count.
4. **Same data state:** run against an independent dataset or reset test tables under controlled procedures to avoid favorable index/cache effects on subsequent runs going unnoticed.
5. **Warm-up and repetition:** allow JVM JIT, connection pools, and caches to stabilize, then run multiple iterations and compare median and variance.
6. **Verify correctness:** reconcile total inputs, outputs, filtered, skipped, errors, and business outcomes; high throughput caused by dropped records is not success.

For each \(C\), record at least step duration, `readCount`, `writeCount`, `commitCount`, `rollbackCount`, CPU, peak heap, GC, DB lock wait, and query latency. If the workload involves retries, also record retry counts and rework time.

### 8.2. Reading Metadata from `JobRepository`

If using a JDBC `JobRepository` with the default table prefix:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Depending on your version/schema and implementation, column names or table prefixes may need adjustment. Combine metadata with elapsed time measured by your application/monitoring system; do not use `commitCount` as a substitute for throughput.

Examples of interpreting metrics:

- `readCount = 200000`, `writeCount = 196000`, `filterCount = 4000` does not indicate data loss; it may reflect a valid filtering policy.
- If `commitCount` is significantly higher than \(\lceil readCount/C\rceil\), investigate extra commits, restarts, error-handling paths, and step-specific behavior.
- If `rollbackCount` rises as chunk size increases, throughput may actually degrade due to locks, bad data, or retry behavior.

### 8.3. Micrometer and Real-World Observability

Spring Batch 6 supports Micrometer-based metrics. According to the 6.0 documentation, collecting built-in metrics requires configuring an appropriate `ObservationRegistry`. Key metrics to observe include:

| Metric | Question It Helps Answer |
|---|---|
| `spring.batch.step` | How long did the step run overall by name and status? |
| `spring.batch.item.read` | Is the reader the slow component? |
| `spring.batch.item.process` | Is the processor CPU-bound or calling a slow service? |
| `spring.batch.chunk.write` | Does writer latency grow with larger chunks? |
| `spring.batch.job` | Did the change improve total job duration? |

Example observability configuration with Micrometer:

```java
@Bean
public ObservationRegistry observationRegistry(MeterRegistry meterRegistry) {
    ObservationRegistry registry = ObservationRegistry.create();
    registry.observationConfig()
            .observationHandler(
                    new DefaultMeterObservationHandler(meterRegistry));
    return registry;
}
```

You need to import `io.micrometer.observation.ObservationRegistry`, `io.micrometer.core.instrument.MeterRegistry`, and `io.micrometer.core.instrument.observation.DefaultMeterObservationHandler`, along with the corresponding dependencies. Whether metrics are exported to Prometheus/OTel depends on your application's monitoring setup. To analyze transactions and locks, correlate Spring Batch metrics with database and JVM metrics.

### 8.4. A Ready-to-Use Benchmark Template

```text
Dataset ID: orders-2026-11-sample-2m
Spring Batch: 6.x
Reader/Writer: JdbcPagingItemReader / JdbcBatchItemWriter
DB, driver, JVM, schema: [record versions]
Concurrency: 1
Read pageSize / fetchSize: [record values]
DataSource maxPoolSize: [record value]

chunkSize:
runNumber:
readCount / writeCount / filterCount:
skipCount / rollbackCount / commitCount:
elapsedSeconds:
effectiveWrittenItemsPerSecond:
p95ChunkDurationMs:
peakHeapMiB:
jvmGcPauseMs:
dbLockWaitMs:
sourceDataChecksum / targetDataChecksum:
errors / comments:
```

`effectiveWrittenItemsPerSecond` should be calculated from the **actual wall-clock duration** of the step and the number of items completed per business goal. When one input item expands into multiple output rows, also track confirmed rows or business keys in the database.

## 9. Chunk Size and Transactions, Retries, and Restarts

### 9.1. Commit Boundaries Affect Risk

If a chunk has 1,000 items, the writer writes to a database enlisted in the step transaction, and an error occurs before commit, changes in that transaction are normally rolled back. On retry, the entire chunk's work may need to be re-read, re-processed, and re-written.

However, not every resource invoked inside `ItemProcessor` or `ItemWriter` participates in the transaction:

- Sending emails, writing to object storage, or calling HTTP APIs may already produce side effects before the database rolls back.
- If `JobRepository` and the business database use **two separate transactions**, updating business data and saving the checkpoint are not atomic across both.
- A failure after business data commits but before the repository records progress can cause a restart to replay already-processed data.

Therefore, you need **idempotency** and reconciliation mechanisms, such as a unique key `(import_run_id, order_id)`, conditional `UPSERT`, or a staging table published atomically. Do not assume "at most \(C\) items can be duplicated" if out-of-transaction side effects are not controlled.

### 9.2. Skip/Retry Can Greatly Amplify Large Chunk Costs

If the writer fails on one item in a chunk, fault tolerance can roll back and retry to pinpoint the failing item. Larger chunks mean more items involved in recovery, especially when the writer does not provide per-item failure details.

Example retry configuration in Spring Batch 6 (illustrating transient DB errors):

```java
RetryPolicy policy = RetryPolicy.builder()
        .maxRetries(3)
        .includes(DeadlockLoserDataAccessException.class)
        .build();

return new StepBuilder("orderImportStep", jobRepository)
        .<OrderRow, OrderUpdate>chunk(200)
        .transactionManager(transactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .faultTolerant()
        .retryPolicy(policy)
        .build();
```

`jobRepository`, `transactionManager`, `orderReader`, `orderProcessor`, and `orderWriter` are assumed to be defined; `RetryPolicy` and exceptions use the appropriate imports for Spring Batch 6 and Spring Framework. The retry limit is illustrative—choose limits, backoff, and error classification according to your system characteristics.

**Transient errors** like deadlocks can be retried. **Permanent errors** like malformed data should usually be skipped per business policy or fail fast; retrying repeatedly will only degrade throughput. For custom readers, ensure a failed `read()` does not silently advance past the record and return the next record on retry.

### 9.3. Restart Depends on the Reader and Writer

The reader must save and restore enough state in `ExecutionContext` to identify the read position. Paging readers require stable ordering and a unique key; if the dataset changes between the initial run and restart, page offsets may no longer map to the original records.

Smaller chunks create checkpoints more frequently at higher commit cost; larger chunks reduce that cost but force more work to be reprocessed per rollback. Test recovery **right before commit**, **right after commit**, and **on metadata update failure**. Do not treat a single successful run as proof that restart is safe.

## 10. Chunk Size When Scaling Concurrency

Chunk size is the **transaction unit size**; concurrency is the **number of units/branches processed simultaneously**. These two variables interact through the DB pool, memory, and locks:

\[
\text{Approximate item buffer memory} \propto
\text{Concurrent chunks in flight}
\times \text{Chunk size}
\times \text{Item size}
\]

This estimates only the objects held per chunk, excluding metadata, reader buffers, JPA persistence contexts, or thread stacks.

Suppose one worker processes a 500-item chunk and needs 1 connection. Scaling from 1 to 8 workers substantially increases concurrent chunks and resource demand; if the database pool only has 4 connections, 8 workers will contend and may yield no throughput gain.

In **Spring Batch 6**:

- **Multi-threaded step:** can use a `TaskExecutor` to process items across threads; the 6.0 documentation notes that the reader/writer still execute sequentially on the main step thread in that mechanism. You must consider processor thread safety and transaction context across threads.
- **Local chunking:** processes chunks in parallel within the same JVM; the impact of `chunkSize × concurrent chunks` on memory and DB must be measured separately.
- **Parallel steps:** independent steps run concurrently; each step can use a different chunk size tailored to its workload.
- **Remote chunking:** a manager distributes chunks to remote workers; chunks that are too small increase messaging/serialization overhead, while chunks that are too large increase payload size and retry cost.
- **Partitioning:** each partition has its own `StepExecution` and multiple chunks; account for data skew, partition count, connection pool size, and total memory.
- **RemoteStep:** offloads a step to a remote worker; by itself, it does not make chunk processing parallel.

Before scaling out, measure single-worker throughput across chunk sizes. Then increase concurrency and repeat the measurements: an optimum of `C=500` on 1 worker can shift to `C=100` on 16 workers due to lock and memory pressure.

## 11. Data-Driven Process for Choosing Chunk Size

A practical approach is exponential probing followed by narrowing the range:

```mermaid
flowchart TD
    A["Run baseline with C=100"] --> B["Measure throughput and resources"]
    B --> C["Test C=25, 50, 200, 500, 1000"]
    C --> D{"OOM, high lock wait,\nrollbacks, or errors?"}
    D -- Yes --> E["Eliminate risky values,\ninvestigate bottleneck"]
    D -- No --> F["Identify high-throughput region"]
    E --> F
    F --> G["Test additional values near the sweet spot"]
    G --> H["Test failures, restarts,\nand skewed data"]
    H --> I["Select C meeting SLA,\nstability, and cost"]
```

Steps:

1. **Set targets:** e.g., 2 million orders completed within 20 minutes, zero duplicate invoices, heap under 70% of limit, no prolonged deadlocks.
2. **Measure a baseline** with `C=100` and a fixed worker count; record detailed metrics.
3. **Probe smaller/larger values** such as `25, 50, 100, 200, 500, 1,000`, depending on record size and load capacity. This is only an initial exploratory range.
4. **Eliminate unsafe candidates** even if throughput is high: memory near ceiling, prolonged locks, spiking retries, or duplicate side effects on restart.
5. **Pick the plateau region:** if going from `200` to `500` yields only 2% higher throughput while increasing memory by 40%, prefer `200` if the difference falls within benchmark noise.
6. **Test at target concurrency** with the planned worker/partition count. Tune chunk size and worker count as interacting variables rather than applying single-threaded results to a cluster.
7. **Document the rationale** with metrics, workload conditions, and evaluation date so you can re-benchmark when schemas, DBs, or data distributions change.

### When to Suspect the Problem Is Not Chunk Size

| Signal | Next Investigation Step |
|---|---|
| Processor CPU near 100%, DB idle | Optimize algorithms and allocations; consider thread-safe parallel item processing. |
| Reader is slow despite a lightweight writer | Tune query/indexes, paging/cursor, fetch size; larger chunks may not help. |
| Writer performs many network round trips | Use a batch writer properly or adjust API call batching. |
| DB connection pool frequently exhausted | Reduce concurrency, expand pool carefully, inspect long-running transactions. |
| Lock wait increases with worker count | Partition keys/data sensibly, shorten transactions, check indexes/isolation. |
| GC pauses grow when raising chunk size | Reduce retained objects, check buffers/JPA context, lower chunk size. |
| Step throughput improves but whole job is no faster | Measure the critical path and dependent steps to avoid optimizing a non-SLA-critical part. |

## 12. Common Pitfalls

**"Chunk size = exact number of records the writer will write."** False. Filtering, skipping, and errors cause `writeCount` to differ from `readCount`.

**"Chunk 10,000 is always faster than chunk 100 because of fewer commits."** False. Locks, heap, driver batching, retries, transaction logs, and writer behavior all matter.

**"Increasing chunk size also increases thread count."** False. Concurrency requires an appropriate `TaskExecutor`, local chunking, parallel steps, or partitioning/remote strategies.

**"`pageSize`, `fetchSize`, and `chunkSize` must be equal."** False. They optimize different boundaries and should be measured independently.

**"Because there is a transaction, all side effects roll back."** False. External APIs or separate databases may not participate in the same transaction.

**"Measuring `readCount/s` alone is enough."** False. You need valid output throughput, latency, resource usage, rollback/skip stats, and restart testing.

**"With more workers, scale chunk size proportionally with worker count."** False. More workers increase concurrent load; the optimal chunk size often **decreases** when scaling out.

## 13. Hands-on Exercise

Create a job that imports **500,000 transactions** with read, normalization, and database write steps. Ensure roughly 1% of items are validly filtered and a few records contain intentional formatting errors.

1. Run the same dataset with `chunkSize = 10, 50, 100, 250, 500, 1,000`; run at least three iterations per setting after warm-up.
2. Record `readCount`, `writeCount`, `filterCount`, `commitCount`, elapsed seconds, peak heap, CPU, and DB query time.
3. Plot throughput (`writeCount / elapsedSeconds`) against chunk size; identify the plateau region and variance across runs.
4. For `chunkSize=100` and `500`, interrupt execution near the middle of a chunk and perform a valid restart; reconcile record counts and check for duplicate keys.
5. Scale worker/partition counts in your lab environment; identify when DB connections or locks become the bottleneck.
6. Write a decision summary in the form: "Choose `chunkSize=X` at concurrency=Y because throughput=Z, peak heap=H, rollback=R, and data reconciliation passed completely."

**Completion criteria:** provide evidence-based reasons for the differences across chunk sizes, select a configuration within resource limits, and prove that retry/restart neither drops nor duplicates business results.

## 14. Self-Check Questions

1. Why does `chunk(500)` not mean 500 items are processed in parallel?
2. With 123,456 items and a chunk size of 200, assuming no errors/skips and a single complete run, approximately how many chunks are there? Why should actual `commitCount` be observed rather than guessed?
3. In what scenario can `writeCount` be lower than `readCount` even when the job succeeds?
4. Increasing chunk size lowers `commitCount` but sharply increases `rollbackCount`; what factors must you measure before choosing the final value?
5. What is the difference between `chunkSize` and `JdbcPagingItemReader.pageSize`?
6. Why does achieving 12,000 items/s on one worker not prove the system will reach 96,000 items/s on eight workers?
7. If the writer calls an HTTP API that does not support rollback, what additional step is needed in the idempotency design?
8. Why might optimizing total job throughput require fixing reader queries or partition counts instead of increasing chunk size?

## References

- [Spring Batch 6.0 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing.html).
- [Spring Batch 6.0 — The Commit Interval](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing/commit-interval.html).
- [Spring Batch 6.0 — Configuring a Step](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing/configuring.html).
- [Spring Batch 6.0 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch 6.0 — Micrometer Support](https://docs.spring.io/spring-batch/reference/6.0/spring-batch-observability/micrometer.html).

> **Operational Principle:** a good chunk size is one that delivers **measured** throughput while keeping latency, DB locks, memory, correctness, and recovery time within requirements. Optimize transactions and I/O before paying the architectural cost of more threads or more workers.
