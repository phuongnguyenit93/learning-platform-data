# Worker Count Stress Testing in Spring Batch

A Spring Batch job that processes large datasets is often accelerated by running multiple workers in parallel. However, **increasing the worker count does not increase throughput forever**. Once CPU, database, JDBC connection pool, disk I/O, network, or external services hit their limits, adding workers can actually slow the job down, increase lock contention, and trigger more retry failures.

In the **Performance testing** section of the `SPRING_BATCH_SCALING_OPERATIONS` module, this lesson guides you through **worker count stress testing** to choose a measurement-backed concurrency level for multi-threaded steps, local partitioning, and remote partitioning. The goal is not to find a single "magic" worker number for every environment, but to identify the **saturation point**, **degradation point**, resource headroom, data correctness under load, and safe restart/retry behavior.

## 1. What Is Worker Count Stress Testing?

Worker count stress testing is a **controlled concurrency escalation** experiment (for example, `1 → 2 → 4 → 8 → 12 → 16` workers) with other factors held constant, to observe:

- How fast the job completes and whether throughput still increases?
- Which resource workers start waiting on: CPU, connection pool, locks, I/O, or remote APIs?
- At what point processing time stops improving, becomes erratic, or fails?
- When timeouts, retries, crashes, and restarts happen, is all data processed completely without duplicate side effects?

Distinguish three activities that often appear together:

| Test Type | Primary Question | Example |
| --- | --- | --- |
| Baseline | How fast and accurately does the current configuration run? | `worker=1`, 1.2 million rows |
| Load/scalability test | How much speedup does adding workers yield on a fixed workload? | `worker=1,2,4,8` |
| Stress test | Up to what threshold does the system hold, and how does it fail and recover? | `worker=12,16,24`, controlled overload |

**Worker count is the independent test variable; throughput, duration, and resource pressure are the outputs.** Measure both normal load and the overload zone to avoid choosing a configuration that only looks good in one idealized run.

## 2. Identifying "Worker Count" in Each Model

Do not equate `gridSize`, partition count, thread count, and process count. Each model controls concurrency at a different point.

| Architecture | Concurrency Variable to Stress Test | Distinguish From |
| --- | --- | --- |
| Multi-threaded step | Number of executor threads concurrently executing chunks | Chunk size, reader/writer thread safety |
| Parallel steps | Number of step branches able to run concurrently in a flow | Total declared steps and flow dependencies |
| Local partitioning | Number of threads in `PartitionHandler`'s `TaskExecutor` | `gridSize`/logical partition count |
| Remote partitioning | Total worker consumers/processes able to run concurrently, plus prefetch/concurrency settings | Dispatched message count, partition count, machine count |

For example, in **local partitioning**:

- `P = 64` logical partitions, each with its own `ExecutionContext` and `StepExecution`.
- The executor has at most `W = 8` concurrently executing threads.
- Up to roughly `min(P, W) = 8` partitions can run simultaneously, provided they are ready and not constrained by handlers or other resources.

`gridSize(64)` is only a hint passed to the `Partitioner`; it **does not guarantee** the `Partitioner` always creates exactly 64 partitions. `TaskExecutor` is an actual local concurrency limit. In remote partitioning, you must also consider consumer count, queues, prefetch, pending partitions, and DB limits.

```mermaid
flowchart LR
    A["Job: 1.2M records"] --> M["Manager step"]
    M --> P["64 logical partitions"]
    P --> Q["Partition queue"]
    Q --> W1["Worker thread 1"]
    Q --> W2["Worker thread 2"]
    Q --> WN["Worker thread W"]
    W1 --> DB[("Database / shared resources")]
    W2 --> DB
    WN --> DB
    DB --> O["Duration, throughput, errors, wait time"]
```

To measure the impact of `W`, **keep the data split and logical partition count `P` constant** across runs. Changing both `P` and `W` makes it hard to tell whether performance shifted due to load balance or worker count.

## 3. Designing a Repeatable Test

Suppose we need to process `1,200,000` invoice records, split into **64 stable partitions** by primary key range. An example setup:

| Component | Value in Illustrative Experiment |
| --- | --- |
| Workload | Same 1,200,000 valid records across all iterations |
| Logical partitions | 64 non-overlapping ID ranges |
| Chunk size | 500 items/chunk |
| Worker levels | 1, 2, 4, 8, 12, 16 |
| Reader/writer | Identical SQL, indexes, batch size, transactions, and processing logic |
| Infrastructure | Same app host, JVM settings, DB instance, storage, and network |
| JDBC pool | Held constant in the main sweep; monitor connection wait |
| Repetitions | At least 3 runs/level; consider 5–7 runs if noisy |
| Outputs | Job duration, rows/s, speedup, CPU, memory/GC, DB waits, retries, and data correctness |

