# Anti-pattern: Adding Threads Without Measuring the Bottleneck

## 1. Scenario: Adding 16 Threads, Yet the Batch Job Remains Slow

A Spring Batch job processes 5 million transactions every night. Initially, the job has a single sequential step that completes in 35 minutes. When asked to cut the runtime down to 15 minutes, the development team adds a `TaskExecutor` with 16 threads. The unexpected result: the job takes 38 minutes, database lock waits increase, timeout errors rise, memory usage is higher, and restarts become harder to control.

The mistake lies in how the decision was made: **choosing a concurrency level before proving which part of the work is limiting throughput**. If most of the time is spent reading data through a slow query, waiting for commits, writing through a sequential writer, or waiting on a rate-limited API, adding processing threads does not solve the root cause.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, this lesson places the anti-pattern above in the context of **scaling Spring Batch for large-data workloads**: multi-threaded steps, parallel steps, local/remote chunking, partitioning, and remote processing are all tools with associated overhead. Use actual measurements to decide which tool fits.

After this lesson, you will be able to:

- Distinguish **throughput, latency, concurrency, and bottleneck**.
- Read Spring Batch, JVM, database, and external system metrics to find where time is spent.
- Explain why adding threads can cause contention, queueing, retry storms, or corrupted data.
- Design an experiment comparing a single thread against multiple threads, with business result reconciliation.
- Understand the exact multi-threaded step model in **Spring Batch 6** and its constraints on thread safety, transactions, and restarts.
- Choose sequential optimization, partitioning, or distributed scaling when evidence shows it is needed.

> **Principle:** before adding threads, state a testable hypothesis, for example: "`ItemProcessor` consumes 75% of wall-clock time; at least 4 CPU cores remain idle; increasing concurrency to 4 can improve throughput if the reader and writer can keep up."

## 2. Identifying the Anti-pattern

Typical symptoms:

1. Configuring a `taskExecutor` or increasing `gridSize` simply because the host/CPU core count increased, without ever establishing a reliable baseline.
2. Picking `16`, `32`, or `64` threads by gut feeling; without knowing the connection pool size, API rate limits, or concurrent transaction limits.
3. Using `readCount / duration` as "successful throughput" without checking `writeCount`, filters, skips, errors, and output correctness.
4. Treating low machine-wide CPU usage as proof that more threads are needed, even when a single reader or a single writer is still running sequentially.
5. Running multi-threaded benchmarks on different inputs, different cache states, or quieter DB periods, and concluding there was an improvement.
6. Comparing only successful completion times while ignoring p95/p99 chunk duration, retries, lock waits, and behavior after a worker dies.
7. Sharing mutable state in a processor across multiple threads, then fixing "random bugs" by adding `synchronized` to the whole method, making processing sequential again.
8. Reducing the runtime of one step while slowing down downstream dependent jobs, leaving the overall SLA unimproved.

The anti-pattern can happen even when a measurement shows that adding threads made one run faster. If the implementer does not measure system load, reconcile counts, and test restarts, the configuration still risks failing in production.

## 3. Where Is the Bottleneck in the Pipeline?

A chunk-oriented step typically goes through the following stages:

```mermaid
flowchart LR
    A["Data Source"] --> B["ItemReader\nQuery / file / API"]
    B --> C["ItemProcessor\nCPU / I-O / transform"]
    C --> D["ItemWriter\nDB / file / API"]
    D --> E["Commit and checkpoint"]
    E --> F["JobRepository"]

    B -. "DB pool / network" .-> G["Shared Resources"]
    C -. "CPU / API quota" .-> G
    D -. "Lock / WAL / I-O" .-> G
```

In a sequential system, a single slow stage can dominate total runtime. In a concurrent system, **the lowest service capacity along the processing path** usually limits sustainable throughput; when incoming request volume exceeds service capacity, queues grow, latency increases, and timeouts appear.

