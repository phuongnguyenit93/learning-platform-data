# Identifying Job Bottlenecks in Spring Batch

## 1. Why Identify Bottlenecks Before Scaling?

In Spring Batch, a **Job** can consist of multiple **Steps**; each Step may read data, process it, write results, communicate with external services, and manage transactions. For large workloads, Job execution time is typically dominated by a few resources or stages with the lowest serving capacity, known as a **bottleneck**.

For example, a Job importing 10 million transactions takes 4 hours. Increasing the thread count from 2 to 8 does not guarantee cutting the time to 1 hour: if all threads wait on the database to write data, increasing concurrency can lead to lock contention and longer connection wait times. The goal of demand analysis is to **determine the actual limits through measurement** first, and only then choose a scaling approach: multi-threaded steps, parallel steps, partitioning, or distributed processing.

After this lesson, learners will be able to:

- Distinguish a slow Job from the cause of why the Job is slow; analyze bottlenecks at the Job, Step, chunk, and infrastructure levels.
- Measure execution time, throughput, latency, wait time, errors, and resource utilization using comparable metrics.
- Identify signs of contention at the reader, processor, writer, transaction, connection pool, database, JVM, and external systems.
- Design single-variable experiments, validate hypotheses, and estimate safe scaling capacity.
- Produce an evidence-based conclusion report, accounting for thread safety, restartability, and data correctness.

## 2. Understanding Bottlenecks and Measurement Scope

A **bottleneck** is the stage or resource limiting the rate at which work completes under the current load conditions. Bottlenecks can shift: after optimizing the read SQL, processing CPU may become the new limit; after increasing the number of workers, the connection pool or commit speed may become the limit.

You cannot draw conclusions solely from symptoms like "low CPU", "slow Step", or "many threads". Three questions must be answered simultaneously:

1. **Where is the Job slow?** For example: the source-reading Step accounts for 70% of Job time, or 95% of chunks take over 2 seconds.
2. **Why is that stage slow?** For example: the query performs a full table scan, waits for a connection, experiences lock contention, or calls a high-latency API.
3. **What change improves the metrics?** For example: adding an index reduces query p95 latency, and overall Job throughput increases for the same data volume.

### 2.1. Four Layers of Observation

| Layer | Question to Answer | Metrics Worth Measuring |
|---|---|---|
| Job | How long does the entire Job take; is it waiting on a scheduler or initialization? | Job start/end, status, total valid records, SLA |
| Step | Which Step determines the Job completion time? | Step start/end, read/write/filter/skip/commit/rollback count |
| Chunk and operations | Is the time spent in reading, processing, writing, or committing? | p50/p95/p99 read/process/write/chunk duration, batch size, transaction latency |
| Resources | Is the stage slow due to CPU, I/O, database, network, or contention? | CPU, GC, heap, disk, network, query plan, lock waits, connection pool, thread pool |

In a chunk-oriented Step, the logical flow is typically:

~~~text
Data source -> ItemReader -> ItemProcessor -> ItemWriter -> Commit
                   |              |              |
              Query / file     CPU / API        SQL / I/O
                          [Repeated per chunk]
~~~

The reader, processor, and writer do not necessarily consume the same amount of time. Beyond business logic steps, there is also bean creation, opening the reader, acquiring transactions, checkpointing, updating the JobRepository, flushing, and committing. If a Step uses multiple threads, component timings can **overlap**; therefore, do not simply sum all per-thread timers to infer wall-clock duration.

### 2.2. Wall-Clock Time, Service Time, and Wait Time

- **Wall-clock duration**: the actual elapsed time from start to finish; the primary metric when comparing against the SLA.
- **Service time**: the time a resource spends directly processing a request, such as the CPU running the processor or the database executing an SQL statement.
- **Wait time**: the time spent waiting for resources, connections, locks, queues, API responses, or I/O.
- **Throughput**: the number of records successfully processed per second (or bytes/second, chunks/second); the definition of a record must be stated clearly.
- **Latency**: the time to complete one item/chunk/request; p95/p99 percentiles should be examined alongside the average because the slow tail can determine the SLA.