**Items to lock down before running:**

1. **Identical dataset and initial input state.** Use snapshot/restore or a properly reset test dataset; if the job marks records `processed=true`, subsequent runs must restore the initial state.
2. **Data reflects production.** Do not generate only neat sequential IDs: preserve small/large record ratios, partition skew, error rates, and realistic join/write patterns.
3. **Independent jobs across benchmark runs.** Use distinct identifying `JobParameters` for each benchmark run without changing the business cutoff or read logic; when testing *restart*, intentionally reuse the same `JobInstance`.
4. **Hold variables other than worker count constant.** Keep chunk size, `gridSize`, query plans/indexes, connection pool, JVM options, and remote API limits unchanged. Change each parameter group in its own separate experiment.
5. **No uncontrolled background load.** If sharing a DB with other services, record background load levels and avoid firm conclusions from runs with abnormal fluctuations.
6. **Stop limits and isolated test data.** Stress tests can exhaust DB connections or delay other apps; run in a sufficiently production-like test environment with resource caps, time limits, and a recovery plan.

A single benchmark run consists of preparing/resetting data, warming up the JVM/pool when appropriate, starting timing, running to a terminal job state, collecting metrics, verifying correctness, and saving results. **Do not include reset time** in job processing time; conversely, include startup/dispatch in *end-to-end duration* if that is part of the SLA.

## 4. Mandatory Metrics and Formulas

Do not merely check `COMPLETED` or read a log saying "8 threads running". For each worker configuration, collect at minimum:

| Category | Metric | Meaning |
| --- | --- | --- |
| End-to-end result | Job duration, job status | Does it meet the deadline and truly finish? |
| Throughput | Valid business records completed / second | Does speed increase as workers are added? |
| Scalability | Speedup, efficiency | Are additional resources still paying off? |
| Partition skew | Duration, processed count per `StepExecution` | Is a "long tail" worker dragging down the whole job? |
| Application | CPU, heap, allocation, GC pauses, thread states | CPU/GC bottleneck or blocked threads? |
| Database | CPU, I/O, slow queries, lock waits, deadlocks, active connections | Has the DB become the bottleneck? |
| Connection pool | Active/idle/pending, connection acquire time | Are workers waiting for connections? |
| Reliability | Retries, rollbacks, timeouts, failed partitions, restart outcome | Ability to complete accurately under pressure |
| Remote (if any) | Queue depth, message age, consumer utilization, redelivery | Bottleneck at broker or workers? |

Given `N` genuinely valid records processed and `T_W` seconds when running with `W` workers:

```text
Throughput(W)    = N / T_W                      (rows/second)
Speedup(W)       = T_1 / T_W
Efficiency(W)    = Speedup(W) / W
TotalDuration(W) = time(job_end) - time(job_start)
```

In this measurement, `T_1` is the baseline duration on **the same data and same 64 partitions**, differing only in worker count. `Efficiency` is meaningful for comparison when 1 worker is the baseline and everything else remains equivalent.

If runs complete different numbers of records, you cannot compare speedup by duration alone. Fix the workload discrepancy first; throughput must count **successfully and uniquely processed business entities**, not attempt or retry counts.

**Distinguish latency levels:** *job duration* is time to finish the whole job; *partition duration* is time per worker step; *DB connection acquisition latency* is wait time to borrow a connection. p95/p99 of partition duration or connection wait can expose contention even before average job duration degrades visibly.

## 5. Spring Batch 5.x Configuration to Vary Worker Count

In local partitioning, create a `ThreadPoolTaskExecutor` and pass it to the manager. To stress-test worker count independently of partition count, fix `gridSize=64` and ensure the `Partitioner` always returns 64 keys with consistent data ranges.