| Stage | Possible Bottlenecks | Evidence to Collect |
|---|---|---|
| Reader | Full table scan, unstable paging, slow source API | Query plan, read timer, DB I/O, wait events, rows/s |
| Processor | CPU transforms, JSON/XML parsing, encryption, HTTP calls | Process timer, CPU profiling, allocation, HTTP latency |
| Writer | Row-by-row writes, index/constraint overhead, locks, transaction log | Write timer, JDBC batch throughput, lock waits, deadlocks |
| Transaction | Frequent commits, overly long transactions | Commit count, rollback count, commit latency |
| JobRepository | Metadata DB latency, locks, excessive checkpoints/polling | Query latency, connection pool, metadata locks |
| Infrastructure | CPU throttling, GC, disk saturation, network | JVM/OS/container metrics, IOPS, network RTT |
| Shared Resources | Pool exhaustion, API rate limiting, hot storage | Active/pending connections, HTTP 429/5xx, queue depth |

Stages are not completely independent: increasing processor concurrency can overload the writer and trigger locks; increasing partitions can push total query volume past DB capacity. Therefore, you must measure both **before and after a change**.

### Three Commonly Confused Concepts

- **Concurrency:** the number of items, chunks, steps, or partitions that may be actively processed at the same time. Be explicit about the unit: "8 processor threads" differs from "8 partitions."
- **Throughput:** the number of valid completed results per unit of time, e.g., `successful orders/s`.
- **Latency:** the time an item/transaction/job spends before completing; it can increase as queues grow even when throughput stops rising.

A system with 32 requests waiting on a resource still shows high observed concurrency, without necessarily having high throughput.

## 4. Why More Threads Do Not Mean Faster Execution

### 4.1. Limit of the Parallelizable Fraction

Use **Amdahl's Law** as an estimate for a fixed workload:

\[
S(n) \le \frac{1}{(1-p)+\frac{p}{n}}
\]

Where `p` is the fraction of work that can be parallelized, `n` is the number of processing units, and `S(n)` is the ideal speedup ignoring overhead.

For example, suppose only 40% of the time is spent on processing that can run in parallel, while the remaining 60% is in the reader, writer, or dependent stages. Even with 8 threads, the maximum ideal speedup is only approximately:

\[
S(8) \le \frac{1}{0.60 + 0.40/8} \approx 1.54
\]

Even ignoring overhead, it only reaches about 1.54x, far short of the 8x expectation. In reality, there are scheduling, context switching, allocation, contention, and inter-thread communication costs, so the net gain can be smaller or negative.

**Limits of the model:** Amdahl's Law is a mental model for a fixed amount of work, not an exact predictive formula for every Spring Batch job. When partitioning splits work into independent queries or changes cache behavior, a real system also introduces new costs that must be accounted for.

### 4.2. Shifting Bottlenecks

Suppose the reader supplies 5,000 items/s, the processor handles 2,000 items/s on a single thread, and the writer writes at most 3,000 items/s.

- One processor thread limits the pipeline to nearly 2,000 items/s.
- Two threads raise the processor to about 4,000 items/s if the work is independent.
- Then the writer caps the pipeline near 3,000 items/s; going from 4 to 16 processor threads will not produce 16,000 items/s throughput.

When the producer is faster than the consumer, the number of items waiting for the writer grows. If the queue is unbounded, memory usage can climb, wait times lengthen, and failures become more likely. A reasonable queue bound provides **backpressure** to reduce pressure on the slower stage.

### 4.3. I/O Waits and Resource Limits

For CPU-bound work, adding threads beyond the number of physical CPUs can increase context switching and cache misses. For I/O-bound work, concurrency can help hide wait time, **provided** the DB/API/network still has enough capacity and the work is independent.

For example, 12 workers concurrently writing to a DB through a connection pool capped at 4 connections. The extra workers sit waiting for a connection; if each transaction holds locks for a long time, everyone slows down together. Increasing the pool is not a cure either if the DB has already hit its IOPS or CPU ceiling.