Suppose a chunk has 500 records and takes 800 ms, mostly for writing and committing. The approximate capacity of **a single sequential write path** is 500 / 0.8 = **625 records/second**, excluding read and processing time. Adding CPU will not resolve this limit if the database can still only complete that amount of work.

## 3. Metrics for Locating Bottlenecks

### 3.1. Foundational Formulas

With the same dataset and measurement conditions:

~~~text
job_duration_s   = job_end - job_start
throughput_read  = read_count / step_duration_s
throughput_write = write_count / step_duration_s
speedup(p)       = T(1 worker) / T(p workers)
efficiency(p)    = speedup(p) / p
~~~

Here, **read_count** does not necessarily equal **write_count** because the processor can filter records (by returning null) or the skip mechanism can bypass failed items. It is also necessary to record **filter_count**, **read_skip_count**, **process_skip_count**, and **write_skip_count**. Use the number of successfully written records or completed business records to evaluate output throughput; do not call a Job "faster" if it simply writes fewer records due to unexpected filtering or skipping.

For sequential Steps, Job duration is approximately the sum of Step durations plus overhead. For parallel Steps, the **critical path** determines when the Job finishes:

~~~mermaid
flowchart LR
  A[Job start] --> B[Preparation Step]
  B --> C[Source validation Step: 4 min]
  B --> D[Transformation Step: 12 min]
  C --> E[Closing Step: 2 min]
  D --> E
  E --> F[Job end]
~~~

In the diagram above, the two middle Steps run in parallel. If the preparation Step duration is negligible, the approximate Job duration is **max(4, 12) + 2 = 14 minutes**, not 4 + 12 + 2 = 18 minutes. If the preparation Step takes an additional t minutes, add t to the result. When reporting, use actual timestamps from the JobRepository to construct the timeline and avoid double-counting overlapping durations.

If the fraction of work that must remain sequential is **s**, and the parallelizable portion runs across **p** workers, the ideal limit according to Amdahl's Law is:

~~~text
max_speedup(p) = 1 / (s + (1 - s) / p)
~~~

If s = 20%, even with infinite workers the ideal maximum speedup is 5x. In practice, synchronization overhead, data distribution, connections, the database, and partition imbalance push the limit even lower.

### 3.2. Practical Symptom Patterns

| Observed Symptom | Priority Hypothesis | Direct Verification |
|---|---|---|
| Process CPU is continuously high, many RUNNABLE threads | CPU-heavy processor, data transformation, or serialization | Java Flight Recorder (JFR), CPU profiler, process/item duration |
| Application CPU is low yet Step is slow, SQL reads take long | Reader/DB read/I/O is the bottleneck | Slow query logs, EXPLAIN ANALYZE in a test environment, database scans and I/O |
| Write/chunk p95 rises sharply when adding workers | Writer/commit, locks, or transaction log is congested | DB lock waits, commit duration, batch size, write throughput |
| Active connections hit max, pending requests increase | Connection pool is the limit | HikariCP active/idle/pending/timeout and max pool configuration |
| Execution time grows alongside GC pauses, heap approaches limit | Object allocation, overly large chunks, or retaining data too long | GC logs/JFR, allocation profile, heap, live set |
| Many WAITING/BLOCKED threads or queues growing longer | Locks, mutexes, rate limits, executor, or downstream bottleneck | Thread dumps, executor active/queue metrics, lock contention |
| High retry/rollback counts, low output throughput | Data errors, API failures, timeouts, or transaction conflicts | Retry count, rollback count, exceptions, dependency p95 |
| One partition runs much longer than the other partitions | Data skew, hot keys, or uneven distribution | Throughput, duration, and record count per partition |
| JobRepository writes slow down when there are very many Steps | Metadata DB/JobRepository has become a point of contention | SQL and lock waits on metadata tables, commit count, update frequency |