This is a **concurrency-focused configuration snippet**; it assumes the project already defines `invoicePartitioner`, `invoiceWorker`, `JobRepository`, and business beans. The code aligns with Spring Batch 5.x builder style.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerCountBenchmarkConfig {

    @Bean
    public ThreadPoolTaskExecutor benchmarkPartitionExecutor(
            @Value("${bench.worker-count:4}") int workerCount) {
        if (workerCount < 1) {
            throw new IllegalArgumentException("worker-count must be >= 1");
        }

        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(workerCount);
        executor.setMaxPoolSize(workerCount);
        executor.setQueueCapacity(64);
        executor.setThreadNamePrefix("batch-worker-");
        return executor;
    }

    @Bean
    public Step invoiceManager(
            JobRepository jobRepository,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("invoiceWorker") Step workerStep,
            @Qualifier("benchmarkPartitionExecutor") TaskExecutor executor) {
        return new StepBuilder("invoiceManager", jobRepository)
                .partitioner("invoiceWorker", partitioner)
                .step(workerStep)
                .gridSize(64)
                .taskExecutor(executor)
                .build();
    }
}
```

Example running the Spring Boot application with worker count passed via CLI:

```text
java -jar app.jar --bench.worker-count=1
java -jar app.jar --bench.worker-count=4
java -jar app.jar --bench.worker-count=8
java -jar app.jar --bench.worker-count=16
```

These commands **only illustrate supplying the configuration property**. A benchmark harness or the application's `JobLauncher` must launch a job execution with appropriate `JobParameters` and collect results; whether a job runs automatically at startup depends on your Spring Boot configuration.

In the example, `corePoolSize = maxPoolSize = workerCount` sets an explicit cap on active threads while the queue holds partitions waiting for their turn. `ThreadPoolTaskExecutor` does not turn `gridSize` into a worker cap on its own. With remote partitioning, set the equivalent knob on consumer/deployment configuration and **measure total cluster concurrency**, not only the manager's thread count.

**Thread-safety prerequisite:** if using stateful readers such as `JdbcPagingItemReader` or `FlatFileItemReader` per partition, use `@StepScope` so each `StepExecution` gets its own instance and `ExecutionContext`. Never share mutable readers across workers. Even if logic is properly parallelized, benchmark results are invalid if lost updates, double-processing, or corrupted checkpoints occur.

## 6. Controlled Worker Escalation Procedure

You can run two survey passes. The first pass finds the region with good speedup; the second intentionally pushes past it to observe failure modes.

```mermaid
flowchart TD
    A["Prepare data snapshot"] --> B["Baseline W=1"]
    B --> C["Increase W: 2, 4, 8, 12, 16"]
    C --> D["Measure duration + throughput + resources"]
    D --> E{"Data accurate and within safe limits?"}
    E -- No --> F["Stop escalating; log failure point"]
    E -- Yes --> G{"Speedup still significant?"}
    G -- Yes --> C
    G -- No --> H["Check bottleneck; pick lower W"]
    F --> I["Test retry/restart at candidate W"]
    H --> I
    I --> J["Select W per SLA and headroom"]