A line of reasoning from **Little's Law** in a stable system:

\[
L = \lambda W
\]

`L` is the average number of requests in the system, `λ` is the average throughput, and `W` is the average time spent in the system. Increasing concurrency `L` may only increase `W` once service capacity is saturated, rather than increasing `λ`. Stability and a consistent measurement boundary are required when applying this formula.

## 5. Measure Properly Before Changing the Design

Set a concrete goal, for example:

> Complete 3 million valid transactions in 12 minutes, with no duplicate writes, no increase in business error rate, peak heap below the container limit, and safe restartability after killing a worker.

Then record these metric groups:

| Group | Metrics to Record | Purpose |
|---|---|---|
| Business Results | Valid input/output counts, checksum, duplicate/missing record counts | Verify correctness and avoid "fast because records were dropped." |
| Spring Batch | Job/step elapsed time, `readCount`, `writeCount`, `filterCount`, `commitCount`, `rollbackCount`, skip/retry | Inspect performance and fault behavior. |
| JVM | Process CPU, per-thread CPU, heap, allocation, GC pauses, thread count | Separate CPU-bound work from GC/thread overhead. |
| Database | Query latency, slow SQL, active/pending connections, lock waits, deadlocks, IOPS | Check data/transaction limits. |
| Broker/External API | Queue depth, inflight requests, HTTP p95/p99, 429/503, retries, timeouts | Detect dependency limits. |
| OS/Container | CPU quota/throttling, load, network RTT, disk, memory pressure | Avoid mistaking infrastructure limits for code issues. |
| SLA | Job wall-clock time, final throughput, p95 chunk latency, recovery time | Evaluate against real operational requirements. |

### 5.1. Throughput and Speedup Formulas

With `N_success` verified business outputs and `T` as wall-clock time:

\[
\text{Throughput} = \frac{N_{\text{success}}}{T}
\]

Comparing a single-thread configuration (`T1`) and `n` threads (`Tn`) on the same dataset:

\[
\text{Speedup} = \frac{T_1}{T_n}, \quad
\text{Efficiency}(n) = \frac{\text{Speedup}}{n}
\]

For example, 1 thread takes 600 seconds and 4 threads take 210 seconds: speedup is about 2.86, scaling efficiency is nearly 71%. That may be a reasonable improvement, but memory, DB impact, errors, and correctness must still be checked before deploying.

**Measurement units must be consistent.** In a step with filtering, `readCount` and `writeCount` can differ; when one item produces multiple DB rows, you also need to count business outputs independently. Never substitute items "received" for items "successfully committed."

### 5.2. Separating Read/Process/Write Time

Spring Batch 6 supports Micrometer/Observation. Useful built-in metrics include:

- `spring.batch.job`: job duration.
- `spring.batch.step`: step duration.
- `spring.batch.item.read`: item read duration.
- `spring.batch.item.process`: item processing duration.
- `spring.batch.chunk.write`: chunk write duration.

You need to configure an `ObservationRegistry` and appropriate handlers to enable metrics collection; these can be combined with tracing/profiling and DB/JVM metrics. **Duration metrics do not explain the cause by themselves**: a high reader timer could be due to a slow DB query, network latency, or waiting for a connection.

Example using a JDBC `JobRepository` with the default table prefix:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Metadata helps reconcile counts and status; to analyze p95 chunk duration or connection wait time in detail, dedicated observability is needed. Table names, table prefixes, and schema layout may vary by deployment.

## 6. Evidence-Based Bottleneck Diagnosis

Follow this short workflow before adjusting threads:

1. **Measure a representative baseline:** keep input, schema, JVM, machine, batch settings, and background load consistent; run enough times to observe the median and variance.
2. **Break down the critical path:** identify which step dominates the total job; within that step, measure reader, processor, writer, and commit times.
3. **Inspect the corresponding resource:** CPU profiler if the processor is heavy; slow queries if the reader is slow; DB locks/pool if the writer is slow; queues/API quotas if calling external services.
4. **Formulate a hypothesis and make a small change:** e.g., optimize an index, switch the writer to JDBC batching, reduce chunk size, or test going from 1 to 2–4 threads.
5. **Re-measure the entire job and correctness:** same input, same valid record count, same skip and commit rates; inspect p95, GC, and DB waits.
6. **Scale further only if headroom remains:** if throughput plateaus or errors rise, stop adding threads and investigate the new bottleneck.

```mermaid
flowchart TD
    A["Slow job / SLA missed"] --> B["Measure baseline and reconcile output"]
    B --> C{"Largest bottleneck?"}
    C -->|Reader/query| D["Optimize SQL, indexes,\npaging/fetch, data source"]
    C -->|Processor CPU| E["Profile, optimize algorithm;\ntest bounded thread count"]
    C -->|Writer/commit| F["Batch writes, transactions,\nlocks, chunk size"]
    C -->|API/network| G["Rate limits, timeouts,\nconnection pool, backpressure"]
    D --> H["Re-test under same conditions"]
    E --> H
    F --> H
    G --> H
    H --> I{"Throughput, errors, resources\nand restart meet goals?"}
    I -->|No| C
    I -->|Yes| J["Record baseline and proven configuration"]
```

Do not look only at machine-wide average CPU. A sequential thread running at 100% of **one core** on a 16-core machine makes total CPU appear near 6% if the other cores are idle. Check per-thread CPU and flame graphs to confirm whether the processor is truly the bottleneck.

## 7. Commonly Misdiagnosed Cases

### Case A: The Reader Is the Bottleneck

A job reads data via a `SELECT ... ORDER BY` query without a suitable index, supplying only 700 items per second. The processor uses 10% CPU and the writer barely waits. Going from 1 to 16 processor threads cannot produce 10,000 items/s because **the source does not supply data fast enough**.

Remediation: inspect the execution plan, indexes, keyset-based stable paging, fetch size, DB load, and consider partitioning if data can be split by key. Benchmark the query again before deciding to add workers.

### Case B: The Processor Is Truly CPU-Bound

A job performs heavy encryption, normalization, or complex parsing. The processor takes most of the runtime; the reader and writer still have headroom; profiling proves CPU is heavily consumed in processing logic. When items are independent and the processor is thread-safe, trying 2, 4, or 8 threads is justified.

You still must check container CPU quotas: `Runtime.getRuntime().availableProcessors()` and the host's core count do not guarantee the JVM is allowed to use all of them. Use the actual CPU available and the runtime environment's limits.

### Case C: The Writer Is Slow Due to Locks

16 threads process quickly, but the writer writes to the same table with a hot index and long transactions. The DB exhibits lock waits, deadlocks, and rollbacks. Adding threads can push more writes into the queue without increasing commit speed.

Remediation: fix key update ordering, batch writes properly, partition data to avoid contention, pick an appropriate chunk size, and optimize indexes/transactions. If the writer is a hard bottleneck, adding processor threads will not change that limit.

### Case D: External Service Is Rate-Limited

The processor calls a REST API with a quota of 200 requests/s. Pushing from 4 to 32 threads causes HTTP 429 responses to spike; retries generate extra load and lengthen job runtime. The optimal throughput zone must stay under the sustainable quota, with appropriate timeouts, retry/backoff, and inflight limits.

**Successful completion rate** after retries is the true measure, not how many HTTP requests are sent per second.

## 8. Understanding Multi-Threaded Steps Accurately in Spring Batch 6

Spring Batch 6 supports configuring a `TaskExecutor` on a `Step` to process items across multiple threads. **In Spring Batch 6's multi-threaded step mechanism:**