Each symptom is only a **hypothesis**. For example, low JVM CPU may be caused by waiting on the database, or it may be caused by the scheduler not allocating resources yet or configuring too few threads; it must be verified against the wait metrics and utilization of the relevant component.

## 4. Collecting a Comparable Baseline

Do not optimize without a **baseline**. At a minimum, a baseline requires:

1. **Workload description**: record count, average size, data distribution, filter/skip ratio, duplicate records, write target, processing order, and partition count.
2. **Configuration snapshot**: Spring Batch/JDK version, reader/writer, chunk size, fetch size, worker count, connection pool, API limits, CPU count, and heap capacity.
3. **Consistent load conditions**: the same snapshot or an equivalent dataset, the same indexes, and the same contention from other workloads; flag the first run when caches/JIT are still cold.
4. **A reference benchmark run**, measuring Job/Step wall-clock duration, output throughput, error rate, commit/rollback counts, p50/p95/p99, and CPU/GC/DB.
5. **Multiple runs when feasible**; compare the median and variance, and record the run ID, timestamp, and conditions to explain outliers.

Metrics read after a Job finishes show which Step was slow; understanding **why** it was slow requires observing the Job while it is running. You can sample every 5–15 seconds in a test environment, or use appropriate sampling in production to limit overhead. Mark timestamps of database maintenance, backups, network events, GC pauses, and external load changes.

**Define measurements before running:** a transaction is considered complete once data is written and successfully committed; avoid mixing "records read" with "records written". With remote processing or retries, also separate attempt counts from completed business items.

## 5. Using Spring Batch to Find Slow Steps

### 5.1. JobRepository and StepExecution

Spring Batch records execution metadata in the JobRepository. **JobExecution** records the status and timing of the Job; **StepExecution** provides fields suited for analysis such as:

- start/end time, status, exit status;
- read count, write count, filter count;
- read/process/write skip count;
- commit count and rollback count.

Example **PostgreSQL** query, assuming the default Spring Batch metadata schema and a finished JobExecution:

~~~sql
SELECT
    s.STEP_NAME,
    s.STATUS,
    s.READ_COUNT,
    s.WRITE_COUNT,
    s.FILTER_COUNT,
    s.READ_SKIP_COUNT,
    s.PROCESS_SKIP_COUNT,
    s.WRITE_SKIP_COUNT,
    s.COMMIT_COUNT,
    s.ROLLBACK_COUNT,
    ROUND(
        EXTRACT(EPOCH FROM (s.END_TIME - s.START_TIME)),
        2
    ) AS duration_seconds,
    ROUND(
        s.WRITE_COUNT /
        NULLIF(EXTRACT(EPOCH FROM (s.END_TIME - s.START_TIME)), 0),
        2
    ) AS write_items_per_second
FROM BATCH_STEP_EXECUTION s
WHERE s.JOB_EXECUTION_ID = :job_execution_id
  AND s.START_TIME IS NOT NULL
  AND s.END_TIME IS NOT NULL
ORDER BY s.START_TIME, s.STEP_EXECUTION_ID;
~~~

Replace the **:job_execution_id** parameter with the execution under investigation. Table schemas/prefixes or timestamp data types may differ depending on configuration and database; adjust the syntax accordingly. If a Step has not finished yet, **END_TIME** may be null; use the current sampling timestamp to calculate a provisional rate, and clearly note that it is an estimate.

**How to interpret:**

- A Step with a large wall-clock duration on the **critical path** is the first candidate for investigation.
- High **READ_COUNT** but low **WRITE_COUNT** warrants analyzing FILTER/SKIP counts before concluding the writer is slow.
- Abnormal **ROLLBACK_COUNT** may reflect retries/transaction conflicts; inspect logs for the root error cause.
- An overly high **COMMIT_COUNT** relative to write volume may indicate the chunk size is too small, though it does not automatically prove that increasing chunk size will improve performance.
- When using partitioning, the sum of worker Step durations is not the wall-clock duration of the manager Step; compare individual partitions and their start/end timestamps.