```

**Follow the same procedure at every worker level:**

1. Restore data or generate an equivalent dataset; confirm input record count.
2. Start the application with the exact same version and configuration, changing only `bench.worker-count`; perform consistent warm-up if applicable.
3. Record `JobExecution` start/end timestamps, successful record count, partition count, total errors/retries, and application/DB metrics.
4. Read back business state to catch omissions or duplicate side effects, rather than relying solely on `READ_COUNT` and `WRITE_COUNT` in metadata.
5. Repeat multiple times, computing median duration and spread/p95; explicitly record timeouts and failures.
6. Only advance to the next level once the system has returned to a steady state. Retain resource logs and inputs so results remain explainable.

If measurements suffer from JVM warm-up, DB buffer cache, or background noise, randomize the order of `W` levels across iterations (e.g., do not always run `1` before `16`) and separate cold runs from warm runs. Never discard failed runs to report a "clean" speed number; failure rate is itself a stress-test finding.

## 7. Reading Result Tables and Identifying the Saturation Point

The table below uses **hypothetical numbers for analysis practice**, not benchmarks from a real system. Assume every configuration completes exactly `1,200,000` records across the same 64 partitions; durations are medians across runs.

| Workers (W) | Duration (sec) | Throughput (rows/s) | Speedup vs. W=1 | Efficiency | Avg DB CPU | p95 JDBC Connection Wait |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 610 | 1,967 | 1.00× | 100% | 21% | 1 ms |
| 2 | 338 | 3,550 | 1.80× | 90% | 39% | 1 ms |
| 4 | 198 | 6,061 | 3.08× | 77% | 66% | 4 ms |
| 8 | 141 | 8,511 | 4.33× | 54% | 85% | 16 ms |
| 12 | 148 | 8,108 | 4.12× | 34% | 94% | 83 ms |
| 16 | 176 | 6,818 | 3.47× | 22% | 98% | 210 ms |

Example calculation for `W=8`:

```text
Throughput(8) = 1,200,000 / 141 ≈ 8,511 rows/s
Speedup(8)    = 610 / 141 ≈ 4.33x
Efficiency(8) = 4.33 / 8 ≈ 54%
```

**Correct interpretation:**

- From `W=1` to `W=8`, the job gets faster while efficiency declines: extra workers begin contending on shared resources.
- From `W=8` to `W=12`, duration rises again and p95 connection wait jumps. This signals the saturation point has been reached; inspect DB CPU, connection counts, locks, and I/O instead of adding more workers.
- `W=16` loses throughput despite having more threads: **the stress test has exposed the overload region**.
- If the SLA requires finishing within **180 seconds** and DB usage in this test is acceptable, `W=8` is a candidate; if the deadline is **220 seconds** and the DB needs headroom for other services, `W=4` may be wiser. Both still need concurrent background-load and recovery testing before finalizing.

Do not pick `W=8` solely because it is the fastest row in the sample table. In production, the sweet spot shifts as data volume grows, DB indexes change, multiple jobs overlap, or remote worker hosts scale.

## 8. When Adding Workers Makes the System Slower

### 8.1. JDBC Pool Exhaustion

If 16 workers concurrently need database connections while the pool holds only 10, workers block waiting. Watch connection acquire latency, pending requests, and timeouts; enlarging the pool may not help if the DB server itself is already saturated.

Check **total connections across all application instances**. With remote partitioning, 8 worker processes each holding a 10-connection pool exert far greater pressure than a single JVM running 8 threads sharing one pool.

### 8.2. CPU or GC Saturation

If the processor is CPU-bound, running far more workers than effective CPU cores triggers context switching, cache misses, allocation/GC pressure, and lower throughput. Use per-core CPU utilization, Java Flight Recorder (JFR), GC logs, and thread dumps to distinguish actively working `RUNNABLE` threads from blocked ones.

### 8.3. Database Lock and I/O Contention

Partitions reading disjoint ID ranges can still contend while updating shared indexes, audit tables, triggers, or summary rows. Look for deadlocks, lock waits, transaction duration, disk latency, and actual query plans. Non-overlapping partitions eliminate only **one** source of contention; they do not prove transactions are completely independent.

### 8.4. Skewed Partitions Leaving Workers Idle Waiting for the Last One

Suppose 63 partitions finish quickly while one partition holds 20× heavier data. Even with `W=16`, the job waits on that final slow partition. Analyze per-partition duration and actual row counts, and consider splitting heavy ranges or balancing by row count/processing cost.

### 8.5. Coordination and Distributed Overhead

Creating too many partitions increases `StepExecution` rows, checkpoints, metadata transactions, broker messages, and logs. In remote partitioning, queue lag, misconfigured prefetch, redelivery, and worker startup also affect throughput. Measure **dispatch/coordination overhead** separately as partition count increases in an isolated test.

## 9. Measuring from JobRepository and Monitoring Systems

`JobRepository` stores per-worker execution state. A general SQL query to inspect partitions of a `JobExecution`:

```sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

Worker partition names typically look like `invoiceWorker:p000`, `invoiceWorker:p001`, ... when the manager uses `SimpleStepExecutionSplitter`. `START_TIME`/`END_TIME` reveal "long-tail" partitions; `READ_COUNT`/`WRITE_COUNT` help compare load distribution, but **must not be treated as sole proof** that side effects are accurate, especially when retries, skips, or non-transactional writes occur.

You can use Micrometer/Spring Boot Actuator to capture:

- Timers for job and step durations.
- Counters for batch completion/failure events, retries, and connection errors.
- Gauges/metrics from `ThreadPoolTaskExecutor`, HikariCP (if used), JVM CPU/heap/GC, and DBMS instrumentation.
- Dashboards plotting worker count, throughput, and connection wait on the same timeline.

**Cardinality warning:** do not attach `jobExecutionId`, `stepExecutionId`, or dynamic partition keys as long-lived metric tags in multi-job systems, or you will explode time-series cardinality. Keep them in bounded-retention logs/tracing; aggregate metrics by job, worker type, or workload group. Synchronize timestamps across app, DB, and broker to read timelines accurately.

To monitor remote partitioning, also track queue depth, consumer count, message age, in-flight messages, and redeliveries; broker throughput **does not** equal committed business rows.

## 10. Never Skip Correctness and Recovery Testing

A configuration that finishes quickly while dropping or duplicating data **fails** the stress test. Verify:

| Invariant to Check | How to Verify |
| --- | --- |
| Full input coverage | Reconcile snapshot IDs against business-completed IDs |
| No duplicate side effects | Check via business/idempotency keys, unique constraints, or audit/outbox |
| Non-overlapping partitions | Compare boundaries or key lists generated by `Partitioner` |
| Thread-safe reader and writer | `@StepScope` on stateful components; no shared mutable state |
| Job outcome matches reality | Compare `JobExecution` status with DB state and target services |
| Reliable restart | Preserve `JobInstance`, partition keys, cutoff, and `ExecutionContext` on rerun |