- `ItemProcessor` invocations can run concurrently on worker threads.
- Item reading (`ItemReader`) and item writing (`ItemWriter`) still happen sequentially on the step's coordinator thread.
- Processors sharing state must be thread-safe. Stateful beans, caches, counters, formatters, and unsafe resources can cause race conditions.
- The chunk transaction is bound to the coordinator thread; processor calls on worker threads **do not automatically join that same transaction** because Spring transaction context is thread-bound.
- If the entire chunk needs to run on a worker thread with its own transaction, consider **local chunking**; Spring Batch 6 provides `ChunkTaskExecutorItemWriter`, though transaction management and retry/skip handling for the delegate chunk processor must be designed carefully.

This point is critical when reading blog posts or sample code from older Spring Batch versions: behavior and API details may differ, so always verify against **the version you are running**.

### 8.1. Experiment Configuration with Bounded Threads

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.item.ItemProcessor;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PaymentBatchConfiguration {

    public record PaymentRow(long paymentId, BigDecimal amount) {}
    public record PaymentResult(long paymentId, BigDecimal normalizedAmount) {}

    @Bean
    public ThreadPoolTaskExecutor paymentProcessorExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("payment-processor-");
        return executor;
    }

    @Bean
    public ItemProcessor<PaymentRow, PaymentResult> paymentProcessor() {
        return row -> {
            BigDecimal amount = row.amount()
                    .setScale(2, RoundingMode.HALF_UP);
            return new PaymentResult(row.paymentId(), amount);
        };
    }

    @Bean
    public Step paymentStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<PaymentRow> reader,
            ItemWriter<PaymentResult> writer,
            @Qualifier("paymentProcessor")
            ItemProcessor<PaymentRow, PaymentResult> processor,
            @Qualifier("paymentProcessorExecutor")
            ThreadPoolTaskExecutor executor) {

        return new StepBuilder("paymentStep", jobRepository)
                .<PaymentRow, PaymentResult>chunk(200)
                .transactionManager(transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(executor)
                .build();
    }
}
```

This example focuses on **controlled thread placement**. `PaymentRow` and `PaymentResult` are defined as Java `record`s; the processor is a function with no shared mutable state. The reader, writer, `JobRepository`, transaction manager, and actual data store must be configured separately to run end-to-end.

`corePoolSize=4`, `maxPoolSize=4`, and `queueCapacity=16` are **experimental values only**, not a recommended production configuration. A fixed pool with a bounded queue makes utilization visible; the rejection/full-queue policy must be chosen according to your SLA and `TaskExecutor` behavior.

Do not infer from the code above that the writer runs concurrently or that the job will run four times faster. Run the same step with a synchronous executor (`SyncTaskExecutor`) or without an executor first, and compare.

### 8.2. Example of an Unsafe Processor

```java
// Buggy example: shared bean, non-atomic count++ increment.
class UnsafeProcessor implements ItemProcessor<PaymentRow, PaymentResult> {
    private long count;