Note: StepExecution reports **aggregate Step results** and does not separately provide timings for the reader, processor, writer, or SQL. Drawing root-cause conclusions requires combining it with the instrumentation and metrics below.

### 5.2. Micrometer, Actuator, and Contextual Logging

In modern Spring Batch versions with Micrometer integration, you can track timers/counters for Job execution, Step execution, item reads, item processing, and chunk writes. When using Spring Boot, Actuator and observability systems like Prometheus/Grafana help inspect percentiles, trends, and correlations over time. Exact metric names, tags, and export setup must be verified against your project's **Spring Batch/Spring Boot version**; do not assume a sample dashboard always matches.

When default metrics do not isolate chunk timings, add a **ChunkListener**. The example below measures chunk wall-clock duration between the pre-chunk and post-chunk callbacks, using a monotonic clock to avoid effects from system clock adjustments:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

import java.util.concurrent.TimeUnit;

@Component
public class ChunkTimingListener implements ChunkListener {

    private final MeterRegistry registry;
    private final ThreadLocal<Long> startNanos = new ThreadLocal<>();

    public ChunkTimingListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        startNanos.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        record(context, "success");
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        record(context, "error");
    }

    private void record(ChunkContext context, String outcome) {
        Long start = startNanos.get();
        try {
            if (start != null) {
                long elapsed = System.nanoTime() - start;
                Timer.builder("custom.batch.chunk.duration")
                    .tag("step", context.getStepContext().getStepName())
                    .tag("outcome", outcome)
                    .register(registry)
                    .record(elapsed, TimeUnit.NANOSECONDS);
            }
        } finally {
            startNanos.remove();
        }
    }
}
~~~

Register the listener on the Step using **.listener(chunkTimingListener)** in the existing Step configuration. **ThreadLocal** keeps separate timestamps per thread; calling **remove()** after each chunk prevents retaining data in the thread pool. This timer measures duration across chunk callback boundaries, which may include reading/processing/writing and transactions; it **does not separate** those components. To separate them in detail, add measurements around the reader, processor, writer, or use JDBC instrumentation. For a listener shared across multiple Steps, only use bounded-cardinality tags such as Step name and outcome; do not use transaction ID, item ID, or jobExecutionId as metric tags because they cause cardinality explosion.

If you need p95/p99 views, configure appropriate histogram distributions or percentiles in Micrometer/Prometheus; a standalone timer does not automatically expose all percentiles in the observability backend.

### 5.3. Cross-Referencing with Underlying Systems

- **Application/JVM**: per-core CPU, per-thread CPU distribution, JFR, allocation rate, heap, GC pauses, and thread dumps. A RUNNABLE thread does not automatically mean it is consuming CPU; cross-check with sampling/profilers.
- **Database**: queries/second, p95 duration, index scan/seq scan, buffer/cache hit ratio, I/O, lock waits, deadlocks, commit duration, and transaction logs. Observe both the read source and the write target.
- **Connection pool**: active, idle, pending, max size, timeouts; rising pending counts while active hits max indicate connection waiting.
- **Executor/worker**: active threads, queue depth, wait time, completed task count, and idle time percentage.
- **Network/API/queue**: request rate, timeouts, retries, latency, rate limiting, message lag, throughput, and acknowledgment latency.
- **Host/container**: CPU throttling, memory pressure, disk IOPS/throughput, network bandwidth; a container hitting its CPU quota can still be throttled even if the host has spare capacity.

Correlation is key: if chunk p95 increases at the exact same time connection-pending increases, check the pool and query duration; if pending stays at 0 while write p95 increases, shift focus to locks, I/O, and commits in the database.

## 6. Step-by-Step Bottleneck Investigation Workflow

### Step 1 — Select a JobExecution and Build a Timeline