Once a candidate worker count is found, run a controlled **failure-injection** pass in the test environment: kill a worker after several chunks commit, trigger a retryable transaction error, simulate slow DB connections, and restart the same `JobInstance`. Reconcile outputs, completed counts, and side effects after each pass.

With a **chunk-oriented step**, a transaction typically spans one chunk; if a worker crashes after committing but before every external system confirms state, rerunning may encounter already-processed items. Therefore, use an idempotent writer, transactional outbox, or equivalent design for external side effects. Never pick maximum worker count if retries at that level trigger retry storms, cascading timeouts, or recovery exceeding the SLA deadline.

## 11. Making Measurement-Based Configuration Decisions

Choose the worker count that meets **SLA, data correctness, and fault tolerance** while retaining resource headroom. Document the decision using a template like:

```text
Workload:             1,200,000 invoices / 64 partitions
Application version:  <commit or build-id>
Environment:          <CPU / RAM / DB / pool / topology>
Candidates:           W=4, W=8
Job SLA:              <= 180 s (example)
Reference results:    W=8 median 141 s, W=12 median 148 s
Observed bottleneck:  DB CPU and JDBC connection wait spiked sharply
Preliminary choice:   W=8, pending background-load and restart validation
Re-evaluation triggers: changes to data size, DB, pool, logic, or SLA
```

This is an interpretation template, **not a recommendation to set 8 workers for every job**. If the workload runs alongside other jobs, check total concurrent workers at the operational schedule level. When DB limits are tight, queue jobs or assign per-job-type concurrency quotas rather than letting every job enlarge its pool unchecked.

### Common Mistakes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Increasing `gridSize` and calling it "more workers" | Unknown actual concurrency | Measure active threads/processes and handler concurrency |
| Benchmarking on data already processed in a prior run | Later job looks "faster" due to less work | Restore initial input state or dataset snapshot |
| Measuring only duration | Misses DB overload, retries, corrupt data | Verify correctness, contention, and resource metrics |
| Changing chunk size, SQL, pool, and worker count together | Cannot isolate cause of variance | Vary one parameter group per test round |
| Picking the single fastest run | Risks choosing an unstable configuration | Run multiple iterations; track median, spread, and failure rate |
| Treating total `READ_COUNT` during retries as business volume | May count retry attempts or re-reads | Verify against committed business data |
| Scaling workers past DB capacity | Timeouts, locks, GC, throughput drops | Find saturation point and preserve headroom |
| Testing only the happy path | Restart fails when a worker crashes | Run failure-injection and verify idempotency |

## 12. Hands-On Exercises

**Exercise 1 — Calculate speedup.** A job takes 480 seconds with 1 worker and 150 seconds with 4 workers. Compute speedup and efficiency.

**Answer:** `speedup = 480 / 150 = 3.2×`; `efficiency = 3.2 / 4 = 80%`.

**Exercise 2 — Spot saturation signals.** With 8 workers the job takes 140 seconds; with 16 workers it takes 175 seconds; DB CPU rises from 82% to 98%, and p95 connection wait jumps 10×. What is your conclusion and next step?

**Hint:** 16 workers is in the throughput-degradation zone. Inspect pool/DB connections, slow queries, locks, and I/O; compare 6–10 workers and test with background load to determine a stable optimum.

**Exercise 3 — Distinguish partitions and workers.** `Partitioner` creates 40 partitions and the executor has 5 threads. Can you conclude 40 partitions run concurrently?

**Answer:** No. With local partitioning and a fixed executor, at most about 5 partitions run simultaneously (aside from other limits); 40 is the number of logical work units.

**Exercise 4 — Verify correctness.** JobRepository reports `WRITE_COUNT=1,200,000` while the target table contains only `1,199,950` valid rows. Did the stress test pass?

**Answer:** No. Track down the 50 missing/erroneous records (skips, rollbacks, duplicate keys, write logic, external side effects, etc.) and fix correctness before comparing performance.

## 13. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): limits and models for multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference — Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning): configuring `Partitioner`, `PartitionHandler`, `gridSize`, and restarts.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): how Spring Batch integrates runtime observability.
- [Spring Batch API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): executing partitions via `TaskExecutor`.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors, thread pools, and queues.

**Key takeaway:** worker count stress testing does not end when you find the fastest configuration for a single run. You need the **worker count that meets the deadline with stable performance, accurate data, safe retry/restart behavior, and spare resource headroom**. Once throughput stops scaling, locate the shared bottleneck before raising concurrency further.