    @Override
    public PaymentResult process(PaymentRow row) {
        count++; // Increments can be lost when multiple worker threads call concurrently.
        return new PaymentResult(row.paymentId(), row.amount());
    }
}
```

To track item counts, prefer **Spring Batch metadata** or metrics/atomic counters for monitoring; avoid using a mutable counter as the business source of truth. Furthermore, replacing `count` with `AtomicLong` only fixes a race on the counter—it does not automatically make other data mutations thread-safe.

Ways to avoid bugs:

- Design stateless processors that take immutable input and return immutable output.
- If a shared cache is used, choose an appropriate implementation and consistency strategy.
- Do not share a non-thread-safe `EntityManager` across processor threads.
- With partitioning, use `@StepScope` for components holding per-**StepExecution** state where appropriate; do not assume `@StepScope` creates a separate instance per thread within **the same step execution**.
- Test for races, duplicates, lost updates, and restarts using reconciled data; performance testing alone will not uncover all concurrency bugs.

### 8.3. Transactions and Side Effects

Because a processor in Spring Batch 6 can run on a worker thread **outside the chunk transaction**, processors should ideally stick to pure data transformation. If a processor performs DB writes, HTTP calls, or emits events, you must design explicit transactions, idempotency, retries, and ensure consistent business effects.

For example: the processor calls an HTTP service to create an invoice, and then the writer fails and rolls back the step's transaction. The HTTP call does not automatically roll back, so a restart can call it again and create a duplicate invoice. Increasing concurrency makes this scenario harder to control. Move side effects to the writer or a controlled publishing path, or use idempotency keys, outbox/staging tables, and proper reconciliation.

## 9. A Benchmark Showing the Saturation Zone

Suppose a step processes 1,200,000 items, the processor is moderately CPU-bound, and the writer uses a DB with 8 effective connections. The numbers below are **entirely hypothetical**, used to illustrate how to interpret metrics:

| Processor Worker Threads | Successful Throughput | Step Elapsed | App CPU | DB p95 Write Latency | Retries/Rollbacks |
|---:|---:|---:|---:|---:|---:|
| 1 | 2,000 items/s | 600 s | 28% | 18 ms | 0 / 0 |
| 2 | 3,500 items/s | ~343 s | 47% | 20 ms | 0 / 0 |
| 4 | 5,000 items/s | 240 s | 72% | 26 ms | 0 / 0 |
| 8 | 5,200 items/s | ~231 s | 88% | 65 ms | 2 / 1 |
| 16 | 4,100 items/s | ~293 s | 92% | 160 ms | 35 / 12 |

Compared to `4` threads, `8` threads increase throughput by only about 4%, while write latency and errors start rising. `16` threads actively slow the system down.

**A reasonable choice in this example** is to keep `4` threads while investigating the writer/DB, then repeat the benchmark on the same workload. If 8 threads later yield a meaningful improvement across multiple runs without degrading tail latency or correctness and stay within resource limits, the conclusion may change.

Speed achieved in a single step also does not prove the job's SLA is met: you must check dependent steps, launch/scheduling time, final commit, and post-processing reports.

### Checking Measurement Quality

- Compare the exact same input dataset, filter/skip ratios, and reconciliation outcomes.
- Warm up first, then run multiple iterations; record median, min/max, and p95/p99 chunk times.
- Keep chunk size, isolation level, page/fetch size, and writer configuration identical when varying only thread count.
- Do not run new benchmarks concurrently with DB backups, reindexing, or other production jobs unless you can account for their impact.
- Keep container CPU/memory limits unchanged; record pool sizes and queue state.
- Test kill/restart to catch duplicate processing and corrupted metadata.
- Document architectural differences clearly; a multi-threaded processor and a partitioned step are not equivalent tests.

## 10. Adding Threads Can Corrupt Data, Not Just Slow Things Down

Common failure modes:

| Failure Mode | Mechanism | Prevention |
|---|---|---|
| Lost update | Multiple processors mutate a shared counter/map | Stateless processor, proper locking/atomics, or partitioned state |
| Duplicate output | Retry or restart when side effects are not idempotent | Unique business key, UPSERT/conditional write, outbox, reconciliation |
| Out-of-order output | Items finish asynchronously with varying processing times | Do not rely on order unless guaranteed; carry a sequence/key |
| Pool starvation | Threads waiting on DB connections or HTTP client pools | Measure active/pending; cap concurrency within capacity |
| Deadlock/lock contention | Multiple transactions updating the same keys/indexes | Partition by key, optimize transactions, retry with backoff |
| Retry storm | Many concurrent tasks fail and retry together | Backoff with jitter, rate limiting, circuit breakers where appropriate |
| Heap/GC growth | Many items/chunks or requests buffered in queues | Bounded queues, tune chunk/concurrency, inspect allocations |
| Corrupted checkpoint | Custom reader/writer persisting inconsistent state | Test restarts, `ExecutionContext`, proper step scoping |
| Broken transaction assumptions | Processor thread does not inherit chunk transaction | Clear transaction boundaries, move side effects to the right stage |

A job counts as improved only when **results are accurate and operation is stable** with throughput/latency meeting targets. A pretty "items processed/s" chart is not enough if records are dropped or duplicated on retry.

## 11. Choosing a Scaling Strategy by Bottleneck

| Measurement Finding | Priority Action | When to Consider Scaling |
|---|---|---|
| Slow SQL reader, bad plan | Fix SQL/indexes, stable keyset paging, tune fetch size | Partition by ID range/file when the source can handle multiple readers |
| CPU-bound processor, independent items | Profile, reduce allocations/redundant algorithms | Multi-threaded processor on remaining idle cores |
| Writer with many round-trips | JDBC batch/bulk writes, review commit/chunk size | Local chunking/partitioning if DB has capacity and keys are independent |
| Independent steps | Remove serial waits between flows | Parallel steps with bounded pools |
| Naturally shardable data | Partition keys and `ExecutionContext` per range | Local/remote partitioning when partition balance and checkpoints are clear |
| Fast manager reading, expensive process/write | Decouple processing from the reader if beneficial | Remote chunking, balancing broker and message overhead |
| A step must run on a dedicated node | Shift resources or execution environment | `RemoteStep` in Spring Batch 6 |
| Rate-limited external API | Rate limiter, backoff, timeouts, caching if valid | Scale concurrency only up to the allowed quota |
| DB saturated on I/O or locks | Tune workload, schema, write strategy | Scale the database or redistribute load before adding workers |

### Key Things to Remember in Spring Batch 6

**Multi-threaded step** primarily scales item processing; the step's reader and writer remain sequential. **Parallel steps** require independent flows. **Local chunking** lets chunks be processed on another thread, but you must ensure transaction management and fault tolerance on the corresponding delegate. **Partitioning** creates multiple `StepExecution` instances with separate input contexts/data boundaries. **Remote chunking** uses middleware to send chunks to workers. **RemoteStep** offloads an entire step to another machine and does not automatically shard a single step.

Adding any scaling model increases the number of components to observe, possible states, and restart requirements. Therefore, the best design is not necessarily the one with the most threads or the most nodes.

## 12. Production Investigation Playbook

Suppose a batch job normally takes 20 minutes, but last night it took 55 minutes. Do not add threads right away. Investigate in order:

1. **Define the scope:** which job, `JobExecutionId`, which step ran long, start/end times, and whether the dataset and prior-day load were the same.
2. **Verify correctness first:** did the job end `FAILED`, have high retries/skips/rollbacks, abnormal data growth, or input skew?
3. **Compare per-stage timings:** did the reader slow down due to a query plan change? Processor due to new code? Writer due to indexes/locks? Commit due to storage?
4. **Correlate with infrastructure at that time:** database backups, CPU throttling, broker queues, connection waits, network issues, deployments, GC.
5. **Apply the lowest-risk intervention:** fix SQL, improve batch efficiency, restore lost capacity, or cap retries; only test adding threads if measurements prove the concurrently runnable processing stage is the bottleneck.
6. **Run a canary or controlled benchmark:** verify end-to-end throughput, p95 latency, errors/rollbacks, CPU/DB, and output reconciliation.
7. **Prepare a configuration rollback:** record thread counts, chunk size, pool sizes, and app version before changing anything so you can revert to the proven-safe configuration.

To keep logs useful across multiple threads, attach `jobExecutionId`, `stepExecutionId`, partition key, and business key to log/tracing messages; avoid relying solely on thread names that vary across runs.

### Short Report Template

```text
Job / Step:
Dataset and valid item count:
SLA:
Baseline (1 thread): duration, throughput, p95, errors:
Largest time consumer:
Evidence: item timers / CPU / DB waits / API quota:
Hypothesis:
Experiment: chunk size = ..., threads = 1/2/4/8
Results per level: throughput, speedup, heap, DB waits, retries:
Reconciliation: source count/checksum -> target count/checksum:
Restart test: PASS/FAIL and scenario:
Selected configuration:
Monitoring conditions and rollback threshold:
```

## 13. Hands-On Exercise: Dissecting "More Threads Is Always Faster"

A company has a job transforming 1 million records:

- `readCount = 1,000,000`, `writeCount = 980,000`, with 20,000 records validly filtered out.
- The sequential step takes 500 seconds.
- The team increases processor threads from 1 to 8; the step takes 420 seconds.
- Machine-wide CPU rises from 18% to 35%, and p95 write latency doubles.
- The processor was measured at roughly 30% of baseline time; reader/writer account for the remaining 70%.

Complete the following tasks:

1. Compute effective output throughput for both configurations: `980,000 / 500 = 1,960 items/s`, `980,000 / 420 ≈ 2,333 items/s`.
2. Compute observed speedup: `500 / 420 ≈ 1.19`, far below 8.
3. Use Amdahl's Law with `p=0.30`, `n=8` to estimate the ideal ceiling: `1/(0.70 + 0.30/8) ≈ 1.36`. Explain why a measured 1.19 is reasonable.
4. Propose two measurements to inspect the reader/writer (item/chunk timers, SQL plan, active DB connections, or lock waits).
5. Design a benchmark varying only thread count `1, 2, 4, 8`, holding chunk size and input constant; describe criteria for rejecting risky configurations.
6. Kill the job mid-run; verify there are no duplicate or missing outputs, then reconcile the restart results.
7. Write a conclusion selecting the thread count based on data rather than host CPU core count.

**Passing criteria:** identify the bottleneck with evidence, explain the bounded scaling efficiency, propose optimizations at the right layer, and prove data remains accurate across restarts.

## 14. Self-Check Questions

1. A machine has 16 cores and average CPU is 8%; why is that data insufficient to decide to add threads?
2. In a Spring Batch 6 multi-threaded step, which components run in parallel and why can the writer still limit throughput?
3. If the processor calls an API capped at 100 requests/s, what consequences can adding threads cause?
4. Why might increasing a connection pool from 4 to 32 connections fail to increase throughput when the DB already suffers from lock contention?
5. How do `throughput`, `latency`, `concurrency`, and `speedup` differ?
6. When `writeCount` is lower than `readCount`, what valid causes should you check?
7. Does `@StepScope` mean one separate bean per thread within the same `StepExecution`?
8. Why does the chunk transaction not automatically cover an `ItemProcessor` running on a worker thread in Spring Batch 6?
9. When should you choose partitioning instead of adding processor threads?
10. Can you accept a configuration that is 20% faster if it produces duplicate outputs after a restart? What mechanisms must be added?

## 15. References

- [Spring Batch 6 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html). Documentation on multi-threaded steps, parallel steps, local chunking, remote chunking, partitioning, and `RemoteStep`.
- [Spring Batch 6 — Micrometer support](https://docs.spring.io/spring-batch/reference/6.0/spring-batch-observability/micrometer.html). Timers `spring.batch.job`, `spring.batch.step`, `spring.batch.item.*`, `spring.batch.chunk.write`.
- [Spring Batch 6 — Frequently Asked Questions](https://docs.spring.io/spring-batch/reference/6.0/faq.html). Notes on concurrency, restartability, and partitioned processing.
- [Spring Batch 6 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing.html). Transactions, commit intervals, and how a step processes chunks.
- [Spring Framework — Scheduling and Task Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html). `TaskExecutor` mechanics and thread pools at the Spring layer.

> **Key takeaway:** adding threads is only justified when the parallelizable work is proven to be the throughput limiter and dependent layers still have headroom. Optimization is measured by accurate completed business results, SLA compliance, and safe retry/restart behavior—not by the number of configured threads.