Identify the SLA (for example, completing data import before 06:00), processed volume, and when the Job became slow. Record timings for the Job, each Step, parallel branches, retries, and final completion time. Mark the critical path. Do not focus on a Step consuming 90% CPU if it runs in parallel and finishes earlier than another branch.

### Step 2 — Narrow Down the Slow Step and Phase

Compare write throughput, read throughput, chunk p95, read/process/write durations, commit count, and rollback count. For a chunk-based Step, ask targeted questions:

- Is the reader waiting on SQL, files, or object storage, or not supplying data fast enough?
- Is the processor CPU-intensive, allocating too many objects, or making synchronous API calls?
- Is the writer actually using JDBC batching or writing row by row? Is it waiting on locks, flushes, the transaction log, or the network?
- Are chunks too small causing excessive commits, or too large prolonging locks/rollbacks and increasing memory usage?

If a Step mainly runs a tasklet, an aggregation query, or an external system command, place instrumentation directly around that operation; do not force the reader–processor–writer model onto every Step.

### Step 3 — Find a Verifiable Resource Limit

Place application metrics alongside infrastructure metrics over the same time window. For example:

- App CPU at 95% of allocated cores, high processor p95, database still idle → prioritize profiling the processor.
- App CPU at 20%, workers waiting on SQL, database disk I/O saturated → prioritize read data, query plans/indexes, or I/O.
- Active pool 20/20, pending 50, DB CPU 40% → likely a small pool or connections held too long; measure connection hold time before enlarging the pool.
- DB CPU 95%, transaction/lock waits rising sharply when adding workers → the database is the active limit; increasing the pool/workers may make things worse.

Do not apply a single CPU threshold to every system: 80% CPU can be normal, whereas 80% CPU accompanied by rising p99 latency and growing queues is a signal to investigate.

### Step 4 — Test One Change and Re-Measure

Formulate a falsifiable hypothesis, for example: "Write duration is high because each item issues a separate INSERT; batching 500 records per batch will reduce round-trips and raise throughput without changing the valid record count." Run an A/B test with the same dataset and all other settings unchanged, measuring at least wall-clock duration, throughput, p95, errors, commits/rollbacks, CPU/DB/GC, and data correctness.

A generally useful testing order is:

1. Fix queries missing indexes, N+1 queries, redundant processing, and unnecessary API calls.
2. Tune fetch size, JDBC batching, and chunk size against real data, evaluating memory and transaction hold time.
3. Address lock contention, connection handling, and downstream quotas.
4. Once a single thread/partition is efficient, increase concurrency or partition counts in controlled steps.

### Step 5 — Confirm the Bottleneck Has Actually Shifted

A change is only considered beneficial if **Job duration decreases or output throughput increases** on an equivalent workload, while data correctness and restart behavior remain intact. If throughput plateaus while adding workers increases DB wait times, you have hit a shared resource limit; adjust the architecture or capacity rather than continuing to add workers.

## 7. Example: Adding Workers Does Not Make the Job Faster

Suppose a Job imports 500,000 orders from a source database to a target database. The reader is already partitioned by primary key so each partition reads a non-overlapping range, the writer uses JDBC batching, and each worker processes its own chunks. The team measures the same data snapshot across configurations:

| Workers | Output Throughput | Target DB CPU | p95 Connection Wait | Observation |
|---:|---:|---:|---:|---|
| 1 | 520 orders/s | 35% | 0 ms | Baseline reference |
| 2 | 890 orders/s | 60% | 10 ms | Good scaling |
| 4 | 1,030 orders/s | 88% | 65 ms | Starting to saturate |
| 8 | 1,010 orders/s | 95% | 240 ms | No longer effective |

*The figures above are illustrative examples, not a general Spring Batch benchmark.*

With 1 worker, speedup is 1. With 4 workers, speedup is about 1,030 / 520 = **1.98**, so efficiency is only around 1.98 / 4 = **49.5%**. With 8 workers, throughput even drops slightly; connection wait time climbs alongside database CPU.

**Hypothesis:** the target database or its write path is the current limit. Additional checks are needed on INSERT/batch p95, lock waits, commit latency, pool utilization, and transaction logs to distinguish a genuinely overloaded database from an undersized pool or inefficient write query. Database CPU at 95% alone is insufficient evidence to conclude.

**Next experiment:** keep 4 workers, compare the current batch insert against an optimized write strategy (if the writer is not batching yet), or inspect indexes/triggers/locks on the target table. If throughput rises and write p95 drops with identical data accuracy, the hypothesis is supported. If the database remains saturated, re-evaluate table partitioning, processing windows, write capacity limits, or ingestion architecture.

Note that in this example, splitting primary key ranges prevents workers from reading duplicate records. Do not blindly apply 8 threads to a stateful cursor reader with shared state before confirming thread safety.

## 8. Moving from Measurement Results to a Scaling Strategy

| Proven Condition | Suitable Approach | Aspects to Evaluate |
|---|---|---|
| CPU-heavy processor, items can be processed independently, source/target have spare capacity | Multi-threaded step or partitioning | Reader/writer thread safety, actual core count, ordering, restart |
| Multiple independent Steps lie on the critical path | Parallel steps | Data dependencies, transactions, and shared resources |
| Dataset can be split into disjoint key ranges, data skew exists | Partitioning, design a balanced partitioner | Idempotency, checkpoints, load distribution, straggler handling |
| Single machine runs out of CPU/RAM while database and network still have capacity | Remote partitioning or remote chunking | Messaging, task distribution/recovery, failure modes, JobRepository |
| Database or API is the shared bottleneck | Optimize SQL/batching, scale downstream capacity, or rate-limit | Locks, connection pool, quotas, retry storms, consistency |
| Duration is dominated by retries/rollbacks/GC | Fix errors, profile memory, tune retry/skip and transaction strategies | Correctness, timeouts, retry limits, restart |

Spring Batch can increase throughput through multi-threaded steps, parallel steps, partitioning, and distributed models; however, **scaling is only worthwhile if underlying resources actually have headroom**. When evaluating an approach, also account for:

- **Thread safety**: never assume a stateful ItemReader/ItemWriter is safe for shared access; use thread-safe designs or per-partition readers, and test under concurrency.
- **Restart/checkpoint**: if a process crashes mid-chunk, can the Job resume without missing records or misprocessing duplicates? Verify ExecutionContext and commit boundaries.
- **Idempotency and non-overlapping partitions**: reprocessing the same order must not create duplicates or invalid overwrites; each partition must have clear range boundaries.
- **Data paths and shared resources**: workers may still contend over the same DB, connection pool, queue, file, or API quota.
- **Ordering**: increasing concurrency can alter read and write order; if business rules require ordering, define the guarantee scope before implementation.
- **Failure/retry**: concurrent retries can amplify load; configure limits, backoff, and monitor retry rates.

A good scaling design optimizes the **entire Job** within the limits of CPU, RAM, I/O, connections, data accuracy, and real-world operational constraints—not simply the design with the most threads.

## 9. Common Diagnostic Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at total Job duration | Misses the critical-path Step, chunk, or branch | Build a Job/Step timeline and analyze wall-clock durations |
| Treating read count as completed records | Throughput appears inflated when filters/skips/retries occur | Use write count alongside filter/skip counters and business invariants |
| Summing durations of parallel partitions | Reports higher duration than actual elapsed time | Compare timestamps, identify the critical path and stragglers |
| Blindly increasing task executor/workers | Increases queuing, connection waits, locks, or CPU throttling | Measure infrastructure headroom and step up concurrency gradually |
| Increasing chunk size without bounds | Holds transactions open longer, increases heap usage, raises rollback cost | Test multiple chunk sizes and measure p95/GC/rollbacks |
| Looking only at averages | Misses very slow chunks/queries | Inspect percentiles and data distributions |
| Benchmarking on tiny datasets or warm caches | Results do not represent production | Use realistic workloads, run multiple trials, and document conditions |
| Looking only at application CPU | Overlooks database, network, I/O, and connection pool | Correlate metrics across the entire processing pipeline |
| Optimizing individual Steps without checking the Job | Step becomes faster while the critical path stays unchanged | Verify overall Job completion time and SLA |
| Skipping result verification after scaling | Risk of lost, duplicated, or misordered data | Verify counts, checksums/invariants, restarts, and failover tests |

## 10. Hands-On Exercise: Profiling and Verifying a Bottleneck

**Scenario:** A nightly Job syncing 2 million records via a chunk-oriented Step is exceeding its 45-minute SLA. You have read access to Spring Batch metadata and application/database metrics.

**Tasks:**

1. Extract the latest JobExecution along with its StepExecutions; tabulate duration, read/write/filter/skip counts, commit/rollback counts, and output throughput.
2. Instrument chunk p50/p95/p99 and separate read, process, and write timings where possible; cross-reference with CPU, memory/GC, database queries/locks, and HikariCP.
3. Write a hypothesis specifying the **stage**, **resource**, **evidence**, **expected outcome**, and **falsification condition**.
4. Keep the workload constant, change one configuration or optimize one query; re-run and compare wall-clock duration, throughput, p95, errors, and correctness.
5. If results improve, test 1 → 2 → 4 workers or an appropriate partition count; stop scaling up when throughput stops rising proportionally or shared resources saturate.
6. Test restart behavior when a chunk/worker fails; ensure data is committed properly and no business records are misprocessed.

Short conclusion template you can use in your report:

~~~text
Workload           : 2,000,000 records; data snapshot dated ...
Baseline           : 52 minutes; 641 completed records/second; 0 unexpected skips
Critical-path Step : loadOrders (47 minutes)
Hypothesis         : writer waits on commit due to target table lock contention
Evidence           : chunk p95 2.1s; commit p95 1.8s;
                     DB lock waits increase alongside write latency
Intervention       : changed write strategy / key-range partitioning on the same workload
After intervention : 37 minutes; 901 completed records/second;
                     chunk p95 0.9s; counts/checksums match
Remaining limit    : database I/O when > 4 workers; monitor as volume grows
Restart validation : simulated mid-chunk failure and resumed successfully, no duplicates
~~~

The values in this template are illustrative. In practice, replace everything with actual measured metrics and state the test scope.

### Completion Criteria

A bottleneck is considered **identified** only when you have all of the following: (1) metrics describing the impact on the Job/SLA, (2) the Step/phase location, (3) evidence of the limiting resource, (4) a controlled change experiment, and (5) intact output data accuracy and restart behavior. If you only know which Step is slow without having explained and verified the cause, the conclusion is still at the **isolation** stage, not yet a root cause.

## 11. Key Takeaways to Remember

- A Job bottleneck is a speed limit **under specific load conditions** and can shift after each optimization.
- Use JobExecution/StepExecution to locate the critical path, measure duration, and verify record counts; use Micrometer, listeners, profilers, and database metrics to uncover deeper causes.
- Distinguish wall-clock duration, service time, wait time, throughput, and p95/p99; parallel execution durations must not be summed arbitrarily.
- Increasing concurrency only makes sense when the reader/processor/writer, database, and shared resources have sufficient headroom; always verify thread safety and restartability.
- The standard workflow is **measure baseline → build timeline → form hypothesis → test one change → re-measure entire Job → verify correctness**.

**Recommended references for implementation:** Spring Batch Reference Documentation (JobRepository, StepExecution, monitoring/metrics, scaling and parallel processing), Spring Boot Actuator/Micrometer documentation, and the query-tuning and connection-pool guides for your database engine. Always verify APIs, metric names, and metadata schemas against the exact Spring Batch version used in your project.
